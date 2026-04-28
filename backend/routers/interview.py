from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Body
from pydantic import BaseModel
from typing import Optional
from auth import get_current_user, get_current_user_optional
from services.interview_service import recognize_audio_with_url, save_interview_record, update_interview_result, get_interview_records, save_text_interview_record, format_qa_pairs_to_dialogue, delete_interview_record, add_feedback, get_interview_record
from services.llm_service import call_doubao_llm, build_analysis_prompt
from services.user_service import get_user_info
from services.background_service import get_active_backgrounds
from services.quota_service import check_and_deduct_review_with_level, has_review_quota
from services.tos_service import upload_to_tos
from models import AnalyzeRequest, AnalyzeTextRequest
from config import TEMP_DIR
from utils.helpers import extract_json_from_text, safe_json_loads
import os
import uuid
import json
import subprocess
import re
import traceback

router = APIRouter()

class FeedbackRequest(BaseModel):
    record_id: str
    qa_index: int
    useful: bool

@router.post("/api/upload_and_recognize")
async def upload_and_recognize(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    # 1. 文件格式验证
    allowed = [".mp3", ".m4a", ".aac", ".wav"]
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(400, "文件格式不支持，请上传 MP3/M4A/AAC/WAV 格式")

    # 2. 流式保存临时文件（避免内存溢出）
    unique = f"{uuid.uuid4()}{ext}"
    file_path = os.path.join(TEMP_DIR, unique)
    try:
        with open(file_path, "wb") as buffer:
            while chunk := await file.read(1024 * 1024):  # 每次读取 1MB
                buffer.write(chunk)
    except Exception as e:
        raise HTTPException(500, f"保存临时文件失败: {str(e)}")

    # 3. 获取音频时长（秒）—— 多方法 fallback
    duration_sec = None
    error_msgs = []

    # 方法1: ffprobe（最可靠）
    try:
        cmd = [
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration", "-of", "default=noprint_wrappers=1:nokey=1",
            file_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if result.returncode == 0 and result.stdout.strip():
            duration_sec = float(result.stdout.strip())
            print(f"[INFO] ffprobe 获取时长成功: {duration_sec}秒")
    except FileNotFoundError:
        error_msgs.append("ffprobe 未安装或不在 PATH 中")
    except Exception as e:
        error_msgs.append(f"ffprobe 执行失败: {str(e)}")

    # 方法2: mutagen 专用 MP4 解析（针对 .m4a）
    if duration_sec is None and ext == ".m4a":
        try:
            from mutagen.mp4 import MP4
            audio = MP4(file_path)
            if audio and audio.info.length:
                duration_sec = audio.info.length
                print(f"[INFO] mutagen.mp4 获取时长成功: {duration_sec}秒")
            else:
                raise ValueError("MP4 对象无时长信息")
        except Exception as e:
            error_msgs.append(f"mutagen.mp4 解析失败: {str(e)}")

    # 方法3: mutagen 通用 File（回退）
    if duration_sec is None:
        try:
            from mutagen import File as MutagenFile
            audio = MutagenFile(file_path)
            if audio and hasattr(audio.info, 'length'):
                duration_sec = audio.info.length
                print(f"[INFO] mutagen 通用解析成功: {duration_sec}秒")
            else:
                raise ValueError("通用解析无时长信息")
        except Exception as e:
            error_msgs.append(f"mutagen 通用解析失败: {str(e)}")

    # 方法4: ffmpeg 命令行兜底（比 ffprobe 更宽松）
    if duration_sec is None:
        try:
            cmd = [
                "ffmpeg", "-i", file_path, "-f", "null", "-"
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            match = re.search(r"Duration: (\d{2}):(\d{2}):(\d{2}\.\d{2})", result.stderr)
            if match:
                h, m, s = match.groups()
                duration_sec = int(h) * 3600 + int(m) * 60 + float(s)
                print(f"[INFO] ffmpeg 获取时长成功: {duration_sec}秒")
            else:
                raise ValueError("无法从 ffmpeg 输出解析时长")
        except FileNotFoundError:
            error_msgs.append("ffmpeg 未安装或不在 PATH 中")
        except Exception as e:
            error_msgs.append(f"ffmpeg 执行失败: {str(e)}")

    # 最终判断
    if duration_sec is None:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            400,
            detail=f"无法获取音频时长，尝试了多种方法均失败:\n" + "\n".join(error_msgs)
        )

    duration_min = (int(duration_sec) + 59) // 60  # 向上取整分钟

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
            audio_duration=duration_min,
            tos_url=tos_url,
            asr_task_id="",
            raw_text=result.get("raw_text", ""),
            full_text=result.get("full_text", "")
        )
        if os.path.exists(file_path):
            os.remove(file_path)
        return {"success": True, **result, "record_id": record_id}
    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(500, f"语音识别失败: {str(e)}")

@router.post("/api/analyze")
async def analyze(req: AnalyzeRequest, user: dict = Depends(get_current_user)):
    if not has_review_quota(user["user_id"]):
        raise HTTPException(402, detail="无可用复盘包，请购买优惠套餐或升级会员")

    backgrounds = get_active_backgrounds(user["user_id"])
    resume_text = backgrounds.get("resume", "")
    project_text = "\n".join(backgrounds.get("projects", []))
    prompt = build_analysis_prompt(req.dialogue_text, resume_text, project_text, req.extra_context)
    try:
        result_str = call_doubao_llm(prompt)
        json_str = extract_json_from_text(result_str)
        result = safe_json_loads(json_str)
        if result is None:
            print(f"[ERROR] JSON parse failed. Raw response:\n{result_str[:500]}...")
            raise ValueError("JSON解析失败，请稍后重试")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"复盘分析失败: {str(e)}")

    success, level = check_and_deduct_review_with_level(user["user_id"])
    if not success:
        raise HTTPException(402, detail="扣减次数失败，请稍后重试")

    can_export = (level == "premium")
    can_copy = (level == "premium")

    if req.record_id:
        try:
            summary = result.get("summary", {})
            update_interview_result(
                req.record_id,
                req.dialogue_text,
                req.dialogue_text,
                result.get("speaker_roles", {}),
                result.get("qa_pairs", []),
                can_export=can_export,
                can_copy=can_copy,
                summary=summary if summary else None
            )
        except Exception as e:
            print(f"[ERROR] 保存复盘记录失败: {e}, record_id={req.record_id}")

    return {"success": True, **result}

