import requests
import time

print("=" * 60)
print("测试发送验证码API")
print("=" * 60)

url = "http://localhost:8023/api/send_code"
data = {"phone": "13800138000"}

print(f"\n发送POST请求到: {url}")
print(f"请求数据: {data}")

try:
    response = requests.post(url, json=data, timeout=10)
    print(f"\n响应状态码: {response.status_code}")
    print(f"响应内容: {response.text}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"\nJSON响应: {result}")
        if result.get("success"):
            print("\n✓ API调用成功！")
        else:
            print(f"\n✗ API返回失败: {result.get('message')}")
    else:
        print(f"\n✗ HTTP错误: {response.status_code}")
        
except requests.exceptions.ConnectionError:
    print("\n✗ 连接错误：无法连接到服务器")
    print("请确保服务器正在运行在 http://localhost:8023")
except Exception as e:
    print(f"\n✗ 请求异常: {e}")

print("\n" + "=" * 60)
