import uuid
from datetime import datetime
from database import get_db
from db_operations import insert, delete, get_one, get_all

def add_favorite(user_id: str, record_id: str, qa_index: int = -1):
    with get_db() as conn:
        existing = get_one(conn, "favorites", 
                          condition_expr="user_id = %s AND record_id = %s AND qa_index = %s",
                          condition_values=[user_id, record_id, qa_index])
        if existing:
            return False
        insert(conn, "favorites", {
            "favorite_id": str(uuid.uuid4()),
            "user_id": user_id,
            "record_id": record_id,
            "qa_index": qa_index,
            "created_at": datetime.now()
        })
        return True

def remove_favorite(user_id: str, record_id: str, qa_index: int = -1):
    with get_db() as conn:
        delete(conn, "favorites", 
              condition_expr="user_id = %s AND record_id = %s AND qa_index = %s",
              condition_values=[user_id, record_id, qa_index])

def get_favorites(user_id: str):
    with get_db() as conn:
        favs = get_all(conn, "favorites", {"user_id": user_id})
        favs.sort(key=lambda x: x["created_at"], reverse=True)
        result = []
        for fav in favs:
            record = get_one(conn, "interview_records", condition_expr="record_id = %s AND deleted != 1", condition_values=[fav["record_id"]])
            if record:
                item = {
                    "favorite_id": fav["favorite_id"],
                    "record_id": fav["record_id"],
                    "qa_index": fav["qa_index"],
                    "created_at": fav["created_at"],
                    "audio_filename": record.get("audio_filename"),
                }
                if fav["qa_index"] >= 0:
                    # 获取问题文本
                    qa_pairs = record.get("qa_pairs")
                    if isinstance(qa_pairs, str):
                        import json
                        try:
                            qa_pairs = json.loads(qa_pairs)
                        except:
                            qa_pairs = []
                    if 0 <= fav["qa_index"] < len(qa_pairs):
                        item["question_text"] = qa_pairs[fav["qa_index"]].get("question", {}).get("text", "")
                result.append(item)
        return result

def check_favorite(user_id: str, record_id: str, qa_index: int = -1):
    with get_db() as conn:
        return get_one(conn, "favorites", 
                     condition_expr="user_id = %s AND record_id = %s AND qa_index = %s",
                     condition_values=[user_id, record_id, qa_index]) is not None
