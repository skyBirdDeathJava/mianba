from datetime import datetime, timedelta
from database import get_db
from db_operations import insert, update, get_one, get_all, execute_query, execute_update
from services.product_service import get_membership_plan, get_product
from services.constants import PREMIUM_ATTR, BASIC_ATTR
import uuid
import time
import threading

_user_locks = {}

def _get_user_lock(user_id: str) -> threading.RLock:
    if user_id not in _user_locks:
        _user_locks[user_id] = threading.RLock()
    return _user_locks[user_id]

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

def clear_quota_caches(user_id: str = None):
    """清理配额相关缓存"""
    try:
        # 尝试清理所有我们缓存过的函数
        for func_name in ['get_user_quotas', 'get_user_membership', 
                         'get_user_quotas_summary', 'get_user_quota_items']:
            func = globals().get(func_name)
            if func and hasattr(func, 'clear_cache'):
                func.clear_cache()
    except:
        pass

def _clean_expired_items(user_id: str = None):
    """清理过期的配额批次（不扣减，只是标记为0）"""
    with get_db() as conn:
        now = datetime.now()
        condition_expr = "remaining > 0 AND expires_at IS NOT NULL AND expires_at <= %s"
        condition_values = [now]
        if user_id:
            condition_expr += " AND user_id = %s"
            condition_values.append(user_id)
        
        expired = get_all(conn, "user_quota_items", condition_expr=condition_expr, condition_values=condition_values)
        updated_uids = set()
        for rec in expired:
            update(conn, "user_quota_items", {"remaining": 0, "updated_at": datetime.now()}, {"id": rec["id"]})
            updated_uids.add(rec["user_id"])
        for uid in updated_uids:
            clear_quota_caches(uid)
            update_total_quotas(uid)
        return len(expired)

@ttl_cache(ttl_seconds=30)
def get_user_quotas_summary(user_id: str) -> dict:
    """获取用户配额汇总（新逻辑）"""
    _clean_expired_items(user_id)
    with get_db() as conn:
        now = datetime.now()
        
        review_total = 0
        mock_total = 0
        resume_eval_total = 0
        review_premium = 0
        review_basic = 0
        mock_premium = 0
        mock_basic = 0
        
        records = get_all(conn, "user_quota_items", 
                         condition_expr="user_id = %s AND remaining > 0",
                         condition_values=[user_id])
        
        for rec in records:
            valid = True
            expires_at = rec.get("expires_at")
            if expires_at:
                if expires_at <= now:
                    valid = False
            if not valid:
                continue
                
            if rec["quota_type"] == "review":
                review_total += rec["remaining"]
                if rec.get("level") == "premium":
                    review_premium += rec["remaining"]
                else:
                    review_basic += rec["remaining"]
            elif rec["quota_type"] == "mock":
                mock_total += rec["remaining"]
                if rec.get("level") == "premium":
                    mock_premium += rec["remaining"]
                else:
                    mock_basic += rec["remaining"]
            elif rec["quota_type"] == "resume_eval":
                resume_eval_total += rec["remaining"]
        
        return {
            "review_total": review_total,
            "mock_total": mock_total,
            "resume_eval_total": resume_eval_total,
            "review_premium": review_premium,
            "review_basic": review_basic,
            "mock_premium": mock_premium,
            "mock_basic": mock_basic
        }

def update_total_quotas(user_id: str):
    """更新 user_quotas 表中的总配额（保持兼容性）"""
    summary = get_user_quotas_summary(user_id)
    with get_db() as conn:
        existing = get_one(conn, "user_quotas", {"user_id": user_id})
        data = {
            "review_quota": summary["review_total"],
            "mock_quota": summary["mock_total"],
            "review_premium": summary["review_premium"],
            "review_basic": summary["review_basic"],
            "mock_premium": summary["mock_premium"],
            "mock_basic": summary["mock_basic"],
            "updated_at": datetime.now()
        }
        if existing:
            update(conn, "user_quotas", data, {"user_id": user_id})
        else:
            data["created_at"] = datetime.now()
            data["user_id"] = user_id
            insert(conn, "user_quotas", data)

def add_quota(user_id: str, quota_type: str, amount: int, expires_days: int = None, source: str = "purchase", order_id: str = None, level: str = "basic", priority: bool = False, max_duration: int = None, can_export: bool = False, no_watermark: bool = False, copy_allowed: bool = False, history_keep_months: int = 1, product_id: str = None):
    """增加配额（每次购买、邀请、兑换等调用）"""
    with get_db() as conn:
        expires_at = None
        if expires_days:
            expires_at = datetime.now() + timedelta(days=expires_days)
        
        data = {
            "uuid": str(uuid.uuid4()),
            "user_id": user_id,
            "quota_type": quota_type,
            "source": source,
            "remaining": amount,
            "expires_at": expires_at,
            "created_at": datetime.now(),
            "order_id": order_id,
            "level": level,
            "priority": priority,
            "max_duration": max_duration,
            "can_export": can_export,
            "no_watermark": no_watermark,
            "copy_allowed": copy_allowed,
            "history_keep_months": history_keep_months,
            "product_id": product_id,
            "updated_at": datetime.now()
        }
        insert(conn, "user_quota_items", data)
        clear_quota_caches(user_id)
        update_total_quotas(user_id)

