import os
import uuid
import requests
import time
import hashlib
import hmac
import base64
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 火山引擎API配置
ACCESS_KEY = os.getenv("VOLCENGINE_ACCESS_KEY", "")
SECRET_KEY = os.getenv("VOLCENGINE_SECRET_KEY", "")

# TOS配置
TOS_BUCKET = os.getenv("VOLCENGINE_TOS_BUCKET", "interview-audio-2026")
TOS_ENDPOINT = os.getenv("VOLCENGINE_TOS_ENDPOINT", "tos-cn-beijing.ivolces.com")
TOS_REGION = os.getenv("VOLCENGINE_TOS_REGION", "cn-beijing")

# 生成TOS签名
def generate_tos_signature(method, bucket, object_key, content_type):
    # 生成签名的时间
    timestamp = str(int(time.time()))
    expires = str(int(time.time()) + 3600)  # 1小时过期
    
    # 构建签名字符串
    string_to_sign = f"{method}\n\n{content_type}\n{expires}\n/{bucket}/{object_key}"
    
    # 生成签名
    signature = base64.b64encode(hmac.new(
        SECRET_KEY.encode('utf-8'),
        string_to_sign.encode('utf-8'),
        hashlib.sha1
    ).digest()).decode('utf-8')
    
    return signature, expires

# 上传文件到TOS
def upload_to_tos(file_path):
    # 生成TOS对象键
    object_key = f"audio/{uuid.uuid4()}{os.path.splitext(file_path)[1]}"
    
    # 读取文件内容
    try:
        with open(file_path, 'rb') as f:
            file_content = f.read()
    except Exception as e:
        print(f"文件读取失败: {str(e)}")
        return None
    
    # 生成签名
    content_type = "audio/mpeg"
    signature, expires = generate_tos_signature("PUT", TOS_BUCKET, object_key, content_type)
    
    # 构建TOS上传URL
    tos_url = f"https://{TOS_BUCKET}.{TOS_ENDPOINT}/{object_key}"
    
    # 构建请求头
    headers = {
        "Content-Type": content_type,
        "Authorization": f"AWS {ACCESS_KEY}:{signature}",
        "x-amz-date": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()),
        "x-amz-expires": expires
    }
    
    # 上传文件到TOS
    try:
        # 禁用SSL验证（仅用于测试环境）
        print(f"开始上传文件到TOS: {tos_url}")
        print(f"文件大小: {len(file_content)} bytes")
        print(f"请求头: {headers}")
        
        response = requests.put(
            tos_url,
            data=file_content,
            headers=headers,
            timeout=60,
            verify=False
        )
        
        print(f"TOS上传响应状态码: {response.status_code}")
        print(f"TOS上传响应内容: {response.text}")
        
        if response.status_code != 200:
            print(f"TOS上传失败: {response.status_code} - {response.text}")
            return None
        
        print(f"TOS上传成功，URL: {tos_url}")
        return tos_url
            
    except requests.RequestException as e:
        print(f"HTTPS上传失败: {str(e)}")
        # 尝试使用HTTP协议
        try:
            http_url = tos_url.replace('https://', 'http://')
            print(f"尝试使用HTTP上传: {http_url}")
            
            response = requests.put(
                http_url,
                data=file_content,
                headers=headers,
                timeout=60
            )
            
            print(f"HTTP上传响应状态码: {response.status_code}")
            print(f"HTTP上传响应内容: {response.text}")
            
            if response.status_code != 200:
                print(f"TOS上传失败: {response.status_code} - {response.text}")
                return None
            
            print(f"HTTP上传成功，URL: {http_url}")
            return http_url
                
        except requests.RequestException as e2:
            print(f"HTTP上传也失败: {str(e2)}")
            return None

# 测试TOS上传
if __name__ == "__main__":
    # 测试文件路径
    test_file = "test.mp3"
    
    # 上传文件到TOS
    tos_url = upload_to_tos(test_file)
    
    if tos_url:
        print(f"TOS上传成功，URL: {tos_url}")
    else:
        print("TOS上传失败")