import subprocess
import time
import requests

# 启动服务器
print("Starting server...")
server_process = subprocess.Popen(["python", "main.py"])

# 等待服务器启动
print("Waiting for server to start...")
time.sleep(5)

# 测试 /api/interview/list 端点
print("Testing /api/interview/list endpoint...")
try:
    response = requests.get(
        "http://localhost:8023/api/interview/list",
        headers={"Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyX3Rlc3R1c2VyIiwidXNlcm5hbWUiOiJ0ZXN0dXNlciIsImV4cCI6MTc3NjUxOTY0OH0.gyuNBQJ9ts6EM5baoZQyJVFs5uLoHcd8l0A4Dt6vcGc"}
    )
    print(f"Response status code: {response.status_code}")
    print(f"Response content: {response.text}")
except Exception as e:
    print(f"Error: {e}")

# 停止服务器
print("Stopping server...")
server_process.terminate()
server_process.wait()
print("Server stopped.")
