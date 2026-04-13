from services.user_service import get_user_info
from services.tos_service import generate_presigned_url

# 测试获取用户信息
user_id = "user_test"
try:
    user_info = get_user_info(user_id)
    print(f"用户信息: {user_info}")
    
    # 测试生成预签名URL
    if user_info and user_info.get("avatar"):
        avatar_path = user_info["avatar"]
        print(f"头像路径: {avatar_path}")
        
        # 检查是否是完整的URL
        if "?" in avatar_path:
            # 从完整URL中提取对象路径
            avatar_path = avatar_path.split("?")[0].split("/")[-1]
            # 重新构建对象路径
            avatar_path = f"avatar/{avatar_path}"
        
        # 生成预签名URL
        avatar_url = generate_presigned_url(avatar_path)
        print(f"预签名URL: {avatar_url}")
except Exception as e:
    print(f"错误: {e}")
    import traceback
    traceback.print_exc()
