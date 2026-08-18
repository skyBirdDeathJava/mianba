from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from database import init_db
from pg_database import init_pg_kb_database
from routers import auth, user, interview, favorite, history, payment, sign, exchange, mock, feedback, quiz, tts, events, resume_analyzer, kb
from services.ocr_service import init_visual_service
import os
import asyncio
import concurrent.futures

app = FastAPI()

# 在应用启动时设置更大的线程池
@app.on_event("startup")
async def setup_executor():
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=32)
    loop = asyncio.get_running_loop()
    loop.set_default_executor(executor)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 初始化 MySQL 数据库
init_db()

# 初始化 PostgreSQL 向量数据库（个人知识库 RAG）
try:
    init_pg_kb_database()
except Exception as e:
    print(f"[WARN] PostgreSQL KB database initialization failed: {e}")
    print("[WARN] KB features will not be available. Please configure PG_* environment variables.")

# 初始化商品和会员计划
from services.product_service import init_products_and_plans
init_products_and_plans()

# 初始化 OCR 服务
init_visual_service()

# 为老用户补充邀请码
from services.user_service import fill_missing_invite_codes
fill_missing_invite_codes()

# 启动定时清理任务（每天凌晨3点清理过期配额和会员）
async def periodic_cleanup():
    from services.quota_service import _clean_expired_items, clean_expired_membership
    from datetime import datetime, timedelta
    while True:
        now = datetime.now()
        # 每天凌晨 3:00 执行一次（兜底清理不活跃用户的过期数据）
        next_run = now.replace(hour=3, minute=0, second=0, microsecond=0)
        if now.hour >= 3:
            next_run += timedelta(days=1)
        wait_seconds = (next_run - now).total_seconds()
        await asyncio.sleep(wait_seconds)
        
        try:
            expired_items = _clean_expired_items()
            expired_members = clean_expired_membership()
            print(f"[定时清理] {datetime.now().strftime('%Y-%m-%d %H:%M')} 清理次数包={expired_items}, 会员={expired_members}")
        except Exception as e:
            print(f"[定时清理] 出错: {e}")

# 定时清理孤儿 pending_ops（每 5 分钟检查一次，超时 10 分钟未完成的自动退款）
async def cleanup_pending_ops_task():
    from services.quota_service import clean_orphaned_pending_ops
    while True:
        await asyncio.sleep(300)  # 5 分钟
        try:
            count = clean_orphaned_pending_ops(max_minutes=10)
            if count > 0:
                print(f"[PENDING-OPS] 自动退款 {count} 个超时未完成的操作")
        except Exception as e:
            print(f"[PENDING-OPS] 清理出错: {e}")

@app.on_event("startup")
async def start_cleanup_tasks():
    asyncio.create_task(periodic_cleanup())
    asyncio.create_task(cleanup_pending_ops_task())

# 注册路由
app.include_router(auth.router)
app.include_router(user.router)
app.include_router(interview.router)
app.include_router(favorite.router)
app.include_router(history.router)
app.include_router(payment.router)
app.include_router(sign.router)
app.include_router(exchange.router)
app.include_router(mock.router)
app.include_router(feedback.router)
app.include_router(quiz.router)
app.include_router(tts.router)
app.include_router(events.router)
app.include_router(resume_analyzer.router)
app.include_router(kb.router)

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

@app.get("/{page}.html")
async def serve_static(page: str):
    path = f"static/{page}.html"
    if os.path.exists(path):
        return FileResponse(path)
    raise HTTPException(404, "页面不存在")

if __name__ == "__main__":
    import uvicorn
    import subprocess
    import os
    # 检查端口 8023 是否被占用
    try:
        # 使用 netstat 命令查找占用端口 8023 的进程
        result = subprocess.run(
            'netstat -ano | findstr :8023',
            shell=True,
            capture_output=True,
            text=True
        )
        if result.stdout:
            # 提取 PID 并杀死进程
            lines = result.stdout.strip().split('\n')
            for line in lines:
                parts = line.split()
                if len(parts) >= 5:
                    pid = parts[4]
                    if pid != '0':  # 跳过 PID 为 0 的系统进程
                        print(f"Killing process {pid} using port 8023")
                        os.system(f"taskkill /F /PID {pid}")
    except Exception as e:
        print(f"Error checking port: {e}")
    # 启动服务器
    uvicorn.run("main:app", host="0.0.0.0", port=8023, workers=4)