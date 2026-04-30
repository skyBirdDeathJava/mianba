import uuid
import requests
import time
import json
from datetime import datetime
from database import get_db
from db_operations import insert, update, delete, get_one, get_all
from config import APP_ID, ACCESS_KEY, SECRET_KEY_VOLC, SUBMIT_ENDPOINT, QUERY_ENDPOINT, RESOURCE_ID, FAST_ASR_ENDPOINT, FAST_ASR_RESOURCE_ID
from fastapi import HTTPException
from typing import Dict, Any, List

def submit_task(audio_url: str):
    task_id = str(uuid.uuid4())
    # 从URL中提取文件扩展名
    import os
    file_ext = os.path.splitext(audio_url)[1].lower()
    # 根据扩展名设置正确的音频格式
    audio_format = "mp3"
    if file_ext == ".m4a":
        audio_format = "m4a"
    elif file_ext == ".wav":
        audio_format = "wav"
    elif file_ext == ".aac":
        audio_format = "aac"
    
    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": task_id,
        "X-Api-Sequence": "-1",
        "Content-Type": "application/json"
    }
    request_body = {
        "user": {"uid": APP_ID},
        "audio": {"url": audio_url, "format": audio_format, "codec": "raw"},
        "request": {
            "model_name": "bigmodel",
            "show_utterances": True,
            "enable_speaker_info": True,
            "enable_itn": True,
            "enable_punc": True,
            "enable_ddc": True
        }
    }
    response = requests.post(SUBMIT_ENDPOINT, json=request_body, headers=headers, timeout=60)
    if response.status_code != 200:
        raise HTTPException(500, f"submit failed: {response.text}")
    x_tt_logid = response.headers.get("X-Tt-Logid", "")
    if 'X-Api-Status-Code' in response.headers:
        status_code = response.headers['X-Api-Status-Code']
        if status_code != '20000000':
            error_msg = response.headers.get('X-Api-Message', 'Unknown error')
            raise HTTPException(500, f"API error: {error_msg}")
    return task_id, x_tt_logid

def query_task(task_id: str, x_tt_logid: str = ""):
    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": task_id,
        "Content-Type": "application/json"
    }
    if x_tt_logid:
        headers["X-Tt-Logid"] = x_tt_logid
    response = requests.post(QUERY_ENDPOINT, json={}, headers=headers, timeout=60)
    if 'X-Api-Status-Code' in response.headers:
        status_code = response.headers['X-Api-Status-Code']
        if status_code == '20000001':
            return None
        elif status_code == '20000000':
            return response.json()
        else:
            error_msg = response.headers.get('X-Api-Message', 'Unknown error')
            raise HTTPException(500, f"query error: {error_msg}")
    return response.json()

def recognize_audio_fast(audio_url: str) -> Dict[str, Any]:
    """大模型录音文件极速版识别：一次请求即返回结果，无需轮询
    参考官方demo: https://www.volcengine.com/docs/6561/1631584
    """
    task_id = str(uuid.uuid4())
    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": FAST_ASR_RESOURCE_ID,
        "X-Api-Request-Id": task_id,
        "X-Api-Sequence": "-1",
    }
    request_body = {
        "user": {"uid": APP_ID},
        "audio": {"url": audio_url},
        "request": {
            "model_name": "bigmodel",
            "show_utterances": True,
            "enable_speaker_info": True,
            "enable_itn": True,
            "enable_punc": True,
            "enable_ddc": True,
        }
    }
    print(f"[INFO] Fast ASR request: task_id={task_id}, url={audio_url}")
    response = requests.post(FAST_ASR_ENDPOINT, json=request_body, headers=headers, timeout=120)
    if response.status_code != 200:
        raise HTTPException(500, f"fast ASR request failed: {response.text}")
    # 检查响应头中的状态码
    if 'X-Api-Status-Code' in response.headers:
        status_code = response.headers['X-Api-Status-Code']
        if status_code != '20000000':
            error_msg = response.headers.get('X-Api-Message', 'Unknown error')
            raise HTTPException(500, f"fast ASR API error: {error_msg}")
    # 解析响应体
    result_data = response.json()
    data = result_data.get("result", {})
    full_text = data.get("text", "")
    raw_text = ""
    if "utterances" in data:
        lines = []
        for u in data["utterances"]:
            additions = u.get("additions", {})
            speaker = additions.get("speaker") or additions.get("speaker_id") or u.get("speaker_id") or "未知"
            text = u.get("text", "")
            lines.append(f"说话人{speaker}: {text}")
        raw_text = "\n".join(lines)
    print(f"[INFO] Fast ASR completed: full_text_len={len(full_text)}, raw_text_len={len(raw_text)}")
    return {"full_text": full_text, "raw_text": raw_text}

def recognize_audio_with_url(audio_url: str) -> Dict[str, Any]:
    task_id, x_tt_logid = submit_task(audio_url)
    for i in range(60):
        result = query_task(task_id, x_tt_logid)
        if result and "result" in result:
            data = result["result"]
            full_text = data.get("text", "")
            raw_text = ""
            if "utterances" in data:
                lines = []
                for u in data["utterances"]:
                    additions = u.get("additions", {})
                    speaker = additions.get("speaker") or additions.get("speaker_id") or u.get("speaker_id") or "未知"
                    text = u.get("text", "")
                    lines.append(f"说话人{speaker}: {text}")
                raw_text = "\n".join(lines)
            return {"full_text": full_text, "raw_text": raw_text}
        time.sleep(3)
    raise HTTPException(500, "recognition timeout")

def save_interview_record(user_id: str, audio_filename: str, audio_duration: int, tos_url: str, asr_task_id: str,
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
            "tos_url": tos_url,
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
            record = get_one(conn, "interview_records", condition_expr="record_id = %s AND user_id = %s", condition_values=[record_id, user_id])
        else:
            record = get_one(conn, "interview_records", {"record_id": record_id})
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

def get_interview_records(user_id: str, limit: int = 10) -> List[Dict]:
    """获取用户的历史面试记录"""
    try:
        print(f"[INFO] Getting interview records for user {user_id}")
        with get_db() as conn:
            results = get_all(conn, "interview_records", {"user_id": user_id})
            print(f"[INFO] Found {len(results)} records")
            
            # 按创建时间倒序排序
            results.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            
            # 提取简要信息，并计算问答对数量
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
                
                # 只添加问答对数量大于0的记录
                if qa_count > 0:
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
            
            # 限制返回数量
            result = result[:limit]
            print(f"[INFO] Returning {len(result)} records")
            return result
    except Exception as e:
        print(f"[ERROR] get_interview_records failed: {e}")
        import traceback
        print(traceback.format_exc())
        return []

def save_text_interview_record(user_id: str, raw_text: str, full_text: str,
                                speaker_roles: Dict, qa_pairs: List,
                                extra_context: str = "",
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
            "tos_url": "",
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
    """删除用户自己的面试记录，同时删除关联的收藏、历史、反馈等"""
    with get_db() as conn:
        record = get_one(conn, "interview_records", condition_expr="record_id = %s AND user_id = %s", condition_values=[record_id, user_id])
        if not record:
            return False
        delete(conn, "interview_records", {"record_id": record_id})
        delete(conn, "favorites", {"record_id": record_id})
        delete(conn, "browse_history", {"record_id": record_id})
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