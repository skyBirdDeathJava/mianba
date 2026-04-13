from fastapi import APIRouter, Depends, HTTPException
from auth import get_current_user
from services.exchange_service import exchange_analysis, exchange_pdf, exchange_copy, exchange_mock

router = APIRouter()

@router.post("/api/exchange/analysis")
async def exchange_analysis_endpoint(user: dict = Depends(get_current_user)):
    result = exchange_analysis(user["user_id"])
    if not result["success"]:
        raise HTTPException(400, result["message"])
    return result

@router.post("/api/exchange/pdf")
async def exchange_pdf_endpoint(user: dict = Depends(get_current_user)):
    result = exchange_pdf(user["user_id"])
    if not result["success"]:
        raise HTTPException(400, result["message"])
    return result

@router.post("/api/exchange/copy")
async def exchange_copy_endpoint(user: dict = Depends(get_current_user)):
    result = exchange_copy(user["user_id"])
    if not result["success"]:
        raise HTTPException(400, result["message"])
    return result

@router.post("/api/exchange/mock")
async def exchange_mock_endpoint(user: dict = Depends(get_current_user)):
    result = exchange_mock(user["user_id"])
    if not result["success"]:
        raise HTTPException(400, result["message"])
    return result