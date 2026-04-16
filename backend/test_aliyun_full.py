import sys
sys.path.insert(0, 'e:\\trae_project\\mianba\\backend')

print("=" * 60)
print("测试阿里云短信服务")
print("=" * 60)

# 测试导入和SDK状态
print("\n[1] 检查SDK状态...")
try:
    from services.sms_auth_service import ALIBABA_CLOUD_AVAILABLE
    if ALIBABA_CLOUD_AVAILABLE:
        print("OK 阿里云SDK已安装")
    else:
        print("WARN 阿里云SDK未安装，使用开发模式")
except Exception as e:
    print(f"FAIL 检查失败: {e}")

# 测试导入函数
print("\n[2] 导入短信服务函数...")
try:
    from services.sms_auth_service import send_sms_verify_code, check_sms_verify_code
    print("OK 函数导入成功")
except Exception as e:
    print(f"FAIL 导入失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# 测试发送验证码
print("\n[3] 测试发送验证码...")
phone = "13800138000"
print(f"手机号: {phone}")
try:
    result = send_sms_verify_code(phone)
    print(f"发送结果: {result}")
    if result:
        print("OK 验证码发送成功")
    else:
        print("FAIL 验证码发送失败")
except Exception as e:
    print(f"FAIL 发送异常: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 60)
print("测试完成，请查看上方日志")
print("=" * 60)
