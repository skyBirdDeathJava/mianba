"""个人知识库：入库 / 列表 / 删除 / 检索上下文 / 报告回灌
遵循方案 docs/个人知识库RAG_P1_实现方案.md §6.2 / §6.4

使用 PostgreSQL + pgvector 替代 MySQL JSON 方案
"""
import json
import uuid
from datetime import datetime

from pg_database import get_pg_db
from db_operations import insert, update, get_one, get_all
from services.background_service import extract_text_from_resume
from services.embedding_service import embed_texts, chunk_text, retrieve_relevant_chunks


def _embed_model_name():
    from config import EMBEDDING_PROVIDER, EMBEDDING_MODEL
    return f"{EMBEDDING_PROVIDER}:{EMBEDDING_MODEL}"


def qa_pairs_to_text(qa_pairs):
    """把报告 qa_pairs 序列化为可检索文本（问题+原回答+参考回答）"""
    if isinstance(qa_pairs, str):
        try:
            qa_pairs = json.loads(qa_pairs)
        except Exception:
            return qa_pairs
    parts = []
    for i, qa in enumerate(qa_pairs, 1):
        q = qa.get("question", {})
        q = q.get("text", "") if isinstance(q, dict) else str(q)
        a = qa.get("answer", {})
        a = a.get("text", "") if isinstance(a, dict) else str(a)
        opt = qa.get("optimized_answer", "") or ""
        parts.append(f"问题{i}：{q}\n回答：{a}\n参考回答：{opt}")
    return "\n\n".join(parts)


def ingest_document(user_id, source_type, source_ref="", title="", text=None,
                    file_path=None, file_ext=None, company=None, position=None,
                    tos_url="", original_filename=""):
    """入库：文本优先（报告回灌），否则从 file_path 抽取（复用 extract_text_from_resume）
    流程：插 kb_documents(processing) → 分块 → 批量嵌入 → 插 kb_chunks（PostgreSQL）→ 置 ready

    异常处理：置 failed 后抛出
    """
    doc_id = str(uuid.uuid4())
    now = datetime.now()

    # 1. 在 PostgreSQL 中插入文档记录（元数据）
    with get_pg_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO kb_documents
            (doc_id, user_id, source_type, source_ref, title, company, position,
             original_filename, file_type, tos_url, text_length, chunk_count, status, error_message, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            doc_id, user_id, source_type, source_ref,
            title or original_filename or "未命名", company, position,
            original_filename, file_ext or "", tos_url,
            0, 0, "processing", None, now, now
        ))
        conn.commit()

    try:
        # 2. 提取文本
        if text is None:
            if not file_path:
                raise ValueError("需要 text 或 file_path")
            text = extract_text_from_resume(file_path, file_ext)
        if not text or not text.strip():
            raise ValueError("未提取到文本")

        # 3. 分块
        chunks = chunk_text(text)
        if not chunks:
            raise ValueError("分块为空")

        # 4. 批量嵌入（调用 OpenAI API）
        vectors = embed_texts(chunks)
        if len(vectors) != len(chunks):
            raise ValueError(f"嵌入数量不匹配 {len(vectors)}/{len(chunks)}")

        emb_model = _embed_model_name()
        now2 = datetime.now()

        # 5. 批量插入 chunks 到 PostgreSQL（向量原生支持）
        with get_pg_db() as conn:
            cursor = conn.cursor()
            for idx, (ch, vec) in enumerate(zip(chunks, vectors)):
                # 向量格式：PostgreSQL 的 vector 类型自动支持 float array
                vec_str = "[" + ",".join(str(v) for v in vec) + "]"
                cursor.execute("""
                    INSERT INTO kb_chunks
                    (chunk_id, doc_id, user_id, chunk_index, content, embedding, embed_model, meta_position, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s::vector, %s, %s, %s)
                """, (
                    str(uuid.uuid4()), doc_id, user_id, idx,
                    ch, vec_str, emb_model, position, now2
                ))

            # 6. 更新文档状态为 ready
            cursor.execute("""
                UPDATE kb_documents
                SET status = %s, text_length = %s, chunk_count = %s, updated_at = %s
                WHERE doc_id = %s
            """, (
                "ready", len(text), len(chunks), datetime.now(), doc_id
            ))
            conn.commit()

        return doc_id

    except Exception as e:
        # 错误处理：标记文档为 failed
        error_msg = str(e)[:500]
        with get_pg_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE kb_documents
                SET status = %s, error_message = %s, updated_at = %s
                WHERE doc_id = %s
            """, ("failed", error_msg, datetime.now(), doc_id))
            conn.commit()
        raise


def ingest_mock_report(user_id, report_id, title, qa_pairs, position=None):
    """模拟面试报告回灌：source_type=mock_report，source_ref=report_id
    幂等：同一 report_id 已回灌过则直接返回，避免重复素材"""
    with get_pg_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT doc_id FROM kb_documents
            WHERE user_id = %s AND source_type = %s AND source_ref = %s
            LIMIT 1
        """, (user_id, "mock_report", report_id))
        result = cursor.fetchone()
        if result:
            return result[0]

    text = qa_pairs_to_text(qa_pairs)
    if not text or not text.strip():
        return None
    return ingest_document(user_id, "mock_report", source_ref=report_id,
                           title=title or "模拟面试报告", text=text, position=position)


def list_documents(user_id):
    """列出用户的所有知识库文档（元数据）"""
    with get_pg_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT doc_id, source_type, title, company, position, chunk_count, status, created_at
            FROM kb_documents
            WHERE user_id = %s
            ORDER BY created_at DESC
        """, (user_id,))
        rows = cursor.fetchall()

    return [{
        "doc_id": r[0],
        "source_type": r[1],
        "title": r[2],
        "company": r[3],
        "position": r[4],
        "chunk_count": r[5],
        "status": r[6],
        "created_at": r[7],
    } for r in rows]


def delete_document(user_id, doc_id):
    """删除文档及全部 chunks；越权/不存在返回 False

    外键约束 (FOREIGN KEY ... ON DELETE CASCADE) 会自动删除关联 chunks
    """
    with get_pg_db() as conn:
        cursor = conn.cursor()
        # 先验证权限
        cursor.execute("""
            SELECT doc_id FROM kb_documents
            WHERE doc_id = %s AND user_id = %s
            LIMIT 1
        """, (doc_id, user_id))
        if not cursor.fetchone():
            return False

        # 删除（CASCADE 会自动删除 chunks）
        cursor.execute("""
            DELETE FROM kb_documents
            WHERE doc_id = %s AND user_id = %s
        """, (doc_id, user_id))
        conn.commit()

    return True


def get_kb_context(user_id, query, top_k=6, max_chars=4000, position=None):
    """检索 top_k 块拼接为上下文；库空返回 ''（优雅降级，供 P2 出题走通用模式）"""
    results = retrieve_relevant_chunks(user_id, query, top_k=top_k, position=position)
    if not results:
        return ""
    context = "\n\n---\n\n".join(r["content"] for r in results)
    if len(context) > max_chars:
        context = context[:max_chars]
    return context
