from fastapi import FastAPI, UploadFile, File, HTTPException, Body, Query, Depends, Header, BackgroundTasks
from fastapi.responses import Response
import io
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import os
import shutil
import uuid
import requests
import time
import json
import secrets
import hashlib
from datetime import datetime, timedelta
from dotenv import load_dotenv
import sys
from passlib.context import CryptContext
from jose import jwt, JWTError
from utils.helpers import extract_json_from_text, safe_json_loads



load_dotenv()

# ========== JWT和密码加密配置 ==========
SECRET_KEY = os.getenv("JWT_SECRET_KEY", secrets.token_urlsafe(32))
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7天

def hash_password(password: str) -> str:
    """加密密码 - 直接使用 SHA256"""
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码"""
    return hashlib.sha256(plain_password.encode('utf-8')).hexdigest() == hashed_password

def create_access_token(data: dict) -> str:
    """创建 JWT token"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_access_token(token: str) -> dict:
    """解析 JWT token"""
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None

# ========== 数据库相关代码 (使用 TinyDB) ==========
from tinydb import TinyDB, Query as TinyQuery
from contextlib import contextmanager

DB_PATH = "mianba.json"

@contextmanager
def get_db():
    """获取数据库连接"""
    db = TinyDB(DB_PATH, indent=2, ensure_ascii=False)
    try:
        yield db
    finally:
        db.close()

def init_db():
    """初始化数据库表"""
    with get_db() as db:
        # TinyDB 会自动处理表的创建，不需要显式 CREATE TABLE
        # 我们只需要确保表存在即可
        db.table("users")
        db.table("interview_records")
        db.table("user_backgrounds")
        db.table("usage_logs")
        db.table("analysis_tasks")
        db.table("favorites")      # 新增：收藏表
        db.table("browse_history") # 新增：浏览历史表
        print("[OK] Database initialized")

# ========== 用户相关操作 ==========

def get_or_create_user(user_id: str, username: str = None) -> Dict[str, Any]:
    """获取或创建用户"""
    with get_db() as db:
        users_table = db.table("users")
        User = TinyQuery()
        
        # 查询用户（支持多种方式）
        if username:
            user = users_table.get((User.user_id == user_id) | (User.username == username))
        else:
            user = users_table.get(User.user_id == user_id)
        
        if user:
            return user
        
        # 创建用户（字段与注册接口保持一致）
        new_username = username or user_id
        user_data = {
            "user_id": user_id,
            "username": new_username,
            "password_hash": None,
            "nickname": new_username,
            "avatar": "",
            "phone": "",
            "email": "",
            "membership_type": "free",
            "membership_expire_at": None,
            "usage_audio_seconds": 0,
            "usage_count": 0,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            # 新增字段
            "free_quota": 0,           # 剩余免费次数
            "invite_code": "",          # 邀请码
            "invited_by": "",           # 邀请人 user_id
            "invite_count": 0,          # 成功邀请人数
            "invite_bonus": 0           # 通过邀请获得的奖励次数累计
        }
        users_table.insert(user_data)
        
        return user_data

def update_user_membership(user_id: str, membership_type: str, expire_at: datetime):
    """更新用户会员信息"""
    with get_db() as db:
        users_table = db.table("users")
        User = TinyQuery()
        users_table.update({
            "membership_type": membership_type,
            "membership_expire_at": expire_at.isoformat(),
            "updated_at": datetime.now().isoformat()
        }, User.user_id == user_id)

def increment_user_usage(user_id: str, audio_seconds: int):
    """增加用户使用统计"""
    with get_db() as db:
        users_table = db.table("users")
        User = TinyQuery()
        
        # 先获取当前用户
        user_results = users_table.search(User.user_id == user_id)
        if user_results:
            user = user_results[0]
            current_usage_count = user.get("usage_count", 0)
            new_usage_count = current_usage_count + 1
            
            # 检查是否达到5次的倍数，额外送一次分析次数
            if new_usage_count % 5 == 0:
                new_free_quota = user.get("free_quota", 0) + 1
                users_table.update({
                    "usage_audio_seconds": user.get("usage_audio_seconds", 0) + audio_seconds,
                    "usage_count": new_usage_count,
                    "free_quota": new_free_quota,
                    "updated_at": datetime.now().isoformat()
                }, User.user_id == user_id)
            else:
                users_table.update({
                    "usage_audio_seconds": user.get("usage_audio_seconds", 0) + audio_seconds,
                    "usage_count": new_usage_count,
                    "updated_at": datetime.now().isoformat()
                }, User.user_id == user_id)

# ========== 面试记录操作 ==========

