import pymysql
import sys
import os
from datetime import datetime
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from mysql_config import MYSQL_CONFIG

def fix_user_quotas():
    """重建 user_quotas 表并填充数据"""
    print("=" * 60)
    print("重建并填充 user_quotas 表")
    print("=" * 60)
    
    try:
        conn = pymysql.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        
        # 1. 删除旧的 user_quotas 表
        print("删除旧的 user_quotas 表...")
        cursor.execute("DROP TABLE IF EXISTS user_quotas")
        conn.commit()
        
        # 2. 重新创建表
        print("重新创建 user_quotas 表...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_quotas (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id VARCHAR(255) NOT NULL UNIQUE,
                review_quota INT DEFAULT 0,
                mock_quota INT DEFAULT 0,
                review_premium INT DEFAULT 0,
                review_basic INT DEFAULT 0,
                mock_premium INT DEFAULT 0,
                mock_basic INT DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_user_id (user_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        conn.commit()
        
        # 3. 获取所有用户列表
        cursor.execute("SELECT user_id FROM users")
        users = cursor.fetchall()
        
        if not users:
            print("没有找到用户记录")
            return
        
        print(f"找到 {len(users)} 个用户")
        count = 0
        
        for user in users:
            user_id = user["user_id"]
            
            # 4. 从 user_quota_items 计算该用户的配额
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
                valid = True
                if expires_at:
                    if isinstance(expires_at, datetime):
                        expires_str = expires_at.isoformat()
                    else:
                        expires_str = str(expires_at)
                    if expires_str <= now:
                        valid = False
                
                if valid:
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
            
            # 5. 插入数据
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
        print(f"完成! 共处理 {count} 个用户")
        print("=" * 60)
        
    except Exception as e:
        print(f"失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_user_quotas()
