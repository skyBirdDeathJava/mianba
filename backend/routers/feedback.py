from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from auth import get_current_user
from database import get_db
from tinydb import Query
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
    with get_db() as db:
        feedbacks = db.table("feedbacks")
        all_fb = feedbacks.all()
        new_id = (max([fb.get("id", 0) for fb in all_fb]) + 1) if all_fb else 1
        feedbacks.insert({
            "id": new_id,
            "user_id": user["user_id"],
            "avatar": req.avatar or "",
            "field": field,
            "content": req.content.strip(),
            "created_at": datetime.now().isoformat(),
            "admin_reply": None,
            "admin_reply_at": None,
            "likes": 0
        })
    return {"success": True, "id": new_id}

@router.get("/api/feedback/list")
async def list_feedbacks(page: int = 1, limit: int = 8):
    offset = (page - 1) * limit
    with get_db() as db:
        feedbacks = db.table("feedbacks")
        all_fb = sorted(feedbacks.all(), key=lambda x: x.get("created_at", ""), reverse=True)
        total = len(all_fb)
        paginated_fb = all_fb[offset:offset + limit]
        users_db = db.table("users")
        User = Query()
        result = []
        for fb in paginated_fb:
            user_id = fb.get("user_id")
            nickname = ""
            if user_id:
                user = users_db.get(User.user_id == user_id)
                if user:
                    nickname = user.get("nickname", "")
            result.append({
                "id": fb.get("id"),
                "avatar": fb.get("avatar"),
                "field": fb.get("field"),
                "nickname": nickname,
                "content": fb.get("content"),
                "created_at": fb.get("created_at"),
                "admin_reply": fb.get("admin_reply"),
                "admin_reply_at": fb.get("admin_reply_at"),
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
    with get_db() as db:
        feedbacks = db.table("feedbacks")
        Feed = Query()
        fb = feedbacks.get(Feed.id == req.feedback_id)
        if not fb:
            raise HTTPException(404, "反馈不存在")
        feedbacks.update({
            "admin_reply": req.reply,
            "admin_reply_at": datetime.now().isoformat()
        }, Feed.id == req.feedback_id)
    return {"success": True}

@router.post("/api/feedback/quiz_submit")
async def submit_quiz(req: QuizSubmit, user: dict = Depends(get_current_user)):
    user_id = user["user_id"]
    with get_db() as db:
        quiz_db = db.table("quiz_submissions")
        User = Query()
        existing = quiz_db.get(User.user_id == user_id)
        if existing:
            raise HTTPException(400, "您已经填写过问卷了")
        quiz_db.insert({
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
            "submitted_at": datetime.now().isoformat()
        })
        users_db = db.table("users")
        u = users_db.get(User.user_id == user_id)
        if u:
            current_mianbeans = u.get("mianbeans", 0)
            users_db.update({"mianbeans": current_mianbeans + 10}, User.user_id == user_id)
    return {"success": True, "message": "问卷提交成功，10面豆已发放"}

@router.get("/api/feedback/quiz_status")
async def quiz_status(user: dict = Depends(get_current_user)):
    user_id = user["user_id"]
    with get_db() as db:
        quiz_db = db.table("quiz_submissions")
        User = Query()
        existing = quiz_db.get(User.user_id == user_id)
        if existing:
            return {"success": True, "submitted": True}
    return {"success": True, "submitted": False}
