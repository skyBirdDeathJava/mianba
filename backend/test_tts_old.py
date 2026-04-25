import requests
import json

APP_ID = "4911368257"
ACCESS_KEY = "qs2Pq9LUSKEXb9ZUabh_A6-TxII1i_Iq"
RESOURCE_ID = "seed-tts-2.0"
TTS_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"

# 尝试旧版鉴权方式
headers = {
    "X-Api-App-Id": APP_ID,
    "X-Api-Access-Key": ACCESS_KEY,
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

try:
    session = requests.Session()
    resp = session.post(TTS_URL, headers=headers, json=payload, timeout=30)
    
    print(f"响应状态码: {resp.status_code}")
    print(f"响应内容: {resp.text}")
    
except Exception as e:
    print(f"请求失败: {e}")
