import pymysql
import sys
import os
from datetime import datetime
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from mysql_config import MYSQL_CONFIG

def populate_user_quotas():
    """从 user_quota_items 计算并填充 user_quotas 表"""
    print("=" * 60)
    print("开始填充 user_quotas 表")
    print("=" * 60)
    
    try:
        conn = pymysql.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        
        # 1. 获取所有用户列表
        cursor.execute("SELECT user_id FROM users")
        users = cursor.fetchall()
        
        if not users:
            print("没有找到用户记录")
            return
        
        print(f"找到 {len(users)} 个用户")
        count = 0
        
        for user in users:
            user_id = user["user_id"]
            
            # 2. 从 user_quota_items 计算该用户的配额
            now = datetime.now().isoformat()
            
            cursor.execute("""
                SELECT quota_type, level, remaining, expires_at
                FROM user_quota_items
                WHERE user_id = %s AND remaining > 0
            """, (user_id,))
            
            items = cursor.fetchall()
            
            review_total = 0
            mock_total = 0
            review_premium = 0
            review_basic = 0
            mock_premium = 0
            mock_basic = 0
            
            for item in items:
                expires_at = item["expires_at"]
                if expires_at is None or str(expires_at) > now:
                    if item["quota_type"] == "review":
                        review_total += item["remaining"]
                        if item["level"] == "premium":
                            review_premium += item["remaining"]
                        else:
                            review_basic += item["remaining"]
                    elif item["quota_type"] == "mock":
                        mock_total += item["remaining"]
                        if item["level"] == "premium":
                            mock_premium += item["remaining"]
                        else:
                            mock_basic += item["remaining"]
            
            # 3. 检查用户在 user_quotas 表中是否已存在
            cursor.execute("SELECT user_id FROM user_quotas WHERE user_id = %s", (user_id,))
            existing = cursor.fetchone()
            
            if existing:
                # 更新
                cursor.execute("""
                    UPDATE user_quotas
                    SET review_quota = %s,
                        mock_quota = %s,
                        review_premium = %s,
                        review_basic = %s,
                        mock_premium = %s,
                        mock_basic = %s,
                        updated_at = NOW()
                    WHERE user_id = %s
                """, (review_total, mock_total, review_premium, review_basic, 
                      mock_premium, mock_basic, user_id))
            else:
                # 插入
                cursor.execute("""
                    INSERT INTO user_quotas
                    (user_id, review_quota, mock_quota, review_premium, review_basic,
                     mock_premium, mock_basic, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
                """, (user_id, review_total, mock_total, review_premium, review_basic,
                      mock_premium, mock_basic))
            
            count += 1
            print(f"  用户 {user_id}: review={review_total}, mock={mock_total}")
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print("=" * 60)
        print(f"填充成功! 共处理 {count} 个用户")
        print("=" * 60)
        
    except Exception as e:
        print(f"填充失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    populate_user_quotas()
