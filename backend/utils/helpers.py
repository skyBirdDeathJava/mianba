import re
import json


def mask_phone(text: str) -> str:
    """脱敏手机号：13812345678 -> 138****5678
    也处理 user_13812345678 -> user_138****5678 格式
    """
    if not text:
        return text
    # 匹配 user_13812345678 格式
    text = re.sub(r'(user_)(1[3-9]\d)(\d{4})(\d{4})', r'\1\2****\4', text)
    # 匹配纯手机号 13812345678
    text = re.sub(r'(1[3-9]\d)\d{4}(\d{4})', r'\1****\2', text)
    return text


def clean_asr_text(text: str) -> str:
    """清洗 ASR 文本中的语气词、重复词"""
    if not text:
        return text
    fillers = [r'\s*嗯\s*', r'\s*啊\s*', r'\s*那个\s*', r'\s*然后\s*',
               r'\s*就是说\s*', r'\s*那个那个\s*', r'\s*其实\s*']
    for pattern in fillers:
        text = re.sub(pattern, ' ', text)
    text = re.sub(r'(.)\1{2,}', r'\1', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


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

    # 用栈式匹配找到最外层完整的 JSON 对象（优先方案）
    result = _extract_balanced_json(text)
    if result:
        return result

    # 栈式匹配失败时的回退：取第一个 { 到最后一个 }
    if "{" in text and "}" in text:
        first = text.find("{")
        last = text.rfind("}")
        if first < last:
            candidate = text[first:last + 1]
            # 尝试修复括号不平衡
            open_b = candidate.count('{')
            close_b = candidate.count('}')
            if open_b > close_b:
                # 从右向左截断多余的 {
                trimmed = candidate
                while open_b > close_b:
                    idx = trimmed.rfind('{')
                    if idx < 0:
                        break
                    trimmed = trimmed[:idx] + trimmed[idx+1:]
                    open_b = trimmed.count('{')
                    close_b = trimmed.count('}')
                candidate = trimmed
            # 尝试解析，如果失败则尝试用修复函数
            try:
                json.loads(candidate, strict=False)
                return candidate.strip()
            except json.JSONDecodeError:
                # 尝试用 safe_json_loads 修复
                fixed = safe_json_loads(candidate)
                if fixed is not None:
                    return json.dumps(fixed, ensure_ascii=False)
                return candidate.strip()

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

    # 尝试直接解析（strict=False 允许控制字符）
    try:
        return json.loads(text, strict=False)
    except json.JSONDecodeError:
        pass

    FIX_FUNCTIONS = [
        _fix_control_chars_and_newlines,
        _fix_unescaped_quotes,
        _fix_single_quotes,
        _fix_trailing_commas,
        _fix_missing_commas,
        _fix_truncated,
        _fix_loose_triple_quotes,
        _fix_truncated_object,
    ]

    # 方案一：每个修复函数独立尝试（兼容已有调用方，如复盘、模拟面试）
    for fix_func in FIX_FUNCTIONS:
        try:
            return json.loads(fix_func(text), strict=False)
        except (json.JSONDecodeError, Exception):
            continue

    # 方案二：链式渐进修复作为终极兜底（处理截断等需要多重修复的场景）
    try:
        fixed = text
        for fix_func in FIX_FUNCTIONS:
            fixed = fix_func(fixed)
        return json.loads(fixed, strict=False)
    except (json.JSONDecodeError, Exception):
        pass

    # 所有修复尝试均失败，输出调试信息
    try:
        json.loads(text)
    except json.JSONDecodeError as e:
        pos = e.pos
        start = max(0, pos - 120)
        end = min(len(text), pos + 120)
        context = text[start:end]
        print(f"[ERROR] JSON decode failed at position {pos}: {e.msg}")
        print(f"[ERROR] Context around error: ...{repr(context)}...")
        print(f"[ERROR] Text length={len(text)}, first 200 chars: {text[:200]}")
        print(f"[ERROR] Last 200 chars: {text[-200:]}")
        # 输出错误位置附近的字符码，帮助定位编码问题
        nearby = text[max(0,pos-5):min(len(text),pos+5)]
        print(f"[ERROR] Bytes around pos {pos}: {[ord(c) for c in nearby]}")
        print(f"[ERROR] Chars around pos {pos}: {repr(nearby)}")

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
            result.append('\\n')
            continue
        result.append(ch)
    fixed = ''.join(result)
    fixed = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', fixed)
    return fixed


def _fix_unescaped_quotes(text: str) -> str:
    """修复字符串值中未转义的双引号（例如中文引号嵌套）"""
    in_string = False
    escaped = False
    result = []
    i = 0
    while i < len(text):
        ch = text[i]
        if escaped:
            escaped = False
            result.append(ch)
            i += 1
            continue
        if ch == '\\':
            escaped = True
            result.append(ch)
            i += 1
            continue
        if ch == '"':
            if in_string:
                next_char = text[i + 1] if i + 1 < len(text) else ''
                if next_char in (',', '}', ']', ':', '\n', '\r', ' '):
                    in_string = False
                    result.append(ch)
                else:
                    result.append('\\"')
            else:
                in_string = True
                result.append(ch)
            i += 1
            continue
        if ch == '\n' and not in_string:
            result.append(ch)
            i += 1
            continue
        result.append(ch)
        i += 1
    if in_string:
        result.append('"')
    return ''.join(result)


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


def _fix_missing_commas(text: str) -> str:
    """修复 JSON 中缺失的逗号（LLM 常漏掉逗号）"""
    # 在 "value" "key" 之间加逗号：}"value" 或 }"value" 或 ]"value"
    text = re.sub(r'([}\]"])\s*(")', r'\1,\2', text)
    # 修复数字后面直接跟引号的情况: 1 "b" -> 1, "b"
    text = re.sub(r'(\d)\s+(")', r'\1,\2', text)
    # 修复引号后面直接跟数字的情况: "a" 1 -> "a", 1
    text = re.sub(r'(")\s+(\d)', r'\1,\2', text)
    # 修复 true/false/null 后面直接跟引号的情况
    text = re.sub(r'(true|false|null)\s+(")', r'\1,\2', text)
    # 修复引号后面直接跟 true/false/null 的情况
    text = re.sub(r'(")\s+(true|false|null)', r'\1,\2', text)
    return text


def _fix_truncated(text: str) -> str:
    """用栈式方法修复括号不平衡（被截断的情况），保证关闭顺序正确"""
    stack = []
    in_string = False
    escaped = False
    for ch in text:
        if escaped:
            escaped = False
            continue
        if ch == '\\':
            escaped = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == '{':
            stack.append('}')
        elif ch == '[':
            stack.append(']')
        elif ch == '}' or ch == ']':
            if stack and stack[-1] == ch:
                stack.pop()
    # stack 中剩余的字符是需要补充的关闭符（顺序正确：从内到外）
    text += ''.join(reversed(stack))
    return text


def _fix_truncated_object(text: str) -> str:
    """修复截断导致的JSON对象不完整，如 {"key"} 或 {"key"] 缺少 : value"""
    # 匹配 {"key"} 或 {"key"] 或 {"key}} 等仅有键名没有值的对象
    # 在键名后插入 : null
    text = re.sub(r'\{\s*("[^"}\\]+")\s*([\]\}])', r'{\1: null\2}', text)
    # 也处理像 "key"}} 或 "key"}] 这样的尾部情况
    text = re.sub(r'"\s*\}\}', '": null}}', text)
    text = re.sub(r'"\s*\]', '": null]', text)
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
