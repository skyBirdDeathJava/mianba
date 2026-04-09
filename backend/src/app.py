from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import os
import shutil
import uuid
import requests
import time
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

APP_ID = os.getenv("VOLCENGINE_APP_ID")
ACCESS_KEY = os.getenv("VOLCENGINE_ACCESS_KEY")
SECRET_KEY = os.getenv("VOLCENGINE_SECRET_KEY")

SUBMIT_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/submit"
QUERY_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/query"
RESOURCE_ID = "volc.seedasr.auc"

TEMP_DIR = "./temp"
os.makedirs(TEMP_DIR, exist_ok=True)

try:
    import tos
    print("[OK] TOS SDK installed")
except ImportError:
    print("[ERROR] TOS SDK not installed, run: pip install tos")
    tos = None

AK = os.getenv("VOLCENGINE_TOS_AK")
SK = os.getenv("VOLCENGINE_TOS_SK")
BUCKET = os.getenv("VOLCENGINE_TOS_BUCKET", "interview-audio-2026")
ENDPOINT = os.getenv("VOLCENGINE_TOS_ENDPOINT", "https://tos-cn-beijing.volces.com")
REGION = os.getenv("VOLCENGINE_TOS_REGION", "cn-beijing")

print(f"TOS AK: {AK[:10]}... (len={len(AK)})")
print(f"TOS BUCKET: {BUCKET}")
print(f"TOS ENDPOINT: {ENDPOINT}")
print(f"TOS REGION: {REGION}")


def upload_to_tos(file_path, original_filename, user_id=None):
    if not os.path.exists(file_path):
        print(f"[ERROR] file not found: {file_path}")
        return None

    ext = os.path.splitext(original_filename)[1].lower()
    base_name = os.path.splitext(original_filename)[0]
    safe_name = "".join(c for c in base_name if c.isalnum() or c in (' ', '_', '-'))
    safe_name = safe_name.replace(' ', '_')

    now = datetime.now()
    date_dir = now.strftime('%Y%m%d')
    timestamp = now.strftime('%H%M%S')

    if not user_id:
        user_id = uuid.uuid4().hex[:8]

    object_key = f"audio/{date_dir}/{timestamp}_{user_id}_{safe_name}{ext}"

    try:
        client = tos.TosClientV2(ak=AK, sk=SK, endpoint=ENDPOINT, region=REGION)
        print(f"[INFO] uploading: {file_path} -> {object_key}")
        result = client.put_object_from_file(BUCKET, object_key, file_path)
        print(f"[OK] upload done, status={result.status_code}")

        signed_url = client.pre_signed_url(
            http_method=tos.HttpMethodType.Http_Method_Get,
            bucket=BUCKET,
            key=object_key,
            expires=3600
        )
        signed_url_str = signed_url.signed_url
        print(f"[INFO] Signed TOS URL: {signed_url_str[:100]}...")
        return signed_url_str

    except Exception as e:
        print(f"[ERROR] upload failed: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return None


def submit_task(audio_url: str):
    if not APP_ID or not ACCESS_KEY:
        raise HTTPException(status_code=500, detail="API key not configured")

    task_id = str(uuid.uuid4())
    print(f"[INFO] task_id={task_id}")

    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": task_id,
        "X-Api-Sequence": "-1",
        "Content-Type": "application/json"
    }

    request_body = {
        "user": {
            "uid": APP_ID
        },
        "audio": {
            "url": audio_url,
            "format": "mp3",
            "codec": "raw"
        },
        "request": {
            "model_name": "bigmodel",
            "show_utterances": True,
            "enable_speaker_info": True,
            "enable_itn": True,
            "enable_punc": True,
            "enable_ddc": True
        }
    }

    try:
        print(f"[INFO] submitting task to {SUBMIT_ENDPOINT}")
        response = requests.post(SUBMIT_ENDPOINT, json=request_body, headers=headers, timeout=60)
        print(f"[INFO] submit response: status={response.status_code}, body={response.text[:200]}")

        if response.status_code != 200:
            raise HTTPException(status_code=500, detail=f"submit failed: {response.text}")

        x_tt_logid = response.headers.get("X-Tt-Logid", "")
        print(f"[INFO] X-Tt-Logid: {x_tt_logid}")

        if 'X-Api-Status-Code' in response.headers:
            status_code = response.headers['X-Api-Status-Code']
            if status_code != '20000000':
                error_msg = response.headers.get('X-Api-Message', 'Unknown error')
                raise HTTPException(status_code=500, detail=f"API error: {error_msg}")

        return task_id, x_tt_logid

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"API request failed: {str(e)}")


