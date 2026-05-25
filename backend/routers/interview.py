from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Body
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from auth import get_current_user, get_current_user_optional
from services.interview_service import recognize_audio_qwen, save_interview_record, update_interview_result, get_interview_records, save_text_interview_record, format_qa_pairs_to_dialogue, delete_interview_record, add_feedback, get_interview_record
from services.llm_service import call_doubao_llm, call_deepseek_llm, call_doubao_llm_async, call_deepseek_llm_async, call_deepseek_v4_flash, build_analysis_prompt, build_qa_analysis_prompt, call_deepseek_v4_flash_for_qa, analyze_dialogue_chunked
from services.user_service import get_user_info
from services.background_service import get_active_backgrounds
from services.quota_service import check_and_deduct_review_with_level, has_review_quota, refund_quota, create_pending_op, complete_pending_op, fail_pending_op
from services.tos_service import upload_to_oss, generate_presigned_url, generate_presigned_upload_url, build_object_key, download_from_oss, init_multipart_upload, generate_part_upload_url, complete_multipart_upload
from models import AnalyzeRequest, AnalyzeTextRequest
from config import TEMP_DIR
from utils.helpers import extract_json_from_text, safe_json_loads
from database import get_db
from db_operations import insert, get_all, update
import os
import uuid
import json
import subprocess
import re
import traceback
import aiofiles
import asyncio
from functools import partial

router = APIRouter()

class FeedbackRequest(BaseModel):
    record_id: str
    qa_index: int
    useful: bool

