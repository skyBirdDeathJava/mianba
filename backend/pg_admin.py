#!/usr/bin/env python3
"""PostgreSQL KB 向量数据库管理脚本

用法：
    python pg_admin.py init              # 初始化数据库
    python pg_admin.py drop              # 删除所有表（开发用）
    python pg_admin.py test <user_id>    # 测试检索功能
    python pg_admin.py stats             # 查看数据库统计信息
"""
import sys
import argparse
from datetime import datetime
from pg_database import get_pg_db, init_pg_kb_database, drop_pg_kb_database
from psycopg2.extras import DictCursor


def cmd_init():
    """初始化数据库"""
    print("[*] Initializing PostgreSQL KB database...")
    try:
        init_pg_kb_database()
        print("[✓] Database initialized successfully")
    except Exception as e:
        print(f"[✗] Initialization failed: {e}")
        return 1
    return 0


def cmd_drop():
    """删除所有表（仅开发用）"""
    confirm = input("⚠️  This will delete all KB data. Are you sure? (yes/no): ")
    if confirm.lower() != "yes":
        print("Cancelled.")
        return 0
    try:
        drop_pg_kb_database()
        print("[✓] Database dropped successfully")
    except Exception as e:
        print(f"[✗] Drop failed: {e}")
        return 1
    return 0


def cmd_stats():
    """显示数据库统计信息"""
    try:
        with get_pg_db() as conn:
            cursor = conn.cursor(cursor_factory=DictCursor)

            # 文档统计
            cursor.execute("""
                SELECT
                    COUNT(*) as total_docs,
                    COUNT(DISTINCT user_id) as unique_users,
                    SUM(chunk_count) as total_chunks,
                    COUNT(CASE WHEN status = 'ready' THEN 1 END) as ready_docs,
                    COUNT(CASE WHEN status = 'processing' THEN 1 END) as processing_docs,
                    COUNT(CASE WHEN status = 'failed' THEN 1 END) as failed_docs
                FROM kb_documents
            """)
            stats = cursor.fetchone()

            # 索引大小
            cursor.execute("""
                SELECT
                    pg_size_pretty(pg_total_relation_size('kb_chunks')) as total_size,
                    pg_size_pretty(pg_indexes_size('kb_chunks')) as index_size
            """)
            sizes = cursor.fetchone()

            # 用户数据分布
            cursor.execute("""
                SELECT
                    user_id,
                    COUNT(*) as doc_count,
                    SUM(chunk_count) as chunk_count,
                    COUNT(CASE WHEN status = 'ready' THEN 1 END) as ready_docs
                FROM kb_documents
                GROUP BY user_id
                ORDER BY doc_count DESC
                LIMIT 10
            """)
            user_stats = cursor.fetchall()

        print("\n" + "="*60)
        print("📊 PostgreSQL KB Database Statistics")
        print("="*60)

        print("\n📈 Overall Statistics:")
        print(f"  Total Documents: {stats['total_docs']}")
        print(f"  Unique Users: {stats['unique_users']}")
        print(f"  Total Chunks: {stats['total_chunks']}")
        print(f"  Ready: {stats['ready_docs']} | Processing: {stats['processing_docs']} | Failed: {stats['failed_docs']}")

        print(f"\n💾 Storage:")
        print(f"  Total Size: {sizes['total_size']}")
        print(f"  Index Size: {sizes['index_size']}")

        print(f"\n👥 Top 10 Users:")
        print(f"  {'User ID':<36} {'Docs':<6} {'Chunks':<8} {'Ready':<6}")
        print(f"  {'-'*56}")
        for row in user_stats:
            print(f"  {row['user_id']:<36} {row['doc_count']:<6} {row['chunk_count']:<8} {row['ready_docs']:<6}")

        print("\n" + "="*60)

    except Exception as e:
        print(f"[✗] Failed to get stats: {e}")
        return 1
    return 0


def cmd_test(user_id):
    """测试检索功能"""
    if not user_id:
        print("[✗] user_id required")
        return 1

    try:
        from services.embedding_service import retrieve_relevant_chunks

        # 创建测试数据
        print(f"[*] Testing KB for user: {user_id}")

        with get_pg_db() as conn:
            cursor = conn.cursor(cursor_factory=DictCursor)

            # 检查是否有数据
            cursor.execute("""
                SELECT COUNT(*) as chunk_count FROM kb_chunks WHERE user_id = %s
            """, (user_id,))
            result = cursor.fetchone()
            chunk_count = result['chunk_count']

            if chunk_count == 0:
                print(f"[ℹ️] No chunks found for user {user_id}")
                print("[ℹ️] Please ingest some documents first")
                return 0

            print(f"[ℹ️] Found {chunk_count} chunks for user {user_id}")

            # 获取一个样本 chunk 用来测试
            cursor.execute("""
                SELECT chunk_id, content, embedding FROM kb_chunks
                WHERE user_id = %s AND embedding IS NOT NULL
                LIMIT 1
            """, (user_id,))
            sample = cursor.fetchone()

            if not sample:
                print("[✗] No valid embeddings found")
                return 1

            # 使用样本内容作为查询
            query = sample['content'][:100] + "..."
            print(f"[*] Testing retrieval with query: {query}")

            # 执行检索
            results = retrieve_relevant_chunks(user_id, query, top_k=5)
            print(f"\n✓ Retrieved {len(results)} results:")
            for i, r in enumerate(results, 1):
                print(f"  {i}. score={r['score']:.4f} | content={r['content'][:60]}...")

    except Exception as e:
        print(f"[✗] Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser(description="PostgreSQL KB Vector Database Management")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    subparsers.add_parser("init", help="Initialize database")
    subparsers.add_parser("drop", help="Drop all tables (development only)")
    subparsers.add_parser("stats", help="Show database statistics")

    test_parser = subparsers.add_parser("test", help="Test retrieval functionality")
    test_parser.add_argument("user_id", help="User ID to test")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    if args.command == "init":
        return cmd_init()
    elif args.command == "drop":
        return cmd_drop()
    elif args.command == "stats":
        return cmd_stats()
    elif args.command == "test":
        return cmd_test(args.user_id)
    else:
        print(f"[✗] Unknown command: {args.command}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
