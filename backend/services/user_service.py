import uuid
import random
import string
from datetime import datetime
from tinydb import Query
from fastapi import HTTPException
from database import get_db
from auth import hash_password, create_access_token, verify_password
from config import ACCESS_TOKEN_EXPIRE_MINUTES

def get_or_create_user(user_id: str, username: str = None):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        if username:
            user = users.get((User.user_id == user_id) | (User.username == username))
        else:
            user = users.get(User.user_id == user_id)
        if user:
            return user
        new_username = username or user_id
        user_data = {
            "user_id": user_id,
            "username": new_username,
            "password_hash": None,
            "nickname": new_username,
            "avatar": "",
            "phone": "",
            "email": "",
            "membership_type": "free",
            "membership_expire_at": None,
            "usage_audio_seconds": 0,
            "usage_count": 0,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "free_quota": 0,
            "invite_code": "",
            "invited_by": "",
            "invite_count": 0,
            "invite_bonus": 0
        }
        users.insert(user_data)
        return user_data

def register_user(username: str, password: str, nickname: str = "", invite_code: str = ""):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        if users.get(User.username == username):
            raise HTTPException(400, "用户名已存在")
        inviter = None
        inviter_bonus = False
        if invite_code:
            inviter = users.get(User.invite_code == invite_code)
            if inviter:
                if inviter.get("invite_count", 0) < 5 and inviter.get("free_quota", 0) < 10:
                    new_free = min(inviter.get("free_quota", 0) + 1, 10)
                    users.update({
                        "free_quota": new_free,
                        "invite_count": inviter.get("invite_count", 0) + 1,
                        "invite_bonus": inviter.get("invite_bonus", 0) + 1,
                        "updated_at": datetime.now().isoformat()
                    }, User.user_id == inviter["user_id"])
                    inviter_bonus = True
        user_id = f"user_{username}"
        hashed_pwd = hash_password(password)
        # 生成唯一邀请码
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        while users.get(User.invite_code == code):
            code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        free_quota = 3 + (1 if inviter_bonus else 0)
        new_user = {
            "user_id": user_id,
            "username": username,
            "password_hash": hashed_pwd,
            "nickname": nickname or username,
            "avatar": "",
            "phone": "",
            "email": "",
            "membership_type": "free",
            "membership_expire_at": None,
            "usage_audio_seconds": 0,
            "usage_count": 0,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "free_quota": free_quota,
            "invite_code": code,
            "invited_by": inviter["user_id"] if inviter and inviter_bonus else "",
            "invite_count": 0,
            "invite_bonus": 0
        }
        users.insert(new_user)
        token = create_access_token({"sub": user_id, "username": username})
        return {
            "success": True,
            "token": token,
            "user": {
                "user_id": user_id,
                "username": username,
                "nickname": new_user["nickname"],
                "membership_type": "free"
            }
        }

def login_user(username: str, password: str):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.username == username)
        if not user or not verify_password(password, user.get("password_hash", "")):
            raise HTTPException(400, "用户名或密码错误")
        users.update({
            "last_login_at": datetime.now().isoformat(),
            "login_count": user.get("login_count", 0) + 1,
            "updated_at": datetime.now().isoformat()
        }, User.username == username)
        token = create_access_token({"sub": user["user_id"], "username": username})
        return {
            "success": True,
            "token": token,
            "user": {
                "user_id": user["user_id"],
                "username": user["username"],
                "nickname": user.get("nickname", user["username"]),
                "membership_type": user.get("membership_type", "free")
            }
        }

def get_user_info(user_id: str):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
        if not user:
            return None
        return {
            "user_id": user.get("user_id"),
            "username": user.get("username"),
            "nickname": user.get("nickname", user.get("username")),
            "avatar": user.get("avatar", ""),
            "membership_type": user.get("membership_type", "free"),
            "total_analyzes": user.get("usage_count", 0),
            "total_audio_seconds": user.get("usage_audio_seconds", 0),
            "created_at": user.get("created_at"),
            "free_quota": user.get("free_quota", 0),
            "invite_code": user.get("invite_code", ""),
            "invite_count": user.get("invite_count", 0),
            "invite_bonus": user.get("invite_bonus", 0)
        }

def update_user_profile(user_id: str, nickname: str = None, avatar: str = None):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        update_data = {"updated_at": datetime.now().isoformat()}
        if nickname is not None:
            update_data["nickname"] = nickname
        if avatar is not None:
            update_data["avatar"] = avatar
        users.update(update_data, User.user_id == user_id)
        return True

def update_free_quota(user_id: str, delta: int):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
        if user:
            new_quota = max(0, user.get("free_quota", 0) + delta)
            users.update({"free_quota": new_quota, "updated_at": datetime.now().isoformat()}, User.user_id == user_id)
            return new_quota
    return 0