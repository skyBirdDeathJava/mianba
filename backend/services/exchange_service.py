from database import get_db
from db_operations import get_one, update, execute_update
from datetime import datetime
from services.quota_service import get_user_quotas
from services.quota_service import grant_basic_review_quota, grant_basic_mock_quota, grant_basic_resume_eval_quota
from services.user_service import clear_user_caches

def exchange_analysis(user_id: str) -> dict:
    """用30面豆兑换1次免费分析（原子操作防并发）"""
    with get_db() as conn:
        affected = execute_update(conn, "UPDATE users SET cocoa_beans = cocoa_beans - 30, updated_at = %s WHERE user_id = %s AND cocoa_beans >= 30",
                                   [datetime.now().isoformat(), user_id])
        if affected == 0:
            user = get_one(conn, "users", {"user_id": user_id})
            beans = user.get("cocoa_beans", 0) if user else 0
            return {"success": False, "message": f"面豆不足，当前{beans}颗，需要30颗"}
        grant_basic_review_quota(user_id, 1, source="exchange")
        user = get_one(conn, "users", {"user_id": user_id})
        new_beans = user.get("cocoa_beans", 0) if user else 0
        quotas = get_user_quotas(user_id)
        clear_user_caches(user_id)
        return {
            "success": True,
            "message": "兑换成功，获得1次专业复盘",
            "review_quota": quotas["review_quota"],
            "cocoa_beans": new_beans
        }

def exchange_mock(user_id: str) -> dict:
    """用50面豆兑换1次AI模拟面试（原子操作防并发）"""
    with get_db() as conn:
        affected = execute_update(conn, "UPDATE users SET cocoa_beans = cocoa_beans - 50, updated_at = %s WHERE user_id = %s AND cocoa_beans >= 50",
                                   [datetime.now().isoformat(), user_id])
        if affected == 0:
            user = get_one(conn, "users", {"user_id": user_id})
            beans = user.get("cocoa_beans", 0) if user else 0
            return {"success": False, "message": f"面豆不足，当前{beans}颗，需要50颗"}
        grant_basic_mock_quota(user_id, 1, source="exchange")
        user = get_one(conn, "users", {"user_id": user_id})
        new_beans = user.get("cocoa_beans", 0) if user else 0
        quotas = get_user_quotas(user_id)
        clear_user_caches(user_id)
        return {
            "success": True,
            "message": "兑换成功，获得1次AI模拟面试",
            "mock_quota": quotas["mock_quota"],
            "cocoa_beans": new_beans
        }

def exchange_resume_eval(user_id: str) -> dict:
    """用10面豆兑换1次简历评估（原子操作防并发）"""
    with get_db() as conn:
        affected = execute_update(conn, "UPDATE users SET cocoa_beans = cocoa_beans - 10, updated_at = %s WHERE user_id = %s AND cocoa_beans >= 10",
                                   [datetime.now().isoformat(), user_id])
        if affected == 0:
            user = get_one(conn, "users", {"user_id": user_id})
            beans = user.get("cocoa_beans", 0) if user else 0
            return {"success": False, "message": f"面豆不足，当前{beans}颗，需要10颗"}
        grant_basic_resume_eval_quota(user_id, 1, source="exchange")
        user = get_one(conn, "users", {"user_id": user_id})
        new_beans = user.get("cocoa_beans", 0) if user else 0
        quotas = get_user_quotas(user_id)
        clear_user_caches(user_id)
        return {
            "success": True,
            "message": "兑换成功，获得1次简历评估",
            "resume_eval_quota": quotas.get("resume_eval_quota", 0),
            "cocoa_beans": new_beans
        }