@router.post("/api/upload_and_recognize")
async def upload_and_recognize(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    loop = asyncio.get_event_loop()

    # 1. 文件格式验证
    allowed = [".mp3", ".mp4", ".m4a", ".aac", ".wav", ".amr", ".avi", ".aiff", ".flac", ".flv", ".mkv", ".mpeg", ".ogg", ".opus", ".webm", ".wma", ".wmv"]
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(400, "__CUTE__|format|文件格式不支持，请上传 MP3/M4A/AAC/WAV/FLAC 等主流音频格式")

    # 2. 流式保存临时文件（避免内存溢出）
    unique = f"{uuid.uuid4()}{ext}"
    file_path = os.path.join(TEMP_DIR, unique)
    try:
        with open(file_path, "wb") as buffer:
            while chunk := await file.read(1024 * 1024):  # 每次读取 1MB
                buffer.write(chunk)
    except Exception as e:
        raise HTTPException(500, f"保存临时文件失败: {str(e)}")

    # 3. 获取音频时长（秒）—— 多方法 fallback（异步执行）
    duration_sec = None
    error_msgs = []

    def _get_duration_sync(fp, fext):
        nonlocal error_msgs
        d = None
        msgs = []
        # 方法1: ffprobe
        try:
            cmd1 = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", fp]
            r1 = subprocess.run(cmd1, capture_output=True, text=True, timeout=10)
            if r1.returncode == 0 and r1.stdout.strip():
                return float(r1.stdout.strip())
        except:
            msgs.append("ffprobe 不可用")
        # 方法2: mutagen
        try:
            from mutagen import File as MutagenFile
            aud = MutagenFile(fp)
            if aud and hasattr(aud.info, 'length'):
                return aud.info.length
        except:
            msgs.append("mutagen 不可用")
        # 方法3: ffmpeg 兜底
        try:
            cmd3 = ["ffmpeg", "-i", fp, "-f", "null", "-"]
            r3 = subprocess.run(cmd3, capture_output=True, text=True, timeout=15)
            m = re.search(r"Duration: (\d{2}):(\d{2}):(\d{2}\.\d{2})", r3.stderr)
            if m:
                h, mn, s = m.groups()
                return int(h)*3600 + int(mn)*60 + float(s)
        except:
            msgs.append("ffmpeg 不可用")
        error_msgs = msgs
        return None

    duration_sec = await loop.run_in_executor(None, _get_duration_sync, file_path, ext)
    if duration_sec is None:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(400, detail=f"__CUTE__|duration_unknown|无法获取音频时长:\n" + "\n".join(error_msgs))

    duration_min = (int(duration_sec) + 59) // 60

    # 4. 检查用户是否有可用复盘次数以及最大时长限制
    from services.quota_service import get_user_max_review_duration, has_review_quota
    has_quota = await loop.run_in_executor(None, has_review_quota, user["user_id"])
    if not has_quota:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(402, detail="__CUTE__|no_quota|无可用复盘包")

    max_duration = await loop.run_in_executor(None, get_user_max_review_duration, user["user_id"])
    if max_duration == 0:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(402, detail="__CUTE__|no_quota|无可用的复盘包，请购买优惠套餐升级会员")
    if duration_min > max_duration:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(400, detail=f"__DURATION_EXCEEDED__|{max_duration}|{duration_min}|录音时长超出限制（最长{max_duration}分钟），当前录音约{duration_min}分钟")

    # 5. 先扣减配额，再执行付费操作（防止并发浪费 ASR 和 OSS 成本）
    benefit_type = "basic"
    is_premium = False
    success, level = await loop.run_in_executor(None, check_and_deduct_review_with_level, user["user_id"], duration_min)
    if not success:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(402, detail="__CUTE__|deduct_failed|扣减次数失败，请稍后重试")
    if level:
        benefit_type = level
        is_premium = (level == "premium")

    # 6. 创建 pending_op 兜底记录：配额已扣，若后续流程中断（worker OOM/502），
    #    定时清理任务会发现并自动退款
    pending_op_id = await loop.run_in_executor(None, create_pending_op,
        user["user_id"], "review", benefit_type, duration_min)

    # 7. 并行执行 OSS 上传 + Qwen3-ASR 识别（互不依赖，均读本地文件）
    async def _upload_and_asr():
        oss_task = loop.run_in_executor(None, upload_to_oss, file_path, file.filename, user["user_id"], "audio/review")
        asr_task = loop.run_in_executor(None, recognize_audio_qwen, file_path)
        oss_key, result = await asyncio.gather(oss_task, asr_task)
        return oss_key, result

    try:
        oss_key, result = await _upload_and_asr()
    except Exception as e:
        print(f"[ERROR] ASR failed: {e}")
        traceback.print_exc()
        await loop.run_in_executor(None, refund_quota, user["user_id"], benefit_type, duration_min)
        await loop.run_in_executor(None, fail_pending_op, pending_op_id)
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(500, "__CUTE__|asr_failed|语音识别服务异常，请稍后重试")

    oss_url = generate_presigned_url(oss_key) if oss_key else None
    if not oss_url or not oss_key or not result:
        await loop.run_in_executor(None, refund_quota, user["user_id"], benefit_type, duration_min)
        await loop.run_in_executor(None, fail_pending_op, pending_op_id)
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(500, "__CUTE__|asr_failed|语音识别失败，文件可能已损坏或格式不支持")

    try:
        record_id = await loop.run_in_executor(None, partial(save_interview_record,
            user["user_id"],
            file.filename,
            duration_min,
            oss_key,
            "",
            result.get("raw_text", ""),
            result.get("full_text", ""),
            benefit_type=benefit_type,
            can_export=is_premium,
            can_copy=is_premium
        ))
        # 流程正常完成，清除 pending_op
        await loop.run_in_executor(None, complete_pending_op, pending_op_id)
        if os.path.exists(file_path):
            os.remove(file_path)

        # 8. 启动超时兜底：ASR 成功后 30 分钟 analyze 还没完成，自动退还配额
        asyncio.create_task(_auto_refund_if_timeout(record_id, user["user_id"], benefit_type, duration_min))

        return {"success": True, "benefit_type": benefit_type, **result, "record_id": record_id}
    except Exception as e:
        await loop.run_in_executor(None, refund_quota, user["user_id"], benefit_type, duration_min)
        await loop.run_in_executor(None, fail_pending_op, pending_op_id)
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(500, f"__CUTE__|asr_failed|语音识别失败: {str(e)}")

def _mark_failed_sync(record_id: str):
    with get_db() as conn:
        update(conn, "interview_records", {"status": "failed"}, {"record_id": record_id})

async def _auto_refund_if_timeout(record_id: str, user_id: str, benefit_type: str, duration_min: int = None):
    """upload_and_recognize 成功后 30 分钟 analyze 还没完成，自动退还配额并标记失败"""
    await asyncio.sleep(1800)
    loop = asyncio.get_event_loop()
    record = await loop.run_in_executor(None, get_interview_record, record_id)
    if record and record.get("status") in ("pending", "analyzing"):
        print(f"[AUTO-REFUND] analyze timeout for record {record_id}, refunding quota and marking failed")
        await loop.run_in_executor(None, refund_quota, user_id, benefit_type, duration_min)
        await loop.run_in_executor(None, _mark_failed_sync, record_id)

def _set_analyzing_status(record_id: str):
    """同步函数：标记记录为正在分析（供 run_in_executor 调用）"""
    with get_db() as conn:
        update(conn, "interview_records", {"status": "analyzing"}, {"record_id": record_id})


@router.post("/api/analyze")
async def analyze(req: AnalyzeRequest, user: dict = Depends(get_current_user)):
    loop = asyncio.get_event_loop()
    record_id_for_error = req.record_id

    duration_min = None
    original_status = None
    try:
        # 如果有 record_id，直接从记录读取已扣减的 benefit_type（upload_and_recognize 时已扣）
        if req.record_id:
            record = await loop.run_in_executor(None, get_interview_record, req.record_id)
            if not record:
                raise HTTPException(404, detail="记录不存在")
            benefit_type = record.get("benefit_type", "basic")
            is_premium = record.get("can_export", False)
            original_status = record.get("status", "")
            if record.get("audio_duration"):
                duration_min = int(record["audio_duration"])
            # 从记录中获取 ASR 文本（用户继续复盘时不需要再传 dialogue_text）
            if not req.dialogue_text:
                req.dialogue_text = record.get("full_text") or record.get("raw_text") or ""
            # 标记为正在分析，其他标签页看到的是"正在分析中"而不是"继续复盘"
            await loop.run_in_executor(None, lambda: _set_analyzing_status(req.record_id))
        else:
            # 无 record_id（直接文本分析），先扣减配额
            has_quota = await loop.run_in_executor(None, has_review_quota, user["user_id"])
            if not has_quota:
                raise HTTPException(402, detail="__CUTE__|no_quota|无可用复盘包，请购买优惠套餐或升级会员")
            success, level = await loop.run_in_executor(None, check_and_deduct_review_with_level, user["user_id"])
            if not success:
                raise HTTPException(402, detail="__CUTE__|deduct_failed|扣减次数失败，请稍后重试")
            is_premium = (level == "premium")
            benefit_type = level if level else "basic"

            # 创建 pending_op 兜底：配额已扣，若后续流程中断则定时任务自动退款
            pending_op_id = await loop.run_in_executor(None, create_pending_op,
                user["user_id"], "review", benefit_type)

            # 扣完配额立即创建 pending 记录作为兜底（用户刷新页面后数据不会丢）
            req.record_id = await loop.run_in_executor(None, lambda: save_text_interview_record(
                user_id=user["user_id"], raw_text="", full_text="",
                speaker_roles={}, qa_pairs=[], title=req.title if req.title else "手动复盘",
                can_export=is_premium, can_copy=is_premium, benefit_type=benefit_type
            ))
            record_id_for_error = req.record_id
            await loop.run_in_executor(None, complete_pending_op, pending_op_id)
            # 标记为正在分析
            await loop.run_in_executor(None, lambda: _set_analyzing_status(req.record_id))
            # 启动超时兜底：30 分钟后 analyze 还没完成，自动退还配额
            asyncio.create_task(_auto_refund_if_timeout(req.record_id, user["user_id"], benefit_type))

        backgrounds = await loop.run_in_executor(None, get_active_backgrounds, user["user_id"])
        resume_text = backgrounds.get("resume", "")
        project_text = "\n".join(backgrounds.get("projects", []))
        if len(project_text) > 1000:
            project_text = project_text[:1000] + "\n\n...(项目内容已省略)...\n\n"

        # 支持 qa_pairs 输入：结构化 QA 对直接传给 LLM，无需提取问答对
        dialogue = req.dialogue_text
        qa_source = False
        if req.qa_pairs:
            qa_source = True
            dialogue = format_qa_pairs_to_dialogue(req.qa_pairs)
        if not dialogue:
            raise HTTPException(400, detail="__CUTE__|empty_input|请输入面试对话或问答对")

        # LLM 调用：录音复盘用对话文本 prompt，手动面经用结构化 QA prompt
        last_error = None
        result = None
        for attempt in range(3):
            try:
                if qa_source:
                    prompt = build_qa_analysis_prompt(req.qa_pairs, resume_text, project_text)
                    result_str = await call_deepseek_v4_flash_for_qa(prompt)
                else:
                    prompt = build_analysis_prompt(dialogue, resume_text, project_text)
                    result_str = await call_deepseek_v4_flash(prompt)
                json_str = extract_json_from_text(result_str)
                result = safe_json_loads(json_str)
                if result is None:
                    print(f"[RETRY] JSON parse failed attempt {attempt+1}/3, len={len(result_str)}")
                    raise ValueError("JSON解析失败")
                break
            except HTTPException:
                raise
            except Exception as e:
                last_error = e
                print(f"[RETRY] LLM call failed attempt {attempt+1}/3: {str(e)[:100]}")
                if attempt < 2:
                    await asyncio.sleep(2)

        if result is None:
            if original_status == "pending":
                await loop.run_in_executor(None, update_interview_result, req.record_id, "", "", {}, [], "pending")
                raise HTTPException(500, f"__CUTE__|analysis_retryable|复盘分析遇到小问题，可继续复盘重试: {str(last_error)[:100]}")
            await loop.run_in_executor(None, refund_quota, user["user_id"], benefit_type, duration_min)
            if req.record_id:
                await loop.run_in_executor(None, update_interview_result, req.record_id, "", "", {}, [], "failed")
            raise HTTPException(500, f"__CUTE__|analysis_failed|复盘分析多次重试后失败: {str(last_error)[:100]}")

        if req.record_id:
            try:
                update_interview_result(
                    req.record_id,
                    dialogue,
                    dialogue,
                    result.get("speaker_roles", {}),
                    result.get("qa_pairs", []),
                    summary=result.get("summary"),
                    can_export=is_premium,
                    can_copy=is_premium,
                    benefit_type=benefit_type
                )
            except Exception as e:
                print(f"[ERROR] 保存复盘记录失败: {e}, record_id={req.record_id}")

        return {"success": True, "record_id": req.record_id, "benefit_type": benefit_type, **result}
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] analyze 意外异常: {e}")
        traceback.print_exc()
        if record_id_for_error:
            try:
                await loop.run_in_executor(None, _mark_failed_sync, record_id_for_error)
            except:
                pass
        raise HTTPException(500, f"__CUTE__|analysis_failed|分析过程出现意外: {str(e)[:100]}")