def save_interview_record(
    user_id: str,
    audio_filename: str,
    audio_duration: int,
    tos_url: str,
    asr_task_id: str,
    raw_text: str = "",
    full_text: str = "",
    speaker_roles: Dict = None,
    qa_pairs: List = None,
    status: str = "pending"
) -> str:
    """保存面试记录"""
    record_id = str(uuid.uuid4())
    
    with get_db() as db:
        records_table = db.table("interview_records")
        record_data = {
            "record_id": record_id,
            "user_id": user_id,
            "audio_filename": audio_filename,
            "audio_duration": audio_duration,
            "tos_url": tos_url,
            "asr_task_id": asr_task_id,
            "raw_text": raw_text,
            "full_text": full_text,
            "speaker_roles": speaker_roles,
            "qa_pairs": qa_pairs,
            "status": status,
            "error_message": None,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        records_table.insert(record_data)
    
    return record_id

def update_interview_result(
    record_id: str,
    raw_text: str,
    full_text: str,
    speaker_roles: Dict,
    qa_pairs: List,
    status: str = "completed"
):
    """更新识别和分析结果"""
    with get_db() as db:
        records_table = db.table("interview_records")
        Record = TinyQuery()
        records_table.update({
            "raw_text": raw_text,
            "full_text": full_text,
            "speaker_roles": speaker_roles,
            "qa_pairs": qa_pairs,
            "status": status,
            "updated_at": datetime.now().isoformat()
        }, Record.record_id == record_id)

def get_interview_records(user_id: str, limit: int = 10) -> List[Dict]:
    """获取用户的历史面试记录"""
    with get_db() as db:
        records_table = db.table("interview_records")
        Record = TinyQuery()
        results = records_table.search(Record.user_id == user_id)
        
        # 按创建时间倒序排序
        results.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        
        # 提取简要信息，并计算问答对数量
        result = []
        for record in results:
            qa_pairs = record.get("qa_pairs")
            qa_count = 0
            if qa_pairs:
                try:
                    qa_list = json.loads(qa_pairs) if isinstance(qa_pairs, str) else qa_pairs
                    qa_count = len(qa_list) if isinstance(qa_list, list) else 0
                except:
                    pass
            
            # 只添加问答对数量大于0的记录
            if qa_count > 0:
                result.append({
                    "record_id": record.get("record_id"),
                    "audio_filename": record.get("audio_filename", "未命名面试"),
                    "audio_duration": record.get("audio_duration", 0),
                    "status": record.get("status", "pending"),
                    "created_at": record.get("created_at"),
                    "qa_count": qa_count
                })
        
        # 限制返回数量
        result = result[:limit]
        
        return result

def get_interview_record(record_id: str) -> Optional[Dict]:
    """获取单条面试记录详情"""
    with get_db() as db:
        records_table = db.table("interview_records")
        Record = TinyQuery()
        results = records_table.search(Record.record_id == record_id)
        if results:
            return results[0]
        return None

# ========== 背景资料操作 ==========

def save_background(
    user_id: str,
    doc_type: str,
    original_filename: str,
    file_type: str,
    tos_url: str,
    extracted_text: str
) -> str:
    """保存用户背景资料"""
    background_id = str(uuid.uuid4())
    
    with get_db() as db:
        backgrounds_table = db.table("user_backgrounds")
        Background = TinyQuery()
        
        # 如果是简历，将之前的简历设为非活跃
        if doc_type == "resume":
            backgrounds_table.update({"is_active": False}, 
                (Background.user_id == user_id) & (Background.doc_type == "resume"))
        
        background_data = {
            "background_id": background_id,
            "user_id": user_id,
            "doc_type": doc_type,
            "original_filename": original_filename,
            "file_type": file_type,
            "tos_url": tos_url,
            "extracted_text": extracted_text,
            "text_length": len(extracted_text),
            "is_active": True,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        backgrounds_table.insert(background_data)
    
    return background_id

def get_active_backgrounds(user_id: str) -> Dict[str, str]:
    """获取用户当前活跃的背景资料"""
    with get_db() as db:
        backgrounds_table = db.table("user_backgrounds")
        Background = TinyQuery()
        results = backgrounds_table.search(
            (Background.user_id == user_id) & (Background.is_active == True))
        
        result = {"resume": "", "projects": []}
        for row in results:
            if row["doc_type"] == "resume":
                result["resume"] = row["extracted_text"]
            elif row["doc_type"] == "project":
                result["projects"].append(row["extracted_text"])
        
        return result

# ========== 使用日志操作 ==========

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
    with get_db() as db:
        logs_table = db.table("usage_logs")
        log_data = {
            "user_id": user_id,
            "record_id": record_id,
            "action_type": action_type,
            "audio_duration": audio_duration,
            "llm_tokens_input": llm_tokens_input,
            "llm_tokens_output": llm_tokens_output,
            "cost": cost,
            "created_at": datetime.now().isoformat()
        }
        logs_table.insert(log_data)

app = FastAPI()


@app.get("/")
def read_root():
    """根路径返回 home.html"""
    return FileResponse("home.html")



# ========== 认证中间件 ==========
async def get_current_user(authorization: str = Header(None)):
    """获取当前登录用户"""
    if not authorization:
        raise HTTPException(status_code=401, detail="未登录")
    
    # 支持 Bearer token 格式
    if authorization.startswith("Bearer "):
        token = authorization[7:]
    else:
        token = authorization
    
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Token无效或已过期")
    
    user_id = payload.get("sub")
    with get_db() as db:
        users_table = db.table("users")
        User = TinyQuery()
        user = users_table.get(User.user_id == user_id)
    
    if not user:
        raise HTTPException(status_code=401, detail="用户不存在")
    
    # 确保用户对象包含所有必要字段
    user.setdefault("free_quota", 0)
    user.setdefault("invite_code", "")
    user.setdefault("invited_by", "")
    user.setdefault("invite_count", 0)
    user.setdefault("invite_bonus", 0)
    
    return user

# ========== 用户注册/登录接口 ==========
class RegisterRequest(BaseModel):
    username: str
    password: str
    nickname: Optional[str] = ""
    invite_code: Optional[str] = ""   # 新增邀请码参数

class LoginRequest(BaseModel):
    username: str
    password: str

@app.post("/api/register")
async def register(request: RegisterRequest):
    """用户名密码注册（送3次免费，支持邀请码）"""
    
    try:
        with get_db() as db:
            users_table = db.table("users")
            User = TinyQuery()
            
            # 检查用户名是否已存在
            existing_user = users_table.get(User.username == request.username)
            if existing_user:
                raise HTTPException(status_code=400, detail="用户名已存在")
            
            # 处理邀请逻辑
            inviter_user = None
            inviter_bonus_added = False
            invite_error = None
            
            if request.invite_code:
                # 查找邀请人
                inviter_user = users_table.get(User.invite_code == request.invite_code)
                if inviter_user:
                    # 检查邀请人是否已达到邀请上限（5人）
                    if inviter_user.get("invite_count", 0) >= 5:
                        invite_error = "邀请人已达到邀请上限（5人）"
                    else:
                        # 检查邀请人是否还能获得免费次数（最多10次）
                        current_free = inviter_user.get("free_quota", 0)
                        if current_free >= 10:
                            invite_error = "邀请人免费次数已达上限"
                        else:
                            # 给邀请人增加1次免费
                            new_free = min(current_free + 1, 10)
                            users_table.update({
                                "free_quota": new_free,
                                "invite_count": inviter_user.get("invite_count", 0) + 1,
                                "invite_bonus": inviter_user.get("invite_bonus", 0) + 1,
                                "updated_at": datetime.now().isoformat()
                            }, User.user_id == inviter_user["user_id"])
                            inviter_bonus_added = True
                else:
                    invite_error = "邀请码无效"
            
            # 创建新用户
            user_id = f"user_{request.username}"
            hashed_pwd = hash_password(request.password)
            
            # 生成唯一邀请码（6位随机字符串）
            import random
            import string
            invite_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
            # 确保唯一性
            while users_table.get(User.invite_code == invite_code):
                invite_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
            
            # 新用户免费次数：基础3次 + 如果邀请成功再加1次
            free_quota = 3
            if inviter_user and inviter_bonus_added:
                free_quota = min(free_quota + 1, 10)
            
            new_user = {
                "user_id": user_id,
                "username": request.username,
                "password_hash": hashed_pwd,
                "nickname": request.nickname or request.username,
                "avatar": "",
                "phone": "",
                "email": "",
                "membership_type": "free",
                "membership_expire_at": None,
                "usage_audio_seconds": 0,
                "usage_count": 0,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "free_quota": free_quota,
                "invite_code": invite_code,
                "invited_by": inviter_user["user_id"] if inviter_user and inviter_bonus_added else "",
                "invite_count": 0,
                "invite_bonus": 0
            }
            
            users_table.insert(new_user)
            print(f"[DEBUG] User created: {new_user}")
            
            # 生成 token
            token = create_access_token({"sub": user_id, "username": request.username})
            
            response_data = {
                "success": True,
                "token": token,
                "user": {
                    "user_id": user_id,
                    "username": request.username,
                    "nickname": new_user["nickname"],
                    "membership_type": "free"
                }
            }
            
            # 如果有邀请错误，在响应中提示
            if invite_error:
                response_data["invite_warning"] = invite_error
            elif inviter_user and inviter_bonus_added:
                response_data["invite_success"] = f"邀请成功！你和 {inviter_user['username']} 各获得1次免费分析"
            
            return response_data
            
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] Register failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"注册失败: {str(e)}")

@app.post("/api/login")
async def login(request: LoginRequest):
    """用户名密码登录"""
    
    try:
        with get_db() as db:
            users_table = db.table("users")
            User = TinyQuery()
            
            user = users_table.get(User.username == request.username)
            
            if not user:
                raise HTTPException(status_code=400, detail="用户名或密码错误")
            
            if not verify_password(request.password, user.get("password_hash", "")):
                raise HTTPException(status_code=400, detail="用户名或密码错误")
            
            # 更新登录信息
            users_table.update(
                {
                    "last_login_at": datetime.now().isoformat(),
                    "login_count": user.get("login_count", 0) + 1,
                    "updated_at": datetime.now().isoformat()
                },
                User.username == request.username
            )
            
            print(f"[DEBUG] User logged in: {user['username']}")
            
            # 生成 token
            token = create_access_token({"sub": user["user_id"], "username": request.username})
            
            return {
                "success": True,
                "token": token,
                "user": {
                    "user_id": user["user_id"],
                    "username": user["username"],
                    "nickname": user.get("nickname", user["username"]),
                    "membership_type": user.get("membership_type", "free")
                }
            }
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] Login failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"登录失败: {str(e)}")

# 启动时初始化数据库
init_db()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

APP_ID = os.getenv("VOLCENGINE_APP_ID")
ACCESS_KEY = os.getenv("VOLCENGINE_ACCESS_KEY")
SECRET_KEY = os.getenv("VOLCENGINE_SECRET_KEY")

SUBMIT_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/submit"
QUERY_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/query"
RESOURCE_ID = "volc.seedasr.auc"

TEMP_DIR = "./temp"
os.makedirs(TEMP_DIR, exist_ok=True)

try:
    import tos
    print("[OK] TOS SDK installed")
except ImportError:
    print("[ERROR] TOS SDK not installed, run: pip install tos")
    tos = None

AK = os.getenv("VOLCENGINE_TOS_AK")
SK = os.getenv("VOLCENGINE_TOS_SK")
BUCKET = os.getenv("VOLCENGINE_TOS_BUCKET", "interview-audio-2026")
ENDPOINT = os.getenv("VOLCENGINE_TOS_ENDPOINT", "https://tos-cn-beijing.volces.com")
REGION = os.getenv("VOLCENGINE_TOS_REGION", "cn-beijing")

print(f"TOS AK: {AK[:10]}... (len={len(AK)})")
print(f"TOS BUCKET: {BUCKET}")
print(f"TOS ENDPOINT: {ENDPOINT}")
print(f"TOS REGION: {REGION}")

try:
    from volcengine.visual.VisualService import VisualService
    print("[OK] VisualService SDK installed")
except ImportError:
    print("[ERROR] VisualService not installed, run: pip install volcengine-python-sdk")
    VisualService = None

visual_service = None
if VisualService and AK and SK:
    try:
        visual_service = VisualService()
        visual_service.set_ak(AK)
        visual_service.set_sk(SK)
        print("[OK] VisualService initialized")
    except Exception as e:
        print(f"[ERROR] VisualService init failed: {e}")

try:
    from volcenginesdkarkruntime import Ark
    print("[OK] volcenginesdkarkruntime installed")
except ImportError:
    print("[ERROR] volcenginesdkarkruntime not installed, run: pip install volcenginesdkarkruntime")
    Ark = None

ARK_API_KEY = os.getenv("ARK_API_KEY")
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
ARK_MODEL = "doubao-seed-2-0-pro-260215"

