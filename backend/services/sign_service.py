from datetime import datetime, timedelta
from tinydb import Query
from database import get_db

def get_sign_status(user_id: str):
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
        if not user:
            return None
        # 为老用户添加缺失的字段
        update_data = {}
        if "cocoa_beans" not in user:
            update_data["cocoa_beans"] = 0
        if "signed_days" not in user:
            update_data["signed_days"] = []
        if "last_sign_date" not in user:
            update_data["last_sign_date"] = ""
        if "consecutive_days" not in user:
            update_data["consecutive_days"] = 0
        if update_data:
            update_data["updated_at"] = datetime.now().isoformat()
            users.update(update_data, User.user_id == user_id)
            # 重新获取用户数据
            user = users.get(User.user_id == user_id)
        return {
            "signed_days": user.get("signed_days", []),
            "last_sign_date": user.get("last_sign_date", ""),
            "consecutive_days": user.get("consecutive_days", 0),
            "cocoa_beans": user.get("cocoa_beans", 0)
        }

def do_sign(user_id: str):
    today = datetime.now().date().isoformat()
    with get_db() as db:
        users = db.table("users")
        User = Query()
        user = users.get(User.user_id == user_id)
        if not user:
            return None
        signed_days = user.get("signed_days", [])
        if today in signed_days:
            return {"success": False, "message": "今日已签到"}
        
        # 计算连续签到
        last_sign = user.get("last_sign_date", "")
        consecutive = user.get("consecutive_days", 0)
        if last_sign:
            last_date = datetime.fromisoformat(last_sign).date()
            if last_date == datetime.now().date() - timedelta(days=1):
                consecutive += 1
            else:
                consecutive = 1
        else:
            consecutive = 1
        
        # 基础奖励5颗可可豆
        reward = 5
        
        # 连续签到额外奖励
        if consecutive == 7:
            reward += 10      # 第7天额外10颗，当日共15颗
        elif consecutive == 14:
            reward += 15      # 第14天额外15颗，当日共20颗
        # 可根据需要扩展21天等
        
        # 更新用户数据
        cocoa_beans = user.get("cocoa_beans", 0) + reward
        signed_days.append(today)
        users.update({
            "cocoa_beans": cocoa_beans,
            "signed_days": signed_days,
            "last_sign_date": today,
            "consecutive_days": consecutive,
            "updated_at": datetime.now().isoformat()
        }, User.user_id == user_id)
        
        return {
            "success": True,
            "reward": reward,
            "consecutive": consecutive,
            "cocoa_beans": cocoa_beans
        }