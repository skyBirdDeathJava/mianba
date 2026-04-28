import uuid
import random
import string
from datetime import datetime
from tinydb import Query
from fastapi import HTTPException
from database import get_db
from auth import hash_password, create_access_token, verify_password
from config import ACCESS_TOKEN_EXPIRE_MINUTES
from services.quota_service import get_user_quotas, get_user_membership, update_user_quotas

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
        # 生成唯一邀请码
        code = generate_unique_invite_code(db)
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
            "invite_code": code,
            "invited_by": "",
            "invite_count": 0,
            "invite_bonus": 0,
            "cocoa_beans": 0,
            "signed_days": [],
            "last_sign_date": "",
            "consecutive_days": 0,
            "pdf_quota": 0,
            "copy_quota": 0,
            "mock_quota": 0
        }
        users.insert(user_data)
        return user_data

def register_user(phone: str, password: str, code: str, invite_code: str = ""):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        
        if users.get(User.phone == phone):
            raise HTTPException(400, "该手机号已注册")
        
        inviter = None
        inviter_bonus = False
        if invite_code:
            inviter = users.get(User.invite_code == invite_code)
            if inviter:
                from services.quota_service import grant_basic_review_quota
                grant_basic_review_quota(inviter["user_id"], 1, source="invite")
                users.update({
                    "invite_count": inviter.get("invite_count", 0) + 1,
                    "invite_bonus": inviter.get("invite_bonus", 0) + 1,
                    "cocoa_beans": inviter.get("cocoa_beans", 0) + 10,
                    "updated_at": datetime.now().isoformat()
                }, User.user_id == inviter["user_id"])
                inviter_bonus = True
        
        user_id = f"user_{phone}"
        hashed_pwd = hash_password(password)
        code = generate_unique_invite_code(db)
        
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
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "invite_code": code,
            "invited_by": inviter["user_id"] if inviter and inviter_bonus else "",
            "invite_count": 0,
            "invite_bonus": 0,
            "cocoa_beans": 0,
            "signed_days": [],
            "last_sign_date": "",
            "consecutive_days": 0,
            "pdf_quota": 0,
            "copy_quota": 0,
            "mock_quota": 0
        }
        users.insert(new_user)
        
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
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.phone == phone)
        if not user:
            raise HTTPException(400, "手机号或密码错误")
        if not user.get("password_hash"):
            raise HTTPException(400, "该账号未设置密码，请使用验证码登录")
        if not verify_password(password, user.get("password_hash", "")):
            raise HTTPException(400, "手机号或密码错误")
        
        update_data = {
            "last_login_at": datetime.now().isoformat(),
            "login_count": user.get("login_count", 0) + 1,
            "updated_at": datetime.now().isoformat()
        }
        if "cocoa_beans" not in user:
            update_data["cocoa_beans"] = 0
        if "signed_days" not in user:
            update_data["signed_days"] = []
        if "last_sign_date" not in user:
            update_data["last_sign_date"] = ""
        if "consecutive_days" not in user:
            update_data["consecutive_days"] = 0
        if "pdf_quota" not in user:
            update_data["pdf_quota"] = 0
        if "copy_quota" not in user:
            update_data["copy_quota"] = 0
        if "mock_quota" not in user:
            update_data["mock_quota"] = 0
        users.update(update_data, User.phone == phone)
        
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
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
        if not user:
            return None
        quotas = get_user_quotas(user_id)
        membership = get_user_membership(user_id)
        phone = user.get("phone", "")
        masked_phone = phone[:3] + "****" + phone[-4:] if phone and len(phone) == 11 else phone
        
        records = db.table("interview_records")
        Record = Query()
        completed = records.search((Record.user_id == user_id) & (Record.status == "completed"))
        total_analyzes = len(completed)
        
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
            "created_at": user.get("created_at"),
            "invite_code": user.get("invite_code", ""),
            "invite_count": user.get("invite_count", 0),
            "invite_bonus": user.get("invite_bonus", 0),
            "cocoa_beans": user.get("cocoa_beans", 0),
            "signed_days": user.get("signed_days", []),
            "last_sign_date": user.get("last_sign_date", ""),
            "consecutive_days": user.get("consecutive_days", 0),
            "review_quota": quotas["review_quota"],
            "mock_quota": quotas["mock_quota"],
            "membership_plan": membership["plan_id"],
            "membership_expire_at": membership["expire_at"]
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

# 废弃原 update_free_quota，改用 quota_service.update_user_quotas
def update_free_quota(user_id: str, delta: int):
    """已废弃，请使用 quota_service.update_user_quotas 增加 review_quota"""
    from services.quota_service import update_user_quotas
    return update_user_quotas(user_id, review_delta=delta).get("review_quota", 0)

def get_user_field(user_id: str, field: str, default=0):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
        return user.get(field, default) if user else default

def update_user_field(user_id: str, field: str, delta: int):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
        if not user:
            return False
        current = user.get(field, 0)
        new_value = max(0, current + delta)
        update_dict = {"updated_at": datetime.now().isoformat()}
        update_dict[field] = new_value
        users.update(update_dict, User.user_id == user_id)
        return new_value

def fill_missing_invite_codes():
    with get_db() as db:
        users = db.table("users")
        User = Query()
        for user in users.all():
            if not user.get("invite_code"):
                code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
                while users.get(User.invite_code == code):
                    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
                users.update({"invite_code": code, "updated_at": datetime.now().isoformat()}, User.user_id == user["user_id"])
                print(f"补充邀请码 {code} 给用户 {user['user_id']}")

def generate_unique_invite_code(db):
    users = db.table("users")
    User = Query()
    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    while users.get(User.invite_code == code):
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return code

