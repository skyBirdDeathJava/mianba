#!/usr/bin/env python
import sys
import traceback

print("Testing imports...")
try:
    from mysql_config import MYSQL_CONFIG
    print("✓ mysql_config imported")
except Exception as e:
    print(f"✗ mysql_config failed: {e}")
    traceback.print_exc()

try:
    from services.product_service import init_products_and_plans
    print("✓ product_service imported")
except Exception as e:
    print(f"✗ product_service failed: {e}")
    traceback.print_exc()

try:
    from services.user_service import fill_missing_invite_codes
    print("✓ user_service imported")
except Exception as e:
    print(f"✗ user_service failed: {e}")
    traceback.print_exc()

try:
    from routers import auth, user, interview, favorite, history, payment, sign, exchange, mock, feedback, quiz, tts, events
    print("✓ all routers imported")
except Exception as e:
    print(f"✗ routers failed: {e}")
    traceback.print_exc()

print("\nAll imports tested!")
