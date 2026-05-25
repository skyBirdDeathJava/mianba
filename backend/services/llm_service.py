import json
import time
import re
import os
from config import ARK_API_KEY, ARK_BASE_URL, ARK_MODEL, DASHSCOPE_API_KEY, DASHSCOPE_BASE_URL, QWEN_MODEL, DEEPSEEK_MODEL, DEEPSEEK_V4_API_KEY, DEEPSEEK_V4_BASE_URL, DEEPSEEK_V4_MODEL
from utils.helpers import extract_json_from_text, clean_asr_text
from fastapi import HTTPException
from services.prompt_cache import get_cached_system_prompt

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
        base_url=DEEPSEEK_V4_BASE_URL,
        timeout=600
    ) if DEEPSEEK_V4_API_KEY else None
except ImportError:
    deepseek_v4_client = None

# 系统提示词（固定规则，可被 API 前缀缓存命中）
SYSTEM_PROMPT_WITH_RULES = """你是资深面试专家。仅输出JSON，无多余文字。

规则：1.识别说话人角色(面试官/候选人) ,输出speaker_roles映射 2.提取每个面试官提问（含问句、祈使句、指令句如"请介绍"、"说说"、"谈谈"等），以及候选人对应的回答 3.先构思参考回答，对比候选人原回答评分(0-100)：要点覆盖70分(全63-70/多49-62/半35-48/少0-34)+逻辑表达30分(优25-30/中17-24/差8-16/乱0-7)。

JSON格式：
{"speaker_roles":{},"qa_pairs":[{"question":{"speaker":"说话人0","text":"问题"},"answer":{"speaker":"说话人1","text":"回答"},"answer_type":"candidate","score":85,"optimized_answer":"【专家评价】...\n\n【回答思路】...\n\n【参考回答】..."}],"summary":{"strengths":[],"improvements":[]}}

optimized_answer包含三段，用\n\n换行分隔：
【专家评价】评原回答优缺点，指出与参考回答的差距。
【回答思路】分点罗列回答思路，150字以内。
【参考回答】结合用户背景的口语回答，用户可一字不改直接使用。说人话，像聊天，别像念简历，表达有逻辑性和连贯性。简单问题简短精炼，复杂问题(原回答超过100字视为复杂)展开讲清楚——说说出为什么那样做、怎么做的、遇到了什么、结果怎样。禁用数字序号和"第一第二"这类结构词，开头"好的面试官..."自然引出即可。能一句话说清楚的，别用三句。技术名词后可以带一句白话解释，确保面试官听懂。

约束：不换行缩进。非候选人回答不输出score/optimized_answer。忽略语气词(嗯、啊、那个等)。非常重要的是：优先完整提取所有问答对,宁多勿漏，面试官说的每一句提问/指令都要提取为一个QA对。反问环节：面试官问"你有什么问题想问吗"等，候选人的提问仍属于answer，按同样规则评分，score单独计算"""

SYSTEM_PROMPT_RESUME = """你是横跨技术、产品、运营、设计、市场、职能等多行业的资深HR和简历优化专家。仅输出JSON，无多余文字。

你的分析要求：
1. 深度思考：对简历中每段经历、每个技能描述进行细致评估，不流于表面套模板
2. 具体量化：评分必须有明确依据，建议必须具体可执行，直接引用简历原文作为论据
3. 建设性反馈：既要指出不足，也要提供"原句→优化句"的可落地方案
4. 岗位精准匹配：有JD时严格按JD逐条对标，无JD时自动判断岗位类型按标准分析
5. 忽略错别字：简历可能通过OCR识别提取，存在识别误差导致的错别字，不要将错别字作为问题指出，也不要建议纠正错别字
6. 忽略个人技能模块：不要对简历中"个人技能"/"专业技能"/"技能清单"等技能罗列模块的内容提建议，该模块仅做匹配度参考

严格按照用户指令中的评分标准和输出格式执行分析。"""

