import pymysql
import json

conn = pymysql.connect(
    host="localhost",
    user="mianbar_user",
    password="Mianbar@186500",
    database="mianba",
    cursorclass=pymysql.cursors.DictCursor
)
try:
    with conn.cursor() as cursor:
        cursor.execute("SELECT id, record_id, audio_filename, created_at FROM interview_records WHERE id = 39")
        row = cursor.fetchone()
        print("=== DB ===")
        print(f"id={row['id']}")
        print(f"record_id={row['record_id']}")
        print(f"audio_filename={repr(row['audio_filename'])}")
        print(f"created_at={row['created_at']}")
finally:
    conn.close()
