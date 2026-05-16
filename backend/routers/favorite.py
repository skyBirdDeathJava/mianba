from fastapi import APIRouter, Depends, Body, Query, HTTPException
from auth import get_current_user
from services.favorite_service import add_favorite, remove_favorite, get_favorites, check_favorite

router = APIRouter()

@router.post("/api/favorite/add")
async def add(record_id: str = Body(..., embed=True), qa_index: int = Body(-1, embed=True), user: dict = Depends(get_current_user)):
    ok = add_favorite(user["user_id"], record_id, qa_index)
    if not ok:
        return {"success": False, "message": "已经收藏过了"}
    return {"success": True, "message": "收藏成功"}

@router.delete("/api/favorite/remove")
async def remove(record_id: str = Query(...), qa_index: int = Query(-1), user: dict = Depends(get_current_user)):
    remove_favorite(user["user_id"], record_id, qa_index)
    return {"success": True, "message": "取消收藏成功"}

@router.get("/api/favorite/list")
async def list_favorites(page: int = 1, page_size: int = 20, user: dict = Depends(get_current_user)):
    favs, total = get_favorites(user["user_id"], page, page_size)
    return {"success": True, "favorites": favs, "total": total, "page": page, "page_size": page_size}

@router.get("/api/favorite/check")
async def check(record_id: str = Query(...), qa_index: int = Query(-1), user: dict = Depends(get_current_user)):
    is_fav = check_favorite(user["user_id"], record_id, qa_index)
    return {"success": True, "is_favorited": is_fav}