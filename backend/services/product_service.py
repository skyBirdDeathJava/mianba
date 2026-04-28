from datetime import datetime, timedelta
from database import get_db
from tinydb import Query
from services.constants import PREMIUM_ATTR

# 商品定义
PRODUCTS_DATA = [
    # 测试商品
    {"product_id": "test_01", "name": "测试商品", "type": "review_times", "price": 0.1, "times": 1, "max_duration": 60, "expire_days": 30, **PREMIUM_ATTR},
    # 复盘次数包
    {"product_id": "single_short", "name": "高级复盘", "type": "review_times", "price": 9.9, "times": 1, "max_duration": 60, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "single_long", "name": "深度复盘", "type": "review_times", "price": 12.9, "times": 1, "max_duration": 120, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "pack5", "name": "精选5次复盘", "type": "review_times", "price": 39.9, "times": 5, "max_duration": 120, "expire_days": 90, **PREMIUM_ATTR},
    {"product_id": "pack10", "name": "尊享10次复盘", "type": "review_times", "price": 69.9, "times": 10, "max_duration": 120, "expire_days": 180, **PREMIUM_ATTR},
    # 模拟次数包
    {"product_id": "mock_single", "name": "模拟体验", "type": "mock_times", "price": 12.9, "times": 1, "max_duration": 120, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "mock_pack5", "name": "进阶5次模拟", "type": "mock_times", "price": 49.9, "times": 5, "max_duration": 120, "expire_days": 90, **PREMIUM_ATTR},
    {"product_id": "mock_pack10", "name": "精英10次模拟", "type": "mock_times", "price": 79.9, "times": 10, "max_duration": 120, "expire_days": 180, **PREMIUM_ATTR},
    # 组合包
    {"product_id": "bundle_1", "name": "初试锋芒", "type": "bundle", "price": 19.9, "review_times": 1, "mock_times": 1, "max_duration": 120, "expire_days": 30, **PREMIUM_ATTR},
    {"product_id": "bundle_5", "name": "实力进阶", "type": "bundle", "price": 89.9, "review_times": 5, "mock_times": 5, "max_duration": 120, "expire_days": 90, **PREMIUM_ATTR},
    {"product_id": "bundle_10", "name": "王者之路", "type": "bundle", "price": 139.9, "review_times": 10, "mock_times": 10, "max_duration": 120, "expire_days": 180, **PREMIUM_ATTR},
    # 会员套餐
    {"product_id": "monthly", "name": "面侠·月卡", "type": "membership", "price": 59.9, "plan_id": "monthly"},
    {"product_id": "quarterly", "name": "面师·季卡", "type": "membership", "price": 129.9, "plan_id": "quarterly"},
    {"product_id": "annual", "name": "面尊·年卡", "type": "membership", "price": 399, "plan_id": "annual"},
    {"product_id": "lifetime", "name": "面神·终身", "type": "membership", "price": 899, "plan_id": "lifetime"},
]

MEMBERSHIP_PLANS_DATA = [
    {"plan_id": "monthly", "name": "月度会员", "duration_days": 30, "review_weekly": 1, "mock_weekly": 1, "max_duration": 120, **PREMIUM_ATTR},
    {"plan_id": "quarterly", "name": "季度会员", "duration_days": 90, "review_weekly": 2, "mock_weekly": 2, "max_duration": 120, **PREMIUM_ATTR},
    {"plan_id": "annual", "name": "年度会员", "duration_days": 365, "review_weekly": 3, "mock_weekly": 3, "max_duration": 120, **PREMIUM_ATTR},
    {"plan_id": "lifetime", "name": "终身会员", "duration_days": None, "review_weekly": 3, "mock_weekly": 3, "max_duration": 120, **PREMIUM_ATTR},
]

def init_products_and_plans():
    """初始化商品和会员套餐表（仅当为空时）"""
    with get_db() as db:
        products = db.table("products")
        if len(products) == 0:
            for p in PRODUCTS_DATA:
                products.insert(p)
        plans = db.table("membership_plans")
        if len(plans) == 0:
            for p in MEMBERSHIP_PLANS_DATA:
                plans.insert(p)

def get_product(product_id: str):
    with get_db() as db:
        products = db.table("products")
        Product = Query()
        return products.get(Product.product_id == product_id)

def get_membership_plan(plan_id: str):
    with get_db() as db:
        plans = db.table("membership_plans")
        Plan = Query()
        return plans.get(Plan.plan_id == plan_id)