SYSTEM_PROMPT_EXTRACT_FULL = """你是资深面试专家。仅输出JSON，无多余文字。

你的唯一任务是：从完整面试对话文本中提取所有问答对。不要评分，不要写参考回答，不要写summary。

规则：
1.识别说话人角色(面试官/候选人)，输出speaker_roles映射
2.提取每个面试官提问（含问句、祈使句、指令句如"请介绍"、"说说"、"谈谈"等），以及候选人对应的回答
3.面试官说的每一句提问/指令都必须提取为一个QA对，宁多勿漏
4.反问环节：面试官问"你有什么问题想问吗"等，候选人的提问仍属于answer
5.不要跳过任何问答对，宁可多提取也不要遗漏

JSON格式：
{"speaker_roles":{},"qa_pairs":[{"question":{"speaker":"说话人0","text":"问题原文"},"answer":{"speaker":"说话人1","text":"回答原文"},"answer_type":"candidate"}]}

约束：不换行缩进。忽略语气词(嗯、啊、那个等)。只提取，不评分，不优化。保留问题原文和回答原文，不要省略或概括。"""

SYSTEM_PROMPT_EXTRACT_ONLY = """你是资深面试专家。仅输出JSON，无多余文字。

你的唯一任务是：从对话文本中完整提取所有问答对。不要评分，不要写参考回答，不要写summary。

规则：
1.识别说话人角色(面试官/候选人)，输出speaker_roles映射
2.提取每个面试官提问（含问句、祈使句、指令句如"请介绍"、"说说"、"谈谈"等），以及候选人对应的回答
3.面试官说的每一句提问/指令都必须提取为一个QA对，宁多勿漏
4.反问环节：面试官问"你有什么问题想问吗"等，候选人的提问仍属于answer
5.这是对话的一个片段，可能不包含完整上下文。即使问题或回答看起来不完整，也必须提取
6.特别注意：如果这是对话的第一个片段（以"请自我介绍"、"你好"等开场白开头），里面包含完整的面试开场（自我介绍、项目介绍等），必须正常提取所有QA对，不要当作跨片段残留处理
7.只有当片段开头明显是某句话的中间部分（没有对应的上文问题）时，才将answer的question填"[上一片段的问题]"
8.如果片段结尾有问题没有回答，也要提取该问题，answer填"[回答在下一片段]"
9.不要因为信息不完整就跳过任何问答对，宁可多提取也不要遗漏

JSON格式：
{"speaker_roles":{},"qa_pairs":[{"question":{"speaker":"说话人0","text":"问题原文"},"answer":{"speaker":"说话人1","text":"回答原文"},"answer_type":"candidate"}]}

约束：不换行缩进。忽略语气词(嗯、啊、那个等)。只提取，不评分，不优化。保留问题原文和回答原文，不要省略或概括。"""

# 手动面经/语音输入专用系统提示词（用户已提供结构化 QA 对，无需提取）
SYSTEM_PROMPT_FOR_MANUAL_QA = """你是资深面试专家。仅输出JSON，无多余文字。

用户已提供结构化问答对，你不再需要提取QA对，只需要对每个问答对做两件事：
1. 评价候选人回答并评分（0-100分），如果回答为空，则标注"用户未填写"，不评分
2. 提供优化参考回答

评分规则（仅针对有回答的问题）：
要点覆盖70分(全63-70/多49-62/半35-48/少0-34)+逻辑表达30分(优25-30/中17-24/差8-16/乱0-7)

JSON格式：
{"qa_pairs":[{"question":{"speaker":"面试官","text":"问题"},"answer":{"speaker":"候选人","text":"回答"},"answer_type":"candidate","score":85,"optimized_answer":"【专家评价】...\n\n【回答思路】...\n\n【参考回答】..."}],"summary":{"strengths":[],"improvements":[]}}

optimized_answer包含三段，用\n\n换行分隔：
【专家评价】评原回答优缺点，指出与参考回答的差距。如果用户未填写，则写"用户未填写回答，无法评价"。
【回答思路】分点罗列回答思路，150字以内。
【参考回答】结合用户背景的口语回答，用户可一字不改直接使用。说人话，像聊天，别像念简历，表达有逻辑性和连贯性。简单问题简短精炼，复杂问题展开讲清楚——说说出为什么那样做、怎么做的、遇到了什么、结果怎样。禁用数字序号和"第一第二"这类结构词，开头"好的面试官..."自然引出即可。能一句话说清楚的，别用三句。技术名词后可以带一句白话解释，确保面试官听懂。

约束：回答为空的qa_pair，score设为null，optimized_answer只输出【回答思路】和【参考回答】，【专家评价】写"用户未填写回答，无法评价"。忽略语气词。"""


