import sys
import os
sys.path.insert(0, 'e:\\trae_project\\mianba\\backend')
os.chdir('e:\\trae_project\\mianba\\backend')

print("=" * 70)
print("Complete Test: Aliyun SMS Service (Debug Version)")
print("=" * 70)

# Test 1: Check SDK import
print("\n[Step 1] Checking Aliyun SDK...")
try:
    from alibabacloud_dypnsapi20170525.client import Client as DypnsapiClient
    from alibabacloud_dypnsapi20170525 import models as dypnsapi_models
    print("[OK] SDK imported successfully")
except ImportError as e:
    print(f"[FAIL] SDK import failed: {e}")
    sys.exit(1)

# Test 2: Import config
print("\n[Step 2] Checking config...")
try:
    import config
    print(f"[OK] ALIYUN_ACCESS_KEY_ID: {config.ALIYUN_ACCESS_KEY_ID[:10]}...")
    print(f"[OK] ALIYUN_SMS_SIGN_NAME: {config.ALIYUN_SMS_SIGN_NAME}")
    print(f"[OK] ALIYUN_SMS_TEMPLATE_CODE: {config.ALIYUN_SMS_TEMPLATE_CODE}")
except Exception as e:
    print(f"[FAIL] Config load failed: {e}")
    sys.exit(1)

# Test 3: Create client
print("\n[Step 3] Creating Aliyun client...")
try:
    from alibabacloud_tea_openapi import models as open_api_models
    config_obj = open_api_models.Config(
        access_key_id=config.ALIYUN_ACCESS_KEY_ID,
        access_key_secret=config.ALIYUN_ACCESS_KEY_SECRET,
        endpoint='dypnsapi.aliyuncs.com'
    )
    client = DypnsapiClient(config_obj)
    print("[OK] Client created successfully")
except Exception as e:
    print(f"[FAIL] Client creation failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test 4: Send SMS with detailed logging
print("\n[Step 4] Sending SMS verification code...")
phone = "13800138000"
try:
    request = dypnsapi_models.SendSmsVerifyCodeRequest(
        phone_number=phone,
        sign_name=config.ALIYUN_SMS_SIGN_NAME,
        template_code=config.ALIYUN_SMS_TEMPLATE_CODE,
        template_param='{"code":"##code##","min":"5"}',
        code_type=1,
        code_length=6,
        valid_time=300,
        interval=60
    )
    
    print(f"\nRequest parameters:")
    print(f"  - phone_number: {phone}")
    print(f"  - sign_name: {config.ALIYUN_SMS_SIGN_NAME}")
    print(f"  - template_code: {config.ALIYUN_SMS_TEMPLATE_CODE}")
    print(f"  - template_param: {{'code':'##code##','min':'5'}}")
    print(f"  - code_type: 1 (numbers only)")
    print(f"  - code_length: 6")
    print(f"  - valid_time: 300 (5 minutes)")
    print(f"  - interval: 60 (60 seconds)")
    
    print("\nSending request...")
    response = client.send_sms_verify_code(request)
    
    # 使用安全的方式访问响应
    print(f"\n[DEBUG] Full response object: {response}")
    print(f"[DEBUG] Response type: {type(response)}")
    
    if hasattr(response, 'body') and response.body:
        print(f"[DEBUG] Response body: {response.body}")
        print(f"[DEBUG] Response body type: {type(response.body)}")
        
        # 安全获取返回码
        code = getattr(response.body, 'code', 'UNKNOWN')
        message = getattr(response.body, 'message', 'UNKNOWN')
        print(f"\n[Response] code={code}, message={message}")
        
        if code == 'OK':
            print("\n[SUCCESS] SMS sent successfully!")
            print("Please check your phone for verification code")
        else:
            print(f"\n[FAIL] Send failed: {message}")
    else:
        print("[ERROR] Response body is None or empty!")
        print("[DEBUG] Response details:")
        print(f"  - Has body attr: {hasattr(response, 'body')}")
        if hasattr(response, 'body'):
            print(f"  - Body value: {response.body}")
            print(f"  - Body type: {type(response.body)}")
        
except Exception as e:
    print(f"\n[FAIL] Request exception: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 70)
print("Test Complete")
print("=" * 70)
