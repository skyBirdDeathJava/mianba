import pymysql
from pymysql.cursors import DictCursor

MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "12345678",
    "database": "mianba",
    "charset": "utf8mb4",
    "cursorclass": DictCursor
}

CREATE_FEEDBACKS = """
CREATE TABLE IF NOT EXISTS feedbacks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    avatar VARCHAR(255),
    field VARCHAR(50),
    content TEXT NOT NULL,
    created_at DATETIME NOT NULL,
    admin_reply TEXT,
    admin_reply_at DATETIME,
    likes INT DEFAULT 0,
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

CREATE_QUIZ_SUBMISSIONS = """
CREATE TABLE IF NOT EXISTS quiz_submissions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    q1 VARCHAR(255) NOT NULL,
    q2 VARCHAR(255) NOT NULL,
    q3 VARCHAR(255) NOT NULL,
    q4_review INT NOT NULL,
    q4_mock INT NOT NULL,
    q5 TEXT NOT NULL,
    q6 TEXT NOT NULL,
    q7 TEXT NOT NULL,
    q8 TEXT,
    q9 INT NOT NULL,
    submitted_at DATETIME NOT NULL,
    INDEX idx_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

def create_tables():
    conn = pymysql.connect(**MYSQL_CONFIG)
    try:
        with conn.cursor() as cursor:
            cursor.execute(CREATE_FEEDBACKS)
            print("[OK] Created feedbacks table")
            
            cursor.execute(CREATE_QUIZ_SUBMISSIONS)
            print("[OK] Created quiz_submissions table")
        
        conn.commit()
        print("[OK] All missing tables created successfully")
    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback
        traceback.print_exc()
    finally:
        conn.close()

if __name__ == "__main__":
    create_tables()
