import requests
import os
import json

# 创建测试文件
test_file = "test.mp3"
with open(test_file, 'w', encoding='utf-8') as f:
    f.write("This is a test file for TOS upload")

print(f"测试文件大小: {os.path.getsize(test_file)} bytes")

# 测试1: 文件上传
print("\n=== 测试1: 文件上传 ===")
upload_url = "http://localhost:8001/api/upload"

try:
    with open(test_file, 'rb') as f:
        files = {'file': ('test.mp3', f, 'audio/mpeg')}
        response = requests.post(upload_url, files=files)
        print(f"上传响应状态码: {response.status_code}")
        print(f"上传响应内容: {response.text}")
        
        # 解析响应
        result = response.json()
        if 'file_path' in result:
            file_path = result['file_path']
            print(f"获取到的文件路径: {file_path}")
            
            # 测试2: 音频识别
            print("\n=== 测试2: 音频识别 ===")
            recognize_url = f"http://localhost:8001/api/recognize?file_path={file_path}"
            print(f"识别请求URL: {recognize_url}")
            recognize_response = requests.get(recognize_url)
            print(f"识别响应状态码: {recognize_response.status_code}")
            print(f"识别响应内容: {recognize_response.text}")
finally:
    pass

# 测试3: TOS上传测试
print("\n=== 测试3: TOS上传测试 ===")
tos_test_url = "http://localhost:8001/api/test-tos"
try:
    response = requests.get(tos_test_url)
    print(f"TOS测试响应状态码: {response.status_code}")
    print(f"TOS测试响应内容: {response.text}")
except Exception as e:
    print(f"TOS测试失败: {str(e)}")

# 清理测试文件
if os.path.exists(test_file):
    os.remove(test_file)
    print(f"\n清理测试文件: {test_file}")

print("\n测试完成")
