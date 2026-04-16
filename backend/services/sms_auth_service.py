import os
import random
from datetime import datetime, timedelta
import config

# 内存存储验证码（开发模式和降级使用）
dev_sms_codes = {}

# 尝试导入阿里云SDK
try:
    from alibabacloud_dypnsapi20170525.client import Client as DypnsapiClient
    from alibabacloud_tea_openapi import models as open_api_models
    from alibabacloud_dypnsapi20170525 import models as dypnsapi_models
    ALIBABA_CLOUD_AVAILABLE = True
except ImportError:
    ALIBABA_CLOUD_AVAILABLE = False
    print("[警告] 阿里云SDK未安装，使用开发模式")

def create_client():
    """初始化阿里云客户端"""
    if not ALIBABA_CLOUD_AVAILABLE:
        return None
    try:
        config_obj = open_api_models.Config(
            access_key_id=config.ALIYUN_ACCESS_KEY_ID,
            access_key_secret=config.ALIYUN_ACCESS_KEY_SECRET,
            endpoint='dypnsapi.aliyuncs.com'
        )
        return DypnsapiClient(config_obj)
    except Exception as e:
        print(f"[错误] 创建阿里云客户端失败: {e}")
        return None

def send_sms_verify_code(phone_number: str) -> bool:
    """
    发送短信验证码
    使用阿里云号码认证服务，失败则降级到开发模式
    """
    # 开发模式降级条件
    use_dev_mode = (not ALIBABA_CLOUD_AVAILABLE or 
                    not config.ALIYUN_ACCESS_KEY_ID or 
                    config.ALIYUN_ACCESS_KEY_ID == "你的AccessKeyId")
    
    if use_dev_mode:
        code = str(random.randint(100000, 999999))
        dev_sms_codes[phone_number] = {
            "code": code,
            "expire_time": datetime.now() + timedelta(minutes=5)
        }
        print(f"[开发模式] 发送验证码到 {phone_number}: {code}")
        return True
    
    client = create_client()
    if client is None:
        print("[错误] 无法创建阿里云客户端")
        return False  # 不要递归，直接返回失败
    
    # 按照阿里云官方文档添加必填参数（SDK 2.0.0 参数）
    request = dypnsapi_models.SendSmsVerifyCodeRequest(
        phone_number=phone_number,
        sign_name=config.ALIYUN_SMS_SIGN_NAME,
        template_code=config.ALIYUN_SMS_TEMPLATE_CODE,
        template_param='{"code":"##code##","min":"5"}',  # 关键：必填参数
        code_type=1,
        code_length=6,                  # 验证码长度
        valid_time=300,  # 5分钟有效期
        interval=60      # 60秒内不能重复发送
    )
    
    try:
        response = client.send_sms_verify_code(request)

        # 打印完整响应对象，便于调试
        print(f"[阿里云完整响应] {response}")
        print(f"[阿里云响应体类型] {type(response.body)}")
        print(f"[阿里云响应体] {response.body}")

        # response.body 是 SendSmsVerifyCodeResponseBody 对象，属性是小写的
        code = getattr(response.body, 'code', 'UNKNOWN')
        message = getattr(response.body, 'message', 'UNKNOWN')
        success = getattr(response.body, 'success', False)

        print(f"[阿里云响应] code={code}, message={message}, success={success}")

        if code == 'OK':
            print(f"[成功] 验证码已发送至 {phone_number}")
            return True
        else:
            print(f"[失败] 阿里云返回错误: {message}")
            return False

    except Exception as e:
        print(f"[异常] 发送验证码异常: {e}")
        import traceback
        traceback.print_exc()
        return False

def check_sms_verify_code(phone_number: str, verify_code: str) -> bool:
    """
    核验用户输入的验证码
    """
    # 开发模式降级条件
    use_dev_mode = (not ALIBABA_CLOUD_AVAILABLE or 
                    not config.ALIYUN_ACCESS_KEY_ID or 
                    config.ALIYUN_ACCESS_KEY_ID == "你的AccessKeyId")
    
    if use_dev_mode:
        if phone_number not in dev_sms_codes:
            print(f"[开发模式] 未找到 {phone_number} 的验证码")
            return False
        code_info = dev_sms_codes[phone_number]
        if datetime.now() > code_info["expire_time"]:
            print(f"[开发模式] 验证码已过期")
            del dev_sms_codes[phone_number]
            return False
        if code_info["code"] != verify_code:
            print(f"[开发模式] 验证码错误: 输入={verify_code}, 正确={code_info['code']}")
            return False
        del dev_sms_codes[phone_number]
        print(f"[开发模式] 验证码校验成功")
        return True
    
    client = create_client()
    if client is None:
        print("[错误] 无法创建阿里云客户端，降级到开发模式")
        return False  # 不要递归，直接返回失败

    request = dypnsapi_models.CheckSmsVerifyCodeRequest(
        phone_number=phone_number,
        verify_code=verify_code
    )
    try:
        response = client.check_sms_verify_code(request)

        # response.body 是 CheckSmsVerifyCodeResponseBody 对象，属性是小写的
        code = getattr(response.body, 'code', 'UNKNOWN')
        message = getattr(response.body, 'message', 'UNKNOWN')
        model = getattr(response.body, 'model', None)
        verify_result = None
        if model:
            verify_result = getattr(model, 'verify_result', None)

        print(f"[阿里云核验] code={code}, message={message}, verify_result={verify_result}")

        if code == 'OK' and verify_result == 'PASS':
            print(f"[成功] 验证码核验通过")
            return True
        else:
            print(f"[失败] 验证码核验失败: {message}")
            return False
    except Exception as e:
        print(f"[异常] 验证码核验异常: {e}")
        import traceback
        traceback.print_exc()
        return False
