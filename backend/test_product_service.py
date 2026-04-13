from services.product_service import init_products_and_plans, get_product, get_membership_plan

print("Testing product_service module...")

# 初始化商品和会员套餐
print("Initializing products and plans...")
init_products_and_plans()
print("Initialization completed successfully.")

# 测试获取商品
print("\nTesting get_product function:")
product_ids = ["single_short", "single_long", "pack5", "pack10", "mock_single", "bundle_1", "monthly"]
for product_id in product_ids:
    product = get_product(product_id)
    if product:
        print(f