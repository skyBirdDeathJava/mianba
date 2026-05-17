import uuid
import json
import random
import string
from datetime import datetime
from fastapi import HTTPException
from database import MYSQL_CONFIG
from pymysql.cursors import DictCursor
import pymysql
from auth import hash_password, create_access_token, verify_password
from config import ACCESS_TOKEN_EXPIRE_MINUTES, AUTHOR_PHONE
from services.quota_service import get_user_quotas, get_user_membership, update_user_quotas
from utils.helpers import mask_phone
import time
from utils.crypto_utils import encrypt_phone, decrypt_phone, hash_phone

# 昵称颜色对（昵称颜色, 手机尾号颜色）
NICKNAME_COLOR_PAIRS = [
    ["#FF6B6B", "#4ECDC4"],
    ["#A855F7", "#F59E0B"],
    ["#EC4899", "#14B8A6"],
    ["#3B82F6", "#F97316"],
    ["#8B5CF6", "#10B981"],
    ["#FF6B6B", "#48C9B0"],
    ["#E74C3C", "#3498DB"],
    ["#9B59B6", "#2ECC71"],
    ["#1ABC9C", "#E67E22"],
    ["#FF6B6B", "#A855F7"],
]

# 缓存装饰器 - 带TTL的缓存
def ttl_cache(ttl_seconds=30):
    """简单的TTL缓存装饰器，30秒过期"""
    cache = {}
    def decorator(func):
        def wrapper(*args, **kwargs):
            key = (args, frozenset(kwargs.items()))
            current_time = time.time()
            print(f"[CACHE] Checking cache for {func.__name__} with key {args} {kwargs}")
            if key in cache:
                value, expire_time = cache[key]
                if current_time < expire_time:
                    print(f"[CACHE] Hit cache for {func.__name__}")
                    return value
            print(f"[CACHE] Miss cache for {func.__name__}")
            # 缓存miss，调用函数
            result = func(*args, **kwargs)
            cache[key] = (result, current_time + ttl_seconds)
            return result
        
        # 添加清理缓存的方法
        def clear_cache():
            cache.clear()
            print(f"[CACHE] Cleared cache for {func.__name__}")
        
        wrapper.clear_cache = clear_cache
        return wrapper
    return decorator

# 全局清理用户相关缓存
def clear_user_caches(user_id: str = None):
    """清理用户相关缓存，如果没有指定user_id，清理所有"""
    try:
        get_user_info.clear_cache()
        get_user_stats.clear_cache()
        # 清理配额相关缓存
        from services.quota_service import clear_quota_caches
        clear_quota_caches(user_id)
    except:
        import traceback
        traceback.print_exc()

def get_mysql_conn():
    return pymysql.connect(**MYSQL_CONFIG)

def _get_user_by_condition(condition_sql: str, values: list):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute(f"SELECT * FROM users WHERE {condition_sql} LIMIT 1", values)
            return cursor.fetchone()
    finally:
        conn.close()

def _update_user(user_id: str, update_data: dict):
    conn = get_mysql_conn()
    try:
        with conn.cursor() as cursor:
            set_clause = ", ".join([f"{k} = %s" for k in update_data.keys()])
            values = [_json_dumps(v) for v in update_data.values()]
            values.append(user_id)
            cursor.execute(f"UPDATE users SET {set_clause} WHERE user_id = %s", values)
            conn.commit()
    finally:
        conn.close()

def _json_dumps(val):
    if isinstance(val, (list, dict)):
        return __import__('json').dumps(val, ensure_ascii=False)
    return val

def _insert_user(user_data: dict):
    conn = get_mysql_conn()
    try:
        with conn.cursor() as cursor:
            keys = list(user_data.keys())
            placeholders = ", ".join(["%s"] * len(keys))
            values = [_json_dumps(v) for v in user_data.values()]
            sql = f"INSERT INTO users ({', '.join(keys)}) VALUES ({placeholders})"
            cursor.execute(sql, values)
            conn.commit()
    finally:
        conn.close()