def deduct_quota(user_id: str, quota_type: str, amount: int = 1, duration_min: int = None, duration_desc: bool = False) -> bool:
    """扣减配额，顺序：basic（免费赠送）→ premium（次数包），同级别按过期时间升序

    如果传入 duration_min，则会跳过 max_duration < duration_min 的配额项
    duration_desc=True 时同级别内 max_duration 降序（长的优先，用于模拟面试）
    """
    with _get_user_lock(user_id):
        _clean_expired_items(user_id)
        with get_db() as conn:
            now = datetime.now()
            
            remaining = amount
            
            # 1. 先扣减 basic 级别（免费赠送的，如注册/兑换）
            basic_records = get_all(conn, "user_quota_items",
                                    condition_expr="user_id = %s AND quota_type = %s AND remaining > 0 AND level = %s AND (expires_at IS NULL OR expires_at > %s)",
                                    condition_values=[user_id, quota_type, "basic", now])
            if duration_desc:
                basic_records.sort(key=lambda x: (-(x.get("max_duration") if x.get("max_duration") is not None else 99999), x.get("expires_at") is None, x.get("expires_at") or now))
            else:
                basic_records.sort(key=lambda x: (x.get("max_duration") if x.get("max_duration") is not None else 9999, x.get("expires_at") is None, x.get("expires_at") or now))
            
            for rec in basic_records:
                if remaining <= 0:
                    break
                rec_max_dur = rec.get("max_duration")
                if duration_min is not None and rec_max_dur is not None and rec_max_dur < duration_min:
                    continue
                deduct = min(rec["remaining"], remaining)
                new_remaining = rec["remaining"] - deduct
                update(conn, "user_quota_items", {"remaining": new_remaining, "updated_at": datetime.now()}, {"id": rec["id"]})
                remaining -= deduct
            
            # 2. 如果还有剩余，扣减 premium 级别（购买的次数包），按 max_duration(短→长) 再按过期时间(先过期)
            if remaining > 0:
                premium_records = get_all(conn, "user_quota_items",
                                          condition_expr="user_id = %s AND quota_type = %s AND remaining > 0 AND level = %s AND (expires_at IS NULL OR expires_at > %s)",
                                          condition_values=[user_id, quota_type, "premium", now])
                if duration_desc:
                    premium_records.sort(key=lambda x: (-(x.get("max_duration") if x.get("max_duration") is not None else 99999), x.get("expires_at") is None, x.get("expires_at") or now))
                else:
                    premium_records.sort(key=lambda x: (x.get("max_duration") if x.get("max_duration") is not None else 9999, x.get("expires_at") is None, x.get("expires_at") or now))
                
                for rec in premium_records:
                    if remaining <= 0:
                        break
                    rec_max_dur = rec.get("max_duration")
                    if duration_min is not None and rec_max_dur is not None and rec_max_dur < duration_min:
                        continue
                    deduct = min(rec["remaining"], remaining)
                    new_remaining = rec["remaining"] - deduct
                    update(conn, "user_quota_items", {"remaining": new_remaining, "updated_at": datetime.now()}, {"id": rec["id"]})
                    remaining -= deduct
            
            if remaining > 0:
                return False
            
            clear_quota_caches(user_id)
            update_total_quotas(user_id)
            return True

