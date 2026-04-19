import uuid
import json
from datetime import datetime
from tinydb import Query
from database import get_db
from services.llm_service import call_doubao_llm

def create_mock_session(user_id: str, record_id: str, questions: list, optimized_answers: list = None):
    session_id = str(uuid.uuid4())
    with get_db() as db:
        sessions = db.table("mock_sessions")
        sessions.insert({
            "session_id": session_id,
            "user_id": user_id,
            "record_id": record_id,
            "title": "模拟面试",
            "questions": questions,
            "optimized_answers": optimized_answers or [],
            "status": "pending",
            "current_index": 0,
            "total_score": 0,
            "created_at": datetime.now().isoformat(),
            "completed_at": None
        })
    return session_id

def get_mock_session(session_id: str, user_id: str):
    with get_db() as db:
        sessions = db.table("mock_sessions")
        Session = Query()
        return sessions.get((Session.session_id == session_id) & (Session.user_id == user_id))

def update_session_progress(session_id: str, current_index: int, status: str = "in_progress"):
    with get_db() as db:
        sessions = db.table("mock_sessions")
        Session = Query()
        sessions.update({
            "current_index": current_index,
            "status": status,
            "updated_at": datetime.now().isoformat()
        }, Session.session_id == session_id)

def complete_session(session_id: str, total_score: int):
    with get_db() as db:
        sessions = db.table("mock_sessions")
        Session = Query()
        sessions.update({
            "status": "completed",
            "total_score": total_score,
            "completed_at": datetime.now().isoformat()
        }, Session.session_id == session_id)

def save_response(session_id: str, question_index: int, user_answer: str, ai_score: int, ai_feedback: str, optimized_reference: str):
    response_id = str(uuid.uuid4())
    with get_db() as db:
        responses = db.table("mock_responses")
        responses.insert({
            "response_id": response_id,
            "session_id": session_id,
            "question_index": question_index,
            "user_answer": user_answer,
            "ai_score": ai_score,
            "ai_feedback": ai_feedback,
            "optimized_reference": optimized_reference,
            "created_at": datetime.now().isoformat()
        })
    return response_id

def get_session_responses(session_id: str):
    with get_db() as db:
        responses = db.table("mock_responses")
        Resp = Query()
        return sorted(responses.search(Resp.session_id == session_id), key=lambda x: x["question_index"])

def evaluate_answer(question: str, user_answer: str, optimized_answer: str) -> tuple:
    prompt = '''
你是一位严格的面试官。请根据优化参考答案对用户的回答进行评分（0-10分）并给出简短评语。

面试问题：{question}
优化参考答案：{optimized_answer}
用户实际回答：{user_answer}

请返回 JSON 格式：{{"score": 整数, "feedback": "评语（50字以内）"}}
'''.format(question=question, optimized_answer=optimized_answer, user_answer=user_answer)
    result = call_doubao_llm(prompt)
    try:
        data = json.loads(result)
        return data.get("score", 5), data.get("feedback", "继续努力")
    except:
        return 5, "回答有待改进"

def get_previous_session(user_id: str, record_id: str):
    """获取同一面试报告的上一次模拟面试结果，用于对比"""
    with get_db() as db:
        sessions = db.table("mock_sessions")
        Session = Query()
        results = sessions.search((Session.user_id == user_id) & (Session.record_id == record_id) & (Session.status == "completed"))
        if results:
            results.sort(key=lambda x: x["created_at"], reverse=True)
            return results[0]
    return None