def generate_unique_invite_code():
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
            cursor.execute("SELECT COUNT(*) as cnt FROM users WHERE invite_code = %s", [code])
            while cursor.fetchone()["cnt"] > 0:
                code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
                cursor.execute("SELECT COUNT(*) as cnt FROM users WHERE invite_code = %s", [code])
            return code
    finally:
        conn.close()

def get_or_create_user(user_id: str, username: str = None):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            if username:
                cursor.execute("SELECT * FROM users WHERE user_id = %s OR username = %s LIMIT 1", [user_id, username])
            else:
                cursor.execute("SELECT * FROM users WHERE user_id = %s LIMIT 1", [user_id])
            user = cursor.fetchone()
            if user:
                return user
            
            new_username = username or user_id
            code = generate_unique_invite_code()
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
                "last_sign_date": None,
                "consecutive_days": 0,
                "pdf_quota": 0,
                "copy_quota": 0,
                "mock_quota": 0,
                "nickname_colors": random.choice(NICKNAME_COLOR_PAIRS)
            }
            _insert_user(user_data)
            return user_data
    finally:
        conn.close()

def register_user(phone: str, password: str, code: str, invite_code: str = ""):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            phone_encrypted = encrypt_phone(phone)
            phone_hashed = hash_phone(phone)
            cursor.execute("SELECT * FROM users WHERE phone_hash = %s LIMIT 1", [phone_hashed])
            existing = cursor.fetchone()
            if existing:
                raise HTTPException(400, "该手机号已注册")
            
            inviter = None
            inviter_bonus = False
            if invite_code:
                cursor.execute("SELECT * FROM users WHERE invite_code = %s LIMIT 1", [invite_code])
                inviter = cursor.fetchone()
                if inviter:
                    from services.quota_service import grant_basic_review_quota
                    grant_basic_review_quota(inviter["user_id"], 1, source="invite")
                    _update_user(inviter["user_id"], {
                        "invite_count": inviter.get("invite_count", 0) + 1,
                        "invite_bonus": inviter.get("invite_bonus", 0) + 1,
                        "cocoa_beans": inviter.get("cocoa_beans", 0) + 10,
                        "updated_at": datetime.now().isoformat()
                    })
                    inviter_bonus = True
                    clear_user_caches(inviter["user_id"])
            
            user_id = f"user_{phone}"
            hashed_pwd = hash_password(password)
            code_val = generate_unique_invite_code()
            
            random_nicknames = ["可可", "洛洛", "安安", "苏苏", "米娅", "悠悠"]
            symbols = ["✨", "❤️", "💕", "💖", "💗", "💓", "💝", "🌸", "🍓", "🌟", "💫", "☄️", "🎇", "🪐"]
            nickname = f"{random.choice(random_nicknames)}{random.choice(symbols)}{phone[-4:]}"
            
            new_user = {
                "user_id": user_id,
                "username": phone,
                "password_hash": hashed_pwd,
                "nickname": nickname,
                "avatar": "",
                "phone": phone_encrypted,
                "phone_hash": phone_hashed,
                "email": "",
                "membership_type": "free",
                "membership_expire_at": None,
                "usage_audio_seconds": 0,
                "usage_count": 0,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "invite_code": code_val,
                "invited_by": inviter["user_id"] if inviter and inviter_bonus else "",
                "invite_count": 0,
                "invite_bonus": 0,
                "cocoa_beans": 0,
                "last_sign_date": None,
                "consecutive_days": 0,
                "pdf_quota": 0,
                "copy_quota": 0,
                "mock_quota": 0,
                "nickname_colors": random.choice(NICKNAME_COLOR_PAIRS)
            }
            _insert_user(new_user)
            
            from services.quota_service import grant_basic_review_quota, grant_basic_resume_eval_quota, grant_basic_mock_quota
            grant_basic_review_quota(user_id, 1, source="register")
            grant_basic_mock_quota(user_id, 1, source="register")
            grant_basic_resume_eval_quota(user_id, 2, source="register")
            if inviter_bonus:
                _update_user(user_id, {
                    "cocoa_beans": 10,
                    "updated_at": datetime.now().isoformat()
                })
            
            token = create_access_token({"sub": user_id, "username": phone})
            return {
                "success": True,
                "token": token,
                "user": {
                    "user_id": mask_phone(user_id),
                    "username": mask_phone(phone),
                    "nickname": nickname,
                    "membership_type": "free"
                }
            }
    finally:
        conn.close()