def deduct_quota_with_level(user_id: str, quota_type: str, amount: int = 1, duration_min: int = None, premium_first: bool = False, duration_desc: bool = False) -> tuple:
    """返回 (success, level, max_duration)，顺序：basic → premium

    premium_first=True 时先扣 premium 再扣 basic（用于模拟面试）
    duration_desc=True 时同级别内 max_duration 降序（长的优先，用于模拟面试）
    如果传入 duration_min，则会跳过 max_duration < duration_min 的配额项
    """
    with _get_user_lock(user_id):
        _clean_expired_items(user_id)
        with get_db() as conn:
            now = datetime.now()
            remaining = amount
            used_level = None
            used_max_duration = None
            
            first_level, second_level = ("premium", "basic") if premium_first else ("basic", "premium")
            
            # 1. 先扣第一优先级
            first_records = get_all(conn, "user_quota_items",
                                    condition_expr="user_id = %s AND quota_type = %s AND remaining > 0 AND level = %s AND (expires_at IS NULL OR expires_at > %s)",
                                    condition_values=[user_id, quota_type, first_level, now])
            if duration_desc:
                first_records.sort(key=lambda x: (-(x.get("max_duration") if x.get("max_duration") is not None else 99999), x.get("expires_at") is None, x.get("expires_at") or now))
            else:
                first_records.sort(key=lambda x: (x.get("max_duration") if x.get("max_duration") is not None else 9999, x.get("expires_at") is None, x.get("expires_at") or now))
            
            for rec in first_records:
                if remaining <= 0:
                    break
                rec_max_dur = rec.get("max_duration")
                if duration_min is not None and rec_max_dur is not None and rec_max_dur < duration_min:
                    continue
                deduct = min(rec["remaining"], remaining)
                new_remaining = rec["remaining"] - deduct
                update(conn, "user_quota_items", {"remaining": new_remaining, "updated_at": datetime.now()}, {"id": rec["id"]})
                remaining -= deduct
                used_level = first_level
                if used_max_duration is None:
                    used_max_duration = rec_max_dur
            
            # 2. 再扣第二优先级
            if remaining > 0:
                second_records = get_all(conn, "user_quota_items",
                                          condition_expr="user_id = %s AND quota_type = %s AND remaining > 0 AND level = %s AND (expires_at IS NULL OR expires_at > %s)",
                                          condition_values=[user_id, quota_type, second_level, now])
                if duration_desc:
                    second_records.sort(key=lambda x: (-(x.get("max_duration") if x.get("max_duration") is not None else 99999), x.get("expires_at") is None, x.get("expires_at") or now))
                else:
                    second_records.sort(key=lambda x: (x.get("max_duration") if x.get("max_duration") is not None else 9999, x.get("expires_at") is None, x.get("expires_at") or now))
                
                for rec in second_records:
                    if remaining <= 0:
                        break
                    rec_max_dur = rec.get("max_duration")
                    if duration_min is not None and rec_max_dur is not None and rec_max_dur < duration_min:
                        continue
                    deduct = min(rec["remaining"], remaining)
                    new_remaining = rec["remaining"] - deduct
                    update(conn, "user_quota_items", {"remaining": new_remaining, "updated_at": datetime.now()}, {"id": rec["id"]})
                    remaining -= deduct
                    if used_level is None:
                        used_level = second_level
                    if used_max_duration is None:
                        used_max_duration = rec_max_dur
            
            if remaining > 0:
                return False, None, None
            
            clear_quota_caches(user_id)
            update_total_quotas(user_id)
            return True, used_level, used_max_duration

def has_quota(user_id: str, quota_type: str) -> bool:
    """检查是否有可用配额（不扣减）"""
    summary = get_user_quotas_summary(user_id)
    if quota_type == "review":
        return summary.get("review_total", 0) > 0
    elif quota_type == "resume_eval":
        return summary.get("resume_eval_total", 0) > 0
    else:
        return summary.get("mock_total", 0) > 0

@ttl_cache(ttl_seconds=30)
def get_user_quotas(user_id: str):
    """返回旧格式的配额字典（兼容现有代码）"""
    summary = get_user_quotas_summary(user_id)
    return {
        "review_quota": summary.get("review_total", 0),
        "review_quota_expire": None,
        "mock_quota": summary.get("mock_total", 0),
        "mock_quota_expire": None,
        "resume_eval_quota": summary.get("resume_eval_total", 0)
    }

def update_user_quotas(user_id: str, review_delta=0, mock_delta=0, review_expire=None, mock_expire=None):
    if review_delta > 0:
        add_quota(user_id, "review", review_delta, expires_days=None, source="manual")
    if mock_delta > 0:
        add_quota(user_id, "mock", mock_delta, expires_days=None, source="manual")
    return get_user_quotas(user_id)

def clean_expired_membership(user_id: str = None):
    """清理过期的会员记录，重置 plan_id 为空并同步更新 users 表"""
    with get_db() as conn:
        now = datetime.now()
        if user_id:
            expired = get_all(conn, "user_membership",
                             condition_expr="user_id = %s AND expire_at IS NOT NULL AND expire_at < %s AND plan_id IS NOT NULL",
                             condition_values=[user_id, now])
        else:
            expired = get_all(conn, "user_membership",
                             condition_expr="expire_at IS NOT NULL AND expire_at < %s AND plan_id IS NOT NULL",
                             condition_values=[now])
        for m in expired:
            uid = m["user_id"]
            update(conn, "user_membership", {"plan_id": None}, {"user_id": uid})
            try:
                update(conn, "users", {"membership_type": "free"}, {"user_id": uid})
            except:
                pass
            clear_quota_caches(uid)
        return len(expired)

def get_user_membership(user_id: str):
    clean_expired_membership(user_id)
    with get_db() as conn:
        m = get_one(conn, "user_membership", {"user_id": user_id})
        if not m:
            data = {
                "user_id": user_id,
                "plan_id": None,
                "expire_at": None,
                "started_at": None,
                "review_used": 0,
                "mock_used": 0,
                "last_review_date": None,
                "last_mock_date": None
            }
            insert(conn, "user_membership", data)
            return data
        
        # 转换日期格式为字符串（如果需要）
        result = dict(m)
        if result.get("expire_at") and hasattr(result["expire_at"], "isoformat"):
            result["expire_at"] = result["expire_at"].isoformat()
        if result.get("started_at") and hasattr(result["started_at"], "isoformat"):
            result["started_at"] = result["started_at"].isoformat()
        if result.get("created_at") and hasattr(result["created_at"], "isoformat"):
            result["created_at"] = result["created_at"].isoformat()
        if result.get("updated_at") and hasattr(result["updated_at"], "isoformat"):
            result["updated_at"] = result["updated_at"].isoformat()
        # 处理 last_review_date / last_mock_date —— 保留为 date 对象，不转字符串
        for dk in ["last_review_date", "last_mock_date"]:
            v = result.get(dk)
            if v and hasattr(v, "isoformat"):
                result[dk] = v
        return result

