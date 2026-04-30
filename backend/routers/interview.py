from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Body
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from auth import get_current_user, get_current_user_optional
from services.interview_service import recognize_audio_with_url, recognize_audio_fast, save_interview_record, update_interview_result, get_interview_records, save_text_interview_record, format_qa_pairs_to_dialogue, delete_interview_record, add_feedback, get_interview_record
from services.llm_service import call_doubao_llm, call_deepseek_llm, call_doubao_llm_async, call_deepseek_llm_async, call_deepseek_v4_flash, build_analysis_prompt
from services.audio_text_cleaner import correct_asr_text
from services.user_service import get_user_info
from services.background_service import get_active_backgrounds
from services.quota_service import check_and_deduct_review_with_level, has_review_quota
from services.tos_service import upload_to_tos, generate_presigned_url
from models import AnalyzeRequest, AnalyzeTextRequest
from config import TEMP_DIR
from utils.helpers import extract_json_from_text, safe_json_loads
from database import get_db
from db_operations import insert, get_all
import os
import uuid
import json
import subprocess
import re
import traceback
import aiofiles
import asyncio

router = APIRouter()

def compress_audio(input_path: str) -> str:
    """用 ffmpeg 压缩音频为 单声道16kHz 192kbps MP3，供豆包极速版 ASR 使用"""
    output_path = input_path.rsplit('.', 1)[0] + '_compressed.mp3'
    try:
        cmd = ['ffmpeg', '-y', '-i', input_path, '-ar', '16000', '-ac', '1', '-b:a', '192k', output_path]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode == 0 and os.path.exists(output_path):
            print(f"[INFO] 音频压缩成功: {output_path}")
            return output_path
        else:
            print(f"[WARN] ffmpeg 压缩失败, 使用原始文件: {result.stderr[:200]}")
            return input_path
    except Exception as e:
        print(f"[WARN] 音频压缩异常, 使用原始文件: {e}")
        return input_path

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

    # 5. 通过检查后，压缩音频再上传到 TOS（上传压缩后的文件）
    loop = asyncio.get_event_loop()
    compressed_path = compress_audio(file_path)
    upload_filename = os.path.splitext(file.filename)[0] + '.mp3' if compressed_path != file_path else file.filename
    tos_key = await loop.run_in_executor(None, upload_to_tos, compressed_path, upload_filename, user["user_id"], "audio/review")
    tos_url = generate_presigned_url(tos_key) if tos_key else None
    print(f"[DEBUG] upload: tos_key={tos_key}, tos_url={tos_url}, compressed={compressed_path != file_path}")
    # 清理压缩文件
    if compressed_path != file_path and os.path.exists(compressed_path):
        os.remove(compressed_path)
    if not tos_url or not tos_key:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(500, "文件上传失败")

    # 6. 调用豆包极速版 ASR 识别（一次请求返回结果，无需轮询）
    try:
        result = await loop.run_in_executor(None, recognize_audio_fast, tos_url)
        result["full_text"] = correct_asr_text(result.get("full_text", ""))
        result["raw_text"] = correct_asr_text(result.get("raw_text", ""))
        record_id = save_interview_record(
            user_id=user["user_id"],
            audio_filename=file.filename,
            audio_duration=duration_min,
            tos_url=tos_key,  # 保存 object_key，而不是签名 URL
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

    loop = asyncio.get_event_loop()
    backgrounds = await loop.run_in_executor(None, get_active_backgrounds, user["user_id"])
    resume_text = backgrounds.get("resume", "")
    project_text = "\n".join(backgrounds.get("projects", []))
    dialogue = req.dialogue_text
    if len(dialogue) > 25000:
        dialogue = dialogue[:5000] + "\n\n...(中间内容已省略)...\n\n" + dialogue[-5000:]
    prompt = build_analysis_prompt(dialogue, resume_text, project_text, req.extra_context)
    try:
        result_str = await call_deepseek_v4_flash(prompt)
        json_str = extract_json_from_text(result_str)
        result = safe_json_loads(json_str)
        if result is None:
            print(f"[ERROR] JSON parse failed. Raw response len={len(result_str)}, last 200 chars:\n{result_str[-200:]}")
            raise ValueError("JSON解析失败，请稍后重试")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"复盘分析失败: {str(e)}")

    success, level = check_and_deduct_review_with_level(user["user_id"])
    if not success:
        raise HTTPException(402, detail="扣减次数失败，请稍后重试")

    is_premium = (level == "premium")
    benefit_type = level if level else "basic"

    if req.record_id:
        try:
            update_interview_result(
                req.record_id,
                req.dialogue_text,
                req.dialogue_text,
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

@router.get("/api/interview/list")
async def list_interviews(limit: int = 10, user: dict = Depends(get_current_user)):
    records = get_interview_records(user["user_id"], limit)
    return {"success": True, "records": records}

@router.post("/api/analyze_text")
async def analyze_text(req: AnalyzeTextRequest, user: dict = Depends(get_current_user)):
    if not has_review_quota(user["user_id"]):
        raise HTTPException(402, detail="无可用复盘包，请购买")

    loop = asyncio.get_event_loop()

    backgrounds = await loop.run_in_executor(None, get_active_backgrounds, user["user_id"])
    resume_text = backgrounds.get("resume", "")
    project_text = "\n".join(backgrounds.get("projects", []))

    dialogue_text = format_qa_pairs_to_dialogue(req.qa_pairs)
    if len(dialogue_text) > 25000:
        dialogue_text = dialogue_text[:5000] + "\n\n...(中间内容已省略)...\n\n" + dialogue_text[-5000:]

    prompt = build_analysis_prompt(dialogue_text, resume_text, project_text, req.extra_context)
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
        raise HTTPException(500, f"分析失败: {str(e)}")

    success, level = check_and_deduct_review_with_level(user["user_id"])
    if not success:
        raise HTTPException(402, detail="扣减次数失败，请重试")

    is_premium = (level == "premium")
    benefit_type = level if level else "basic"

    if req.record_id:
        update_interview_result(
            req.record_id,
            dialogue_text,
            dialogue_text,
            result.get("speaker_roles", {}),
            result.get("qa_pairs", []),
            summary=result.get("summary"),
            can_export=is_premium,
            can_copy=is_premium,
            benefit_type=benefit_type
        )
        record_id = req.record_id
    else:
        record_id = save_text_interview_record(
            user_id=user["user_id"],
            raw_text=dialogue_text,
            full_text=dialogue_text,
            speaker_roles=result.get("speaker_roles", {}),
            qa_pairs=result.get("qa_pairs", []),
            extra_context=req.extra_context,
            title=req.title,
            summary=result.get("summary") or None,
            can_export=is_premium,
            can_copy=is_premium,
            benefit_type=benefit_type
        )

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


from services.task_manager import create_task, publish_progress
from services.tos_service import upload_to_tos, generate_presigned_url
from services.quota_service import has_review_quota, check_and_deduct_review_with_level
from services.background_service import get_active_backgrounds
from utils.helpers import extract_json_from_text, safe_json_loads


@router.post("/api/upload_and_analyze_async")
async def upload_and_analyze_async(file: UploadFile = File(...), extra_context: str = "", user: dict = Depends(get_current_user)):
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

    asyncio.create_task(_background_process(temp_path, file.filename, extra_context, user["user_id"], task_id))

    return {"success": True, "task_id": task_id, "message": "任务已提交"}


@router.post("/api/analyze_async")
async def analyze_async(req: AnalyzeRequest, user: dict = Depends(get_current_user)):
    """异步分析：立即返回 task_id，通过 SSE 推送进度"""
    if not has_review_quota(user["user_id"]):
        raise HTTPException(402, detail="无可用复盘包，请购买优惠套餐或升级会员")

    task_id = create_task()
    await publish_progress(task_id, 5, "开始分析...")

    asyncio.create_task(_background_analyze(req, user["user_id"], task_id))

    return {"success": True, "task_id": task_id, "message": "分析任务已提交"}


async def _background_analyze(req: AnalyzeRequest, user_id: str, task_id: str):
    """后台分析任务"""
    try:
        # 1. 获取背景资料
        await publish_progress(task_id, 15, "正在获取用户背景资料...")
        backgrounds = await asyncio.get_event_loop().run_in_executor(
            None, get_active_backgrounds, user_id
        )
        resume_text = backgrounds.get("resume", "")
        project_text = "\n".join(backgrounds.get("projects", []))

        # 2. 截断长文本
        dialogue = req.dialogue_text
        if len(dialogue) > 25000:
            dialogue = dialogue[:5000] + "\n\n...(中间内容已省略)...\n\n" + dialogue[-5000:]

        # 3. LLM 分析
        await publish_progress(task_id, 30, "正在分析面试内容...")
        prompt = build_analysis_prompt(dialogue, resume_text, project_text, req.extra_context)
        result_str = await call_deepseek_llm_async(prompt)

        # 4. 解析结果
        await publish_progress(task_id, 80, "正在生成复盘报告...")
        json_str = extract_json_from_text(result_str)
        analysis = safe_json_loads(json_str)
        if analysis is None:
            await publish_progress(task_id, 0, error="AI分析结果解析失败，请稍后重试")
            return

        # 5. 保存结果
        success, level = check_and_deduct_review_with_level(user_id)
        benefit_type = level if level else "basic"
        if success and req.record_id:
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
        import traceback
        traceback.print_exc()
        error_msg = str(e)[:200]
        await publish_progress(task_id, 0, error=f"分析失败: {error_msg}")


async def _background_process(file_path: str, filename: str, extra_context: str, user_id: str, task_id: str):
    """后台处理任务"""
    try:
        # 1. 压缩音频
        compressed_path = compress_audio(file_path)
        upload_filename = os.path.splitext(filename)[0] + '.mp3' if compressed_path != file_path else filename

        # 2. 上传压缩后的音频到 TOS
        await publish_progress(task_id, 10, "正在上传录音文件...")
        tos_key = await asyncio.get_event_loop().run_in_executor(
            None, upload_to_tos, compressed_path, upload_filename, user_id, "audio/review"
        )
        tos_url = generate_presigned_url(tos_key) if tos_key else None
        # 清理压缩文件
        if compressed_path != file_path and os.path.exists(compressed_path):
            os.remove(compressed_path)
        if not tos_url or not tos_key:
            await publish_progress(task_id, 0, error="文件上传失败")
            return

        # 3. 豆包极速版 ASR 识别（一次请求返回结果）
        await publish_progress(task_id, 25, "正在进行语音识别...")
        result = await asyncio.get_event_loop().run_in_executor(
            None, recognize_audio_fast, tos_url
        )
        result["full_text"] = correct_asr_text(result.get("full_text", ""))
        result["raw_text"] = correct_asr_text(result.get("raw_text", ""))
        dialogue_text = result.get("full_text", result.get("raw_text", ""))

        # 3. 保存初步记录
        record_id = save_interview_record(
            user_id=user_id,
            audio_filename=filename,
            audio_duration=0,
            tos_url=tos_key,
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

        # 对长文本进行截断（保留前后文）
        if len(dialogue_text) > 25000:
            dialogue_text = dialogue_text[:4000] + "\n\n...(中间内容已省略，保留关键部分)...\n\n" + dialogue_text[-4000:]

        prompt = build_analysis_prompt(dialogue_text, resume_text, project_text, extra_context)

        await publish_progress(task_id, 60, "专家正在分析回答质量...")
        result_str = await call_deepseek_v4_flash(prompt)

        await publish_progress(task_id, 80, "正在生成复盘报告...")
        json_str = extract_json_from_text(result_str)
        analysis = safe_json_loads(json_str)
        if analysis is None:
            await publish_progress(task_id, 0, error="AI分析结果解析失败，请稍后重试")
            return

        # 5. 保存结果
        success, level = check_and_deduct_review_with_level(user_id)
        benefit_type = level if level else "basic"
        if success:
            update_interview_result(
                record_id,
                dialogue_text,
                dialogue_text,
                analysis.get("speaker_roles", {}),
                analysis.get("qa_pairs", []),
                summary=analysis.get("summary"),
                can_export=(level == "premium"),
                can_copy=(level == "premium"),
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