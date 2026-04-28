import uuid
import random
import string
from datetime import datetime
from fastapi import HTTPException
from database import get_db
from db_operations import insert, update, get_one, get_all, upsert
from auth import hash_password, create_access_token, verify_password
from config import ACCESS_TOKEN_EXPIRE_MINUTES
from services.quota_service import get_user_quotas, get_user_membership, update_user_quotas


def get_or_create_user(user_id: str, username: str = None):
    with get_db() as conn:
        if username:
            user = get_one(conn, "users", condition_expr="user_id = %s OR username = %s", 
                         condition_values=[user_id, username])
        else:
            user = get_one(conn, "users", {"user_id": user_id})
        
        if user:
            return user
        
        new_username = username or user_id
        code = generate_unique_invite_code(conn)
        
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
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "invite_code": code,
            "invited_by": "",
            "invite_count": 0,
            "invite_bonus": 0,
            "cocoa_beans": 0,
            "last_sign_date": None,
            "consecutive_days": 0,
            "pdf_quota": 0,
            "copy_quota": 0,
            "mock_quota": 0
        }
        
        insert(conn, "users", user_data)
        return user_data


def register_user(phone: str, password: str, code: str, invite_code: str = ""):
    with get_db() as conn:
        existing = get_one(conn, "users", {"phone": phone})
        if existing:
            raise HTTPException(400, "该手机号已注册")
        
        inviter = None
        inviter_bonus = False
        if invite_code:
            inviter = get_one(conn, "users", {"invite_code": invite_code})
            if inviter:
                from services.quota_service import grant_basic_review_quota
                grant_basic_review_quota(inviter["user_id"], 1, source="invite")
                update(conn, "users", {
                    "invite_count": inviter.get("invite_count", 0) + 1,
                    "invite_bonus": inviter.get("invite_bonus", 0) + 1,
                    "cocoa_beans": inviter.get("cocoa_beans", 0) + 10,
                    "updated_at": datetime.now()
                }, {"user_id": inviter["user_id"]})
                inviter_bonus = True
        
        user_id = f"user_{phone}"
        hashed_pwd = hash_password(password)
        invite_code_new = generate_unique_invite_code(conn)
        
        random_nicknames = ["可可", "洛洛", "安安", "苏苏", "米娅", "悠悠"]
        symbols = ["✦", "✨", "·", "の", "☆", "❤️", "💕", "💖", "💗", "💓", "💝", "♥", "🌸", "🍓", "🌟", "💫", "☄️", "🎇", "🪐"]
        nickname = f"{random.choice(random_nicknames)}{random.choice(symbols)}{phone[-4:]}"
            
        new_user = {
            "user_id": user_id,
            "username": phone,
            "password_hash": hashed_pwd,
            "nickname": nickname,
            "avatar": "",
            "phone": phone,
            "email": "",
            "membership_type": "free",
            "membership_expire_at": None,
            "usage_audio_seconds": 0,
            "usage_count": 0,
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "invite_code": invite_code_new,
            "invited_by": inviter["user_id"] if inviter and inviter_bonus else "",
            "invite_count": 0,
            "invite_bonus": 0,
            "cocoa_beans": 0,
            "last_sign_date": None,
            "consecutive_days": 0,
            "pdf_quota": 0,
            "copy_quota": 0,
            "mock_quota": 0
        }
        
        insert(conn, "users", new_user)
        
        from services.quota_service import grant_basic_review_quota
        initial_review_quota = 1 + (1 if inviter_bonus else 0)
        if initial_review_quota > 0:
            grant_basic_review_quota(user_id, initial_review_quota, source="register")
        
        token = create_access_token({"sub": user_id, "username": phone})
        return {
            "success": True,
            "token": token,
            "user": {
                "user_id": user_id,
                "username": phone,
                "nickname": nickname,
                "membership_type": "free"
            }
        }


