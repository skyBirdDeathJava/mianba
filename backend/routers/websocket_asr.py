import asyncio
import json
import hashlib
import time
from fastapi import WebSocket, WebSocketDisconnect
import websockets
from config import APP_ID, ACCESS_KEY, SECRET_KEY_VOLC
from auth import decode_access_token
from database import get_db
from tinydb import Query


async def get_current_user_ws(websocket: WebSocket):
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008, reason="Missing token")
        return None
    payload = decode_access_token(token)
    if not payload:
        await websocket.close(code=1008, reason="Invalid token")
        return None
    user_id = payload.get("sub")
    with get_db() as db:
        users = db.table("users")
        user = users.get(Query().user_id == user_id)
    if not user:
        await websocket.close(code=1008, reason="User not found")
        return None
    user.setdefault("free_quota", 0)
    user.setdefault("invite_code", "")
    user.setdefault("invited_by", "")
    user.setdefault("invite_count", 0)
    user.setdefault("invite_bonus", 0)
    return user


async def volcano_asr_proxy(websocket: WebSocket):
    user = await get_current_user_ws(websocket)
    if not user:
        return

    await websocket.accept()

    timestamp = str(int(time.time()))
    sign_str = f"{APP_ID}{ACCESS_KEY}{timestamp}"
    signature = hashlib.md5(sign_str.encode()).hexdigest()

    ws_url = (
        f"wss://openspeech.bytedance.com/api/v2/asr"
        f"?appid={APP_ID}"
        f"&access_key={ACCESS_KEY}"
        f"&timestamp={timestamp}"
        f"&signature={signature}"
    )

    try:
        async with websockets.connect(ws_url) as volcano_ws:
            start_msg = {
                "event": "start",
                "config": {
                    "format": "pcm",
                    "sample_rate": 16000,
                    "channels": 1,
                    "language": "zh-CN",
                    "enable_punctuation": True,
                    "enable_itn": True,
                    "result_type": "single"
                }
            }
            await volcano_ws.send(json.dumps(start_msg))

            try:
                ack = await asyncio.wait_for(volcano_ws.recv(), timeout=10.0)
                print("Volcano ASR ack:", ack)
            except asyncio.TimeoutError:
                print("Volcano ASR ack timeout")
                await websocket.send_text(json.dumps({"error": "ASR service ack timeout"}))
                return

            async def forward_audio():
                try:
                    while True:
                        data = await websocket.receive_bytes()
                        if volcano_ws.open:
                            await volcano_ws.send(data)
                except WebSocketDisconnect:
                    print("Frontend disconnected, sending end event")
                    if volcano_ws.open:
                        end_msg = {"event": "end"}
                        await volcano_ws.send(json.dumps(end_msg))
                except Exception as e:
                    print("Forward audio error:", e)

            async def forward_result():
                try:
                    while True:
                        msg = await volcano_ws.recv()
                        data = json.loads(msg)
                        result_text = ""
                        is_final = True
                        if "result" in data:
                            result_text = data["result"].get("text", "")
                            is_final = data.get("is_final", True)
                        await websocket.send_text(json.dumps({
                            "text": result_text,
                            "is_final": is_final
                        }))
                except Exception as e:
                    print("Forward result error:", e)

            await asyncio.gather(forward_audio(), forward_result())

    except Exception as e:
        print("ASR proxy error:", e)
        try:
            await websocket.send_text(json.dumps({"error": str(e)}))
        except:
            pass
    finally:
        try:
            await websocket.close()
        except:
            pass