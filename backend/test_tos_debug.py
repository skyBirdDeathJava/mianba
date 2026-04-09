# 直接测试TOS上传功能，添加更多调试信息
import os
import sys
import uuid
from dotenv import load_dotenv

print("Python版本:", sys.version)
print("当前工作目录:", os.getcwd())
print("环境变量PATH:", os.environ.get("PATH", ""))

# 加载环境变量
print("\n加载环境变量...")
load_dotenv()
print("环境变量加载完成")

# 火山引擎API配置
ACCESS_KEY = os.getenv("VOLCENGINE_ACCESS_KEY", "")
SECRET_KEY = os.getenv("VOLCENGINE_SECRET_KEY", "")

# TOS配置
TOS_BUCKET = os.getenv("VOLCENGINE_TOS_BUCKET", "interview-audio-2026")
TOS_ENDPOINT = os.getenv("VOLCENGINE_TOS_ENDPOINT", "tos-cn-beijing.ivolces.com")
TOS_REGION = os.getenv("VOLCENGINE_TOS_REGION", "cn-beijing")

print("\n=== TOS上传测试 ===")
print(f"ACCESS_KEY: {ACCESS_KEY}")
print(f"SECRET_KEY: {SECRET_KEY}")
print(f"TOS_BUCKET: {TOS_BUCKET}")
print(f"TOS_ENDPOINT: {TOS_ENDPOINT}")
print(f"TOS_REGION: {TOS_REGION}")

# 检查TOS SDK是否安装
print("\n检查TOS SDK是否安装...")
try:
    import tos
    print("TOS SDK导入成功")
    print("TOS SDK版本:", getattr(tos, "__version__", "未知"))
    
except ImportError as e:
    print(f"TOS SDK导入失败: {e}")
    import traceback
    print(f"异常堆栈: {traceback.format_exc()}")
    sys.exit(1)

# 尝试创建TOS客户端
print("\n创建TOS客户端...")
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
    sys.exit(1)

# 创建测试文件
print("\n创建测试文件...")
test_file = "test_upload.mp3"
try:
    with open(test_file, 'w') as f:
        f.write("This is a test file for TOS upload")
    print(f"创建测试文件成功: {test_file}")
    print(f"文件大小: {os.path.getsize(test_file)} bytes")
    
except Exception as e:
    print(f"创建测试文件失败: {e}")
    import traceback
    print(f"异常堆栈: {traceback.format_exc()}")
    sys.exit(1)

# 生成对象键
object_key = f"audio/{uuid.uuid4()}.mp3"
print(f"\n生成对象键: {object_key}")

# 尝试上传文件
print("\n开始上传文件...")
try:
    with open(test_file, 'rb') as f:
        result = client.put_object(TOS_BUCKET, object_key, content=f)
    
    print("上传成功!")
    print(f"HTTP状态码: {result.status_code}")
    print(f"请求ID: {result.request_id}")
    print(f"CRC64: {result.hash_crc64_ecma}")
    
    # 生成URL
    tos_url = f"https://{TOS_BUCKET}.{TOS_ENDPOINT}/{object_key}"
    print(f"\nTOS文件URL: {tos_url}")
    
    # 清理测试文件
    os.remove(test_file)
    print(f"\n清理测试文件: {test_file}")
    
    print("\n=== TOS上传测试成功 ===")
    
except Exception as e:
    print(f"上传失败: {e}")
    import traceback
    print(f"异常堆栈: {traceback.format_exc()}")
    
    # 清理测试文件
    if os.path.exists(test_file):
        os.remove(test_file)
        print(f"\n清理测试文件: {test_file}")

print("\n=== 测试结束 ===")