def query_task(task_id: str, x_tt_logid: str = "") -> dict:
    if not APP_ID or not ACCESS_KEY:
        raise HTTPException(status_code=500, detail="API key not configured")

    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": task_id,
        "Content-Type": "application/json"
    }
    if x_tt_logid:
        headers["X-Tt-Logid"] = x_tt_logid

    try:
        response = requests.post(QUERY_ENDPOINT, json={}, headers=headers, timeout=60)

        if 'X-Api-Status-Code' in response.headers:
            status_code = response.headers['X-Api-Status-Code']
            print(f"[INFO] Query status code: {status_code}")

            if status_code == '20000001':
                print(f"[INFO] Task still processing...")
                return None
            elif status_code == '20000000':
                full_response = response.json()
                import json
                print(f"[DEBUG] Full response: {json.dumps(full_response, ensure_ascii=False, indent=2)}")
                return full_response
            else:
                error_msg = response.headers.get('X-Api-Message', 'Unknown error')
                raise HTTPException(status_code=500, detail=f"query error: {error_msg}")

        return response.json()

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"API request failed: {str(e)}")


def recognize_audio_with_url(audio_url: str) -> str:
    task_id, x_tt_logid = submit_task(audio_url)
    print(f"[INFO] task submitted: {task_id}, logid: {x_tt_logid}")

    max_retries = 60
    retry_interval = 3

    for i in range(max_retries):
        print(f"[INFO] polling {i+1}/{max_retries}...")
        result = query_task(task_id, x_tt_logid)

        if result is not None:
            if "result" in result:
                result_data = result["result"]
                if "utterances" in result_data:
                    lines = []
                    for u in result_data["utterances"]:
                        additions = u.get("additions", {})
                        speaker = additions.get("speaker")
                        if not speaker:
                            speaker = additions.get("speaker_id")
                        if not speaker:
                            speaker = u.get("speaker_id")
                        if not speaker:
                            speaker = "未知"
                        text = u.get("text", "")
                        lines.append(f"说话人{speaker}: {text}")
                    return "\n".join(lines)
                elif "text" in result_data:
                    return result_data["text"]

        time.sleep(retry_interval)

    raise HTTPException(status_code=500, detail="recognition timeout")


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/upload_and_recognize")
async def upload_and_recognize(file: UploadFile = File(...)):
    allowed_extensions = [".mp3", ".mp4", ".m4a"]
    file_extension = os.path.splitext(file.filename)[1].lower()

    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="unsupported format, only mp3/mp4/m4a")

    original_filename = file.filename
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(TEMP_DIR, unique_filename)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"save file failed: {str(e)}")

    tos_url = upload_to_tos(file_path, original_filename, user_id=None)
    if not tos_url:
        raise HTTPException(status_code=500, detail="TOS upload failed")

    try:
        result = recognize_audio_with_url(tos_url)
        return {"success": True, "result": result, "tos_url": tos_url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    allowed_extensions = [".mp3", ".mp4", ".m4a"]
    file_extension = os.path.splitext(file.filename)[1].lower()

    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="unsupported format, only mp3/mp4/m4a")

    original_filename = file.filename
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(TEMP_DIR, unique_filename)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"save file failed: {str(e)}")

    tos_url = upload_to_tos(file_path, original_filename, user_id=None)
    if not tos_url:
        raise HTTPException(status_code=500, detail="TOS upload failed")

    return {
        "tos_url": tos_url,
        "filename": original_filename,
        "original_filename": original_filename
    }


@app.get("/api/recognize")
async def recognize(file_url: str):
    if not file_url:
        raise HTTPException(status_code=400, detail="file_url is required")
    try:
        result = recognize_audio_with_url(file_url)
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
async def serve_frontend():
    frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "index.html")
    if not os.path.exists(frontend_path):
        raise HTTPException(status_code=404, detail="frontend not found")
    return FileResponse(frontend_path)


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8001))
    uvicorn.run(app, host="0.0.0.0", port=port)