def login_user(phone: str, password: str):
    with get_db() as conn:
        user = get_one(conn, "users", {"phone": phone})
        if not user:
            raise HTTPException(400, "手机号或密码错误")
        if not user.get("password_hash"):
            raise HTTPException(400, "该账号未设置密码，请使用验证码登录")
        if not verify_password(password, user.get("password_hash", "")):
            raise HTTPException(400, "手机号或密码错误")
        
        update_data = {
            "last_login_at": datetime.now(),
            "login_count": user.get("login_count", 0) + 1,
            "updated_at": datetime.now()
        }
        
        if "cocoa_beans" not in user:
            update_data["cocoa_beans"] = 0
        if "consecutive_days" not in user:
            update_data["consecutive_days"] = 0
        
        update(conn, "users", update_data, {"phone": phone})
        
        token = create_access_token({"sub": user["user_id"], "username": phone})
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
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            return None
        
        quotas = get_user_quotas(user_id)
        membership = get_user_membership(user_id)
        phone = user.get("phone", "")
        masked_phone = phone[:3] + "****" + phone[-4:] if phone and len(phone) == 11 else phone
        
        completed = get_all(conn, "interview_records", 
                          condition_expr="user_id = %s AND status = %s",
                          condition_values=[user_id, "completed"])
        total_analyzes = len(completed)
        
        # 处理日期格式转换
        created_at = user.get("created_at")
        if created_at and hasattr(created_at, "isoformat"):
            created_at = created_at.isoformat()
        
        last_sign_date = user.get("last_sign_date")
        if last_sign_date and hasattr(last_sign_date, "isoformat"):
            last_sign_date = last_sign_date.isoformat()
        
        membership_expire_at = membership["expire_at"]
        if membership_expire_at and hasattr(membership_expire_at, "isoformat"):
            membership_expire_at = membership_expire_at.isoformat()
        
        return {
            "user_id": user.get("user_id"),
            "username": user.get("username"),
            "nickname": user.get("nickname", user.get("username")),
            "phone": masked_phone,
            "has_password": bool(user.get("password_hash")),
            "avatar": user.get("avatar", ""),
            "membership_type": user.get("membership_type", "free"),
            "total_analyzes": total_analyzes,
            "total_audio_seconds": user.get("usage_audio_seconds", 0),
            "created_at": created_at,
            "invite_code": user.get("invite_code", ""),
            "invite_count": user.get("invite_count", 0),
            "invite_bonus": user.get("invite_bonus", 0),
            "cocoa_beans": user.get("cocoa_beans", 0),
            "signed_days": [],  # 暂从 user_signed_days 查询
            "last_sign_date": last_sign_date,
            "consecutive_days": user.get("consecutive_days", 0),
            "review_quota": quotas["review_quota"],
            "mock_quota": quotas["mock_quota"],
            "membership_plan": membership["plan_id"],
            "membership_expire_at": membership_expire_at
        }


def update_user_profile(user_id: str, nickname: str = None, avatar: str = None):
    with get_db() as conn:
        update_data = {"updated_at": datetime.now()}
        if nickname is not None:
            update_data["nickname"] = nickname
        if avatar is not None:
            update_data["avatar"] = avatar
        
        update(conn, "users", update_data, {"user_id": user_id})
        return True


def update_free_quota(user_id: str, delta: int):
    """已废弃，请使用 quota_service.update_user_quotas 增加 review_quota"""
    from services.quota_service import update_user_quotas
    return update_user_quotas(user_id, review_delta=delta).get("review_quota", 0)


def get_user_field(user_id: str, field: str, default=0):
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        return user.get(field, default) if user else default


def update_user_field(user_id: str, field: str, delta: int):
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            return False
        
        current = user.get(field, 0)
        new_value = max(0, current + delta)
        update_dict = {"updated_at": datetime.now()}
        update_dict[field] = new_value
        update(conn, "users", update_dict, {"user_id": user_id})
        return new_value