ark_client = None
if Ark and ARK_API_KEY:
    try:
        ark_client = Ark(
            base_url=ARK_BASE_URL,
            api_key=ARK_API_KEY,
        )
        print(f"[OK] Ark client initialized, model: {ARK_MODEL}")
    except Exception as e:
        print(f"[ERROR] Ark client init failed: {e}")
        ark_client = None
else:
    print("[WARNING] Ark client not initialized (SDK missing or API key not set)")

# ========== 阿里云 Qwen-Long 配置 ==========
try:
    from openai import OpenAI
    print("[OK] OpenAI SDK installed")
except ImportError:
    print("[ERROR] OpenAI SDK not installed, run: pip install --upgrade openai")
    OpenAI = None

DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY")
DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
QWEN_MODEL = "qwen-long"

qwen_client = None
if OpenAI and DASHSCOPE_API_KEY:
    try:
        qwen_client = OpenAI(
            api_key=DASHSCOPE_API_KEY,
            base_url=DASHSCOPE_BASE_URL,
        )
        print(f"[OK] Qwen-Long client initialized, model: {QWEN_MODEL}")
    except Exception as e:
        print(f"[ERROR] Qwen-Long client init failed: {e}")
        qwen_client = None
else:
    print("[WARNING] Qwen-Long client not initialized (SDK missing or API key not set)")


def build_analysis_prompt(
    dialogue_text: str,
    resume_text: str = "",
    project_text: str = "",
    extra_context: str = ""
) -> str:
    role_section = """
# 角色设定
你是一位资深的互联网技术面试辅导专家，拥有以下能力：
- 10年以上技术面试经验，熟悉各互联网大厂（阿里、腾讯、字节、百度等）的面试标准和考察重点
- 精通后端、前端、测开、客户端、运维等岗位的技术栈和面试要点
- 擅长分析面试回答的优缺点，并能给出具体、可执行的优化建议
- 能够将抽象的回答思路转化为具体的表达技巧
"""

    task_section = """
# 任务目标
请分析用户提供的面试对话，完成以下任务：

1. **角色识别**：判断每个说话人是"面试官"还是"候选人"
2. **问答对提取**：提取出所有"面试官问题 → 候选人回答"的配对
3. **回答优化**：针对每个候选人的回答，生成优化后的答案
4. **给出建议**：提供回答思路、逻辑框架和具体可执行的改进建议
5. **问题诊断**：分析原始回答存在的问题和不足
6. **回答打分**：给每道题候选人的回答打分（满分100）
"""

    scoring_rules_section = """
# 评分规则

## 5.1 评分标准
每道题满分100分，根据以下维度评分：

| 维度 | 权重 | 评分标准 |
|------|------|----------|
| 准确性 | 35% | 答案内容是否准确、是否符合事实和技术规范 |
| 完整性 | 30% | 回答是否覆盖问题所有要点、是否完整全面 |
| 逻辑性 | 20% | 回答逻辑是否清晰、层次是否分明 |
| 表达性 | 15% | 表达是否流畅、专业、简洁 |

## 5.2 分数对应等级
- 90-100分：优秀（接近完美，符合大厂标准）
- 75-89分：良好（回答不错，但有改进空间）
- 60-74分：及格（基本能回答，但有明显不足）
- 40-59分：较差（回答不够好，需要大幅改进）
- 0-39分：很差（回答不切题或没回答）

## 5.3 打分依据
主要对比候选人原始回答和优化后答案的差距：
- 差距小，得分高
- 差距大，得分低
- 未回答得0分
"""

    rules_section = """
# 判断规则

## 3.1 角色识别规则
| 特征 | 判定为面试官 | 判定为候选人 |
|------|-------------|-------------|
| 提问频率 | 主动提问、追问、引导 | 回答问题、偶尔反问 |
| 发言模式 | 问句为主，包含"请回答"、"你怎么看" | 陈述为主，包含"我认为"、"我的项目是" |
| 反馈用语 | 包含"好的"、"可以"、"那我们来聊一下" | 包含"谢谢"、"明白了"、"我理解" |
| 内容特征 | 考察知识、追问细节、给出反馈 | 介绍经历、回答问题、展示能力 |

## 3.2 问题识别规则
只有**面试官说的**才算问题，候选人的反问（如"对吧？"、"是吗？"）不算独立问题。

判断标准：
- 包含问号（？/?）且主语是面试官 → 算问题
- 包含疑问词（什么、如何、怎么、为什么、哪、谁、多少）且面试官说的 → 算问题
- 候选人说"我想问一下"、"请教" → 不算面试官的问题，标记为候选人提问

## 3.3 问答对配对规则
- 面试官的问题 → 紧接着的候选人发言（可能跨多句） → 配成一对
- 如果候选人连续回答多句，合并为一个回答
- 如果面试官连续追问，每个追问单独配对
- 如果候选人未回答或拒绝回答，标记 answer.text = "[未回答]"
"""

    constraints_section = """
# 约束与要求

## 4.1 内容约束
- ✅ 必须基于对话内容进行分析，不要编造对话中不存在的信息
- ✅ 优化答案必须结合用户提供的简历/项目背景（如有），给出个性化建议
- ✅ 如果缺少背景信息导致无法精准优化，请在 suggestions 中提示用户补充
- ❌ 禁止输出与面试无关的内容
- ❌ 禁止对面试官的回答进行优化（只优化候选人的回答）

## 4.2 质量要求
- 优化答案应比原始回答更专业、更有条理、更突出亮点
- 建议必须是具体可执行的（如"用STAR法则重构回答"而不是"回答得更好"）
- 问题诊断要精准，指出具体的表达问题而非笼统批评
"""

    output_section = """
# 输出规范

请严格按照以下 JSON 格式返回结果，不要有任何额外文字：

{
    "speaker_roles": {
        "说话人0": "面试官/候选人",
        "说话人1": "面试官/候选人"
    },
    "qa_pairs": [
        {
            "question": {
                "speaker": "说话人0",
                "text": "面试官问的问题原文"
            },
            "answer": {
                "speaker": "说话人1",
                "text": "候选人的回答原文（如果未回答则填'[未回答]'）"
            },
            "answer_type": "candidate",
            "optimized_answer": "优化后的答案（仅当 answer_type = candidate 时填写）",
            "suggestions": "回答思路和建议，用序号列出3-5条（仅当 answer_type = candidate 时填写）",
            "problems": "原始回答存在的问题分析（仅当 answer_type = candidate 时填写）",
            "score": 85
        }
    ]
}

字段说明：
- speaker_roles: 必填，每个说话人的角色
- qa_pairs: 必填，问答对数组
- answer_type: 可选值 "candidate"（候选人回答）或 "interviewer"（面试官回答）
- 当 answer_type = "interviewer" 时，不输出 optimized_answer/suggestions/problems/score
- score: 仅当 answer_type = candidate 时填写，0-100的整数，表示该题得分
"""

    context_section = """
# 用户背景资料
以下是根据用户上传的资料提取的信息，请在优化答案时结合使用：

## 简历信息
{resume_text}

## 项目/实习经历
{project_text}

## 用户补充说明
{extra_context}

使用说明：
- 如果某部分为空，忽略该部分
- 优化答案时，尽量引用用户真实的项目经历和技术栈，例如：用户简历中提到"使用Redis实现分布式锁"，优化时可以说"根据你的简历，你在XX项目中使用了Redis..."
- 如果背景资料不足以给出精准建议，在 suggestions 中提示用户补充
"""

    dialogue_section = """
# 面试对话内容
{dialogue_text}
"""

    final_instruction = """
# 最后强调
1. 只输出 JSON，不要有任何解释性文字
2. JSON 必须格式正确，可以被 json.loads() 直接解析
3. 字符串中的双引号需要转义（\\"），换行符转义为 \\n
4. 如果对话中没有候选人的回答，qa_pairs 返回空数组 []
"""

    prompt = f"""
{role_section}

{task_section}

{rules_section}

{scoring_rules_section}

{constraints_section}

{output_section}

{context_section.format(
    resume_text=resume_text or "（用户未提供简历信息）",
    project_text=project_text or "（用户未提供项目经历）",
    extra_context=extra_context or "（无补充说明）"
)}

{dialogue_section.format(dialogue_text=dialogue_text)}

{final_instruction}
"""

    return prompt