def set_user_membership(user_id: str, plan_id: str, duration_days: int = None):
    with get_db() as conn:
        existing = get_one(conn, "user_membership", {"user_id": user_id})
        
        old_expire_at = None
        old_plan_id = None
        if existing:
            old_expire_at = existing.get("expire_at")
            old_plan_id = existing.get("plan_id")
        
        now = datetime.now()
        
        # 终身会员：永不过期
        if plan_id == "lifetime":
            expire_at = None
        elif duration_days:
            # 计算旧会员的剩余到期时间（如果还没过期）
            base_time = now
            if old_expire_at and old_expire_at > now:
                base_time = old_expire_at
            expire_at = base_time + timedelta(days=duration_days)
        else:
            expire_at = None
        
        # 降级保护：如果新 plan 等级低于旧 plan，保留更高的等级
        priority = {"lifetime": 5, "annual": 4, "quarterly": 3, "monthly": 2, "basic": 1}
        final_plan_id = plan_id
        if old_plan_id and priority.get(old_plan_id, 0) > priority.get(plan_id, 0):
            final_plan_id = old_plan_id
        
        data = {
            "plan_id": final_plan_id,
            "expire_at": expire_at,
            "started_at": now,
            "review_used": 0,
            "mock_used": 0
        }
        
        if existing:
            update(conn, "user_membership", data, {"user_id": user_id})
        else:
            data["user_id"] = user_id
            data["created_at"] = now
            data["last_review_date"] = None
            data["last_mock_date"] = None
            insert(conn, "user_membership", data)
        
        # 同步更新 users 表的 membership_type 字段
        try:
            update(conn, "users", {"membership_type": final_plan_id}, {"user_id": user_id})
        except:
            pass
        
        clear_quota_caches(user_id)

def consume_membership_quota(user_id: str, quota_type: str) -> bool:
    """扣减会员日次数，过期会员自动失效，每日自动重置已用次数"""
    with _get_user_lock(user_id):
        m = get_user_membership(user_id)
        if not m["plan_id"]:
            return False
        if m.get("expire_at"):
            try:
                expire_date = m["expire_at"]
                if isinstance(expire_date, str):
                    expire_date = datetime.fromisoformat(expire_date)
                if expire_date < datetime.now():
                    return False
            except:
                pass
        plan = get_membership_plan(m["plan_id"])
        if not plan:
            return False
        daily_limit = plan.get("review_daily") if quota_type == "review" else plan.get("mock_daily")
        if not daily_limit:
            return False
        used_key = "review_used" if quota_type == "review" else "mock_used"
        date_key = "last_review_date" if quota_type == "review" else "last_mock_date"
        today = datetime.now().date()
        last_date = m.get(date_key)
        if isinstance(last_date, datetime):
            last_date = last_date.date()
        current_used = m.get(used_key, 0)
        if last_date != today:
            current_used = 0
        if current_used >= daily_limit:
            return False
        with get_db() as conn:
            update(conn, "user_membership", {used_key: current_used + 1, date_key: today}, {"user_id": user_id})
        clear_quota_caches(user_id)
        return True

def check_and_deduct_review(user_id: str, duration_min: int = None) -> bool:
    if deduct_quota(user_id, "review", 1, duration_min=duration_min):
        return True
    return consume_membership_quota(user_id, "review")

def check_and_deduct_review_with_level(user_id: str, duration_min: int = None) -> tuple:
    success, level, _ = deduct_quota_with_level(user_id, "review", 1, duration_min=duration_min)
    if success:
        return True, level
    if consume_membership_quota(user_id, "review"):
        return True, "membership"
    return False, None

def refund_quota(user_id: str, level: str = None, duration_min: int = None, quota_type: str = "review"):
    """归还已扣减的配额（ASR/LLM 失败时调用）"""
    with _get_user_lock(user_id):
        if level == "membership":
            m = get_user_membership(user_id)
            used_key = "review_used" if quota_type == "review" else "mock_used"
            date_key = "last_review_date" if quota_type == "review" else "last_mock_date"
            today = datetime.now().date()
            current_used = m.get(used_key, 0)
            last_date = m.get(date_key)
            if isinstance(last_date, datetime):
                last_date = last_date.date()
            if last_date == today and current_used > 0:
                with get_db() as conn:
                    update(conn, "user_membership", {used_key: current_used - 1}, {"user_id": user_id})
                clear_quota_caches(user_id)
                return True
            return False
        elif level in ("basic", "premium"):
            with get_db() as conn:
                now = datetime.now()
                items = get_all(conn, "user_quota_items",
                               condition_expr="user_id = %s AND quota_type = %s AND level = %s AND (expires_at IS NULL OR expires_at > %s)",
                               condition_values=[user_id, quota_type, level, now])
                if not items:
                    return False
                items.sort(key=lambda x: (x.get("max_duration") or 9999, x.get("expires_at") is not None, x.get("expires_at") or now))
                for item in items:
                    rec_max_dur = item.get("max_duration")
                    if duration_min is not None and rec_max_dur is not None and rec_max_dur < duration_min:
                        continue
                    update(conn, "user_quota_items", {"remaining": item["remaining"] + 1, "updated_at": datetime.now()}, {"id": item["id"]})
                    clear_quota_caches(user_id)
                    update_total_quotas(user_id)
                    return True
            return False
    return False

