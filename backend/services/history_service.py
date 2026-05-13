import uuid
from datetime import datetime
from database import get_db
from db_operations import insert, delete, get_all, get_one

def add_browse_history(user_id: str, record_id: str):
    with get_db() as conn:
        # 先删除旧的记录（保证最新时间）
        delete(conn, "browse_history", 
              condition_expr="user_id = %s AND record_id = %s",
              condition_values=[user_id, record_id])
        insert(conn, "browse_history", {
            "history_id": str(uuid.uuid4()),
            "user_id": user_id,
            "record_id": record_id,
            "viewed_at": datetime.now().isoformat()
        })
        return True

def get_browse_history(user_id: str, limit: int = 20):
    with get_db() as conn:
        hist_list = get_all(conn, "browse_history", {"user_id": user_id})
        hist_list.sort(key=lambda x: x["viewed_at"], reverse=True)
        hist_list = hist_list[:limit]
        result = []
        for item in hist_list:
            record = get_one(conn, "interview_records", condition_expr="record_id = %s AND deleted != 1", condition_values=[item["record_id"]])
            if record:
                qa_pairs = record.get("qa_pairs", [])
                qa_count = len(qa_pairs) if isinstance(qa_pairs, list) else 0
                result.append({
                    "history_id": item["history_id"],
                    "record_id": item["record_id"],
                    "viewed_at": item["viewed_at"],
                    "audio_filename": record.get("audio_filename"),
                    "created_at": record.get("created_at"),
                    "qa_count": qa_count
                })
        return result

def clear_browse_history(user_id: str):
    with get_db() as conn:
        delete(conn, "browse_history", {"user_id": user_id})
