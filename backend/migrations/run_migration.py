#!/usr/bin/env python3
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from init_database import init_database
from migrate_data import migrate_all_data


def main():
    print("=" * 60)
    print("TinyDB 到 MySQL 迁移工具")
    print("=" * 60)
    print()
    
    # 步骤1: 初始化数据库和表
    print("步骤 1/2: 初始化数据库和表结构")
    print("-" * 60)
    if not init_database():
        print("\n错误: 数据库初始化失败!")
        return 1
    print()
    
    # 步骤2: 迁移数据
    print("步骤 2/2: 迁移数据")
    print("-" * 60)
    if not migrate_all_data():
        print("\n错误: 数据迁移失败!")
        return 1
    print()
    
    print("=" * 60)
    print("迁移完成! 恭喜!")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
