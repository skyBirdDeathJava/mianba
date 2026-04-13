from datetime import datetime, timedelta
from database import get_db
from tinydb import Query
from services.product_service import get_membership_plan

def get_user_quotas(user_id: str):
    with get_db() as db:
        quotas = db.table("user_quotas")
        Quota = Query()
        q = quotas.get(Quota.user_id == user_id)
        if not q:
            q = {
                "user_id": user_id,
                "review_quota": 0,
                "review_quota_expire": None,
                "mock_quota": 0,
                "mock_quota_expire": None
            }
            quotas.insert(q)
        return q

def update_user_quotas(user_id: str, review_delta=0, mock_delta=0, review_expire=None, mock_expire=None):
    with get_db() as db:
        quotas = db.table("user_quotas")
        Quota = Query()
        q = get_user_quotas(user_id)
        new_review_quota = max(0, q["review_quota"] + review_delta)
        new_mock_quota = max(0, q["mock_quota"] + mock_delta)
        update_data = {
            "review_quota": new_review_quota,
            "mock_quota": new_mock_quota
        }
        if review_expire:
            old_expire = q.get("review_quota_expire")
            if old_expire and old_expire > review_expire:
                new_expire = old_expire
            else:
                new_expire = review_expire
            update_data["review_quota_expire"] = new_expire
        if mock_expire:
            old_expire = q.get("mock_quota_expire")
            if old_expire and old_expire > mock_expire:
                new_expire = old_expire
            else:
                new_expire = mock_expire
            update_data["mock_quota_expire"] = new_expire
        quotas.update(update_data, Quota.user_id == user_id)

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
    # 检查会员是否过期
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
    # 2. 次数包
    quotas = get_user_quotas(user_id)
    if quotas["review_quota"] > 0:
        expire = quotas.get("review_quota_expire")
        if not expire or datetime.now().isoformat() < expire:
            update_user_quotas(user_id, review_delta=-1)
            return True
    return False

def check_and_deduct_mock(user_id: str) -> bool:
    if consume_membership_quota(user_id, "mock"):
        return True
    quotas = get_user_quotas(user_id)
    if quotas["mock_quota"] > 0:
        expire = quotas.get("mock_quota_expire")
        if not expire or datetime.now().isoformat() < expire:
            update_user_quotas(user_id, mock_delta=-1)
            return True
    return False

def grant_user_benefits(user_id: str, product_id: str):
    from services.product_service import get_product
    product = get_product(product_id)
    if not product:
        return
    ptype = product["type"]
    if ptype == "review_times":
        times = product["times"]
        expire_days = product["expire_days"]
        expire_at = (datetime.now() + timedelta(days=expire_days)).isoformat()
        update_user_quotas(user_id, review_delta=times, review_expire=expire_at)
    elif ptype == "mock_times":
        times = product["times"]
        expire_days = product["expire_days"]
        expire_at = (datetime.now() + timedelta(days=expire_days)).isoformat()
        update_user_quotas(user_id, mock_delta=times, mock_expire=expire_at)
    elif ptype == "bundle":
        review_times = product["review_times"]
        mock_times = product["mock_times"]
        expire_days = product["expire_days"]
        expire_at = (datetime.now() + timedelta(days=expire_days)).isoformat()
        update_user_quotas(user_id, review_delta=review_times, mock_delta=mock_times,
                           review_expire=expire_at, mock_expire=expire_at)
    elif ptype == "membership":
        plan_id = product["plan_id"]
        plan = get_membership_plan(plan_id)
        if plan:
            duration = plan.get("duration_days")
            set_user_membership(user_id, plan_id, duration)
