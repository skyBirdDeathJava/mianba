from fastapi import APIRouter, Depends, HTTPException
from auth import get_current_user
from services.sign_service import get_sign_status, do_sign

router = APIRouter()

@router.get("/api/sign/status")
async def sign_status(user: dict = Depends(get_current_user)):
    status = get_sign_status(user["user_id"])
    if not status:
        raise HTTPException(404, "用户不存在")
    return {"success": True, **status}

@router.post("/api/sign/in")
async def sign_in(user: dict = Depends(get_current_user)):
    result = do_sign(user["user_id"])
    if not result:
        raise HTTPException(404, "用户不存在")
    if not result["success"]:
        raise HTTPException(400, result["message"])
    return result