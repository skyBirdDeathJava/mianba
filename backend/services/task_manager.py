"""
轻量级异步任务管理器（内存存储，无需 Redis/Celery）
"""
import uuid
import json
import asyncio
from typing import Dict, Optional
from datetime import datetime

_tasks: Dict[str, dict] = {}

def create_task() -> str:
    task_id = str(uuid.uuid4())
    _tasks[task_id] = {
        "status": "pending",
        "progress": 0,
        "message": "任务已创建",
        "result": None,
        "error": None,
        "created_at": datetime.now().isoformat(),
    }
    return task_id

def update_task(task_id: str, progress: int = None, message: str = None, status: str = None, result: dict = None, error: str = None):
    task = _tasks.get(task_id)
    if not task:
        return
    if progress is not None:
        task["progress"] = progress
    if message is not None:
        task["message"] = message
    if status is not None:
        task["status"] = status
    if result is not None:
        task["result"] = result
        task["status"] = "completed"
        task["progress"] = 100
        task["message"] = "任务完成"
    if error is not None:
        task["error"] = error
        task["status"] = "failed"

def get_task(task_id: str) -> Optional[dict]:
    return _tasks.get(task_id)

def cleanup_old_tasks():
    now = datetime.now()
    to_delete = []
    for tid, task in _tasks.items():
        created = task.get("created_at")
        if created:
            try:
                if (now - datetime.fromisoformat(created)).total_seconds() > 3600:
                    to_delete.append(tid)
            except:
                to_delete.append(tid)
    for tid in to_delete:
        _tasks.pop(tid, None)

class TaskStream:
    """SSE 流管理器，实现 await/notify 模式"""
    def __init__(self, task_id: str):
        self.task_id = task_id
        self._queue = asyncio.Queue()
        self._done = False

    async def push(self, data: dict):
        if not self._done:
            await self._queue.put(data)
            if data.get("status") in ("completed", "failed"):
                self._done = True

    async def __aiter__(self):
        return self._iter()

    async def _iter(self):
        while True:
            try:
                data = await asyncio.wait_for(self._queue.get(), timeout=30)
                yield data
                if self._done:
                    break
            except asyncio.TimeoutError:
                yield {"type": "ping"}
                continue

_streams: Dict[str, TaskStream] = {}

def get_stream(task_id: str) -> TaskStream:
    if task_id not in _streams:
        _streams[task_id] = TaskStream(task_id)
    return _streams[task_id]

async def publish_progress(task_id: str, progress: int, message: str = None, status: str = None, result: dict = None, error: str = None):
    update_task(task_id, progress, message, status, result, error)
    stream = _streams.get(task_id)
    if stream:
        data = {
            "task_id": task_id,
            "progress": progress,
            "message": message or "",
            "status": status or "running",
        }
        if result is not None:
            data["result"] = result
            data["status"] = "completed"
        if error is not None:
            data["error"] = error
            data["status"] = "failed"
        await stream.push(data)
