import pymysql
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from mysql_config import MYSQL_CONFIG


def init_database():
    print("开始初始化MySQL数据库...")
    
    # 连接到MySQL服务器（不指定数据库）
    config = MYSQL_CONFIG.copy()
    database_name = config.pop("database")
    
    try:
        conn = pymysql.connect(**config)
        cursor = conn.cursor()
        
        # 创建数据库
        print(f"创建数据库: {database_name}")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {database_name} DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        conn.commit()
        
        # 选择数据库
        cursor.execute(f"USE {database_name}")
        
        # 读取并执行SQL schema文件
        schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
        print(f"执行表结构文件: {schema_path}")
        
        with open(schema_path, "r", encoding="utf-8") as f:
            sql_content = f.read()
        
        # 分割多个SQL语句并执行
        statements = []
        current_statement = []
        in_comment = False
        
        for line in sql_content.split("\n"):
            line = line.strip()
            
            # 跳过空行和注释
            if not line or line.startswith("--"):
                continue
            
            # 处理多行注释（这里我们不处理，假设schema.sql只用单行注释）
            if line.startswith("/*"):
                in_comment = True
                continue
            if line.endswith("*/"):
                in_comment = False
                continue
            if in_comment:
                continue
            
            current_statement.append(line)
            
            if line.endswith(";"):
                statements.append(" ".join(current_statement))
                current_statement = []
        
        # 执行每个SQL语句
        for stmt in statements:
            try:
                cursor.execute(stmt)
                conn.commit()
            except Exception as e:
                print(f"执行SQL语句时警告: {e}")
                print(f"语句: {stmt[:100]}...")
                conn.rollback()
        
        cursor.close()
        conn.close()
        
        print("数据库和表创建成功！")
        return True
        
    except Exception as e:
        print(f"初始化数据库失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = init_database()
    sys.exit(0 if success else 1)
