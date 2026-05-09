import os
import json
import uuid
import logging
import requests
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/tts", tags=["tts"])

# ---------- 从环境变量读取配置 ----------
APP_ID = os.getenv("VOLCENGINE_APP_ID")
ACCESS_KEY = os.getenv("VOLCENGINE_ACCESS_KEY")
RESOURCE_ID = os.getenv("VOLCENGINE_TTS_RESOURCE_ID", "seed-tts-1.0")
SPEAKER = os.getenv("VOLCENGINE_TTS_SPEAKER", "zh_female_jiaochuan_mars_bigtts")
TTS_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"


class TTSRequest(BaseModel):
    text: str


@router.post("")
async def synthesize(request: TTSRequest):
    """
    接收文本，调用火山引擎 TTS 流式接口，返回完整 base64 音频（保留旧接口用于降级）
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
            "uid": "mianba_user"
        },
        "req_params": {
            "text": request.text,
            "speaker": SPEAKER,
            "audio_params": {
                "format": "mp3",
                "sample_rate": 24000,
                "loudness_rate": 50
            },
            "enable_subtitle": False
        }
    }

    base64_chunks = []

    try:
        session = requests.Session()
        resp = session.post(TTS_URL, headers=headers, json=payload,
                            stream=True, timeout=30, verify=True)

        if resp.status_code != 200:
            error_body = resp.text
            logger.error(f"TTS API error {resp.status_code}: {error_body}")
            raise HTTPException(status_code=502, detail="Upstream TTS service error")

        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            try:
                data = json.loads(line)
                audio = data.get("data")
                if audio:
                    base64_chunks.append(audio)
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


@router.post("/stream")
async def synthesize_stream(request: TTSRequest):
    """
    流式代理：接收文本，逐块返回火山引擎的 base64 音频片段。
    前端用 NDJSON 格式逐条消费。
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
        "user": {"uid": "mianba_user"},
        "req_params": {
            "text": request.text,
            "speaker": SPEAKER,
            "audio_params": {
                "format": "mp3",
                "sample_rate": 24000,
                "loudness_rate": 50
            },
            "enable_subtitle": False,
        },
    }

    def generate():
        try:
            session = requests.Session()
            session.keep_alive = False
            resp = session.post(
                TTS_URL,
                headers=headers,
                json=payload,
                stream=True,
                timeout=(10, 60),
            )
            if resp.status_code != 200:
                error_body = resp.text[:200]
                logger.error(f"TTS API error {resp.status_code}: {error_body}")
                yield json.dumps({"error": f"Upstream returned {resp.status_code}"}) + "\n"
                return

            for line in resp.iter_lines(decode_unicode=True):
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    code = data.get("code")
                    # code == 20000000 表示流结束
                    if code == 20000000:
                        yield json.dumps({"done": True}) + "\n"
                        break
                    if code != 0:
                        logger.warning(f"TTS chunk error: {data.get('message')}")
                        yield json.dumps({"error": data.get("message", "unknown")}) + "\n"
                        continue
                    audio = data.get("data")
                    if audio:
                        # 每个 chunk 一行 JSON，前端逐行解析
                        yield json.dumps({"audio": audio}, ensure_ascii=False) + "\n"
                except json.JSONDecodeError:
                    logger.warning(f"Non-JSON line: {line}")
        except Exception as e:
            logger.exception("TTS stream error")
            yield json.dumps({"error": str(e)}) + "\n"

    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson",
        headers={
            "X-Accel-Buffering": "no",
            "Cache-Control": "no-cache",
        },
    )