from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import os
import shutil
import uuid

app = FastAPI()

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 临时文件存储目录
TEMP_DIR = "./temp"
os.makedirs(TEMP_DIR, exist_ok=True)

# 健康检查端点
@app.get("/health")
def health_check():
    return {"status": "ok"}

# 文件上传端点
@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    # 验证文件类型
    allowed_extensions = [".mp3", ".mp4", ".m4a"]
    file_extension = os.path.splitext(file.filename)[1].lower()
    
    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="不支持的文件格式，仅支持mp3、mp4、m4a")
    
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

# 简单的识别端点（返回模拟结果）
@app.get("/api/recognize")
async def recognize(file_path: str = Query(...)):
    # 验证文件路径
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")
    
    # 返回模拟结果
    return {"result": "这是一个模拟的识别结果。"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)