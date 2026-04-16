import sys
import os
sys.path.insert(0, 'e:\\trae_project\\mianba\\backend')
os.chdir('e:\\trae_project\\mianba\\backend')

print("=" * 70)
print("Direct Test: sms_auth_service.send_sms_verify_code")
print("=" * 70)

# Import the module
print("\n[Step 1] Importing modules...")
try:
    import config
    from services.sms_auth_service import send_sms_verify_code, ALIBABA_CLOUD_AVAILABLE
    print(f"[OK] ALIBABA_CLOUD_AVAILABLE: {ALIBABA_CLOUD_AVAILABLE}")
    print(f"[OK] ALIYUN_ACCESS_KEY_ID: {config.ALIYUN_ACCESS_KEY_ID[:10]}...")
except Exception as e:
    print(f"[FAIL] Import error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Call the function
print("\n[Step 2] Calling send_sms_verify_code...")
phone = "13800138007"
try:
    result = send_sms_verify_code(phone)
    print(f"\n[Result] send_sms_verify_code returned: {result}")
    print(f"[Result] Type: {type(result)}")
except Exception as e:
    print(f"\n[FAIL] Exception: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 70)
print("Test Complete")
print("=" * 70)