def fill_missing_invite_codes():
    with get_db() as conn:
        users = get_all(conn, "users")
        for user in users:
            if not user.get("invite_code"):
                code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
                while get_one(conn, "users", {"invite_code": code}):
                    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
                update(conn, "users", {"invite_code": code, "updated_at": datetime.now()},
                      {"user_id": user["user_id"]})
                print(f"补充邀请码 {code} 给用户 {user['user_id']}")


def generate_unique_invite_code(conn):
    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    while get_one(conn, "users", {"invite_code": code}):
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return code


def phone_login_user(phone: str, invite_code: str = ""):
    with get_db() as conn:
        user = get_one(conn, "users", {"phone": phone})
        
        if user:
            user_id = user["user_id"]
            username = user["username"]
            nickname = user.get("nickname", username)
        else:
            user_id = f"user_{phone}"
            username = phone
            
            random_nicknames = ["可可", "洛洛", "安安", "苏苏", "米娅", "悠悠"]
            symbols = ["✦", "✨", "·", "の", "☆", "❤️", "💕", "💖", "💗", "💓", "💝", "♥", "🌸", "🍓", "🌟", "💫", "☄️", "🎇", "🪐"]
            nickname = f"{random.choice(random_nicknames)}{random.choice(symbols)}{phone[-4:]}"
            
            code = generate_unique_invite_code(conn)
            
            inviter = None
            if invite_code:
                inviter = get_one(conn, "users", {"invite_code": invite_code})
                if inviter:
                    from services.quota_service import grant_basic_review_quota
                    grant_basic_review_quota(inviter["user_id"], 1, source="invite")
                    update(conn, "users", {
                        "invite_count": inviter.get("invite_count", 0) + 1,
                        "invite_bonus": inviter.get("invite_bonus", 0) + 1,
                        "updated_at": datetime.now()
                    }, {"user_id": inviter["user_id"]})
            
            new_user = {
                "user_id": user_id,
                "username": username,
                "password_hash": None,
                "nickname": nickname,
                "avatar": "",
                "phone": phone,
                "email": "",
                "membership_type": "free",
                "membership_expire_at": None,
                "usage_audio_seconds": 0,
                "usage_count": 0,
                "created_at": datetime.now(),
                "updated_at": datetime.now(),
                "invite_code": code,
                "invited_by": inviter["user_id"] if inviter else "",
                "invite_count": 0,
                "invite_bonus": 0,
                "cocoa_beans": 0,
                "last_sign_date": None,
                "consecutive_days": 0,
                "pdf_quota": 0,
                "copy_quota": 0,
                "mock_quota": 0
            }
            
            insert(conn, "users", new_user)
            
            from services.quota_service import grant_basic_review_quota
            initial_review_quota = 1 + (1 if inviter else 0)
            if initial_review_quota > 0:
                grant_basic_review_quota(user_id, initial_review_quota, source="register")
            user = new_user
        
        update_data = {
            "last_login_at": datetime.now(),
            "login_count": user.get("login_count", 0) + 1,
            "updated_at": datetime.now()
        }
        update(conn, "users", update_data, {"user_id": user_id})
        
        token = create_access_token({"sub": user_id, "username": username})
        return {
            "success": True,
            "token": token,
            "user": {
                "user_id": user_id,
                "username": username,
                "nickname": user.get("nickname", username),
                "membership_type": user.get("membership_type", "free")
            }
        }


def set_password_user(user_id: str, password: str):
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            raise HTTPException(404, "用户不存在")
        
        hashed_pwd = hash_password(password)
        update(conn, "users", {
            "password_hash": hashed_pwd,
            "updated_at": datetime.now()
        }, {"user_id": user_id})
        return {"success": True, "message": "密码设置成功"}