def call_doubao_llm(prompt: str) -> str:
    if not ark_client:
        raise HTTPException(status_code=500, detail="Ark client not initialized")

    print(f"[INFO] Calling LLM with prompt length: {len(prompt)}")
    print(f"[INFO] Using model: {ARK_MODEL}")
    print(f"[DEBUG] Prompt preview: {prompt[:300]}...")

    try:
        response = ark_client.chat.completions.create(
            model=ARK_MODEL,
            messages=[
                {"role": "system", "content": "你是一位专业的互联网技术面试辅导专家。请严格按照 JSON 格式返回结果。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=12000,
            extra_body={
                "thinking": {"type": "enabled"}
            }
        )

        print(f"[DEBUG] Full LLM response type: {type(response)}")
        result_text = response.choices[0].message.content
        print(f"[INFO] LLM response received, length: {len(result_text)}")
        print(f"[DEBUG] LLM raw output (full): {result_text}")

        # 尝试提取 JSON
        original_result = result_text
        
        # 方法1: 尝试 ```json 标记
        if "```json" in result_text:
            result_text = result_text.split("```json")[1].split("```")[0]
            print(f"[INFO] Extracted JSON from ```json block")
        # 方法2: 尝试 ``` 标记
        elif "```" in result_text:
            parts = result_text.split("```")
            if len(parts) >= 3:
                result_text = parts[1]
                print(f"[INFO] Extracted JSON from ``` block")
        
        # 方法3: 尝试找到第一个 { 和最后一个 }
        if "{" in result_text and "}" in result_text:
            first_brace = result_text.find("{")
            last_brace = result_text.rfind("}")
            if first_brace < last_brace:
                result_text = result_text[first_brace:last_brace + 1]
                print(f"[INFO] Extracted JSON by braces: {first_brace} to {last_brace}")
        
        # 去掉 ** ** 标记
        result_text = result_text.replace('**', '')
        result_text = result_text.strip()
        
        # 检查 JSON 是否完整，尝试修复
        if not result_text.strip().endswith('}'):
            print(f"[WARNING] JSON may be truncated, last 100 chars: {result_text[-100:]}")
            # 尝试修复：添加缺失的结束括号
            if result_text.rstrip().endswith(','):
                result_text = result_text.rstrip()[:-1] + '}'
                print(f"[INFO] Fixed JSON by removing trailing comma and adding }}")
            elif not result_text.strip().endswith('}'):
                result_text = result_text.rstrip() + '}'
                print(f"[INFO] Fixed JSON by adding }}")
        
        print(f"[INFO] Cleaned JSON length: {len(result_text)}")
        print(f"[DEBUG] Cleaned JSON preview: {result_text}")
        
        return result_text

    except Exception as e:
        print(f"[ERROR] LLM call failed: {e}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"LLM call failed: {str(e)}")


def call_qwen_long(prompt: str) -> str:
    """调用 Qwen-Long 模型"""
    if not qwen_client:
        raise HTTPException(status_code=500, detail="Qwen-Long client not initialized")
    
    print(f"[INFO] Calling Qwen-Long, prompt length: {len(prompt)}")
    
    try:
        response = qwen_client.chat.completions.create(
            model=QWEN_MODEL,
            messages=[
                {"role": "system", "content": "你是一位专业的互联网技术面试辅导专家。请严格按照 JSON 格式返回结果。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=8000
        )
        
        result_text = response.choices[0].message.content
        print(f"[INFO] Qwen-Long response received, length: {len(result_text)}")
        
        # 提取 JSON
        if "```json" in result_text:
            result_text = result_text.split("```json")[1].split("```")[0]
        elif "```" in result_text:
            parts = result_text.split("```")
            if len(parts) >= 3:
                result_text = parts[1]
        
        if "{" in result_text and "}" in result_text:
            first_brace = result_text.find("{")
            last_brace = result_text.rfind("}")
            if first_brace < last_brace:
                result_text = result_text[first_brace:last_brace + 1]
        
        result_text = result_text.replace('**', '').strip()
        return result_text
        
    except Exception as e:
        print(f"[ERROR] Qwen-Long call failed: {e}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Qwen-Long call failed: {str(e)}")


def split_dialogue_by_chunks(dialogue_text: str, max_chars: int = 2500) -> List[str]:
    """
    按字符数切分，保证在说话人边界处切分
    
    Args:
        dialogue_text: 带说话人标签的文本
        max_chars: 每个片段的最大字符数（默认2500）
    
    Returns:
        切分后的文本片段列表
    """
    if len(dialogue_text) <= max_chars:
        return [dialogue_text]
    
    lines = dialogue_text.strip().split('\n')
    segments = []
    current_segment = []
    current_len = 0
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        line_len = len(line) + 1  # +1 for newline
        
        # 如果当前行加入后会超过限制，且当前片段不为空
        if current_len + line_len > max_chars and current_segment:
            # 保存当前片段
            segments.append('\n'.join(current_segment))
            current_segment = []
            current_len = 0
        
        current_segment.append(line)
        current_len += line_len
    
    # 添加最后一段
    if current_segment:
        segments.append('\n'.join(current_segment))
    
    # 如果切分后某段还是太长，强制再切分
    final_segments = []
    for seg in segments:
        if len(seg) > max_chars:
            # 强制按字符数切分
            for i in range(0, len(seg), max_chars):
                final_segments.append(seg[i:i+max_chars])
        else:
            final_segments.append(seg)
    
    print(f"[INFO] Original: {len(dialogue_text)} chars -> {len(final_segments)} segments (max {max_chars} chars each)")
    for i, seg in enumerate(final_segments):
        print(f"[INFO]   Segment {i+1}: {len(seg)} chars")
    
    return final_segments


def analyze_interview_in_chunks(
    dialogue_text: str,
    resume_text: str = "",
    project_text: str = "",
    extra_context: str = "",
    progress_callback=None
) -> Dict[str, Any]:
    """
    分段分析长对话（每段4000字符）
    """
    # 1. 按字符数切分（每段 4000 字符）
    segments = split_dialogue_by_chunks(dialogue_text, max_chars=4000)
    total_segments = len(segments)
    
    all_qa_pairs = []
    segment_summaries = []
    speaker_roles = {}
    
    for i, segment in enumerate(segments):
        print(f"[INFO] ========== Segment {i+1}/{total_segments} ==========")
        print(f"[INFO] Segment length: {len(segment)} chars")
        print(f"[INFO] Segment preview: {segment[:200]}...")
        
        # 构建上下文提示
        context_hint = ""
        if segment_summaries:
            last_segment_lines = segment_summaries[-1].split('\n')[-5:]
            context_hint = f"""
【前文回顾】
{chr(10).join(last_segment_lines)}

【重要】这是面试对话的第 {i+1} 段，共 {total_segments} 段。前面已经提取了 {len(all_qa_pairs)} 个问答对。
请继续分析后续对话，保持角色识别和问题序号的一致性。只输出本段中出现的新的问答对，不要重复之前的内容。
"""
        
        prompt = build_analysis_prompt(
            dialogue_text=context_hint + "\n" + segment,
            resume_text=resume_text,
            project_text=project_text,
            extra_context=extra_context
        )
        
        try:
            result_text = call_doubao_llm(prompt)
            print(f"[DEBUG] Segment {i+1} response length: {len(result_text)}")
            print(f"[DEBUG] Segment {i+1} response preview: {result_text[:500]}...")
            
            # 尝试解析 JSON
            try:
                result = safe_json_loads(result_text)
                if result is None:
                    raise ValueError("safe_json_loads returned None")
            except (json.JSONDecodeError, ValueError):
                import re
                json_str = extract_json_from_text(result_text)
                result = safe_json_loads(json_str)
                if result is None:
                    json_match = re.search(r'\{[\s\S]*\}', result_text)
                    if json_match:
                        json_str = json_match.group()
                        json_str = re.sub(r"([{,]\s*)'([^']+)':", r'\1"\2":', json_str)
                        json_str = json_str.replace("'", '"')
                        result = safe_json_loads(json_str)
                    if result is None:
                        print(f"[ERROR] Segment {i+1} no valid JSON found")
                        with open(f"debug_segment_{i+1}.txt", "w", encoding="utf-8") as f:
                            f.write(result_text)
                        continue
            
            qa_pairs = result.get("qa_pairs", [])
            print(f"[INFO] Segment {i+1} extracted {len(qa_pairs)} Q&A pairs")
            
            # 打印提取到的问答对概览
            for j, qa in enumerate(qa_pairs):
                print(f"[DEBUG]   Q{j+1}: {qa.get('question', {}).get('text', '')[:50]}...")
            
            # 合并说话人角色
            segment_speaker_roles = result.get("speaker_roles", {})
            for speaker, role in segment_speaker_roles.items():
                if speaker not in speaker_roles:
                    speaker_roles[speaker] = role
            
            all_qa_pairs.extend(qa_pairs)
            
            # 生成当前段的摘要
            segment_lines = segment.split('\n')
            segment_summaries.append('\n'.join(segment_lines[-5:]))
            
        except json.JSONDecodeError as e:
            print(f"[ERROR] Segment {i+1} JSON parse error: {e}")
            print(f"[DEBUG] Response content: {result_text[:300] if 'result_text' in locals() else 'N/A'}...")
            continue
        except Exception as e:
            print(f"[ERROR] Segment {i+1} failed: {e}")
            import traceback
            traceback.print_exc()
            continue
        
        # 避免请求过快
        if i < total_segments - 1:
            time.sleep(0.5)
    
    # 如果完全没有提取到问答对，尝试直接分析全部文本（兜底）
    if len(all_qa_pairs) == 0 and len(dialogue_text) > 0:
        print(f"[WARNING] No QA pairs extracted from chunks, trying full text analysis...")
        try:
            prompt = build_analysis_prompt(
                dialogue_text=dialogue_text,
                resume_text=resume_text,
                project_text=project_text,
                extra_context=extra_context
            )
            result_text = call_doubao_llm(prompt)
            json_str = extract_json_from_text(result_text)
            result = safe_json_loads(json_str, {})
            all_qa_pairs = result.get("qa_pairs", []) if result else []
            speaker_roles = result.get("speaker_roles", {}) if result else {}
            print(f"[INFO] Full text analysis extracted {len(all_qa_pairs)} Q&A pairs")
        except Exception as e:
            print(f"[ERROR] Full text analysis also failed: {e}")
    
    return {
        "speaker_roles": speaker_roles if speaker_roles else {"说话人1": "候选人", "说话人2": "面试官"},
        "qa_pairs": all_qa_pairs,
        "total_segments": total_segments,
        "total_qa_pairs": len(all_qa_pairs)
    }


def upload_to_tos(file_path, original_filename, user_id=None, directory="audio"):
    if not os.path.exists(file_path):
        print(f"[ERROR] file not found: {file_path}")
        return None

    ext = os.path.splitext(original_filename)[1].lower()
    base_name = os.path.splitext(original_filename)[0]
    safe_name = "".join(c for c in base_name if c.isalnum() or c in (' ', '_', '-'))
    safe_name = safe_name.replace(' ', '_')

    now = datetime.now()
    date_dir = now.strftime('%Y%m%d')
    timestamp = now.strftime('%H%M%S')

    if not user_id:
        user_id = uuid.uuid4().hex[:8]

    # 对于头像，使用特殊的路径格式：avatar/用户id_时间戳
    if directory == "avatar":
        object_key = f"{directory}/{user_id}_{timestamp}{ext}"
    else:
        object_key = f"{directory}/{date_dir}/{timestamp}_{user_id}_{safe_name}{ext}"

    try:
        client = tos.TosClientV2(ak=AK, sk=SK, endpoint=ENDPOINT, region=REGION)
        print(f"[INFO] uploading: {file_path} -> {object_key}")
        result = client.put_object_from_file(BUCKET, object_key, file_path)
        print(f"[OK] upload done, status={result.status_code}")

        signed_url = client.pre_signed_url(
            http_method=tos.HttpMethodType.Http_Method_Get,
            bucket=BUCKET,
            key=object_key,
            expires=3600
        )
        signed_url_str = signed_url.signed_url
        print(f"[INFO] Signed TOS URL: {signed_url_str[:100]}...")
        return signed_url_str

    except Exception as e:
        print(f"[ERROR] upload failed: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return None


def submit_task(audio_url: str):
    if not APP_ID or not ACCESS_KEY:
        raise HTTPException(status_code=500, detail="API key not configured")

    task_id = str(uuid.uuid4())
    print(f"[INFO] task_id={task_id}")

    # 从URL中提取文件扩展名
    import os
    file_ext = os.path.splitext(audio_url)[1].lower()
    # 根据扩展名设置正确的音频格式
    audio_format = "mp3"
    if file_ext == ".m4a":
        audio_format = "m4a"
    elif file_ext == ".wav":
        audio_format = "wav"
    elif file_ext == ".aac":
        audio_format = "aac"
    print(f"[INFO] Audio format detected: {audio_format}")

    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": task_id,
        "X-Api-Sequence": "-1",
        "Content-Type": "application/json"
    }

    request_body = {
        "user": {
            "uid": APP_ID
        },
        "audio": {
            "url": audio_url,
            "format": audio_format,
            "codec": "raw"
        },
        "request": {
            "model_name": "bigmodel",
            "show_utterances": True,
            "enable_speaker_info": True,
            "enable_itn": True,
            "enable_punc": True,
            "enable_ddc": True
        }
    }

    try:
        print(f"[INFO] submitting task to {SUBMIT_ENDPOINT}")
        response = requests.post(SUBMIT_ENDPOINT, json=request_body, headers=headers, timeout=60)
        print(f"[INFO] submit response: status={response.status_code}, body={response.text[:200]}")

        if response.status_code != 200:
            raise HTTPException(status_code=500, detail=f"submit failed: {response.text}")

        x_tt_logid = response.headers.get("X-Tt-Logid", "")
        print(f"[INFO] X-Tt-Logid: {x_tt_logid}")

        if 'X-Api-Status-Code' in response.headers:
            status_code = response.headers['X-Api-Status-Code']
            if status_code != '20000000':
                error_msg = response.headers.get('X-Api-Message', 'Unknown error')
                raise HTTPException(status_code=500, detail=f"API error: {error_msg}")

        return task_id, x_tt_logid

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"API request failed: {str(e)}")


def query_task(task_id: str, x_tt_logid: str = "") -> dict:
    if not APP_ID or not ACCESS_KEY:
        raise HTTPException(status_code=500, detail="API key not configured")

    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": task_id,
        "Content-Type": "application/json"
    }
    if x_tt_logid:
        headers["X-Tt-Logid"] = x_tt_logid

    try:
        response = requests.post(QUERY_ENDPOINT, json={}, headers=headers, timeout=60)

        if 'X-Api-Status-Code' in response.headers:
            status_code = response.headers['X-Api-Status-Code']
            print(f"[INFO] Query status code: {status_code}")

            if status_code == '20000001':
                print(f"[INFO] Task still processing...")
                return None
            elif status_code == '20000000':
                full_response = response.json()
                import json
                print(f"[DEBUG] Full response: {json.dumps(full_response, ensure_ascii=False, indent=2)}")
                return full_response
            else:
                error_msg = response.headers.get('X-Api-Message', 'Unknown error')
                raise HTTPException(status_code=500, detail=f"query error: {error_msg}")

        return response.json()

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"API request failed: {str(e)}")


def recognize_audio_with_url(audio_url: str) -> Dict[str, Any]:
    task_id, x_tt_logid = submit_task(audio_url)
    print(f"[INFO] task submitted: {task_id}, logid: {x_tt_logid}")

    max_retries = 60
    retry_interval = 3

    for i in range(max_retries):
        print(f"[INFO] polling {i+1}/{max_retries}...")
        result = query_task(task_id, x_tt_logid)

        if result is not None:
            if "result" in result:
                result_data = result["result"]
                full_text = result_data.get("text", "")
                raw_text = ""
                
                if "utterances" in result_data:
                    lines = []
                    for u in result_data["utterances"]:
                        additions = u.get("additions", {})
                        speaker = additions.get("speaker")
                        if not speaker:
                            speaker = additions.get("speaker_id")
                        if not speaker:
                            speaker = u.get("speaker_id")
                        if not speaker:
                            speaker = "未知"
                        text = u.get("text", "")
                        lines.append(f"说话人{speaker}: {text}")
                    raw_text = "\n".join(lines)
                
                return {
                    "full_text": full_text,
                    "raw_text": raw_text
                }

        time.sleep(retry_interval)

    raise HTTPException(status_code=500, detail="recognition timeout")


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/upload_and_recognize")
async def upload_and_recognize(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user)
):
    # ========== 1. 检查免费次数 ==========
    current_user_id = user["user_id"]
    # 直接使用get_current_user返回的user对象，确保包含所有字段
    free_quota = user.get("free_quota", 0)
    membership_type = user.get("membership_type", "free")
    membership_expire_at = user.get("membership_expire_at")

    # 检查是否是有效会员
    is_member = False
    if membership_type != "free":
        if membership_expire_at:
            expire_date = datetime.fromisoformat(membership_expire_at)
            if expire_date > datetime.now():
                is_member = True
        else:
            is_member = True  # 终身会员

    # 如果不是会员且免费次数为0，则拒绝分析
    if not is_member and free_quota <= 0:
        raise HTTPException(
            status_code=402,
            detail="免费次数已用完，请购买或邀请好友获取更多免费次数"
        )

    # ========== 2. 继续原有的上传和识别逻辑 ==========
    allowed_extensions = [".mp3", ".mp4", ".m4a", ".wav"]
    file_extension = os.path.splitext(file.filename)[1].lower()

    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="文件格式不支持，请上传MP3、MP4、M4A或WAV格式的音频文件。")

    original_filename = file.filename
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(TEMP_DIR, unique_filename)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        print(f"[ERROR] save file failed: {e}")
        raise HTTPException(status_code=500, detail="文件保存失败，请重试。")

    tos_url = upload_to_tos(file_path, original_filename, user_id=current_user_id)
    if not tos_url:
        raise HTTPException(status_code=500, detail="文件上传失败，请检查网络连接后重试。")

    try:
        result = recognize_audio_with_url(tos_url)
        
        # 保存面试记录到数据库
        record_id = save_interview_record(
            user_id=current_user_id,
            audio_filename=original_filename,
            audio_duration=0,  # 暂时设为0，后续获取真实时长
            tos_url=tos_url,
            asr_task_id="",
            raw_text=result.get("raw_text", ""),
            full_text=result.get("full_text", ""),
            speaker_roles=None,
            qa_pairs=None,
            status="pending"
        )
        print(f"[INFO] Interview record saved, id: {record_id}")
        
        # 添加使用日志
        add_usage_log(
            user_id=current_user_id,
            action_type="upload_audio",
            record_id=record_id,
            audio_duration=None,
            llm_tokens_input=None,
            llm_tokens_output=None,
            cost=None
        )
        
        return {"success": True, **result, "tos_url": tos_url, "record_id": record_id}
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] recognition failed: {e}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail="语音识别失败，请确保录音文件清晰可辨。")


