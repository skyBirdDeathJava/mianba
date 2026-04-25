import re

def extract_json_from_text(text: str) -> str:
    """从 LLM 响应中提取 JSON 字符串（去除 markdown 代码块及前后说明文字）"""
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0]
    elif "```" in text:
        parts = text.split("```")
        if len(parts) >= 3:
            text = parts[1]
    if "{" in text and "}" in text:
        first = text.find("{")
        last = text.rfind("}")
        if first < last:
            text = text[first:last+1]
    text = text.replace('**', '').strip()
    text = re.sub(r"([{,]\s*)'([^']+)':", r'\1"\2":', text)
    text = text.replace("'", '"')
    return text

def is_question(text: str) -> bool:
    """简单判断是否是问句"""
    return "？" in text or "?" in text or any(w in text for w in ["什么", "如何", "怎么", "为什么"])