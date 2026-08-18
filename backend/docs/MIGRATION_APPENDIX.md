# 附录：MySQL → PostgreSQL 迁移附加材料

## 附录 A：完整 PostgreSQL DDL 脚本

### 说明

本脚本包含所有 26 张表的完整 PostgreSQL DDL 定义。这是从 MySQL database.py 转换而来的。

### 执行方式

```bash
# 方式 1：直接执行
psql -U postgres -h localhost -d mianba -f postgresql_full_schema.sql

# 方式 2：分段执行
psql -U postgres -h localhost -d mianba
\i postgresql_full_schema.sql
```

### DDL 脚本

```sql
-- 启用 pgvector 扩展
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. 用户表
CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    username VARCHAR(255),
    password_hash VARCHAR(255),
    nickname VARCHAR(255),
    avatar TEXT,
    phone VARCHAR(512),
    phone_hash VARCHAR(64),
    email VARCHAR(255),
    membership_type VARCHAR(50) DEFAULT 'free',
    membership_expire_at TIMESTAMP,
    usage_audio_seconds INT DEFAULT 0,
    usage_count INT DEFAULT 0,
    invite_code VARCHAR(20),
    invited_by VARCHAR(255),
    invite_count INT DEFAULT 0,
    invite_bonus INT DEFAULT 0,
    cocoa_beans INT DEFAULT 0,
    mianbeans INT DEFAULT 0,
    last_sign_date DATE,
    consecutive_days INT DEFAULT 0,
    pdf_quota INT DEFAULT 0,
    copy_quota INT DEFAULT 0,
    mock_quota INT DEFAULT 0,
    nickname_colors VARCHAR(50) DEFAULT NULL,
    last_login_at TIMESTAMP,
    login_count INT DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_users_user_id ON users(user_id);
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_phone ON users(phone);
CREATE INDEX idx_users_phone_hash ON users(phone_hash);
CREATE INDEX idx_users_invite_code ON users(invite_code);

-- 2. 用户签到日期表
CREATE TABLE IF NOT EXISTS user_signed_days (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    sign_date DATE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, sign_date)
);
CREATE INDEX idx_user_signed_days_user_id ON user_signed_days(user_id);

-- 3. 商品表
CREATE TABLE IF NOT EXISTS products (
    id BIGSERIAL PRIMARY KEY,
    product_id VARCHAR(100) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    type VARCHAR(50) NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    times INT,
    max_duration INT,
    expire_days INT,
    review_times INT,
    mock_times INT,
    plan_id VARCHAR(100),
    level VARCHAR(50) DEFAULT 'basic',
    priority SMALLINT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_products_product_id ON products(product_id);
CREATE INDEX idx_products_type ON products(type);

-- 4. 会员套餐表
CREATE TABLE IF NOT EXISTS membership_plans (
    id BIGSERIAL PRIMARY KEY,
    plan_id VARCHAR(100) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    duration_days INT,
    review_weekly INT,
    mock_weekly INT,
    max_duration INT,
    level VARCHAR(50) DEFAULT 'basic',
    priority SMALLINT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_membership_plans_plan_id ON membership_plans(plan_id);

-- 5. 用户配额汇总表
CREATE TABLE IF NOT EXISTS user_quotas (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    review_quota INT DEFAULT 0,
    mock_quota INT DEFAULT 0,
    review_premium INT DEFAULT 0,
    review_basic INT DEFAULT 0,
    mock_premium INT DEFAULT 0,
    mock_basic INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_user_quotas_user_id ON user_quotas(user_id);

-- 6. 用户会员关系表
CREATE TABLE IF NOT EXISTS user_membership (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    plan_id VARCHAR(100),
    expire_at TIMESTAMP,
    started_at TIMESTAMP,
    review_used INT DEFAULT 0,
    mock_used INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_user_membership_user_id ON user_membership(user_id);
CREATE INDEX idx_user_membership_plan_id ON user_membership(plan_id);

-- 7. 用户配额明细记录表
CREATE TABLE IF NOT EXISTS user_quota_items (
    id BIGSERIAL PRIMARY KEY,
    uuid VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    quota_type VARCHAR(50) NOT NULL,
    source VARCHAR(50),
    remaining INT NOT NULL,
    expires_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL,
    order_id VARCHAR(255),
    max_duration INT,
    level VARCHAR(50),
    can_export BOOLEAN DEFAULT FALSE,
    no_watermark BOOLEAN DEFAULT FALSE,
    copy_allowed BOOLEAN DEFAULT FALSE,
    priority BOOLEAN DEFAULT FALSE,
    history_keep_months INT,
    product_id VARCHAR(100),
    updated_at TIMESTAMP
);
CREATE INDEX idx_user_quota_items_uuid ON user_quota_items(uuid);
CREATE INDEX idx_user_quota_items_user_id ON user_quota_items(user_id);
CREATE INDEX idx_user_quota_items_quota_type ON user_quota_items(quota_type);
CREATE INDEX idx_user_quota_items_expires_at ON user_quota_items(expires_at);

-- 8. 订单表
CREATE TABLE IF NOT EXISTS orders (
    id BIGSERIAL PRIMARY KEY,
    order_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    product_id VARCHAR(100),
    product_type VARCHAR(50),
    product_name VARCHAR(255),
    quantity INT DEFAULT 1,
    amount DECIMAL(10, 2) NOT NULL,
    status VARCHAR(50) DEFAULT 'pending',
    payment_type VARCHAR(50),
    payment_method VARCHAR(50),
    transaction_id VARCHAR(255),
    client_ip VARCHAR(50),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    paid_at TIMESTAMP
);
CREATE INDEX idx_orders_order_id ON orders(order_id);
CREATE INDEX idx_orders_user_id ON orders(user_id);
CREATE INDEX idx_orders_status ON orders(status);

-- 9. 面试复盘记录表
CREATE TABLE IF NOT EXISTS interview_records (
    id BIGSERIAL PRIMARY KEY,
    record_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    audio_filename VARCHAR(255),
    audio_duration INT,
    tos_url TEXT,
    asr_task_id VARCHAR(255),
    raw_text TEXT,
    full_text TEXT,
    speaker_roles JSONB,
    qa_pairs JSONB,
    analysis_result JSONB,
    summary JSONB,
    can_export SMALLINT DEFAULT 0,
    can_copy SMALLINT DEFAULT 0,
    status VARCHAR(50) DEFAULT 'pending',
    benefit_type VARCHAR(50) DEFAULT 'basic',
    deleted SMALLINT DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_interview_records_record_id ON interview_records(record_id);
CREATE INDEX idx_interview_records_user_id ON interview_records(user_id);
CREATE INDEX idx_interview_records_status ON interview_records(status);
CREATE INDEX idx_interview_records_created_at ON interview_records(created_at);

-- 10. 待退款追踪表
CREATE TABLE IF NOT EXISTS pending_ops (
    id BIGSERIAL PRIMARY KEY,
    op_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    op_type VARCHAR(50) NOT NULL DEFAULT 'review',
    level VARCHAR(50) DEFAULT 'basic',
    duration_min INT DEFAULT NULL,
    status VARCHAR(50) DEFAULT 'pending',
    created_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_pending_ops_op_id ON pending_ops(op_id);
CREATE INDEX idx_pending_ops_user_id ON pending_ops(user_id);
CREATE INDEX idx_pending_ops_status ON pending_ops(status);
CREATE INDEX idx_pending_ops_created_at ON pending_ops(created_at);

-- 11. 用户背景表
CREATE TABLE IF NOT EXISTS user_backgrounds (
    id BIGSERIAL PRIMARY KEY,
    background_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    doc_type VARCHAR(50),
    original_filename VARCHAR(255),
    file_type VARCHAR(50),
    tos_url TEXT,
    extracted_text TEXT,
    text_length INT,
    is_active BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_user_backgrounds_background_id ON user_backgrounds(background_id);
CREATE INDEX idx_user_backgrounds_user_id ON user_backgrounds(user_id);

-- 12. 使用日志表
CREATE TABLE IF NOT EXISTS usage_logs (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    action VARCHAR(255),
    details JSONB,
    created_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_usage_logs_user_id ON usage_logs(user_id);
CREATE INDEX idx_usage_logs_action ON usage_logs(action);
CREATE INDEX idx_usage_logs_created_at ON usage_logs(created_at);

-- 13. 分析任务表
CREATE TABLE IF NOT EXISTS analysis_tasks (
    id BIGSERIAL PRIMARY KEY,
    task_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    type VARCHAR(50),
    status VARCHAR(50) DEFAULT 'pending',
    input_data JSONB,
    result JSONB,
    error_message TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_analysis_tasks_task_id ON analysis_tasks(task_id);
CREATE INDEX idx_analysis_tasks_user_id ON analysis_tasks(user_id);
CREATE INDEX idx_analysis_tasks_status ON analysis_tasks(status);

-- 14. 收藏表
CREATE TABLE IF NOT EXISTS favorites (
    id BIGSERIAL PRIMARY KEY,
    favorite_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    record_id VARCHAR(255),
    qa_index INT DEFAULT -1,
    created_at TIMESTAMP NOT NULL,
    UNIQUE (user_id, record_id, qa_index)
);
CREATE INDEX idx_favorites_user_id ON favorites(user_id);
CREATE INDEX idx_favorites_record_id ON favorites(record_id);

-- 15. 浏览历史表
CREATE TABLE IF NOT EXISTS browse_history (
    id BIGSERIAL PRIMARY KEY,
    history_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    record_id VARCHAR(255),
    viewed_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_browse_history_history_id ON browse_history(history_id);
CREATE INDEX idx_browse_history_user_id ON browse_history(user_id);
CREATE INDEX idx_browse_history_record_id ON browse_history(record_id);

-- 16. 模拟面试会话表
CREATE TABLE IF NOT EXISTS mock_sessions (
    id BIGSERIAL PRIMARY KEY,
    session_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    record_id VARCHAR(255),
    title VARCHAR(255),
    questions JSONB,
    optimized_answers JSONB,
    status VARCHAR(50) DEFAULT 'pending',
    current_index INT DEFAULT 0,
    total_score INT DEFAULT 0,
    position VARCHAR(255),
    level VARCHAR(50),
    config JSONB,
    video_url TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP,
    ended_at TIMESTAMP,
    completed_at TIMESTAMP
);
CREATE INDEX idx_mock_sessions_session_id ON mock_sessions(session_id);
CREATE INDEX idx_mock_sessions_user_id ON mock_sessions(user_id);
CREATE INDEX idx_mock_sessions_status ON mock_sessions(status);
CREATE INDEX idx_mock_sessions_record_id ON mock_sessions(record_id);

-- 17. 模拟面试问答记录表
CREATE TABLE IF NOT EXISTS mock_responses (
    id BIGSERIAL PRIMARY KEY,
    response_id VARCHAR(255) NOT NULL UNIQUE,
    session_id VARCHAR(255) NOT NULL,
    question_index INT NOT NULL,
    user_answer TEXT,
    ai_score INT,
    ai_feedback TEXT,
    optimized_reference TEXT,
    created_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_mock_responses_response_id ON mock_responses(response_id);
CREATE INDEX idx_mock_responses_session_id ON mock_responses(session_id);
CREATE INDEX idx_mock_responses_question_index ON mock_responses(question_index);

-- 18. 模拟面试报告表
CREATE TABLE IF NOT EXISTS mock_interview_reports (
    id BIGSERIAL PRIMARY KEY,
    report_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    record_id VARCHAR(255),
    title VARCHAR(255),
    audio_filename VARCHAR(255),
    qa_pairs JSONB,
    total_score INT,
    max_score INT,
    status VARCHAR(50) DEFAULT 'pending',
    audio_urls JSONB,
    video_url TEXT,
    deleted SMALLINT DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_mock_interview_reports_report_id ON mock_interview_reports(report_id);
CREATE INDEX idx_mock_interview_reports_user_id ON mock_interview_reports(user_id);
CREATE INDEX idx_mock_interview_reports_record_id ON mock_interview_reports(record_id);
CREATE INDEX idx_mock_interview_reports_status ON mock_interview_reports(status);

-- 19. 用户反馈表
CREATE TABLE IF NOT EXISTS user_feedbacks (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    type VARCHAR(50),
    content TEXT NOT NULL,
    contact VARCHAR(255),
    reply TEXT,
    created_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_user_feedbacks_user_id ON user_feedbacks(user_id);
CREATE INDEX idx_user_feedbacks_created_at ON user_feedbacks(created_at);

-- 20. 公开反馈表
CREATE TABLE IF NOT EXISTS public_feedbacks (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(255),
    name VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_public_feedbacks_user_id ON public_feedbacks(user_id);
CREATE INDEX idx_public_feedbacks_created_at ON public_feedbacks(created_at);

-- 21. 反馈表
CREATE TABLE IF NOT EXISTS feedbacks (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    avatar VARCHAR(255),
    field VARCHAR(50),
    content TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    admin_reply TEXT,
    admin_reply_at TIMESTAMP,
    likes INT DEFAULT 0
);
CREATE INDEX idx_feedbacks_user_id ON feedbacks(user_id);
CREATE INDEX idx_feedbacks_created_at ON feedbacks(created_at);

-- 22. 问卷提交表
CREATE TABLE IF NOT EXISTS quiz_submissions (
    id BIGSERIAL PRIMARY KEY,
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
    submitted_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_quiz_submissions_user_id ON quiz_submissions(user_id);

-- 23. 简历评估历史记录表
CREATE TABLE IF NOT EXISTS resume_evaluation_records (
    id BIGSERIAL PRIMARY KEY,
    record_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255),
    position_type VARCHAR(50) DEFAULT '技术开发',
    total_score INT DEFAULT 0,
    summary TEXT,
    result_json TEXT NOT NULL,
    deleted SMALLINT DEFAULT 0,
    created_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_resume_evaluation_records_record_id ON resume_evaluation_records(record_id);
CREATE INDEX idx_resume_evaluation_records_user_id ON resume_evaluation_records(user_id);
CREATE INDEX idx_resume_evaluation_records_created_at ON resume_evaluation_records(created_at);

-- 24. 站点配置表
CREATE TABLE IF NOT EXISTS site_config (
    config_key VARCHAR(100) PRIMARY KEY,
    config_value VARCHAR(255) NOT NULL
);

-- 25. 个人知识库文档表
CREATE TABLE IF NOT EXISTS kb_documents (
    id BIGSERIAL PRIMARY KEY,
    doc_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    source_type VARCHAR(50) NOT NULL,
    source_ref VARCHAR(255),
    title VARCHAR(255),
    company VARCHAR(255),
    position VARCHAR(255),
    original_filename VARCHAR(255),
    file_type VARCHAR(50),
    tos_url TEXT,
    text_length INT DEFAULT 0,
    chunk_count INT DEFAULT 0,
    status VARCHAR(50) DEFAULT 'processing',
    error_message TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_kb_documents_doc_id ON kb_documents(doc_id);
CREATE INDEX idx_kb_documents_user_id ON kb_documents(user_id);
CREATE INDEX idx_kb_documents_source_ref ON kb_documents(source_ref);
CREATE INDEX idx_kb_documents_status ON kb_documents(status);

-- 26. 知识库文本块表（向量数据）
CREATE TABLE IF NOT EXISTS kb_chunks (
    id BIGSERIAL PRIMARY KEY,
    chunk_id VARCHAR(255) NOT NULL UNIQUE,
    doc_id VARCHAR(255) NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    chunk_index INT NOT NULL,
    content TEXT NOT NULL,
    embedding vector(1024),
    embed_model VARCHAR(100),
    meta_position VARCHAR(255),
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT fk_kb_chunks_doc_id FOREIGN KEY (doc_id) REFERENCES kb_documents(doc_id) ON DELETE CASCADE
);
CREATE INDEX idx_kb_chunks_chunk_id ON kb_chunks(chunk_id);
CREATE INDEX idx_kb_chunks_doc_id ON kb_chunks(doc_id);
CREATE INDEX idx_kb_chunks_user_id ON kb_chunks(user_id);
CREATE INDEX idx_kb_chunks_embedding ON kb_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- 创建一些关键的复合索引以优化性能
CREATE INDEX idx_interview_records_user_status ON interview_records(user_id, status);
CREATE INDEX idx_mock_sessions_user_status ON mock_sessions(user_id, status);
CREATE INDEX idx_orders_user_status ON orders(user_id, status);
CREATE INDEX idx_user_quota_items_user_type ON user_quota_items(user_id, quota_type);
```

