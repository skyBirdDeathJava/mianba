#!/usr/bin/env python3
"""
测试支付回调处理逻辑
直接测试 payment_service.py 中的函数，不依赖 FastAPI 服务器
"""
import sys
import os

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.payment_service import process_payment_callback, verify_sign_zpay, create_order, get_order
from config import ZPAY_KEY

def test_callback():
    """测试回调处理"""
    print("=" * 60)
    print("测试支付回调处理")
    print("=" * 60)
    
    # 测试参数
    order_id = "test-order-123"
    params = {
        "out_trade_no": order_id,
        "trade_no": "ZPAY_TEST_001",
        "money": "9.90",
        "trade_status": "TRADE_SUCCESS",
        "pid": "test_pid",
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
    
    # 测试签名验证
    print("\n1. 测试签名验证:")
    is_valid = verify_sign_zpay(params)
    print(f"签名验证结果: {'有效' if is_valid else '无效'}")
    
    # 测试回调处理
    print("\n2. 测试回调处理:")
    result = process_payment_callback(params)
    print(f"回调处理结果: {result}")
    
    # 测试 TRADE_FINISHED 状态
    print("\n3. 测试 TRADE_FINISHED 状态:")
    params["trade_status"] = "TRADE_FINISHED"
    # 重新生成签名
    sorted_params = sorted(params.items())
    sign_str = "&".join([f"{k}={v}" for k, v in sorted_params if v])
    sign_str += ZPAY_KEY
    sign = hashlib.md5(sign_str.encode("utf-8")).hexdigest()
    params["sign"] = sign
    
    result = process_payment_callback(params)
    print(f"TRADE_FINISHED 处理结果: {result}")
    
    print("\n=" * 60)
    print("测试完成！")
    print("=" * 60)

if __name__ == "__main__":
    test_callback()
