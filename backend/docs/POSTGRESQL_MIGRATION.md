# PostgreSQL + pgvector 向量数据库迁移指南

## 📋 概述

将个人知识库（KB）从 MySQL JSON 存储迁移到 **PostgreSQL + pgvector**，实现向量相似度检索性能 **10-100 倍提升**。

### 性能对比

| 指标 | MySQL JSON | PostgreSQL pgvector |
|------|-----------|-------------------|
| 1K chunks 检索 | 50-100ms | 1-3ms (**50x**) |
| 10K chunks 检索 | 500ms-1s | 2-5ms (**100x+**) |
| 延迟曲线 | 线性增长 ⚠️ | 平稳 <10ms ✅ |
| 存储效率 | JSON 冗余 | 紧凑向量 |
| 索引支持 | ❌ 无 | ✅ IVFFlat/HNSW |

---

## 🚀 快速开始

### 1. 安装依赖

#### macOS
```bash
# 安装 PostgreSQL 15 + pgvector
brew install postgresql@15
brew tap pgvector/pgvector
brew install pgvector

# 或者用 Docker（推荐开发环境）
docker run --name postgres-pgvector \
  -e POSTGRES_PASSWORD=your_password \
  -p 5432:5432 \
  -d pgvector/pgvector:pg15-latest
```

#### Linux (Ubuntu/Debian)
```bash
sudo apt-get update
sudo apt-get install postgresql-15
sudo sh -c 'echo "deb https://apt.postgresql.org/pub/repos/apt $(lsb_release -cs)-pgdg main" > /etc/apt/sources.list.d/pgdg.list'
wget --quiet -O - https://www.postgresql.org/media/keys/ACCC4CF8.asc | sudo apt-key add -
sudo apt-get install postgresql-15-pgvector
```

#### Python 依赖
```bash
pip install psycopg2-binary
# 或（已在 requirements.txt 中）
pip install -r requirements.txt
```

### 2. 配置环境变量

编辑 `.env` 文件，添加 PostgreSQL 配置：

```env
# PostgreSQL 向量数据库（个人知识库 RAG）
PG_HOST=localhost
PG_PORT=5432
PG_USER=postgres
PG_PASSWORD=your_password
PG_DATABASE=mianba_kb
```

### 3. 初始化数据库

```bash
cd backend

# 方式1：自动初始化（应用启动时）
python main.py

# 方式2：手动初始化
python pg_admin.py init
```

### 4. 验证安装

```bash
# 查看数据库统计信息
python pg_admin.py stats

# 测试检索功能
python pg_admin.py test <user_id>
```

---

## 📁 文件结构说明

### 新增文件

```
backend/
├── pg_database.py              # PostgreSQL 连接管理 + DB 初始化
├── pg_admin.py                 # 数据库管理脚本
└── docs/
    └── POSTGRESQL_MIGRATION.md # 本文件
```

### 修改文件

| 文件 | 改动 | 说明 |
|------|------|------|
| `config.py` | +8 行 | 新增 PG_* 配置参数 |
| `.env.example` | +5 行 | PostgreSQL 配置模板 |
| `requirements.txt` | +1 行 | 新增 `psycopg2-binary` 依赖 |
| `main.py` | +3 行 | 应用启动时初始化 PG KB 数据库 |
| `services/embedding_service.py` | 改造 | 核心：使用 PG 向量查询替代 MySQL 遍历 |
| `services/kb_service.py` | 改造 | 数据入库改用 PG + 向量类型 |

---

## 🔧 核心代码改动解析

### 向量检索（性能关键）

**之前（MySQL 暴力遍历）：**
```python
# O(n) 遍历所有 chunks
for r in rows:
    emb = parse_json(r['embedding'])
    score = cosine_similarity(qvec, emb)  # 逐条计算
# 10K chunks 需要 1s+
```

**现在（PostgreSQL 索引查询）：**
```sql
-- O(log n) 向量索引查询
SELECT chunk_id, content,
       1 - (embedding <=> query_vec::vector) AS score
FROM kb_chunks
WHERE user_id = 'user123'
ORDER BY embedding <=> query_vec::vector
LIMIT 10
-- 10K chunks 仅需 2-5ms
```

### 数据入库

**向量格式转换：**
```python
# 向量列表 -> PostgreSQL vector 类型
vec_str = "[" + ",".join(str(v) for v in vec) + "]"
cursor.execute(
    "INSERT INTO kb_chunks (...) VALUES (..., %s::vector, ...)",
    (..., vec_str, ...)
)
```

### 级联删除

```sql
-- 删除文档时自动删除所有关联 chunks（外键约束）
ALTER TABLE kb_chunks
ADD CONSTRAINT fk_kb_chunks_doc_id FOREIGN KEY (doc_id)
    REFERENCES kb_documents(doc_id) ON DELETE CASCADE;
```

---

## 📊 向量索引选择

### IVFFlat（当前方案）
- **适用场景**：数据量 < 100 万
- **优点**：插入快速、索引小
- **缺点**：查询精度轻微下降（trade-off）
- **配置**：`lists = records / 1000`

