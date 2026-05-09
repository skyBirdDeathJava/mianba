import uuid
import json
from datetime import datetime
from database import get_db
from db_operations import insert, update, get_one, get_all
from services.llm_service import call_doubao_llm
from services.quota_service import get_user_max_mock_duration

# JSON 字段列表
_JSON_FIELDS = ["questions", "optimized_answers", "config"]

def _parse_json_fields(session: dict) -> dict:
    """解析 MySQL JSON 字段"""
    if session:
        for field in _JSON_FIELDS:
            if field in session and isinstance(session[field], str):
                try:
                    session[field] = json.loads(session[field])
                except (json.JSONDecodeError, TypeError):
                    pass
    return session

def _format_datetime_fields(session: dict) -> dict:
    """将 datetime 对象转为 ISO 格式字符串"""
    if session:
        for key, value in list(session.items()):
            if isinstance(value, datetime):
                session[key] = value.isoformat()
    return session

def create_mock_session(user_id: str, record_id: str, questions: list, optimized_answers: list = None, max_duration: int = 0):
    session_id = str(uuid.uuid4())
    config = {"max_duration": max_duration}
    with get_db() as conn:
        insert(conn, "mock_sessions", {
            "session_id": session_id,
            "user_id": user_id,
            "record_id": record_id,
            "title": "模拟面试",
            "questions": questions,
            "optimized_answers": optimized_answers or [],
            "status": "pending",
            "current_index": 0,
            "total_score": 0,
            "config": config,
            "created_at": datetime.now(),
            "completed_at": None
        })
    return session_id

def get_mock_session(session_id: str, user_id: str):
    with get_db() as conn:
        session = get_one(conn, "mock_sessions",
                      condition_expr="session_id = %s AND user_id = %s",
                      condition_values=[session_id, user_id])
        _parse_json_fields(session)
        _format_datetime_fields(session)
        return session

def update_session_progress(session_id: str, current_index: int, status: str = "in_progress"):
    with get_db() as conn:
        update(conn, "mock_sessions", {
            "current_index": current_index,
            "status": status,
            "updated_at": datetime.now()
        }, {"session_id": session_id})

def complete_session(session_id: str, total_score: int):
    with get_db() as conn:
        update(conn, "mock_sessions", {
            "status": "completed",
            "total_score": total_score,
            "completed_at": datetime.now()
        }, {"session_id": session_id})

def save_response(session_id: str, question_index: int, user_answer: str, ai_score: int, ai_feedback: str, optimized_reference: str):
    response_id = str(uuid.uuid4())
    with get_db() as conn:
        insert(conn, "mock_responses", {
            "response_id": response_id,
            "session_id": session_id,
            "question_index": question_index,
            "user_answer": user_answer,
            "ai_score": ai_score,
            "ai_feedback": ai_feedback,
            "optimized_reference": optimized_reference,
            "created_at": datetime.now()
        })
    return response_id

def get_session_responses(session_id: str):
    with get_db() as conn:
        results = get_all(conn, "mock_responses", {"session_id": session_id})
        return sorted(results, key=lambda x: x["question_index"])

def evaluate_answer(question: str, user_answer: str, optimized_answer: str) -> tuple:
    prompt = '''你是一位严格的面试官。请根据优化参考答案对用户的回答进行评分（0-10分）并给出简短评语。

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
    with get_db() as conn:
        results = get_all(conn, "mock_sessions",
                        condition_expr="user_id = %s AND record_id = %s AND status = %s",
                        condition_values=[user_id, record_id, "completed"])
        if results:
            results.sort(key=lambda x: x["created_at"], reverse=True)
            # 解析 JSON 字段
            _parse_json_fields(results[0])
            _format_datetime_fields(results[0])
            return results[0]
    return None

def start_mock_session(session_id: str, user_id: str):
    """记录面试实际开始时间"""
    now = datetime.now()
    with get_db() as conn:
        session = get_one(conn, "mock_sessions",
                          condition_expr="session_id = %s AND user_id = %s",
                          condition_values=[session_id, user_id])
        if not session:
            return False
        config = session.get("config")
        if isinstance(config, str):
            try:
                config = json.loads(config)
            except:
                config = {}
        elif config is None:
            config = {}
        config["started_at"] = now.isoformat()
        update(conn, "mock_sessions", {
            "config": config,
            "status": "in_progress",
            "updated_at": now
        }, {"session_id": session_id, "user_id": user_id})
    return True

def get_session_time_status(session_id: str, user_id: str):
    """获取面试剩余时间状态"""
    session = get_mock_session(session_id, user_id)
    if not session:
        return {"limited": False, "remaining_seconds": 0, "expired": False}
    config = session.get("config", {})
    if isinstance(config, str):
        try:
            config = json.loads(config)
        except:
            config = {}
    max_duration = config.get("max_duration", 0)
    started_at_str = config.get("started_at")
    
    if max_duration <= 0:
        return {"limited": False, "remaining_seconds": -1, "expired": False, "max_duration": 0}
    
    if not started_at_str:
        return {"limited": True, "remaining_seconds": max_duration * 60, "expired": False, "max_duration": max_duration}
    
    try:
        started_at = datetime.fromisoformat(started_at_str)
    except:
        return {"limited": True, "remaining_seconds": max_duration * 60, "expired": False, "max_duration": max_duration}
    
    elapsed = (datetime.now() - started_at).total_seconds()
    remaining = max(0, max_duration * 60 - elapsed)
    expired = remaining <= 0
    
    return {
        "limited": True,
        "remaining_seconds": int(remaining),
        "expired": expired,
        "max_duration": max_duration,
        "elapsed_seconds": int(elapsed)
    }

def check_session_time_expired(session_id: str, user_id: str) -> bool:
    """检查面试是否超时"""
    status = get_session_time_status(session_id, user_id)
    return status.get("expired", False)
