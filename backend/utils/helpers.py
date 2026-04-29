import re
import json

def extract_json_from_text(text: str) -> str:
    """从 LLM 响应中提取 JSON 字符串（去除 markdown 代码块及前后说明文字）"""
    if not text:
        return "{}"
    
    # 先备份原始文本用于调试
    original_text = text
    
    # 去除 markdown 代码块
    if "```json" in text:
        try:
            text = text.split("```json")[1].split("```")[0]
        except:
            pass
    elif "```" in text:
        try:
            parts = text.split("```")
            if len(parts) >= 3:
                text = parts[1]
        except:
            pass
    
    # 提取 JSON 部分 - 找到最外层的 { 和 }
    if "{" in text and "}" in text:
        first = text.find("{")
        last = text.rfind("}")
        if first < last:
            text = text[first:last+1]
    
    text = text.strip()
    
    # 去除加粗标记
    text = text.replace('**', '')
    
    # 处理单引号问题：只替换键中的单引号
    text = re.sub(r"([{,]\s*)'(\w[^']*)'\s*:", r'\1"\2":', text)
    
    # 处理值中的单引号 - 只处理像 'text' 这样的简单字符串值
    # 先匹配 "key": 'value' 模式，替换为 "key": "value"
    text = re.sub(r':\s*\'([^\']*)\'', r': "\1"', text)
    
    # 检查是否可能被截断了
    if len(text) > 100 and (text.count('{') > text.count('}') or text.count('"') % 2 != 0):
        print(f"[WARN] JSON might be truncated. Original text start: {original_text[:200]}...")
        # 尝试修复不完整的JSON
        text = fix_truncated_json(text)
    
    return text

def fix_truncated_json(text: str) -> str:
    """尝试修复被截断的JSON"""
    if not text:
        return "{}"
    
    # 检查括号是否平衡
    open_braces = text.count('{')
    close_braces = text.count('}')
    
    if open_braces > close_braces:
        # 尝试找到最后一个完整的结构
        last_good_place = text.rfind(']}')
        if last_good_place > 0:
            text = text[:last_good_place + 2]
        else:
            # 尝试从末尾去掉一些内容
            last_comma = text.rfind(',')
            if last_comma > 0:
                text = text[:last_comma] + ']}'
    
    return text

def safe_json_loads(text: str, default=None):
    """安全地解析 JSON，处理各种异常情况"""
    if not text:
        return default
    
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        print(f"[WARN] JSON parse error: {e}")
        # 尝试修复常见问题
        fixed = fix_json_text(text)
        try:
            return json.loads(fixed)
        except json.JSONDecodeError as e2:
            print(f"[WARN] Fixed JSON also failed: {e2}")
            # 尝试更激进的修复
            try:
                # 尝试补全不完整的JSON（如果被截断了）
                if text.strip().endswith('"') or text.strip().endswith("'"):
                    return default
                # 尝试提取已有的有效部分
                valid_json = extract_valid_json_part(text)
                if valid_json:
                    try:
                        return json.loads(valid_json)
                    except:
                        pass
                return default
            except:
                return default
    return default

def fix_json_text(text: str) -> str:
    """尝试修复无效的 JSON 文本"""
    if not text:
        return "{}"

    # 处理字符串值中未转义的换行符（LLM 常见问题）
    # 将字符串内部的 \n 替换为空格，但保留 JSON 结构中的换行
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

    # 去除控制字符
    fixed = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', fixed)

    # 处理不完整的JSON
    if fixed.count('{') > fixed.count('}'):
        last_comma = fixed.rfind(',')
        if last_comma > 0:
            fixed = fixed[:last_comma] + ']}'

    return fixed

def extract_valid_json_part(text: str) -> str:
    """尝试从无效的JSON中提取有效的部分"""
    if not text:
        return ""
    
    # 找到最外层的 { 和 }
    if "{" in text and "}" in text:
        first = text.find("{")
        last = text.rfind("}")
        if first < last:
            # 尝试在这个范围内找到最大的有效JSON
            candidate = text[first:last+1]
            # 检查括号是否平衡
            open_count = candidate.count('{')
            close_count = candidate.count('}')
            if open_count == close_count:
                return candidate
            elif open_count > close_count:
                # 尝试去掉最后不完整的部分
                last_good = candidate.rfind('}')
                if last_good > 0:
                    return candidate[:last_good+1]
    return ""

def is_question(text: str) -> bool:
    """简单判断是否是问句"""
    return "？" in text or "?" in text or any(w in text for w in ["什么", "如何", "怎么", "为什么"])