@router.get("/api/interview/list")
async def list_interviews(page: int = 1, page_size: int = 20, user: dict = Depends(get_current_user)):
    records, total = get_interview_records(user["user_id"], page, page_size)
    return {"success": True, "records": records, "total": total, "page": page, "page_size": page_size}

@router.post("/api/interview/reset_stuck")
async def reset_stuck_records(user: dict = Depends(get_current_user)):
    """重置当前用户所有卡在 analyzing 状态的记录为 pending，供前端手动点击继续复盘"""
    with get_db() as conn:
        stuck = get_all(conn, "interview_records",
                         condition_expr="user_id = %s AND status = 'analyzing' AND deleted != 1",
                         condition_values=[user["user_id"]])
        for rec in stuck:
            update(conn, "interview_records", {"status": "pending"}, {"record_id": rec["record_id"]})
    return {"success": True, "reset_count": len(stuck)}

@router.post("/api/analyze_text")
async def analyze_text(req: AnalyzeTextRequest, user: dict = Depends(get_current_user)):
    loop = asyncio.get_event_loop()
    has_quota = await loop.run_in_executor(None, has_review_quota, user["user_id"])
    if not has_quota:
        raise HTTPException(402, detail="__CUTE__|no_quota|无可用复盘包，请购买")

    # 先扣减配额，再调用付费的 LLM
    success, level = await loop.run_in_executor(None, check_and_deduct_review_with_level, user["user_id"])
    if not success:
        raise HTTPException(402, detail="__CUTE__|deduct_failed|扣减次数失败，请重试")

    is_premium = (level == "premium")
    benefit_type = level if level else "basic"

    # 创建 pending_op 兜底：配额已扣，若 LLM 调用中断则定时任务自动退款
    pending_op_id = await loop.run_in_executor(None, create_pending_op,
        user["user_id"], "review", benefit_type)

    backgrounds = await loop.run_in_executor(None, get_active_backgrounds, user["user_id"])
    resume_text = backgrounds.get("resume", "")
    project_text = "\n".join(backgrounds.get("projects", []))
    if len(project_text) > 1000:
        project_text = project_text[:1000] + "\n\n...(项目内容已省略)...\n\n"

    dialogue_text = format_qa_pairs_to_dialogue(req.qa_pairs)

    prompt = build_analysis_prompt(dialogue_text, resume_text, project_text)
    try:
        result_str = await loop.run_in_executor(None, call_doubao_llm, prompt)
        json_str = extract_json_from_text(result_str)
        result = safe_json_loads(json_str)
        if result is None:
            print(f"[ERROR] JSON parse failed. Raw response len={len(result_str)}, last 200 chars:\n{result_str[-200:]}")
            raise ValueError("JSON解析失败，请稍后重试")
    except HTTPException:
        raise
    except Exception as e:
        await loop.run_in_executor(None, refund_quota, user["user_id"], benefit_type)
        await loop.run_in_executor(None, fail_pending_op, pending_op_id)
        raise HTTPException(500, f"__CUTE__|analysis_failed|分析失败: {str(e)}")

    if req.record_id:
        await loop.run_in_executor(None, lambda: update_interview_result(
            req.record_id,
            dialogue_text,
            dialogue_text,
            result.get("speaker_roles", {}),
            result.get("qa_pairs", []),
            summary=result.get("summary"),
            can_export=is_premium,
            can_copy=is_premium,
            benefit_type=benefit_type
        ))
        record_id = req.record_id
    else:
        record_id = await loop.run_in_executor(None, lambda: save_text_interview_record(
            user_id=user["user_id"],
            raw_text=dialogue_text,
            full_text=dialogue_text,
            speaker_roles=result.get("speaker_roles", {}),
            qa_pairs=result.get("qa_pairs", []),
            title=req.title,
            summary=result.get("summary") or None,
            can_export=is_premium,
            can_copy=is_premium,
            benefit_type=benefit_type
        ))

    await loop.run_in_executor(None, complete_pending_op, pending_op_id)
    return {"success": True, "record_id": record_id, "benefit_type": benefit_type, **result}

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
    with get_db() as conn:
        feedback_data = {
            "user_id": user["user_id"],
            "type": req.type,
            "content": req.content,
            "contact": req.contact,
            "reply": None,
            "created_at": datetime.now()
        }
        insert(conn, "user_feedbacks", feedback_data)
    return {"success": True, "message": "反馈已提交"}