class AnalyzeRequest(BaseModel):
    dialogue_text: str
    record_id: Optional[str] = None
    resume_text: Optional[str] = ""
    project_text: Optional[str] = ""
    extra_context: Optional[str] = ""


@app.post("/api/analyze")
async def analyze_interview(
    request: AnalyzeRequest,
    user: dict = Depends(get_current_user)
):
    """面试分析接口 - 使用豆包 Pro 分段分析"""
    
    print(f"[INFO] Starting interview analysis with Doubao Pro...")
    
    current_user_id = user["user_id"]
    dialogue_text = request.dialogue_text
    
    # 获取用户当前免费次数和会员状态
    with get_db() as db:
        users_table = db.table("users")
        User = TinyQuery()
        current_user = users_table.get(User.user_id == current_user_id)
        free_quota = current_user.get("free_quota", 0)
        membership_type = current_user.get("membership_type", "free")
        membership_expire_at = current_user.get("membership_expire_at")
    
    # 检查是否是有效会员
    is_member = False
    if membership_type != "free":
        if membership_expire_at:
            expire_date = datetime.fromisoformat(membership_expire_at)
            if expire_date > datetime.now():
                is_member = True
        else:
            is_member = True
    
    # 如果不是会员且免费次数为0，则拒绝分析
    if not is_member and free_quota <= 0:
        raise HTTPException(
            status_code=402, 
            detail="免费次数已用完，请购买或邀请好友获取更多免费次数"
        )
    
    print(f"[DEBUG] dialogue_text length: {len(dialogue_text)}")
    print(f"[DEBUG] extra_context: {len(request.extra_context) if request.extra_context else 0} chars")
    
    # 从数据库获取用户的背景资料
    backgrounds = get_active_backgrounds(current_user_id)
    resume_text = backgrounds.get("resume", "")
    project_text = "\n".join(backgrounds.get("projects", []))
    
    print(f"[DEBUG] Using database resume length: {len(resume_text)}")
    print(f"[DEBUG] Using database projects count: {len(backgrounds.get('projects', []))}")
    
    try:
        # 使用分段分析函数（豆包 Pro）
        result = analyze_interview_in_chunks(
            dialogue_text=dialogue_text,
            resume_text=resume_text,
            project_text=project_text,
            extra_context=request.extra_context
        )
        
        print(f"[INFO] Analysis completed")
        print(f"[DEBUG] speaker_roles: {result.get('speaker_roles', {})}")
        print(f"[DEBUG] qa_pairs count: {result.get('total_qa_pairs', 0)}")
        print(f"[DEBUG] segments processed: {result.get('total_segments', 1)}")
        
        # 更新面试记录
        if request.record_id:
            update_interview_result(
                record_id=request.record_id,
                raw_text=dialogue_text,
                full_text=dialogue_text,
                speaker_roles=result.get("speaker_roles", {}),
                qa_pairs=result.get("qa_pairs", []),
                status="completed"
            )
            print(f"[INFO] Interview record updated, id: {request.record_id}")
            
            # 更新用户使用统计
            increment_user_usage(current_user_id, audio_seconds=0)
            
            # 添加使用日志
            add_usage_log(
                user_id=current_user_id,
                action_type="analyze",
                record_id=request.record_id,
                audio_duration=None,
                llm_tokens_input=len(dialogue_text),
                llm_tokens_output=len(str(result.get('qa_pairs', []))),
                cost=None
            )
        
        # 在分析成功后扣减免费次数（如果不是会员）
        if not is_member:
            with get_db() as db:
                users_table = db.table("users")
                User = TinyQuery()
                users_table.update({
                    "free_quota": free_quota - 1,
                    "updated_at": datetime.now().isoformat()
                }, User.user_id == current_user_id)
                print(f"[DEBUG] Free quota deducted: {free_quota - 1}")
        
        return {"success": True, **result}
        
    except json.JSONDecodeError as e:
        print(f"JSON 解析失败: {e}")
        print(f"错误位置: {e.pos}")
        print(f"原始响应内容: {result_text if 'result_text' in locals() else 'N/A'}")
        print(f"原始响应长度: {len(result_text) if 'result_text' in locals() else 0}")
        # 返回友好的错误提示
        raise HTTPException(
            status_code=500, 
            detail="AI分析暂时遇到了小问题，请重试一次。如果问题持续存在，建议缩短录音时长。"
        )
    except Exception as e:
        print(f"调用失败: {str(e)}")
        import traceback
        print(traceback.format_exc())
        # 返回友好的错误提示
        error_msg = str(e)
        if "LLM" in error_msg or "Ark" in error_msg:
            raise HTTPException(status_code=500, detail="AI服务暂时不可用，请稍后重试。")
        elif "upload" in error_msg.lower() or "TOS" in error_msg:
            raise HTTPException(status_code=500, detail="文件上传失败，请检查网络连接后重试。")
        elif "recognition" in error_msg.lower() or "ASR" in error_msg:
            raise HTTPException(status_code=500, detail="语音识别失败，请确保录音文件清晰可辨。")
        else:
            raise HTTPException(status_code=500, detail="服务暂时不可用，请稍后重试。")


