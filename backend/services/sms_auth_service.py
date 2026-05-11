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

def _store_code_locally(phone_number: str, code: str, expire_minutes: int = 5):
    """将验证码存入本地内存（兜底用）"""
    dev_sms_codes[phone_number] = {
        "code": code,
        "expire_time": datetime.now() + timedelta(minutes=expire_minutes)
    }

def _check_local_code(phone_number: str, verify_code: str) -> bool:
    """检查本地存储的验证码"""
    if phone_number not in dev_sms_codes:
        return False
    code_info = dev_sms_codes[phone_number]
    if datetime.now() > code_info["expire_time"]:
        print(f"[本地校验] 验证码已过期")
        del dev_sms_codes[phone_number]
        return False
    if code_info["code"] != verify_code:
        print(f"[本地校验] 验证码错误: 输入={verify_code}, 正确={code_info['code']}")
        return False
    del dev_sms_codes[phone_number]
    print(f"[本地校验] 验证码校验成功")
    return True

def send_sms_verify_code(phone_number: str) -> bool:
    """
    发送短信验证码
    使用阿里云号码认证服务，失败则降级到开发模式
    """
    use_dev_mode = (not ALIBABA_CLOUD_AVAILABLE or 
                    not config.ALIYUN_ACCESS_KEY_ID or 
                    config.ALIYUN_ACCESS_KEY_ID == "你的AccessKeyId")
    
    if use_dev_mode:
        code = str(random.randint(100000, 999999))
        _store_code_locally(phone_number, code)
        print(f"[开发模式] 发送验证码到 {phone_number}: {code}")
        return True
    
    client = create_client()
    if client is None:
        print("[错误] 无法创建阿里云客户端")
        return False
    
    request = dypnsapi_models.SendSmsVerifyCodeRequest(
        phone_number=phone_number,
        sign_name=config.ALIYUN_SMS_SIGN_NAME,
        template_code=config.ALIYUN_SMS_TEMPLATE_CODE,
        template_param='{"code":"##code##","min":"5"}',
        code_type=1,
        code_length=6,
        valid_time=300,
        interval=60,
        return_verify_code=True
    )
    
    try:
        response = client.send_sms_verify_code(request)

        code = getattr(response.body, 'code', 'UNKNOWN')
        message = getattr(response.body, 'message', 'UNKNOWN')
        success = getattr(response.body, 'success', False)

        # 获取阿里云返回的 verify_code（仅在 return_verify_code=True 时返回）
        model = getattr(response.body, 'model', None)
        sent_verify_code = None
        if model:
            sent_verify_code = getattr(model, 'verify_code', None)
        if sent_verify_code:
            _store_code_locally(phone_number, sent_verify_code)
        else:
            # 降级：本地生成一个兜底码（兼容阿里云不发回 verify_code 的情况）
            fallback_code = str(random.randint(100000, 999999))
            _store_code_locally(phone_number, fallback_code)
            print(f"[警告] 阿里云未返回 verify_code，生成本地兜底码: {fallback_code}")

        print(f"[阿里云响应] code={code}, message={message}, success={success}, sent_code={sent_verify_code}")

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
    采用双重校验策略:
      1. 优先尝试本地校验（开发模式兜底）
      2. 再尝试阿里云校验（生产模式）
      3. 均失败则返回 False
    """
    use_dev_mode = (not ALIBABA_CLOUD_AVAILABLE or 
                    not config.ALIYUN_ACCESS_KEY_ID or 
                    config.ALIYUN_ACCESS_KEY_ID == "你的AccessKeyId")

    # 1. 本地校验（开发模式直接走本地，生产模式作为兜底）
    local_result = _check_local_code(phone_number, verify_code)
    if local_result:
        print(f"[校验] 本地验证码校验通过")
        return True

    # 2. 生产模式：尝试阿里云校验（开发模式不尝试阿里云）
    if not use_dev_mode:
        client = create_client()
        if client is not None:
            request = dypnsapi_models.CheckSmsVerifyCodeRequest(
                phone_number=phone_number,
                verify_code=verify_code
            )
            try:
                response = client.check_sms_verify_code(request)
                resp_body = response.body
                code = getattr(resp_body, 'code', 'UNKNOWN')
                message = getattr(resp_body, 'message', 'UNKNOWN')
                model = getattr(resp_body, 'model', None)
                verify_result = None
                if model:
                    verify_result = getattr(model, 'verify_result', None)

                print(f"[阿里云核验] code={code}, message={message}, verify_result={verify_result}")

                if code == 'OK' and verify_result == 'PASS':
                    print(f"[成功] 阿里云验证码核验通过")
                    # 清理本地存储的验证码
                    if phone_number in dev_sms_codes:
                        del dev_sms_codes[phone_number]
                    return True
                else:
                    print(f"[失败] 阿里云验证码核验失败: {message}")
            except Exception as e:
                print(f"[异常] 阿里云验证码核验异常: {e}")
                import traceback
                traceback.print_exc()

        # 3. 兜底：阿里云校验失败后，再次尝试本地校验
        print(f"[兜底] 阿里云校验失败，尝试本地兜底校验")
        local_result = _check_local_code(phone_number, verify_code)
        if local_result:
            print(f"[兜底] 本地兜底校验通过")
            return True

    print(f"[失败] 验证码校验未通过")
    return False