@router.get("/api/user/feedback")
async def get_user_feedback(user: dict = Depends(get_current_user)):
    with get_db() as conn:
        feedbacks = get_all(conn, "user_feedbacks", {"user_id": user["user_id"]})
        # 按创建时间倒序排列
        feedbacks = sorted(feedbacks, key=lambda x: x["created_at"], reverse=True)
        # 转换 datetime 为字符串
        for f in feedbacks:
            if f.get("created_at"):
                f["created_at"] = f["created_at"].isoformat()
    return {"success": True, "data": feedbacks}


class GetUploadUrlRequest(BaseModel):
    filename: str
    content_type: str = "application/octet-stream"

class ConfirmUploadRequest(BaseModel):
    object_key: str
    original_filename: str

@router.post("/api/upload/get_upload_url")
async def get_upload_url(req: GetUploadUrlRequest, user: dict = Depends(get_current_user)):
    """获取直传 OSS 的 presigned PUT URL（音频文件）"""
    object_key = build_object_key(req.filename, user_id=user["user_id"], directory="audio/review")
    upload_url = generate_presigned_upload_url(object_key, expires=3600, content_type=req.content_type)
    if not upload_url:
        raise HTTPException(500, "生成上传链接失败")
    return {"success": True, "upload_url": upload_url, "object_key": object_key}

class InitMultipartRequest(BaseModel):
    filename: str
    content_type: str = "application/octet-stream"

@router.post("/api/upload/init_multipart")
async def api_init_multipart(req: InitMultipartRequest, user: dict = Depends(get_current_user)):
    object_key = build_object_key(req.filename, user_id=user["user_id"], directory="audio/review")
    upload_id = init_multipart_upload(object_key)
    if not upload_id:
        raise HTTPException(500, "初始化分片上传失败")
    return {"success": True, "object_key": object_key, "upload_id": upload_id}

class UploadPartRequest(BaseModel):
    object_key: str
    upload_id: str
    part_number: int

@router.post("/api/upload/upload_part")
async def api_upload_part(req: UploadPartRequest, user: dict = Depends(get_current_user)):
    upload_url = generate_part_upload_url(req.object_key, req.upload_id, req.part_number)
    if not upload_url:
        raise HTTPException(500, "生成分片上传链接失败")
    return {"success": True, "upload_url": upload_url}

class CompleteMultipartRequest(BaseModel):
    object_key: str
    upload_id: str
    parts: list

@router.post("/api/upload/complete_multipart")
async def api_complete_multipart(req: CompleteMultipartRequest, user: dict = Depends(get_current_user)):
    ok = complete_multipart_upload(req.object_key, req.upload_id, req.parts)
    if not ok:
        raise HTTPException(500, "合并分片失败")
    return {"success": True, "object_key": req.object_key}

