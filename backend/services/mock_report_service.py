import uuid
import json
import re
from datetime import datetime
from database import get_db
from db_operations import insert, get_one, get_all
from services.llm_service import deepseek_v4_client
from config import DEEPSEEK_V4_MODEL
from services.prompt_cache import get_cached_system_prompt
import re

# JSON 字段列表 - 这些字段从 MySQL 读取时是字符串，需要自动解析
_JSON_FIELDS = ["qa_pairs", "audio_urls"]

MOCK_EVALUATE_SYSTEM_PROMPT = """你是资深面试辅导专家。仅输出JSON，无多余文字。

## 评分标准(0-10分)
对比参考回答评分：要点覆盖(0-7分)+逻辑表达(0-3分)
10:完美 9-8:优秀 7-6:良好 5-4:合格 3-0:较差

输出JSON数组，格式：
[
  {"score":8,"feedback":"整体不错","expert_evaluation":"优缺点分析，纯文本不带【】标记","interview_tips":["建议1","建议2","建议3"]}
]"""

def _parse_json_fields(report: dict) -> dict:
    """解析 MySQL JSON 字段"""
    if report:
        for field in _JSON_FIELDS:
            if field in report and isinstance(report[field], str):
                try:
                    report[field] = json.loads(report[field])
                except (json.JSONDecodeError, TypeError):
                    pass
    return report

def _format_datetime_fields(report: dict) -> dict:
    """将 datetime 对象转为 ISO 格式字符串"""
    if report:
        for key, value in list(report.items()):
            if isinstance(value, datetime):
                report[key] = value.isoformat()
    return report

def create_mock_report(user_id: str, record_id: str, audio_filename: str, title: str, qa_pairs: list, total_score: int, max_score: int, audio_urls: list = None):
    report_id = str(uuid.uuid4())
    with get_db() as conn:
        insert(conn, "mock_interview_reports", {
            "report_id": report_id,
            "user_id": user_id,
            "record_id": record_id,
            "title": title,
            "audio_filename": audio_filename,
            "qa_pairs": qa_pairs,
            "audio_urls": audio_urls or [],
            "total_score": total_score,
            "max_score": max_score,
            "status": "completed",
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        })
    return report_id

def get_user_mock_reports(user_id: str, page: int = 1, page_size: int = 20):
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) as cnt FROM mock_interview_reports WHERE user_id = %s AND deleted != 1",
            [user_id]
        )
        total_row = cur.fetchone()
        total = total_row['cnt'] if isinstance(total_row, dict) else total_row[0]

        offset = (page - 1) * page_size
        cur.execute(
            "SELECT * FROM mock_interview_reports WHERE user_id = %s AND deleted != 1 "
            "ORDER BY created_at DESC LIMIT %s OFFSET %s",
            [user_id, page_size, offset]
        )
        results = cur.fetchall()
        for r in results:
            _parse_json_fields(r)
            _format_datetime_fields(r)
        return results, total

def _clean_text_content(text: str) -> str:
    """清理文本内容中的多余格式和数字序号"""
    if not text:
        return text
    
    # 移除列表项开头的逗号（如 "1., xxx" -> "1. xxx"）
    text = re.sub(r'(\d+)[\.、\)]\s*[,，]\s*', r'\1. ', text)
    
    # 移除列表项结尾的分号或句号
    text = re.sub(r'(\d+)[\.、\)]\s*(.+?);\s*$', r'\1. \2', text, flags=re.MULTILINE)
    
    # 移除参考回答部分中的数字序号（1. 2. 3.）
    def replace_numbers_in_section(match):
        section = match.group(0)
        # 只在【参考回答】部分替换
        if '【参考回答】' in section:
            # 替换 1. xxx -> 首先，xxx（或保持原样但去掉数字序号）
            # 先找到参考回答部分开始
            parts = section.split('【参考回答】')
            if len(parts) > 1:
                before = parts[0] + '【参考回答】'
                content = parts[1]
                # 去掉所有数字序号开头的行
                content = re.sub(r'^\s*\d+[\.、\)]\s*', '', content, flags=re.MULTILINE)
                return before + content
        return section
    
    text = re.sub(r'【参考回答】.*?(?=【|$)', replace_numbers_in_section, text, flags=re.DOTALL)
    
    # 额外清理：替换所有行开头的数字序号
    lines = text.split('\n')
    cleaned_lines = []
    in_reference = False
    for line in lines:
        if '【参考回答】' in line:
            in_reference = True
        elif '【' in line and '】' in line and '参考回答' not in line:
            in_reference = False
        
        if in_reference:
            # 在参考回答中，移除行首的数字序号
            line = re.sub(r'^\s*\d+[\.、\)]\s*', '', line)
        cleaned_lines.append(line)
    
    text = '\n'.join(cleaned_lines)
    
    return text

