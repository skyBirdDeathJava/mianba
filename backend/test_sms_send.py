import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

sys.path.insert(0, 'e:\\trae_project\\mianba\\backend')

print("=" * 60)
print("测试发送验证码接口")
print("=" * 60)

# 测试导入
print("\n[1] 测试模块导入...")
try:
    from services.sms_auth_service import send_sms_verify_code, check_sms_verify_code
    print("OK sms_auth_service 导入成功")
except Exception as e:
    print(f"FAIL 导入失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# 测试发送验证码
print("\n[2] 测试发送验证码...")
phone = "13800138000"
print(f"手机号: {phone}")
result = send_sms_verify_code(phone)
print(f"发送结果: {result}")

print("\n" + "=" * 60)
print("测试完成")
print("=" * 60)
