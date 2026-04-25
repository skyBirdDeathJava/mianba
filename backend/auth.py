import hashlib
from datetime import datetime, timedelta
from jose import jwt, JWTError
from fastapi import HTTPException, Header
from tinydb import Query
from config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES
from database import get_db

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def verify_password(plain: str, hashed: str) -> bool:
    return hash_password(plain) == hashed

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None

async def get_current_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="未登录")
    if authorization.startswith("Bearer "):
        token = authorization[7:]
    else:
        token = authorization
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Token无效或已过期")
    user_id = payload.get("sub")
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
    if not user:
        raise HTTPException(status_code=401, detail="用户不存在")
    # 默认字段
    user.setdefault("free_quota", 0)
    user.setdefault("invite_code", "")
    user.setdefault("invited_by", "")
    user.setdefault("invite_count", 0)
    user.setdefault("invite_bonus", 0)
    return user


async def get_current_user_optional(authorization: str = Header(None)):
    if not authorization:
        return None
    if authorization.startswith("Bearer "):
        token = authorization[7:]
    else:
        token = authorization
    payload = decode_access_token(token)
    if not payload:
        return None
    user_id = payload.get("sub")
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
    if not user:
        return None
    user.setdefault("free_quota", 0)
    user.setdefault("invite_code", "")
    user.setdefault("invited_by", "")
    user.setdefault("invite_count", 0)
    user.setdefault("invite_bonus", 0)
    return user