def login_user(phone: str, password: str):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            phone_hashed = hash_phone(phone)
            cursor.execute("SELECT * FROM users WHERE phone_hash = %s LIMIT 1", [phone_hashed])
            user = cursor.fetchone()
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
            _update_user(user["user_id"], update_data)
            clear_user_caches(user["user_id"])
            
            token = create_access_token({"sub": user["user_id"], "username": phone})
            return {
                "success": True,
                "token": token,
                "user": {
                    "user_id": mask_phone(user["user_id"]),
                    "username": mask_phone(user["username"]),
                    "nickname": user.get("nickname", mask_phone(user["username"])),
                    "membership_type": user.get("membership_type", "free")
                }
            }
    finally:
        conn.close()

@ttl_cache(ttl_seconds=30)
def get_user_info(user_id: str):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE user_id = %s LIMIT 1", [user_id])
            user = cursor.fetchone()
            if not user:
                return None
            quotas = get_user_quotas(user_id)
            membership = get_user_membership(user_id)
            encrypted_phone = user.get("phone", "")
            phone = ""
            try:
                phone = decrypt_phone(encrypted_phone) if encrypted_phone else ""
            except Exception:
                phone = encrypted_phone
            masked_phone = phone[:3] + "****" + phone[-4:] if phone and len(phone) == 11 else (phone or "")
            
            cursor.execute("SELECT COUNT(*) as cnt FROM interview_records WHERE user_id = %s AND status = 'completed' AND deleted != 1", [user_id])
            total_analyzes = cursor.fetchone()["cnt"]

            # 从 user_signed_days 表获取签到记录
            cursor.execute("SELECT sign_date FROM user_signed_days WHERE user_id = %s ORDER BY sign_date", [user_id])
            signed_day_rows = cursor.fetchall()
            signed_days = [row["sign_date"].isoformat() if hasattr(row["sign_date"], 'isoformat') else row["sign_date"] for row in signed_day_rows]

            # 实时判断会员是否已过期
            membership_type = user.get("membership_type", "free")
            membership_plan = membership.get("plan_id")
            if membership_type != "free" and membership_plan:
                expire_at = membership.get("expire_at")
                if expire_at:
                    try:
                        if isinstance(expire_at, str):
                            expire_at = datetime.fromisoformat(expire_at.replace("Z", "+00:00"))
                        if expire_at < datetime.now():
                            membership_type = "free"
                            membership_plan = None
                    except Exception:
                        pass
            
            # 解析 nickname_colors
            raw_colors = user.get("nickname_colors")
            nickname_colors = []
            if raw_colors:
                try:
                    parsed = json.loads(raw_colors) if isinstance(raw_colors, str) else raw_colors
                    if isinstance(parsed, list) and len(parsed) >= 2:
                        nickname_colors = parsed[:2]
                except Exception:
                    pass

            return {
                "user_id": mask_phone(user.get("user_id")),
                "username": mask_phone(user.get("username")),
                "nickname": user.get("nickname", mask_phone(user.get("username"))),
                "phone": masked_phone,
                "has_password": bool(user.get("password_hash")),
                "avatar": user.get("avatar", ""),
                "membership_type": membership_type,
                "total_analyzes": total_analyzes,
                "total_audio_seconds": user.get("usage_audio_seconds", 0),
                "created_at": user.get("created_at"),
                "invite_code": user.get("invite_code", ""),
                "invite_count": user.get("invite_count", 0),
                "invite_bonus": user.get("invite_bonus", 0),
                "cocoa_beans": user.get("cocoa_beans", 0),
                "signed_days": signed_days,
                "last_sign_date": user.get("last_sign_date", ""),
                "consecutive_days": user.get("consecutive_days", 0),
                "review_quota": quotas["review_quota"],
                "mock_quota": quotas["mock_quota"],
                "membership_plan": membership_plan,
                "membership_expire_at": membership["expire_at"],
                "is_author": phone == AUTHOR_PHONE,
                "nickname_colors": nickname_colors
            }
    finally:
        conn.close()

