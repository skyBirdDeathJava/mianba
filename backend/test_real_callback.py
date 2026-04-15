#!/usr/bin/env python3
"""
模拟 ZPay 回调测试
直接测试回调处理逻辑，不依赖服务器
"""
import sys
import os

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.payment_service import process_payment_callback
from config import ZPAY_KEY

def test_real_order_callback():
    """测试真实订单的回调处理"""
    print("=" * 60)
    print("测试真实订单回调")
    print("=" * 60)
    
    # 真实订单号
    order_id = "e2149599-705e-4bcb8e43-8c8f2c46b063"
    
    # 模拟 ZPay 回调参数
    # 注意：这里需要使用真实的回调参数格式
    params = {
        "out_trade_no": order_id,
        "trade_no": "ZPay123456789",
        "money": "9.90",  # 假设订单金额是 9.90
        "trade_status": "TRADE_SUCCESS",
        "pid": "your_pid",  # 替换为真实的 PID
        # 其他可能的参数
    }
    
    # 生成签名
    import hashlib
    sorted_params = sorted(params.items())
    sign_str = "&".join([f"{k}={v}" for k, v in sorted_params if v])
    sign_str += ZPAY_KEY
    sign = hashlib.md5(sign_str.encode("utf-8")).hexdigest()
    params["sign"] = sign
    params["sign_type"] = "MD5"
    
    print(f"测试订单: {order_id}")
    print(f"签名: {sign}")
    
    # 测试回调处理
    print("\n测试回调处理:")
    result = process_payment_callback(params)
    print(f"回调处理结果: {result}")
    
    print("\n=" * 60)
    print("测试完成！")
    print("=" * 60)

if __name__ == "__main__":
    test_real_order_callback()
