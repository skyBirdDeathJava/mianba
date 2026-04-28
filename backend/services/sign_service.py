from datetime import datetime, timedelta
from database import get_db
from db_operations import insert, update, get_one, get_all

def get_sign_status(user_id: str):
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            return None
        
        # 从 user_signed_days 表获取签到记录
        signed_records = get_all(conn, "user_signed_days", {"user_id": user_id})
        signed_days = [r["sign_date"] for r in signed_records]
        
        return {
            "signed_days": signed_days,
            "last_sign_date": user.get("last_sign_date", ""),
            "consecutive_days": user.get("consecutive_days", 0),
            "cocoa_beans": user.get("cocoa_beans", 0)
        }

def do_sign(user_id: str):
    today = datetime.now().date().isoformat()
    with get_db() as conn:
        user = get_one(conn, "users", {"user_id": user_id})
        if not user:
            return None
        
        # 检查是否已签到
        existing = get_one(conn, "user_signed_days", {"user_id": user_id, "sign_date": today})
        if existing:
            return {"success": False, "message": "今日已签到"}
        
        # 计算连续签到
        last_sign = user.get("last_sign_date", "")
        consecutive = user.get("consecutive_days", 0)
        if last_sign:
            try:
                last_date = datetime.fromisoformat(last_sign).date()
                if last_date == datetime.now().date() - timedelta(days=1):
                    consecutive += 1
                else:
                    consecutive = 1
            except:
                consecutive = 1
        else:
            consecutive = 1
        
        # 基础奖励5颗面豆
        reward = 5
        
        # 连续签到额外奖励
        if consecutive == 7:
            reward += 10
        elif consecutive == 14:
            reward += 15
        
        # 更新用户数据
        cocoa_beans = user.get("cocoa_beans", 0) + reward
        
        # 插入签到记录
        insert(conn, "user_signed_days", {
            "user_id": user_id,
            "sign_date": today
        })
        
        # 更新用户表
        update(conn, "users", {
            "cocoa_beans": cocoa_beans,
            "last_sign_date": today,
            "consecutive_days": consecutive,
            "updated_at": datetime.now().isoformat()
        }, {"user_id": user_id})
        
        return {
            "success": True,
            "reward": reward,
            "consecutive": consecutive,
            "cocoa_beans": cocoa_beans
        }
