import os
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

print("=== 测试TOS SDK ===")
print(f"ACCESS_KEY: {ACCESS_KEY}")
print(f"SECRET_KEY: {SECRET_KEY}")
print(f"TOS_BUCKET: {TOS_BUCKET}")
print(f"TOS_ENDPOINT: {TOS_ENDPOINT}")
print(f"TOS_REGION: {TOS_REGION}")

# 检查TOS SDK是否安装
try:
    import tos
    print("TOS SDK导入成功")
    print(f"TOS SDK版本: {tos.__version__}")
except ImportError as e:
    print(f"TOS SDK导入失败: {e}")
    import traceback
    print(f"异常堆栈: {traceback.format_exc()}")
    exit(1)

# 尝试创建TOS客户端
try:
    client = tos.TosClientV2(
        ak=ACCESS_KEY,
        sk=SECRET_KEY,
        endpoint=TOS_ENDPOINT,
        region=TOS_REGION
    )
    print("TOS客户端创建成功")
except Exception as e:
    print(f"TOS客户端创建失败: {e}")
    import traceback
    print(f"异常堆栈: {traceback.format_exc()}")
    exit(1)

print("=== TOS SDK测试成功 ===")
