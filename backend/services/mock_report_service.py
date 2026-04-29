import uuid
import json
import re
from datetime import datetime
from database import get_db
from db_operations import insert, get_one, get_all
from services.llm_service import call_doubao_llm
import re

# JSON 字段列表 - 这些字段从 MySQL 读取时是字符串，需要自动解析
_JSON_FIELDS = ["qa_pairs", "audio_urls"]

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

def get_user_mock_reports(user_id: str, limit=20):
    with get_db() as conn:
        results = get_all(conn, "mock_interview_reports", {"user_id": user_id})
        for r in results:
            _parse_json_fields(r)
            _format_datetime_fields(r)
        results.sort(key=lambda x: x["created_at"], reverse=True)
        return results[:limit]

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
                      condition_expr="report_id = %s AND user_id = %s", 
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

def batch_evaluate_answers(questions_with_optimized: list, user_answers: list) -> list:
    prompt_parts = []
    for i, (q_item, ans) in enumerate(zip(questions_with_optimized, user_answers)):
        prompt_parts.append(f"问题{i+1}: {q_item['question']}\n用户回答: {ans}")
    combined_prompt = f"""
你是一位资深技术面试辅导专家。请对用户的回答进行全面评估。

## 评分标准（0-10分制）
- 10分：回答完美
- 9-8分：非常优秀，涵盖所有核心要点，表达清晰
- 7-6分：良好，涵盖大部分要点，略有遗漏或表达不够精炼
- 5-4分：合格，涵盖部分要点，有明显遗漏或逻辑不够清晰
- 3-0分：较差，仅少量相关或完全偏离

## 评价维度
1. **准确性**（35%）：回答内容是否准确无误
2. **完整性**（30%）：是否覆盖问题的核心要点
3. **逻辑性**（20%）：表达是否有条理、逻辑清晰
4. **表达性**（15%）：语言表达是否流畅自然

## 输出要求
每个问题的评估应包含：
- **专家评价**：对用户原始回答进行评价，指出优缺点，语气专业但友善
- **面试Tips**：针对用户当前回答给出具体的改进建议，帮助用户提升回答质量

以下是所有问题及用户回答：

{chr(10).join(prompt_parts)}

请返回一个 JSON 数组，每个元素包含 score, feedback, expert_evaluation, interview_tips，格式如下：
[
  {{
    "score": 整数,
    "feedback": "简短评语（50字以内）",
    "expert_evaluation": "专家评价内容",
    "interview_tips": ["建议1", "建议2", "建议3"]
  }},
  ...
]

**注意**：
- interview_tips 是一个字符串数组，包含3-5条具体的优化建议
- 建议要具体、可操作，避免空泛
- 只返回 JSON 数组，不要有其他文本
"""
    result = call_doubao_llm(combined_prompt)
    try:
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
                    # 找到下一个【作为结束
                    next_marker = ref_part.find('【')
                    if next_marker != -1:
                        reference_answer = ref_part[:next_marker].strip()
                    else:
                        reference_answer = ref_part.strip()
            
            # 构建优化回答
            expert_eval = item.get('expert_evaluation', '') or item.get('feedback', '')
            tips = item.get('interview_tips', []) or item.get('suggestions', [])
            
            optimized_content = f"【专家评价】\n{expert_eval}\n\n【参考回答】\n{reference_answer}\n\n【面试Tips】\n"
            for tip in tips:
                optimized_content += f"- {tip}\n"
            
            item['optimized_answer'] = optimized_content
            processed_data.append(item)
        
        return processed_data
    except Exception as e:
        print(f"批量评分解析失败: {e}, raw: {result}")
        # 出错时，我们仍然使用原始参考回答
        fallback_data = []
        for i, (q_item, ans) in enumerate(zip(questions_with_optimized, user_answers)):
            original_optimized = q_item['optimized']
            fallback_data.append({
                "score": 5, 
                "feedback": "评分异常，请重试", 
                "optimized_answer": original_optimized,
                "suggestions": []
            })
        return fallback_data
