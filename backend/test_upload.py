import requests
import os

# 测试文件上传
test_file = "test.mp3"

if not os.path.exists(test_file):
    print(f"测试文件不存在: {test_file}")
    exit(1)

print(f"测试文件大小: {os.path.getsize(test_file)} bytes")

# 上传文件
url = "http://localhost:8001/api/upload"
files = {'file': open(test_file, 'rb')}

print("开始上传文件...")
try:
    response = requests.post(url, files=files)
    print(f"上传响应状态码: {response.status_code}")
    print(f"上传响应内容: {response.text}")
    
    # 如果上传成功，获取文件路径并测试识别
    if response.status_code == 200:
        import json
        result = json.loads(response.text)
        file_path = result.get('file_path')
        print(f"获取到的文件路径: {file_path}")
        
        # 测试识别功能
        recognize_url = f"http://localhost:8001/api/recognize?file_path={file_path}"
        print(f"开始测试识别功能: {recognize_url}")
        recognize_response = requests.get(recognize_url)
        print(f"识别响应状态码: {recognize_response.status_code}")
        print(f"识别响应内容: {recognize_response.text}")
        
finally:
    files['file'].close()

print("测试完成")
