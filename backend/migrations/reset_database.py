import pymysql
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from mysql_config import MYSQL_CONFIG

def reset_database():
    print("正在重置数据库...")
    
    # 连接 MySQL 服务器（不指定数据库）
    config = MYSQL_CONFIG.copy()
    db_name = config.pop("database")
    
    try:
        conn = pymysql.connect(**config)
        cursor = conn.cursor()
        
        # 删除并重新创建数据库
        print(f"删除数据库: {db_name}")
        cursor.execute(f"DROP DATABASE IF EXISTS {db_name}")
        conn.commit()
        
        print(f"创建数据库: {db_name}")
        cursor.execute(f"CREATE DATABASE {db_name} DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        conn.commit()
        
        # 选择数据库
        cursor.execute(f"USE {db_name}")
        conn.commit()
        
        # 执行 SQL 文件
        schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
        print(f"执行表结构文件: {schema_path}")
        
        with open(schema_path, "r", encoding="utf-8") as f:
            sql_content = f.read()
        
        # 分割多个 SQL 语句并执行
        statements = []
        current_statement = []
        
        for line in sql_content.split("\n"):
            line = line.strip()
            
            if not line or line.startswith("--"):
                continue
            
            current_statement.append(line)
            
            if line.endswith(";"):
                statements.append(" ".join(current_statement))
                current_statement = []
        
        # 执行每个 SQL 语句
        for stmt in statements:
            try:
                cursor.execute(stmt)
                conn.commit()
            except Exception as e:
                print(f"警告: 执行 SQL 语句失败: {e}")
                print(f"语句: {stmt[:80]}...")
                conn.rollback()
        
        cursor.close()
        conn.close()
        
        print("数据库已成功重置!")
        return True
        
    except Exception as e:
        print(f"重置数据库失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = reset_database()
    sys.exit(0 if success else 1)