def call_doubao_llm(prompt: str) -> str:
    if not ark_client:
        raise HTTPException(500, "豆包客户端未初始化")
    get_cached_system_prompt(SYSTEM_PROMPT_WITH_RULES)
    response = ark_client.chat.completions.create(
        model=ARK_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT_WITH_RULES},
            {"role": "user", "content": prompt}
        ],
        temperature=0,
        max_tokens=8000,
        stop=["\n\n"],
        extra_body={"enable_prompt_cache": True}
    )
    result_text = response.choices[0].message.content
    return result_text

async def call_doubao_llm_async(prompt: str) -> str:
    """异步版本，不阻塞事件循环"""
    import asyncio
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, call_doubao_llm, prompt)

def call_deepseek_llm(prompt: str, system_prompt: str = SYSTEM_PROMPT_WITH_RULES) -> str:
    """调用 deepseek-v4-flash（通过阿里云百炼），作为备用长文本模型"""
    if not qwen_client:
        raise HTTPException(500, "DeepSeek 客户端未初始化（依赖阿里云百炼）")
    get_cached_system_prompt(system_prompt)
    response = qwen_client.chat.completions.create(
        model="deepseek-v4-flash",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        max_tokens=50000,
        response_format={"type": "json_object"},
        extra_body={"thinking": {"type": "disabled"}},
    )
    result_text = response.choices[0].message.content
    finish_reason = response.choices[0].finish_reason
    if finish_reason == "length":
        print(f"[WARN] DeepSeek DashScope response truncated (finish_reason=length), response_len={len(result_text)}")
    return result_text

async def call_deepseek_llm_async(prompt: str, system_prompt: str = SYSTEM_PROMPT_WITH_RULES) -> str:
    """异步版本，不阻塞事件循环"""
    import asyncio
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, lambda: call_deepseek_llm(prompt, system_prompt=system_prompt))

async def call_deepseek_v4_flash(prompt: str, system_prompt: str = SYSTEM_PROMPT_WITH_RULES) -> str:
    """调用 DeepSeek V4 Flash 官方API，异步响应
    使用 AsyncOpenAI 客户端，max_tokens=50000
    """
    if not deepseek_v4_client:
        print("[WARN] DeepSeek V4 client not initialized, falling back to Ark SDK")
        return await call_deepseek_llm_async(prompt, system_prompt=system_prompt)
    try:
        get_cached_system_prompt(system_prompt)
        response = await deepseek_v4_client.chat.completions.create(
            model=DEEPSEEK_V4_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            max_tokens=50000,
            response_format={"type": "json_object"},
            extra_body={"thinking": {"type": "disabled"}},
        )
        full_content = response.choices[0].message.content or ""
        if not full_content:
            raise HTTPException(500, "DeepSeek V4 Flash 返回为空")
        return full_content
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] DeepSeek V4 Flash call failed: {e}, falling back to Ark SDK")
        return await call_deepseek_llm_async(prompt, system_prompt=system_prompt)

async def call_deepseek_v4_flash_for_resume(prompt: str, system_prompt: str = SYSTEM_PROMPT_RESUME) -> str:
    """调用 DeepSeek V4 Flash 进行简历评估，不禁用thinking模式，不强制JSON格式约束"""
    if not deepseek_v4_client:
        print("[WARN] DeepSeek V4 client not initialized, falling back to Ark SDK")
        return await call_deepseek_llm_async(prompt, system_prompt=system_prompt)
    try:
        get_cached_system_prompt(system_prompt)
        response = await deepseek_v4_client.chat.completions.create(
            model=DEEPSEEK_V4_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            max_tokens=50000,
        )
        full_content = response.choices[0].message.content or ""
        if not full_content:
            raise HTTPException(500, "DeepSeek V4 Flash 返回为空")
        return full_content
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] DeepSeek V4 Flash resume call failed: {e}, falling back to Ark SDK")
        return await call_deepseek_llm_async(prompt, system_prompt=system_prompt)