def send_password_reset_code(user_id: str):
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            raise HTTPException(404, "用户不存在")
        phone = user.get("phone")
        if not phone:
            raise HTTPException(400, "用户未绑定手机号")
        from services.sms_auth_service import send_sms_verify_code
        success = send_sms_verify_code(phone)
        if not success:
            raise HTTPException(500, "验证码发送失败，请稍后重试")
        return {"success": True, "message": "验证码已发送"}


def reset_password_user(user_id: str, code: str, password: str):
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            raise HTTPException(404, "用户不存在")
        phone = user.get("phone")
        if not phone:
            raise HTTPException(400, "用户未绑定手机号")
        from services.sms_auth_service import check_sms_verify_code
        if not check_sms_verify_code(phone, code):
            raise HTTPException(400, "验证码错误或已过期")
        hashed_pwd = hash_password(password)
        update(conn, "users", {
            "password_hash": hashed_pwd,
            "updated_at": datetime.now()
        }, {"user_id": user_id})
        return {"success": True, "message": "密码重置成功"}


def update_nickname_user(user_id: str, nickname: str):
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            raise HTTPException(404, "用户不存在")
        
        update(conn, "users", {
            "nickname": nickname,
            "updated_at": datetime.now()
        }, {"user_id": user_id})
        return {"success": True, "message": "昵称修改成功"}


def get_user_stats(user_id: str):
    from datetime import datetime, timedelta
    from collections import defaultdict
    import json

    with get_db() as conn:
        completed_records = get_all(conn, "interview_records",
                                    condition_expr="user_id = %s AND status = %s",
                                    condition_values=[user_id, "completed"])
        
        total_optimizations = 0
        for rec in completed_records:
            qa_pairs = rec.get("qa_pairs", [])
            # 处理 MySQL 返回的 JSON
            if isinstance(qa_pairs, str):
                try:
                    qa_pairs = json.loads(qa_pairs)
                except:
                    qa_pairs = []
            elif qa_pairs is None:
                qa_pairs = []
            elif not isinstance(qa_pairs, list):
                qa_pairs = []
            
            total_optimizations += len(qa_pairs)
        
        saved_hours = round(total_optimizations * 0.5, 1)
        
        all_mock_reports = get_all(conn, "mock_interview_reports", {"user_id": user_id})
        total_mock_simulations = len(all_mock_reports)
        
        today = datetime.now().date()
        start_of_week = today - timedelta(days=today.weekday())
        daily_review_counts = defaultdict(int)
        daily_mock_counts = defaultdict(int)
        
        for rec in completed_records:
            created_at = rec["created_at"]
            # 检查是否已经是 datetime 对象
            if hasattr(created_at, "date"):
                created_date = created_at.date()
            else:
                # 如果是字符串，则解析
                created_date = datetime.fromisoformat(created_at).date()
            if start_of_week <= created_date <= today:
                date_str = created_date.isoformat()
                daily_review_counts[date_str] += 1
        
        for report in all_mock_reports:
            created_at = report["created_at"]
            # 检查是否已经是 datetime 对象
            if hasattr(created_at, "date"):
                created_date = created_at.date()
            else:
                # 如果是字符串，则解析
                created_date = datetime.fromisoformat(created_at).date()
            if start_of_week <= created_date <= today:
                date_str = created_date.isoformat()
                daily_mock_counts[date_str] += 1
        
        weekly_review = []
        weekly_mock = []
        for i in range(7):
            date = start_of_week + timedelta(days=i)
            if date > today:
                continue
            date_str = date.isoformat()
            weekly_review.append({
                "date": date_str,
                "count": daily_review_counts.get(date_str, 0)
            })
            weekly_mock.append({
                "date": date_str,
                "count": daily_mock_counts.get(date_str, 0)
            })
        
        return {
            "total_optimizations": total_optimizations,
            "saved_hours": saved_hours,
            "total_mock_simulations": total_mock_simulations,
            "weekly_review": weekly_review,
            "weekly_mock": weekly_mock
        }
