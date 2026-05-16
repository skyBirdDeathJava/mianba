from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from auth import get_current_user
from services.payment_service import create_order, get_order, process_payment_callback, generate_sign_zpay
from services.product_service import get_product
from database import get_db
from db_operations import get_all, get_one
from config import ZPAY_PID, ZPAY_KEY, ZPAY_NOTIFY_URL, ZPAY_API_URL, ZPAY_TYPE
import requests

router = APIRouter()

class CreateOrderRequest(BaseModel):
    product_type: str
    product_id: str
    payment_type: str  # 支付宝：alipay 微信支付：wxpay（必传）
    quantity: int = 1  # 购买数量，默认为1

@router.post("/api/create_order")
async def create_order_endpoint(req: CreateOrderRequest, request: Request, user: dict = Depends(get_current_user)):
    client_ip = request.client.host if request.client else "127.0.0.1"
    result = create_order(user["user_id"], req.product_type, req.product_id, req.payment_type, client_ip, req.quantity)
    if not result["success"]:
        raise HTTPException(400, detail=result["message"])
    return result

@router.get("/api/order/{order_id}")
async def get_order_endpoint(order_id: str, user: dict = Depends(get_current_user)):
    order = get_order(order_id)
    if not order:
        raise HTTPException(404, detail="订单不存在")
    if order["user_id"] != user["user_id"]:
        raise HTTPException(403, detail="无权访问此订单")
    return {"success": True, "order": order}

@router.api_route("/api/payment/callback", methods=["GET", "POST"])
async def payment_callback_endpoint(request: Request):
    print(f"[CALLBACK] Received {request.method} request")

    # 获取原始查询字符串用于签名验证（保持 URL 编码原始值，中文不乱码）
    raw_query = request.scope.get("query_string", b"").decode("utf-8", errors="replace")

    # 根据请求方法获取参数
    params = {}
    if request.method == "GET":
        params = dict(request.query_params)
        print(f"[CALLBACK] GET query params: {params}")
    else:
        # POST 请求处理（保留原有逻辑）
        try:
            body = await request.body()
            headers = dict(request.headers)
            print(f"[CALLBACK] Headers: {headers}")
            print(f"[CALLBACK] Raw body: {body.decode() if body else 'empty'}")

            content_type = request.headers.get("content-type", "")
            if "application/x-www-form-urlencoded" in content_type:
                params = dict(await request.form())
                print(f"[CALLBACK] Form params: {params}")
            elif "application/json" in content_type:
                params = await request.json()
                print(f"[CALLBACK] JSON params: {params}")
            else:
                params = dict(request.query_params)
                print(f"[CALLBACK] Fallback query params: {params}")
        except Exception as e:
            print(f"[CALLBACK] Error parsing POST request: {e}")
            params = dict(request.query_params)

    # 处理回调业务逻辑
    try:
        result = process_payment_callback(params, raw_query_string=raw_query)
        print(f"[CALLBACK] Process result: {result}")

        if result["success"]:
            return Response(content="success", media_type="text/plain")
        else:
            print(f"[ERROR] Callback failed: {result.get('message', 'Unknown error')}")
            return Response(content="success", media_type="text/plain")
    except Exception as e:
        print(f"[ERROR] Process callback error: {e}")
        import traceback
        traceback.print_exc()
        return Response(content="success", media_type="text/plain")

@router.get("/api/orders")
async def get_user_orders(page: int = 1, page_size: int = 20, user: dict = Depends(get_current_user)):
    """获取当前用户的订单列表（分页），按创建时间倒序"""
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) as cnt FROM orders WHERE user_id = %s",
            [user["user_id"]]
        )
        total_row = cur.fetchone()
        total = total_row['cnt'] if isinstance(total_row, dict) else total_row[0]

        offset = (page - 1) * page_size
        cur.execute(
            "SELECT * FROM orders WHERE user_id = %s ORDER BY created_at DESC LIMIT %s OFFSET %s",
            [user["user_id"], page_size, offset]
        )
        orders = cur.fetchall()
        return {"success": True, "orders": orders, "total": total, "page": page, "page_size": page_size}

class PayOrderRequest(BaseModel):
    payment_type: str  # 支付宝：alipay 微信支付：wxpay（必传）


@router.post("/api/order/{order_id}/pay")
async def pay_order(order_id: str, req: PayOrderRequest, request: Request, user: dict = Depends(get_current_user)):
    """对未支付的订单发起支付（复用原订单号）"""
    order = get_order(order_id)
    if not order:
        raise HTTPException(404, "订单不存在")
    if order["user_id"] != user["user_id"]:
        raise HTTPException(403, "无权操作")
    if order["status"] != "pending":
        raise HTTPException(400, "订单状态不是待支付，无法继续支付")
    
    # 获取商品信息
    product = get_product(order["product_id"])
    if not product:
        raise HTTPException(400, "商品不存在")
    
    client_ip = request.client.host if request.client else "127.0.0.1"
    
    # 调用 ZPay 创建支付（使用原订单号）
    try:
        params = {
            "pid": ZPAY_PID,
            "type": req.payment_type,
            "out_trade_no": order_id,
            "money": f"{order['amount']:.2f}",
            "name": order["product_name"],
            "notify_url": ZPAY_NOTIFY_URL,
            "clientip": client_ip
        }
        sign = generate_sign_zpay(params, ZPAY_KEY)
        params["sign"] = sign
        params["sign_type"] = "MD5"
        
        resp = requests.post(ZPAY_API_URL, data=params, timeout=10)
        result = resp.json()
        if result.get("code") == 1:
            payurl = result.get("payurl") or result.get("qrcode")
            if payurl:
                qrcode_url = f"https://api.qrserver.com/v1/create-qr-code/?size=200x200&data={payurl}"
                return {"success": True, "pay_url": qrcode_url}
        return {"success": False, "message": result.get("msg", "创建支付失败")}
    except Exception as e:
        print(f"[ERROR] pay order failed: {e}")
        return {"success": False, "message": "支付失败"}


@router.get("/api/buyer_count")
async def get_buyer_count():
    """获取来自数据库的累计购买人数（从 1050 开始递增）"""
    with get_db() as conn:
        row = get_one(conn, "site_config", {"config_key": "buyer_count"})
        count = int(row["config_value"]) if row else 1050
    return {"success": True, "buyer_count": count}


@router.post("/api/buyer_count/increment")
async def increment_buyer_count():
    """每次下单成功时调用，购买人数 +1"""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE site_config SET config_value = config_value + 1 WHERE config_key = 'buyer_count'")
        conn.commit()
        cursor.execute("SELECT config_value FROM site_config WHERE config_key = 'buyer_count'")
        row = cursor.fetchone()
        count = int(row["config_value"]) if row else 1050
    return {"success": True, "buyer_count": count}