@router.post("/api/upload/confirm_upload")
async def confirm_upload(req: ConfirmUploadRequest, user: dict = Depends(get_current_user)):
    """客户端直传 OSS 成功后，从 OSS 下载文件并执行 ASR 识别"""
    loop = asyncio.get_event_loop()

    ext = os.path.splitext(req.original_filename)[1].lower()
    allowed = [".mp3", ".mp4", ".m4a", ".aac", ".wav", ".amr", ".avi", ".aiff", ".flac", ".flv", ".mkv", ".mpeg", ".ogg", ".opus", ".webm", ".wma", ".wmv"]
    if ext not in allowed:
        raise HTTPException(400, "__CUTE__|format|文件格式不支持")

    unique = f"{uuid.uuid4()}{ext}"
    file_path = os.path.join(TEMP_DIR, unique)

    try:
        downloaded = download_from_oss(req.object_key, file_path)
        if not downloaded:
            raise HTTPException(500, "从 OSS 下载文件失败")
    except Exception as e:
        raise HTTPException(500, f"下载文件失败: {str(e)}")

    from services.interview_service import recognize_audio_qwen

    duration_sec = None
    error_msgs = []

    def _get_duration_sync(fp, fext):
        nonlocal error_msgs
        d = None
        msgs = []
        try:
            cmd1 = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", fp]
            r1 = subprocess.run(cmd1, capture_output=True, text=True, timeout=10)
            if r1.returncode == 0 and r1.stdout.strip():
                return float(r1.stdout.strip())
        except:
            msgs.append("ffprobe 不可用")
        try:
            from mutagen import File as MutagenFile
            aud = MutagenFile(fp)
            if aud and hasattr(aud.info, 'length'):
                return aud.info.length
        except:
            msgs.append("mutagen 不可用")
        try:
            cmd3 = ["ffmpeg", "-i", fp, "-f", "null", "-"]
            r3 = subprocess.run(cmd3, capture_output=True, text=True, timeout=15)
            m = re.search(r"Duration: (\d{2}):(\d{2}):(\d{2}\.\d{2})", r3.stderr)
            if m:
                h, mn, s = m.groups()
                return int(h)*3600 + int(mn)*60 + float(s)
        except:
            msgs.append("ffmpeg 不可用")
        error_msgs = msgs
        return None

    duration_sec = await loop.run_in_executor(None, _get_duration_sync, file_path, ext)
    if duration_sec is None:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(400, detail=f"__CUTE__|duration_unknown|无法获取音频时长:\n" + "\n".join(error_msgs))

    duration_min = (int(duration_sec) + 59) // 60

    from services.quota_service import get_user_max_review_duration, has_review_quota
    has_quota = await loop.run_in_executor(None, has_review_quota, user["user_id"])
    if not has_quota:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(402, detail="__CUTE__|no_quota|无可用复盘包")

    max_duration = await loop.run_in_executor(None, get_user_max_review_duration, user["user_id"])
    if max_duration == 0:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(402, detail="__CUTE__|no_quota|无可用的复盘包，请购买优惠套餐升级会员")
    if duration_min > max_duration:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(400, detail=f"__DURATION_EXCEEDED__|{max_duration}|{duration_min}|录音时长超出限制（最长{max_duration}分钟），当前录音约{duration_min}分钟")

    benefit_type = "basic"
    is_premium = False
    success, level = await loop.run_in_executor(None, check_and_deduct_review_with_level, user["user_id"], duration_min)
    if not success:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(402, detail="__CUTE__|deduct_failed|扣减次数失败，请稍后重试")
    if level:
        benefit_type = level
        is_premium = (level == "premium")

    pending_op_id = await loop.run_in_executor(None, create_pending_op,
        user["user_id"], "review", benefit_type, duration_min)

    try:
        result = await loop.run_in_executor(None, recognize_audio_qwen, file_path)
    except Exception as e:
        print(f"[ERROR] ASR failed: {e}")
        traceback.print_exc()
        await loop.run_in_executor(None, refund_quota, user["user_id"], benefit_type, duration_min)
        await loop.run_in_executor(None, fail_pending_op, pending_op_id)
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(500, "__CUTE__|asr_failed|语音识别服务异常，请稍后重试")

    oss_url = generate_presigned_url(req.object_key, expires=604800) if req.object_key else None
    if not result:
        await loop.run_in_executor(None, refund_quota, user["user_id"], benefit_type, duration_min)
        await loop.run_in_executor(None, fail_pending_op, pending_op_id)
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(500, "__CUTE__|asr_failed|语音识别失败，文件可能已损坏或格式不支持")

    try:
        record_id = await loop.run_in_executor(None, partial(save_interview_record,
            user["user_id"],
            req.original_filename,
            duration_min,
            req.object_key,
            "",
            result.get("raw_text", ""),
            result.get("full_text", ""),
            benefit_type=benefit_type,
            can_export=is_premium,
            can_copy=is_premium
        ))
        await loop.run_in_executor(None, complete_pending_op, pending_op_id)
        if os.path.exists(file_path):
            os.remove(file_path)

        asyncio.create_task(_auto_refund_if_timeout(record_id, user["user_id"], benefit_type, duration_min))

        return {"success": True, "benefit_type": benefit_type, **result, "record_id": record_id}
    except Exception as e:
        await loop.run_in_executor(None, refund_quota, user["user_id"], benefit_type, duration_min)
        await loop.run_in_executor(None, fail_pending_op, pending_op_id)
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(500, f"__CUTE__|asr_failed|语音识别失败: {str(e)}")


