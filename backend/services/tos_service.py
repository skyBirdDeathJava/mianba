import os
import uuid
from datetime import datetime
import oss2
from config import OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET, OSS_BUCKET, OSS_ENDPOINT

def get_oss_bucket():
    auth = oss2.Auth(OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET)
    bucket = oss2.Bucket(auth, OSS_ENDPOINT, OSS_BUCKET)
    return bucket

def upload_to_oss(file_path, original_filename, user_id=None, directory="audio"):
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
        bucket = get_oss_bucket()
        print(f"[INFO] uploading: {file_path} -> {object_key}")
        result = bucket.put_object_from_file(object_key, file_path)
        print(f"[OK] upload done, status={result.status}")
        return object_key
    except Exception as e:
        print(f"[ERROR] upload failed: {e}")
        return None

def generate_presigned_url(object_key, expires=3600):
    try:
        bucket = get_oss_bucket()
        signed_url = bucket.sign_url('GET', object_key, expires)
        return signed_url
    except Exception as e:
        print(f"[ERROR] generate presigned url failed: {e}")
        return None
