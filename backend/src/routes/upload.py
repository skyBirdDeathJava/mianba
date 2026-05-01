from fastapi import APIRouter, UploadFile, File, HTTPException
import os
import shutil
import uuid
from dotenv import load_dotenv

router = APIRouter()

# 加载环境变量
load_dotenv()

# 获取临时文件存储目录
TEMP_DIR = os.getenv("TEMP_DIR", "./temp")

# 确保临时目录存在
os.makedirs(TEMP_DIR, exist_ok=True)

@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    # 验证文件类型
    allowed_extensions = [".mp3", ".mp4", ".m4a", ".aac", ".wav", ".amr", ".avi", ".aiff", ".flac", ".flv", ".mkv", ".mpeg", ".ogg", ".opus", ".webm", ".wma", ".wmv"]
    file_extension = os.path.splitext(file.filename)[1].lower()
    
    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="不支持的文件格式，仅支持mp3、m4a、aac、wav、flac等主流音频格式")
    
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