---

## 附录 B：PostgreSQL database.py

```python
"""
PostgreSQL 数据库管理层
替代原来的 MySQL database.py
使用 psycopg2 + ConnectionPool
"""

import os
import logging
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# PostgreSQL 配置
PG_CONFIG = {
    "host": os.getenv("PG_HOST", "localhost"),
    "port": int(os.getenv("PG_PORT", 5432)),
    "user": os.getenv("PG_USER", "postgres"),
    "password": os.getenv("PG_PASSWORD", ""),
    "database": os.getenv("PG_DATABASE", "mianba"),
}

# 全局连接池
_pool = None


def get_pg_pool():
    """获取或创建 PostgreSQL 连接池"""
    global _pool
    if _pool is None:
        try:
            _pool = SimpleConnectionPool(
                minconn=1,
                maxconn=20,
                **PG_CONFIG
            )
            logger.info("PostgreSQL 连接池创建成功")
        except psycopg2.Error as e:
            logger.error(f"创建 PostgreSQL 连接池失败: {e}")
            raise
    return _pool


@contextmanager
def get_db():
    """获取数据库连接的上下文管理器"""
    pool = get_pg_pool()
    conn = pool.getconn()
    try:
        yield conn
    except Exception as e:
        logger.error(f"数据库错误: {e}")
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)


def close_db_pool():
    """关闭连接池（应用退出时调用）"""
    global _pool
    if _pool is not None:
        _pool.closeall()
        _pool = None
        logger.info("PostgreSQL 连接池已关闭")


def init_db():
    """初始化数据库：创建所有必要的表"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        try:
            # 启用 pgvector 扩展
            cursor.execute("CREATE EXTENSION IF NOT EXISTS vector")
            
            # 读取并执行 DDL 脚本
            ddl_path = os.path.join(os.path.dirname(__file__), 'ddl_scripts', 'postgresql_full_schema.sql')
            with open(ddl_path, 'r') as f:
                ddl_script = f.read()
            
            # 分割并执行各个 SQL 语句
            for statement in ddl_script.split(';'):
                statement = statement.strip()
                if statement:
                    cursor.execute(statement)
            
            conn.commit()
            logger.info("[OK] PostgreSQL 数据库初始化完成")
            
        except psycopg2.Error as e:
            logger.error(f"初始化数据库失败: {e}")
            conn.rollback()
            raise


class Query:
    """兼容 TinyDB Query 的简单查询构造器（与原 MySQL 版本兼容）"""
    
    def __init__(self):
        self.conditions = []
    
    def __getattr__(self, name):
        return QueryCondition(self, name)


class QueryCondition:
    """查询条件构造器"""
    
    def __init__(self, query, field):
        self.query = query
        self.field = field
    
    def __eq__(self, value):
        return {"type": "eq", "field": self.field, "value": value}
    
    def __ne__(self, value):
        return {"type": "ne", "field": self.field, "value": value}
    
    def __gt__(self, value):
        return {"type": "gt", "field": self.field, "value": value}
    
    def __ge__(self, value):
        return {"type": "ge", "field": self.field, "value": value}
    
    def __lt__(self, value):
        return {"type": "lt", "field": self.field, "value": value}
    
    def __le__(self, value):
        return {"type": "le", "field": self.field, "value": value}
    
    def exists(self):
        return {"type": "exists", "field": self.field}


# 兼容 TinyDB Query 别名
Query = Query


if __name__ == "__main__":
    # 本地测试
    try:
        init_db()
        logger.info("✅ 数据库初始化成功")
    except Exception as e:
        logger.error(f"❌ 数据库初始化失败: {e}")
```

