import json
import time
import re
import os
from config import ARK_API_KEY, ARK_BASE_URL, ARK_MODEL, DASHSCOPE_API_KEY, DASHSCOPE_BASE_URL, QWEN_MODEL, DEEPSEEK_MODEL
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
        max_tokens=16000
    )
    result_text = response.choices[0].message.content
    return result_text

async def call_deepseek_llm_async(prompt: str) -> str:
    """异步版本，不阻塞事件循环"""
    import asyncio
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, call_deepseek_llm, prompt)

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
# 规则
1. 识别每个说话人角色（面试官/候选人）
2. 提取面试官→候选人的问答对
3. 对候选人回答：评分(0-100) + 专家优化建议

评分维度：准确性35% + 完整性30% + 逻辑性20% + 表达性15%

输出 JSON：
{
  "speaker_roles": {"说话人0": "面试官/候选人", ...},
  "qa_pairs": [
    {
      "question": {"speaker": "说话人0", "text": "问题"},
      "answer": {"speaker": "说话人1", "text": "回答"},
      "answer_type": "candidate",
      "score": 85,
      "optimized_answer": "含四个部分的分段文本",
      "suggestions": ["建议1", "建议2", "建议3"],
      "problems": "问题分析"
    }
  ],
  "summary": {
    "strengths": ["优势1", "优势2"],
    "improvements": ["待改进1", "待改进2"]
  }
}

重要——optimized_answer 必须按以下四个【】分段展示：

【专家评价】
对用户原始回答进行评价，指出优缺点，说明与优秀回答的差距。语气专业但友善。

【回答思路】
给出回答这类问题的思考框架和逻辑，用第一、第二...或1. 2. 3.分点罗列。

【参考回答】
现在你作为面试官面前的这位候选人，基于提供的简历、项目和工作背景，给出一个让面试官心服口服的回答。要求：
- 角度犀利：直接回应面试官真正想考察的核心能力点，不绕弯子
- 表达核心：结论先行，开门见山给出答案，再用论据支撑
- 结合背景：必须紧扣用户的简历、项目经验、实习经历来回答，让回答真实可信
- 自然扩展：在回答基础上适当展现你的深度思考，但不喧宾夺主
- 口语化流畅：像真实面试场景下的对话，自然不生硬，有温度
- 总分结构：先用一句话概括核心观点，再分层次展开，最后做简短收尾
- 逻辑清晰：用"首先"、"其次"、"再者"等连接词，每个观点一个段落
- 有头有尾：开头用"好的面试官，关于这个问题..."，结尾做简洁总结
- 长度适中（250-450字），重点突出，不要冗长
- 严格禁止使用数字序号列表，必须用自然语言表达层次关系

【亮点提升】
给出让回答更出彩的提升建议，用分点罗列。

段落之间用空行隔开。不要写成一大段文字。

约束：
- 只输出 JSON
- 必须基于对话分析
- 非候选人回答设 answer_type="interviewer"，不输出 score/optimized_answer/suggestions/problems
"""

    context_block = f"""
# 用户背景（如有）
简历：{resume_text or '（无）'}
项目：{project_text or '（无）'}
补充：{extra_context or '（无）'}

# 面试对话
{dialogue_text}
"""

    return f"""
你是一位资深技术面试辅导专家，同时也是一位资深面试官。分析以下面试对话，按 JSON 格式输出。

特别注意：在生成【参考回答】时，必须深度结合用户提供的简历、项目经验和工作背景，让回答听起来就像是这位候选人本人说的话，真实可信，让面试官眼前一亮。

{compressed_rules}

{context_block}
"""

def recognize_audio_file(file_path: str) -> str:
    from services.tos_service import upload_to_tos, generate_presigned_url
    from services.interview_service import recognize_audio_with_url
    tos_key = upload_to_tos(file_path, os.path.basename(file_path))
    tos_url = generate_presigned_url(tos_key) if tos_key else None
    if not tos_url:
        raise Exception("上传失败")
    result = recognize_audio_with_url(tos_url)
    return result.get("full_text", "")