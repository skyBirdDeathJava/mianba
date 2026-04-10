import requests
import os

# 创建测试文件
test_file = "test.mp3"
with open(test_file, 'w', encoding='utf-8') as f:
    f.write("This is a test file for TOS upload")

print(f"测试文件大小: {os.path.getsize(test_file)} bytes")

# 上传文件
url = "http://localhost:8001/api/upload"
files = {'file': ('test.mp3', open(test_file, 'rb'), 'audio/mpeg')}

print("开始上传文件...")
response = requests.post(url, files=files)
print(f"上传响应状态码: {response.status_code}")
print(f"上传响应内容: {response.text}")

# 关闭文件
files['file'][1].close()

# 清理测试文件
if os.path.exists(test_file):
    os.remove(test_file)
    print(f"清理测试文件: {test_file}")

print("测试完成")
