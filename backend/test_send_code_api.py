import requests

url = "http://localhost:8023/api/send_code"
data = {"phone": "13800138001"}  # 用不同的号码避免频率限制

print(f"Testing POST {url}")
print(f"Data: {data}")

try:
    response = requests.post(url, json=data, timeout=10)
    print(f"\nStatus Code: {response.status_code}")
    print(f"Response: {response.text}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"\nJSON Result:")
        print(f"  success: {result.get('success')}")
        print(f"  message: {result.get('message')}")
        print(f"  detail: {result.get('detail')}")
    else:
        print(f"\nError Response:")
        print(response.json())
        
except Exception as e:
    print(f"\nException: {e}")
