import pymysql
from pymysql.cursors import DictCursor

# MySQL 配置
MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "12345678",
    "database": "mianba",
    "charset": "utf8mb4",
    "cursorclass": DictCursor
}

# 创建表的 SQL
CREATE_USER_FEEDBACKS = """
CREATE TABLE IF NOT EXISTS user_feedbacks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    type VARCHAR(50),
    content TEXT NOT NULL,
    contact VARCHAR(255),
    reply TEXT,
    created_at DATETIME NOT NULL,
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

CREATE_PUBLIC_FEEDBACKS = """
CREATE TABLE IF NOT EXISTS public_feedbacks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255),
    name VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    created_at DATETIME NOT NULL,
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

def create_tables():
    conn = pymysql.connect(**MYSQL_CONFIG)
    try:
        with conn.cursor() as cursor:
            cursor.execute(CREATE_USER_FEEDBACKS)
            print("[OK] Created user_feedbacks table")
            
            cursor.execute(CREATE_PUBLIC_FEEDBACKS)
            print("[OK] Created public_feedbacks table")
        
        conn.commit()
        print("[OK] All tables created successfully")
    except Exception as e:
        print(f"[ERROR] {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    create_tables()
