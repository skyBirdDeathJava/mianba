from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from auth import get_current_user

router = APIRouter()

class CreateOrderRequest(BaseModel):
    product_type: str
    product_id: int

@router.post("/api/create_order")
async def create_order(req: CreateOrderRequest, user: dict = Depends(get_current_user)):
    # 待实现：对接面包多Pay
    raise HTTPException(501, "支付功能开发中")

@router.post("/api/payment/callback")
async def payment_callback():
    # 待实现
    return "success"