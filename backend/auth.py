import hashlib
import hmac
from datetime import datetime, timedelta
from jose import jwt, JWTError
from fastapi import HTTPException, Header
from config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES
from database import MYSQL_CONFIG
from pymysql.cursors import DictCursor
import pymysql

def get_mysql_conn():
    return pymysql.connect(**MYSQL_CONFIG)

def hash_password(password: str) -> str:
    return hmac.new(SECRET_KEY.encode('utf-8'), password.encode('utf-8'), hashlib.sha256).hexdigest()

def verify_password(plain: str, hashed: str) -> bool:
    if hmac.compare_digest(hash_password(plain), hashed):
        return True
    legacy = hashlib.sha256(plain.encode('utf-8')).hexdigest()
    return hmac.compare_digest(legacy, hashed)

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

def _get_user_by_id(user_id: str):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE user_id = %s", [user_id])
            return cursor.fetchone()
    finally:
        conn.close()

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
    user = _get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="用户不存在")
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
    user = _get_user_by_id(user_id)
    return user
