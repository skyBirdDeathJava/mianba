from tinydb import TinyDB, Query as TinyQuery
from tinydb.storages import JSONStorage
from contextlib import contextmanager
from config import DB_PATH
import json


class UTF8JSONStorage(JSONStorage):
    """强制以 UTF-8 编码读写 JSON 文件"""
    def __init__(self, path, **kwargs):
        super().__init__(path, **kwargs)
        self._path = path

    def read(self):
        import os
        if not os.path.exists(self._path):
            return {}
        with open(self._path, 'r', encoding='utf-8') as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}

    def write(self, data):
        with open(self._path, 'w', encoding='utf-8') as f:
            json.dump(data, f, **self.kwargs)

    def close(self):
        pass


@contextmanager
def get_db():
    db = TinyDB(DB_PATH, storage=UTF8JSONStorage, indent=2, ensure_ascii=False)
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
        db.table("user_quota_items")  # 新：配额明细记录表
        db.table("mock_sessions")   # 模拟面试会话
        db.table("mock_responses")  # 每道题的问答记录
        db.table("mock_interview_reports")  # 模拟面试报告
    # 初始化商品和套餐
    from services.product_service import init_products_and_plans
    init_products_and_plans()
    print("[OK] Database initialized")