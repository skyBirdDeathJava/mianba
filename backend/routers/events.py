from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from services.task_manager import get_stream

router = APIRouter()

@router.get("/api/task/stream/{task_id}")
async def task_stream(task_id: str):
    stream = get_stream(task_id)

    async def event_generator():
        async for data in stream:
            if data.get("type") == "ping":
                yield f": ping\n\n"
            else:
                yield f"data: {__import__('json').dumps(data, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )
