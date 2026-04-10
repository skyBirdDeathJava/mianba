from fastapi import FastAPI, UploadFile, File, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import os
import shutil
import uuid
import requests
import time
import json
from datetime import datetime
from dotenv import load_dotenv
import sys

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

APP_ID = os.getenv("VOLCENGINE_APP_ID")
ACCESS_KEY = os.getenv("VOLCENGINE_ACCESS_KEY")
SECRET_KEY = os.getenv("VOLCENGINE_SECRET_KEY")

SUBMIT_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/submit"
QUERY_ENDPOINT = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/query"
RESOURCE_ID = "volc.seedasr.auc"

TEMP_DIR = "./temp"
os.makedirs(TEMP_DIR, exist_ok=True)

try:
    import tos
    print("[OK] TOS SDK installed")
except ImportError:
    print("[ERROR] TOS SDK not installed, run: pip install tos")
    tos = None

AK = os.getenv("VOLCENGINE_TOS_AK")
SK = os.getenv("VOLCENGINE_TOS_SK")
BUCKET = os.getenv("VOLCENGINE_TOS_BUCKET", "interview-audio-2026")
ENDPOINT = os.getenv("VOLCENGINE_TOS_ENDPOINT", "https://tos-cn-beijing.volces.com")
REGION = os.getenv("VOLCENGINE_TOS_REGION", "cn-beijing")

print(f"TOS AK: {AK[:10]}... (len={len(AK)})")
print(f"TOS BUCKET: {BUCKET}")
print(f"TOS ENDPOINT: {ENDPOINT}")
print(f"TOS REGION: {REGION}")

try:
    from volcenginesdkarkruntime import Ark
    print("[OK] volcenginesdkarkruntime installed")
except ImportError:
    print("[ERROR] volcenginesdkarkruntime not installed, run: pip install volcenginesdkarkruntime")
    Ark = None

ARK_API_KEY = os.getenv("ARK_API_KEY")
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
ARK_MODEL = "doubao-seed-2-0-pro-260215"

ark_client = None
if Ark and ARK_API_KEY:
    try:
        ark_client = Ark(
            base_url=ARK_BASE_URL,
            api_key=ARK_API_KEY,
        )
        print(f"[OK] Ark client initialized, model: {ARK_MODEL}")
    except Exception as e:
        print(f"[ERROR] Ark client init failed: {e}")
        ark_client = None
else:
    print("[WARNING] Ark client not initialized (SDK missing or API key not set)")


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
            "problems": "原始回答存在的问题分析（仅当 answer_type = candidate 时填写）"
        }
    ]
}

字段说明：
- speaker_roles: 必填，每个说话人的角色
- qa_pairs: 必填，问答对数组
- answer_type: 可选值 "candidate"（候选人回答）或 "interviewer"（面试官回答）
- 当 answer_type = "interviewer" 时，不输出 optimized_answer/suggestions/problems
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
- 优化答案时，尽量引用用户真实的项目经历和技术栈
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


