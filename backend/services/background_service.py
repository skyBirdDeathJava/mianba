import base64
import os
import time
from config import TEMP_DIR
from database import get_db
from db_operations import insert, update, get_all
from datetime import datetime
import uuid
from services.ocr_service import get_visual_service
from fastapi import HTTPException
try:
    from docx import Document
except ImportError:
    Document = None

def extract_text_from_resume(file_path: str, file_extension: str) -> str:
    if file_extension == '.txt':
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    elif file_extension == '.docx':
        if Document is None:
            raise HTTPException(status_code=500, detail="python-docx未安装，无法处理DOCX文件")
        try:
            doc = Document(file_path)
            full_text = []
            for para in doc.paragraphs:
                full_text.append(para.text)
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        full_text.append(cell.text)
            return '\n'.join(full_text)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"DOCX文件读取失败: {str(e)}")
    elif file_extension in ['.jpg', '.jpeg', '.png', '.pdf']:
        visual_service = get_visual_service()
        if visual_service is None:
            raise HTTPException(status_code=500, detail="OCR服务未初始化，无法识别图片或PDF文件")
        with open(file_path, 'rb') as f:
            img_base64 = base64.b64encode(f.read()).decode('utf-8')
        
        # 重试 2 次，每次等待 2 秒
        max_retries = 2
        resp = None
        for attempt in range(max_retries + 1):
            try:
                resp = visual_service.ocr_normal({"image_base64": img_base64})
                break
            except Exception as e:
                if attempt < max_retries:
                    print(f"[WARN] OCR attempt {attempt+1} failed: {e}, retrying...")
                    time.sleep(2)
                else:
                    raise HTTPException(status_code=500, detail=f"OCR识别超时: {str(e)}")
        
        texts = []
        if isinstance(resp, dict) and resp.get("code") == 10000:
            for line in resp.get("data", {}).get("line_texts", []):
                if line:
                    texts.append(line)
            return "\n".join(texts)
        else:
            raise HTTPException(status_code=500, detail="OCR识别失败")
    return ""

def save_background(user_id: str, doc_type: str, original_filename: str, file_type: str, oss_url: str, extracted_text: str):
    background_id = str(uuid.uuid4())
    with get_db() as conn:
        if doc_type == "resume":
            update(conn, "user_backgrounds", {"is_active": False}, 
                  condition_expr="user_id = %s AND doc_type = %s",
                  condition_values=[user_id, "resume"])
        insert(conn, "user_backgrounds", {
            "background_id": background_id,
            "user_id": user_id,
            "doc_type": doc_type,
            "original_filename": original_filename,
            "file_type": file_type,
            "oss_url": oss_url,
            "extracted_text": extracted_text,
            "text_length": len(extracted_text),
            "is_active": True,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        })
    return background_id

def get_active_backgrounds(user_id: str):
    with get_db() as conn:
        results = get_all(conn, "user_backgrounds", 
                       condition_expr="user_id = %s AND is_active = 1",
                       condition_values=[user_id])
        result = {"resume": "", "projects": []}
        for row in results:
            if row["doc_type"] == "resume":
                result["resume"] = row["extracted_text"]
            elif row["doc_type"] == "project":
                result["projects"].append(row["extracted_text"])
        return result
