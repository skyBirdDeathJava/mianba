from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import os
import shutil
import uuid
import requests
import base64
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

app = FastAPI()

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 火山引擎API配置
APP_ID = "4911368257"
ACCESS_KEY = "qs2Pq9LUSKEXb9ZUabh_A6-TxII1i_Iq"

# 火山引擎API端点
RECOGNIZE_FLASH_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/recognize/flash"

# 临时文件存储目录
TEMP_DIR = "./temp"
os.makedirs(TEMP_DIR, exist_ok=True)

# 调用火山引擎API进行音频识别
def recognize_audio(file_path):
    if not APP_ID or not ACCESS_KEY:
        raise HTTPException(status_code=500, detail="火山引擎API密钥未配置")
    
    # 生成任务ID
    task_id = str(uuid.uuid4())
    print(f"生成的任务ID: {task_id}")
    
    # 读取文件内容并进行Base64编码
    print("读取文件内容并进行Base64编码...")
    try:
        with open(file_path, 'rb') as f:
            file_content = f.read()
        base64_data = base64.b64encode(file_content).decode('utf-8')
        print(f"文件大小: {len(file_content)} bytes")
        print(f"Base64编码后大小: {len(base64_data)} characters")
    except Exception as e:
        print(f"读取文件失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"读取文件失败: {str(e)}")
    
    # 构建请求头
    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": "volc.bigasr.auc_turbo",
        "X-Api-Request-Id": task_id,
        "X-Api-Sequence": "-1",
        "Content-Type": "application/json"
    }
    print(f"请求头: {headers}")
    
    # 构建请求体
    request_body = {
        "audio": {
            "data": base64_data
        },
        "request": {
            "model_name": "bigmodel"
        }
    }
    print(f"请求体大小: {len(str(request_body))} characters")
    
    # 发送请求
    try:
        print(f"开始调用极速版API: {RECOGNIZE_FLASH_ENDPOINT}")
        response = requests.post(
            RECOGNIZE_FLASH_ENDPOINT,
            json=request_body,
            headers=headers,
            timeout=60
        )
        
        print(f"API响应状态码: {response.status_code}")
        print(f"API响应内容: {response.text}")
        print(f"API响应头: {dict(response.headers)}")
        
        # 检查响应状态
        if response.status_code != 200:
            raise HTTPException(status_code=500, detail=f"API调用失败: {response.status_code} - {response.text}")
        
        # 检查响应头
        if 'X-Api-Status-Code' in response.headers:
            status_code = response.headers['X-Api-Status-Code']
            print(f"API状态码: {status_code}")
            if status_code != '20000000':
                error_message = response.headers.get('X-Api-Message', 'Unknown error')
                raise HTTPException(status_code=500, detail=f"API调用失败: {error_message}")
        
        # 解析响应
        result = response.json()
        print(f"API响应结果: {result}")
        
        # 处理识别结果
        if "result" in result:
            result_data = result["result"]
            
            # 处理说话人信息
            if "utterances" in result_data:
                utterances = result_data["utterances"]
                speaker_texts = []
                for utterance in utterances:
                    speaker_id = utterance.get("speaker_id", "未知")
                    text = utterance.get("text", "")
                    speaker_texts.append(f"说话人{speaker_id}: {text}")
                return "\n".join(speaker_texts)
            elif "text" in result_data:
                return result_data["text"]
        
        raise HTTPException(status_code=500, detail="API返回结果格式错误")
            
    except requests.RequestException as e:
        print(f"API调用异常: {str(e)}")
        raise HTTPException(status_code=500, detail=f"API调用失败: {str(e)}")

# 健康检查端点
@app.get("/health")
def health_check():
    return {"status": "ok"}

# 文件上传端点
@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    # 验证文件类型
    allowed_extensions = [".mp3", ".mp4", ".m4a", ".wav"]
    file_extension = os.path.splitext(file.filename)[1].lower()
    
    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="不支持的文件格式，仅支持mp3、mp4、m4a、wav")
    
    # 生成唯一文件名
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(TEMP_DIR, unique_filename)
    
    # 保存文件
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败: {str(e)}")
    
    return {"file_path": file_path, "filename": file.filename}

# 识别端点
@app.get("/api/recognize")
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

# 提供前端页面访问的端点
@app.get("/")
async def serve_frontend():
    # 构建前端页面路径
    frontend_path = os.path.join(os.path.dirname(__file__), "new_index.html")
    
    # 验证文件是否存在
    if not os.path.exists(frontend_path):
        raise HTTPException(status_code=404, detail="前端页面不存在")
    
    # 返回前端页面
    from fastapi.responses import FileResponse
    return FileResponse(frontend_path)

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8001))
    uvicorn.run(app, host="0.0.0.0", port=port)
