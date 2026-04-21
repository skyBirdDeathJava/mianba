import uuid
import json
import re
from datetime import datetime
from tinydb import Query
from database import get_db
from services.llm_service import call_doubao_llm
import re

def create_mock_report(user_id: str, record_id: str, audio_filename: str, title: str, qa_pairs: list, total_score: int, max_score: int, audio_urls: list = None):
    report_id = str(uuid.uuid4())
    with get_db() as db:
        reports = db.table("mock_interview_reports")
        reports.insert({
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
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        })
    return report_id

def get_user_mock_reports(user_id: str, limit=20):
    with get_db() as db:
        reports = db.table("mock_interview_reports")
        Report = Query()
        results = reports.search(Report.user_id == user_id)
        results.sort(key=lambda x: x["created_at"], reverse=True)
        return results[:limit]

def get_mock_report(report_id: str, user_id: str):
    with get_db() as db:
        reports = db.table("mock_interview_reports")
        Report = Query()
        return reports.get((Report.report_id == report_id) & (Report.user_id == user_id))

def batch_evaluate_answers(questions_with_optimized: list, user_answers: list) -> list:
    prompt_parts = []
    for i, (q_item, ans) in enumerate(zip(questions_with_optimized, user_answers)):
        prompt_parts.append(f"问题{i+1}: {q_item['question']}\n优化参考答案: {q_item['optimized']}\n用户回答: {ans}")
    combined_prompt = f"""
你是一位严格的面试官。请根据每个问题的优化参考答案，对用户的回答进行评分（0-10分）、给出简短评语（feedback），并提供具体的优化建议要点（suggestions），建议要分点列出，每点用序号开头，帮助用户改进回答。

评分标准：
- 对比优化建议答案，用户回答越接近（内容要点、逻辑结构、表达清晰度），得分越高。
- 完全匹配优化建议答案 → 9-10分
- 涵盖大部分要点，少量遗漏 → 7-8分
- 涵盖部分要点，有明显遗漏 → 4-6分
- 仅少量相关或完全偏离 → 0-3分

以下是所有问题及用户回答：

{chr(10).join(prompt_parts)}

请返回一个 JSON 数组，每个元素包含 score, feedback, suggestions，格式如下：
[
  {{
    "score": 整数,
    "feedback": "评语（50字以内）",
    "suggestions": ["建议1", "建议2", ...]
  }},
  ...
]
suggestions 是一个字符串数组，每个字符串是一条具体的优化建议（3-5条）。只返回 JSON 数组，不要有其他文本。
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
        for item in data:
            if 'suggestions' not in item:
                item['suggestions'] = []
            if not isinstance(item['suggestions'], list):
                item['suggestions'] = [str(item['suggestions'])]
        return data
    except Exception as e:
        print(f"批量评分解析失败: {e}, raw: {result}")
        return [{"score": 5, "feedback": "评分异常，请重试", "suggestions": []} for _ in user_answers]