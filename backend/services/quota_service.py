from datetime import datetime, timedelta
from database import get_db
from tinydb import Query
from services.product_service import get_membership_plan, get_product
from services.constants import PREMIUM_ATTR, BASIC_ATTR
import uuid

# ========== 新配额明细操作 ========== 

def _clean_expired_items(user_id: str = None):
    """清理过期的配额批次（不扣减，只是标记为0）"""
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        now = datetime.now().isoformat()
        
        query = (Item.remaining > 0) & (Item.expires_at != None) & (Item.expires_at <= now)
        if user_id:
            query = query & (Item.user_id == user_id)
        
        expired = items.search(query)
        for rec in expired:
            items.update({"remaining": 0}, Item.id == rec["id"])

def get_user_quotas_summary(user_id: str) -> dict:
    """获取用户配额汇总（新逻辑）"""
    _clean_expired_items(user_id)
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        now = datetime.now().isoformat()
        
        review_total = 0
        mock_total = 0
        review_premium = 0
        review_basic = 0
        mock_premium = 0
        mock_basic = 0
        
        records = items.search((Item.user_id == user_id) & (Item.remaining > 0))
        
        for rec in records:
            if rec["expires_at"] is None or rec["expires_at"] > now:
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
        
        return {
            "review_total": review_total,
            "mock_total": mock_total,
            "review_premium": review_premium,
            "review_basic": review_basic,
            "mock_premium": mock_premium,
            "mock_basic": mock_basic
        }

def update_total_quotas(user_id: str):
    """更新 user_quotas 表中的总配额（保持兼容性）"""
    summary = get_user_quotas_summary(user_id)
    with get_db() as db:
        quotas = db.table("user_quotas")
        Quota = Query()
        quotas.update({
            "review_quota": summary["review_total"],
            "mock_quota": summary["mock_total"]
        }, Quota.user_id == user_id)

def add_quota(user_id: str, quota_type: str, amount: int, expires_days: int = None, source: str = "purchase", order_id: str = None, level: str = "basic", priority: bool = False, max_duration: int = None, can_export: bool = False, no_watermark: bool = False, copy_allowed: bool = False, history_keep_months: int = 1, product_id: str = None):
    """增加配额（每次购买、邀请、兑换等调用）"""
    with get_db() as db:
        items = db.table("user_quota_items")
        expires_at = None
        if expires_days:
            expires_at = (datetime.now() + timedelta(days=expires_days)).isoformat()
        items.insert({
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "quota_type": quota_type,  # "review" 或 "mock"
            "source": source,
            "remaining": amount,
            "expires_at": expires_at,
            "created_at": datetime.now().isoformat(),
            "order_id": order_id,
            "level": level,
            "priority": priority,
            "max_duration": max_duration,
            "can_export": can_export,
            "no_watermark": no_watermark,
            "copy_allowed": copy_allowed,
            "history_keep_months": history_keep_months,
            "product_id": product_id
        })
        update_total_quotas(user_id)

def deduct_quota(user_id: str, quota_type: str, amount: int = 1) -> bool:
    """扣减配额，按优先级和过期时间优先（先过期的先扣）"""
    _clean_expired_items(user_id)
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        now = datetime.now().isoformat()
        
        # 1. 先扣减 premium 级别（优先级高）
        premium_records = items.search(
            (Item.user_id == user_id) &
            (Item.quota_type == quota_type) &
            (Item.remaining > 0) &
            (Item.level == "premium") &
            ((Item.expires_at == None) | (Item.expires_at > now))
        )
        # 排序：有 expires_at 的按时间升序，null 的放在最后
        premium_records.sort(key=lambda x: (x.get("expires_at") is not None, x.get("expires_at", "")))
        
        remaining = amount
        for rec in premium_records:
            if remaining <= 0:
                break
            deduct = min(rec["remaining"], remaining)
            new_remaining = rec["remaining"] - deduct
            items.update({"remaining": new_remaining}, Item.id == rec["id"])
            remaining -= deduct
        
        # 2. 如果还有剩余，扣减 basic 级别
        if remaining > 0:
            basic_records = items.search(
                (Item.user_id == user_id) &
                (Item.quota_type == quota_type) &
                (Item.remaining > 0) &
                (Item.level == "basic") &
                ((Item.expires_at == None) | (Item.expires_at > now))
            )
            basic_records.sort(key=lambda x: (x.get("expires_at") is not None, x.get("expires_at", "")))
            
            for rec in basic_records:
                if remaining <= 0:
                    break
                deduct = min(rec["remaining"], remaining)
                new_remaining = rec["remaining"] - deduct
                items.update({"remaining": new_remaining}, Item.id == rec["id"])
                remaining -= deduct

        if remaining > 0:
            return False  # 次数不足

        update_total_quotas(user_id)
        return True