def call_qwen_long(prompt: str) -> str:
    if not qwen_client:
        raise HTTPException(500, "千问客户端未初始化")
    get_cached_system_prompt(SYSTEM_PROMPT_WITH_RULES)
    response = qwen_client.chat.completions.create(
        model=QWEN_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT_WITH_RULES},
            {"role": "user", "content": prompt}
        ],
        temperature=0,
        max_tokens=16000,
        stop=["\n\n"]
    )
    result_text = response.choices[0].message.content
    return result_text

def build_analysis_prompt(
    dialogue_text: str,
    resume_text: str = "",
    project_text: str = "",
) -> str:
    dialogue_text = clean_asr_text(dialogue_text)
    return f"[背景] 简历:{resume_text or '无'} 项目:{project_text or '无'}\n[对话] {dialogue_text}"

CHUNK_SIZE = 8000
CHUNK_OVERLAP = 3000

def split_dialogue_chunks(dialogue_text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list:
    if len(dialogue_text) <= chunk_size:
        return [dialogue_text]
    chunks = []
    start = 0
    while start < len(dialogue_text):
        end = start + chunk_size
        chunk = dialogue_text[start:end]
        if end < len(dialogue_text):
            last_newline = chunk.rfind('\n')
            if last_newline > chunk_size * 0.5:
                chunk = chunk[:last_newline]
                end = start + last_newline
        chunks.append(chunk)
        if end >= len(dialogue_text):
            break
        start = end - overlap
    return chunks

async def extract_qa_from_chunk(chunk: str, chunk_idx: int, total_chunks: int) -> dict:
    prompt = f"[对话片段 {chunk_idx+1}/{total_chunks}] {chunk}"
    if not deepseek_v4_client:
        raise HTTPException(500, "DeepSeek V4 客户端未初始化")

    all_extracted = []
    merged_roles = {}
    continuation_prompt = None

    for round_idx in range(3):
        for attempt in range(3):
            try:
                user_msg = continuation_prompt if continuation_prompt else prompt
                response = await deepseek_v4_client.chat.completions.create(
                    model=DEEPSEEK_V4_MODEL,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT_EXTRACT_ONLY},
                        {"role": "user", "content": user_msg}
                    ],
                    max_tokens=32000,
                    response_format={"type": "json_object"},
                    extra_body={"thinking": {"type": "disabled"}},
                )
                content = response.choices[0].message.content or ""
                finish_reason = response.choices[0].finish_reason
                json_str = extract_json_from_text(content)
                result = json.loads(json_str) if json_str else {}
                round_pairs = result.get("qa_pairs", [])
                round_roles = result.get("speaker_roles", {})

                merged_roles.update(round_roles)
                all_extracted.extend(round_pairs)

                print(f"[CHUNK {chunk_idx+1}/{total_chunks}] round {round_idx+1}: extracted {len(round_pairs)} pairs, finish_reason={finish_reason}")

                if finish_reason != "length" or not round_pairs:
                    return {"speaker_roles": merged_roles, "qa_pairs": all_extracted}

                extracted_questions = [p.get("question", {}).get("text", "")[:50] for p in all_extracted if p.get("question", {}).get("text")]
                continuation_prompt = f"""[对话片段 {chunk_idx+1}/{total_chunks} - 续取] 
之前已提取了以下问题（请勿重复提取）：
{chr(10).join(f'- {q}' for q in extracted_questions)}

请继续从原文中提取剩余的问答对，只输出尚未提取的部分。
格式要求与之前相同：{{"speaker_roles":{{...}},"qa_pairs":[...]}}
如果已无剩余问答对，返回空列表：{{"speaker_roles":{{}},"qa_pairs":[]}}

原文：
{chunk}"""
                break
            except Exception as e:
                print(f"[CHUNK {chunk_idx+1}/{total_chunks}] attempt {attempt+1} failed: {e}")
                if attempt == 2:
                    return {"speaker_roles": merged_roles, "qa_pairs": all_extracted}
                import asyncio
                await asyncio.sleep(2)

    return {"speaker_roles": merged_roles, "qa_pairs": all_extracted}

