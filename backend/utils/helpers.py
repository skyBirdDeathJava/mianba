import re
import json

def extract_json_from_text(text: str) -> dict:
    """从 LLM 响应中提取 JSON"""
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0]
    elif "```" in text:
        parts = text.split("```")
        if len(parts) >= 3:
            text = parts[1]
    # 找到第一个 { 和最后一个 }
    if "{" in text and "}" in text:
        first = text.find("{")
        last = text.rfind("}")
        if first < last:
            text = text[first:last+1]
    text = text.replace('**', '').strip()
    return json.loads(text)

def is_question(text: str) -> bool:
    """简单判断是否是问句"""
    return "？" in text or "?" in text or any(w in text for w in ["什么", "如何", "怎么", "为什么"])