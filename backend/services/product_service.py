from datetime import datetime, timedelta
from database import get_db
from db_operations import insert, get_one, get_all
from services.constants import PREMIUM_ATTR

PRODUCTS_DATA = [
    {"product_id": "test_01", "name": "测试商品", "type": "review_times", "price": 0.1, "times": 1, "max_duration": 60, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "single_30min", "name": "快速复盘", "type": "review_times", "price": 6.9, "times": 1, "max_duration": 30, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "single_45min", "name": "标准复盘", "type": "review_times", "price": 8.9, "times": 1, "max_duration": 45, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "single_60min", "name": "高级复盘", "type": "review_times", "price": 9.9, "times": 1, "max_duration": 60, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "single_90min", "name": "深度复盘", "type": "review_times", "price": 12.9, "times": 1, "max_duration": 90, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "pack5", "name": "精选5次复盘", "type": "review_times", "price": 39.9, "times": 5, "max_duration": 90, "expire_days": 90, **PREMIUM_ATTR},
    {"product_id": "pack10", "name": "尊享10次复盘", "type": "review_times", "price": 69.9, "times": 10, "max_duration": 90, "expire_days": 180, **PREMIUM_ATTR},
    {"product_id": "mock_single", "name": "模拟体验", "type": "mock_times", "price": 12.9, "times": 1, "max_duration": None, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "test_mock_single", "name": "测试模拟体验", "type": "mock_times", "price": 0.1, "times": 1, "max_duration": None, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "mock_pack5", "name": "进阶5次模拟", "type": "mock_times", "price": 49.9, "times": 5, "max_duration": None, "expire_days": 90, **PREMIUM_ATTR},
    {"product_id": "mock_pack10", "name": "精英10次模拟", "type": "mock_times", "price": 79.9, "times": 10, "max_duration": None, "expire_days": 180, **PREMIUM_ATTR},
    {"product_id": "bundle_1", "name": "初试锋芒", "type": "bundle", "price": 19.9, "review_times": 1, "mock_times": 1, "max_duration": 90, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "test_bundle_1", "name": "测试初试锋芒", "type": "bundle", "price": 0.1, "review_times": 1, "mock_times": 1, "max_duration": 90, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "bundle_5", "name": "实力进阶", "type": "bundle", "price": 85.9, "review_times": 5, "mock_times": 5, "max_duration": 90, "expire_days": 90, **PREMIUM_ATTR},
    {"product_id": "bundle_10", "name": "王者之路", "type": "bundle", "price": 135.9, "review_times": 10, "mock_times": 10, "max_duration": 90, "expire_days": 180, **PREMIUM_ATTR},
    {"product_id": "monthly", "name": "面侠·月卡", "type": "membership", "price": 79.9, "plan_id": "monthly"},
    {"product_id": "quarterly", "name": "面师·季卡", "type": "membership", "price": 199.9, "plan_id": "quarterly"},
    {"product_id": "annual", "name": "面尊·年卡", "type": "membership", "price": 599, "plan_id": "annual"},
    {"product_id": "lifetime", "name": "面神·终身", "type": "membership", "price": 1999, "plan_id": "lifetime"},
    {"product_id": "test_membership", "name": "测试会员", "type": "membership", "price": 0.1, "plan_id": "monthly"},
]

MEMBERSHIP_PLANS_DATA = [
    {"plan_id": "monthly", "name": "月度会员", "duration_days": 30, "review_daily": 1, "mock_daily": 1, "max_duration": 90, **PREMIUM_ATTR},
    {"plan_id": "quarterly", "name": "季度会员", "duration_days": 90, "review_daily": 1, "mock_daily": 1, "max_duration": 90, **PREMIUM_ATTR},
    {"plan_id": "annual", "name": "年度会员", "duration_days": 365, "review_daily": 1, "mock_daily": 1, "max_duration": 90, **PREMIUM_ATTR},
    {"plan_id": "lifetime", "name": "终身会员", "duration_days": None, "review_daily": 1, "mock_daily": 1, "max_duration": 90, **PREMIUM_ATTR},
]

