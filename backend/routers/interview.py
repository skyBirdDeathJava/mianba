from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from auth import get_current_user
from services.tos_service import upload_to_tos
from services.interview_service import recognize_audio_with_url, save_interview_record, update_interview_result, get_interview_records
from services.llm_service import call_doubao_llm, build_analysis_prompt
from services.user_service import get_user_info, update_free_quota
from services.background_service import get_active_backgrounds
from models import AnalyzeRequest
from config import TEMP_DIR
import os
import uuid
import time
import json
from final_app import increment_user_usage

router = APIRouter()

@router.post("/api/upload_and_recognize")
async def upload_and_recognize(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    # 检查免费次数
    if user.get("membership_type") == "free" and user.get("free_quota", 0) <= 0:
        raise HTTPException(402, "免费次数已用完，请购买或邀请好友")
    # 文件验证
    allowed = [".mp3", ".mp4", ".m4a"]
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(400, "文件格式不支持")
    unique = f"{uuid.uuid4()}{ext}"
    file_path = os.path.join(TEMP_DIR, unique)
    with open(file_path, "wb") as buffer:
        buffer.write(await file.read())
    tos_url = upload_to_tos(file_path, file.filename, user_id=user["user_id"])
    if not tos_url:
        raise HTTPException(500, "文件上传失败")
    try:
        result = recognize_audio_with_url(tos_url)
        record_id = save_interview_record(
            user_id=user["user_id"],
            audio_filename=file.filename,
            audio_duration=0,
            tos_url=tos_url,
            asr_task_id="",
            raw_text=result.get("raw_text", ""),
            full_text=result.get("full_text", "")
        )
        return {"success": True, **result, "record_id": record_id}
    except Exception as e:
        raise HTTPException(500, f"识别失败: {str(e)}")

@router.post("/api/analyze")
async def analyze(req: AnalyzeRequest, user: dict = Depends(get_current_user)):
    # 再次检查次数
    if user.get("membership_type") == "free" and user.get("free_quota", 0) <= 0:
        raise HTTPException(402, "免费次数已用完")
    backgrounds = get_active_backgrounds(user["user_id"])
    resume_text = backgrounds.get("resume", "")
    project_text = "\n".join(backgrounds.get("projects", []))
    # 构建 prompt
    prompt = build_analysis_prompt(req.dialogue_text, resume_text, project_text, req.extra_context)
    result = call_doubao_llm(prompt)
    # 更新记录
    if req.record_id:
        update_interview_result(req.record_id, req.dialogue_text, req.dialogue_text,
                                result.get("speaker_roles", {}), result.get("qa_pairs", []))
        # 扣减免费次数
        if user.get("membership_type") == "free":
            update_free_quota(user["user_id"], -1)
        # 增加用户使用统计，触发额外送分析次数的机制
        increment_user_usage(user["user_id"], 0)  # 音频时长暂时设为0，实际应该从记录中获取
    return {"success": True, **result}

@router.get("/api/interview/list")
async def list_interviews(limit: int = 10, user: dict = Depends(get_current_user)):
    records = get_interview_records(user["user_id"], limit)
    return {"success": True, "records": records}