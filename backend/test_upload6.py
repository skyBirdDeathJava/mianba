import requests
import os

# 创建测试文件
test_file = "test.mp3"
with open(test_file, 'w', encoding='utf-8') as f:
    f.write("This is a test file for TOS upload")

print(f"测试文件大小: {os.path.getsize(test_file)} bytes")

# 上传文件
url = "http://localhost:8001/api/upload"

print("开始上传文件...")
try:
    with open(test_file, 'rb') as f:
        files = {'file': ('test.mp3', f, 'audio/mpeg')}
        response = requests.post(url, files=files)
        print(f"上传响应状态码: {response.status_code}")
        print(f"上传响应内容: {response.text}")
        
        # 解析响应
        import json
        result = json.loads(response.text)
        if 'file_path' in result:
            file_path = result['file_path']
            print(f"获取到的文件路径: {file_path}")
            
            # 测试识别功能
            recognize_url = f"http://localhost:8001/api/recognize?file_path={file_path}"
            print(f"开始测试识别功能: {recognize_url}")
            recognize_response = requests.get(recognize_url)
            print(f"识别响应状态码: {recognize_response.status_code}")
            print(f"识别响应内容: {recognize_response.text}")
finally:
    pass

# 清理测试文件
if os.path.exists(test_file):
    os.remove(test_file)
    print(f"清理测试文件: {test_file}")

print("测试完成")
