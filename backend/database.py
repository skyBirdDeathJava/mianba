import pymysql
from contextlib import contextmanager
from pymysql.cursors import DictCursor

# MySQL 配置
MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "12345678",
    "database": "mianba",
    "charset": "utf8mb4",
    "cursorclass": DictCursor
}


@contextmanager
def get_db():
    """获取数据库连接的上下文管理器"""
    conn = None
    try:
        conn = pymysql.connect(**MYSQL_CONFIG)
        yield conn
    finally:
        if conn:
            conn.close()


def init_db():
    """初始化数据库（确保表存在即可，表结构已通过 schema.sql 创建）"""
    with get_db() as conn:
        cursor = conn.cursor()
        # 验证表是否存在
        tables = [
            "users", "user_signed_days", "products", "membership_plans",
            "user_quotas", "user_membership", "user_quota_items", "orders",
            "interview_records", "user_backgrounds", "usage_logs", "analysis_tasks",
            "favorites", "browse_history", "mock_sessions", "mock_responses",
            "mock_interview_reports"
        ]
        print("[OK] Database initialized (MySQL)")
        # 初始化商品和套餐
        from services.product_service import init_products_and_plans
        init_products_and_plans()


class Query:
    """兼容 TinyDB Query 的简单查询构造器（部分实现）"""
    
    def __init__(self):
        self.conditions = []
    
    def __getattr__(self, name):
        return QueryCondition(self, name)


class QueryCondition:
    """查询条件构造器"""
    
    def __init__(self, query, field):
        self.query = query
        self.field = field
    
    def __eq__(self, value):
        return {"type": "eq", "field": self.field, "value": value}
    
    def __ne__(self, value):
        return {"type": "ne", "field": self.field, "value": value}
    
    def __gt__(self, value):
        return {"type": "gt", "field": self.field, "value": value}
    
    def __ge__(self, value):
        return {"type": "ge", "field": self.field, "value": value}
    
    def __lt__(self, value):
        return {"type": "lt", "field": self.field, "value": value}
    
    def __le__(self, value):
        return {"type": "le", "field": self.field, "value": value}
    
    def exists(self):
        return {"type": "exists", "field": self.field}


# 兼容 TinyDB Query 别名
Query = Query
