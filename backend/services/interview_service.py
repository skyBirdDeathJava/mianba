import uuid
import json
import os
import sys
import subprocess
from datetime import datetime
from database import get_db
from db_operations import insert, update, delete, get_one, get_all
from fastapi import HTTPException
from typing import Dict, Any, List


def recognize_audio_qwen(file_path: str, context: str = "", num_threads: int = None) -> Dict[str, Any]:
    worker_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "asr_worker.py")
    threads = num_threads or 4

    try:
        proc = subprocess.run(
            [sys.executable, worker_script, file_path, context, str(threads)],
            capture_output=True,
            text=True,
            timeout=600
        )

        if proc.returncode != 0:
            stderr_info = proc.stderr.strip()[-500:] if proc.stderr else ""
            raise Exception(f"ASR worker exited with code {proc.returncode}: {stderr_info}")

        output_lines = proc.stdout.strip().split('\n')
        for line in reversed(output_lines):
            line = line.strip()
            if line:
                try:
                    data = json.loads(line)
                    if "error" in data:
                        raise Exception(data["error"])
                    return data
                except json.JSONDecodeError:
                    continue

        raise Exception(f"ASR worker returned no valid output. stderr: {proc.stderr.strip()[-500:]}")
    except subprocess.TimeoutExpired:
        raise Exception("ASR processing timed out (600s)")


def save_interview_record(user_id: str, audio_filename: str, audio_duration: int, oss_url: str, asr_task_id: str,
                           raw_text: str = "", full_text: str = "", speaker_roles: Dict = None,
                           qa_pairs: List = None, status: str = "pending",
                           can_export: bool = False, can_copy: bool = False,
                           benefit_type: str = "basic") -> str:
    record_id = str(uuid.uuid4())
    with get_db() as conn:
        insert_data = {
            "record_id": record_id,
            "user_id": user_id,
            "audio_filename": audio_filename,
            "audio_duration": audio_duration,
            "oss_url": oss_url,
            "asr_task_id": asr_task_id,
            "raw_text": raw_text,
            "full_text": full_text,
            "speaker_roles": speaker_roles,
            "qa_pairs": qa_pairs,
            "status": status,
            "can_export": can_export,
            "can_copy": can_copy,
            "benefit_type": benefit_type,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }
        insert(conn, "interview_records", insert_data)
    return record_id

def update_interview_result(record_id: str, raw_text: str, full_text: str, speaker_roles: Dict, qa_pairs: List, status: str = "completed", summary: Dict = None, can_export: bool = None, can_copy: bool = None, benefit_type: str = None):
    with get_db() as conn:
        update_data = {
            "raw_text": raw_text,
            "full_text": full_text,
            "speaker_roles": speaker_roles,
            "qa_pairs": qa_pairs,
            "status": status,
            "updated_at": datetime.now()
        }
        if summary:
            update_data["summary"] = summary
        if can_export is not None:
            update_data["can_export"] = can_export
        if can_copy is not None:
            update_data["can_copy"] = can_copy
        if benefit_type is not None:
            update_data["benefit_type"] = benefit_type
        update(conn, "interview_records", update_data, {"record_id": record_id})

def get_interview_record(record_id: str, user_id: str = None):
    """获取面试记录详情"""
    with get_db() as conn:
        if user_id:
            record = get_one(conn, "interview_records", condition_expr="record_id = %s AND user_id = %s AND deleted != 1", condition_values=[record_id, user_id])
        else:
            record = get_one(conn, "interview_records", condition_expr="record_id = %s AND deleted != 1", condition_values=[record_id])
        if record:
            if isinstance(record.get("qa_pairs"), str):
                try:
                    record["qa_pairs"] = json.loads(record["qa_pairs"])
                except:
                    record["qa_pairs"] = []
            if isinstance(record.get("speaker_roles"), str):
                try:
                    record["speaker_roles"] = json.loads(record["speaker_roles"])
                except:
                    record["speaker_roles"] = {}
            if isinstance(record.get("summary"), str):
                try:
                    record["summary"] = json.loads(record["summary"])
                except:
                    record["summary"] = {}
        return record