# ──────────────────────────────────────────────
# pending_ops：扣配额后流程中断时的兜底退款机制
# ──────────────────────────────────────────────
def create_pending_op(user_id: str, op_type: str = "review", level: str = "basic", duration_min: int = None) -> str:
    """扣配额前创建待完成操作记录。若流程中断（worker OOM/502），定时清理会发现并退款"""
    import uuid
    op_id = str(uuid.uuid4())
    with get_db() as conn:
        insert(conn, "pending_ops", {
            "op_id": op_id,
            "user_id": user_id,
            "op_type": op_type,
            "level": level,
            "duration_min": duration_min,
            "status": "pending",
            "created_at": datetime.now()
        })
    return op_id

def complete_pending_op(op_id: str):
    """流程正常完成，标记已完成"""
    if not op_id:
        return
    with get_db() as conn:
        update(conn, "pending_ops", {"status": "completed"}, {"op_id": op_id})

def fail_pending_op(op_id: str):
    """流程明确失败，标记已失败"""
    if not op_id:
        return
    with get_db() as conn:
        update(conn, "pending_ops", {"status": "failed"}, {"op_id": op_id})

def clean_orphaned_pending_ops(max_minutes: int = 10):
    """清理超时未完成的 pending_ops，自动退款（供定时任务调用）"""
    from datetime import timedelta
    from db_operations import get_all
    cutoff = datetime.now() - timedelta(minutes=max_minutes)
    count = 0
    with get_db() as conn:
        ops = get_all(conn, "pending_ops",
                      condition_expr="status = 'pending' AND created_at < %s",
                      condition_values=[cutoff])
        for op in ops:
            try:
                refund_quota(
                    user_id=op["user_id"],
                    level=op.get("level"),
                    duration_min=op.get("duration_min"),
                    quota_type=op.get("op_type", "review")
                )
                update(conn, "pending_ops", {"status": "refunded"}, {"op_id": op["op_id"]})
                count += 1
                print(f"[ORPHAN-REFUND] refunded op_id={op['op_id']} user={op['user_id']}")
            except Exception as e:
                print(f"[ORPHAN-REFUND] ERROR refunding op_id={op['op_id']}: {e}")
    return count


def check_and_deduct_mock(user_id: str) -> bool:
    with _get_user_lock(user_id):
        if consume_membership_quota(user_id, "mock"):
            return True
        return deduct_quota(user_id, "mock", 1, duration_desc=True)

def check_and_deduct_mock_with_level(user_id: str) -> tuple:
    """返回 (success, level, max_duration)，模拟面试顺序：会员日额度 → premium（不限时优先）→ basic"""
    if consume_membership_quota(user_id, "mock"):
        return True, "membership", None
    success, level, max_duration = deduct_quota_with_level(user_id, "mock", 1, premium_first=True, duration_desc=True)
    if success:
        return True, level, max_duration
    return False, None, None

def check_and_deduct_resume_eval(user_id: str) -> bool:
    return deduct_quota(user_id, "resume_eval", 1)

def has_review_quota(user_id: str) -> bool:
    m = get_user_membership(user_id)
    if m.get("plan_id"):
        if m.get("expire_at"):
            try:
                expire_date = m["expire_at"]
                if isinstance(expire_date, str):
                    expire_date = datetime.fromisoformat(expire_date)
                if expire_date >= datetime.now():
                    plan = get_membership_plan(m["plan_id"])
                    if plan:
                        daily_limit = plan.get("review_daily", 0)
                        today = datetime.now().date()
                        last_date = m.get("last_review_date")
                        if isinstance(last_date, datetime):
                            last_date = last_date.date()
                        used = m.get("review_used", 0)
                        if last_date != today:
                            used = 0
                        if used < daily_limit:
                            return True
            except:
                pass
        else:
            plan = get_membership_plan(m["plan_id"])
            if plan:
                daily_limit = plan.get("review_daily", 0)
                today = datetime.now().date()
                last_date = m.get("last_review_date")
                if isinstance(last_date, datetime):
                    last_date = last_date.date()
                used = m.get("review_used", 0)
                if last_date != today:
                    used = 0
                if used < daily_limit:
                    return True
    return has_quota(user_id, "review")