def update_user_profile(user_id: str, nickname: str = None, avatar: str = None):
    update_data = {"updated_at": datetime.now().isoformat()}
    if nickname is not None:
        update_data["nickname"] = nickname
    if avatar is not None:
        update_data["avatar"] = avatar
    _update_user(user_id, update_data)
    clear_user_caches(user_id)
    return True

def update_free_quota(user_id: str, delta: int):
    from services.quota_service import update_user_quotas
    return update_user_quotas(user_id, review_delta=delta).get("review_quota", 0)

def get_user_field(user_id: str, field: str, default=0):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE user_id = %s LIMIT 1", [user_id])
            user = cursor.fetchone()
            return user.get(field, default) if user else default
    finally:
        conn.close()

def update_user_field(user_id: str, field: str, delta: int):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE user_id = %s LIMIT 1", [user_id])
            user = cursor.fetchone()
            if not user:
                return False
            current = user.get(field, 0)
            new_value = max(0, current + delta)
            _update_user(user_id, {"updated_at": datetime.now().isoformat(), field: new_value})
            clear_user_caches(user_id)
            return new_value
    finally:
        conn.close()

def fill_missing_invite_codes():
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE invite_code IS NULL OR invite_code = ''")
            for user in cursor.fetchall():
                code = generate_unique_invite_code()
                _update_user(user["user_id"], {"invite_code": code, "updated_at": datetime.now().isoformat()})
                print(f"补充邀请码 {code} 给用户 {user['user_id']}")
    finally:
        conn.close()

def phone_login_user(phone: str, invite_code: str = ""):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            phone_encrypted = encrypt_phone(phone)
            phone_hashed = hash_phone(phone)
            cursor.execute("SELECT * FROM users WHERE phone_hash = %s LIMIT 1", [phone_hashed])
            user = cursor.fetchone()
            
            if user:
                user_id = user["user_id"]
                username = user["username"]
                nickname = user.get("nickname", username)
            else:
                user_id = f"user_{phone}"
                username = phone

                random_nicknames = ["可可", "洛洛", "安安", "苏苏", "米娅", "悠悠", "轩轩", "然然"]
                symbols = ["✨", "❤️", "💕", "💖", "💗", "💓", "💝", "🌸", "🍓", "🌟", "💫", "☄️", "🎇", "🪐"]
                nickname = f"{random.choice(random_nicknames)}{random.choice(symbols)}{phone[-4:]}"
                
                code_val = generate_unique_invite_code()
                
                inviter = None
                inviter_bonus = False
                if invite_code:
                    cursor.execute("SELECT * FROM users WHERE invite_code = %s LIMIT 1", [invite_code])
                    inviter = cursor.fetchone()
                    if inviter:
                        from services.quota_service import grant_basic_review_quota
                        grant_basic_review_quota(inviter["user_id"], 1, source="invite")
                        _update_user(inviter["user_id"], {
                            "invite_count": inviter.get("invite_count", 0) + 1,
                            "invite_bonus": inviter.get("invite_bonus", 0) + 1,
                            "cocoa_beans": inviter.get("cocoa_beans", 0) + 10,
                            "updated_at": datetime.now().isoformat()
                        })
                        inviter_bonus = True
                        clear_user_caches(inviter["user_id"])
                
                new_user = {
                    "user_id": user_id,
                    "username": username,
                    "password_hash": None,
                    "nickname": nickname,
                    "avatar": "",
                    "phone": phone_encrypted,
                    "phone_hash": phone_hashed,
                    "email": "",
                    "membership_type": "free",
                    "membership_expire_at": None,
                    "usage_audio_seconds": 0,
                    "usage_count": 0,
                    "created_at": datetime.now().isoformat(),
                    "updated_at": datetime.now().isoformat(),
                    "invite_code": code_val,
                    "invited_by": inviter["user_id"] if inviter else "",
                    "invite_count": 0,
                    "invite_bonus": 0,
                    "cocoa_beans": 0,
                    "last_sign_date": None,
                    "consecutive_days": 0,
                    "pdf_quota": 0,
                    "copy_quota": 0,
                    "mock_quota": 0,
                    "nickname_colors": random.choice(NICKNAME_COLOR_PAIRS)
                }
                _insert_user(new_user)
                
                from services.quota_service import grant_basic_review_quota, grant_basic_resume_eval_quota, grant_basic_mock_quota
                grant_basic_review_quota(user_id, 1, source="register")
                grant_basic_mock_quota(user_id, 1, source="register")
                grant_basic_resume_eval_quota(user_id, 2, source="register")
                if inviter_bonus:
                    _update_user(user_id, {
                        "cocoa_beans": 10,
                        "updated_at": datetime.now().isoformat()
                    })
                user = new_user
            
            _update_user(user_id, {
                "last_login_at": datetime.now().isoformat(),
                "login_count": user.get("login_count", 0) + 1,
                "updated_at": datetime.now().isoformat()
            })
            clear_user_caches(user_id)
            
            token = create_access_token({"sub": user_id, "username": username})
            return {
                "success": True,
                "token": token,
                "user": {
                    "user_id": mask_phone(user_id),
                    "username": mask_phone(username),
                    "nickname": user.get("nickname", mask_phone(username)),
                    "membership_type": user.get("membership_type", "free")
                }
            }
    finally:
        conn.close()

