import json
import time
import re
import os
from config import ARK_API_KEY, ARK_BASE_URL, ARK_MODEL, DASHSCOPE_API_KEY, DASHSCOPE_BASE_URL, QWEN_MODEL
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
            {"role": "system", "content": "你是一位专业的互联网技术面试辅导专家。请严格按照 JSON 格式返回结果。"},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3,
        max_tokens=12000,
        extra_body={"thinking": {"type": "enabled"}}
    )
    result_text = response.choices[0].message.content
    return result_text

def call_qwen_long(prompt: str) -> str:
    if not qwen_client:
        raise HTTPException(500, "千问客户端未初始化")
    response = qwen_client.chat.completions.create(
        model=QWEN_MODEL,
        messages=[
            {"role": "system", "content": "你是一位专业的互联网技术面试辅导专家。请严格按照 JSON 格式返回结果。"},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3,
        max_tokens=8000
    )
    result_text = response.choices[0].message.content
    return result_text

def build_analysis_prompt(
    dialogue_text: str,
    resume_text: str = "",
    project_text: str = "",
    extra_context: str = ""
) -> str:
    role_section = """
# 角色设定
你是一位资深的互联网技术面试辅导专家，拥有以下能力：
- 10年以上技术面试经验，熟悉各互联网大厂（阿里、腾讯、字节、百度等）的面试标准和考察重点
- 精通后端、前端、测开、客户端、运维等岗位的技术栈和面试要点
- 擅长分析面试回答的优缺点，并能给出具体、可执行的优化建议
- 能够将抽象的回答思路转化为具体的表达技巧
"""

    task_section = """
# 任务目标
请分析用户提供的面试对话，完成以下任务：

1. **角色识别**：判断每个说话人是"面试官"还是"候选人"
2. **问答对提取**：提取出所有"面试官问题 → 候选人回答"的配对
3. **回答优化**：针对每个候选人的回答，生成优化后的答案
4. **给出建议**：提供回答思路、逻辑框架和具体可执行的改进建议
5. **问题诊断**：分析原始回答存在的问题和不足
6. **回答打分**：给每道题候选人的回答打分（满分100）
"""

    scoring_rules_section = """
# 评分规则

## 5.1 评分标准
每道题满分100分，根据以下维度评分：

| 维度 | 权重 | 评分标准 |
|------|------|----------|
| 准确性 | 35% | 答案内容是否准确、是否符合事实和技术规范 |
| 完整性 | 30% | 回答是否覆盖问题所有要点、是否完整全面 |
| 逻辑性 | 20% | 回答逻辑是否清晰、层次是否分明 |
| 表达性 | 15% | 表达是否流畅、专业、简洁 |

## 5.2 分数对应等级
- 90-100分：优秀（接近完美，符合大厂标准）
- 75-89分：良好（回答不错，但有改进空间）
- 60-74分：及格（基本能回答，但有明显不足）
- 40-59分：较差（回答不够好，需要大幅改进）
- 0-39分：很差（回答不切题或没回答）

## 5.3 打分依据
主要对比候选人原始回答和优化后答案的差距：
- 差距小，得分高
- 差距大，得分低
- 未回答得0分
"""

    rules_section = """
# 判断规则

## 3.1 角色识别规则
| 特征 | 判定为面试官 | 判定为候选人 |
|------|-------------|-------------|
| 提问频率 | 主动提问、追问、引导 | 回答问题、偶尔反问 |
| 发言模式 | 问句为主，包含"请回答"、"你怎么看" | 陈述为主，包含"我认为"、"我的项目是" |
| 反馈用语 | 包含"好的"、"可以"、"那我们来聊一下" | 包含"谢谢"、"明白了"、"我理解" |
| 内容特征 | 考察知识、追问细节、给出反馈 | 介绍经历、回答问题、展示能力 |

## 3.2 问题识别规则
只有**面试官说的**才算问题，候选人的反问（如"对吧？"、"是吗？"）不算独立问题。

判断标准：
- 包含问号（？/?）且主语是面试官 → 算问题
- 包含疑问词（什么、如何、怎么、为什么、哪、谁、多少）且面试官说的 → 算问题
- 候选人说"我想问一下"、"请教" → 不算面试官的问题，标记为候选人提问

## 3.3 问答对配对规则
- 面试官的问题 → 紧接着的候选人发言（可能跨多句） → 配成一对
- 如果候选人连续回答多句，合并为一个回答
- 如果面试官连续追问，每个追问单独配对
- 如果候选人未回答或拒绝回答，标记 answer.text = "[未回答]"
"""

    constraints_section = """
# 约束与要求

## 4.1 内容约束
- ✅ 必须基于对话内容进行分析，不要编造对话中不存在的信息
- ✅ 优化答案必须结合用户提供的简历/项目背景（如有），给出个性化建议
- ✅ 如果缺少背景信息导致无法精准优化，请在 suggestions 中提示用户补充
- ❌ 禁止输出与面试无关的内容
- ❌ 禁止对面试官的回答进行优化（只优化候选人的回答）

## 4.2 质量要求
- 优化答案应比原始回答更专业、更有条理、更突出亮点
- 建议必须是具体可执行的（如"用STAR法则重构回答"而不是"回答得更好"）
- 问题诊断要精准，指出具体的表达问题而非笼统批评
"""

    output_section = """
# 输出规范

请严格按照以下 JSON 格式返回结果，不要有任何额外文字：

{
    "speaker_roles": {
        "说话人0": "面试官/候选人",
        "说话人1": "面试官/候选人"
    },
    "qa_pairs": [
        {
            "question": {
                "speaker": "说话人0",
                "text": "面试官问的问题原文"
            },
            "answer": {
                "speaker": "说话人1",
                "text": "候选人的回答原文（如果未回答则填'[未回答]'）"
            },
            "answer_type": "candidate",
            "optimized_answer": "优化后的答案（仅当 answer_type = candidate 时填写）",
            "suggestions": "回答思路和建议，用序号列出3-5条（仅当 answer_type = candidate 时填写）",
            "problems": "原始回答存在的问题分析（仅当 answer_type = candidate 时填写）",
            "score": 85
        }
    ],
    "summary": {
        "strengths": ["优势1", "优势2", ...],
        "improvements": ["待改进1", "待改进2", ...]
    }
}

字段说明：
- speaker_roles: 必填，每个说话人的角色
- qa_pairs: 必填，问答对数组
- answer_type: 可选值 "candidate"（候选人回答）或 "interviewer"（面试官回答）
- 当 answer_type = "interviewer" 时，不输出 optimized_answer/suggestions/problems/score
- score: 仅当 answer_type = candidate 时填写，0-100的整数，表示该题得分
- summary: 必填，包含本次面试的整体优势和待改进点
"""

    context_section = """
# 用户背景资料
以下是根据用户上传的资料提取的信息，请在优化答案时结合使用：

## 简历信息
{resume_text}

## 项目/实习经历
{project_text}

## 用户补充说明
{extra_context}

使用说明：
- 如果某部分为空，忽略该部分
- 优化答案时，尽量引用用户真实的项目经历和技术栈，例如：用户简历中提到"使用Redis实现分布式锁"，优化时可以说"根据你的简历，你在XX项目中使用了Redis..."
- 如果背景资料不足以给出精准建议，在 suggestions 中提示用户补充
"""

    dialogue_section = """
# 面试对话内容
{dialogue_text}
"""

    final_instruction = """
# 最后强调
1. 只输出 JSON，不要有任何解释性文字
2. JSON 必须格式正确，可以被 json.loads() 直接解析
3. 字符串中的双引号需要转义（\\"），换行符转义为 \\n
4. 如果对话中没有候选人的回答，qa_pairs 返回空数组 []
"""

    prompt = f"""
{role_section}

{task_section}

{rules_section}

{scoring_rules_section}

{constraints_section}

{output_section}

{context_section.format(
    resume_text=resume_text or "（用户未提供简历信息）",
    project_text=project_text or "（用户未提供项目经历）",
    extra_context=extra_context or "（无补充说明）"
)}

{dialogue_section.format(dialogue_text=dialogue_text)}

{final_instruction}
"""

    return prompt

def recognize_audio_file(file_path: str) -> str:
    from services.tos_service import upload_to_tos, generate_presigned_url
    from services.interview_service import recognize_audio_with_url
    tos_key = upload_to_tos(file_path, os.path.basename(file_path))
    tos_url = generate_presigned_url(tos_key) if tos_key else None
    if not tos_url:
        raise Exception("上传失败")
    result = recognize_audio_with_url(tos_url)
    return result.get("full_text", "")