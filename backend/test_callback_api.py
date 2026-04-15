#!/usr/bin/env python3
"""
测试回调接口是否支持 GET 请求
"""
import sys
import os

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_get_callback():
    """测试 GET 请求"""
    print("测试 GET 请求...")
    params = {
        "out_trade_no": "test-order-123",
        "trade_no": "ZPAY123",
        "money": "9.90",
        "trade_status": "TRADE_SUCCESS",
        "pid": "test",
        "sign": "test",
        "sign_type": "MD5"
    }
    
    response = client.get("/api/payment/callback", params=params)
    print(f"GET 请求状态码: {response.status_code}")
    print(f"GET 请求响应: {response.text}")
    print(f"GET 请求是否成功: {response.status_code == 200}")


def test_post_callback():
    """测试 POST 请求"""
    print("\n测试 POST 请求...")
    data = {
        "out_trade_no": "test-order-123",
        "trade_no": "ZPAY123",
        "money": "9.90",
        "trade_status": "TRADE_SUCCESS",
        "pid": "test",
        "sign": "test",
        "sign_type": "MD5"
    }
    
    response = client.post("/api/payment/callback", data=data)
    print(f"POST 请求状态码: {response.status_code}")
    print(f"POST 请求响应: {response.text}")
    print(f"POST 请求是否成功: {response.status_code == 200}")

if __name__ == "__main__":
    print("=" * 60)
    print("测试回调接口")
    print("=" * 60)
    test_get_callback()
    test_post_callback()
    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)