@router.get("/api/interview/list")
async def list_interviews(limit: int = 10, user: dict = Depends(get_current_user)):
    records = get_interview_records(user["user_id"], limit)
    return {"success": True, "records": records}

@router.post("/api/analyze_text")
async def analyze_text(req: AnalyzeTextRequest, user: dict = Depends(get_current_user)):
    if not has_review_quota(user["user_id"]):
        raise HTTPException(402, detail="无可用复盘包，请购买")

    backgrounds = get_active_backgrounds(user["user_id"])
    resume_text = backgrounds.get("resume", "")
    project_text = "\n".join(backgrounds.get("projects", []))

    dialogue_text = format_qa_pairs_to_dialogue(req.qa_pairs)

    prompt = build_analysis_prompt(dialogue_text, resume_text, project_text, req.extra_context)
    try:
        result_str = call_doubao_llm(prompt)
        json_str = extract_json_from_text(result_str)
        result = safe_json_loads(json_str)
        if result is None:
            print(f"[ERROR] JSON parse failed. Raw response:\n{result_str[:500]}...")
            raise ValueError("JSON解析失败，请稍后重试")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"分析失败: {str(e)}")

    success, level = check_and_deduct_review_with_level(user["user_id"])
    if not success:
        raise HTTPException(402, detail="扣减次数失败，请重试")

    can_export = (level == "premium")
    can_copy = (level == "premium")

    if req.record_id:
        summary = result.get("summary", {})
        update_interview_result(
            req.record_id,
            dialogue_text,
            dialogue_text,
            result.get("speaker_roles", {}),
            result.get("qa_pairs", []),
            can_export=can_export,
            can_copy=can_copy,
            summary=summary if summary else None
        )
        record_id = req.record_id
    else:
        summary = result.get("summary", {})
        record_id = save_text_interview_record(
            user_id=user["user_id"],
            raw_text=dialogue_text,
            full_text=dialogue_text,
            speaker_roles=result.get("speaker_roles", {}),
            qa_pairs=result.get("qa_pairs", []),
            extra_context=req.extra_context,
            can_export=can_export,
            can_copy=can_copy,
            title=req.title,
            summary=summary if summary else None
        )

    return {"success": True, "record_id": record_id, **result}

