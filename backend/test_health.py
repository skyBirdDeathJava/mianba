import requests

# 测试健康检查端点
print("测试健康检查端点...")
try:
    response = requests.get("http://localhost:8001/health")
    print(f"响应状态码: {response.status_code}")
    print(f"响应内容: {response.text}")
    if response.status_code == 200:
        print("健康检查成功！后端服务正常运行。")
    else:
        print("健康检查失败！后端服务可能存在问题。")
except Exception as e:
    print(f"请求失败: {str(e)}")

# 测试前端页面
print("\n测试前端页面...")
try:
    response = requests.get("http://localhost:8001/")
    print(f"响应状态码: {response.status_code}")
    if response.status_code == 200:
        print("前端页面访问成功！")
    else:
        print("前端页面访问失败！")
except Exception as e:
    print(f"请求失败: {str(e)}")
