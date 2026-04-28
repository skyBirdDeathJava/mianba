from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from auth import get_current_user
from database import get_db
from db_operations import get_one, insert, update

router = APIRouter()

class QuizSubmit(BaseModel):
    q1: str
    q2: str
    q3: str
    q4_review: int
    q4_mock: int
    q5: str
    q6: str
    q7: str
    q8: Optional[str] = ""
    q9: int

@router.get("/api/quiz/status")
async def quiz_status(user: dict = Depends(get_current_user)):
    with get_db() as conn:
        exists = get_one(conn, "quiz_submissions", {"user_id": user["user_id"]})
        return {"success": True, "submitted": exists is not None}

@router.post("/api/quiz/submit")
async def submit_quiz(data: QuizSubmit, user: dict = Depends(get_current_user)):
    user_id = user["user_id"]

    with get_db() as conn:
        if get_one(conn, "quiz_submissions", {"user_id": user_id}):
            raise HTTPException(400, "您已经参与过问卷，每人仅限一次")

        insert(conn, "quiz_submissions", {
            "user_id": user_id,
            "q1": data.q1,
            "q2": data.q2,
            "q3": data.q3,
            "q4_review": data.q4_review,
            "q4_mock": data.q4_mock,
            "q5": data.q5,
            "q6": data.q6,
            "q7": data.q7,
            "q8": data.q8,
            "q9": data.q9,
            "submitted_at": datetime.now().isoformat()
        })

        user_record = get_one(conn, "users", {"user_id": user_id})
        if user_record:
            current_beans = user_record.get("cocoa_beans", 0)
            new_beans = current_beans + 10
            update(conn, "users", {
                "cocoa_beans": new_beans,
                "updated_at": datetime.now().isoformat()
            }, {"user_id": user_id})

    return {"success": True, "message": "问卷提交成功，获得10面豆"}
