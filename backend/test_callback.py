#!/usr/bin/env python3
"""
测试 ZPay 回调处理
使用方法：python test_callback.py [order_id]
"""
import sys
import hashlib
from config import ZPAY_KEY

def generate_test_sign(params, key):
    """生成测试签名"""
    sorted_params = sorted(params.items())
    sign_str = "&".join([f"{k}={v}" for k, v in sorted_params if v])
    sign_str += key
    return hashlib.md5(sign_str.encode("utf-8")).hexdigest()

# 测试参数
order_id = sys.argv[1] if len(sys.argv) > 1 else "test-order-123"
params = {
    "out_trade_no": order_id,
    "trade_no": "ZPAY_TEST_001",
    "money": "9.90",
    "trade_status": "TRADE_SUCCESS",
    "pid": "test_pid",
    # 其他可能的参数
}

# 生成签名
sign = generate_test_sign(params, ZPAY_KEY)
params["sign"] = sign
params["sign_type"] = "MD5"

print("=" * 60)
print("ZPay 回调测试参数")
print("=" * 60)
print(f"Order ID: {order_id}")
print(f"\n完整回调参数:")
for k, v in params.items():
    print(f"  {k}: {v}")

print("\n" + "=" * 60)
print("如何测试:")
print("=" * 60)
print("1. 使用 curl 测试本地接口:")
print("   curl -X POST http://localhost:8000/api/payment/callback \\")
print('     -H "Content-Type: application/x-www-form-urlencoded" \\')
for k, v in params.items():
    print(f'     -d "{k}={v}" \\')
print()

print("2. 或者使用穿透域名测试:")
print("   curl -X POST https://null-combination-craps-colleague.trycloudflare.com/api/payment/callback \\")
print('     -H "Content-Type: application/x-www-form-urlencoded" \\')
for k, v in params.items():
    print(f'     -d "{k}={v}" \\')
print()

print("3. 检查服务器日志，应该看到详细的 [CALLBACK]、[INFO]、[VERIFY] 日志")
