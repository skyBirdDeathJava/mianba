from fastapi import APIRouter, HTTPException, Depends
from models import RegisterRequest, LoginRequest, SendCodeRequest, PhoneLoginRequest, SetPasswordRequest, UpdateNicknameRequest, ResetPasswordSendCodeRequest, ResetPasswordConfirmRequest
from services.user_service import register_user, login_user, phone_login_user, set_password_user, update_nickname_user, send_password_reset_code, reset_password_user
from services.sms_auth_service import send_sms_verify_code, check_sms_verify_code
from auth import get_current_user

router = APIRouter()

@router.post("/api/register")
async def register(req: RegisterRequest):
    if not check_sms_verify_code(req.phone, req.code):
        raise HTTPException(400, "验证码错误或已过期")
    return register_user(req.phone, req.password, req.code, req.invite_code)

@router.post("/api/login")
async def login(req: LoginRequest):
    return login_user(req.phone, req.password)

@router.post("/api/send_code")
async def send_code(req: SendCodeRequest):
    phone = req.phone
    if not phone or len(phone) != 11 or not phone.isdigit():
        raise HTTPException(400, "手机号格式错误")

    success = send_sms_verify_code(phone)
    if not success:
        raise HTTPException(500, "验证码发送失败，请稍后重试")
    return {"success": True, "message": "验证码已发送"}

@router.post("/api/login_by_phone")
async def login_by_phone(req: PhoneLoginRequest):
    if not check_sms_verify_code(req.phone, req.code):
        raise HTTPException(400, "验证码错误或已过期")
    return phone_login_user(req.phone, req.invite_code)

@router.post("/api/set_password")
async def set_password(req: SetPasswordRequest, current_user: dict = Depends(get_current_user)):
    return set_password_user(current_user["user_id"], req.password)

@router.put("/api/user/nickname")
async def update_nickname(req: UpdateNicknameRequest, current_user: dict = Depends(get_current_user)):
    return update_nickname_user(current_user["user_id"], req.nickname)

@router.post("/api/password/reset/send_code")
async def password_reset_send_code(current_user: dict = Depends(get_current_user)):
    return send_password_reset_code(current_user["user_id"])

@router.post("/api/password/reset/confirm")
async def password_reset_confirm(req: ResetPasswordConfirmRequest, current_user: dict = Depends(get_current_user)):
    if len(req.password) < 6:
        raise HTTPException(400, "密码至少6位")
    return reset_password_user(current_user["user_id"], req.code, req.password)
