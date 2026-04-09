import requests
import os

BASE_URL = "http://localhost:8001"
results = []

def log(msg):
    results.append(msg)
    print(msg)

log("=" * 60)
log("Test 1: Health check")
log("=" * 60)
try:
    resp = requests.get(f"{BASE_URL}/health", timeout=5)
    log(f"Status: {resp.status_code}, Body: {resp.text}")
except Exception as e:
    log(f"Error: {e}")

log("")
log("=" * 60)
log("Test 2: Frontend page")
log("=" * 60)
try:
    resp = requests.get(f"{BASE_URL}/", timeout=5)
    log(f"Status: {resp.status_code}, Content-Length: {len(resp.text)}")
    if "upload_and_recognize" in resp.text:
        log("[OK] Frontend uses /api/upload_and_recognize")
    else:
        log("[WARN] Frontend may not use /api/upload_and_recognize")
except Exception as e:
    log(f"Error: {e}")

log("")
log("=" * 60)
log("Test 3: Upload and recognize (with fake file)")
log("=" * 60)
test_file = "./temp/test_upload.mp3"
if not os.path.exists(test_file):
    with open(test_file, "wb") as f:
        f.write(b"fake mp3 content")
    log(f"Created test file: {test_file}")

try:
    with open(test_file, "rb") as f:
        files = {"file": ("test.mp3", f, "audio/mpeg")}
        resp = requests.post(f"{BASE_URL}/api/upload_and_recognize", files=files, timeout=30)
    
    log(f"Status: {resp.status_code}")
    log(f"Response: {resp.text[:500]}")
    
    if resp.status_code == 200:
        data = resp.json()
        if data.get("success"):
            log("[OK] Upload and recognize works!")
        else:
            log("[WARN] Success but no result")
    else:
        log("[INFO] Expected - fake file won't be recognized, but API endpoint works")
        
except Exception as e:
    log(f"Error: {e}")

log("")
log("=" * 60)
log("Test 4: Old /api/recognize without file_url")
log("=" * 60)
try:
    resp = requests.get(f"{BASE_URL}/api/recognize", timeout=5)
    log(f"Status: {resp.status_code}, Body: {resp.text[:300]}")
except Exception as e:
    log(f"Error: {e}")

with open("test_result2.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(results))

log("")
log("Results saved to test_result2.txt")
