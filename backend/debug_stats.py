import pymysql
from pymysql.cursors import DictCursor
import json

MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "12345678",
    "database": "mianba",
    "charset": "utf8mb4",
    "cursorclass": DictCursor
}

def debug_data():
    conn = pymysql.connect(**MYSQL_CONFIG)
    try:
        with conn.cursor() as cursor:
            # 查看 interview_records 表数据
            print("=" * 80)
            print("interview_records 表数据:")
            print("=" * 80)
            cursor.execute("SELECT * FROM interview_records LIMIT 5")
            records = cursor.fetchall()
            
            for i, rec in enumerate(records):
                print(f"\n记录 {i+1}:")
                for key, value in rec.items():
                    print(f"  {key}: {repr(value)} (类型: {type(value)})")
                    
                    # 如果是 JSON 类型，尝试解析看看
                    if isinstance(value, bytes) and (b'[' in value or b'{' in value):
                        try:
                            decoded = json.loads(value.decode('utf-8'))
                            print(f"    -> 解析后: {decoded} (类型: {type(decoded)})")
                        except Exception as e:
                            print(f"    -> 解析失败: {e}")
        
        print("\n" + "=" * 80)
        print("表结构:")
        print("=" * 80)
        cursor.execute("DESCRIBE interview_records")
        for field in cursor.fetchall():
            print(f"{field['Field']}: {field['Type']}")
            
    finally:
        conn.close()

if __name__ == "__main__":
    debug_data()