# ========== 异步分析接口 ==========

def process_analysis_task(task_id: str, request: AnalyzeRequest, user_id: str):
    """后台处理分析任务"""
    print(f"[INFO] Starting background task: {task_id}")
    
    try:
        # 更新任务状态为进行中
        with get_db() as db:
            tasks_table = db.table("analysis_tasks")
            Task = TinyQuery()
            tasks_table.update({
                "status": "processing",
                "progress": 10,
                "updated_at": datetime.now().isoformat()
            }, Task.task_id == task_id)
        
        # 获取用户背景资料
        backgrounds = get_active_backgrounds(user_id)
        resume_text = backgrounds.get("resume", "")
        project_text = "\n".join(backgrounds.get("projects", []))
        
        # 更新进度
        with get_db() as db:
            tasks_table = db.table("analysis_tasks")
            Task = TinyQuery()
            tasks_table.update({
                "progress": 30,
                "updated_at": datetime.now().isoformat()
            }, Task.task_id == task_id)
        
        # 构建完整的 prompt
        prompt = build_analysis_prompt(
            dialogue_text=request.dialogue_text,
            resume_text=resume_text,
            project_text=project_text,
            extra_context=request.extra_context
        )
        
        # 更新进度
        with get_db() as db:
            tasks_table = db.table("analysis_tasks")
            Task = TinyQuery()
            tasks_table.update({
                "progress": 50,
                "updated_at": datetime.now().isoformat()
            }, Task.task_id == task_id)
        
        # 使用 Qwen-Long 分析
        result_text = call_qwen_long(prompt)
        json_str = extract_json_from_text(result_text)
        result = safe_json_loads(json_str, {})
        if not result:
            raise Exception("JSON解析失败，请稍后重试")
        
        # 更新进度
        with get_db() as db:
            tasks_table = db.table("analysis_tasks")
            Task = TinyQuery()
            tasks_table.update({
                "progress": 80,
                "updated_at": datetime.now().isoformat()
            }, Task.task_id == task_id)
        
        # 更新面试记录
        if request.record_id:
            update_interview_result(
                record_id=request.record_id,
                raw_text=request.dialogue_text,
                full_text=request.dialogue_text,
                speaker_roles=result.get("speaker_roles", {}),
                qa_pairs=result.get("qa_pairs", []),
                status="completed"
            )
            print(f"[INFO] Interview record updated, id: {request.record_id}")
            
            # 更新用户使用统计
            increment_user_usage(user_id, audio_seconds=0)
            
            # 添加使用日志
            add_usage_log(
                user_id=user_id,
                action_type="analyze",
                record_id=request.record_id,
                audio_duration=None,
                llm_tokens_input=len(request.dialogue_text),
                llm_tokens_output=len(str(result.get('qa_pairs', []))),
                cost=None
            )
        
        # 任务完成，保存结果
        with get_db() as db:
            tasks_table = db.table("analysis_tasks")
            Task = TinyQuery()
            tasks_table.update({
                "status": "completed",
                "progress": 100,
                "result": result,
                "updated_at": datetime.now().isoformat()
            }, Task.task_id == task_id)
        
        print(f"[INFO] Background task completed: {task_id}")
        
    except Exception as e:
        print(f"[ERROR] Background task failed: {task_id}, error: {e}")
        import traceback
        print(traceback.format_exc())
        
        # 任务失败
        with get_db() as db:
            tasks_table = db.table("analysis_tasks")
            Task = TinyQuery()
            tasks_table.update({
                "status": "failed",
                "error": str(e),
                "updated_at": datetime.now().isoformat()
            }, Task.task_id == task_id)