def _clean_qa_pairs(qa_pairs: list) -> list:
    """清理问答对中的文本内容"""
    if not qa_pairs:
        return qa_pairs
    
    for qa in qa_pairs:
        if isinstance(qa, dict):
            if "optimized_answer" in qa and isinstance(qa["optimized_answer"], str):
                qa["optimized_answer"] = _clean_text_content(qa["optimized_answer"])
                qa["optimized_answer"] = re.sub(r'\n?【回答思路】[^【]*', '', qa["optimized_answer"]).strip()
                qa["optimized_answer"] = re.sub(r'^【专家评价】\n【专家评价】', '【专家评价】', qa["optimized_answer"]).strip()
                qa["optimized_answer"] = re.sub(r'\n?【面试Tips】[^【]*', '', qa["optimized_answer"]).strip()
            if "feedback" in qa and isinstance(qa["feedback"], str):
                qa["feedback"] = _clean_text_content(qa["feedback"])
            if "suggestions" in qa:
                if isinstance(qa["suggestions"], str):
                    qa["suggestions"] = _clean_text_content(qa["suggestions"])
                elif isinstance(qa["suggestions"], list):
                    qa["suggestions"] = [_clean_text_content(s) if isinstance(s, str) else s for s in qa["suggestions"]]
    return qa_pairs

def get_mock_report(report_id: str, user_id: str):
    with get_db() as conn:
        report = get_one(conn, "mock_interview_reports", 
                      condition_expr="report_id = %s AND user_id = %s AND deleted != 1", 
                      condition_values=[report_id, user_id])
        _parse_json_fields(report)
        _format_datetime_fields(report)
        
        if report and report.get("qa_pairs"):
            report["qa_pairs"] = _clean_qa_pairs(report["qa_pairs"])
        
        if report and report.get("record_id"):
            from pymysql.cursors import DictCursor
            cursor = conn.cursor(DictCursor)
            cursor.execute(
                "SELECT * FROM mock_sessions WHERE record_id = %s AND user_id = %s ORDER BY created_at DESC LIMIT 1",
                [report["record_id"], user_id]
            )
            session = cursor.fetchone()
            if session:
                report["video_url"] = session.get("video_url")
                report["session_id"] = session.get("session_id")
        
        return report

