from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from auth import get_current_user
from services.mock_service import (
    create_mock_session, get_mock_session, update_session_progress,
    save_response, complete_session, get_session_responses, evaluate_answer,
    get_previous_session
)
from services.interview_service import get_interview_record
from services.quota_service import check_and_deduct_mock
from database import get_db
from tinydb import Query
import json

router = APIRouter()

class CreateMockRequest(BaseModel):
    record_id: str

class AnswerRequest(BaseModel):
    session_id: str
    answer: str

@router.post("/api/mock/create")
async def create_mock_session_endpoint(req: CreateMockRequest, user: dict = Depends(get_current_user)):
    # 检查并扣减模拟面试次数
    if not check_and_deduct_mock(user["user_id"]):
        raise HTTPException(402, detail="模拟面试次数不足，请购买套餐或升级会员")
    
    record = get_interview_record(req.record_id)
    if not record or record.get("user_id") != user["user_id"]:
        raise HTTPException(404, "面试记录不存在")
    
    qa_pairs = record.get("qa_pairs", [])
    if isinstance(qa_pairs, str):
        qa_pairs = json.loads(qa_pairs)
    
    if not qa_pairs:
        raise HTTPException(400, "该面试记录没有问答对")
    
    questions = []
    optimized_answers = []
    for qa in qa_pairs:
        questions.append(qa.get("question", {}).get("text", ""))
        optimized_answers.append(qa.get("optimized_answer", ""))
    
    session_id = create_mock_session(user["user_id"], req.record_id, questions, optimized_answers)
    # 获取上一次模拟结果用于对比
    previous = get_previous_session(user["user_id"], req.record_id)
    return {
        "success": True,
        "session_id": session_id,
        "total_questions": len(questions),
        "previous_score": previous.get("total_score") if previous else None,
        "previous_percentage": (previous.get("total_score") / (len(questions) * 10) * 100) if previous else None
    }

@router.get("/api/mock/session/{session_id}")
async def get_mock_session_endpoint(session_id: str, user: dict = Depends(get_current_user)):
    session = get_mock_session(session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    return {"success": True, "session": session}

@router.get("/api/mock/next_question/{session_id}")
async def get_next_question(session_id: str, user: dict = Depends(get_current_user)):
    session = get_mock_session(session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    if session["status"] == "completed":
        raise HTTPException(400, "面试已完成")
    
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
    session = get_mock_session(req.session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    if session["status"] == "completed":
        raise HTTPException(400, "面试已完成")
    
    current = session["current_index"]
    questions = session["questions"]
    optimized = session.get("optimized_answers", [])
    
    if current >= len(questions):
        raise HTTPException(400, "所有问题已回答完毕")
    
    question = questions[current]
    optimized_answer = optimized[current] if current < len(optimized) else ""
    
    score, feedback = evaluate_answer(question, req.answer, optimized_answer)
    save_response(req.session_id, current, req.answer, score, feedback, optimized_answer)
    
    new_total = session.get("total_score", 0) + score
    update_session_progress(req.session_id, current + 1)
    
    with get_db() as db:
        sessions = db.table("mock_sessions")
        Session = Query()
        sessions.update({"total_score": new_total}, Session.session_id == req.session_id)
    
    if current + 1 >= len(questions):
        complete_session(req.session_id, new_total)
        return {"success": True, "finished": True, "total_score": new_total, "score": score, "feedback": feedback}
    else:
        return {"success": True, "finished": False, "next_index": current + 1, "score": score, "feedback": feedback}

@router.get("/api/mock/result/{session_id}")
async def get_mock_result(session_id: str, user: dict = Depends(get_current_user)):
    session = get_mock_session(session_id, user["user_id"])
    if not session:
        raise HTTPException(404, "会话不存在")
    responses = get_session_responses(session_id)
    previous = get_previous_session(user["user_id"], session["record_id"])
    return {
        "success": True,
        "session": session,
        "responses": responses,
        "previous": previous
    }