def deduct_quota_with_level(user_id: str, quota_type: str, amount: int = 1) -> tuple:
    """
    扣减配额，返回 (success, level)
    success: bool
    level: 'premium' 或 'basic' 或 None
    """
    _clean_expired_items(user_id)
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        now = datetime.now().isoformat()

        remaining = amount
        used_level = None

        premium_records = items.search(
            (Item.user_id == user_id) &
            (Item.quota_type == quota_type) &
            (Item.remaining > 0) &
            (Item.level == "premium") &
            ((Item.expires_at == None) | (Item.expires_at > now))
        )
        premium_records.sort(key=lambda x: (x.get("expires_at") is not None, x.get("expires_at", "")))

        for rec in premium_records:
            if remaining <= 0:
                break
            deduct = min(rec["remaining"], remaining)
            new_remaining = rec["remaining"] - deduct
            items.update({"remaining": new_remaining}, Item.id == rec["id"])
            remaining -= deduct
            used_level = "premium"

        if remaining > 0:
            basic_records = items.search(
                (Item.user_id == user_id) &
                (Item.quota_type == quota_type) &
                (Item.remaining > 0) &
                (Item.level == "basic") &
                ((Item.expires_at == None) | (Item.expires_at > now))
            )
            basic_records.sort(key=lambda x: (x.get("expires_at") is not None, x.get("expires_at", "")))

            for rec in basic_records:
                if remaining <= 0:
                    break
                deduct = min(rec["remaining"], remaining)
                new_remaining = rec["remaining"] - deduct
                items.update({"remaining": new_remaining}, Item.id == rec["id"])
                remaining -= deduct
                if used_level is None:
                    used_level = "basic"

        if remaining > 0:
            return False, None

        update_total_quotas(user_id)
        return True, used_level

def has_quota(user_id: str, quota_type: str) -> bool:
    """检查是否有可用配额（不扣减）"""
    summary = get_user_quotas_summary(user_id)
    if quota_type == "review":
        return summary.get("review_total", 0) > 0
    else:
        return summary.get("mock_total", 0) > 0

# ========== 兼容旧接口（方便调用） ========== 

def get_user_quotas(user_id: str):
    """返回旧格式的配额字典（兼容现有代码）"""
    summary = get_user_quotas_summary(user_id)
    return {
        "review_quota": summary.get("review_total", 0),
        "review_quota_expire": None,  # 不再使用单一过期时间
        "mock_quota": summary.get("mock_total", 0),
        "mock_quota_expire": None
    }

def update_user_quotas(user_id: str, review_delta=0, mock_delta=0, review_expire=None, mock_expire=None):
    """
    兼容旧接口，但实际使用新逻辑：增加配额时使用 add_quota，扣减使用 deduct_quota
    此函数仅用于增加配额（review_delta > 0 或 mock_delta > 0），不支持过期时间。
    """
    if review_delta > 0:
        add_quota(user_id, "review", review_delta, expires_days=None, source="manual")
    if mock_delta > 0:
        add_quota(user_id, "mock", mock_delta, expires_days=None, source="manual")
    # 返回更新后的配额
    return get_user_quotas(user_id)

