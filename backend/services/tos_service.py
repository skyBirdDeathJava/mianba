import os
import uuid
from datetime import datetime
import tos
from config import AK, SK, BUCKET, ENDPOINT, REGION

def upload_to_tos(file_path, original_filename, user_id=None, directory="audio"):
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
    if directory == "avatar":
        object_key = f"{directory}/{user_id}_{timestamp}{ext}"
    else:
        object_key = f"{directory}/{date_dir}/{timestamp}_{user_id}_{safe_name}{ext}"
    try:
        client = tos.TosClientV2(ak=AK, sk=SK, endpoint=ENDPOINT, region=REGION)
        print(f"[INFO] uploading: {file_path} -> {object_key}")
        result = client.put_object_from_file(BUCKET, object_key, file_path)
        print(f"[OK] upload done, status={result.status_code}")
        
        # 生成签名 URL（有效期 1 小时）
        signed_url = client.pre_signed_url(
            http_method=tos.HttpMethodType.Http_Method_Get,
            bucket=BUCKET,
            key=object_key,
            expires=3600
        )
        signed_url_str = signed_url.signed_url
        print(f"[INFO] signed URL: {signed_url_str[:100]}...")
        return signed_url_str
    except Exception as e:
        print(f"[ERROR] upload failed: {e}")
        return None

def generate_presigned_url(object_key, expires=3600):
    try:
        client = tos.TosClientV2(ak=AK, sk=SK, endpoint=ENDPOINT, region=REGION)
        signed_url = client.pre_signed_url(
            http_method=tos.HttpMethodType.Http_Method_Get,
            bucket=BUCKET,
            key=object_key,
            expires=expires
        )
        return signed_url.signed_url
    except Exception as e:
        print(f"[ERROR] generate presigned url failed: {e}")
        return None