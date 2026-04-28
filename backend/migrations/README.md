# TinyDB 到 MySQL 迁移指南

## 概述
本工具用于将 mianba 项目的 TinyDB 数据迁移到 MySQL 数据库。

## 目录结构
```
migrations/
├── schema.sql                  # MySQL 表结构定义
├── mysql_config.py             # MySQL 连接配置
├── init_database.py            # 数据库和表初始化脚本
├── migrate_data.py             # 数据迁移脚本
├── run_migration.py            # 一键迁移脚本
├── verify_migration.py         # 迁移结果验证脚本
├── requirements_mysql.txt      # MySQL 迁移依赖
└── README.md                   # 本文件
```

## 迁移步骤

### 1. 安装依赖
```bash
cd backend/migrations
pip install -r requirements_mysql.txt
```

### 2. 配置数据库连接
编辑 `.env.mysql` 文件（在 backend 目录下）：
```
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=12345678
MYSQL_DATABASE=mianba
```

### 3. 执行迁移
```bash
cd backend/migrations
python run_migration.py
```

或者分步执行：
```bash
# 步骤1: 创建数据库和表
python init_database.py

# 步骤2: 迁移数据
python migrate_data.py
```

### 4. 验证迁移结果
```bash
python verify_migration.py
```

## MySQL 表结构说明

| 表名 | 说明 |
|------|------|
| users | 用户基本信息 |
| user_signed_days | 用户签到日期（独立表） |
| products | 商品信息 |
| membership_plans | 会员套餐 |
| user_quotas | 用户配额汇总 |
| user_membership | 用户会员关系 |
| user_quota_items | 用户配额明细 |
| orders | 订单 |
| interview_records | 面试复盘记录 |
| user_backgrounds | 用户背景 |
| usage_logs | 使用日志 |
| analysis_tasks | 分析任务 |
| favorites | 收藏 |
| browse_history | 浏览历史 |
| mock_sessions | 模拟面试会话 |
| mock_responses | 模拟面试问答 |
| mock_interview_reports | 模拟面试报告 |

## 注意事项
1. 确保 MySQL 服务已启动
2. 确保用户有创建数据库和表的权限
3. 迁移前建议备份原 mianba.json 文件
4. 如果数据量很大，迁移可能需要一些时间
5. 迁移完成后请运行 verify_migration.py 验证数据完整性
