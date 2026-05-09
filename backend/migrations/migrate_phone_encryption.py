"""
迁移脚本：将存量用户表中的手机号进行 AES-256-GCM 加密
并填充 phone_hash 字段。
运行方式：python -m backend.migrations.migrate_phone_encryption
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import datetime
from pymysql.cursors import DictCursor
import pymysql

from mysql_config import MYSQL_CONFIG
from utils.crypto_utils import encrypt_phone, decrypt_phone, hash_phone


def get_mysql_conn():
    return pymysql.connect(**MYSQL_CONFIG)


def migrate_phones():
    conn = get_mysql_conn()
    try:
        with conn.cursor(DictCursor) as cursor:
            cursor.execute("SELECT * FROM users WHERE phone IS NOT NULL AND phone != ''")
            users = cursor.fetchall()
            print(f"找到 {len(users)} 个需要迁移的用户")

            migrated = 0
            skipped = 0
            for user in users:
                raw_phone = user["phone"]
                existing_hash = user.get("phone_hash")

                # 如果已有 phone_hash，说明已迁移过
                if existing_hash:
                    # 验证能否正常解密
                    try:
                        decrypted = decrypt_phone(raw_phone)
                        if decrypted and len(decrypted) == 11:
                            skipped += 1
                            continue
                    except Exception:
                        pass

                # 检查当前 phone 是否为明文（11位纯数字）
                if raw_phone and len(raw_phone) == 11 and raw_phone.isdigit():
                    encrypted = encrypt_phone(raw_phone)
                    hashed = hash_phone(raw_phone)
                    cursor.execute(
                        "UPDATE users SET phone = %s, phone_hash = %s, updated_at = %s WHERE user_id = %s",
                        [encrypted, hashed, datetime.now().isoformat(), user["user_id"]]
                    )
                    migrated += 1
                    print(f"  [迁移] {user['user_id']}: {raw_phone[:3]}****{raw_phone[-4:]} -> 已加密")
                else:
                    print(f"  [跳过] {user['user_id']}: phone字段格式异常 (len={len(raw_phone) if raw_phone else 0})")
                    skipped += 1

            conn.commit()
            print(f"\n迁移完成！共迁移 {migrated} 个，跳过 {skipped} 个")

    except Exception as e:
        print(f"迁移失败: {e}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    migrate_phones()