def get_interview_records(user_id: str, page: int = 1, page_size: int = 20) -> tuple:
    """获取用户的历史面试记录（分页）
    Returns: (records_list, total_count)
    """
    try:
        print(f"[INFO] Getting interview records for user {user_id}, page={page}, page_size={page_size}")
        with get_db() as conn:
            cur = conn.cursor()
            # 获取总数
            cur.execute(
                "SELECT COUNT(*) as cnt FROM interview_records WHERE user_id = %s AND deleted != 1",
                [user_id]
            )
            total_row = cur.fetchone()
            total = total_row['cnt'] if isinstance(total_row, dict) else total_row[0]

            # 分页查询
            offset = (page - 1) * page_size
            cur.execute(
                "SELECT * FROM interview_records WHERE user_id = %s AND deleted != 1 "
                "ORDER BY created_at DESC LIMIT %s OFFSET %s",
                [user_id, page_size, offset]
            )
            results = cur.fetchall()
            print(f"[INFO] Found {len(results)} records (total: {total})")

            result = []
            for record in results:
                qa_pairs = record.get("qa_pairs")
                qa_count = 0
                if qa_pairs:
                    try:
                        qa_list = json.loads(qa_pairs) if isinstance(qa_pairs, str) else qa_pairs
                        qa_count = len(qa_list) if isinstance(qa_list, list) else 0
                    except Exception as e:
                        print(f"[ERROR] Failed to parse qa_pairs: {e}")
                        pass

                result.append({
                        "record_id": record.get("record_id"),
                        "audio_filename": record.get("audio_filename", "未命名面试"),
                        "audio_duration": record.get("audio_duration", 0),
                        "status": record.get("status", "pending"),
                        "created_at": record.get("created_at"),
                        "qa_count": qa_count,
                        "can_export": bool(record.get("can_export", False)),
                        "can_copy": bool(record.get("can_copy", False)),
                        "benefit_type": record.get("benefit_type", "basic")
                    })

            print(f"[INFO] Returning {len(result)} records")
            return result, total
    except Exception as e:
        print(f"[ERROR] get_interview_records failed: {e}")
        import traceback
        print(traceback.format_exc())
        return [], 0

def save_text_interview_record(user_id: str, raw_text: str, full_text: str,
                                speaker_roles: Dict, qa_pairs: List,
                                title: str = "",
                                summary: Dict = None,
                                can_export: bool = False, can_copy: bool = False,
                                benefit_type: str = "basic") -> str:
    record_id = str(uuid.uuid4())
    if title and title.strip():
        audio_filename = title.strip()
    else:
        audio_filename = f"手动面经 {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    with get_db() as conn:
        insert_data = {
            "record_id": record_id,
            "user_id": user_id,
            "audio_filename": audio_filename,
            "audio_duration": 0,
            "oss_url": "",
            "asr_task_id": "",
            "raw_text": raw_text,
            "full_text": full_text,
            "speaker_roles": speaker_roles,
            "qa_pairs": qa_pairs,
            "status": "completed",
            "summary": summary,
            "can_export": can_export,
            "can_copy": can_copy,
            "benefit_type": benefit_type,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }
        insert(conn, "interview_records", insert_data)
    return record_id

def format_qa_pairs_to_dialogue(qa_pairs: List[dict]) -> str:
    lines = []
    for qa in qa_pairs:
        q = qa.get("question", "").strip()
        a = qa.get("answer", "").strip()
        if q:
            lines.append(f"面试官：{q}")
            lines.append(f"候选人：{a if a else '[未回答]'}")
    return "\n".join(lines)

def delete_interview_record(record_id: str, user_id: str) -> bool:
    """逻辑删除用户自己的面试记录（标记 deleted=1）"""
    with get_db() as conn:
        record = get_one(conn, "interview_records", condition_expr="record_id = %s AND user_id = %s AND deleted != 1", condition_values=[record_id, user_id])
        if not record:
            return False
        from db_operations import update as db_update
        db_update(conn, "interview_records", {"deleted": 1}, condition_expr="record_id = %s", condition_values=[record_id])
        return True

def add_feedback(record_id: str, qa_index: int, useful: bool, user_id: str) -> bool:
    """存储用户对某个问答对的反馈"""
    with get_db() as conn:
        insert(conn, "feedback", {
            "record_id": record_id,
            "qa_index": qa_index,
            "useful": useful,
            "user_id": user_id,
            "created_at": datetime.now().isoformat()
        })
        return True