# ========== 会员相关（保持不变） ========== 

def get_user_membership(user_id: str):
    with get_db() as db:
        memberships = db.table("user_membership")
        Member = Query()
        m = memberships.get(Member.user_id == user_id)
        if not m:
            m = {
                "user_id": user_id,
                "plan_id": None,
                "expire_at": None,
                "week_start": None,
                "review_used_week": 0,
                "mock_used_week": 0
            }
            memberships.insert(m)
        return m

def set_user_membership(user_id: str, plan_id: str, duration_days: int = None):
    with get_db() as db:
        memberships = db.table("user_membership")
        Member = Query()
        expire_at = None
        if duration_days:
            expire_at = (datetime.now() + timedelta(days=duration_days)).isoformat()
        today = datetime.now().date()
        week_start = today - timedelta(days=today.weekday())
        update_data = {
            "plan_id": plan_id,
            "expire_at": expire_at,
            "week_start": week_start.isoformat(),
            "review_used_week": 0,
            "mock_used_week": 0
        }
        memberships.update(update_data, Member.user_id == user_id)

def reset_weekly_usage_if_needed(user_id: str):
    m = get_user_membership(user_id)
    if not m["plan_id"]:
        return
    today = datetime.now().date()
    week_start = datetime.fromisoformat(m["week_start"]).date() if m["week_start"] else None
    if not week_start or (today - week_start).days >= 7:
        new_week_start = today - timedelta(days=today.weekday())
        with get_db() as db:
            memberships = db.table("user_membership")
            Member = Query()
            memberships.update({
                "week_start": new_week_start.isoformat(),
                "review_used_week": 0,
                "mock_used_week": 0
            }, Member.user_id == user_id)

def consume_membership_quota(user_id: str, quota_type: str) -> bool:
    reset_weekly_usage_if_needed(user_id)
    m = get_user_membership(user_id)
    if not m["plan_id"]:
        return False
    if m["expire_at"]:
        expire_date = datetime.fromisoformat(m["expire_at"])
        if expire_date < datetime.now():
            return False
    plan = get_membership_plan(m["plan_id"])
    if not plan:
        return False
    if quota_type == "review":
        if m["review_used_week"] >= plan["review_weekly"]:
            return False
        with get_db() as db:
            memberships = db.table("user_membership")
            Member = Query()
            memberships.update({"review_used_week": m["review_used_week"] + 1}, Member.user_id == user_id)
        return True
    elif quota_type == "mock":
        if m["mock_used_week"] >= plan["mock_weekly"]:
            return False
        with get_db() as db:
            memberships = db.table("user_membership")
            Member = Query()
            memberships.update({"mock_used_week": m["mock_used_week"] + 1}, Member.user_id == user_id)
        return True
    return False

def check_and_deduct_review(user_id: str) -> bool:
    # 1. 会员额度
    if consume_membership_quota(user_id, "review"):
        return True
    # 2. 次数包配额+邀请+兑换配额
    return deduct_quota(user_id, "review", 1)

def check_and_deduct_review_with_level(user_id: str) -> tuple:
    """返回 (success, level)"""
    # 1. 会员额度
    if consume_membership_quota(user_id, "review"):
        return True, "premium"
    # 2. 次数包
    return deduct_quota_with_level(user_id, "review", 1)

def check_and_deduct_mock(user_id: str) -> bool:
    if consume_membership_quota(user_id, "mock"):
        return True
    return deduct_quota(user_id, "mock", 1)