async def batch_evaluate_answers(questions_with_optimized: list, user_answers: list) -> list:
    if not deepseek_v4_client:
        print("[WARN] DeepSeek V4 client not initialized, using fallback")
        return _fallback_result(questions_with_optimized, user_answers)

    prompt_parts = []
    for i, (q_item, ans) in enumerate(zip(questions_with_optimized, user_answers)):
        ref = q_item.get('optimized_answer', '')
        prompt_parts.append(f"问题{i+1}: {q_item['question']}\n回答: {ans}\n参考回答: {ref}")
    user_prompt = f"评估以下回答：\n\n" + "\n\n".join(prompt_parts)

    get_cached_system_prompt(MOCK_EVALUATE_SYSTEM_PROMPT)
    try:
        response = await deepseek_v4_client.chat.completions.create(
            model=DEEPSEEK_V4_MODEL,
            messages=[
                {"role": "system", "content": MOCK_EVALUATE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0,
            max_tokens=4096
        )
        result = response.choices[0].message.content

        if isinstance(result, list):
            data = result
        elif isinstance(result, dict):
            for key in ['data', 'scores', 'result', 'items']:
                if key in result and isinstance(result[key], list):
                    data = result[key]
                    break
            else:
                data = [result]
        else:
            text = result.strip()
            match = re.search(r'```json\s*(\[.*?\])\s*```', text, re.DOTALL)
            if match:
                json_str = match.group(1)
            else:
                start = text.find('[')
                end = text.rfind(']')
                if start != -1 and end != -1:
                    json_str = text[start:end+1]
                else:
                    raise ValueError("No JSON array found")
            data = json.loads(json_str)
            if not isinstance(data, list):
                data = [data]

        # 处理每个结果，添加优化回答
        processed_data = []
        for i, item in enumerate(data):
            if 'suggestions' not in item:
                item['suggestions'] = item.get('interview_tips', [])
            if not isinstance(item['suggestions'], list):
                item['suggestions'] = [str(item['suggestions'])]

            # 获取原始参考回答
            original_optimized = questions_with_optimized[i]['optimized'] if i < len(questions_with_optimized) else ""

            # 从原始参考回答中提取【参考回答】部分
            reference_answer = ""
            if '【参考回答】' in original_optimized:
                parts = original_optimized.split('【参考回答】')
                if len(parts) > 1:
                    ref_part = parts[1]
                    next_marker = ref_part.find('【')
                    if next_marker != -1:
                        reference_answer = ref_part[:next_marker].strip()
                    else:
                        reference_answer = ref_part.strip()
            if not reference_answer:
                print(f"[DEBUG] 参考回答为空！original_optimized=\n{original_optimized[:500]}")

            # 提取原始参考回答内容构建优化回答
            expert_eval = item.get('expert_evaluation', '') or item.get('feedback', '')
            expert_eval = re.sub(r'^【专家评价】\s*', '', expert_eval).strip()

            # 提取原始参考回答内容
            ref_content = reference_answer
            if not ref_content and '【参考回答】' in original_optimized:
                after_ref = original_optimized.split('【参考回答】', 1)[1]
                next_marker = after_ref.find('【')
                ref_content = (after_ref[:next_marker] if next_marker != -1 else after_ref).strip()
            if not ref_content and '【专家评价】' in original_optimized:
                # 旧版数据：没有【参考回答】标记，取【专家评价】之后全部内容
                after_eval = original_optimized.split('【专家评价】', 1)[1] if '【专家评价】' in original_optimized else original_optimized
                next_marker = after_eval.find('【')
                ref_content = (after_eval[:next_marker] if next_marker != -1 else after_eval).strip()
            if not ref_content:
                ref_content = original_optimized[:1000]

            optimized_content = f"【专家评价】\n{expert_eval}\n\n【参考回答】\n{ref_content}"

            item['optimized_answer'] = optimized_content
            processed_data.append(item)

        if not processed_data:
            print("[WARN] batch_evaluate_answers: DeepSeek 返回空数组, 使用兜底结果")
            return _fallback_result(questions_with_optimized, user_answers)
        return processed_data
    except Exception as e:
        print(f"DeepSeek V4 评分失败: {e}")
        return _fallback_result(questions_with_optimized, user_answers)


def _fallback_result(questions_with_optimized, user_answers):
    fallback_data = []
    for i, (q_item, ans) in enumerate(zip(questions_with_optimized, user_answers)):
        original_optimized = q_item['optimized']
        cleaned = re.sub(r'\n?【回答思路】[^【]*', '', original_optimized).strip()
        fallback_data.append({
            "score": 0,
            "feedback": "评分异常，请重试",
            "optimized_answer": cleaned,
            "suggestions": []
        })
    return fallback_data
