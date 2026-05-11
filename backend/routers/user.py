from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Query
from auth import get_current_user
from services.user_service import get_user_info, update_user_profile
from services.background_service import save_background, extract_text_from_resume
from services.tos_service import upload_to_oss, generate_presigned_url
from config import TEMP_DIR
import os
import uuid
import shutil
from datetime import datetime, date

router = APIRouter()

@router.get("/api/user/info")
async def user_info(user: dict = Depends(get_current_user)):
    info = get_user_info(user["user_id"])
    if not info:
        raise HTTPException(404, "用户不存在")
    info["avatar"] = ""
    return {"success": True, "user": info}

@router.put("/api/user/profile")
async def update_profile(nickname: str = None, avatar: str = None, user: dict = Depends(get_current_user)):
    update_user_profile(user["user_id"], nickname, avatar)
    return {"success": True, "message": "资料更新成功"}

# @router.post("/api/user/avatar")
# async def upload_avatar(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
#     ext = os.path.splitext(file.filename)[1].lower()
#     if ext not in [".jpg", ".jpeg", ".png", ".gif"]:
#         raise HTTPException(400, "只支持图片格式")
#     avatar_filename = f"avatar_{user['user_id']}{ext}"
#     avatar_path = os.path.join(TEMP_DIR, avatar_filename)
#     with open(avatar_path, "wb") as buffer:
#         buffer.write(await file.read())
#     avatar_object_key = upload_to_oss(avatar_path, avatar_filename, user_id=user["user_id"], directory="avatar")
#     if avatar_object_key:
#         # 存储对象路径，而不是完整的URL
#         update_user_profile(user["user_id"], avatar=avatar_object_key)
#         # 生成预签名URL返回给前端
#         avatar_url = generate_presigned_url(avatar_object_key)
#         if avatar_url:
#             return {"success": True, "avatar_url": avatar_url}
#     raise HTTPException(500, "头像上传失败")

@router.get("/api/user/invite_info")
async def invite_info(user: dict = Depends(get_current_user)):
    info = get_user_info(user["user_id"])
    invite_count = info.get("invite_count", 0)
    invite_bonus = info.get("invite_bonus", 0)

    tiers = [
        {"target": 5, "reward": 1},
        {"target": 10, "reward": 2},
        {"target": 15, "reward": 3},
    ]
    next_tier = None
    for tier in tiers:
        if invite_count < tier["target"]:
            next_tier = tier
            break

    progress_percent = 0
    if next_tier:
        remaining = next_tier["target"] - invite_count
        progress_percent = min(100, int((invite_count / next_tier["target"]) * 100))
    else:
        remaining = 0
        progress_percent = 100

    price_per_review = 9.9
    saved_money = round(invite_bonus * price_per_review, 2)

    return {
        "success": True,
        "invite_code": info.get("invite_code", ""),
        "invite_count": invite_count,
        "invite_bonus": invite_bonus,
        "review_quota": info.get("review_quota", 0),
        "next_tier": {
            "target": next_tier["target"] if next_tier else None,
            "reward": next_tier["reward"] if next_tier else None,
            "remaining": remaining,
            "progress_percent": progress_percent
        } if next_tier else None,
        "saved_money": saved_money
    }

def add_usage_log(
    user_id: str,
    action_type: str,
    record_id: str = None,
    audio_duration: int = None,
    llm_tokens_input: int = None,
    llm_tokens_output: int = None,
    cost: float = None
):
    """添加使用日志"""
    from database import get_db
    from db_operations import insert
    with get_db() as conn:
        details = {}
        if record_id is not None:
            details["record_id"] = record_id
        if audio_duration is not None:
            details["audio_duration"] = audio_duration
        if llm_tokens_input is not None:
            details["llm_tokens_input"] = llm_tokens_input
        if llm_tokens_output is not None:
            details["llm_tokens_output"] = llm_tokens_output
        if cost is not None:
            details["cost"] = cost
        log_data = {
            "user_id": user_id,
            "action": action_type,
            "details": details if details else None,
            "created_at": datetime.now()
        }
        insert(conn, "usage_logs", log_data)

