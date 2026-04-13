from tinydb import TinyDB, Query as TinyQuery
from contextlib import contextmanager
from config import DB_PATH

@contextmanager
def get_db():
    db = TinyDB(DB_PATH, indent=2, ensure_ascii=False)
    try:
        yield db
    finally:
        db.close()

def init_db():
    with get_db() as db:
        db.table("users")
        db.table("interview_records")
        db.table("user_backgrounds")
        db.table("usage_logs")
        db.table("analysis_tasks")
        db.table("favorites")
        db.table("browse_history")
        db.table("orders")
        db.table("products")
        db.table("membership_plans")
        db.table("user_quotas")
        db.table("user_membership")
    # 初始化商品和套餐
    from services.product_service import init_products_and_plans
    init_products_and_plans()
    print("[OK] Database initialized")