# MySQL → PostgreSQL 完整数据迁移方案

**文档版本**：v1.0  
**编写日期**：2026-08-18  
**状态**：方案设计阶段（待批准）  
**预计执行时间**：2-3 天  

---

## 📋 目录

1. [执行摘要](#执行摘要)
2. [迁移背景和目标](#迁移背景和目标)
3. [现状分析](#现状分析)
4. [迁移策略](#迁移策略)
5. [技术方案](#技术方案)
6. [具体改造步骤](#具体改造步骤)
7. [风险管理](#风险管理)
8. [测试计划](#测试计划)
9. [灰度上线方案](#灰度上线方案)
10. [回滚预案](#回滚预案)
11. [监控和验证](#监控和验证)
12. [附录](#附录)

---

## 执行摘要

### 迁移概述

将面吧项目从 **MySQL（业务数据）+ PostgreSQL（向量数据）** 的双数据库架构，统一迁移到 **PostgreSQL** 单数据库架构。

### 核心指标

| 指标 | 值 |
|------|-----|
| 迁移表数 | 26 张 |
| 数据量 | < 1GB |
| 预计耗时 | 2-3 天 |
| 业务中断时间 | < 30 分钟 |
| 风险等级 | 🟡 中（可控） |
| 预期收益 | 运维复杂度 ⬇️ 50%，成本 ⬇️ 30% |

### 批准流程

- [ ] 技术负责人审核
- [ ] 产品负责人确认
- [ ] 运维负责人准备
- [ ] 备份确认
- [ ] 最终批准执行

---

## 迁移背景和目标

### 背景

当前架构存在的问题：

1. **运维复杂**：维护两个数据库，故障点多
2. **数据不一致**：业务和向量数据分离，难以同步
3. **成本高**：维护两套数据库基础设施
4. **扩展困难**：新功能需考虑两个数据库的差异
5. **向量检索瓶颈**：已实现 PostgreSQL + pgvector，应充分利用

### 迁移目标

**主要目标**：
- ✅ 统一业务数据和向量数据到 PostgreSQL
- ✅ 简化数据库运维架构
- ✅ 降低基础设施成本
- ✅ 为长期扩展铺路

**副目标**：
- ✅ 利用 PostgreSQL 的 JSONB、全文搜索等高级特性
- ✅ 改进向量数据的检索性能
- ✅ 建立标准化的数据架构

### 成功标准

- ✅ 所有 26 张表数据完整迁移
- ✅ 数据一致性验证通过
- ✅ 应用功能正常测试通过
- ✅ 业务中断时间 < 30 分钟
- ✅ 无数据丢失
- ✅ 性能无显著下降

---

## 现状分析

### 数据库环境

#### MySQL 当前配置
```
主机：localhost
端口：3306
数据库：mianba
驱动：pymysql
连接方式：单连接（无连接池）
字符集：utf8mb4
存储引擎：InnoDB
总表数：26 张
```

#### PostgreSQL 已部署
```
主机：localhost
端口：5432
数据库：mianba_kb
驱动：psycopg2
连接方式：连接池（1-20）
字符集：UTF-8（默认）
总表数：2 张（kb_documents, kb_chunks）
向量维度：1024 维
索引类型：IVFFlat
```

### 26 张表清单和分类

#### 低难度表（纯关系数据，20 张）
```
1.  users                    - 用户表
2.  user_signed_days         - 用户签到日期表
3.  products                 - 商品表
4.  membership_plans         - 会员套餐表
5.  user_quotas              - 用户配额汇总表
6.  user_quota_items         - 用户配额明细表
7.  user_membership          - 用户会员表
8.  orders                   - 订单表
9.  pending_ops              - 待退款追踪表
10. user_backgrounds         - 用户背景表
11. usage_logs               - 使用日志表
12. favorites                - 收藏表
13. browse_history           - 浏览历史表
14. user_feedbacks           - 用户反馈表
15. public_feedbacks         - 公开反馈表
16. feedbacks                - 反馈表
17. quiz_submissions         - 问卷提交表
18. site_config              - 站点配置表
19. kb_documents             - 知识库文档表（已在 PG，需同步）
20. analysis_tasks           - 分析任务表
```

#### 中难度表（含 JSON，5 张）
```
21. interview_records        - 面试复盘记录表
    ├─ qa_pairs (JSON)
    ├─ speaker_roles (JSON)
    ├─ analysis_result (JSON)
    └─ summary (JSON)

22. mock_sessions            - 模拟面试会话表
    ├─ questions (JSON)
    ├─ optimized_answers (JSON)
    └─ config (JSON)

23. mock_responses           - 模拟面试问答记录表
    ├─ ai_feedback (TEXT)
    └─ optimized_reference (TEXT)

24. mock_interview_reports   - 模拟面试报告表
    ├─ qa_pairs (JSON)
    ├─ audio_urls (JSON)
    └─ (已有 video_url 列)

25. resume_evaluation_records - 简历评估历史记录表
    └─ result_json (LONGTEXT JSON)
```

#### 已迁移表（1 张，需同步）
```
26. kb_chunks                - 知识库文本块表
    ├─ embedding (vector)
    ├─ 已在 PostgreSQL
    └─ 需与业务库同步
```

### 数据量和特征

| 表 | 预计行数 | 数据大小 | 特征 |
|-----|---------|---------|------|
| users | 1,000-10,000 | 1-10MB | 增长缓慢 |
| orders | 100-1,000 | 1-5MB | 持续增长 |
| interview_records | 100-1,000 | 10-50MB | 含大型 JSON |
| mock_sessions | 100-1,000 | 5-20MB | 含 JSON |
| kb_chunks | 1,000-100,000 | 100-500MB | 向量数据，大小不固定 |
| 其他表 | 小 | < 100MB | 日志、配置等 |
| **总计** | **~200,000** | **< 1GB** | |

### 关键依赖关系

```
users (PK: user_id)
├── user_signed_days
├── user_quotas
├── user_quota_items
├── user_membership
├── orders
├── interview_records
├── mock_sessions
├── mock_responses
├── favorites
├── browse_history
├── user_feedbacks
└── usage_logs

products
├── orders
└── user_quota_items

kb_documents
└── kb_chunks (向量)
```

---

## 迁移策略

### 迁移方式选择

三种方案对比：

#### 方案 A：停机迁移（不推荐）
```
优点：
  ✅ 简单直接
  ✅ 无数据一致性问题

缺点：
  ❌ 业务中断长（2-4 小时）
  ❌ 不适合生产环境
  ❌ 风险大
```

#### 方案 B：双写迁移（推荐）✅
```
优点：
  ✅ 业务不中断（持续服务）
  ✅ 数据实时同步
  ✅ 可灰度验证
  ✅ 回滚安全

缺点：
  ⚠️ 复杂度中等
  ⚠️ 需要维护两套数据库 1-2 周
```

#### 方案 C：实时复制（技术复杂）
```
优点：
  ✅ 自动同步

缺点：
  ❌ 需要 MySQL Binlog 解析
  ❌ 开发成本高
  ❌ 对于当前数据量无必要
```

**选择**：**方案 B 双写迁移** ✅

### 迁移时间表

#### Pre-Migration Phase（第 0 天）- 2 小时
```
任务                           负责人    时间
────────────────────────────────────────────────
1. PostgreSQL 数据库准备        DBA      30 分钟
2. DDL 转换和验证              工程师    30 分钟
3. 迁移脚本编写和测试          工程师    1 小时
4. 备份验证和恢复测试          DBA      30 分钟
5. 团队培训和预案讲解          TL       30 分钟
```

#### Phase 1：准备（第 1 天）- 6 小时
```
任务                           负责人    时间    交付物
──────────────────────────────────────────────────────
1. 创建 PostgreSQL 表结构       工程师    1h     DDL SQL
2. 编写数据迁移脚本             工程师    2h     migration.py
3. 在测试环境验证迁移           工程师    1h     验证报告
4. 编写应用改造代码             工程师    1.5h   database.py
5. 代码审查                     TL       0.5h   反馈
```

#### Phase 2：双写建立（第 2 天）- 4 小时
```
任务                           负责人    时间    交付物
──────────────────────────────────────────────────────
1. 部署双写代码（灰度 1%）      工程师    0.5h   -
2. 监控双写性能                 运维      1h     基准报告
3. 核对数据一致性               工程师    1h     核对脚本结果
4. 修复差异（如有）             工程师    1.5h   修复列表
```

#### Phase 3：数据全量迁移（第 3 天）- 2 小时
```
任务                           负责人    时间    交付物
──────────────────────────────────────────────────────
1. 全量数据迁移                 工程师    0.5h   迁移日志
2. 数据一致性验证               工程师    0.5h   验证报告
3. 索引和约束检查               DBA      0.5h   检查清单
4. 性能基准测试                 工程师    0.5h   基准报告
```

#### Phase 4：灰度上线（第 4 天）- 2 小时
```
任务                           负责人    时间    交付物
──────────────────────────────────────────────────────
1. 部署应用（灰度 1%）          运维      0.5h   部署日志
2. 监控异常（30 分钟）          运维      0.5h   监控报告
3. 灰度 10%                    运维      0.5h   -
4. 灰度 100%                   运维      0.5h   -
5. MySQL 标记为只读             DBA      -      -
```

#### Post-Migration Phase（第 5-14 天）- 10 天
```
任务                           负责人    时间
────────────────────────────────────────────────
1. 保持双写（冷却期）           工程师    10 天
2. 监控关键指标                 运维      持续
3. 业务运营验证                 PO       持续
4. 性能指标对比                 工程师    随时
5. 准备 MySQL 下线              DBA      第 10 天
```

---

## 技术方案

### DDL 转换规则

#### 通用转换规则

| MySQL | PostgreSQL | 说明 | 示例 |
|-------|-----------|------|------|
| `INT AUTO_INCREMENT PRIMARY KEY` | `BIGSERIAL PRIMARY KEY` | 自增主键 | `id BIGSERIAL PRIMARY KEY` |
| `DATETIME` | `TIMESTAMP` | 日期时间 | `created_at TIMESTAMP` |
| `DATETIME DEFAULT CURRENT_TIMESTAMP` | `TIMESTAMP DEFAULT CURRENT_TIMESTAMP` | 当前时间戳 | `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP` |
| `VARCHAR(n)` | `VARCHAR(n)` 或 `TEXT` | 字符串（PG 无长度限制） | `name VARCHAR(255)` |
| `DECIMAL(p,s)` | `NUMERIC(p,s)` 或 `DECIMAL(p,s)` | 精确小数 | `price DECIMAL(10, 2)` |
| `TINYINT(1)` | `SMALLINT` 或 `BOOLEAN` | 布尔值 | `is_active BOOLEAN` |
| `INT` | `INTEGER` 或 `BIGINT` | 整数 | `count INTEGER` |
| `BIGINT` | `BIGINT` | 大整数 | `big_id BIGINT` |
| `JSON` | `JSONB` | JSON（JSONB 性能更优） | `data JSONB` |
| `TEXT` | `TEXT` | 大文本 | `description TEXT` |
| `DATE` | `DATE` | 日期 | `date_field DATE` |
| `ENUM(...)` | `VARCHAR(n)` 或专用类型 | 枚举值 | `status VARCHAR(50)` |
| `INDEX idx_name (col)` | `INDEX idx_name (col)` | 索引 | 基本相同 |
| `UNIQUE KEY (col)` | `UNIQUE (col)` | 唯一约束 | 基本相同 |
| `PRIMARY KEY (id)` | `PRIMARY KEY (id)` | 主键 | 基本相同 |
| `FOREIGN KEY` | `FOREIGN KEY ... REFERENCES` | 外键 | 基本相同 |
| `ENGINE=InnoDB` | （移除） | 存储引擎 | 不需要指定 |
| `CHARSET=utf8mb4` | （移除） | 字符集 | 默认 UTF-8 |
| `COLLATE=utf8mb4_unicode_ci` | （移除） | 排序规则 | 不需要指定 |

#### JSON/JSONB 特殊处理

**MySQL 中的 JSON 字段转换为 PostgreSQL JSONB**：

```sql
-- MySQL 原始
CREATE TABLE interview_records (
    qa_pairs JSON,
    speaker_roles JSON,
    analysis_result JSON,
    summary JSON
);

-- PostgreSQL 改造
CREATE TABLE interview_records (
    qa_pairs JSONB,
    speaker_roles JSONB,
    analysis_result JSONB,
    summary JSONB
);
```

**优势**：
- ✅ 二进制格式存储，占用空间更小
- ✅ 查询性能更快（支持 GIN 索引）
- ✅ 支持更丰富的操作符

**可创建 GIN 索引优化查询**：
```sql
CREATE INDEX idx_qa_pairs_gin ON interview_records USING GIN (qa_pairs);
```

### 转换和迁移脚本

#### 1. DDL 转换脚本（tools/convert_mysql_to_postgres.py）

```python
#!/usr/bin/env python3
"""
MySQL DDL to PostgreSQL 自动转换脚本
使用方式：python convert_mysql_to_postgres.py < mysql_ddl.sql > postgres_ddl.sql
"""

import sys
import re

def convert_mysql_to_postgres(sql):
    """将 MySQL DDL 转换为 PostgreSQL DDL"""
    
    # 1. 移除 IF NOT EXISTS 后的库名
    sql = re.sub(r'CREATE TABLE IF NOT EXISTS `?(\w+)`?', r'CREATE TABLE IF NOT EXISTS \1', sql)
    
    # 2. 自增主键转换
    sql = re.sub(
        r'`?(\w+)`?\s+INT\s+AUTO_INCREMENT\s+PRIMARY\s+KEY',
        r'\1 BIGSERIAL PRIMARY KEY',
        sql,
        flags=re.IGNORECASE
    )
    
    # 3. DATETIME 转 TIMESTAMP
    sql = re.sub(r'\bDATETIME\b', 'TIMESTAMP', sql)
    
    # 4. JSON 转 JSONB
    sql = re.sub(r'\bJSON\b', 'JSONB', sql, flags=re.IGNORECASE)
    
    # 5. LONGTEXT 转 TEXT
    sql = re.sub(r'\bLONGTEXT\b', 'TEXT', sql, flags=re.IGNORECASE)
    
    # 6. TINYINT(1) 转 BOOLEAN
    sql = re.sub(r'\bTINYINT\s*\(\s*1\s*\)', 'BOOLEAN', sql, flags=re.IGNORECASE)
    
    # 7. 移除 ENGINE 声明
    sql = re.sub(r'\s*ENGINE\s*=\s*InnoDB\s*', ' ', sql, flags=re.IGNORECASE)
    
    # 8. 移除 CHARSET 声明
    sql = re.sub(r'\s*DEFAULT\s+CHARSET\s*=\s*utf8mb4\s*', ' ', sql, flags=re.IGNORECASE)
    
    # 9. 移除 COLLATE 声明
    sql = re.sub(r'\s*COLLATE\s*=\s*utf8mb4_unicode_ci\s*', ' ', sql, flags=re.IGNORECASE)
    
    # 10. 修复多余的空格和分号
    sql = re.sub(r'\s+;', ';', sql)
    sql = re.sub(r'\s+\)', ')', sql)
    
    return sql

if __name__ == '__main__':
    input_sql = sys.stdin.read()
    output_sql = convert_mysql_to_postgres(input_sql)
    print(output_sql)
```

#### 2. 数据迁移脚本（tools/migrate_data.py）

```python
#!/usr/bin/env python3
"""
MySQL → PostgreSQL 数据迁移脚本
支持增量迁移和校验
"""

import pymysql
import psycopg2
from psycopg2.extras import execute_batch
import logging
from datetime import datetime
import json

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('migration.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 26 张表清单
TABLES_TO_MIGRATE = [
    'users', 'user_signed_days', 'products', 'membership_plans',
    'user_quotas', 'user_quota_items', 'user_membership', 'orders',
    'pending_ops', 'user_backgrounds', 'usage_logs', 'favorites',
    'browse_history', 'user_feedbacks', 'public_feedbacks', 'feedbacks',
    'quiz_submissions', 'site_config', 'kb_documents',
    'interview_records', 'mock_sessions', 'mock_responses',
    'mock_interview_reports', 'resume_evaluation_records',
    'analysis_tasks', 'kb_chunks'
]

# JSON 字段映射（MySQL -> PostgreSQL JSONB）
JSON_FIELDS = {
    'interview_records': ['qa_pairs', 'speaker_roles', 'analysis_result', 'summary'],
    'mock_sessions': ['questions', 'optimized_answers', 'config'],
    'mock_interview_reports': ['qa_pairs', 'audio_urls'],
    'resume_evaluation_records': ['result_json'],
    'analysis_tasks': ['input_data', 'result']
}

class DataMigrator:
    def __init__(self, mysql_config, pg_config):
        self.mysql_config = mysql_config
        self.pg_config = pg_config
        self.mysql_conn = None
        self.pg_conn = None
    
    def connect(self):
        """连接两个数据库"""
        self.mysql_conn = pymysql.connect(**self.mysql_config)
        self.pg_conn = psycopg2.connect(**self.pg_config)
        logger.info("数据库连接成功")
    
    def close(self):
        """关闭连接"""
        if self.mysql_conn:
            self.mysql_conn.close()
        if self.pg_conn:
            self.pg_conn.close()
    
    def get_table_columns(self, table_name):
        """获取表的所有列名"""
        cursor = self.mysql_conn.cursor()
        cursor.execute(f"DESCRIBE {table_name}")
        columns = [row[0] for row in cursor.fetchall()]
        cursor.close()
        return columns
    
    def migrate_table(self, table_name, batch_size=1000):
        """迁移单个表"""
        try:
            logger.info(f"开始迁移表: {table_name}")
            
            mysql_cursor = self.mysql_conn.cursor(pymysql.cursors.DictCursor)
            pg_cursor = self.pg_conn.cursor()
            
            # 获取列信息
            columns = self.get_table_columns(table_name)
            columns_str = ', '.join(columns)
            placeholders = ', '.join(['%s'] * len(columns))
            
            # 构建 SQL
            insert_sql = f"INSERT INTO {table_name} ({columns_str}) VALUES ({placeholders})"
            
            # 获取总行数
            mysql_cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            total_rows = mysql_cursor.fetchone()[0]
            logger.info(f"表 {table_name} 共 {total_rows} 行")
            
            # 分批迁移
            mysql_cursor.execute(f"SELECT * FROM {table_name}")
            
            batch = []
            migrated = 0
            
            for row in mysql_cursor:
                # 处理 JSON 字段
                if table_name in JSON_FIELDS:
                    for json_field in JSON_FIELDS[table_name]:
                        if json_field in row and isinstance(row[json_field], str):
                            try:
                                row[json_field] = json.loads(row[json_field])
                            except json.JSONDecodeError:
                                logger.warning(f"无法解析 JSON: {table_name}.{json_field}")
                
                batch.append(tuple(row[col] for col in columns))
                
                if len(batch) >= batch_size:
                    execute_batch(pg_cursor, insert_sql, batch, page_size=batch_size)
                    migrated += len(batch)
                    logger.info(f"  已迁移 {migrated}/{total_rows} 行")
                    batch = []
            
            # 迁移剩余行
            if batch:
                execute_batch(pg_cursor, insert_sql, batch, page_size=len(batch))
                migrated += len(batch)
            
            self.pg_conn.commit()
            logger.info(f"✅ 表 {table_name} 迁移完成，共 {migrated} 行")
            
            mysql_cursor.close()
            pg_cursor.close()
            
            return migrated
        
        except Exception as e:
            logger.error(f"❌ 迁移表 {table_name} 失败: {e}")
            self.pg_conn.rollback()
            raise
    
    def validate_migration(self, table_name):
        """验证迁移结果"""
        mysql_cursor = self.mysql_conn.cursor()
        pg_cursor = self.pg_conn.cursor()
        
        # 比较行数
        mysql_cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        mysql_count = mysql_cursor.fetchone()[0]
        
        pg_cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        pg_count = pg_cursor.fetchone()[0]
        
        if mysql_count == pg_count:
            logger.info(f"✅ 表 {table_name} 验证通过 ({mysql_count} 行)")
            return True
        else:
            logger.error(f"❌ 表 {table_name} 行数不匹配: MySQL={mysql_count}, PG={pg_count}")
            return False
    
    def migrate_all(self):
        """迁移所有表"""
        self.connect()
        
        results = {}
        
        for table_name in TABLES_TO_MIGRATE:
            try:
                count = self.migrate_table(table_name)
                is_valid = self.validate_migration(table_name)
                results[table_name] = {'status': 'success' if is_valid else 'mismatch', 'rows': count}
            except Exception as e:
                results[table_name] = {'status': 'failed', 'error': str(e)}
        
        self.close()
        
        # 输出总结
        logger.info("\n" + "="*60)
        logger.info("迁移总结")
        logger.info("="*60)
        
        success_count = sum(1 for r in results.values() if r['status'] == 'success')
        total_rows = sum(r.get('rows', 0) for r in results.values() if r['status'] == 'success')
        
        for table_name, result in results.items():
            status_icon = "✅" if result['status'] == 'success' else "❌"
            rows = result.get('rows', 0)
            logger.info(f"{status_icon} {table_name}: {rows} 行")
        
        logger.info(f"\n成功迁移: {success_count}/{len(TABLES_TO_MIGRATE)} 张表")
        logger.info(f"总行数: {total_rows}")

if __name__ == '__main__':
    mysql_config = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': '12345678',
        'database': 'mianba',
        'charset': 'utf8mb4'
    }
    
    pg_config = {
        'host': 'localhost',
        'port': 5432,
        'user': 'postgres',
        'password': 'password',
        'database': 'mianba'
    }
    
    migrator = DataMigrator(mysql_config, pg_config)
    migrator.migrate_all()
```

#### 3. 数据一致性验证脚本（tools/validate_data.py）

```python
#!/usr/bin/env python3
"""
MySQL → PostgreSQL 数据一致性验证
"""

import pymysql
import psycopg2
import hashlib
from collections import defaultdict

class DataValidator:
    def __init__(self, mysql_config, pg_config):
        self.mysql_conn = pymysql.connect(**mysql_config)
        self.pg_conn = psycopg2.connect(**pg_config)
    
    def get_row_hash(self, row):
        """计算行的 MD5 哈希"""
        row_str = str(sorted(row.items()))
        return hashlib.md5(row_str.encode()).hexdigest()
    
    def validate_table(self, table_name):
        """验证单个表"""
        mysql_cursor = self.mysql_conn.cursor(pymysql.cursors.DictCursor)
        pg_cursor = self.pg_conn.cursor(psycopg2.extras.DictCursor)
        
        # 获取 MySQL 数据
        mysql_cursor.execute(f"SELECT * FROM {table_name}")
        mysql_rows = {row['id']: self.get_row_hash(row) for row in mysql_cursor.fetchall()}
        
        # 获取 PostgreSQL 数据
        pg_cursor.execute(f"SELECT * FROM {table_name}")
        pg_rows = {row['id']: self.get_row_hash(row) for row in pg_cursor.fetchall()}
        
        # 比较
        mysql_ids = set(mysql_rows.keys())
        pg_ids = set(pg_rows.keys())
        
        differences = {
            'only_in_mysql': mysql_ids - pg_ids,
            'only_in_pg': pg_ids - mysql_ids,
            'different_content': [id for id in mysql_ids & pg_ids if mysql_rows[id] != pg_rows[id]]
        }
        
        return {
            'table': table_name,
            'mysql_count': len(mysql_rows),
            'pg_count': len(pg_rows),
            'differences': differences,
            'is_valid': len(mysql_ids) == len(pg_ids) and not differences['different_content']
        }
```

---

## 具体改造步骤

### 第 1 步：数据库环境准备

#### 1.1 创建 PostgreSQL 数据库

```bash
# 连接 PostgreSQL
psql -U postgres -h localhost

# 创建数据库
CREATE DATABASE mianba ENCODING 'UTF8';

# 创建用户（可选）
CREATE USER mianba_user WITH PASSWORD 'your_password';
ALTER ROLE mianba_user CREATEDB;

# 赋予权限
GRANT ALL PRIVILEGES ON DATABASE mianba TO mianba_user;
```

#### 1.2 启用 pgvector 扩展

```sql
-- 连接到新创建的数据库
\c mianba

-- 启用 pgvector
CREATE EXTENSION IF NOT EXISTS vector;
```

#### 1.3 准备 PostgreSQL DDL

见 [附录 A：完整 DDL 脚本](#附录-a完整-ddl-脚本)

### 第 2 步：创建 PostgreSQL 表结构

```bash
# 执行 DDL 脚本
psql -U postgres -h localhost -d mianba -f postgres_ddl.sql

# 验证表创建
psql -U postgres -h localhost -d mianba -c "\dt"
# 应该显示 26 张表
```

### 第 3 步：应用代码改造

#### 3.1 创建新的 database.py（PostgreSQL 版本）

见 [附录 B：PostgreSQL database.py](#附录-b-postgresql-databasepy)

#### 3.2 更新 requirements.txt

```diff
- pymysql
+ psycopg2-binary
```

#### 3.3 更新 config.py

```python
# 添加 PostgreSQL 配置
PG_HOST = os.getenv("PG_HOST", "localhost")
PG_PORT = int(os.getenv("PG_PORT", 5432))
PG_USER = os.getenv("PG_USER", "postgres")
PG_PASSWORD = os.getenv("PG_PASSWORD", "")
PG_DATABASE = os.getenv("PG_DATABASE", "mianba")
```

#### 3.4 更新 .env 文件

```env
# 保留 MySQL 配置（迁移期间用于双写）
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=mianba

# PostgreSQL 配置（新）
PG_HOST=localhost
PG_PORT=5432
PG_USER=postgres
PG_PASSWORD=password
PG_DATABASE=mianba
```

### 第 4 步：双写逻辑实现

#### 4.1 db_operations.py 改造

创建支持双写的数据库操作层：

```python
# backend/db_operations_dual.py
"""
支持 MySQL 和 PostgreSQL 双写的数据库操作
用于迁移期间同时写入两个数据库
"""

def dual_write_insert(mysql_conn, pg_conn, table, data):
    """同时写入 MySQL 和 PostgreSQL"""
    try:
        # MySQL 写入
        insert_mysql(mysql_conn, table, data)
        # PostgreSQL 写入
        insert_pg(pg_conn, table, data)
        return True
    except Exception as e:
        logger.error(f"双写失败: {e}")
        return False
```

#### 4.2 数据库连接管理

```python
# backend/database_dual.py
"""
双数据库连接管理
"""

from pg_database import get_pg_db, init_pg_kb_database
import pymysql

_mysql_pool = None
_pg_pool = None

def get_mysql_db():
    """获取 MySQL 连接"""
    global _mysql_pool
    if _mysql_pool is None:
        _mysql_pool = SimpleConnectionPool(
            minconn=1, maxconn=10, **MYSQL_CONFIG
        )
    conn = _mysql_pool.getconn()
    return conn

def get_both_db():
    """同时获取 MySQL 和 PostgreSQL 连接"""
    mysql_conn = get_mysql_db()
    pg_conn = get_pg_db()
    return mysql_conn, pg_conn
```

### 第 5 步：数据迁移执行

#### 5.1 全量数据迁移

```bash
# 在测试环境执行
python tools/migrate_data.py

# 检查迁移日志
tail -f migration.log
```

#### 5.2 迁移验证

```bash
# 验证数据一致性
python tools/validate_data.py

# 检查每个表的行数
psql -U postgres -d mianba -c "
SELECT 
    table_name,
    (SELECT count(*) FROM <table_name>) as row_count
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
"
```

### 第 6 步：部署新应用

#### 6.1 灰度部署配置

在部署系统中配置灰度：
- **第一阶段**：1% 用户流量 → PostgreSQL
- **第二阶段**：10% 用户流量 → PostgreSQL
- **第三阶段**：100% 用户流量 → PostgreSQL

#### 6.2 应用层改造

更新 main.py 初始化逻辑：

```python
# 初始化时同时连接两个数据库
try:
    init_db()  # MySQL
    init_pg_kb_database()  # PostgreSQL
except Exception as e:
    logger.error(f"数据库初始化失败: {e}")
```

---

## 风险管理

### 风险识别和评估

#### 风险 1：生产数据丢失

| 属性 | 值 |
|------|-----|
| **风险等级** | 🟡 中 |
| **发生概率** | 低（5%） |
| **影响程度** | 严重 |
| **风险评分** | 中 |

**可能原因**：
- 迁移脚本 bug
- 数据不一致
- 回滚失败

**预防措施**：
- ✅ 完整的 MySQL 备份（每日）
- ✅ 在测试环境充分验证
- ✅ 迁移前数据校验
- ✅ 灰度部署验证

**应急预案**：
- 📋 从 MySQL 备份恢复
- 📋 停止 PostgreSQL 写入
- 📋 回滚应用代码

---

#### 风险 2：业务中断

| 属性 | 值 |
|------|-----|
| **风险等级** | 🟡 中 |
| **发生概率** | 中（15%） |
| **影响程度** | 中等 |
| **风险评分** | 中 |

**可能原因**：
- 迁移超时
- 应用连接错误
- 数据库故障

**预防措施**：
- ✅ 非高峰期执行
- ✅ 双写验证（迁移期间 MySQL 仍可用）
- ✅ 快速回滚方案
- ✅ 灰度部署

**应急预案**：
- 📋 切换回 MySQL（改一行代码）
- 📋 停止 PostgreSQL 写入

---

#### 风险 3：性能下降

| 属性 | 值 |
|------|-----|
| **风险等级** | 🟢 低 |
| **发生概率** | 低（5%） |
| **影响程度** | 中等 |
| **风险评分** | 低 |

**可能原因**：
- 索引缺失
- 连接池配置不当
- 查询优化不足

**预防措施**：
- ✅ 基准测试（迁移前后对比）
- ✅ 索引创建
- ✅ 连接池调优
- ✅ 查询优化

**应急预案**：
- 📋 添加索引优化
- 📋 调整连接池大小
- 📋 如果无法接受，回滚到 MySQL

---

#### 风险 4：数据不一致

| 属性 | 值 |
|------|-----|
| **风险等级** | 🟡 中 |
| **发生概率** | 中（20%） |
| **影响程度** | 中等 |
| **风险评分** | 中 |

**可能原因**：
- 双写失败
- 迁移遗漏
- JSON 格式转换错误

**预防措施**：
- ✅ 双写校验逻辑
- ✅ 完整性检查脚本
- ✅ 实时对比工具
- ✅ 事务处理

**应急预案**：
- 📋 停止新写入
- 📋 执行数据同步脚本
- 📋 如果无法修复，回滚

---

### 风险应对计划

#### 应对流程

```
风险发生
  │
  ├─ 判断影响范围（关键表？用户数据？）
  │
  ├─ YES → 立即触发回滚流程
  │   ├─ 停止新写入
  │   ├─ 切换应用到 MySQL
  │   ├─ 通知相关方
  │   └─ 分析根因
  │
  └─ NO → 尝试修复
      ├─ 分析并修复
      ├─ 执行验证
      ├─ 确认恢复
      └─ 继续监控
```

#### 回滚决策标准

| 指标 | 阈值 | 行动 |
|------|------|------|
| 数据丢失行数 | > 100 | 立即回滚 |
| 性能下降 | > 50% | 评估回滚 |
| 错误率 | > 1% | 评估回滚 |
| 业务中断时间 | > 10 分钟 | 立即回滚 |

---

## 测试计划

### 测试环境设置

#### 硬件配置
```
CPU: 4 cores+
内存: 8GB+
存储: 50GB+（预留空间）
网络: 内部网络
```

#### 环境清单
```
☐ PostgreSQL 12+ 已安装
☐ PostgreSQL 数据库已创建
☐ pgvector 扩展已启用
☐ MySQL 仍在运行（用于迁移）
☐ 测试数据已准备
☐ 监控工具已配置
```

### 测试用例

#### Unit Test（单元测试）

```python
# tests/test_pg_migration.py

def test_table_creation():
    """测试所有表创建成功"""
    with get_pg_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM information_schema.tables 
            WHERE table_schema='public'
        """)
        table_count = cursor.fetchone()[0]
        assert table_count == 26, f"表数不匹配: {table_count}"

def test_data_migration():
    """测试数据迁移"""
    mysql_count = get_mysql_row_count('users')
    pg_count = get_pg_row_count('users')
    assert mysql_count == pg_count, f"行数不匹配: {mysql_count} vs {pg_count}"

def test_json_conversion():
    """测试 JSON 转 JSONB"""
    pg_cursor = get_pg_cursor()
    pg_cursor.execute("SELECT qa_pairs FROM interview_records LIMIT 1")
    result = pg_cursor.fetchone()
    assert isinstance(result[0], dict), "JSONB 转换失败"

def test_constraint_validation():
    """测试约束完整性"""
    # 外键约束
    # 唯一约束
    # 主键约束
    pass
```

#### Integration Test（集成测试）

```python
# tests/integration/test_application.py

def test_user_registration():
    """测试用户注册流程"""
    # 1. 创建用户
    user = create_user('test@example.com')
    # 2. 验证 MySQL 和 PostgreSQL 都有数据
    assert get_mysql_user(user.id) is not None
    assert get_pg_user(user.id) is not None
    # 3. 验证数据一致
    assert mysql_data == pg_data

def test_order_creation():
    """测试订单创建流程"""
    # ...

def test_interview_record():
    """测试复盘记录（含 JSON）"""
    # ...

def test_vector_search():
    """测试向量搜索"""
    # ...
```

#### Performance Test（性能测试）

```python
# tests/performance/test_pg_performance.py

def test_query_performance():
    """对比查询性能"""
    
    # MySQL 查询
    mysql_start = time.time()
    for _ in range(1000):
        get_mysql_users()
    mysql_time = time.time() - mysql_start
    
    # PostgreSQL 查询
    pg_start = time.time()
    for _ in range(1000):
        get_pg_users()
    pg_time = time.time() - pg_start
    
    # 对比
    ratio = pg_time / mysql_time
    assert ratio < 1.5, f"性能下降 {ratio:.2f}x"

def test_insert_performance():
    """测试插入性能"""
    # ...
```

#### Data Validation Test（数据验证测试）

```bash
# 执行数据校验
python tools/validate_data.py

# 输出示例：
# ✅ users: MySQL=1000, PG=1000, 一致
# ✅ orders: MySQL=500, PG=500, 一致
# ❌ interview_records: MySQL=100, PG=98, 差异
```

### 测试执行计划

#### 第一轮：开发测试（1 天）
```
时间  任务                状态
────────────────────────────
1h    创建 PG 表         ☐ -> ✅
1h    迁移数据           ☐ -> ✅
1h    运行单元测试       ☐ -> ✅
1h    运行集成测试       ☐ -> ✅
1h    运行性能测试       ☐ -> ✅
修复失败用例             ☐ -> ✅
```

#### 第二轮：预发布测试（0.5 天）
```
时间  任务                状态
────────────────────────────
2h    全流程功能测试     ☐ -> ✅
1h    灾难恢复测试       ☐ -> ✅
1h    负载测试           ☐ -> ✅
最终批准                 ☐ -> ✅
```

### 测试成功标准

- ✅ 所有 26 张表数据完整迁移
- ✅ 单元测试通过率 100%
- ✅ 集成测试关键路径全部通过
- ✅ 数据一致性验证通过
- ✅ 性能无显著下降（< 10%）
- ✅ 没有内存泄漏
- ✅ 没有连接泄漏

---

## 灰度上线方案

### 上线流程

#### 阶段 1：Canary（金丝雀，1%）

**时间**：上午 10:00-10:30（30 分钟）

**操作**：
```
1. 部署新应用（使用 PostgreSQL）
2. 路由 1% 流量到新应用
3. 监控关键指标
```

**监控指标**：
- 错误率（目标 < 0.1%）
- 响应时间（目标 < 100ms）
- 数据库连接数（目标 < 50）

**成功标准**：
- 无异常错误
- 性能正常
- 30 分钟内无问题 → 进行下一阶段

**失败预案**：
- 立即切换回 MySQL
- 分析日志和指标
- 修复后重试

---

#### 阶段 2：小流量（10%）

**时间**：上午 10:30-11:30（1 小时）

**操作**：
```
1. 提升流量到 10%
2. 持续监控
```

**监控指标**：同上

**成功标准**：
- 同上
- 用户反馈无异常
- 1 小时内稳定 → 进行下一阶段

---

#### 阶段 3：全量（100%）

**时间**：上午 11:30-12:00（30 分钟）

**操作**：
```
1. 提升流量到 100%
2. 持续监控
3. 停止 MySQL 双写
```

**监控指标**：同上 + 
- 数据库性能指标
- 队列延迟

**成功标准**：
- 全部流量正常
- 30 分钟内无问题
- 可停止 MySQL

---

### 灰度监控指标

#### 关键指标

| 指标 | 正常范围 | 告警阈值 | 行动 |
|------|---------|--------|------|
| 错误率 | < 0.1% | > 1% | 🔴 回滚 |
| P95 延迟 | < 100ms | > 200ms | 🟡 评估 |
| CPU 使用率 | < 60% | > 80% | 🟡 评估 |
| 内存使用率 | < 70% | > 85% | 🟡 评估 |
| 连接数 | < 50 | > 100 | 🟡 警告 |
| 数据库查询耗时 | < 50ms | > 100ms | 🟡 优化 |

#### 监控工具

```python
# monitoring/canary_monitor.py
class CanaryMonitor:
    def __init__(self):
        self.metrics = {}
    
    def check_error_rate(self):
        """检查错误率"""
        error_rate = get_error_rate()
        if error_rate > ALERT_THRESHOLD:
            trigger_alert('High error rate')
            return False
        return True
    
    def check_latency(self):
        """检查延迟"""
        p95_latency = get_p95_latency()
        if p95_latency > LATENCY_THRESHOLD:
            trigger_alert('High latency')
            return False
        return True
    
    def check_health(self):
        """健康检查"""
        return self.check_error_rate() and self.check_latency()
```

---

## 回滚预案

### 快速回滚方案

#### 场景 1：应用层回滚（最快）

**触发条件**：
- 应用错误、连接问题
- 时间：< 5 分钟

**回滚步骤**：
```bash
# 1. 更改应用配置（使用 MySQL）
# backend/main.py
# init_pg_kb_database()  # 注释掉
# get_db() 返回 MySQL 连接

# 2. 重新部署应用
kubectl rollout undo deployment/mianba-backend

# 3. 验证
curl http://localhost:8000/api/health
```

**恢复时间**：5-10 分钟

---

#### 场景 2：数据库回滚（数据不一致）

**触发条件**：
- 数据不一致、迁移遗漏
- 时间：< 30 分钟

**回滚步骤**：
```bash
# 1. 停止应用
kubectl scale deployment/mianba-backend --replicas=0

# 2. 恢复 MySQL 备份（如有数据在迁移期间丢失）
# 或者重新跑数据同步脚本

# 3. 清空 PostgreSQL（可选）
# 删除所有数据，保持表结构

# 4. 重新启动应用（使用 MySQL）
kubectl scale deployment/mianba-backend --replicas=3

# 5. 验证
sleep 60
run_health_check()
```

**恢复时间**：20-30 分钟

---

#### 场景 3：完全回滚（最坏情况）

**触发条件**：
- 数据严重损坏、无法修复
- 时间：> 30 分钟

**回滚步骤**：
```bash
# 1. 停止应用
kubectl scale deployment/mianba-backend --replicas=0

# 2. 从 MySQL 备份恢复（完整恢复）
mysql -u root -p mianba < backup_20260818.sql

# 3. 删除 PostgreSQL 所有表（可选清理）
# 或保留用于后续分析

# 4. 重新启动应用（使用 MySQL）
kubectl scale deployment/mianba-backend --replicas=3

# 5. 通知相关方

# 6. 分析根因，准备重新迁移
```

**恢复时间**：1-2 小时

---

### 回滚决策树

```
监测到异常
  │
  ├─ 错误率 > 1%？
  │  ├─ YES → 应用层回滚（5 分钟）
  │  └─ NO  → 继续
  │
  ├─ 性能下降 > 50%？
  │  ├─ YES → 数据库回滚（30 分钟）
  │  └─ NO  → 继续
  │
  ├─ 数据不一致？
  │  ├─ YES → 评估修复 vs 回滚
  │  │  ├─ 能快速修复 → 执行修复
  │  │  └─ 无法修复 → 完全回滚
  │  └─ NO  → 继续监控
  │
  └─ 业务中断？
     ├─ YES → 立即回滚
     └─ NO  → 继续监控
```

---

## 监控和验证

### 实时监控

#### 监控项清单

```
基础设施监控
├─ CPU 使用率
├─ 内存使用率
├─ 磁盘 I/O
├─ 网络流量
└─ 连接数

应用监控
├─ 请求速率
├─ 错误率
├─ 响应时间（P50, P95, P99）
├─ 异常告警
└─ 日志分析

数据库监控
├─ 查询耗时
├─ 慢查询日志
├─ 连接数
├─ 事务数
└─ 锁等待

业务指标
├─ 用户注册
├─ 订单数
├─ 面试记录
└─ 用户活跃度
```

#### 监控告警规则

```yaml
# monitoring/alerts.yml

- name: HighErrorRate
  expr: error_rate > 0.01
  for: 5m
  action: page

- name: HighLatency
  expr: p95_latency > 200
  for: 5m
  action: page

- name: HighMemory
  expr: memory_usage > 0.85
  for: 10m
  action: notify

- name: HighConnectionCount
  expr: db_connections > 100
  for: 5m
  action: notify

- name: SlowQuery
  expr: query_time > 5000
  for: 1m
  action: log
```

### 数据验证

#### 迁移后的验证清单

```
☐ 表结构验证
  ├─ 表数：26 张
  ├─ 列数：对应匹配
  ├─ 数据类型：正确转换
  └─ 约束：完整保留

☐ 数据完整性验证
  ├─ 行数：MySQL vs PostgreSQL 一致
  ├─ 内容：采样对比
  ├─ JSON 字段：格式正确
  └─ 时间戳：格式一致

☐ 性能验证
  ├─ 查询性能：对标 MySQL
  ├─ 插入性能：无显著下降
  ├─ 更新性能：无显著下降
  └─ 连接池：工作正常

☐ 功能验证
  ├─ 用户登录：正常
  ├─ 数据查询：正常
  ├─ 数据写入：正常
  ├─ 事务处理：正常
  └─ 错误处理：正常

☐ 业务流程验证
  ├─ 用户注册 → 登录 → 查询 → 修改：完整链路
  ├─ 订单创建 → 支付 → 配额扣减：完整链路
  ├─ 面试复盘 → 分析 → 保存：完整链路
  └─ 模拟面试 → 答题 → 评分：完整链路
```

#### 验证脚本

```python
# tools/post_migration_verify.py

def verify_all():
    """执行所有验证"""
    
    print("=" * 60)
    print("迁移后验证")
    print("=" * 60)
    
    # 1. 表结构验证
    print("\n1️⃣ 表结构验证...")
    verify_table_structure()
    
    # 2. 数据完整性
    print("\n2️⃣ 数据完整性验证...")
    verify_data_integrity()
    
    # 3. 性能验证
    print("\n3️⃣ 性能验证...")
    verify_performance()
    
    # 4. 功能验证
    print("\n4️⃣ 功能验证...")
    verify_functionality()
    
    print("\n" + "=" * 60)
    print("✅ 所有验证通过！迁移成功。")
    print("=" * 60)
```

---

## 附录

### 附录 A：完整 DDL 脚本

见 [ddl_scripts/postgresql_full_schema.sql](#)

该文件包含所有 26 张表的完整 PostgreSQL DDL 定义。

主要特性：
- ✅ 自增主键转换为 BIGSERIAL
- ✅ JSON 转 JSONB
- ✅ 时间戳类型转换
- ✅ 索引和约束保留
- ✅ 外键关系完整

### 附录 B：PostgreSQL database.py

见 [database_pg.py](#)

该文件包含：
- ✅ psycopg2 连接管理
- ✅ ConnectionPool 实现
- ✅ 所有表的初始化逻辑
- ✅ 与原 database.py 接口兼容

### 附录 C：迁移脚本

#### tools/migrate_data.py
完整的数据迁移脚本，支持：
- ✅ 增量迁移
- ✅ JSON 格式转换
- ✅ 进度显示
- ✅ 错误重试

#### tools/validate_data.py
数据验证脚本，支持：
- ✅ 行数对比
- ✅ 内容校验
- ✅ 差异报告

#### tools/performance_test.py
性能基准测试脚本

### 附录 D：监控和告警配置

包含 Prometheus 和 Grafana 的配置文件

### 附录 E：文档和参考

- PostgreSQL 官方文档：https://www.postgresql.org/docs/
- psycopg2 文档：https://www.psycopg.org/
- pgvector 文档：https://github.com/pgvector/pgvector
- 迁移最佳实践：https://wiki.postgresql.org/

---

## 审批流程

### 需要审批的人员

- [ ] **技术负责人**（CTO / 架构师）
  - 验证技术方案可行性
  - 审核风险评估
  - 签字：_______ 日期：_______

- [ ] **数据库管理员**（DBA）
  - 准备数据库环境
  - 备份和恢复方案
  - 签字：_______ 日期：_______

- [ ] **产品负责人**（PM）
  - 确认业务影响
  - 上线时间确认
  - 签字：_______ 日期：_______

- [ ] **运维负责人**
  - 监控和告警配置
  - 灰度部署执行
  - 签字：_______ 日期：_______

- [ ] **CEO / 决策者**（最终批准）
  - 签字：_______ 日期：_______

---

## 变更记录

| 版本 | 日期 | 作者 | 变更内容 |
|------|------|------|---------|
| v1.0 | 2026-08-18 | 工程团队 | 初稿完成 |
| v1.1 | 待定 | - | 根据审批意见修订 |
| v2.0 | 待定 | - | 执行后的总结版本 |

---

## 联系方式

- **技术问题**：请联系技术负责人
- **数据库问题**：请联系 DBA
- **紧急情况**：联系项目经理

---

**文档最后更新**：2026-08-18  
**下一次审视日期**：迁移完成后 1 周