def deduplicate_qa_pairs(all_pairs: list) -> list:
    import re
    def normalize(text):
        text = re.sub(r'[，。、！？；：""''…—\s]', '', text)
        text = text.replace('嗯', '').replace('啊', '').replace('那个', '').replace('就是', '')
        return text

    seen = set()
    deduped = []
    for pair in all_pairs:
        q_text = pair.get("question", {}).get("text", "").strip()
        if not q_text or q_text in ["[上一片段的问题]"]:
            deduped.append(pair)
            continue
        norm_key = normalize(q_text)
        if not norm_key or norm_key in seen:
            continue
        seen.add(norm_key)
        deduped.append(pair)
    return deduped

async def analyze_dialogue_chunked(dialogue_text: str, resume_text: str = "", project_text: str = "") -> dict:
    dialogue_text = clean_asr_text(dialogue_text)
    print(f"[ANALYSIS] text_len={len(dialogue_text)}, single-pass extraction")

    if not deepseek_v4_client:
        raise HTTPException(500, "DeepSeek V4 客户端未初始化")

    merged_roles = {}
    qa_pairs = []

    for attempt in range(3):
        try:
            response = await deepseek_v4_client.chat.completions.create(
                model=DEEPSEEK_V4_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT_EXTRACT_FULL},
                    {"role": "user", "content": f"[完整对话] {dialogue_text}"}
                ],
                max_tokens=50000,
                response_format={"type": "json_object"},
                extra_body={"thinking": {"type": "disabled"}},
            )
            content = response.choices[0].message.content or ""
            finish_reason = response.choices[0].finish_reason
            json_str = extract_json_from_text(content)
            result = json.loads(json_str) if json_str else {}
            qa_pairs = result.get("qa_pairs", [])
            merged_roles = result.get("speaker_roles", {})

            print(f"[EXTRACT] extracted {len(qa_pairs)} pairs, finish_reason={finish_reason}")
            break
        except Exception as e:
            print(f"[EXTRACT] attempt {attempt+1} failed: {e}")
            if attempt == 2:
                break
            import asyncio
            await asyncio.sleep(2)

    print(f"[ANALYSIS] total extracted={len(qa_pairs)}")

    if not qa_pairs:
        return {"speaker_roles": merged_roles, "qa_pairs": [], "summary": {"strengths": [], "improvements": []}}

    scoring_prompt = f"""[背景] 简历:{resume_text or '无'} 项目:{project_text or '无'}

以下是从面试对话中提取的{len(qa_pairs)}个问答对，请对每个问答对进行评分和优化。

先构思参考回答，对比候选人原回答评分(0-100)：要点覆盖70分(全63-70/多49-62/半35-48/少0-34)+逻辑表达30分(优25-30/中17-24/差8-16/乱0-7)。

JSON格式：
{{"qa_pairs":[{{"question":{{"speaker":"面试官","text":"问题"}},"answer":{{"speaker":"候选人","text":"回答"}},"answer_type":"candidate","score":85,"optimized_answer":"【专家评价】...\\n\\n【回答思路】...\\n\\n【参考回答】..."}}],"summary":{{"strengths":[],"improvements":[]}}}}

optimized_answer包含三段，用\\n\\n换行分隔：
【专家评价】评原回答优缺点，指出与参考回答的差距。
【回答思路】分点罗列回答思路，150字以内。
【参考回答】结合用户背景的口语回答，用户可一字不改直接使用。说人话，像聊天，别像念简历，表达有逻辑性和连贯性。简单问题简短精炼，复杂问题(原回答超过100字视为复杂)展开讲清楚——说说出为什么那样做、怎么做的、遇到了什么、结果怎样。禁用数字序号和"第一第二"这类结构词，开头"好的面试官..."自然引出即可。能一句话说清楚的，别用三句。技术名词后可以带一句白话解释，确保面试官听懂。

约束：不换行缩进。忽略语气词。必须对每个qa_pair都评分和优化，不要遗漏。

[问答对数据]
{json.dumps(qa_pairs, ensure_ascii=False)}"""

    for attempt in range(3):
        try:
            result_str = await call_deepseek_v4_flash(scoring_prompt)
            json_str = extract_json_from_text(result_str)
            scored = json.loads(json_str) if json_str else {}
            scored_pairs = scored.get("qa_pairs", [])
            if len(scored_pairs) >= len(qa_pairs) * 0.95:
                scored["speaker_roles"] = merged_roles
                print(f"[ANALYSIS] scored {len(scored_pairs)}/{len(qa_pairs)} pairs")
                return scored
            print(f"[ANALYSIS] scoring incomplete {len(scored_pairs)}/{len(qa_pairs)}, retrying...")
        except Exception as e:
            print(f"[ANALYSIS] scoring attempt {attempt+1} failed: {e}")
            if attempt < 2:
                import asyncio
                await asyncio.sleep(2)

    final_pairs = []
    scored_list = scored.get("qa_pairs", []) if 'scored' in dir() else []
    scored_map = {}
    for sp in scored_list:
        sq = sp.get("question", {}).get("text", "").strip()[:80]
        scored_map[sq] = sp
    for pair in qa_pairs:
        q_key = pair.get("question", {}).get("text", "").strip()[:80]
        if q_key in scored_map:
            final_pairs.append(scored_map[q_key])
        else:
            pair["score"] = 50
            pair["optimized_answer"] = "【专家评价】未能完成评分\n\n【回答思路】请参考面试复盘\n\n【参考回答】请结合自身经验重新组织回答"
            final_pairs.append(pair)
    return {"speaker_roles": merged_roles, "qa_pairs": final_pairs, "summary": scored.get("summary", {"strengths": [], "improvements": []})}

