import requests
import json
import time

print("Testing send SMS code API...")

url = "http://localhost:8023/api/send_code"
data = {"phone": "13800138006"}  # 使用新手机号避免频率限制

print(f"POST {url}")
print(f"Data: {json.dumps(data)}")

try:
    response = requests.post(url, json=data, timeout=10)
    print(f"\nStatus: {response.status_code}")
    print(f"Response: {response.text}")

    if response.status_code == 200:
        result = response.json()
        print(f"\nJSON Result:")
        print(f"  success: {result.get('success')}")
        print(f"  message: {result.get('message')}")
        print(f"  detail: {result.get('detail')}")
except Exception as e:
    print(f"\nException: {e}")

print("\n请查看上面的服务器日志！")
time.sleep(2)