def has_review_quota(user_id: str) -> bool:
    """检查是否有可用复盘次数（不扣减）"""
    # 1. 会员额度
    m = get_user_membership(user_id)
    if m.get("plan_id"):
        if m.get("expire_at"):
            expire_date = datetime.fromisoformat(m["expire_at"])
            if expire_date < datetime.now():
                pass
            else:
                reset_weekly_usage_if_needed(user_id)
                plan = get_membership_plan(m["plan_id"])
                if plan and m.get("review_used_week", 0) < plan.get("review_weekly", 0):
                    return True
        else:
            reset_weekly_usage_if_needed(user_id)
            plan = get_membership_plan(m["plan_id"])
            if plan and m.get("review_used_week", 0) < plan.get("review_weekly", 0):
                return True
    # 2. 次数包
    return has_quota(user_id, "review")

def get_user_max_review_duration(user_id: str) -> int:
    """获取用户的最大复盘时长限制（分钟）"""
    from services.product_service import get_product

    # 1. 检查会员级别
    m = get_user_membership(user_id)
    if m.get("plan_id"):
        if m.get("expire_at"):
            expire_date = datetime.fromisoformat(m["expire_at"])
            if expire_date >= datetime.now():
                plan = get_membership_plan(m["plan_id"])
                if plan:
                    return plan.get("max_duration", 120)
        else:
            plan = get_membership_plan(m["plan_id"])
            if plan:
                return plan.get("max_duration", 120)

    # 2. 检查次数包 - 获取用户拥有的 premium 复盘次数包的最大时长
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        now = datetime.now().isoformat()

        # 查找未过期的 premium 复盘次数包
        premium_items = items.search(
            (Item.user_id == user_id) &
            (Item.quota_type == "review") &
            (Item.remaining > 0) &
            (Item.level == "premium") &
            ((Item.expires_at == None) | (Item.expires_at > now))
        )

        if premium_items:
            # 获取所有 premium 次数包中最长的时长
            max_duration = 120  # 默认最大值
            for rec in premium_items:
                # 优先使用记录中的 max_duration
                dur = rec.get("max_duration")
                if dur:
                    max_duration = max(max_duration, dur)
                else:
                    # 否则尝试从订单关联的商品获取
                    order_id = rec.get("order_id")
                    if order_id:
                        product = get_product_by_order(order_id)
                        if product and product.get("max_duration"):
                            max_duration = max(max_duration, product["max_duration"])
            return max_duration

        # 3. 检查 basic 次数（标准复盘：30分钟）
        basic_items = items.search(
            (Item.user_id == user_id) &
            (Item.quota_type == "review") &
            (Item.remaining > 0) &
            (Item.level == "basic") &
            ((Item.expires_at == None) | (Item.expires_at > now))
        )

        if basic_items:
            # basic 次数固定30分钟（标准复盘）
            return 30

    return 0  # 无可用次数

def get_user_max_mock_duration(user_id: str) -> int:
    """获取用户的最大模拟面试时长限制（分钟）"""
    from services.product_service import get_product

    # 1. 检查会员级别 - 会员模拟时长不限
    m = get_user_membership(user_id)
    if m.get("plan_id"):
        if m.get("expire_at"):
            expire_date = datetime.fromisoformat(m["expire_at"])
            if expire_date >= datetime.now():
                return 0  # 不限时长
        else:
            return 0  # 不限时长

    # 2. 检查次数包 - premium 模拟时长不限
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        now = datetime.now().isoformat()

        # 查找未过期的 premium 模拟次数包
        premium_items = items.search(
            (Item.user_id == user_id) &
            (Item.quota_type == "mock") &
            (Item.remaining > 0) &
            (Item.level == "premium") &
            ((Item.expires_at == None) | (Item.expires_at > now))
        )

        if premium_items:
            return 0  # 不限时长

        # 3. 检查 basic 次数 - 默认45分钟
        basic_items = items.search(
            (Item.user_id == user_id) &
            (Item.quota_type == "mock") &
            (Item.remaining > 0) &
            (Item.level == "basic") &
            ((Item.expires_at == None) | (Item.expires_at > now))
        )

        if basic_items:
            # basic 次数默认45分钟
            return 45

    return 0  # 无可用次数

