import requests
import os
import sys

BASE_URL = "http://localhost:8001"
output = []

def log(msg):
    output.append(msg)
    print(msg)

log("=" * 60)
log("Step 1: Test health check")
log("=" * 60)
try:
    resp = requests.get(f"{BASE_URL}/health", timeout=5)
    log(f"Status: {resp.status_code}")
    log(f"Response: {resp.text}")
except Exception as e:
    log(f"Error: {e}")
    with open("test_result.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(output))
    sys.exit(1)

log("")
log("=" * 60)
log("Step 2: Upload a test file")
log("=" * 60)

test_file_path = "./temp/test_upload.mp3"
if not os.path.exists(test_file_path):
    with open(test_file_path, "wb") as f:
        f.write(b"fake mp3 content for testing")
    log(f"Created test file: {test_file_path}")

try:
    with open(test_file_path, "rb") as f:
        files = {"file": ("test_audio.mp3", f, "audio/mpeg")}
        resp = requests.post(f"{BASE_URL}/api/upload", files=files, timeout=30)
    
    log(f"Status: {resp.status_code}")
    log(f"Response: {resp.text}")
    
    if resp.status_code != 200:
        log("Upload failed!")
        with open("test_result.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(output))
        sys.exit(1)
    
    upload_data = resp.json()
    tos_url = upload_data.get("tos_url")
    log(f"tos_url from upload: {tos_url}")
    
    if not tos_url:
        log("No tos_url in response!")
        with open("test_result.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(output))
        sys.exit(1)
    
except Exception as e:
    log(f"Error: {e}")
    with open("test_result.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(output))
    sys.exit(1)

log("")
log("=" * 60)
log("Step 3: Call recognize API with file_url")
log("=" * 60)

try:
    from urllib.parse import quote
    encoded_url = quote(tos_url, safe='')
    recognize_url = f"{BASE_URL}/api/recognize?file_url={encoded_url}"
    log(f"Request URL: {recognize_url}")
    
    resp = requests.get(recognize_url, timeout=10)
    log(f"Status: {resp.status_code}")
    log(f"Response (first 500 chars): {resp.text[:500]}")
    
except Exception as e:
    log(f"Error: {e}")

log("")
log("=" * 60)
log("Step 4: Call recognize API WITHOUT file_url (to reproduce error)")
log("=" * 60)

try:
    resp = requests.get(f"{BASE_URL}/api/recognize", timeout=5)
    log(f"Status: {resp.status_code}")
    log(f"Response: {resp.text}")
    
except Exception as e:
    log(f"Error: {e}")

with open("test_result.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(output))

log("")
log("Results saved to test_result.txt")