def get_user_max_review_duration(user_id: str) -> int:
    m = get_user_membership(user_id)
    if m.get("plan_id"):
        if m.get("expire_at"):
            try:
                expire_date = m["expire_at"]
                if isinstance(expire_date, str):
                    expire_date = datetime.fromisoformat(expire_date)
                if expire_date >= datetime.now():
                    plan = get_membership_plan(m["plan_id"])
                    if plan:
                        today = datetime.now().date()
                        last_date = m.get("last_review_date")
                        if isinstance(last_date, datetime):
                            last_date = last_date.date()
                        used = m.get("review_used", 0)
                        if last_date != today:
                            used = 0
                        if used < plan.get("review_daily", 0):
                            return plan.get("max_duration", 90)
            except:
                pass
        else:
            plan = get_membership_plan(m["plan_id"])
            if plan:
                today = datetime.now().date()
                last_date = m.get("last_review_date")
                if isinstance(last_date, datetime):
                    last_date = last_date.date()
                used = m.get("review_used", 0)
                if last_date != today:
                    used = 0
                if used < plan.get("review_daily", 0):
                    return plan.get("max_duration", 90)
    
    with get_db() as conn:
        now = datetime.now()
        premium_items = get_all(conn, "user_quota_items",
                                 condition_expr="user_id = %s AND quota_type = %s AND remaining > 0 AND level = %s AND (expires_at IS NULL OR expires_at > %s)",
                                 condition_values=[user_id, "review", "premium", now])
        if premium_items:
            max_duration = 0
            for rec in premium_items:
                dur = rec.get("max_duration")
                if dur:
                    max_duration = max(max_duration, dur)
                else:
                    order_id = rec.get("order_id")
                    if order_id:
                        product = get_product_by_order(order_id)
                        if product and product.get("max_duration"):
                            max_duration = max(max_duration, product["max_duration"])
            if max_duration > 0:
                return max_duration
            return 90
        
        basic_items = get_all(conn, "user_quota_items",
                              condition_expr="user_id = %s AND quota_type = %s AND remaining > 0 AND level = %s AND (expires_at IS NULL OR expires_at > %s)",
                              condition_values=[user_id, "review", "basic", now])
        if basic_items:
            max_duration = 0
            for rec in basic_items:
                dur = rec.get("max_duration")
                if dur:
                    max_duration = max(max_duration, dur)
            if max_duration > 0:
                return max_duration
            return 30
    
    return 0

def get_user_max_mock_duration(user_id: str, level: str = None) -> int:
    """根据实际消耗的配额等级返回模拟面试时长限制
    - membership: 不限时
    - premium: 不限时
    - basic: 根据 max_duration 值，None 为不限时
    """
    if level:
        if level == "basic":
            pass
        else:
            return 0

    m = get_user_membership(user_id)
    if m.get("plan_id"):
        if m.get("expire_at"):
            try:
                expire_date = m["expire_at"]
                if isinstance(expire_date, str):
                    expire_date = datetime.fromisoformat(expire_date)
                if expire_date >= datetime.now():
                    return 0
            except:
                pass
        else:
            return 0

    with get_db() as conn:
        now = datetime.now()

        premium_items = get_all(conn, "user_quota_items",
                                 condition_expr="user_id = %s AND quota_type = %s AND remaining > 0 AND level = %s AND (expires_at IS NULL OR expires_at > %s)",
                                 condition_values=[user_id, "mock", "premium", now])
        if premium_items:
            return 0

        basic_items = get_all(conn, "user_quota_items",
                              condition_expr="user_id = %s AND quota_type = %s AND remaining > 0 AND level = %s AND (expires_at IS NULL OR expires_at > %s)",
                              condition_values=[user_id, "mock", "basic", now])
        if basic_items:
            max_duration = 0
            for rec in basic_items:
                dur = rec.get("max_duration")
                if dur is None:
                    return 0
                max_duration = max(max_duration, dur)
            if max_duration > 0:
                return max_duration
            return 30

    return 0

def get_product_by_order(order_id: str):
    with get_db() as conn:
        order = get_one(conn, "orders", {"order_id": order_id})
        if order:
            return get_product(order.get("product_id"))
    return None

def grant_basic_review_quota(user_id: str, amount: int, source: str = "register"):
    add_quota(user_id, "review", amount, expires_days=30, source=source, level="basic", priority=False, max_duration=30, can_export=False, no_watermark=False, copy_allowed=False, history_keep_months=1)

def grant_basic_mock_quota(user_id: str, amount: int, source: str = "exchange"):
    add_quota(user_id, "mock", amount, expires_days=30, source=source, level="basic", priority=False, max_duration=30, can_export=False, no_watermark=False, copy_allowed=False, history_keep_months=1)

def grant_register_review_quota(user_id: str, amount: int):
    add_quota(user_id, "review", amount, expires_days=30, source="register", level="basic", priority=False, max_duration=90, can_export=False, no_watermark=False, copy_allowed=False, history_keep_months=1)

def grant_register_mock_quota(user_id: str, amount: int):
    add_quota(user_id, "mock", amount, expires_days=30, source="register", level="basic", priority=False, max_duration=None, can_export=False, no_watermark=False, copy_allowed=False, history_keep_months=1)

