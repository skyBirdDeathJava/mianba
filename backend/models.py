from pydantic import BaseModel
from typing import Optional, List, Dict, Any

class RegisterRequest(BaseModel):
    phone: str
    password: str
    code: str
    invite_code: Optional[str] = ""

class LoginRequest(BaseModel):
    phone: str
    password: str

class SendCodeRequest(BaseModel):
    phone: str

class PhoneLoginRequest(BaseModel):
    phone: str
    code: str
    invite_code: Optional[str] = ""

class SetPasswordRequest(BaseModel):
    password: str

class ResetPasswordSendCodeRequest(BaseModel):
    pass

class ResetPasswordConfirmRequest(BaseModel):
    code: str
    password: str

class UpdateNicknameRequest(BaseModel):
    nickname: str

class AnalyzeRequest(BaseModel):
    dialogue_text: str = ""
    qa_pairs: Optional[List[dict]] = None
    record_id: Optional[str] = None
    resume_text: Optional[str] = ""
    project_text: Optional[str] = ""
    title: str = ""

class CreateOrderRequest(BaseModel):
    product_type: str  # "minutes", "times", "membership"
    product_id: int

class AnalyzeTextRequest(BaseModel):
    qa_pairs: List[dict]
    record_id: Optional[str] = None
    title: str = ""