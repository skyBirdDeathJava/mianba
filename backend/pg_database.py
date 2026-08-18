"""PostgreSQL + pgvector 初始化和连接管理（个人知识库 RAG）"""
import os
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool
from dotenv import load_dotenv

load_dotenv()

# PostgreSQL 配置
PG_CONFIG = {
    "host": os.getenv("PG_HOST", "localhost"),
    "port": int(os.getenv("PG_PORT", 5432)),
    "user": os.getenv("PG_USER", "postgres"),
    "password": os.getenv("PG_PASSWORD", ""),
    "database": os.getenv("PG_DATABASE", "mianba_kb"),
}

# 全局连接池（单例）
_pool = None


def get_pg_pool():
    """获取或创建连接池"""
    global _pool
    if _pool is None:
        _pool = SimpleConnectionPool(
            minconn=1,
            maxconn=20,
            **PG_CONFIG
        )
    return _pool


@contextmanager
def get_pg_db():
    """获取 PostgreSQL 连接的上下文管理器"""
    pool = get_pg_pool()
    conn = pool.getconn()
    try:
        yield conn
    finally:
        pool.putconn(conn)


def init_pg_kb_database():
    """初始化 PostgreSQL 向量数据库：创建必要的表和索引"""
    with get_pg_db() as conn:
        cursor = conn.cursor()

        # 1. 启用 pgvector 扩展
        cursor.execute("CREATE EXTENSION IF NOT EXISTS vector")
        print("[OK] pgvector extension enabled")

        # 2. 知识库文档表（元数据）
        cursor.execute("""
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
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_kb_documents_user_id
            ON kb_documents(user_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_kb_documents_doc_id
            ON kb_documents(doc_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_kb_documents_status
            ON kb_documents(status)
        """)
        print("[OK] kb_documents table created")

        # 3. 知识库文本块表（向量存储）
        cursor.execute("""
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
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_kb_chunks_doc_id FOREIGN KEY (doc_id)
                    REFERENCES kb_documents(doc_id) ON DELETE CASCADE
            )
        """)
        print("[OK] kb_chunks table created")

        # 4. 创建向量索引（使用 HNSW，超高性能层级可导航小世界图）
        # HNSW 参数说明：
        #   - vector_cosine_ops: 使用余弦相似度
        #   - m=16: 每个节点的连接数（越大越精确，但更耗内存）
        #   - ef_construction=64: 构建时搜索范围（越大越精确但构建越慢）
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_kb_chunks_embedding
            ON kb_chunks USING hnsw (embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64)
        """)
        print("[OK] vector index (HNSW) created on kb_chunks.embedding")

        # 5. 其他性能索引
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_kb_chunks_user_id
            ON kb_chunks(user_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_kb_chunks_doc_id
            ON kb_chunks(doc_id)
        """)
        print("[OK] Performance indexes created")

        conn.commit()
        print("[OK] PostgreSQL KB database initialized successfully")


def drop_pg_kb_database():
    """清理 PostgreSQL KB 数据库（仅用于开发/测试）"""
    with get_pg_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DROP TABLE IF EXISTS kb_chunks")
        cursor.execute("DROP TABLE IF EXISTS kb_documents")
        cursor.execute("DROP EXTENSION IF EXISTS vector")
        conn.commit()
    print("[OK] PostgreSQL KB database dropped")


if __name__ == "__main__":
    # 本地测试：python pg_database.py
    try:
        init_pg_kb_database()
    except Exception as e:
        print(f"[ERROR] {e}")
