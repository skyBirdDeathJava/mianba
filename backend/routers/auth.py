from fastapi import APIRouter, HTTPException
from models import RegisterRequest, LoginRequest, SendCodeRequest, PhoneLoginRequest
from services.user_service import register_user, login_user, phone_login_user
from services.sms_auth_service import send_sms_verify_code, check_sms_verify_code

router = APIRouter()

@router.post("/api/register")
async def register(req: RegisterRequest):
    return register_user(req.username, req.password, req.nickname, req.invite_code)

@router.post("/api/login")
async def login(req: LoginRequest):
    return login_user(req.username, req.password)

@router.post("/api/send_code")
async def send_code(req: SendCodeRequest):
    phone = req.phone
    if not phone or len(phone) != 11 or not phone.isdigit():
        raise HTTPException(400, "手机号格式错误")
    
    success = send_sms_verify_code(phone)
    if not success:
        raise HTTPException(500, "验证码发送失败，请稍后重试")
    return {"success": True, "message": "验证码已发送"}

@router.post("/api/phone_login")
async def phone_login(req: PhoneLoginRequest):
    if not check_sms_verify_code(req.phone, req.code):
        raise HTTPException(400, "验证码错误或已过期")
    return phone_login_user(req.phone, req.invite_code)

@router.post("/api/login_by_phone")
async def login_by_phone(req: PhoneLoginRequest):
    if not check_sms_verify_code(req.phone, req.code):
        raise HTTPException(400, "验证码错误或已过期")
    return phone_login_user(req.phone, req.invite_code)