from services.task_manager import create_task, publish_progress
from services.tos_service import upload_to_oss, generate_presigned_url
from services.quota_service import has_review_quota, check_and_deduct_review_with_level, refund_quota
from services.background_service import get_active_backgrounds
from utils.helpers import extract_json_from_text, safe_json_loads


@router.post("/api/upload_and_analyze_async")
async def upload_and_analyze_async(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    """异步上传并分析：立即返回 task_id，通过 SSE 推送进度"""
    temp_dir = TEMP_DIR
    os.makedirs(temp_dir, exist_ok=True)
    file_ext = os.path.splitext(file.filename)[1]
    temp_path = os.path.join(temp_dir, f"{uuid.uuid4()}{file_ext}")

    async with aiofiles.open(temp_path, 'wb') as f:
        content = await file.read()
        await f.write(content)

    task_id = create_task()
    await publish_progress(task_id, 5, "文件已接收，开始处理...")

    # 先扣减配额，再启动后台任务（防止并发浪费 ASR 和 LLM 成本）
    success, level = check_and_deduct_review_with_level(user["user_id"])
    benefit_type = level if level else "basic"
    if not success:
        await publish_progress(task_id, 0, error="扣减次数失败，暂无可用复盘包")
        return {"success": False, "task_id": task_id, "message": "扣减次数失败"}

    asyncio.create_task(_background_process(temp_path, file.filename, user["user_id"], task_id, benefit_type, level == "premium"))

    return {"success": True, "task_id": task_id, "message": "任务已提交"}


@router.post("/api/analyze_async")
async def analyze_async(req: AnalyzeRequest, user: dict = Depends(get_current_user)):
    """异步分析：立即返回 task_id，通过 SSE 推送进度"""
    if not has_review_quota(user["user_id"]):
        raise HTTPException(402, detail="__CUTE__|no_quota|无可用复盘包，请购买优惠套餐或升级会员")

    task_id = create_task()
    await publish_progress(task_id, 5, "开始分析...")

    asyncio.create_task(_background_analyze(req, user["user_id"], task_id))

    return {"success": True, "task_id": task_id, "message": "分析任务已提交"}


async def _background_analyze(req: AnalyzeRequest, user_id: str, task_id: str):
    """后台分析任务"""
    benefit_type = None
    duration_min_bg = None
    try:
        # 1. 获取背景资料
        await publish_progress(task_id, 15, "正在获取用户背景资料...")
        backgrounds = await asyncio.get_event_loop().run_in_executor(
            None, get_active_backgrounds, user_id
        )
        resume_text = backgrounds.get("resume", "")
        project_text = "\n".join(backgrounds.get("projects", []))

        # 2. LLM 分析（分块提取，不再截断）
        dialogue = req.dialogue_text

        # 3. 先扣减配额，再调用付费的 LLM
        if getattr(req, 'record_id', None):
            bg_rec = get_interview_record(req.record_id)
            if bg_rec and bg_rec.get("audio_duration"):
                duration_min_bg = int(bg_rec["audio_duration"])
        success, level = check_and_deduct_review_with_level(user_id, duration_min_bg)
        benefit_type = level if level else "basic"
        if not success:
            await publish_progress(task_id, 0, error="扣减次数失败，请稍后重试")
            return

        # 4. LLM 分析（分块提取+统一评分）
        await publish_progress(task_id, 30, "正在分析面试内容...")
        analysis = await analyze_dialogue_chunked(dialogue, resume_text, project_text)

        # 5. 解析结果
        await publish_progress(task_id, 80, "正在生成复盘报告...")
        if not analysis or not analysis.get("qa_pairs"):
            refund_quota(user_id, benefit_type, duration_min_bg)
            await publish_progress(task_id, 0, error="AI分析结果解析失败，请稍后重试")
            return

        # 6. 保存结果
        if req.record_id:
            update_interview_result(
                req.record_id,
                req.dialogue_text,
                req.dialogue_text,
                analysis.get("speaker_roles", {}),
                analysis.get("qa_pairs", []),
                summary=analysis.get("summary"),
                can_export=(level == "premium"),
                can_copy=(level == "premium"),
                benefit_type=benefit_type
            )

        await publish_progress(task_id, 100, "分析完成！", result={
            "record_id": req.record_id,
            "benefit_type": benefit_type,
            "analysis": analysis
        })

    except Exception as e:
        if benefit_type:
            refund_quota(user_id, benefit_type, duration_min_bg)
        import traceback
        traceback.print_exc()
        error_msg = str(e)[:200]
        await publish_progress(task_id, 0, error=f"分析失败: {error_msg}")


async def _background_process(file_path: str, filename: str, user_id: str, task_id: str, benefit_type: str = "basic", is_premium: bool = False):
    """后台处理任务（配额已在前置步骤扣减）"""
    try:
        # 1. 并行上传原始音频到 OSS + Qwen3-ASR 识别
        await publish_progress(task_id, 10, "正在上传录音文件并识别...")
        oss_task = asyncio.get_event_loop().run_in_executor(
            None, upload_to_oss, file_path, filename, user_id, "audio/review"
        )
        asr_task = asyncio.get_event_loop().run_in_executor(
            None, recognize_audio_qwen, file_path
        )
        oss_key, result = await asyncio.gather(oss_task, asr_task)
        oss_url = generate_presigned_url(oss_key) if oss_key else None
        if not oss_url or not oss_key:
            refund_quota(user_id, benefit_type)
            await publish_progress(task_id, 0, error="文件上传失败")
            return
        dialogue_text = result.get("full_text", result.get("raw_text", ""))

        # 3. 保存初步记录
        record_id = save_interview_record(
            user_id=user_id,
            audio_filename=filename,
            audio_duration=0,
            oss_url=oss_key,
            asr_task_id="",
            raw_text=result.get("raw_text", ""),
            full_text=dialogue_text
        )

        # 4. LLM 分析
        await publish_progress(task_id, 50, "语音识别完成，正在分析面试内容（约1-2分钟）...")
        backgrounds = await asyncio.get_event_loop().run_in_executor(
            None, get_active_backgrounds, user_id
        )
        resume_text = backgrounds.get("resume", "")
        project_text = "\n".join(backgrounds.get("projects", []))

        await publish_progress(task_id, 60, "专家正在分析回答质量...")
        analysis = await analyze_dialogue_chunked(dialogue_text, resume_text, project_text)

        await publish_progress(task_id, 80, "正在生成复盘报告...")
        if not analysis or not analysis.get("qa_pairs"):
            refund_quota(user_id, benefit_type)
            await publish_progress(task_id, 0, error="AI分析结果解析失败，请稍后重试")
            return

        # 5. 保存结果
        update_interview_result(
            record_id,
            dialogue_text,
            dialogue_text,
            analysis.get("speaker_roles", {}),
            analysis.get("qa_pairs", []),
            summary=analysis.get("summary"),
            can_export=is_premium,
            can_copy=is_premium,
            benefit_type=benefit_type
        )

        # 6. 清理临时文件
        if os.path.exists(file_path):
            os.remove(file_path)

        await publish_progress(task_id, 100, "分析完成！", result={
            "record_id": record_id,
            "benefit_type": benefit_type,
            "analysis": analysis
        })

    except Exception as e:
        refund_quota(user_id, benefit_type)
        import traceback
        traceback.print_exc()
        error_msg = str(e)
        # Limit error message length
        if len(error_msg) > 200:
            error_msg = error_msg[:200]
        await publish_progress(task_id, 0, error=f"处理失败: {error_msg}")
        if os.path.exists(file_path):
            os.remove(file_path)


class PublicFeedbackRequest(BaseModel):
    name: str
    content: str


@router.post("/api/feedback/public")
async def submit_public_feedback(req: PublicFeedbackRequest, user: Optional[dict] = Depends(get_current_user_optional)):
    with get_db() as conn:
        feedback_data = {
            "user_id": user["user_id"] if user else None,
            "name": req.name,
            "content": req.content,
            "created_at": datetime.now()
        }
        insert(conn, "public_feedbacks", feedback_data)
    return {"success": True, "message": "反馈已提交"}


@router.get("/api/feedback/public")
async def get_public_feedbacks():
    with get_db() as conn:
        # 获取所有公开反馈，按创建时间倒序，取前50条
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM public_feedbacks 
            ORDER BY created_at DESC 
            LIMIT 50
        """)
        feedbacks = cursor.fetchall()
        # 转换 datetime 为字符串
        for f in feedbacks:
            if f.get("created_at"):
                f["created_at"] = f["created_at"].isoformat()
    return {"success": True, "data": feedbacks}