def get_product_by_order(order_id: str):
    """根据订单ID获取商品信息"""
    with get_db() as db:
        orders = db.table("orders")
        Order = Query()
        order = orders.get(Order.order_id == order_id)
        if order:
            return get_product(order.get("product_id"))
    return None

def fix_basic_quota_max_duration():
    """修复现有 basic 次数包的 max_duration 字段（数据迁移）"""
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        # 修复 basic 复盘次数包
        basic_review = items.search(
            (Item.level == "basic") &
            (Item.quota_type == "review") &
            ((Item.max_duration == None) | (Item.max_duration == 0))
        )
        for rec in basic_review:
            items.update({"max_duration": 30}, Item.id == rec["id"])
        # 修复 basic 模拟次数包
        basic_mock = items.search(
            (Item.level == "basic") &
            (Item.quota_type == "mock") &
            ((Item.max_duration == None) | (Item.max_duration == 0))
        )
        for rec in basic_mock:
            items.update({"max_duration": 45}, Item.id == rec["id"])
        print(f"已修复 {len(basic_review)} 条 basic 复盘次数包和 {len(basic_mock)} 条 basic 模拟次数包")

def fix_premium_quota_product_id():
    """修复现有 premium 次数包的 product_id 字段（根据 max_duration 推断）"""
    from services.product_service import get_product
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        now = datetime.now().isoformat()
        # 查找所有 premium 级别且 product_id 为空的记录
        records = items.search(
            (Item.level == "premium") &
            ((Item.product_id == None) | (Item.product_id == ""))
        )
        fixed = 0
        for rec in records:
            # 根据 max_duration 推断 product_id
            max_dur = rec.get("max_duration")
            product_id = None
            if max_dur == 60:
                product_id = "single_short"  # 高级复盘
            elif max_dur == 120:
                product_id = "single_long"   # 深度复盘
            elif max_dur == 90:
                product_id = "single_mid"   # 中级复盘
            if product_id:
                items.update({"product_id": product_id}, Item.id == rec["id"])
                fixed += 1
        print(f"已修复 {fixed} 条 premium 次数包的 product_id")
        return fixed

def migrate_user_quota_items():
    """完整的数据迁移：为所有缺失字段的记录补充默认值"""
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()

        # 1. 修复 review 类型的记录
        review_records = items.search(Item.quota_type == "review")
        for rec in review_records:
            update_data = {}
            if rec.get("max_duration") is None:
                update_data["max_duration"] = 30
            if rec.get("level") is None:
                update_data["level"] = "basic"
            if rec.get("can_export") is None:
                update_data["can_export"] = False
            if rec.get("no_watermark") is None:
                update_data["no_watermark"] = False
            if rec.get("copy_allowed") is None:
                update_data["copy_allowed"] = False
            if rec.get("priority") is None:
                update_data["priority"] = False
            if rec.get("history_keep_months") is None:
                update_data["history_keep_months"] = 1
            if rec.get("source") == "manual" and rec.get("order_id") is None:
                update_data["source"] = "register"
            if update_data:
                items.update(update_data, Item.id == rec["id"])

        # 2. 修复 mock 类型的记录
        mock_records = items.search(Item.quota_type == "mock")
        for rec in mock_records:
            update_data = {}
            if rec.get("max_duration") is None:
                update_data["max_duration"] = 45
            if rec.get("level") is None:
                update_data["level"] = "basic"
            if update_data:
                items.update(update_data, Item.id == rec["id"])

        # 3. 重新汇总到 user_quotas 表
        all_users = set([rec["user_id"] for rec in review_records + mock_records])
        for user_id in all_users:
            update_total_quotas(user_id)

        print(f"迁移完成：修复了 {len(review_records)} 条复盘记录和 {len(mock_records)} 条模拟记录")
        return {"review_fixed": len(review_records), "mock_fixed": len(mock_records)}

