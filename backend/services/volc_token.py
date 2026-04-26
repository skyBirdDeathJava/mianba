import hashlib
import hmac
import json
import requests
from datetime import datetime
from config import APP_ID, ACCESS_KEY, SECRET_KEY_VOLC

def get_volc_bearer_token():
    """获取火山引擎 Bearer Token（子账号同样可用）"""
    method = "POST"
    content_type = "application/json"
    api_url = "https://open.volcengineapi.com"
    service = "speech"
    region = "cn-north-1"
    action = "GenerateToken"
    version = "2021-09-06"

    request_body = json.dumps({"appid": APP_ID})
    body_hash = hashlib.sha256(request_body.encode()).hexdigest()

    now = datetime.utcnow()
    x_date = now.strftime("%Y%m%dT%H%M%SZ")
    short_date = now.strftime("%Y%m%d")

    canonical_headers = f"content-type:{content_type}\nhost:{service}{api_url}\nx-date:{x_date}\n"
    signed_headers = "content-type;host;x-date"
    canonical_request = f"{method}\n/\n\n{canonical_headers}\n{signed_headers}\n{body_hash}"

    algorithm = "HMAC-SHA256"
    credential_scope = f"{short_date}/{region}/{service}/request"
    hashed_canonical_request = hashlib.sha256(canonical_request.encode()).hexdigest()
    string_to_sign = f"{algorithm}\n{x_date}\n{credential_scope}\n{hashed_canonical_request}"

    def sign(key, msg):
        return hmac.new(key, msg.encode(), hashlib.sha256).digest()

    k_date = sign(("HMAC" + SECRET_KEY_VOLC).encode(), short_date)
    k_region = sign(k_date, region)
    k_service = sign(k_region, service)
    signing_key = sign(k_service, "request")
    signature = hmac.new(signing_key, string_to_sign.encode(), hashlib.sha256).hexdigest()

    authorization = f"{algorithm} Credential={ACCESS_KEY}/{credential_scope}, SignedHeaders={signed_headers}, Signature={signature}"

    headers = {
        "Content-Type": content_type,
        "Host": f"{service}{api_url}",
        "X-Date": x_date,
        "Authorization": authorization,
    }
    response = requests.post(f"{api_url}/", headers=headers, data=request_body)
    if response.status_code != 200:
        raise Exception(f"获取 Token 失败: {response.text}")
    data = response.json()
    return data["data"]["token"]
