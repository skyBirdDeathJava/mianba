import os
from dotenv import load_dotenv

load_dotenv()

# JWT
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")

# AES-256-GCM 手机号加密密钥（生产环境务必修改）
ENCRYPTION_KEY = os.getenv("PHONE_ENCRYPTION_KEY", "")

# 作者手机号（用于后台回复权限校验）
AUTHOR_PHONE = os.getenv("AUTHOR_PHONE", "")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

# 火山引擎 ASR（标准版）
APP_ID = os.getenv("VOLCENGINE_APP_ID")
ACCESS_KEY = os.getenv("VOLCENGINE_ACCESS_KEY")
SECRET_KEY_VOLC = os.getenv("VOLCENGINE_SECRET_KEY")
SUBMIT_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/submit"
QUERY_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/query"
RESOURCE_ID = "volc.seedasr.auc"

# 火山引擎 ASR（大模型极速版）
FAST_ASR_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/recognize/flash"
FAST_ASR_RESOURCE_ID = "volc.bigasr.auc_turbo"

# 阿里云 OSS
OSS_ACCESS_KEY_ID = os.getenv("OSS_ACCESS_KEY_ID", "")
OSS_ACCESS_KEY_SECRET = os.getenv("OSS_ACCESS_KEY_SECRET", "")
OSS_BUCKET = os.getenv("OSS_BUCKET", "")
OSS_ENDPOINT = os.getenv("OSS_ENDPOINT", "")
OSS_ACCEL_ENDPOINT = os.getenv("OSS_ACCEL_ENDPOINT", "https://oss-accelerate.aliyuncs.com")

# 火山引擎 OCR（VisualService）
VISUAL_AK = os.getenv("VOLCENGINE_VISUAL_AK")
VISUAL_SK = os.getenv("VOLCENGINE_VISUAL_SK")

# 火山引擎通用 AK/SK（用于 ASR/方舟等服务）
AK = os.getenv("VOLCENGINE_ACCESS_KEY")
SK = os.getenv("VOLCENGINE_SECRET_KEY")

# 豆包大模型
ARK_API_KEY = os.getenv("ARK_API_KEY")
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
ARK_MODEL = "doubao-seed-2-0-lite-260215"

# 通义千问
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY")
DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
QWEN_MODEL = "qwen-long"

# Embedding（个人知识库 RAG；默认 DashScope text-embedding-v3，备选 Ark doubao-embedding）
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "dashscope")  # dashscope | ark
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "1024"))
EMBEDDING_BATCH = 10  # DashScope 单次最多 10 条输入

# DeepSeek-V3（通过火山方舟访问，复用 ARK_API_KEY）
DEEPSEEK_MODEL = "deepseek-v3-2-251201"

# DeepSeek V4 Flash（直接调用官方API，异步流式）
DEEPSEEK_V4_API_KEY = os.getenv("DEEPSEEK_V4_API_KEY")
DEEPSEEK_V4_BASE_URL = os.getenv("DEEPSEEK_V4_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_V4_MODEL = os.getenv("DEEPSEEK_V4_MODEL", "deepseek-v4-flash")

# 其他
TEMP_DIR = "./temp"
DB_PATH = "mianba.json"

# ZPay 支付配置
ZPAY_PID = os.getenv("ZPAY_PID", "")
ZPAY_KEY = os.getenv("ZPAY_KEY", "")
ZPAY_TYPE = os.getenv("ZPAY_TYPE", "alipay")
ZPAY_API_URL = os.getenv("ZPAY_API_URL", "")
ZPAY_NOTIFY_URL = os.getenv("ZPAY_NOTIFY_URL", "")
ZPAY_RETURN_URL = os.getenv("ZPAY_RETURN_URL", "")

# 会员配置
MEMBERSHIP_LIMITS = {
    "monthly": {"daily_limit": 5, "monthly_limit": 50, "concurrent_limit": 1},
    "annual": {"daily_limit": 8, "monthly_limit": 100, "concurrent_limit": 2},
    "lifetime": {"daily_limit": 10, "monthly_limit": 200, "concurrent_limit": 3}
}

# 阿里云短信服务
ALIYUN_ACCESS_KEY_ID = os.getenv("ALIYUN_ACCESS_KEY_ID", "")
ALIYUN_ACCESS_KEY_SECRET = os.getenv("ALIYUN_ACCESS_KEY_SECRET", "")
ALIYUN_SMS_SIGN_NAME = os.getenv("ALIYUN_SMS_SIGN_NAME", "")
ALIYUN_SMS_TEMPLATE_CODE = os.getenv("ALIYUN_SMS_TEMPLATE_CODE", "")

# TTS 配置（复用火山引擎 ACCESS_KEY，但需确认 TTS 服务已开通）
TTS_ACCESS_KEY = os.getenv("VOLCENGINE_ACCESS_KEY")  # 与 ASR 相同
TTS_RESOURCE_ID = os.getenv("TTS_RESOURCE_ID", "seed-tts-2.0")
TTS_WS_URL = "wss://openspeech.bytedance.com/api/v3/tts/bidirection"

# PostgreSQL 向量数据库配置（个人知识库 RAG）
PG_HOST = os.getenv("PG_HOST", "localhost")
PG_PORT = int(os.getenv("PG_PORT", "5432"))
PG_USER = os.getenv("PG_USER", "postgres")
PG_PASSWORD = os.getenv("PG_PASSWORD", "")
PG_DATABASE = os.getenv("PG_DATABASE", "mianba_kb")