def grant_basic_review_quota(user_id: str, amount: int, source: str = "register"):
    """发放 basic 级别的复盘次数（标准复盘：30分钟）"""
    add_quota(user_id, "review", amount, expires_days=30, source=source, level="basic", priority=False, max_duration=30, can_export=False, no_watermark=False, copy_allowed=False, history_keep_months=1)

def grant_basic_mock_quota(user_id: str, amount: int, source: str = "exchange"):
    """发放 basic 级别的模拟次数（45分钟）"""
    add_quota(user_id, "mock", amount, expires_days=30, source=source, level="basic", priority=False, max_duration=45, can_export=False, no_watermark=False, copy_allowed=False, history_keep_months=1)

def grant_premium_review_quota(user_id: str, amount: int, expires_days: int = None, source: str = "purchase", order_id: str = None, max_duration: int = None, product_id: str = None):
    """发放 premium 级别的复盘次数"""
    add_quota(user_id, "review", amount, expires_days=expires_days, source=source, order_id=order_id, level=PREMIUM_ATTR["level"], priority=PREMIUM_ATTR["priority"], max_duration=max_duration, can_export=True, no_watermark=True, copy_allowed=True, history_keep_months=12, product_id=product_id)

def grant_premium_mock_quota(user_id: str, amount: int, expires_days: int = None, source: str = "purchase", order_id: str = None, max_duration: int = None, product_id: str = None):
    """发放 premium 级别的模拟次数"""
    add_quota(user_id, "mock", amount, expires_days=expires_days, source=source, order_id=order_id, level=PREMIUM_ATTR["level"], priority=PREMIUM_ATTR["priority"], max_duration=max_duration, can_export=True, no_watermark=True, copy_allowed=True, history_keep_months=12, product_id=product_id)

def grant_user_benefits(user_id: str, product_id: str, order_id: str = None, quantity: int = 1):
    """根据商品发放权益（使用新逻辑）"""
    from services.product_service import get_product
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
        grant_premium_mock_quota(user_id, mock_times, expires_days=expire_days, source="purchase", order_id=order_id, max_duration=max_duration, product_id=product_id)
    elif ptype == "membership":
        # 会员类型不支持数量购买
        plan_id = product["plan_id"]
        plan = get_membership_plan(plan_id)
        if plan:
            duration = plan.get("duration_days")
            set_user_membership(user_id, plan_id, duration)

def has_export_permission(user_id: str) -> bool:
    """检查用户是否有导出权限"""
    # 检查用户是否有会员资格
    m = get_user_membership(user_id)
    if m.get("plan_id"):
        if m.get("expire_at"):
            expire_date = datetime.fromisoformat(m["expire_at"])
            if expire_date >= datetime.now():
                return True
        else:
            return True  # 终身会员

    # 检查用户是否有带导出权益的次数包
    _clean_expired_items(user_id)
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        now = datetime.now().isoformat()

        records = items.search(
            (Item.user_id == user_id) &
            (Item.remaining > 0) &
            (Item.can_export == True) &
            ((Item.expires_at == None) | (Item.expires_at > now))
        )
        return len(records) > 0

def has_copy_permission(user_id: str) -> bool:
    """检查用户是否有复制权限"""
    # 检查用户是否有会员资格
    m = get_user_membership(user_id)
    if m.get("plan_id"):
        if m.get("expire_at"):
            expire_date = datetime.fromisoformat(m["expire_at"])
            if expire_date >= datetime.now():
                return True
        else:
            return True  # 终身会员

    # 检查用户是否有带复制权益的次数包
    _clean_expired_items(user_id)
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        now = datetime.now().isoformat()

        records = items.search(
            (Item.user_id == user_id) &
            (Item.remaining > 0) &
            (Item.copy_allowed == True) &
            ((Item.expires_at == None) | (Item.expires_at > now))
        )
        return len(records) > 0

