import uuid
import hashlib
import requests
from datetime import datetime
from database import get_db
from db_operations import insert, update, get_one, execute_update
from config import ZPAY_PID, ZPAY_KEY, ZPAY_NOTIFY_URL, ZPAY_API_URL, ZPAY_TYPE
from services.quota_service import grant_user_benefits
from services.product_service import get_product

def create_order(user_id: str, _product_type: str, product_id: str, 
                  payment_type: str, client_ip: str = "127.0.0.1", quantity: int = 1):
    """创建订单（_product_type 保留但不使用）
    payment_type: 支付宝：alipay 微信支付：wxpay（必传）
    quantity: 购买数量，默认为1
    """
    product = get_product(product_id)
    if not product:
        return {"success": False, "message": "无效的产品ID"}
    
    order_id = str(uuid.uuid4())
    
    # 计算总价
    total_amount = product["price"] * quantity
    
    with get_db() as conn:
        insert(conn, "orders", {
            "order_id": order_id,
            "user_id": user_id,
            "product_id": product_id,
            "product_type": _product_type,
            "payment_type": payment_type,
            "product_name": product["name"],
            "quantity": quantity,
            "amount": total_amount,
            "status": "pending",
            "client_ip": client_ip,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        })
    
    try:
        params = {
            "pid": ZPAY_PID,
            "type": payment_type,
            "out_trade_no": order_id,
            "money": f"{total_amount:.2f}",
            "name": product["name"],
            "notify_url": ZPAY_NOTIFY_URL,
            "clientip": client_ip
        }
        sign = generate_sign_zpay(params, ZPAY_KEY)
        params["sign"] = sign
        params["sign_type"] = "MD5"
        
        print(f"[INFO] Creating ZPay order: {params}")
        resp = requests.post(ZPAY_API_URL, data=params, timeout=10)
        print(f"[INFO] ZPay response: {resp.text}")
        result = resp.json()
        
        if result.get("code") == 1:
            payurl = result.get("payurl") or result.get("qrcode")
            if payurl:
                qrcode_url = f"https://api.qrserver.com/v1/create-qr-code/?size=200x200&data={payurl}"
                return {
                    "success": True,
                    "order_id": order_id,
                    "pay_url": qrcode_url
                }
        return {"success": False, "message": result.get("msg", "创建支付失败")}
    except Exception as e:
        print(f"[ERROR] create order failed: {e}")
        return {"success": False, "message": "创建订单失败"}

def get_order(order_id: str):
    with get_db() as conn:
        return get_one(conn, "orders", {"order_id": order_id})

def update_order_status(order_id: str, status: str):
    with get_db() as conn:
        update(conn, "orders", {
            "status": status,
            "updated_at": datetime.now()
        }, {"order_id": order_id})

def verify_sign_zpay(params: dict) -> bool:
    sign = params.get("sign", "")
    print(f"[VERIFY] Received sign: {sign}")
    sorted_params = sorted([(k, v) for k, v in params.items() if k not in ["sign", "sign_type"]])
    sign_str = "&".join([f"{k}={v}" for k, v in sorted_params if v])
    sign_str += ZPAY_KEY
    print(f"[VERIFY] decoded sign_str: {sign_str}")
    expected_sign = hashlib.md5(sign_str.encode("utf-8")).hexdigest()
    print(f"[VERIFY] decoded expected: {expected_sign}, received: {sign}")

    # 如果解码后的签名匹配，直接返回
    if expected_sign == sign:
        return True

    return False

def verify_sign_zpay_raw(raw_query_string: str) -> bool:
    """使用原始查询字符串（保留 URL 编码）验证签名"""
    from urllib.parse import parse_qs, urlencode

    # 解析原始查询字符串，保持原始值（不自动解码）
    raw_pairs = raw_query_string.split('&') if raw_query_string else []
    raw_params = {}
    for pair in raw_pairs:
        if '=' in pair:
            k, v = pair.split('=', 1)
            raw_params[k] = v

    sign = raw_params.get("sign", "")
    sorted_raw = sorted([(k, v) for k, v in raw_params.items() if k not in ["sign", "sign_type"]])
    sign_str = "&".join([f"{k}={v}" for k, v in sorted_raw if v])
    sign_str += ZPAY_KEY
    expected_sign = hashlib.md5(sign_str.encode("utf-8")).hexdigest()
    print(f"[VERIFY] raw sign_str: {sign_str}")
    print(f"[VERIFY] raw expected: {expected_sign}, received: {sign}")
    return expected_sign == sign

def generate_sign_zpay(params: dict, key: str) -> str:
    sorted_params = sorted(params.items())
    sign_str = "&".join([f"{k}={v}" for k, v in sorted_params if v])
    sign_str += key
    return hashlib.md5(sign_str.encode("utf-8")).hexdigest()

def process_payment_callback(params: dict, raw_query_string: str = None):
    print(f"[INFO] Received callback params: {params}")
    order_id = params.get("out_trade_no")
    trade_no = params.get("trade_no")
    money = params.get("money")
    trade_status = params.get("trade_status")
    print(f"[INFO] Order: {order_id}, Trade No: {trade_no}, Money: {money}, Status: {trade_status}")

    # 先验签（优先用原始查询字符串，兼容中文参数）
    sign_ok = False
    if raw_query_string:
        sign_ok = verify_sign_zpay_raw(raw_query_string)
    if not sign_ok:
        sign_ok = verify_sign_zpay(params)
    if not sign_ok:
        print(f"[ERROR] Sign verification failed")
        return {"success": False, "message": "签名验证失败"}
    
    if trade_status not in ["TRADE_SUCCESS", "TRADE_FINISHED"]:
        print(f"[ERROR] Trade status not successful: {trade_status}")
        return {"success": False, "message": f"交易未成功: {trade_status}"}
    
    order = get_order(order_id)
    if not order:
        print(f"[ERROR] Order not found: {order_id}")
        return {"success": False, "message": "订单不存在"}
    
    if money is not None:
        callback_amount = float(money)
        order_amount = float(order.get("amount", 0))
        if abs(callback_amount - order_amount) > 0.01:
            print(f"[ERROR] Amount mismatch: callback={callback_amount}, order={order_amount}, order_id={order_id}")
            return {"success": False, "message": "金额不一致"}
    
    # 原子化幂等检查：只有 status='pending' 的订单才能被更新为 'paid'
    # 如果影响行数为0，说明已被其他并发回调处理，无需重复发放
    with get_db() as conn:
        result = execute_update(conn, "UPDATE orders SET status='paid', updated_at=%s WHERE order_id=%s AND status='pending'", [datetime.now(), order_id])
        if result == 0:
            print(f"[INFO] Order already paid (concurrent callback): {order_id}")
            return {"success": True}

    quantity = order.get("quantity", 1)
    grant_user_benefits(order["user_id"], order["product_id"], order_id=order_id, quantity=quantity)
    print(f"[INFO] Payment processed successfully for order: {order_id}, quantity: {quantity}")
    return {"success": True}