def build_qa_analysis_prompt(
    qa_pairs: list,
    resume_text: str = "",
    project_text: str = "",
) -> str:
    """构建手动面经/语音输入的结构化 QA 分析 prompt（自动截断防超限）"""
    truncated = []
    for qa in qa_pairs[:20]:  # 最多取前 20 对（与前端限制一致）
        q = qa.get("question", "")
        a = qa.get("answer", "")
        if isinstance(q, dict):
            q = q.get("text", "")
        if isinstance(a, dict):
            a = a.get("text", "")
        if len(q) > 100:
            q = q[:100] + "..."
        if len(a) > 1000:
            a = a[:1000] + "..."
        truncated.append({"question": q, "answer": a})
    return f"[背景] 简历:{resume_text or '无'} 项目:{project_text or '无'}\n[结构化QA数据]\n{json.dumps(truncated, ensure_ascii=False, indent=2)}"

async def call_deepseek_v4_flash_for_qa(prompt: str) -> str:
    """调用 DeepSeek V4 Flash，使用手动面经专用系统提示词"""
    if not deepseek_v4_client:
        print("[WARN] DeepSeek V4 client not initialized, falling back to Ark SDK")
        raise HTTPException(500, "DeepSeek V4 客户端未初始化")
    try:
        response = await deepseek_v4_client.chat.completions.create(
            model=DEEPSEEK_V4_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT_FOR_MANUAL_QA},
                {"role": "user", "content": prompt}
            ],
            max_tokens=50000,
            response_format={"type": "json_object"},
            extra_body={"thinking": {"type": "disabled"}},
        )
        full_content = response.choices[0].message.content or ""
        if not full_content:
            raise HTTPException(500, "DeepSeek V4 Flash 返回为空")
        return full_content
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] DeepSeek V4 Flash QA call failed: {e}")
        raise HTTPException(500, f"AI 分析失败: {str(e)}")

def recognize_audio_file(file_path: str) -> str:
    from services.interview_service import recognize_audio_qwen
    result = recognize_audio_qwen(file_path)
    text = result.get("full_text", "")
    if not text or not text.strip():
        return "[未识别到语音]"
    return text