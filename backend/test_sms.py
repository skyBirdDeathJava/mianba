import sys
sys.path.insert(0, 'e:\\trae_project\\mianba\\backend')

print("Testing imports...")
try:
    import config
    print("✓ config imported")
except Exception as e:
    print(f"✗ config import failed: {e}")
    import traceback
    traceback.print_exc()

try:
    from services.sms_auth_service import send_sms_verify_code, check_sms_verify_code
    print("✓ sms_auth_service imported")
except Exception as e:
    print(f"✗ sms_auth_service import failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\nTesting send_sms_verify_code...")
try:
    result = send_sms_verify_code("13800138000")
    print(f"✓ send_sms_verify_code returned: {result}")
except Exception as e:
    print(f"✗ send_sms_verify_code failed: {e}")
    import traceback
    traceback.print_exc()
