import os
import sys

# 打印当前工作目录
print("当前工作目录:", os.getcwd())

# 尝试加载环境变量
try:
    from dotenv import load_dotenv
    # 加载.env文件
    load_dotenv()
    print(".env文件加载成功")
    
    # 打印环境变量
    print("APP_ID:", os.getenv("VOLCENGINE_APP_ID"))
    print("ACCESS_KEY:", os.getenv("VOLCENGINE_ACCESS_KEY"))
    print("SECRET_KEY:", os.getenv("VOLCENGINE_SECRET_KEY"))
    print("REGION:", os.getenv("VOLCENGINE_REGION"))
    print("PORT:", os.getenv("PORT"))
    print("TEMP_DIR:", os.getenv("TEMP_DIR"))
    
    print("环境变量加载成功!")
except Exception as e:
    print(f"错误: {e}")
    print("环境变量加载失败")
    sys.exit(1)