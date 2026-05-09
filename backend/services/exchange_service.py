from database import get_db
from db_operations import get_one, update
from datetime import datetime
from services.quota_service import get_user_quotas
from services.quota_service import grant_basic_review_quota, grant_basic_mock_quota, grant_basic_resume_eval_quota

def exchange_analysis(user_id: str) -> dict:
    """用50面豆兑换1次免费分析"""
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            return {"success": False, "message": "用户不存在"}
        beans = user.get("cocoa_beans", 0)
        if beans < 50:
            return {"success": False, "message": f"面豆不足，当前{beans}颗，需要50颗"}
        new_beans = beans - 50
        update(conn, "users", {
            "cocoa_beans": new_beans,
            "updated_at": datetime.now().isoformat()
        }, {"user_id": user_id})
        grant_basic_review_quota(user_id, 1, source="exchange")
        quotas = get_user_quotas(user_id)
        return {
            "success": True,
            "message": "兑换成功，获得1次免费高级复盘",
            "review_quota": quotas["review_quota"],
            "cocoa_beans": new_beans
        }

def exchange_mock(user_id: str) -> dict:
    """用100面豆兑换1次AI模拟面试"""
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            return {"success": False, "message": "用户不存在"}
        beans = user.get("cocoa_beans", 0)
        if beans < 100:
            return {"success": False, "message": f"面豆不足，当前{beans}颗，需要100颗"}
        new_beans = beans - 100
        update(conn, "users", {
            "cocoa_beans": new_beans,
            "updated_at": datetime.now().isoformat()
        }, {"user_id": user_id})
        grant_basic_mock_quota(user_id, 1, source="exchange")
        quotas = get_user_quotas(user_id)
        return {
            "success": True,
            "message": "兑换成功，获得1次AI模拟面试",
            "mock_quota": quotas["mock_quota"],
            "cocoa_beans": new_beans
        }

def exchange_resume_eval(user_id: str) -> dict:
    """用20面豆兑换1次简历评估"""
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            return {"success": False, "message": "用户不存在"}
        beans = user.get("cocoa_beans", 0)
        if beans < 20:
            return {"success": False, "message": f"面豆不足，当前{beans}颗，需要20颗"}
        new_beans = beans - 20
        update(conn, "users", {
            "cocoa_beans": new_beans,
            "updated_at": datetime.now().isoformat()
        }, {"user_id": user_id})
        grant_basic_resume_eval_quota(user_id, 1, source="exchange")
        quotas = get_user_quotas(user_id)
        return {
            "success": True,
            "message": "兑换成功，获得1次简历评估",
            "resume_eval_quota": quotas.get("resume_eval_quota", 0),
            "cocoa_beans": new_beans
        }
