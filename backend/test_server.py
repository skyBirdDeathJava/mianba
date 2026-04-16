import sys
import subprocess
import time

# 启动服务器
print("Starting server...")
server_process = subprocess.Popen(
    [sys.executable, "main.py"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    cwd="e:\\trae_project\\mianba\\backend"
)

# 等待服务器启动
time.sleep(4)

print("\n--- Server Output ---")

# 测试接口
import requests

try:
    print("\nSending test request to /api/send_code...")
    response = requests.post(
        "http://localhost:8023/api/send_code",
        json={"phone": "13800138000"},
        timeout=5
    )
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Request failed: {e}")

# 获取服务器输出
stdout, stderr = server_process.communicate(timeout=2)
print("\n--- Server Stdout ---")
print(stdout)
print("\n--- Server Stderr ---")
print(stderr)
