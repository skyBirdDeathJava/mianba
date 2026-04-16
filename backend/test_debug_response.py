import sys
import os
sys.path.insert(0, 'e:\\trae_project\\mianba\\backend')
os.chdir('e:\\trae_project\\mianba\\backend')

print("=" * 70)
print("Debug: response.body attributes")
print("=" * 70)

from services.sms_auth_service import send_sms_verify_code

phone = "13800138008"
print(f"\nTesting phone: {phone}")

# Monkey patch to debug
import alibabacloud_dypnsapi20170525.client as client_module

original_send = client_module.Client.send_sms_verify_code

def debug_send(self, request):
    response = original_send(self, request)
    print(f"\n[DEBUG] Response type: {type(response)}")
    print(f"[DEBUG] Response body type: {type(response.body)}")
    print(f"[DEBUG] Response body: {response.body}")

    # 检查所有属性
    print(f"[DEBUG] dir(response.body): {[x for x in dir(response.body) if not x.startswith('_')]}")

    # 检查 __dict__
    if hasattr(response.body, '__dict__'):
        print(f"[DEBUG] response.body.__dict__: {response.body.__dict__}")

    # 检查是否是dict
    if isinstance(response.body, dict):
        print(f"[DEBUG] response.body IS a dict!")
        print(f"[DEBUG] response.body.get('Code'): {response.body.get('Code')}")
        print(f"[DEBUG] response.body.get('Code', 'NOT_FOUND'): {response.body.get('Code', 'NOT_FOUND')}")
    else:
        print(f"[DEBUG] response.body is NOT a dict, it's: {type(response.body)}")

    return response

client_module.Client.send_sms_verify_code = debug_send

result = send_sms_verify_code(phone)
print(f"\n[Result] {result}")

print("\n" + "=" * 70)
