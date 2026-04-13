from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from auth import get_current_user
from services.payment_service import create_order, get_order, process_payment_callback, generate_sign_zpay
from services.product_service import get_product
from database import get_db
from tinydb import Query as TinyQuery
from config import ZPAY_PID, ZPAY_KEY, ZPAY_NOTIFY_URL, ZPAY_API_URL, ZPAY_RETURN_URL, ZPAY_TYPE
import requests

router = APIRouter()

class CreateOrderRequest(BaseModel):
    product_type: str
    product_id: str

@router.post("/api/create_order")
async def create_order_endpoint(req: CreateOrderRequest, request: Request, user: dict = Depends(get_current_user)):
    client_ip = request.client.host if request.client else "127.0.0.1"
    result = create_order(user["user_id"], req.product_type, req.product_id, client_ip)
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

@router.post("/api/payment/callback")
async def payment_callback_endpoint(request: Request):
    try:
        # 打印原始请求体
        body = await request.body()
        print(f"[DEBUG] Raw callback body: {body}")
        
        # 尝试获取参数
        params = {}
        try:
            params = dict(await request.form())
            print(f"[DEBUG] Form params: {params}")
        except Exception as e:
            print(f"[DEBUG] Form parse error: {e}")
            try:
                params = await request.json()
                print(f"[DEBUG] JSON params: {params}")
            except Exception as e:
                print(f"[DEBUG] JSON parse error: {e}")
                params = dict(request.query_params)
                print(f"[DEBUG] Query params: {params}")
        
        # 处理回调
        try:
            result = process_payment_callback(params)
            print(f"[DEBUG] Callback process result: {result}")
            
            if result["success"]:
                return "success"
            else:
                print(f"[ERROR] Callback failed: {result.get('message', 'Unknown error')}")
                raise HTTPException(400, detail=result.get("message", "处理失败"))
        except Exception as e:
            print(f"[ERROR] Process callback error: {e}")
            # 即使处理失败，也要返回 success 给 ZPay，避免重复回调
            return "success"
    except Exception as e:
        print(f"[ERROR] Callback endpoint error: {e}")
        # 即使出现异常，也要返回 success 给 ZPay，避免重复回调
        return "success"

@router.get("/api/orders")
async def get_user_orders(user: dict = Depends(get_current_user)):
    """获取当前用户的所有订单，按创建时间倒序"""
    with get_db() as db:
        orders_table = db.table("orders")
        Order = TinyQuery()
        orders = orders_table.search(Order.user_id == user["user_id"])
        orders.sort(key=lambda x: x["created_at"], reverse=True)
        return {"success": True, "orders": orders}

@router.post("/api/order/{order_id}/pay")
async def pay_order(order_id: str, request: Request, user: dict = Depends(get_current_user)):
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
            "type": ZPAY_TYPE,
            "out_trade_no": order_id,
            "money": f"{order['amount']:.2f}",
            "name": order["product_name"],
            "notify_url": ZPAY_NOTIFY_URL,
            "return_url": ZPAY_RETURN_URL,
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