def grant_basic_resume_eval_quota(user_id: str, amount: int, source: str = "register"):
    add_quota(user_id, "resume_eval", amount, expires_days=30, source=source, level="basic", priority=False, max_duration=None, can_export=False, no_watermark=False, copy_allowed=False, history_keep_months=1)

def grant_premium_review_quota(user_id: str, amount: int, expires_days: int = None, source: str = "purchase", order_id: str = None, max_duration: int = None, product_id: str = None):
    add_quota(user_id, "review", amount, expires_days=expires_days, source=source, order_id=order_id, level=PREMIUM_ATTR["level"], priority=PREMIUM_ATTR["priority"], max_duration=max_duration, can_export=True, no_watermark=True, copy_allowed=True, history_keep_months=12, product_id=product_id)

def grant_premium_mock_quota(user_id: str, amount: int, expires_days: int = None, source: str = "purchase", order_id: str = None, max_duration: int = None, product_id: str = None):
    add_quota(user_id, "mock", amount, expires_days=expires_days, source=source, order_id=order_id, level=PREMIUM_ATTR["level"], priority=PREMIUM_ATTR["priority"], max_duration=max_duration, can_export=True, no_watermark=True, copy_allowed=True, history_keep_months=12, product_id=product_id)

def grant_user_benefits(user_id: str, product_id: str, order_id: str = None, quantity: int = 1):
    product = get_product(product_id)
    if not product:
        return
    ptype = product["type"]
    if ptype == "review_times":
        times = product["times"] * quantity
        expire_days = product.get("expire_days")
        max_duration = product.get("max_duration")
        grant_premium_review_quota(user_id, times, expires_days=expire_days, source="purchase", order_id=order_id, max_duration=max_duration, product_id=product_id)
    elif ptype == "mock_times":
        times = product["times"] * quantity
        expire_days = product.get("expire_days")
        max_duration = product.get("max_duration")
        grant_premium_mock_quota(user_id, times, expires_days=expire_days, source="purchase", order_id=order_id, max_duration=max_duration, product_id=product_id)
    elif ptype == "bundle":
        review_times = product["review_times"] * quantity
        mock_times = product["mock_times"] * quantity
        expire_days = product.get("expire_days")
        max_duration = product.get("max_duration")
        grant_premium_review_quota(user_id, review_times, expires_days=expire_days, source="purchase", order_id=order_id, max_duration=max_duration, product_id=product_id)
        grant_premium_mock_quota(user_id, mock_times, expires_days=expire_days, source="purchase", order_id=order_id, max_duration=None, product_id=product_id)
    elif ptype == "membership":
        plan_id = product["plan_id"]
        plan = get_membership_plan(plan_id)
        if plan:
            duration = plan.get("duration_days")
            set_user_membership(user_id, plan_id, duration)

def has_export_permission(user_id: str) -> bool:
    m = get_user_membership(user_id)
    if m.get("plan_id"):
        if m.get("expire_at"):
            try:
                expire_date = m["expire_at"]
                if isinstance(expire_date, str):
                    expire_date = datetime.fromisoformat(expire_date)
                if expire_date >= datetime.now():
                    return True
            except:
                pass
        else:
            return True
    
    _clean_expired_items(user_id)
    with get_db() as conn:
        now = datetime.now()
        records = get_all(conn, "user_quota_items",
                         condition_expr="user_id = %s AND remaining > 0 AND can_export = 1 AND (expires_at IS NULL OR expires_at > %s)",
                         condition_values=[user_id, now])
        return len(records) > 0

def has_copy_permission(user_id: str) -> bool:
    m = get_user_membership(user_id)
    if m.get("plan_id"):
        if m.get("expire_at"):
            try:
                expire_date = m["expire_at"]
                if isinstance(expire_date, str):
                    expire_date = datetime.fromisoformat(expire_date)
                if expire_date >= datetime.now():
                    return True
            except:
                pass
        else:
            return True
    
    _clean_expired_items(user_id)
    with get_db() as conn:
        now = datetime.now()
        records = get_all(conn, "user_quota_items",
                         condition_expr="user_id = %s AND remaining > 0 AND copy_allowed = 1 AND (expires_at IS NULL OR expires_at > %s)",
                         condition_values=[user_id, now])
        return len(records) > 0

