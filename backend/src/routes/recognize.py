from fastapi import APIRouter, HTTPException, Query
import os
import requests
import time
import hmac
import hashlib
import base64
from dotenv import load_dotenv

router = APIRouter()

# 加载环境变量
load_dotenv()

# 火山引擎API配置
APP_ID = os.getenv("VOLCENGINE_APP_ID", "")
ACCESS_KEY = os.getenv("VOLCENGINE_ACCESS_KEY", "")
SECRET_KEY = os.getenv("VOLCENGINE_SECRET_KEY", "")
REGION = os.getenv("VOLCENGINE_REGION", "cn-north-1")

# 火山引擎API端点
API_ENDPOINT = f"https://speech.{REGION}.volces.com/api/v2/asr/transcribe"

# 生成签名
def generate_signature(access_key, secret_key, method, host, uri, params, headers, body):
    # 构建规范化请求字符串
    canonical_request = f"{method}\n{uri}\n{params}\n{headers}\n\n{body}"
    
    # 生成签名
    signature = hmac.new(
        secret_key.encode('utf-8'),
        canonical_request.encode('utf-8'),
        hashlib.sha256
    ).digest()
    
    return base64.b64encode(signature).decode('utf-8')

# 调用火山引擎API进行音频识别
def recognize_audio(file_path):
    if not ACCESS_KEY or not SECRET_KEY:
        raise HTTPException(status_code=500, detail="火山引擎API密钥未配置")
    
    # 读取文件
    try:
        with open(file_path, 'rb') as f:
            file_content = f.read()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件读取失败: {str(e)}")
    
    # 构建请求参数
    params = ""
    headers = {
        "Content-Type": "audio/mpeg",
        "X-Top-Request-Id": str(int(time.time() * 1000)),
        "X-Top-Service": "volcengine.speech.asr",
        "X-Top-Region": REGION,
        "X-Top-Account-Id": "",
        "X-Top-App-Id": APP_ID
    }
    
    # 生成签名
    signature = generate_signature(
        ACCESS_KEY,
        SECRET_KEY,
        "POST",
        f"speech.{REGION}.volces.com",
        "/api/v2/asr/transcribe",
        params,
        "".join([f"{k}:{v}\n" for k, v in sorted(headers.items())]),
        ""
    )
    
    # 添加签名到请求头
    headers["Authorization"] = f"HMAC-SHA256 Credential={ACCESS_KEY}, SignedHeaders={' '.join(sorted(headers.keys()))}, Signature={signature}"
    
    # 发送请求
    try:
        response = requests.post(
            API_ENDPOINT,
            data=file_content,
            headers=headers,
            timeout=60
        )
        
        # 检查响应状态
        if response.status_code != 200:
            raise HTTPException(status_code=500, detail=f"API调用失败: {response.text}")
        
        # 解析响应
        result = response.json()
        
        # 提取识别结果
        if "result" in result and "text" in result["result"]:
            return result["result"]["text"]
        else:
            raise HTTPException(status_code=500, detail="API响应格式错误")
            
    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"API调用失败: {str(e)}")

@router.get("/recognize")
async def recognize(file_path: str = Query(...)):
    # 验证文件路径
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")
    
    # 调用识别函数
    try:
        result = recognize_audio(file_path)
        return {"result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))