def get_user_quota_items(user_id: str):
    """获取用户所有未过期的次数包明细，按优惠包聚合显示"""
    _clean_expired_items(user_id)
    with get_db() as db:
        items = db.table("user_quota_items")
        Item = Query()
        now = datetime.now().isoformat()

        # 获取用户所有未过期的次数包
        records = items.search(
            (Item.user_id == user_id) &
            (Item.remaining > 0) &
            ((Item.expires_at == None) | (Item.expires_at > now))
        )

        # 按商品ID和来源聚合
        package_map = {}
        for rec in records:
            # 确定包名称和类型
            product_id = rec.get("product_id")
            source = rec.get("source", "unknown")
            quota_type = rec.get("quota_type")
            level = rec.get("level", "basic")

            # 生成唯一key用于聚合
            if product_id:
                key = f"product_{product_id}"
            else:
                key = f"source_{source}_{quota_type}_{level}"

            if key not in package_map:
                # 获取商品信息
                product_name = None
                max_duration = rec.get("max_duration")
                if product_id:
                    product = get_product(product_id)
                    if product:
                        product_name = product.get("name")
                        if max_duration is None:
                            max_duration = product.get("max_duration")

                # 确定显示名称
                if not product_name:
                    if source == "register":
                        if quota_type == "review":
                            product_name = "注册赠送 标准复盘"
                        else:
                            product_name = "注册赠送 标准模拟"
                    elif source == "invite":
                        if quota_type == "review":
                            product_name = "邀请奖励 标准复盘"
                        else:
                            product_name = "邀请奖励 标准模拟"
                    elif source == "exchange":
                        if quota_type == "review":
                            product_name = "兑换 标准复盘"
                        else:
                            product_name = "兑换 标准模拟"
                    else:
                        if quota_type == "review":
                            product_name = "标准复盘"
                        else:
                            product_name = "标准模拟"

                package_map[key] = {
                    "product_id": product_id,
                    "product_name": product_name,
                    "source": source,
                    "level": level,
                    "max_duration": max_duration,
                    "review_times": 0,
                    "mock_times": 0,
                    "expires_at": rec.get("expires_at"),
                    "can_export": rec.get("can_export", False),
                    "no_watermark": rec.get("no_watermark", False),
                    "copy_allowed": rec.get("copy_allowed", False),
                    "priority": rec.get("priority", False),
                    "history_keep_months": rec.get("history_keep_months", 1)
                }

            # 累加次数
            if quota_type == "review":
                package_map[key]["review_times"] += rec.get("remaining", 0)
            else:
                package_map[key]["mock_times"] += rec.get("remaining", 0)

        # 转换为列表
        result = []
        for pkg in package_map.values():
            # 确定时长显示
            max_dur = pkg["max_duration"]
            duration_text = ""
            if pkg["level"] == "basic":
                if pkg["review_times"] > 0:
                    duration_text = "录音时长最长30分钟/次"
                elif pkg["mock_times"] > 0:
                    duration_text = "时长最长45分钟/次"
            else:
                if pkg["review_times"] > 0:
                    duration_text = f"录音时长最长{max_dur if max_dur else 120}分钟/次"
                elif pkg["mock_times"] > 0:
                    duration_text = "时长不限"

            # 权益标签
            badges = []
            if pkg["can_export"]:
                badges.append("可导出报告")
            if pkg["no_watermark"]:
                badges.append("无水印")
            if pkg["copy_allowed"]:
                badges.append("可全文复制")
            if pkg["priority"]:
                badges.append("优先处理")

            result.append({
                "product_id": pkg["product_id"],
                "product_name": pkg["product_name"],
                "source": pkg["source"],
                "level": pkg["level"],
                "review_times": pkg["review_times"],
                "mock_times": pkg["mock_times"],
                "duration_text": duration_text,
                "expires_at": pkg["expires_at"],
                "badges": badges
            })

        return result