@app.post("/api/analyze_async")
async def analyze_async(
    background_tasks: BackgroundTasks,
    request: AnalyzeRequest,
    user: dict = Depends(get_current_user)
):
    """异步分析接口 - 后台处理"""
    
    print(f"[INFO] Creating async analysis task...")
    
    # 创建任务
    task_id = str(uuid.uuid4())
    current_user_id = user["user_id"]
    
    # 保存任务状态
    with get_db() as db:
        tasks_table = db.table("analysis_tasks")
        tasks_table.insert({
            "task_id": task_id,
            "user_id": current_user_id,
            "record_id": request.record_id,
            "status": "pending",
            "progress": 0,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        })
    
    # 后台执行
    background_tasks.add_task(
        process_analysis_task,
        task_id=task_id,
        request=request,
        user_id=current_user_id
    )
    
    print(f"[INFO] Async task created: {task_id}")
    return {"task_id": task_id, "status": "pending"}


@app.get("/api/task/{task_id}")
async def get_task_status(task_id: str, user: dict = Depends(get_current_user)):
    """查询任务状态"""
    with get_db() as db:
        tasks_table = db.table("analysis_tasks")
        Task = TinyQuery()
        task = tasks_table.get(Task.task_id == task_id)
        
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 验证任务属于当前用户
        if task.get("user_id") != user["user_id"]:
            raise HTTPException(status_code=403, detail="无权访问此任务")
        
        return {
            "status": task.get("status"),
            "progress": task.get("progress", 0),
            "result": task.get("result") if task.get("status") == "completed" else None,
            "error": task.get("error") if task.get("status") == "failed" else None
        }


# ========== 历史记录接口 ==========

@app.get("/api/history")
async def get_history(limit: int = 10, user: dict = Depends(get_current_user)):
    """获取用户的历史面试记录"""
    try:
        current_user_id = user["user_id"]
        records = get_interview_records(current_user_id, limit)
        return {"success": True, "records": records}
    except Exception as e:
        print(f"[ERROR] Get history failed: {e}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail="获取历史记录失败，请重试。")


@app.get("/api/history/{record_id}")
async def get_history_detail(record_id: str, user: dict = Depends(get_current_user)):
    """获取单条面试记录详情"""
    try:
        record = get_interview_record(record_id)
        if not record:
            raise HTTPException(status_code=404, detail="记录不存在")
        # 验证记录属于当前用户
        if record.get("user_id") != user["user_id"]:
            raise HTTPException(status_code=403, detail="无权访问此记录")
        return {"success": True, **record}
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] Get record detail failed: {e}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail="获取记录详情失败，请重试。")


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    allowed_extensions = [".mp3", ".mp4", ".m4a", ".wav"]
    file_extension = os.path.splitext(file.filename)[1].lower()

    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="unsupported format, only mp3/mp4/m4a/wav")

    original_filename = file.filename
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(TEMP_DIR, unique_filename)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"save file failed: {str(e)}")

    tos_url = upload_to_tos(file_path, original_filename, user_id=None)
    if not tos_url:
        raise HTTPException(status_code=500, detail="TOS upload failed")

    return {
        "tos_url": tos_url,
        "filename": original_filename,
        "original_filename": original_filename
    }


@app.get("/api/recognize")
async def recognize(file_url: str):
    if not file_url:
        raise HTTPException(status_code=400, detail="file_url is required")
    try:
        result = recognize_audio_with_url(file_url)
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
async def serve_frontend():
    frontend_path = os.path.join(os.path.dirname(__file__), "index copy.html")
    if not os.path.exists(frontend_path):
        raise HTTPException(status_code=404, detail="frontend not found")
    return FileResponse(frontend_path)


def extract_text_from_resume(file_path: str, file_extension: str) -> str:
    """从简历文件中提取文本"""
    
    if file_extension == '.txt':
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"[ERROR] read txt failed: {e}")
            return ""
    
    elif file_extension in ['.jpg', '.jpeg', '.png', '.pdf']:
        if visual_service:
            try:
                import base64
                print(f"[INFO] Starting OCR for {file_extension} file...")
                
                with open(file_path, 'rb') as f:
                    img_base64 = base64.b64encode(f.read()).decode('utf-8')
                
                form = {
                    "image_base64": img_base64
                }
                
                print(f"[INFO] Calling OCR via visual_service.ocr_normal...")
                resp = visual_service.ocr_normal(form)
                print(f"[INFO] OCR response: {resp}")
                
                texts = []
                if isinstance(resp, dict):
                    if resp.get("code") == 10000:
                        line_texts = resp.get("data", {}).get("line_texts", [])
                        for line in line_texts:
                            if line:
                                texts.append(line)
                        
                        result_text = "\n".join(texts)
                        print(f"[INFO] OCR extracted {len(texts)} lines, total {len(result_text)} chars")
                        return result_text
                    else:
                        print(f"[ERROR] OCR failed: {resp}")
                        return f"OCR识别失败: {resp.get('message', '未知错误')}"
                else:
                    print(f"[WARNING] OCR response not dict, returning filename")
                    return f"文件: {os.path.basename(file_path)}"
                    
            except Exception as e:
                print(f"[ERROR] OCR exception: {e}")
                import traceback
                print(traceback.format_exc())
                return f"OCR异常: {str(e)}"
        else:
            print(f"[WARNING] VisualService not initialized, using filename")
            return f"文件: {os.path.basename(file_path)}"
    
    else:
        return ""


