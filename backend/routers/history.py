from fastapi import APIRouter, Depends, Body, Query, HTTPException
from auth import get_current_user
from services.history_service import add_browse_history, get_browse_history, clear_browse_history
from services.interview_service import get_interview_record

router = APIRouter()

@router.post("/api/history/add")
async def add_history(record_id: str = Body(..., embed=True), user: dict = Depends(get_current_user)):
    add_browse_history(user["user_id"], record_id)
    return {"success": True, "message": "浏览历史已更新"}

@router.get("/api/history/browse")
async def browse_history(limit: int = Query(20), user: dict = Depends(get_current_user)):
    history = get_browse_history(user["user_id"], limit)
    return {"success": True, "history": history}

@router.delete("/api/history/clear")
async def clear_history(user: dict = Depends(get_current_user)):
    clear_browse_history(user["user_id"])
    return {"success": True, "message": "浏览历史已清空"}

@router.get("/api/history/{record_id}")
async def get_history_detail(record_id: str, user: dict = Depends(get_current_user)):
    from services.quota_service import has_export_permission, has_copy_permission

    record = get_interview_record(record_id, user["user_id"])
    if not record:
        raise HTTPException(404, "记录不存在")

    can_export = has_export_permission(user["user_id"])
    can_copy = has_copy_permission(user["user_id"])

    return {
        "success": True,
        "record_id": record.get("record_id"),
        "audio_filename": record.get("audio_filename"),
        "audio_duration": record.get("audio_duration"),
        "created_at": record.get("created_at"),
        "updated_at": record.get("updated_at"),
        "status": record.get("status"),
        "raw_text": record.get("raw_text"),
        "full_text": record.get("full_text"),
        "speaker_roles": record.get("speaker_roles"),
        "qa_pairs": record.get("qa_pairs"),
        "permissions": {
            "can_export": can_export,
            "can_copy": can_copy
        }
    }