def set_password_user(user_id: str, password: str):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE user_id = %s LIMIT 1", [user_id])
            user = cursor.fetchone()
            if not user:
                raise HTTPException(404, "用户不存在")
            
            hashed_pwd = hash_password(password)
            _update_user(user_id, {
                "password_hash": hashed_pwd,
                "updated_at": datetime.now().isoformat()
            })
            clear_user_caches(user_id)
            return {"success": True, "message": "密码设置成功"}
    finally:
        conn.close()

def send_password_reset_code(user_id: str):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE user_id = %s LIMIT 1", [user_id])
            user = cursor.fetchone()
            if not user:
                raise HTTPException(404, "用户不存在")
            encrypted_phone = user.get("phone")
            if not encrypted_phone:
                raise HTTPException(400, "用户未绑定手机号")
            phone = decrypt_phone(encrypted_phone)
            from services.sms_auth_service import send_sms_verify_code
            success = send_sms_verify_code(phone)
            if not success:
                raise HTTPException(500, "验证码发送失败，请稍后重试")
            return {"success": True, "message": "验证码已发送"}
    finally:
        conn.close()

def reset_password_user(user_id: str, code: str, password: str):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE user_id = %s LIMIT 1", [user_id])
            user = cursor.fetchone()
            if not user:
                raise HTTPException(404, "用户不存在")
            encrypted_phone = user.get("phone")
            if not encrypted_phone:
                raise HTTPException(400, "用户未绑定手机号")
            phone = decrypt_phone(encrypted_phone)
            from services.sms_auth_service import check_sms_verify_code
            if not check_sms_verify_code(phone, code):
                raise HTTPException(400, "验证码错误或已过期")
            hashed_pwd = hash_password(password)
            _update_user(user_id, {
                "password_hash": hashed_pwd,
                "updated_at": datetime.now().isoformat()
            })
            clear_user_caches(user_id)
            return {"success": True, "message": "密码重置成功"}
    finally:
        conn.close()

