import requests
import json

API_KEY = "qs2Pq9LUSKEXb9ZUabh_A6-TxII1i_Iq"
RESOURCE_ID = "seed-tts-2.0"
TTS_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"

headers = {
    "X-Api-Key": API_KEY,
    "X-Api-Resource-Id": RESOURCE_ID,
    "Content-Type": "application/json",
}

payload = {
    "user": {
        "uid": "mianba_user"
    },
    "req_params": {
        "text": "你好，世界",
        "speaker": "zh_female_sajiaoxuemei_uranus_bigtts",
        "audio_params": {
            "format": "mp3",
            "sample_rate": 24000
        }
    }
}

print(f"请求URL: {TTS_URL}")
print(f"请求头: {headers}")
print(f"请求体: {json.dumps(payload, ensure_ascii=False)}")

try:
    session = requests.Session()
    resp = session.post(TTS_URL, headers=headers, json=payload, timeout=30)
    
    print(f"响应状态码: {resp.status_code}")
    print(f"响应头: {dict(resp.headers)}")
    print(f"响应内容: {resp.text}")
    
except Exception as e:
    print(f"请求失败: {e}")
    import traceback
    traceback.print_exc()