@router.delete("/api/interview/record/{record_id}")
async def delete_record(record_id: str, user: dict = Depends(get_current_user)):
    success = delete_interview_record(record_id, user["user_id"])
    if not success:
        raise HTTPException(404, "记录不存在或无权删除")
    return {"success": True, "message": "删除成功"}

@router.post("/api/feedback")
async def submit_feedback(req: FeedbackRequest, user: dict = Depends(get_current_user)):
    record = get_interview_record(req.record_id, user["user_id"])
    if not record:
        raise HTTPException(404, "记录不存在")
    add_feedback(req.record_id, req.qa_index, req.useful, user["user_id"])
    return {"success": True, "message": "反馈已收到"}


class UserFeedbackRequest(BaseModel):
    type: str
    content: str
    contact: Optional[str] = None


@router.post("/api/user/feedback")
async def submit_user_feedback(req: UserFeedbackRequest, user: dict = Depends(get_current_user)):
    db = get_db()
    feedback_id = len(db.get("user_feedbacks", {})) + 1
    feedback = {
        "id": feedback_id,
        "user_id": user["user_id"],
        "type": req.type,
        "content": req.content,
        "contact": req.contact,
        "reply": None,
        "created_at": datetime.now().isoformat()
    }
    if "user_feedbacks" not in db:
        db["user_feedbacks"] = {}
    db["user_feedbacks"][str(feedback_id)] = feedback
    save_db(db)
    return {"success": True, "message": "反馈已提交"}


@router.get("/api/user/feedback")
async def get_user_feedback(user: dict = Depends(get_current_user)):
    db = get_db()
    feedbacks = db.get("user_feedbacks", {})
    user_feedbacks = [v for k, v in feedbacks.items() if v["user_id"] == user["user_id"]]
    user_feedbacks.sort(key=lambda x: x["created_at"], reverse=True)
    return {"success": True, "data": user_feedbacks}


class PublicFeedbackRequest(BaseModel):
    name: str
    content: str


@router.post("/api/feedback/public")
async def submit_public_feedback(req: PublicFeedbackRequest, user: Optional[dict] = Depends(get_current_user_optional)):
    db = get_db()
    feedback_id = len(db.get("public_feedbacks", {})) + 1
    feedback = {
        "id": feedback_id,
        "user_id": user["user_id"] if user else None,
        "name": req.name,
        "content": req.content,
        "created_at": datetime.now().isoformat()
    }
    if "public_feedbacks" not in db:
        db["public_feedbacks"] = {}
    db["public_feedbacks"][str(feedback_id)] = feedback
    save_db(db)
    return {"success": True, "message": "反馈已提交"}


@router.get("/api/feedback/public")
async def get_public_feedbacks():
    db = get_db()
    feedbacks = db.get("public_feedbacks", {})
    all_feedbacks = sorted(feedbacks.values(), key=lambda x: x["created_at"], reverse=True)
    return {"success": True, "data": all_feedbacks[:50]}