from database import get_db
from tinydb import Query

def migrate():
    with get_db() as db:
        records = db.table("interview_records")
        Record = Query()
        all_records = records.all()
        updated = 0
        for rec in all_records:
            update_data = {}
            if "can_export" not in rec:
                update_data["can_export"] = False
            if "can_copy" not in rec:
                update_data["can_copy"] = False
            if update_data:
                records.update(update_data, Record.record_id == rec["record_id"])
                updated += 1
        print(f"已更新 {updated} 条记录，为旧报告设置权限为 false")

if __name__ == "__main__":
    migrate()