def phone_login_user(phone: str, invite_code: str = ""):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        
        # 查找手机号对应的用户
        user = users.get(User.phone == phone)
        
        if user:
            # 用户已存在，直接登录
            user_id = user["user_id"]
            username = user["username"]
            nickname = user.get("nickname", username)
        else:
            # 用户不存在，自动注册
            user_id = f"user_{phone}"
            username = phone

            random_nicknames = ["可可", "洛洛", "安安", "苏苏", "米娅", "悠悠"]
            symbols = ["✦", "✨", "·", "の", "☆", "❤️", "💕", "💖", "💗", "💓", "💝", "♥", "🌸", "🍓", "🌟", "💫", "☄️", "🎇", "🪐"]
            nickname = f"{random.choice(random_nicknames)}{random.choice(symbols)}{phone[-4:]}"
            
            # 生成唯一邀请码
            code = generate_unique_invite_code(db)
            
            # 处理邀请人
            inviter = None
            if invite_code:
                inviter = users.get(User.invite_code == invite_code)
                if inviter:
                    # 邀请新用户送1次分析次数
                    from services.quota_service import grant_basic_review_quota
                    grant_basic_review_quota(inviter["user_id"], 1, source="invite")
                    users.update({
                        "invite_count": inviter.get("invite_count", 0) + 1,
                        "invite_bonus": inviter.get("invite_bonus", 0) + 1,
                        "updated_at": datetime.now().isoformat()
                    }, User.user_id == inviter["user_id"])
            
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
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "invite_code": code,
                "invited_by": inviter["user_id"] if inviter else "",
                "invite_count": 0,
                "invite_bonus": 0,
                "cocoa_beans": 0,
                "signed_days": [],
                "last_sign_date": "",
                "consecutive_days": 0,
                "pdf_quota": 0,
                "copy_quota": 0,
                "mock_quota": 0
            }
            users.insert(new_user)
            
            # 新用户注册送免费次数（基础1次 + 邀请奖励1次）
            from services.quota_service import grant_basic_review_quota
            initial_review_quota = 1 + (1 if inviter else 0)
            if initial_review_quota > 0:
                grant_basic_review_quota(user_id, initial_review_quota, source="register")
            user = new_user
        
        # 更新登录信息
        update_data = {
            "last_login_at": datetime.now().isoformat(),
            "login_count": user.get("login_count", 0) + 1,
            "updated_at": datetime.now().isoformat()
        }
        users.update(update_data, User.user_id == user_id)
        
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
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
        if not user:
            raise HTTPException(404, "用户不存在")
        
        hashed_pwd = hash_password(password)
        users.update({
            "password_hash": hashed_pwd,
            "updated_at": datetime.now().isoformat()
        }, User.user_id == user_id)
        return {"success": True, "message": "密码设置成功"}

def send_password_reset_code(user_id: str):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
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
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
        if not user:
            raise HTTPException(404, "用户不存在")
        phone = user.get("phone")
        if not phone:
            raise HTTPException(400, "用户未绑定手机号")
        from services.sms_auth_service import check_sms_verify_code
        if not check_sms_verify_code(phone, code):
            raise HTTPException(400, "验证码错误或已过期")
        hashed_pwd = hash_password(password)
        users.update({
            "password_hash": hashed_pwd,
            "updated_at": datetime.now().isoformat()
        }, User.user_id == user_id)
        return {"success": True, "message": "密码重置成功"}

def update_nickname_user(user_id: str, nickname: str):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
        if not user:
            raise HTTPException(404, "用户不存在")
        
        users.update({
            "nickname": nickname,
            "updated_at": datetime.now().isoformat()
        }, User.user_id == user_id)
        return {"success": True, "message": "昵称修改成功"}

def get_user_stats(user_id: str):
    from database import get_db
    from tinydb import Query
    from datetime import datetime, timedelta
    from collections import defaultdict
    import json

    with get_db() as db:
        # 1. 累计优化回答数
        records = db.table("interview_records")
        Record = Query()
        completed_records = records.search((Record.user_id == user_id) & (Record.status == "completed"))
        total_optimizations = 0
        for rec in completed_records:
            qa_pairs = rec.get("qa_pairs", [])
            if isinstance(qa_pairs, str):
                try:
                    qa_pairs = json.loads(qa_pairs)
                except:
                    qa_pairs = []
            total_optimizations += len(qa_pairs)

        saved_hours = round(total_optimizations * 0.5, 1)

        # 2. 累计模拟次数
        mock_reports = db.table("mock_interview_reports")
        Mock = Query()
        all_mock_reports = mock_reports.search(Mock.user_id == user_id)
        total_mock_simulations = len(all_mock_reports)

        # 3. 本周每日使用次数（分别统计复盘和模拟）
        today = datetime.now().date()
        start_of_week = today - timedelta(days=today.weekday())
        daily_review_counts = defaultdict(int)
        daily_mock_counts = defaultdict(int)

        for rec in completed_records:
            created_date = datetime.fromisoformat(rec["created_at"]).date()
            if start_of_week <= created_date <= today:
                date_str = created_date.isoformat()
                daily_review_counts[date_str] += 1

        for report in all_mock_reports:
            created_date = datetime.fromisoformat(report["created_at"]).date()
            if start_of_week <= created_date <= today:
                date_str = created_date.isoformat()
                daily_mock_counts[date_str] += 1

        # 生成周趋势数据（未来所有日期，即使今天未全但只到今日）
        weekly_review = []
        weekly_mock = []
        # 保持从周一到周日，但今日之后的不显示（前端或后端都可过滤）
        for i in range(7):
            date = start_of_week + timedelta(days=i)
            if date > today:
                # 只到今日为止，今日之后的日期不加入（可选）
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