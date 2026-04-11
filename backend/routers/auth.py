from fastapi import APIRouter
from models import RegisterRequest, LoginRequest
from services.user_service import register_user, login_user

router = APIRouter()

@router.post("/api/register")
async def register(req: RegisterRequest):
    return register_user(req.username, req.password, req.nickname, req.invite_code)

@router.post("/api/login")
async def login(req: LoginRequest):
    return login_user(req.username, req.password)