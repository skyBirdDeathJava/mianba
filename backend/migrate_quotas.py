from database import get_db
from tinydb import Query
from datetime import datetime
from services.quota_service import add_quota
import uuid

def migrate_quotas():
    """将旧的 user_quotas 数据迁移到 user_quota_items"""
    print("开始迁移配额数据...")
    
    with get_db() as db:
        quotas_table = db.table("user_quotas")
        Quota = Query()
        items_table = db.table("user_quota_items")
        
        # 检查是否已有数据
        if len(items_table.all()) > 0:
            print("user_quota_items 已有数据，跳过迁移")
            return
        
        # 获取所有用户的配额
        all_quotas = quotas_table.all()
        
        migrated_count = 0
        for q in all_quotas:
            user_id = q.get("user_id")
            if not user_id:
                continue
            
            # 迁移复盘次数
            review_quota = q.get("review_quota", 0)
            review_expire = q.get("review_quota_expire")
            if review_quota > 0:
                expires_at = None
                expires_days = None
                if review_expire:
                    try:
                        expire_date = datetime.fromisoformat(review_expire)
                        now = datetime.now()
                        if expire_date > now:
                            days_left = (expire_date - now).days
                            expires_days = days_left
                    except:
                        pass
                add_quota(user_id, "review", review_quota, expires_days=expires_days, source="migration")
                print(f"迁移用户 {user_id}: {review_quota} 次复盘")
            
            # 迁移模拟面试次数
            mock_quota = q.get("mock_quota", 0)
            mock_expire = q.get("mock_quota_expire")
            if mock_quota > 0:
                expires_at = None
                expires_days = None
                if mock_expire:
                    try:
                        expire_date = datetime.fromisoformat(mock_expire)
                        now = datetime.now()
                        if expire_date > now:
                            days_left = (expire_date - now).days
                            expires_days = days_left
                    except:
                        pass
                add_quota(user_id, "mock", mock_quota, expires_days=expires_days, source="migration")
                print(f"迁移用户 {user_id}: {mock_quota} 次模拟")
            
            migrated_count += 1
        
        print(f"迁移完成！共处理 {migrated_count} 个用户")

if __name__ == "__main__":
    migrate_quotas()