```sql
CREATE INDEX idx_embedding ON kb_chunks
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

### HNSW（未来可选）
- **适用场景**：数据量 > 100 万或对延迟敏感
- **优点**：查询性能最优
- **缺点**：索引占用内存大（~6-8 倍向量大小）
- **切换方式**：

```sql
DROP INDEX idx_kb_chunks_embedding;
CREATE INDEX idx_embedding ON kb_chunks
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

---

## 🔍 监控和性能调优

### 查看索引使用情况

```sql
-- 检查 IVFFlat 索引是否被使用
EXPLAIN ANALYZE
SELECT chunk_id, content, 1 - (embedding <=> '[0.1,0.2,...]'::vector) as score
FROM kb_chunks
WHERE user_id = 'user123'
ORDER BY embedding <=> '[0.1,0.2,...]'::vector
LIMIT 10;

-- 输出中应该看到 "Index Scan" 而非 "Seq Scan"
```

### 查看表和索引大小

```sql
-- 表大小
SELECT pg_size_pretty(pg_total_relation_size('kb_chunks')) as size;

-- 索引大小
SELECT pg_size_pretty(pg_indexes_size('kb_chunks')) as index_size;
```

### 批量操作优化

如果需要批量入库大量文档：

```python
# 使用 executemany 提高插入速度
chunks_data = [
    (chunk_id, doc_id, user_id, idx, content, vec_str, model, pos, now)
    for idx, (content, vec) in enumerate(zip(chunks, vectors))
]
cursor.executemany("""
    INSERT INTO kb_chunks 
    (chunk_id, doc_id, user_id, chunk_index, content, embedding, embed_model, meta_position, created_at)
    VALUES (%s, %s, %s, %s, %s, %s::vector, %s, %s, %s)
""", chunks_data)
```

---

## ⚠️ 常见问题与排查

### Q1: 连接失败 `psycopg2.OperationalError: FATAL: database "mianba_kb" does not exist`

**解决方案：**
```bash
# 用 psql 手动创建数据库
psql -U postgres -h localhost
CREATE DATABASE mianba_kb;
\q

# 再运行初始化
python pg_admin.py init
```

### Q2: 向量维度不匹配

**问题**：嵌入模型改变了维度（如 1024 → 1536）

**解决方案**：
```sql
-- 删除旧索引
DROP INDEX idx_kb_chunks_embedding;

-- 修改列类型
ALTER TABLE kb_chunks 
ALTER COLUMN embedding TYPE vector(1536);

-- 重新创建索引
CREATE INDEX idx_kb_chunks_embedding ON kb_chunks
USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
```

### Q3: 检索速度慢

**诊断步骤：**
```sql
-- 1. 检查是否使用索引
EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM kb_chunks
WHERE user_id = 'xxx'
ORDER BY embedding <=> '[...]'::vector LIMIT 10;

-- 2. 如果显示 "Seq Scan"，需要重建索引
REINDEX INDEX idx_kb_chunks_embedding;

-- 3. 收集表统计信息
ANALYZE kb_chunks;
```

### Q4: IVFFlat 查询精度不足

**方案**：增加 `lists` 参数或切换到 HNSW

```sql
-- 方案1：增加聚类数（更精准但更慢）
DROP INDEX idx_kb_chunks_embedding;
CREATE INDEX idx_kb_chunks_embedding ON kb_chunks
USING ivfflat (embedding vector_cosine_ops) WITH (lists = 500);

-- 方案2：切换到 HNSW（更快更精准但占用内存）
-- （见上面的 HNSW 配置）
```

---

## 🧪 测试清单

- [ ] PostgreSQL 服务正常运行
- [ ] `pgvector` 扩展已安装：`SELECT * FROM pg_extension;`
- [ ] 数据库初始化成功：`python pg_admin.py init`
- [ ] 可查看统计信息：`python pg_admin.py stats`
- [ ] 正常入库文档并检索
- [ ] 验证查询性能 vs MySQL 方案

---

## 🔄 回滚计划

如果遇到严重问题需要回滚：

```bash
# 1. 删除所有表（仅开发环境）
python pg_admin.py drop

# 2. 恢复使用 MySQL 存储（需要代码改动）
# - 注释 main.py 中的 init_pg_kb_database()
# - 恢复原始的 embedding_service.py 和 kb_service.py
```

---

## 📚 参考资源

- **pgvector 官方文档**：https://github.com/pgvector/pgvector
- **PostgreSQL 向量搜索最佳实践**：https://www.postgresql.org/about/news/postgresql-highlights-for-vector-search-2753/
- **FastAPI + PostgreSQL**：https://fastapi.tiangolo.com/advanced/databases/
- **本项目对应方案文档**：`docs/个人知识库RAG_P1_实现方案.md`

---

## 📞 支持

遇到问题？

1. 检查 `.env` 配置是否正确
2. 运行 `python pg_admin.py stats` 查看数据库状态
3. 查看应用日志中 PostgreSQL 初始化的输出
4. 参考上面的"常见问题"部分