---

## 附录 C：数据迁移脚本详细版本

见单独的脚本文件：
- `tools/migrate_data_full.py` - 完整迁移脚本
- `tools/validate_data_full.py` - 数据验证脚本
- `tools/performance_baseline.py` - 性能基准测试

---

## 附录 D：关键 SQL 查询

### 验证查询

```sql
-- 查看所有表及其行数
SELECT 
    table_name,
    (SELECT COUNT(*) FROM information_schema.tables 
     WHERE table_schema = 'public') as table_count
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;

-- 检查表大小
SELECT 
    schemaname,
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
FROM pg_tables
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;

-- 检查 JSON/JSONB 字段
SELECT 
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE data_type = 'jsonb'
ORDER BY table_name;

-- 检查索引
SELECT 
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
ORDER BY tablename, indexname;

-- 检查约束
SELECT 
    constraint_name,
    table_name,
    constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'public'
ORDER BY table_name;
```

### 性能查询

```sql
-- 慢查询日志
SELECT 
    query,
    calls,
    mean_time,
    total_time
FROM pg_stat_statements
ORDER BY total_time DESC
LIMIT 10;

-- 表扫描统计
SELECT 
    schemaname,
    tablename,
    seq_scan,
    seq_tup_read,
    idx_scan,
    idx_tup_fetch
FROM pg_stat_user_tables
ORDER BY seq_scan DESC;

-- 缓存命中率
SELECT 
    sum(heap_blks_read) / (sum(heap_blks_hit) + sum(heap_blks_read)) as cache_hit_ratio
FROM pg_statio_user_tables;
```

