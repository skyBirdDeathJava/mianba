import os
import json
import uuid
import logging
import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/tts", tags=["tts"])

# ---------- 从环境变量读取配置 ----------
APP_ID = os.getenv("VOLCENGINE_APP_ID")
ACCESS_KEY = os.getenv("VOLCENGINE_ACCESS_KEY")
RESOURCE_ID = os.getenv("VOLCENGINE_TTS_RESOURCE_ID", "seed-tts-2.0")
SPEAKER = os.getenv("VOLCENGINE_TTS_SPEAKER", "zh_female_sajiaoxuemei_uranus_bigtts")
TTS_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"


class TTSRequest(BaseModel):
    text: str


@router.post("")
async def synthesize(request: TTSRequest):
    """
    接收文本，调用火山引擎 TTS 流式接口，返回完整 base64 音频
    """
    if not APP_ID or not ACCESS_KEY:
        raise HTTPException(status_code=500, detail="TTS config missing")

    headers = {
        "X-Api-App-Id": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": str(uuid.uuid4()),
        "Content-Type": "application/json",
    }

    payload = {
        "user": {
            "uid": "mianba_user"        # 可固定或随机
        },
        "req_params": {
            "text": request.text,
            "speaker": SPEAKER,
            "audio_params": {
                "format": "mp3",
                "sample_rate": 24000
            }
        }
    }

    base64_chunks = []

    try:
        session = requests.Session()
        # 流式请求，关闭 SSL 验证仅用于开发，生产环境请移除 verify=False
        resp = session.post(TTS_URL, headers=headers, json=payload,
                            stream=True, timeout=30, verify=True)

        if resp.status_code != 200:
            error_body = resp.text
            logger.error(f"TTS API error {resp.status_code}: {error_body}")
            raise HTTPException(status_code=502, detail="Upstream TTS service error")

        # 响应是 JSON Lines，每行一个 JSON 对象，包含 base64 音频片段
        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            try:
                data = json.loads(line)
                audio = data.get("data")
                if audio:
                    base64_chunks.append(audio)
                # 检查是否有错误信息 (0 是数据，20000000 是完成)
                if data.get("code") not in [0, 20000000] and data.get("message"):
                    raise Exception(f"TTS error: {data.get('message')}")
            except json.JSONDecodeError:
                logger.warning(f"Non-JSON line in TTS stream: {line}")

    except requests.exceptions.RequestException as e:
        logger.exception("TTS request failed")
        raise HTTPException(status_code=502, detail=f"TTS connection failed: {str(e)}")
    except Exception as e:
        logger.exception("TTS stream processing error")
        raise HTTPException(status_code=500, detail=str(e))

    if not base64_chunks:
        raise HTTPException(status_code=500, detail="No audio data received from TTS")

    full_audio = "".join(base64_chunks)
    return {
        "success": True,
        "audio": full_audio,
        "format": "mp3"
    }