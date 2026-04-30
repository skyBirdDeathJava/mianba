import json
import time
import re
import os
from config import ARK_API_KEY, ARK_BASE_URL, ARK_MODEL, DASHSCOPE_API_KEY, DASHSCOPE_BASE_URL, QWEN_MODEL, DEEPSEEK_MODEL, DEEPSEEK_V4_API_KEY, DEEPSEEK_V4_BASE_URL, DEEPSEEK_V4_MODEL
from utils.helpers import extract_json_from_text
from fastapi import HTTPException

# 豆包客户端
try:
    from volcenginesdkarkruntime import Ark
    ark_client = Ark(base_url=ARK_BASE_URL, api_key=ARK_API_KEY) if ARK_API_KEY else None
except ImportError:
    ark_client = None

# 千问客户端
try:
    from openai import OpenAI
    qwen_client = OpenAI(api_key=DASHSCOPE_API_KEY, base_url=DASHSCOPE_BASE_URL) if DASHSCOPE_API_KEY else None
except ImportError:
    qwen_client = None

# DeepSeek V4 Flash 异步流式客户端
try:
    from openai import AsyncOpenAI
    deepseek_v4_client = AsyncOpenAI(
        api_key=DEEPSEEK_V4_API_KEY,
        base_url=DEEPSEEK_V4_BASE_URL
    ) if DEEPSEEK_V4_API_KEY else None
except ImportError:
    deepseek_v4_client = None

def call_doubao_llm(prompt: str) -> str:
    if not ark_client:
        raise HTTPException(500, "豆包客户端未初始化")
    response = ark_client.chat.completions.create(
        model=ARK_MODEL,
        messages=[
            {"role": "system", "content": "你是一位专业的互联网技术面试辅导专家。严格按 JSON 格式返回。"},
            {"role": "user", "content": prompt}
        ],
        temperature=0.1,
        max_tokens=8000
    )
    result_text = response.choices[0].message.content
    return result_text

async def call_doubao_llm_async(prompt: str) -> str:
    """异步版本，不阻塞事件循环"""
    import asyncio
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, call_doubao_llm, prompt)

def call_deepseek_llm(prompt: str) -> str:
    """调用 DeepSeek-V3（通过火山方舟），作为备用长文本模型"""
    if not ark_client:
        raise HTTPException(500, "DeepSeek 客户端未初始化（依赖 Ark SDK）")
    response = ark_client.chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": "你是一位专业的互联网技术面试辅导专家。严格按 JSON 格式返回。"},
            {"role": "user", "content": prompt}
        ],
        temperature=0.1,
        max_tokens=32000
    )
    result_text = response.choices[0].message.content
    finish_reason = response.choices[0].finish_reason
    if finish_reason == "length":
        print(f"[WARN] DeepSeek Ark response truncated (finish_reason=length), response_len={len(result_text)}")
    return result_text

async def call_deepseek_llm_async(prompt: str) -> str:
    """异步版本，不阻塞事件循环"""
    import asyncio
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, call_deepseek_llm, prompt)

async def call_deepseek_v4_flash(prompt: str) -> str:
    """调用 DeepSeek V4 Flash 官方API，异步响应
    使用 AsyncOpenAI 客户端，max_tokens=48000
    """
    if not deepseek_v4_client:
        print("[WARN] DeepSeek V4 client not initialized, falling back to Ark SDK")
        return await call_deepseek_llm_async(prompt)
    try:
        response = await deepseek_v4_client.chat.completions.create(
            model=DEEPSEEK_V4_MODEL,
            messages=[
                {"role": "system", "content": "你是一位专业的互联网技术面试辅导专家。严格按 JSON 格式返回。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=48000
        )
        full_content = response.choices[0].message.content or ""
        if not full_content:
            raise HTTPException(500, "DeepSeek V4 Flash 返回为空")
        return full_content
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] DeepSeek V4 Flash call failed: {e}, falling back to Ark SDK")
        return await call_deepseek_llm_async(prompt)

def call_qwen_long(prompt: str) -> str:
    if not qwen_client:
        raise HTTPException(500, "千问客户端未初始化")
    response = qwen_client.chat.completions.create(
        model=QWEN_MODEL,
        messages=[
            {"role": "system", "content": "你是一位专业的互联网技术面试辅导专家。严格按 JSON 格式返回。"},
            {"role": "user", "content": prompt}
        ],
        temperature=0.1,
        max_tokens=16000
    )
    result_text = response.choices[0].message.content
    return result_text

def build_analysis_prompt(
    dialogue_text: str,
    resume_text: str = "",
    project_text: str = "",
    extra_context: str = ""
) -> str:
    compressed_rules = """
角色识别与问答对提取。候选人答案需评分(0-100)，评分维度：准确性35%|完整性30%|逻辑性20%|表达性15%。

输出JSON格式：
{
  "speaker_roles": {"说话人0": "面试官/候选人"},
  "qa_pairs": [
    {
      "question": {"speaker": "说话人0", "text": "问题"},
      "answer": {"speaker": "说话人1", "text": "回答"},
      "answer_type": "candidate",   // 非候选人则仅输出此字段
      "score": 85,
      "optimized_answer": "【专家评价】...\n\n【回答思路】...\n\n【参考回答】...\n\n【亮点提升】...",
      "suggestions": ["建议1","建议2"],
      "problems": "问题分析"
    }
  ],
  "summary": {"strengths":["优势"], "improvements":["待改进"]}
}

optimized_answer四部分要求：
【专家评价】评价原回答优缺点，指出与优秀回答的差距。
【回答思路】给出思考框架，用第一/第二或1.2.3.表达。
【参考回答】总分总结构，开头如"好的面试官..."，结尾总结。避免数字列表，用"首先/其次/最后"表达逻辑。结合用户简历背景，口语化，200-400字。
【亮点提升】分点列出提升建议。

约束：只输出JSON，遵守上述格式。非候选人回答设置answer_type="interviewer"，不输出score/optimized_answer/suggestions/problems。
"""

    context_block = f"""
[背景] 简历:{resume_text or '无'} 项目:{project_text or '无'} 补充:{extra_context or '无'}
[对话] {dialogue_text}
"""

    return f"""你是资深技术面试辅导专家。按JSON输出分析报告。
{compressed_rules}
{context_block}
"""

def recognize_audio_file(file_path: str) -> str:
    from services.tos_service import upload_to_tos, generate_presigned_url
    from services.interview_service import recognize_audio_fast
    # 压缩音频
    import subprocess
    compressed_path = file_path.rsplit('.', 1)[0] + '_compressed.mp3'
    try:
        cmd = ['ffmpeg', '-y', '-i', file_path, '-ar', '16000', '-ac', '1', '-b:a', '192k', compressed_path]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode == 0 and os.path.exists(compressed_path):
            upload_path = compressed_path
            upload_filename = os.path.splitext(os.path.basename(file_path))[0] + '.mp3'
        else:
            upload_path = file_path
            upload_filename = os.path.basename(file_path)
    except Exception:
        upload_path = file_path
        upload_filename = os.path.basename(file_path)
    tos_key = upload_to_tos(upload_path, upload_filename)
    tos_url = generate_presigned_url(tos_key) if tos_key else None
    # 清理压缩文件
    if upload_path != file_path and os.path.exists(upload_path):
        os.remove(upload_path)
    if not tos_url:
        raise Exception("上传失败")
    result = recognize_audio_fast(tos_url)
    return result.get("full_text", "")