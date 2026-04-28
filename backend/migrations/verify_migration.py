#!/usr/bin/env python3
import pymysql
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mysql_config import MYSQL_CONFIG


def verify_migration():
    print("=" * 60)
    print("验证迁移结果")
    print("=" * 60)
    print()
    
    try:
        conn = pymysql.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()
        
        # 需要查询的表列表
        tables = [
            "users", "user_signed_days", "products", "membership_plans",
            "user_quotas", "user_membership", "user_quota_items", "orders",
            "interview_records", "user_backgrounds", "usage_logs", "analysis_tasks",
            "favorites", "browse_history", "mock_sessions", "mock_responses",
            "mock_interview_reports"
        ]
        
        print("各表记录数:")
        print("-" * 40)
        
        total = 0
        for table in tables:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                print(f"  {table:30s}: {count:>6d} 条")
                total += count
            except Exception as e:
                print(f"  {table:30s}: 查询失败 - {e}")
        
        print("-" * 40)
        print(f"  总计: {total} 条记录")
        print()
        
        # 显示部分用户数据样本
        print("用户数据样本:")
        print("-" * 40)
        cursor.execute("SELECT user_id, username, nickname, phone, membership_type FROM users LIMIT 5")
        users = cursor.fetchall()
        for user in users:
            print(f"  ID: {user[0]}")
            print(f"    用户名: {user[1]}")
            print(f"    昵称: {user[2]}")
            print(f"    手机: {user[3]}")
            print(f"    会员: {user[4]}")
            print()
        
        cursor.close()
        conn.close()
        
        print("=" * 60)
        print("验证完成!")
        print("=" * 60)
        return True
        
    except Exception as e:
        print(f"验证失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = verify_migration()
    sys.exit(0 if success else 1)
