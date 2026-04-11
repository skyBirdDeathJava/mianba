import uuid
from datetime import datetime
from tinydb import Query
from database import get_db

def add_browse_history(user_id: str, record_id: str):
    with get_db() as db:
        history = db.table("browse_history")
        History = Query()
        # 先删除旧的记录（保证最新时间）
        history.remove((History.user_id == user_id) & (History.record_id == record_id))
        history.insert({
            "history_id": str(uuid.uuid4()),
            "user_id": user_id,
            "record_id": record_id,
            "viewed_at": datetime.now().isoformat()
        })
        return True

def get_browse_history(user_id: str, limit: int = 20):
    with get_db() as db:
        history = db.table("browse_history")
        records = db.table("interview_records")
        History = Query()
        Record = Query()
        hist_list = history.search(History.user_id == user_id)
        hist_list.sort(key=lambda x: x["viewed_at"], reverse=True)
        hist_list = hist_list[:limit]
        result = []
        for item in hist_list:
            record = records.get(Record.record_id == item["record_id"])
            if record:
                result.append({
                    "history_id": item["history_id"],
                    "record_id": item["record_id"],
                    "viewed_at": item["viewed_at"],
                    "audio_filename": record.get("audio_filename"),
                    "created_at": record.get("created_at"),
                    "qa_count": len(record.get("qa_pairs", []))
                })
        return result

def clear_browse_history(user_id: str):
    with get_db() as db:
        history = db.table("browse_history")
        History = Query()
        history.remove(History.user_id == user_id)