def call_doubao_llm(prompt: str) -> str:
    if not ark_client:
        raise HTTPException(status_code=500, detail="Ark client not initialized")

    print(f"[INFO] Calling LLM with prompt length: {len(prompt)}")
    print(f"[INFO] Using model: {ARK_MODEL}")

    try:
        response = ark_client.chat.completions.create(
            model=ARK_MODEL,
            messages=[
                {"role": "system", "content": "你是一位专业的互联网技术面试辅导专家。请严格按照 JSON 格式返回结果。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=4000,
            extra_body={
                "thinking": {"type": "disabled"}
            }
        )

        print(f"[DEBUG] Full LLM response: {response}")
        result_text = response.choices[0].message.content
        print(f"[INFO] LLM response received, length: {len(result_text)}")
        print(f"[DEBUG] LLM raw output: {result_text[:500]}...")

        if "```json" in result_text:
            result_text = result_text.split("```json")[1].split("```")[0]
            print(f"[INFO] Extracted JSON from ```json block")
        elif "```" in result_text:
            result_text = result_text.split("```")[1].split("```")[0]
            print(f"[INFO] Extracted JSON from ``` block")

        # 去掉 ** ** 标记
        result_text = result_text.replace('**', '')
        result_text = result_text.strip()
        print(f"[INFO] Cleaned JSON length: {len(result_text)}")
        return result_text

    except Exception as e:
        print(f"[ERROR] LLM call failed: {e}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"LLM call failed: {str(e)}")


class AnalyzeRequest(BaseModel):
    dialogue_text: str
    resume_text: Optional[str] = ""
    project_text: Optional[str] = ""
    extra_context: Optional[str] = ""


def upload_to_tos(file_path, original_filename, user_id=None):
    if not os.path.exists(file_path):
        print(f"[ERROR] file not found: {file_path}")
        return None

    ext = os.path.splitext(original_filename)[1].lower()
    base_name = os.path.splitext(original_filename)[0]
    safe_name = "".join(c for c in base_name if c.isalnum() or c in (' ', '_', '-'))
    safe_name = safe_name.replace(' ', '_')

    now = datetime.now()
    date_dir = now.strftime('%Y%m%d')
    timestamp = now.strftime('%H%M%S')

    if not user_id:
        user_id = uuid.uuid4().hex[:8]

    object_key = f"audio/{date_dir}/{timestamp}_{user_id}_{safe_name}{ext}"

    try:
        client = tos.TosClientV2(ak=AK, sk=SK, endpoint=ENDPOINT, region=REGION)
        print(f"[INFO] uploading: {file_path} -> {object_key}")
        result = client.put_object_from_file(BUCKET, object_key, file_path)
        print(f"[OK] upload done, status={result.status_code}")

        signed_url = client.pre_signed_url(
            http_method=tos.HttpMethodType.Http_Method_Get,
            bucket=BUCKET,
            key=object_key,
            expires=3600
        )
        signed_url_str = signed_url.signed_url
        print(f"[INFO] Signed TOS URL: {signed_url_str[:100]}...")
        return signed_url_str

    except Exception as e:
        print(f"[ERROR] upload failed: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return None


def submit_task(audio_url: str):
    if not APP_ID or not ACCESS_KEY:
        raise HTTPException(status_code=500, detail="API key not configured")

    task_id = str(uuid.uuid4())
    print(f"[INFO] task_id={task_id}")

    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": task_id,
        "X-Api-Sequence": "-1",
        "Content-Type": "application/json"
    }

    request_body = {
        "user": {
            "uid": APP_ID
        },
        "audio": {
            "url": audio_url,
            "format": "mp3",
            "codec": "raw"
        },
        "request": {
            "model_name": "bigmodel",
            "show_utterances": True,
            "enable_speaker_info": True,
            "enable_itn": True,
            "enable_punc": True,
            "enable_ddc": True
        }
    }

    try:
        print(f"[INFO] submitting task to {SUBMIT_ENDPOINT}")
        response = requests.post(SUBMIT_ENDPOINT, json=request_body, headers=headers, timeout=60)
        print(f"[INFO] submit response: status={response.status_code}, body={response.text[:200]}")

        if response.status_code != 200:
            raise HTTPException(status_code=500, detail=f"submit failed: {response.text}")

        x_tt_logid = response.headers.get("X-Tt-Logid", "")
        print(f"[INFO] X-Tt-Logid: {x_tt_logid}")

        if 'X-Api-Status-Code' in response.headers:
            status_code = response.headers['X-Api-Status-Code']
            if status_code != '20000000':
                error_msg = response.headers.get('X-Api-Message', 'Unknown error')
                raise HTTPException(status_code=500, detail=f"API error: {error_msg}")

        return task_id, x_tt_logid

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"API request failed: {str(e)}")


def query_task(task_id: str, x_tt_logid: str = "") -> dict:
    if not APP_ID or not ACCESS_KEY:
        raise HTTPException(status_code=500, detail="API key not configured")

    headers = {
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": task_id,
        "Content-Type": "application/json"
    }
    if x_tt_logid:
        headers["X-Tt-Logid"] = x_tt_logid

    try:
        response = requests.post(QUERY_ENDPOINT, json={}, headers=headers, timeout=60)

        if 'X-Api-Status-Code' in response.headers:
            status_code = response.headers['X-Api-Status-Code']
            print(f"[INFO] Query status code: {status_code}")

            if status_code == '20000001':
                print(f"[INFO] Task still processing...")
                return None
            elif status_code == '20000000':
                full_response = response.json()
                import json
                print(f"[DEBUG] Full response: {json.dumps(full_response, ensure_ascii=False, indent=2)}")
                return full_response
            else:
                error_msg = response.headers.get('X-Api-Message', 'Unknown error')
                raise HTTPException(status_code=500, detail=f"query error: {error_msg}")

        return response.json()

    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"API request failed: {str(e)}")


def recognize_audio_with_url(audio_url: str) -> Dict[str, Any]:
    task_id, x_tt_logid = submit_task(audio_url)
    print(f"[INFO] task submitted: {task_id}, logid: {x_tt_logid}")

    max_retries = 60
    retry_interval = 3

    for i in range(max_retries):
        print(f"[INFO] polling {i+1}/{max_retries}...")
        result = query_task(task_id, x_tt_logid)

        if result is not None:
            if "result" in result:
                result_data = result["result"]
                full_text = result_data.get("text", "")
                raw_text = ""
                
                if "utterances" in result_data:
                    lines = []
                    for u in result_data["utterances"]:
                        additions = u.get("additions", {})
                        speaker = additions.get("speaker")
                        if not speaker:
                            speaker = additions.get("speaker_id")
                        if not speaker:
                            speaker = u.get("speaker_id")
                        if not speaker:
                            speaker = "未知"
                        text = u.get("text", "")
                        lines.append(f"说话人{speaker}: {text}")
                    raw_text = "\n".join(lines)
                
                return {
                    "full_text": full_text,
                    "raw_text": raw_text
                }

        time.sleep(retry_interval)

    raise HTTPException(status_code=500, detail="recognition timeout")


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/upload_and_recognize")
async def upload_and_recognize(file: UploadFile = File(...)):
    allowed_extensions = [".mp3", ".mp4", ".m4a"]
    file_extension = os.path.splitext(file.filename)[1].lower()

    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="unsupported format, only mp3/mp4/m4a")

    original_filename = file.filename
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(TEMP_DIR, unique_filename)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"save file failed: {str(e)}")

    tos_url = upload_to_tos(file_path, original_filename, user_id=None)
    if not tos_url:
        raise HTTPException(status_code=500, detail="TOS upload failed")

    try:
        result = recognize_audio_with_url(tos_url)
        return {"success": True, **result, "tos_url": tos_url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/analyze")
async def analyze_interview(request: AnalyzeRequest):
    """面试分析接口"""
    
    print(f"[INFO] Starting interview analysis...")
    print(f"[DEBUG] dialogue_text length: {len(request.dialogue_text)}")
    print(f"[DEBUG] resume_text: {len(request.resume_text) if request.resume_text else 0} chars")
    print(f"[DEBUG] project_text: {len(request.project_text) if request.project_text else 0} chars")
    print(f"[DEBUG] extra_context: {len(request.extra_context) if request.extra_context else 0} chars")
    
    try:
        prompt = build_analysis_prompt(
            dialogue_text=request.dialogue_text,
            resume_text=request.resume_text,
            project_text=request.project_text,
            extra_context=request.extra_context
        )
        print(f"[INFO] Prompt built, length: {len(prompt)}")
        
        result_text = call_doubao_llm(prompt)
        print(f"[INFO] LLM result received, length: {len(result_text)}")
        
        result = json.loads(result_text)
        print(f"[INFO] JSON parsed successfully")
        print(f"[DEBUG] speaker_roles: {result.get('speaker_roles', {})}")
        print(f"[DEBUG] qa_pairs count: {len(result.get('qa_pairs', []))}")
        
        return {"success": True, **result}
        
    except json.JSONDecodeError as e:
        print(f"JSON 解析失败: {e}")
        print(f"原始响应: {result_text if 'result_text' in locals() else 'N/A'}")
        raise HTTPException(status_code=500, detail="大模型返回格式错误")
    except Exception as e:
        print(f"调用失败: {str(e)}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    allowed_extensions = [".mp3", ".mp4", ".m4a"]
    file_extension = os.path.splitext(file.filename)[1].lower()

    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="unsupported format, only mp3/mp4/m4a")

    original_filename = file.filename
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(TEMP_DIR, unique_filename)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"save file failed: {str(e)}")

    tos_url = upload_to_tos(file_path, original_filename, user_id=None)
    if not tos_url:
        raise HTTPException(status_code=500, detail="TOS upload failed")

    return {
        "tos_url": tos_url,
        "filename": original_filename,
        "original_filename": original_filename
    }


@app.get("/api/recognize")
async def recognize(file_url: str):
    if not file_url:
        raise HTTPException(status_code=400, detail="file_url is required")
    try:
        result = recognize_audio_with_url(file_url)
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
async def serve_frontend():
    frontend_path = os.path.join(os.path.dirname(__file__), "index copy.html")
    if not os.path.exists(frontend_path):
        raise HTTPException(status_code=404, detail="frontend not found")
    return FileResponse(frontend_path)


if __name__ == "__main__":
    import uvicorn
    port = 8015
    print(f"[INFO] Starting server on port {port}...")
    uvicorn.run(app, host="0.0.0.0", port=port)
