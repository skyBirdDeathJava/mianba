import re
import json


def extract_json_from_text(text: str) -> str:
    """从 LLM 响应中提取 JSON 字符串"""
    if not text:
        return "{}"

    original_text = text

    # 去除 markdown 代码块
    if "```json" in text:
        try:
            text = text.split("```json")[1].split("```")[0]
        except Exception:
            pass
    elif "```" in text:
        try:
            parts = text.split("```")
            if len(parts) >= 3:
                text = parts[1]
        except Exception:
            pass

    # 去除加粗标记
    text = text.replace('**', '')

    # 用栈式匹配找到最外层完整的 JSON 对象
    result = _extract_balanced_json(text)
    if result:
        return result

    # 栈式匹配失败时的回退：取第一个 { 到最后一个 }
    if "{" in text and "}" in text:
        first = text.find("{")
        last = text.rfind("}")
        if first < last:
            text = text[first:last + 1]
            # 尝试修复括号不平衡
            open_b = text.count('{')
            close_b = text.count('}')
            if open_b > close_b:
                text = text[:text.rfind('}') + 1] if '}' in text else text
            return text.strip()

    return "{}"


def _extract_balanced_json(text: str) -> str | None:
    """用栈匹配找到第一个完整的 JSON 对象"""
    stack = []
    in_string = False
    escaped = False
    start = -1

    for i, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if ch == '\\':
            escaped = True
            continue
        if ch == '"' and not escaped:
            in_string = not in_string
            continue
        if in_string:
            continue

        if ch == '{':
            if not stack:
                start = i
            stack.append(ch)
        elif ch == '}':
            if stack:
                stack.pop()
                if not stack and start >= 0:
                    return text[start:i + 1]

    return None


def safe_json_loads(text: str, default=None):
    """安全地解析 JSON，处理各种异常情况"""
    if not text:
        return default

    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 逐级修复尝试
    for fix_func in [_fix_control_chars_and_newlines,
                     _fix_single_quotes,
                     _fix_trailing_commas,
                     _fix_truncated,
                     _fix_loose_triple_quotes]:
        try:
            fixed = fix_func(text)
            return json.loads(fixed)
        except (json.JSONDecodeError, Exception):
            continue

    return default


def _fix_control_chars_and_newlines(text: str) -> str:
    """修复未转义的换行符和控制字符"""
    in_string = False
    escaped = False
    result = []
    for ch in text:
        if escaped:
            escaped = False
            result.append(ch)
            continue
        if ch == '\\':
            escaped = True
            result.append(ch)
            continue
        if ch == '"' and not escaped:
            in_string = not in_string
            result.append(ch)
            continue
        if in_string and ch in '\n\r':
            result.append(' ')
            continue
        result.append(ch)
    fixed = ''.join(result)
    fixed = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', fixed)
    return fixed


def _fix_single_quotes(text: str) -> str:
    """修复单引号"""
    text = re.sub(r"([{,]\s*)'(\w[^']*)'\s*:", r'\1"\2":', text)
    text = re.sub(r':\s*\'([^\']*)\'', r': "\1"', text)
    return text


def _fix_trailing_commas(text: str) -> str:
    """去掉 JSON 中多余的逗号（数组/对象最后一个元素后的逗号）"""
    text = re.sub(r',\s*}', '}', text)
    text = re.sub(r',\s*]', ']', text)
    return text


def _fix_truncated(text: str) -> str:
    """修复括号不平衡（被截断的情况）"""
    diff = text.count('{') - text.count('}')
    if diff > 0:
        text += '}' * diff
    diff = text.count('[') - text.count(']')
    if diff > 0:
        text += ']' * diff
    return text


def _fix_loose_triple_quotes(text: str) -> str:
    """修复多余的引号导致的不匹配"""
    cleaned = []
    in_string = False
    prev = None
    for ch in text:
        if ch == '"' and prev != '\\':
            in_string = not in_string
        cleaned.append(ch)
        prev = ch

    if in_string:
        cleaned.append('"')
    return ''.join(cleaned)


def fix_json_text(text: str) -> str:
    """兼容旧接口"""
    return _fix_control_chars_and_newlines(text)


def extract_valid_json_part(text: str) -> str:
    """兼容旧接口"""
    result = _extract_balanced_json(text)
    return result or ""


def is_question(text: str) -> bool:
    """简单判断是否是问句"""
    return "？" in text or "?" in text or any(w in text for w in ["什么", "如何", "怎么", "为什么"])
