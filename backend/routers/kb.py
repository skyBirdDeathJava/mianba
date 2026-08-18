"""个人知识库路由：上传 / 列表 / 删除
遵循方案 docs/个人知识库RAG_P1_实现方案.md §6.3 / §9
"""
import os
import asyncio
from functools import partial

from fastapi import APIRouter, Depends, HTTPException, File, UploadFile, Form
from typing import Optional

from auth import get_current_user
from services.kb_service import ingest_document, list_documents, delete_document
from config import TEMP_DIR

router = APIRouter()
ALLOWED_EXT = {".txt", ".docx", ".pdf", ".jpg", ".jpeg", ".png"}


@router.post("/api/kb/upload")
async def kb_upload(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    company: Optional[str] = Form(None),
    position: Optional[str] = Form(None),
    user: dict = Depends(get_current_user),
):
    """上传文档入库：校验类型 → 临时文件 → 后台线程 ingest → 返回 doc_id"""
    filename = file.filename or "upload"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(400, f"不支持的文件类型：{ext}")
    os.makedirs(TEMP_DIR, exist_ok=True)
    tmp = os.path.join(TEMP_DIR, f"kb_{os.urandom(4).hex()}{ext}")
    try:
        content = await file.read()
        with open(tmp, "wb") as f:
            f.write(content)
        loop = asyncio.get_event_loop()
        # ingest_document(user_id, source_type, source_ref, title, text, file_path, file_ext, company, position, tos_url, original_filename)
        doc_id = await loop.run_in_executor(None, partial(
            ingest_document, user["user_id"], "upload", "", title or filename,
            None, tmp, ext, company, position, "", filename))
        return {"success": True, "doc_id": doc_id, "title": title or filename}
    except Exception as e:
        raise HTTPException(500, f"知识库入库失败：{str(e)}")
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass


@router.get("/api/kb/list")
async def kb_list(user: dict = Depends(get_current_user)):
    return {"success": True, "documents": list_documents(user["user_id"])}


@router.delete("/api/kb/{doc_id}")
async def kb_delete(doc_id: str, user: dict = Depends(get_current_user)):
    if not delete_document(user["user_id"], doc_id):
        raise HTTPException(404, "文档不存在")
    return {"success": True}
