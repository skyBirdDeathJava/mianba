
import requests
import hashlib

# 本地测试回调接口
LOCAL_URL = "http://localhost:8023/api/payment/callback"

# 模拟 ZPay 回调参数
test_params = {
    "pid": "2026041212363172",
    "trade_no": "TEST123456",
    "out_trade_no": "test-order-id",
    "money": "9.90",
    "trade_status": "TRADE_SUCCESS",
    "sign_type": "MD5"
}

# 生成测试签名
def generate_test_sign(params, key):
    sorted_params = sorted(params.items())
    sign_str = "&amp;".join([f"{k}={v}" for k, v in sorted_params if v])
    sign_str += key
    return hashlib.md5(sign_str.encode("utf-8")).hexdigest()

ZPAY_KEY = "ZG9rf1RSPYcjuqXVxceZ4QMQh37LGD6B"
test_params["sign"] = generate_test_sign(test_params, ZPAY_KEY)

print("Testing local callback endpoint...")
print(f"URL: {LOCAL_URL}")
print(f"Params: {test_params}")

try:
    # 测试 POST 请求
    response = requests.post(LOCAL_URL, data=test_params, timeout=10)
    print(f"\nPOST Response Status: {response.status_code}")
    print(f"POST Response Content: '{response.text}'")
    
    # 测试 GET 请求
    response_get = requests.get(LOCAL_URL, params=test_params, timeout=10)
    print(f"\nGET Response Status: {response_get.status_code}")
    print(f"GET Response Content: '{response_get.text}'")
    
    if response.text.strip() == "success":
        print("\n✓ Local callback is working correctly!")
    else:
        print("\n✗ Local callback is NOT returning 'success'")
        
except Exception as e:
    print(f"\nError: {e}")
