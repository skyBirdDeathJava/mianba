from database import get_db
from tinydb import Query
from datetime import datetime, timedelta

with get_db() as db:
    items = db.table('user_quota_items')
    Item = Query()
    updates = items.update(
        {'expires_at': (datetime.now() + timedelta(days=30)).isoformat()},
        (Item.expires_at == None) & (Item.source == 'register')
    )
    updates += items.update(
        {'expires_at': (datetime.now() + timedelta(days=30)).isoformat()},
        (Item.expires_at == None) & (Item.source == 'invite')
    )
    updates += items.update(
        {'expires_at': (datetime.now() + timedelta(days=30)).isoformat()},
        (Item.expires_at == None) & (Item.source == 'exchange')
    )
    print(f'更新了 {updates} 条记录')