def init_products_and_plans():
    with get_db() as conn:
        # 迁移：补充缺失列
        cursor = conn.cursor()
        for tbl in ['products', 'membership_plans']:
            try:
                cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN level VARCHAR(50) DEFAULT 'basic'")
            except:
                pass
            try:
                cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN priority TINYINT(1) DEFAULT 0")
            except:
                pass
        
        # 新增会员日权益字段
        for col in ['review_daily INT DEFAULT 1', 'mock_daily INT DEFAULT 1']:
            try:
                cursor.execute(f"ALTER TABLE membership_plans ADD COLUMN {col}")
            except:
                pass
        
        # 迁移：user_membership 表改为累计制
        for col in ['started_at DATETIME', 'review_used INT DEFAULT 0', 'mock_used INT DEFAULT 0']:
            try:
                cursor.execute(f"ALTER TABLE user_membership ADD COLUMN {col}")
            except:
                pass
        # 新增每日使用追踪字段
        for col in ['last_review_date DATE', 'last_mock_date DATE']:
            try:
                cursor.execute(f"ALTER TABLE user_membership ADD COLUMN {col}")
            except:
                pass
        # 删除旧字段（如果存在则忽略错误）
        for old_col in ['week_start', 'review_used_week', 'mock_used_week']:
            try:
                cursor.execute(f"ALTER TABLE user_membership DROP COLUMN {old_col}")
            except:
                pass

        products = get_all(conn, "products")
        if len(products) == 0:
            for p in PRODUCTS_DATA:
                insert(conn, "products", p)
        else:
            # 迁移：重命名 single_short → single_60min, single_long → single_120min → single_90min
            cursor = conn.cursor()
            cursor.execute("UPDATE products SET product_id = 'single_60min' WHERE product_id = 'single_short'")
            cursor.execute("UPDATE products SET product_id = 'single_90min' WHERE product_id = 'single_long'")
            cursor.execute("UPDATE products SET product_id = 'single_90min' WHERE product_id = 'single_120min'")
            # 所有 max_duration=120 改为 90
            cursor.execute("UPDATE products SET max_duration = 90 WHERE max_duration = 120")
            cursor.execute("UPDATE membership_plans SET max_duration = 90 WHERE max_duration = 120")
            # 模拟面试商品改为不限时
            mock_pids = ['mock_single', 'test_mock_single', 'mock_pack5', 'mock_pack10']
            for pid in mock_pids:
                cursor.execute("UPDATE products SET max_duration = NULL WHERE product_id = %s AND max_duration IS NOT NULL", [pid])
            # 已购买的纯模拟面试配额改为不限时
            cursor.execute("UPDATE user_quota_items SET max_duration = NULL WHERE quota_type = 'mock' AND max_duration IS NOT NULL AND source = 'purchase'")
            # 恢复 bundle 商品的 max_duration（上一轮部署被错误设为了 NULL）
            cursor.execute("UPDATE products SET max_duration = 90 WHERE product_id IN ('bundle_1','test_bundle_1','bundle_5','bundle_10') AND max_duration IS NULL")
            # 插入新商品（如果不存在）
            for pid in ['single_30min', 'single_45min', 'test_01', 'test_membership', 'test_mock_single', 'test_bundle_1']:
                existing = get_one(conn, "products", {"product_id": pid})
                if not existing:
                    p = [x for x in PRODUCTS_DATA if x['product_id'] == pid][0]
                    insert(conn, "products", p)
            # 同步会员套餐为日权益制（每日复盘1次+模拟1次）
            cursor.execute("UPDATE membership_plans SET review_daily = 1, mock_daily = 1")
            # 同步商品价格
            cursor.execute("UPDATE products SET price = 79.9 WHERE product_id = 'monthly' AND price != 79.9")
            cursor.execute("UPDATE products SET price = 199.9 WHERE product_id = 'quarterly' AND price != 199.9")
            cursor.execute("UPDATE products SET price = 599 WHERE product_id = 'annual' AND price != 599")
            cursor.execute("UPDATE products SET price = 1999 WHERE product_id = 'lifetime' AND price != 1999")
            cursor.execute("UPDATE products SET price = 85.9 WHERE product_id = 'bundle_5' AND price != 85.9")
            cursor.execute("UPDATE products SET price = 135.9 WHERE product_id = 'bundle_10' AND price != 135.9")
            conn.commit()

        plans = get_all(conn, "membership_plans")
        if len(plans) == 0:
            for p in MEMBERSHIP_PLANS_DATA:
                insert(conn, "membership_plans", p)

def get_product(product_id: str):
    with get_db() as conn:
        return get_one(conn, "products", {"product_id": product_id})

def get_membership_plan(plan_id: str):
    with get_db() as conn:
        return get_one(conn, "membership_plans", {"plan_id": plan_id})

def get_all_products():
    with get_db() as conn:
        return get_all(conn, "products")

def get_all_plans():
    with get_db() as conn:
        return get_all(conn, "membership_plans")