---

## 附录 E：故障排查

### 常见问题

#### 问题 1：ConnectionPool 连接耗尽

```
错误：pool.getconn() 超时
原因：连接未正确归还
```

**解决**：
```python
# 确保使用 context manager
with get_db() as conn:
    # do something
# 连接自动归还
```

#### 问题 2：JSON 转换错误

```
错误：psycopg2.errors.InvalidTextRepresentation
原因：JSON 格式不正确
```

**解决**：
```python
# 验证 JSON 格式
import json
json.loads(json_string)  # 如果失败，说明格式错误
```

#### 问题 3：向量维度不匹配

```
错误：vector dimension 1024 does not match table definition 1024
原因：嵌入模型维度改变
```

**解决**：
```sql
-- 修改列类型
ALTER TABLE kb_chunks ALTER COLUMN embedding TYPE vector(1536);

-- 重建索引
DROP INDEX idx_kb_chunks_embedding;
CREATE INDEX idx_kb_chunks_embedding ON kb_chunks 
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
```

---

## 附录 F：性能优化建议

### 索引优化

```sql
-- 为高频查询添加复合索引
CREATE INDEX idx_user_status_created 
ON users(created_at) 
WHERE status != 'deleted';

-- JSONB 查询优化
CREATE INDEX idx_qa_pairs_gin 
ON interview_records 
USING GIN (qa_pairs);

-- 部分索引（仅索引活跃数据）
CREATE INDEX idx_active_orders 
ON orders(user_id, created_at) 
WHERE status IN ('pending', 'processing');
```

### 查询优化

```sql
-- 使用 EXPLAIN ANALYZE 分析查询计划
EXPLAIN ANALYZE
SELECT * FROM users 
WHERE user_id = 'xxx' 
AND created_at > NOW() - INTERVAL '30 days';

-- 添加统计信息
ANALYZE users;

-- 设置合适的成本参数
ALTER SYSTEM SET effective_cache_size = '8GB';
ALTER SYSTEM SET work_mem = '64MB';
ALTER SYSTEM SET maintenance_work_mem = '1GB';
SELECT pg_reload_conf();
```

---

## 附录 G：参考资源

### 官方文档
- PostgreSQL 14+：https://www.postgresql.org/docs/
- psycopg2：https://www.psycopg.org/
- pgvector：https://github.com/pgvector/pgvector

### 最佳实践
- PostgreSQL 性能优化：https://wiki.postgresql.org/wiki/Performance_Optimization
- JSON 处理：https://www.postgresql.org/docs/current/datatype-json.html
- 索引：https://www.postgresql.org/docs/current/sql-createindex.html

---

**附录完成时间**：2026-08-18
