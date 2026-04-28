from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from auth import get_current_user
from database import get_db
from db_operations import insert, get_all, get_one, update
import os

router = APIRouter()

FIELD_OPTIONS = ["技术", "产品", "运营", "设计", "其他"]

class FeedbackSubmit(BaseModel):
    field: Optional[str] = None
    content: str
    avatar: Optional[str] = None

class FeedbackReply(BaseModel):
    feedback_id: int
    reply: str

class QuizSubmit(BaseModel):
    q1: str
    q2: str
    q3: str
    q4_review: int
    q4_mock: int
    q5: str
    q6: str
    q7: str
    q8: str = ""
    q9: int

@router.post("/api/feedback/submit")
async def submit_feedback(req: FeedbackSubmit, user: dict = Depends(get_current_user)):
    if not req.content or len(req.content.strip()) < 2:
        raise HTTPException(400, "反馈内容至少需要2个字")
    field = req.field.strip() if req.field else "其他"
    with get_db() as conn:
        # 直接插入，让数据库自动生成 id
        insert(conn, "feedbacks", {
            "user_id": user["user_id"],
            "avatar": req.avatar or "",
            "field": field,
            "content": req.content.strip(),
            "created_at": datetime.now(),
            "admin_reply": None,
            "admin_reply_at": None,
            "likes": 0
        })
        # 获取最后插入的 id
        cursor = conn.cursor()
        cursor.execute("SELECT LAST_INSERT_ID() as id")
        result = cursor.fetchone()
        new_id = result["id"]
    return {"success": True, "id": new_id}

@router.get("/api/feedback/list")
async def list_feedbacks(page: int = 1, limit: int = 8):
    offset = (page - 1) * limit
    with get_db() as conn:
        all_fb = get_all(conn, "feedbacks")
        sorted_fb = sorted(all_fb, key=lambda x: x.get("created_at", ""), reverse=True)
        total = len(sorted_fb)
        paginated_fb = sorted_fb[offset:offset + limit]
        result = []
        for fb in paginated_fb:
            user_id = fb.get("user_id")
            nickname = ""
            if user_id:
                user = get_one(conn, "users", {"user_id": user_id})
                if user:
                    nickname = user.get("nickname", "")
            # 转换日期时间格式
            created_at = fb.get("created_at")
            if created_at and hasattr(created_at, "isoformat"):
                created_at = created_at.isoformat()
            admin_reply_at = fb.get("admin_reply_at")
            if admin_reply_at and hasattr(admin_reply_at, "isoformat"):
                admin_reply_at = admin_reply_at.isoformat()
            result.append({
                "id": fb.get("id"),
                "avatar": fb.get("avatar"),
                "field": fb.get("field"),
                "nickname": nickname,
                "content": fb.get("content"),
                "created_at": created_at,
                "admin_reply": fb.get("admin_reply"),
                "admin_reply_at": admin_reply_at,
                "likes": fb.get("likes", 0)
            })
    return {"success": True, "feedbacks": result, "total": total, "page": page, "limit": limit}

@router.post("/api/feedback/reply")
async def reply_feedback(
    req: FeedbackReply,
    x_admin_key: str = Header(..., alias="X-Admin-Key")
):
    admin_secret = os.getenv("ADMIN_SECRET_KEY", "your-secret-key")
    if x_admin_key != admin_secret:
        raise HTTPException(403, "权限不足")
    with get_db() as conn:
        fb = get_one(conn, "feedbacks", {"id": req.feedback_id})
        if not fb:
            raise HTTPException(404, "反馈不存在")
        update(conn, "feedbacks", {
            "admin_reply": req.reply,
            "admin_reply_at": datetime.now()
        }, {"id": req.feedback_id})
    return {"success": True}

@router.post("/api/feedback/quiz_submit")
async def submit_quiz(req: QuizSubmit, user: dict = Depends(get_current_user)):
    user_id = user["user_id"]
    with get_db() as conn:
        existing = get_one(conn, "quiz_submissions", {"user_id": user_id})
        if existing:
            raise HTTPException(400, "您已经填写过问卷了")
        insert(conn, "quiz_submissions", {
            "user_id": user_id,
            "q1": req.q1,
            "q2": req.q2,
            "q3": req.q3,
            "q4_review": req.q4_review,
            "q4_mock": req.q4_mock,
            "q5": req.q5,
            "q6": req.q6,
            "q7": req.q7,
            "q8": req.q8,
            "q9": req.q9,
            "submitted_at": datetime.now()
        })
        u = get_one(conn, "users", {"user_id": user_id})
        if u:
            current_mianbeans = u.get("mianbeans", 0)
            update(conn, "users", {"mianbeans": current_mianbeans + 10}, {"user_id": user_id})
    return {"success": True, "message": "问卷提交成功，10面豆已发放"}

@router.get("/api/feedback/quiz_status")
async def quiz_status(user: dict = Depends(get_current_user)):
    user_id = user["user_id"]
    with get_db() as conn:
        existing = get_one(conn, "quiz_submissions", {"user_id": user_id})
        if existing:
            return {"success": True, "submitted": True}
    return {"success": True, "submitted": False}