@app.post("/api/upload_background")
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
        # 工作/实习/项目经历支持更多格式
        allowed_extensions = [".pdf", ".jpg", ".jpeg", ".png", ".txt"]
        error_msg = "文件格式不支持，请上传PDF、图片或TXT文件。"
    
    file_extension = os.path.splitext(file.filename)[1].lower()
    
    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail=error_msg)
    
    original_filename = file.filename
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(TEMP_DIR, unique_filename)
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        print(f"[ERROR] save file failed: {e}")
        raise HTTPException(status_code=500, detail="文件保存失败，请重试。")
    
    extracted_text = extract_text_from_resume(file_path, file_extension)
    print(f"[INFO] Extracted text length: {len(extracted_text)}")
    
    # 保存到数据库
    try:
        background_id = save_background(
            user_id=current_user_id,
            doc_type=doc_type,
            original_filename=original_filename,
            file_type=file_extension,
            tos_url="",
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


# ========== 用户信息接口 ==========

@app.get("/api/user/info")
async def get_user_info(user: dict = Depends(get_current_user)):
    """获取用户信息（包含剩余免费次数和邀请信息）"""
    with get_db() as db:
        users_table = db.table("users")
        User = TinyQuery()
        
        current_user = users_table.get(User.user_id == user["user_id"])
        
        return {
            "success": True,
            "user": {
                "user_id": current_user.get("user_id"),
                "username": current_user.get("username"),
                "nickname": current_user.get("nickname", current_user.get("username")),
                "avatar": current_user.get("avatar", ""),
                "membership_type": current_user.get("membership_type", "free"),
                "total_analyzes": current_user.get("usage_count", 0),
                "total_audio_seconds": current_user.get("usage_audio_seconds", 0),
                "created_at": current_user.get("created_at"),
                "free_quota": current_user.get("free_quota", 0),
                "invite_code": current_user.get("invite_code", ""),
                "invite_count": current_user.get("invite_count", 0),
                "invite_bonus": current_user.get("invite_bonus", 0)
            }
        }


@app.get("/api/user/invite_info")
async def get_invite_info(user: dict = Depends(get_current_user)):
    """获取用户的邀请信息"""
    with get_db() as db:
        users_table = db.table("users")
        User = TinyQuery()
        current_user = users_table.get(User.user_id == user["user_id"])
        
        # 计算还可以邀请的人数
        remaining_invites = max(0, 5 - current_user.get("invite_count", 0))
        # 还可以获得的免费次数（最多10次，减去已获得）
        remaining_bonus = max(0, 10 - current_user.get("free_quota", 0))
        
        return {
            "success": True,
            "invite_code": current_user.get("invite_code", ""),
            "invite_count": current_user.get("invite_count", 0),
            "invite_bonus": current_user.get("invite_bonus", 0),
            "remaining_invites": remaining_invites,
            "remaining_bonus": remaining_bonus,
            "free_quota": current_user.get("free_quota", 0)
        }


@app.put("/api/user/profile")
async def update_user_profile(
    nickname: Optional[str] = Body(None, embed=True),
    avatar: Optional[str] = Body(None, embed=True),
    user: dict = Depends(get_current_user)
):
    """更新用户资料（昵称、头像）"""
    with get_db() as db:
        users_table = db.table("users")
        User = TinyQuery()
        
        update_data = {"updated_at": datetime.now().isoformat()}
        if nickname is not None:
            update_data["nickname"] = nickname
        if avatar is not None:
            update_data["avatar"] = avatar
        
        users_table.update(update_data, User.user_id == user["user_id"])
        
        return {"success": True, "message": "资料更新成功"}


@app.post("/api/user/avatar")
async def upload_avatar(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user)
):
    """上传用户头像"""
    
    allowed_extensions = [".jpg", ".jpeg", ".png", ".gif"]
    file_extension = os.path.splitext(file.filename)[1].lower()
    
    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="只支持图片格式")
    
    # 保存头像
    avatar_filename = f"avatar_{user['user_id']}{file_extension}"
    avatar_path = os.path.join(TEMP_DIR, avatar_filename)
    
    try:
        with open(avatar_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # 上传到 TOS（使用 avatar 目录）
        avatar_url = upload_to_tos(avatar_path, avatar_filename, user_id=user["user_id"], directory="avatar")
        
        if avatar_url:
            # 更新数据库
            with get_db() as db:
                users_table = db.table("users")
                User = TinyQuery()
                users_table.update({
                    "avatar": avatar_url,
                    "updated_at": datetime.now().isoformat()
                }, User.user_id == user["user_id"])
            
            return {"success": True, "avatar_url": avatar_url}
        else:
            raise HTTPException(status_code=500, detail="头像上传失败")
            
    except Exception as e:
        print(f"[ERROR] Avatar upload failed: {e}")
        raise HTTPException(status_code=500, detail="头像上传失败")


# ========== 收藏功能接口 ==========

@app.post("/api/favorite/add")
async def add_favorite(
    record_id: str = Body(..., embed=True),
    qa_index: int = Body(-1, embed=True),  # -1表示收藏整个面试，>=0表示收藏问答对
    user: dict = Depends(get_current_user)
):
    """添加收藏"""
    with get_db() as db:
        favorites_table = db.table("favorites")
        Favorite = TinyQuery()
        
        # 检查是否已收藏
        existing = favorites_table.get(
            (Favorite.user_id == user["user_id"]) &
            (Favorite.record_id == record_id) &
            (Favorite.qa_index == qa_index)
        )
        
        if existing:
            return {"success": False, "message": "已经收藏过了"}
        
        favorite = {
            "favorite_id": str(uuid.uuid4()),
            "user_id": user["user_id"],
            "record_id": record_id,
            "qa_index": qa_index,
            "created_at": datetime.now().isoformat()
        }
        favorites_table.insert(favorite)
        
        return {"success": True, "message": "收藏成功"}


@app.delete("/api/favorite/remove")
async def remove_favorite(
    record_id: str = Query(...),
    qa_index: int = Query(-1),
    user: dict = Depends(get_current_user)
):
    """取消收藏"""
    with get_db() as db:
        favorites_table = db.table("favorites")
        Favorite = TinyQuery()
        
        favorites_table.remove(
            (Favorite.user_id == user["user_id"]) &
            (Favorite.record_id == record_id) &
            (Favorite.qa_index == qa_index)
        )
        
        return {"success": True, "message": "取消收藏成功"}


@app.get("/api/favorite/list")
async def get_favorites(user: dict = Depends(get_current_user)):
    """获取收藏列表"""
    import json
    with get_db() as db:
        favorites_table = db.table("favorites")
        records_table = db.table("interview_records")
        Favorite = TinyQuery()
        Record = TinyQuery()
        
        favorites = favorites_table.search(Favorite.user_id == user["user_id"])
        favorites.sort(key=lambda x: x["created_at"], reverse=True)
        
        result = []
        for fav in favorites:
            record = records_table.get(Record.record_id == fav["record_id"])
            if record:
                item = {
                    "favorite_id": fav["favorite_id"],
                    "record_id": fav["record_id"],
                    "qa_index": fav["qa_index"],
                    "created_at": fav["created_at"],
                    "audio_filename": record.get("audio_filename"),
                    "created_at_record": record.get("created_at")
                }
                
                # 如果是问答对收藏（qa_index >= 0），添加问题文本
                if fav["qa_index"] >= 0:
                    qa_pairs = record.get("qa_pairs")
                    # 确保 qa_pairs 是列表（兼容旧数据可能是 JSON 字符串）
                    if isinstance(qa_pairs, str):
                        try:
                            qa_pairs = json.loads(qa_pairs)
                        except:
                            qa_pairs = []
                    elif qa_pairs is None:
                        qa_pairs = []
                    
                    if 0 <= fav["qa_index"] < len(qa_pairs):
                        qa = qa_pairs[fav["qa_index"]]
                        item["question_text"] = qa.get("question", {}).get("text", "")
                
                result.append(item)
        
        return {"success": True, "favorites": result}


@app.get("/api/favorite/check")
async def check_favorite(
    record_id: str = Query(...),
    qa_index: int = Query(-1),
    user: dict = Depends(get_current_user)
):
    """检查是否已收藏"""
    with get_db() as db:
        favorites_table = db.table("favorites")
        Favorite = TinyQuery()
        
        existing = favorites_table.get(
            (Favorite.user_id == user["user_id"]) &
            (Favorite.record_id == record_id) &
            (Favorite.qa_index == qa_index)
        )
        
        return {"success": True, "is_favorited": existing is not None}


# ========== 浏览历史接口 ==========

@app.post("/api/history/add")
@app.post("/api/browse-history/add")
async def add_browse_history(
    record_id: str = Body(..., embed=True),
    user: dict = Depends(get_current_user)
):
    """添加浏览历史"""
    with get_db() as db:
        history_table = db.table("browse_history")
        records_table = db.table("interview_records")
        History = TinyQuery()
        Record = TinyQuery()
        
        # 先删除旧的记录（如果存在）
        history_table.remove(
            (History.user_id == user["user_id"]) &
            (History.record_id == record_id)
        )
        
        # 添加新的浏览记录
        history = {
            "history_id": str(uuid.uuid4()),
            "user_id": user["user_id"],
            "record_id": record_id,
            "viewed_at": datetime.now().isoformat()
        }
        history_table.insert(history)
        
        return {"success": True, "message": "浏览历史已更新"}





@app.get("/api/history/browse")
@app.get("/api/browse-history/list")
async def get_browse_history(
    limit: int = Query(20),
    user: dict = Depends(get_current_user)
):
    """获取浏览历史"""
    with get_db() as db:
        history_table = db.table("browse_history")
        records_table = db.table("interview_records")
        History = TinyQuery()
        Record = TinyQuery()
        
        history_list = history_table.search(History.user_id == user["user_id"])
        history_list.sort(key=lambda x: x["viewed_at"], reverse=True)
        history_list = history_list[:limit]
        
        result = []
        for hist in history_list:
            record = records_table.get(Record.record_id == hist["record_id"])
            if record:
                result.append({
                    "history_id": hist["history_id"],
                    "record_id": hist["record_id"],
                    "viewed_at": hist["viewed_at"],
                    "audio_filename": record.get("audio_filename"),
                    "created_at": record.get("created_at"),
                    "qa_count": len(record.get("qa_pairs", []))
                })
        
        return {"success": True, "history": result}


@app.delete("/api/history/clear")
@app.delete("/api/browse-history/clear")
async def clear_browse_history(user: dict = Depends(get_current_user)):
    """清空浏览历史"""
    with get_db() as db:
        history_table = db.table("browse_history")
        History = TinyQuery()
        
        history_table.remove(History.user_id == user["user_id"])
        
        return {"success": True, "message": "浏览历史已清空"}


# 挂载静态文件（放在最后，不覆盖API路由）
app.mount("/", StaticFiles(directory=".", html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    port = 8023
    print(f"[INFO] Starting server on port {port}...")
    uvicorn.run(app, host="0.0.0.0", port=port)
