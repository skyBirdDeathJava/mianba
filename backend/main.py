from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from database import init_db
from routers import auth, user, interview, favorite, history, payment, sign, exchange
from services.ocr_service import init_visual_service
import os

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 初始化数据库
init_db()

# 初始化 OCR 服务
init_visual_service()

# 为老用户补充邀请码
from services.user_service import fill_missing_invite_codes
fill_missing_invite_codes()

# 注册路由
app.include_router(auth.router)
app.include_router(user.router)
app.include_router(interview.router)
app.include_router(favorite.router)
app.include_router(history.router)
app.include_router(payment.router)
app.include_router(sign.router)
app.include_router(exchange.router)

# 静态文件（前端 HTML）
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def root():
    return FileResponse("static/home.html")

@app.get("/profile.html")
async def profile():
    return FileResponse("static/profile.html")

@app.get("/login.html")
async def login_page():
    return FileResponse("static/login.html")

@app.get("/health")
async def health_check():
    return {"status": "ok"}

# 其他静态页面
@app.get("/{page}.html")
async def serve_static(page: str):
    path = f"static/{page}.html"
    if os.path.exists(path):
        return FileResponse(path)
    raise HTTPException(404, "页面不存在")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8023)