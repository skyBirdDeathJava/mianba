import requests
import os

# 创建测试文件（确保以 UTF-8 编码写入）
with open("test_resume.txt", "w", encoding="utf-8") as f:
    f.write("测试简历内容")

# 测试背景资料上传
url = "http://localhost:8023/api/upload_background"
token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyX3Rlc3R1c2VyIiwidXNlcm5hbWUiOiJ0ZXN0dXNlciIsImV4cCI6MTc3NjUxOTY0OH0.gyuNBQJ9ts6EM5baoZQyJVFs5uLoHcd8l0A4Dt6vcGc"

headers = {
    "Authorization": f"Bearer {token}"
}

# 测试上传 project 类型的文本文件
with open("test_resume.txt", "rb") as f:
    files = {
        "file": ("test_resume.txt", f, "text/plain")
    }
    # 使用 params 参数传递 doc_type
    response = requests.post(url, headers=headers, files=files, params={"doc_type": "project"})
    print("Text file upload response:")
    print(f"Status code: {response.status_code}")
    print(f"Response: {response.json()}")

# 清理测试文件
os.remove("test_resume.txt")
