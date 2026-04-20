from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from auth import get_current_user
from services.tos_service import upload_to_tos
from services.interview_service import recognize_audio_with_url, save_interview_record, update_interview_result, get_interview_records
from services.llm_service import call_doubao_llm, build_analysis_prompt
from services.user_service import get_user_info
from services.background_service import get_active_backgrounds
from services.quota_service import check_and_deduct_review, has_review_quota
from models import AnalyzeRequest
from config import TEMP_DIR
import os
import uuid

router = APIRouter()

@router.post("/api/upload_and_recognize")
async def upload_and_recognize(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    # 1. 文件格式验证
    allowed = [".mp3", ".mp4", ".m4a"]
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(400, "文件格式不支持，请上传 MP3/MP4/M4A 格式")
    
    # 2. 保存临时文件
    unique = f"{uuid.uuid4()}{ext}"
    file_path = os.path.join(TEMP_DIR, unique)
    try:
        with open(file_path, "wb") as buffer:
            buffer.write(await file.read())
    except Exception as e:
        raise HTTPException(500, f"保存临时文件失败: {str(e)}")
    
    # 3. 获取音频时长（秒）
    try:
        from mutagen import File as MutagenFile
        audio = MutagenFile(file_path)
        if audio is None or not hasattr(audio.info, 'length'):
            raise ValueError("无法解析音频时长")
        duration_sec = int(audio.info.length)
        duration_min = (duration_sec + 59) // 60  # 向上取整分钟
    except Exception as e:
        # 如果无法解析时长，删除临时文件并报错
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(400, f"无法获取音频时长，请确认文件未损坏: {str(e)}")
    
    # 4. 检查用户是否有可用复盘次数以及最大时长限制
    from services.quota_service import get_user_max_review_duration, has_review_quota
    if not has_review_quota(user["user_id"]):
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(402, detail="无可用复盘包，请购买优惠套餐或升级会员")
    
    max_duration = get_user_max_review_duration(user["user_id"])
    if max_duration == 0:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(402, detail="无可用的复盘包，请购买优惠套餐升级会员")
    if duration_min > max_duration:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(400, detail=f"录音时长超出限制（最大{max_duration}分钟），当前录音约{duration_min}分钟，请购买更长时长的优惠套餐")
    
    # 5. 通过检查后，再上传到 TOS
    tos_url = upload_to_tos(file_path, file.filename, user_id=user["user_id"], directory="audio/review")
    if not tos_url:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(500, "文件上传失败")
    
    # 6. 调用火山引擎识别
    try:
        result = recognize_audio_with_url(tos_url)
        record_id = save_interview_record(
            user_id=user["user_id"],
            audio_filename=file.filename,
            audio_duration=duration_min,  # 存储分钟数
            tos_url=tos_url,
            asr_task_id="",
            raw_text=result.get("raw_text", ""),
            full_text=result.get("full_text", "")
        )
        # 识别成功后删除临时文件
        if os.path.exists(file_path):
            os.remove(file_path)
        return {"success": True, **result, "record_id": record_id}
    except Exception as e:
        # 识别失败也要删除临时文件
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(500, f"语音识别失败: {str(e)}")

@router.post("/api/analyze")
async def analyze(req: AnalyzeRequest, user: dict = Depends(get_current_user)):
    # 检查并扣除复盘次数
    if not check_and_deduct_review(user["user_id"]):
        raise HTTPException(402, detail="次数不足，请购买")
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
    return {"success": True, **result}

@router.get("/api/interview/list")
async def list_interviews(limit: int = 10, user: dict = Depends(get_current_user)):
    records = get_interview_records(user["user_id"], limit)
    return {"success": True, "records": records}