def update_nickname_user(user_id: str, nickname: str):
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE user_id = %s LIMIT 1", [user_id])
            user = cursor.fetchone()
            if not user:
                raise HTTPException(404, "用户不存在")
            
            _update_user(user_id, {
                "nickname": nickname,
                "updated_at": datetime.now().isoformat()
            })
            clear_user_caches(user_id)
            return {"success": True, "message": "昵称修改成功"}
    finally:
        conn.close()

@ttl_cache(ttl_seconds=30)
def get_user_stats(user_id: str):
    import time
    from datetime import datetime, timedelta
    from collections import defaultdict

    print(f"[DEBUG] get_user_stats called for {user_id}")
    t1 = time.time()

    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            t2 = time.time()
            print(f"[DEBUG] get_mysql_conn took {t2 - t1:.2f}s")

            # 1. 计算复盘次数 - 统计所有复盘记录
            cursor.execute("""
                SELECT COUNT(*) as cnt FROM interview_records WHERE user_id = %s AND deleted != 1
            """, [user_id])
            total_reviews = cursor.fetchone()["cnt"]

            # 2. 计算累计优化回答数（QA 对总数）
            cursor.execute("""
                SELECT qa_pairs FROM interview_records WHERE user_id = %s AND deleted != 1
            """, [user_id])
            total_qa_pairs = 0
            row_count = 0
            for rec in cursor.fetchall():
                row_count += 1
                qa = rec.get("qa_pairs", "[]")
                if qa is None:
                    continue
                if isinstance(qa, str):
                    import json
                    try:
                        parsed = json.loads(qa)
                        if isinstance(parsed, list):
                            total_qa_pairs += len(parsed)
                    except:
                        pass
                elif isinstance(qa, (list, tuple)):
                    total_qa_pairs += len(qa)
            print(f"[DEBUG] total_qa_pairs: rows={row_count}, total={total_qa_pairs}")
            saved_hours = round(total_qa_pairs * 0.5, 1)

            # 2. 模拟面试统计（已改用 mock_interview_reports 表）
            t4 = time.time()
            cursor.execute("SELECT COUNT(*) as mock_count FROM mock_interview_reports WHERE user_id = %s AND deleted != 1", [user_id])
            total_mock_simulations = cursor.fetchone()["mock_count"]

            t5 = time.time()
            print(f"[DEBUG] fetch mock count took {t5 - t4:.2f}s")

            # 3. 周数据统计（从周日开始，适配前端图表库默认）
            today = datetime.now().date()
            start_of_week = today - timedelta(days=(today.weekday() + 1) % 7)

            # 统计本周复盘
            cursor.execute("""
                SELECT DATE(created_at) as dt, COUNT(*) as cnt
                FROM interview_records WHERE user_id = %s AND deleted != 1
                    AND created_at >= %s GROUP BY DATE(created_at)
            """, [user_id, start_of_week.isoformat()])

            daily_review_counts = defaultdict(int)
            for row in cursor.fetchall():
                dt = row["dt"]
                if isinstance(dt, datetime):
                    dt = dt.date()
                date_str = dt.isoformat()
                daily_review_counts[date_str] = row["cnt"]

            # 统计本周模拟
            cursor.execute("""
                SELECT DATE(created_at) as dt, COUNT(*) as cnt
                FROM mock_interview_reports WHERE user_id = %s AND deleted != 1
                    AND created_at >= %s GROUP BY DATE(created_at)
            """, [user_id, start_of_week.isoformat()])

            daily_mock_counts = defaultdict(int)
            for row in cursor.fetchall():
                dt = row["dt"]
                if isinstance(dt, datetime):
                    dt = dt.date()
                date_str = dt.isoformat()
                daily_mock_counts[date_str] = row["cnt"]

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

        t6 = time.time()
        print(f"[DEBUG] get_user_stats total: {t6 - t1:.2f}s")
        return {
            "total_optimizations": total_qa_pairs,
            "saved_hours": saved_hours,
            "total_mock_simulations": total_mock_simulations,
            "total_reviews": total_reviews,
            "total_qa_pairs": total_qa_pairs,
            "weekly_review": weekly_review,
            "weekly_mock": weekly_mock
        }
    finally:
        conn.close()