@ttl_cache(ttl_seconds=30)
def get_user_quota_items(user_id: str):
    _clean_expired_items(user_id)
    with get_db() as conn:
        now = datetime.now()
        records = get_all(conn, "user_quota_items",
                         condition_expr="user_id = %s AND remaining > 0 AND (expires_at IS NULL OR expires_at > %s)",
                         condition_values=[user_id, now])
        
        package_map = {}
        for rec in records:
            product_id = rec.get("product_id")
            source = rec.get("source", "unknown")
            quota_type = rec.get("quota_type")
            level = rec.get("level", "basic")
            
            if product_id:
                key = f"product_{product_id}"
            else:
                key = f"source_{source}_{quota_type}_{level}"
            
            if key not in package_map:
                product_name = None
                max_duration = rec.get("max_duration")
                item_level = rec.get("level", "basic")
                item_source = rec.get("source", "unknown")
                if product_id:
                    product = get_product(product_id)
                    if product:
                        product_name = product.get("name")
                        if max_duration is None:
                            max_duration = product.get("max_duration")

                if not product_name:
                    if source == "register":
                        if quota_type == "review":
                            product_name = "注册赠送 深度复盘"
                        elif quota_type == "resume_eval":
                            product_name = "注册赠送 简历评估"
                        else:
                            product_name = "注册赠送 深度模拟"
                    elif source == "invite":
                        if quota_type == "review":
                            product_name = "邀请奖励 快速复盘"
                        elif quota_type == "resume_eval":
                            product_name = "邀请奖励 简历评估"
                        else:
                            product_name = "邀请奖励 标准模拟"
                    elif source == "exchange":
                        if quota_type == "review":
                            product_name = "兑换 快速复盘"
                        elif quota_type == "resume_eval":
                            product_name = "兑换 简历评估"
                        else:
                            product_name = "兑换 标准模拟"
                    elif source == "purchase":
                        if quota_type == "review":
                            dur_map = {30: "快速复盘", 45: "标准复盘", 60: "高级复盘", 90: "深度复盘"}
                            product_name = dur_map.get(max_duration, "复盘")
                        elif quota_type == "resume_eval":
                            product_name = "简历评估"
                        else:
                            product_name = "标准模拟"
                    else:
                        if quota_type == "review":
                            product_name = f"{'专业' if item_level == 'premium' else '快速'}复盘"
                        elif quota_type == "resume_eval":
                            product_name = "简历评估"
                        else:
                            product_name = "标准模拟"
                
                expires_at = rec.get("expires_at")
                if expires_at and hasattr(expires_at, "isoformat"):
                    expires_at = expires_at.isoformat()
                
                package_map[key] = {
                    "product_id": product_id,
                    "product_name": product_name,
                    "source": source,
                    "level": level,
                    "max_duration": max_duration,
                    "review_times": 0,
                    "mock_times": 0,
                    "resume_eval_times": 0,
                    "expires_at": expires_at,
                    "can_export": rec.get("can_export", False),
                    "no_watermark": rec.get("no_watermark", False),
                    "copy_allowed": rec.get("copy_allowed", False),
                    "priority": rec.get("priority", False),
                    "history_keep_months": rec.get("history_keep_months", 1)
                }
            
            if quota_type == "review":
                package_map[key]["review_times"] += rec.get("remaining", 0)
            elif quota_type == "resume_eval":
                package_map[key]["resume_eval_times"] = package_map[key].get("resume_eval_times", 0) + rec.get("remaining", 0)
            else:
                package_map[key]["mock_times"] += rec.get("remaining", 0)
        
        result = []
        for pkg in package_map.values():
            max_dur = pkg["max_duration"]
            duration_text = ""
            if pkg["review_times"] > 0:
                dur = max_dur if max_dur is not None else 30
                duration_text += f"⏱️ 录音时长最长{dur}分钟/次"
            if pkg["mock_times"] > 0:
                if duration_text:
                    duration_text += "   "
                if max_dur is None:
                    duration_text += "⏰ 模拟时长不限"
                else:
                    duration_text += f"⏰ 模拟时长最长{max_dur}分钟/次"
            if not duration_text and pkg["resume_eval_times"] > 0:
                duration_text = "⏱️ 每次评估时长不限"
            
            badges = []
            
            # 只有付费购买的 premium 次数包才展示权益标签，免费/兑换/赠送/会员赠品均不展示
            is_purchased_premium = pkg["product_id"] and pkg["source"] == "purchase" and pkg["level"] == "premium"
            if is_purchased_premium:
                has_review = pkg["review_times"] > 0
                has_mock = pkg["mock_times"] > 0
                has_resume = pkg["resume_eval_times"] > 0

                if has_review:
                    badges.append("🎙️ 资深专家复盘")
                    badges.append(f"⏱️ 录音最长{max_dur if max_dur else 30}分钟")
                    badges.append("📊 问答对提取")
                if has_mock:
                    badges.append("🤖 AI真实面试模拟")
                    badges.append("⏰ AI模拟时长不限")
                    badges.append("📝 逐题评分+反馈")
                    badges.append("🎬 面试视频回放")
                if not has_resume:
                    badges.append("📆 报告永久保存")
                    badges.append("✍️ 全文复制")
                    badges.append("💾 导出PDF")
                    badges.append("✨ 无水印")
                    badges.append("🚀 优先处理")

                if has_resume:
                    badges = []
            
            result.append({
                "product_id": pkg["product_id"],
                "product_name": pkg["product_name"],
                "source": pkg["source"],
                "level": pkg["level"],
                "review_times": pkg["review_times"],
                "mock_times": pkg["mock_times"],
                "resume_eval_times": pkg["resume_eval_times"],
                "duration_text": duration_text,
                "expires_at": pkg["expires_at"],
                "badges": badges
            })
        
        return result
