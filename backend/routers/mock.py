from fastapi import APIRouter, Depends, HTTPException, File, Form, UploadFile
from pydantic import BaseModel
from typing import Optional, List
from auth import get_current_user
from routers.history import is_member_active
from services.mock_service import (
    create_mock_session, get_mock_session, update_session_progress,
    save_response, complete_session, get_session_responses, evaluate_answer,
    get_previous_session, start_mock_session, get_session_time_status,
    check_session_time_expired
)
from services.interview_service import get_interview_record
from services.quota_service import check_and_deduct_mock, check_and_deduct_mock_with_level, get_user_membership, refund_quota, create_pending_op, complete_pending_op, fail_pending_op
from services.mock_report_service import create_mock_report, get_mock_report, get_user_mock_reports, batch_evaluate_answers, _clean_qa_pairs
from services.kb_service import ingest_mock_report
from services.llm_service import recognize_audio_file
from services.tos_service import upload_to_oss, generate_presigned_url, generate_presigned_upload_url, build_object_key, init_multipart_upload, generate_part_upload_url, complete_multipart_upload
from database import get_db
from db_operations import update, get_all, get_one
from datetime import datetime
import json
import os
import uuid
import aiofiles
import asyncio
from functools import partial
from config import TEMP_DIR

router = APIRouter()

class CreateMockRequest(BaseModel):
    record_id: str
    record_type: str = "interview"

class AnswerRequest(BaseModel):
    session_id: str
    answer: str

@router.post("/api/mock/create")
async def create_mock_session_endpoint(req: CreateMockRequest, user: dict = Depends(get_current_user)):
    loop = asyncio.get_event_loop()

    # 先扣减配额，后续失败则退还
    success, level, max_duration = await loop.run_in_executor(None, check_and_deduct_mock_with_level, user["user_id"])
    if not success:
        raise HTTPException(402, detail="模拟面试次数不足，请购买套餐或升级会员")
    benefit_type = level if level else "basic"

    if max_duration is None:
        max_duration = 0

    # 创建 pending_op 兜底记录：配额已扣，若后续流程中断则定时任务自动退款
    pending_op_id = await loop.run_in_executor(None, create_pending_op,
        user["user_id"], "mock", benefit_type)

    try:
        if req.record_type == "interview":
            record = await loop.run_in_executor(None, get_interview_record, req.record_id, user["user_id"])
            if not record:
                raise HTTPException(404, "面试记录不存在")
            qa_pairs = record.get("qa_pairs", [])
            if isinstance(qa_pairs, str):
                qa_pairs = json.loads(qa_pairs)
            audio_filename = record.get("audio_filename", "面试复盘")
        elif req.record_type == "mock_report":
            report = await loop.run_in_executor(None, get_mock_report, req.record_id, user["user_id"])
            if not report:
                raise HTTPException(404, "模拟面试报告不存在")
            qa_pairs = report.get("qa_pairs", [])
            audio_filename = report.get("title", "模拟面试")
        else:
            raise HTTPException(400, "无效的报告类型")

        if not qa_pairs:
            raise HTTPException(400, "该报告没有问答对")

        questions = []
        optimized_answers = []
        for qa in qa_pairs:
            questions.append(qa.get("question", {}).get("text", ""))
            optimized_answers.append(qa.get("optimized_answer", ""))

        original_record_id = req.record_id if req.record_type == "interview" else report.get("record_id", req.record_id)

        session_id = await loop.run_in_executor(None, create_mock_session, user["user_id"], original_record_id, questions, optimized_answers, max_duration)
        previous = await loop.run_in_executor(None, get_previous_session, user["user_id"], original_record_id)
        # 流程正常完成，清除 pending_op
        await loop.run_in_executor(None, complete_pending_op, pending_op_id)
        return {
            "success": True,
            "session_id": session_id,
            "total_questions": len(questions),
            "max_duration": max_duration,
            "previous_score": previous.get("total_score") if previous else None,
            "previous_percentage": (previous.get("total_score") / (len(questions) * 10) * 100) if previous else None
        }
    except HTTPException:
        await loop.run_in_executor(None, fail_pending_op, pending_op_id)
        await loop.run_in_executor(None, partial(refund_quota, user["user_id"], benefit_type, quota_type="mock"))
        raise
    except Exception as e:
        await loop.run_in_executor(None, fail_pending_op, pending_op_id)
        await loop.run_in_executor(None, partial(refund_quota, user["user_id"], benefit_type, quota_type="mock"))
        raise HTTPException(500, f"创建模拟面试失败: {str(e)}")

