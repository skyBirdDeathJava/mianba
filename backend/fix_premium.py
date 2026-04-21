from services.quota_service import get_db
from tinydb import Query

with get_db() as db:
    items = db.table('user_quota_items')
    Item = Query()
    records = items.search(Item.level == 'premium')
    for r in records:
        print(f"id={r['id']}, product_id={repr(r.get('product_id'))}, max_duration={r.get('max_duration')}")
        # Try to fix it
        max_dur = r.get('max_duration')
        product_id = None
        if max_dur == 60:
            product_id = "single_short"
        elif max_dur == 120:
            product_id = "single_long"
        if product_id:
            items.update({"product_id": product_id}, Item.id == r['id'])
            print(f"  Updated to {product_id}")

print("Done")
