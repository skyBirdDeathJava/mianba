import os
import uuid
from datetime import datetime
import oss2
from config import OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET, OSS_BUCKET, OSS_ENDPOINT, OSS_ACCEL_ENDPOINT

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

def generate_presigned_upload_url(object_key, expires=3600, content_type=None):
    """生成客户端直传 OSS 的 presigned PUT URL（使用加速域名）"""
    try:
        auth = oss2.Auth(OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET)
        bucket = oss2.Bucket(auth, OSS_ACCEL_ENDPOINT, OSS_BUCKET)
        headers = {}
        if content_type:
            headers['Content-Type'] = content_type
        signed_url = bucket.sign_url('PUT', object_key, expires, headers=headers)
        return signed_url
    except Exception as e:
        print(f"[ERROR] generate presigned upload url failed: {e}")
        return None

def build_object_key(original_filename, user_id=None, directory="audio"):
    """构建 OSS object key（不实际上传，仅生成路径）"""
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
    return object_key

def download_from_oss(object_key, local_path):
    """从 OSS 下载文件到本地临时路径"""
    try:
        bucket = get_oss_bucket()
        bucket.get_object_to_file(object_key, local_path)
        print(f"[OK] download from oss: {object_key} -> {local_path}")
        return local_path
    except Exception as e:
        print(f"[ERROR] download from oss failed: {e}")
        return None

def init_multipart_upload(object_key):
    try:
        auth = oss2.Auth(OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET)
        bucket = oss2.Bucket(auth, OSS_ACCEL_ENDPOINT, OSS_BUCKET)
        upload_id = bucket.init_multipart_upload(object_key).upload_id
        print(f"[OK] init multipart: {object_key}, upload_id={upload_id}")
        return upload_id
    except Exception as e:
        print(f"[ERROR] init multipart failed: {e}")
        return None

def generate_part_upload_url(object_key, upload_id, part_number, expires=3600):
    try:
        auth = oss2.Auth(OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET)
        bucket = oss2.Bucket(auth, OSS_ACCEL_ENDPOINT, OSS_BUCKET)
        params = {'partNumber': str(part_number), 'uploadId': upload_id}
        signed_url = bucket.sign_url('PUT', object_key, expires, params=params, slash_safe=True)
        return signed_url
    except Exception as e:
        print(f"[ERROR] generate part upload url failed: {e}")
        return None

def complete_multipart_upload(object_key, upload_id, parts):
    try:
        bucket = get_oss_bucket()
        part_infos = []
        for p in parts:
            etag = p.get('etag', '').strip('"')
            part_infos.append(oss2.models.PartInfo(p['part_number'], etag))
        result = bucket.complete_multipart_upload(object_key, upload_id, part_infos)
        print(f"[OK] complete multipart: {object_key}, parts={len(part_infos)}")
        return True
    except Exception as e:
        print(f"[ERROR] complete multipart failed: {e}")
        return False