@router.get("/api/mock/session/{session_id}")
async def get_mock_session_endpoint(session_id: str, user: dict = Depends(get_current_user)):
    loop = asyncio.get_event_loop()
    session = await loop.run_in_executor(None, get_mock_session, session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    return {"success": True, "session": session}

@router.get("/api/mock/resume/{session_id}")
async def resume_mock_session(session_id: str, user: dict = Depends(get_current_user)):
    """刷新页面后恢复面试：返回当前进度、当前题目、历史答案、剩余时间"""
    loop = asyncio.get_event_loop()
    session = await loop.run_in_executor(None, get_mock_session, session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")

    time_status = await loop.run_in_executor(None, get_session_time_status, session_id, user["user_id"])
    responses = await loop.run_in_executor(None, get_session_responses, session_id)

    current = session["current_index"]
    questions = session["questions"]

    result = {
        "success": True,
        "session_id": session_id,
        "status": session["status"],
        "current_index": current,
        "total_questions": len(questions),
        "time_status": time_status,
        "responses": responses,
    }

    if session["status"] == "completed":
        result["finished"] = True
        result["total_score"] = session.get("total_score", 0)
    elif current >= len(questions):
        result["finished"] = True
        result["total_score"] = session.get("total_score", 0)
    elif time_status.get("expired"):
        await loop.run_in_executor(None, complete_session, session_id, session.get("total_score", 0))
        result["finished"] = True
        result["total_score"] = session.get("total_score", 0)
        result["time_ended"] = True
    else:
        result["finished"] = False
        result["question"] = questions[current]

    return result

@router.post("/api/mock/start/{session_id}")
async def start_mock_session_endpoint(session_id: str, user: dict = Depends(get_current_user)):
    loop = asyncio.get_event_loop()
    session = await loop.run_in_executor(None, get_mock_session, session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    if session["status"] == "completed":
        raise HTTPException(400, "面试已完成")
    success = await loop.run_in_executor(None, start_mock_session, session_id, user["user_id"])
    if not success:
        raise HTTPException(500, "启动面试失败")
    time_status = await loop.run_in_executor(None, get_session_time_status, session_id, user["user_id"])
    return {"success": True, "time_status": time_status}

@router.get("/api/mock/time_status/{session_id}")
async def get_mock_time_status(session_id: str, user: dict = Depends(get_current_user)):
    loop = asyncio.get_event_loop()
    time_status = await loop.run_in_executor(None, get_session_time_status, session_id, user["user_id"])
    return {"success": True, "time_status": time_status}

@router.get("/api/mock/next_question/{session_id}")
async def get_next_question(session_id: str, user: dict = Depends(get_current_user)):
    loop = asyncio.get_event_loop()
    session = await loop.run_in_executor(None, get_mock_session, session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    if session["status"] == "completed":
        raise HTTPException(400, "面试已完成")

    expired = await loop.run_in_executor(None, check_session_time_expired, session_id, user["user_id"])
    if expired:
        total_score = session.get("total_score", 0)
        complete_session(session_id, total_score)
        return {"success": True, "finished": True, "time_ended": True, "total_score": total_score}

    current = session["current_index"]
    questions = session["questions"]
    if current >= len(questions):
        total_score = session.get("total_score", 0)
        complete_session(session_id, total_score)
        return {"success": True, "finished": True, "total_score": total_score}

    question = questions[current]
    return {"success": True, "finished": False, "index": current, "question": question}

@router.post("/api/mock/answer")
async def submit_answer(req: AnswerRequest, user: dict = Depends(get_current_user)):
    loop = asyncio.get_event_loop()
    session = await loop.run_in_executor(None, get_mock_session, req.session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    if session["status"] == "completed":
        raise HTTPException(400, "面试已完成")

    expired = await loop.run_in_executor(None, check_session_time_expired, req.session_id, user["user_id"])

    current = session["current_index"]
    questions = session["questions"]
    optimized = session.get("optimized_answers", [])

    if current >= len(questions):
        raise HTTPException(400, "所有问题已回答完毕")

    if req.answer == "__PROGRESS_ONLY__":
        await loop.run_in_executor(None, update_session_progress, req.session_id, current + 1)
        finished = (current + 1 >= len(questions)) or expired
        if finished:
            await loop.run_in_executor(None, complete_session, req.session_id, session.get("total_score", 0))
        return {"success": True, "finished": finished, "time_ended": expired}

    question = questions[current]
    optimized_answer = optimized[current] if current < len(optimized) else ""

    score, feedback = await loop.run_in_executor(None, evaluate_answer, question, req.answer, optimized_answer)
    await loop.run_in_executor(None, save_response, req.session_id, current, req.answer, score, feedback, optimized_answer)

    new_total = session.get("total_score", 0) + score
    await loop.run_in_executor(None, update_session_progress, req.session_id, current + 1)

    current_total = new_total
    def _update_score():
        with get_db() as conn:
            update(conn, "mock_sessions", {"total_score": current_total}, {"session_id": req.session_id})
    await loop.run_in_executor(None, _update_score)

    finished = (current + 1 >= len(questions)) or expired
    if finished:
        await loop.run_in_executor(None, complete_session, req.session_id, new_total)
        return {"success": True, "finished": True, "total_score": new_total, "score": score, "feedback": feedback, "time_ended": expired}
    else:
        return {"success": True, "finished": False, "next_index": current + 1, "score": score, "feedback": feedback}

@router.get("/api/mock/result/{session_id}")
async def get_mock_result(session_id: str, user: dict = Depends(get_current_user)):
    loop = asyncio.get_event_loop()
    session = await loop.run_in_executor(None, get_mock_session, session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    responses = await loop.run_in_executor(None, get_session_responses, session_id)
    previous = await loop.run_in_executor(None, get_previous_session, user["user_id"], session["record_id"])
    return {
        "success": True,
        "session": session,
        "responses": responses,
        "previous": previous
    }

@router.post("/api/mock/finish_with_audios")
async def finish_mock_with_audios(
    session_id: str = Form(...),
    audio_files: List[UploadFile] = File(...),
    user: dict = Depends(get_current_user)
):
    loop = asyncio.get_event_loop()
    session = await loop.run_in_executor(None, get_mock_session, session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")

    record = await loop.run_in_executor(None, lambda: get_interview_record(session["record_id"]))
    if not record:
        raise HTTPException(404, "原复盘报告不存在")

    questions = session["questions"]
    optimized_answers = session.get("optimized_answers", [])
    if len(audio_files) == 0:
        raise HTTPException(400, "没有有效的回答音频")

    answered_count = len(audio_files)
    questions = session["questions"][:answered_count]
    optimized_answers = session.get("optimized_answers", [])[:answered_count]

    recognized_answers = []
    audio_urls = []
    temp_dir = "e:/trae_project/mianba/backend/temp_audio"
    os.makedirs(temp_dir, exist_ok=True)

    # 第一步：快速保存所有临时文件（磁盘 I/O，并行写）
    temp_paths = []
    for idx, audio in enumerate(audio_files):
        ext = os.path.splitext(audio.filename)[1] if audio.filename else ".webm"
        temp_path = os.path.join(temp_dir, f"{uuid.uuid4()}{ext}")
        async with aiofiles.open(temp_path, 'wb') as f:
            content = await audio.read()
            await f.write(content)
        temp_paths.append(temp_path)

    # 第二步：并行执行 ASR + OSS 上传（互不依赖）
    async def process_audio(idx, temp_path):
        try:
            asr_task = loop.run_in_executor(None, recognize_audio_file, temp_path)
            oss_task = loop.run_in_executor(None, upload_to_oss, temp_path, f"question_{idx}.webm", user["user_id"], "audio/mock")
            text, oss_key = await asyncio.gather(asr_task, oss_task)
            oss_url = generate_presigned_url(oss_key) if oss_key else None
            return text, oss_url
        except Exception as e:
            print(f"[ERROR] Mock audio {idx} processing failed: {e}")
            return "[语音识别失败]", None
        finally:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except:
                    pass

    results = await asyncio.gather(*[process_audio(idx, path) for idx, path in enumerate(temp_paths)])

    recognized_answers = [r[0] for r in results]
    audio_urls = [r[1] for r in results]

    q_items = [{"question": q, "optimized": opt} for q, opt in zip(questions, optimized_answers)]
    scores_feedback = await batch_evaluate_answers(q_items, recognized_answers)

    qa_pairs = []
    total_score = 0
    for i, (q, user_ans, opt, sf) in enumerate(zip(questions, recognized_answers, optimized_answers, scores_feedback)):
        score = sf.get("score", 5)
        feedback = sf.get("feedback", "继续努力")
        suggestions = sf.get("suggestions", [])
        if not isinstance(suggestions, list):
            suggestions = [str(suggestions)]
        total_score += score
        optimized_answer = sf.get("optimized_answer") or opt
        qa_pairs.append({
            "question": {"text": q},
            "answer": {"text": user_ans},
            "optimized_answer": optimized_answer,
            "score": score,
            "feedback": feedback,
            "suggestions": suggestions
        })

    max_score = len(questions) * 10

    original_title = record.get("audio_filename", "面试复盘")
    with get_db() as conn:
        existing = get_all(conn, "mock_interview_reports",
                        condition_expr="user_id = %s AND record_id = %s",
                        condition_values=[user["user_id"], session["record_id"]])
        count = len(existing) + 1
        report_title = f"{original_title}_{count}"

    report_id = create_mock_report(
        user_id=user["user_id"],
        record_id=session["record_id"],
        audio_filename=original_title,
        title=report_title,
        qa_pairs=qa_pairs,
        total_score=total_score,
        max_score=max_score,
        audio_urls=audio_urls
    )

    # 报告自动回灌知识库（异步执行，失败静默不影响主流程；幂等：同 report_id 不重复回灌）
    try:
        await loop.run_in_executor(None, partial(
            ingest_mock_report, user["user_id"], report_id,
            report_title, qa_pairs, None))
    except Exception as e:
        print(f"[KB] mock_report ingest failed: {e}")

    return {
        "success": True,
        "report_id": report_id,
        "session_id": session_id,
        "report": {
            "qa_pairs": _clean_qa_pairs(qa_pairs),
            "audio_urls": audio_urls,
            "video_url": session.get("video_url"),
            "total_score": total_score,
            "max_score": max_score,
            "title": report_title,
            "session_id": session_id,
            "created_at": datetime.now().isoformat()
        }
    }

@router.get("/api/mock/reports")
async def list_mock_reports(page: int = 1, page_size: int = 20, user: dict = Depends(get_current_user)):
    reports, total = get_user_mock_reports(user["user_id"], page, page_size)
    return {"success": True, "reports": reports, "total": total, "page": page, "page_size": page_size}

@router.get("/api/mock/report/{report_id}")
async def get_mock_report_detail(report_id: str, user: dict = Depends(get_current_user)):
    report = get_mock_report(report_id, user["user_id"])
    if not report:
        raise HTTPException(404, "报告不存在")

    can_export = report.get("can_export", False)
    can_copy = report.get("can_copy", False)

    if is_member_active(user["user_id"]):
        can_export = True
        can_copy = True

    report["can_export"] = can_export
    report["can_copy"] = can_copy

    return {"success": True, "report": report}

def _update_video_url(session_id: str, user_id: str, video_url: str):
    with get_db() as conn:
        update(conn, "mock_sessions", {"video_url": video_url}, {"session_id": session_id})
        cursor = conn.cursor()
        cursor.execute(
            "SELECT record_id FROM mock_sessions WHERE session_id = %s AND user_id = %s",
            [session_id, user_id]
        )
        row = cursor.fetchone()
        record_id = row.get("record_id") if row else None
        if record_id:
            cursor.execute(
                "UPDATE mock_interview_reports SET video_url = %s WHERE record_id = %s AND user_id = %s",
                [video_url, record_id, user_id]
            )
        conn.commit()

@router.post("/api/mock/upload_video")
async def upload_mock_video(
    session_id: str = Form(...),
    video: UploadFile = File(...),
    user: dict = Depends(get_current_user)
):
    """上传模拟面试录制的视频"""
    session = get_mock_session(session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")

    ext = os.path.splitext(video.filename)[1] if video.filename else ".webm"
    if ext.lower() not in [".webm", ".mp4"]:
        ext = ".webm"

    temp_filename = f"mock_video_{session_id}_{uuid.uuid4().hex}{ext}"
    temp_path = os.path.join(TEMP_DIR, temp_filename)

    try:
        os.makedirs(TEMP_DIR, exist_ok=True)

        async with aiofiles.open(temp_path, 'wb') as f:
            content = await video.read()
            await f.write(content)

        video_dir = "video/mock"
        object_key = upload_to_oss(temp_path, temp_filename, user_id=user["user_id"], directory=video_dir)
        if not object_key:
            raise HTTPException(500, "视频上传失败")

        presigned_url = generate_presigned_url(object_key, expires=604800)
        if not presigned_url:
            raise HTTPException(500, "生成视频链接失败")

        _update_video_url(session_id, user["user_id"], presigned_url)

        return {"success": True, "video_url": presigned_url}

    except Exception as e:
        raise HTTPException(500, f"视频处理失败: {str(e)}")
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

@router.get("/api/mock/session_video/{session_id}")
async def get_mock_session_video(session_id: str, user: dict = Depends(get_current_user)):
    """获取会话的视频 URL"""
    if not session_id or session_id.lower() == "null" or session_id.lower() == "undefined":
        return {"success": True, "video_url": None}
    
    session = get_mock_session(session_id, user["user_id"])
    if not session:
        return {"success": True, "video_url": None}
    return {"success": True, "video_url": session.get("video_url")}

class GetUploadUrlRequest(BaseModel):
    session_id: str
    content_type: str = "video/webm"

class MockInitMultipartRequest(BaseModel):
    session_id: str
    content_type: str = "video/webm"

class MockUploadPartRequest(BaseModel):
    object_key: str
    upload_id: str
    part_number: int

class MockCompleteMultipartRequest(BaseModel):
    session_id: str
    object_key: str
    upload_id: str
    parts: list

@router.post("/api/mock/init_multipart")
async def api_mock_init_multipart(req: MockInitMultipartRequest, user: dict = Depends(get_current_user)):
    session = get_mock_session(req.session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    filename = f"mock_video_{req.session_id}.webm"
    object_key = build_object_key(filename, user_id=user["user_id"], directory="video/mock")
    upload_id = init_multipart_upload(object_key)
    if not upload_id:
        raise HTTPException(500, "初始化分片上传失败")
    return {"success": True, "object_key": object_key, "upload_id": upload_id}

@router.post("/api/mock/upload_part")
async def api_mock_upload_part(req: MockUploadPartRequest, user: dict = Depends(get_current_user)):
    upload_url = generate_part_upload_url(req.object_key, req.upload_id, req.part_number)
    if not upload_url:
        raise HTTPException(500, "生成分片上传链接失败")
    return {"success": True, "upload_url": upload_url}

@router.post("/api/mock/complete_multipart")
async def api_mock_complete_multipart(req: MockCompleteMultipartRequest, user: dict = Depends(get_current_user)):
    session = get_mock_session(req.session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    ok = complete_multipart_upload(req.object_key, req.upload_id, req.parts)
    if not ok:
        raise HTTPException(500, "合并分片失败")
    presigned_url = generate_presigned_url(req.object_key, expires=604800)
    if not presigned_url:
        raise HTTPException(500, "生成视频链接失败")
    _update_video_url(req.session_id, user["user_id"], presigned_url)
    return {"success": True, "video_url": presigned_url}

class ConfirmUploadRequest(BaseModel):
    session_id: str
    object_key: str

@router.post("/api/mock/get_upload_url")
async def get_mock_upload_url(req: GetUploadUrlRequest, user: dict = Depends(get_current_user)):
    """获取直传 OSS 的 presigned PUT URL"""
    session = get_mock_session(req.session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    filename = f"mock_video_{req.session_id}.webm"
    object_key = build_object_key(filename, user_id=user["user_id"], directory="video/mock")
    upload_url = generate_presigned_upload_url(object_key, expires=3600, content_type=req.content_type)
    if not upload_url:
        raise HTTPException(500, "生成上传链接失败")
    return {"success": True, "upload_url": upload_url, "object_key": object_key}

@router.post("/api/mock/confirm_upload")
async def confirm_mock_upload(req: ConfirmUploadRequest, user: dict = Depends(get_current_user)):
    """客户端上传成功后，生成回放 URL 并存入数据库"""
    session = get_mock_session(req.session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    presigned_url = generate_presigned_url(req.object_key, expires=604800)
    if not presigned_url:
        raise HTTPException(500, "生成视频链接失败")
    _update_video_url(req.session_id, user["user_id"], presigned_url)
    return {"success": True, "video_url": presigned_url}
