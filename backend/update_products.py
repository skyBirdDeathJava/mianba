from tinydb import TinyDB
from config import DB_PATH

# 商品数据（与 product_service.py 保持一致）
PRODUCTS_DATA = [
    # 复盘次数包
    {"product_id": "single_short", "name": "标准复盘", "type": "review_times", "price": 9.9, "times": 1, "max_duration": 60, "expire_days": 30},
    {"product_id": "single_long", "name": "深度复盘", "type": "review_times", "price": 14.9, "times": 1, "max_duration": 120, "expire_days": 30},
    {"product_id": "pack5", "name": "精选5次复盘", "type": "review_times", "price": 39.9, "times": 5, "max_duration": 120, "expire_days": 90},
    {"product_id": "pack10", "name": "尊享10次复盘", "type": "review_times", "price": 69.9, "times": 10, "max_duration": 180, "expire_days": 180},
    # 模拟次数包
    {"product_id": "mock_single", "name": "模拟体验", "type": "mock_times", "price": 12.9, "times": 1, "expire_days": 30},
    {"product_id": "mock_pack5", "name": "进阶5次模拟", "type": "mock_times", "price": 39.9, "times": 5, "expire_days": 90},
    {"product_id": "mock_pack10", "name": "精英10次模拟", "type": "mock_times", "price": 69.9, "times": 10, "expire_days": 180},
    # 组合包
    {"product_id": "bundle_1", "name": "初试锋芒", "type": "bundle", "price": 19.9, "review_times": 1, "mock_times": 1, "max_duration": 60, "expire_days": 30},
    {"product_id": "bundle_5", "name": "实力进阶", "type": "bundle", "price": 69.9, "review_times": 5, "mock_times": 5, "max_duration": 120, "expire_days": 90},
    {"product_id": "bundle_10", "name": "王者之路", "type": "bundle", "price": 119.9, "review_times": 10, "mock_times": 10, "max_duration": 180, "expire_days": 180},
    # 会员套餐
    {"product_id": "monthly", "name": "面侠·月卡", "type": "membership", "price": 49.9, "plan_id": "monthly"},
    {"product_id": "quarterly", "name": "面师·季卡", "type": "membership", "price": 129.9, "plan_id": "quarterly"},
    {"product_id": "annual", "name": "面尊·年卡", "type": "membership", "price": 399, "plan_id": "annual"},
    {"product_id": "lifetime", "name": "面神·终身", "type": "membership", "price": 899, "plan_id": "lifetime"},
]

# 连接数据库并更新 products 表
db = TinyDB(DB_PATH, indent=2, ensure_ascii=False)
products_table = db.table("products")

# 清空现有 products 表并插入新数据
products_table.truncate()
for product in PRODUCTS_DATA:
    products_table.insert(product)

db.close()
print("Products table updated successfully!")