@router.post("/api/upload_background")
async def upload_background(
    file: UploadFile = File(...),
    doc_type: str = Query("resume"),  # resume, project
    user: dict = Depends(get_current_user)
):
    """上传背景资料（简历或项目资料）并提取文本"""
    
    current_user_id = user["user_id"]
    
    # 根据文档类型设置不同的文件格式限制
    if doc_type == "resume":
        # 简历仅支持PDF和图片
        allowed_extensions = [".pdf", ".jpg", ".jpeg", ".png"]
        error_msg = "文件格式不支持，请上传PDF或图片格式的简历。"
    else:
        # 工作/实习/项目经历支持DOCX/图片/TXT格式
        allowed_extensions = [".docx", ".jpg", ".jpeg", ".png", ".txt"]
        error_msg = "文件格式不支持，请上传DOCX/图片/TXT格式文件。"
    
    file_extension = os.path.splitext(file.filename)[1].lower()
    
    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail=error_msg)
    
    original_filename = file.filename
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(TEMP_DIR, unique_filename)
    
    try:
        with open(file_path, "wb") as buffer:
            buffer.write(await file.read())
    except Exception as e:
        print(f"[ERROR] save file failed: {e}")
        raise HTTPException(status_code=500, detail="文件保存失败，请重试。")
    
    try:
        extracted_text = extract_text_from_resume(file_path, file_extension)
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文本提取失败: {str(e)}")
    print(f"[INFO] Extracted text length: {len(extracted_text)}")
    
    # 保存到数据库
    try:
        background_id = save_background(
            user_id=current_user_id,
            doc_type=doc_type,
            original_filename=original_filename,
            file_type=file_extension,
            oss_url="",
            extracted_text=extracted_text
        )
        print(f"[INFO] Background saved to database, id: {background_id}")
        
        # 添加使用日志
        add_usage_log(
            user_id=current_user_id,
            action_type="upload_background",
            record_id=None,
            audio_duration=None,
            llm_tokens_input=None,
            llm_tokens_output=None,
            cost=None
        )
        
    except Exception as e:
        print(f"[ERROR] Save background failed: {e}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail="保存资料失败，请重试。")
    
    return {
        "success": True,
        "extracted_length": len(extracted_text),
        "doc_type": doc_type,
        "preview": extracted_text[:200] if extracted_text else ""
    }

@router.get("/api/user/quotas")
async def get_user_quotas_endpoint(user: dict = Depends(get_current_user)):
    from services.quota_service import get_user_quotas, get_user_membership
    from services.product_service import get_membership_plan
    quotas = get_user_quotas(user["user_id"])
    membership = get_user_membership(user["user_id"])

    review_total = 0
    mock_total = 0
    review_used_daily = 0
    mock_used_daily = 0

    # 检查会员是否有效（未过期）
    is_valid = False
    if membership.get("plan_id"):
        expire_at = membership.get("expire_at")
        if expire_at:
            try:
                if isinstance(expire_at, str):
                    expire_at = datetime.fromisoformat(expire_at.replace("Z", "+00:00"))
                if expire_at >= datetime.now():
                    is_valid = True
            except:
                pass
        else:
            is_valid = True  # 终身会员 expire_at 为 null，始终有效

    if is_valid:
        plan = get_membership_plan(membership["plan_id"])
        if plan:
            review_total = plan.get("review_daily", 0) or 0
            mock_total = plan.get("mock_daily", 0) or 0
            # 每日重置处理
            today = datetime.now().date()
            last_review = membership.get("last_review_date")
            last_mock = membership.get("last_mock_date")
            if isinstance(last_review, str):
                last_review = date.fromisoformat(last_review)
            if isinstance(last_mock, str):
                last_mock = date.fromisoformat(last_mock)
            review_used_daily = membership.get("review_used", 0) if last_review == today else 0
            mock_used_daily = membership.get("mock_used", 0) if last_mock == today else 0

    return {
        "success": True,
        "review_quota": quotas["review_quota"],
        "review_quota_expire": quotas["review_quota_expire"],
        "mock_quota": quotas["mock_quota"],
        "mock_quota_expire": quotas["mock_quota_expire"],
        "membership": {
            "plan_id": membership["plan_id"] if is_valid else None,
            "expire_at": membership["expire_at"],
            "review_used": review_used_daily,
            "mock_used": mock_used_daily,
            "review_total": review_total,
            "mock_total": mock_total
        },
        "usage": {
            "review_used": review_used_daily,
            "mock_used": mock_used_daily
        }
    }

@router.get("/api/user/quotas_detail")
async def get_quotas_detail(user: dict = Depends(get_current_user)):
    from services.quota_service import get_user_quotas_summary, get_user_membership
    from services.product_service import get_membership_plan

    summary = get_user_quotas_summary(user["user_id"])
    membership = get_user_membership(user["user_id"])

    review_left = 0
    mock_left = 0
    review_total = 0
    mock_total = 0

    # 检查会员是否有效（未过期）
    is_valid = False
    if membership["plan_id"]:
        expire_at = membership.get("expire_at")
        if expire_at:
            try:
                if isinstance(expire_at, str):
                    expire_at = datetime.fromisoformat(expire_at.replace("Z", "+00:00"))
                if expire_at >= datetime.now():
                    is_valid = True
            except:
                pass
        else:
            is_valid = True  # 终身会员 expire_at 为 null，始终有效

    if is_valid:
        plan = get_membership_plan(membership["plan_id"])
        if plan:
            review_total = plan.get("review_daily", 0) or 0
            mock_total = plan.get("mock_daily", 0) or 0
            review_left = max(0, review_total - membership.get("review_used", 0))
            mock_left = max(0, mock_total - membership.get("mock_used", 0))

    return {
        "success": True,
        "review_premium": summary["review_premium"],
        "review_basic": summary["review_basic"],
        "mock_premium": summary["mock_premium"],
        "mock_basic": summary["mock_basic"],
        "membership": {
            "plan_id": membership["plan_id"] if is_valid else None,
            "expire_at": membership["expire_at"],
            "review_left": review_left,
            "mock_left": mock_left,
            "review_total": review_total,
            "mock_total": mock_total
        }
    }

@router.get("/api/user/permissions")
async def get_user_permissions(user: dict = Depends(get_current_user)):
    from services.quota_service import has_export_permission, has_copy_permission

    return {
        "success": True,
        "can_export": has_export_permission(user["user_id"]),
        "can_copy": has_copy_permission(user["user_id"])
    }

@router.get("/api/user/quota_items")
async def get_user_quota_items(user: dict = Depends(get_current_user)):
    """获取用户的所有次数包明细（包括复盘和模拟面试）及会员信息"""
    from services.quota_service import get_user_quota_items, get_user_membership
    from services.product_service import get_membership_plan
    items = get_user_quota_items(user["user_id"])
    membership = get_user_membership(user["user_id"])
    membership_info = None

    # 检查会员是否有效（未过期）
    is_valid = False
    if membership.get("plan_id"):
        expire_at = membership.get("expire_at")
        if expire_at:
            try:
                if isinstance(expire_at, str):
                    expire_at = datetime.fromisoformat(expire_at.replace("Z", "+00:00"))
                if expire_at >= datetime.now():
                    is_valid = True
            except:
                pass
        else:
            is_valid = True  # 终身会员 expire_at 为 null，始终有效

    if is_valid:
        plan = get_membership_plan(membership["plan_id"])
        review_total = plan.get("review_daily", 0) or 0 if plan else 0
        mock_total = plan.get("mock_daily", 0) or 0 if plan else 0
        today = datetime.now().date()
        last_review = membership.get("last_review_date")
        last_mock = membership.get("last_mock_date")
        if isinstance(last_review, str):
            last_review = date.fromisoformat(last_review)
        if isinstance(last_mock, str):
            last_mock = date.fromisoformat(last_mock)
        review_used_today = membership.get("review_used", 0) if last_review == today else 0
        mock_used_today = membership.get("mock_used", 0) if last_mock == today else 0
        membership_info = {
            "plan_id": membership["plan_id"],
            "expire_at": membership.get("expire_at"),
            "review_used": review_used_today,
            "mock_used": mock_used_today,
            "review_total": review_total,
            "mock_total": mock_total
        }
    return {"success": True, "items": items, "membership": membership_info}

@router.get("/api/user/stats")
async def get_user_stats(user: dict = Depends(get_current_user)):
    from services.user_service import get_user_stats
    stats = get_user_stats(user["user_id"])
    return {"success": True, **stats}