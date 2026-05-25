from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from pydantic import BaseModel
import pdfplumber
import os
import uuid
import json
from datetime import datetime
from services.llm_service import call_deepseek_v4_flash_for_resume, SYSTEM_PROMPT_RESUME
from services.background_service import extract_text_from_resume
from utils.helpers import extract_json_from_text, safe_json_loads
from config import TEMP_DIR
from auth import get_current_user_optional, get_current_user
from database import get_db
from services.quota_service import has_quota, check_and_deduct_resume_eval

router = APIRouter(prefix="/api/resume-analyzer", tags=["简历分析"])

class AnalysisRequest(BaseModel):
    jd_text: str = ""

class DimensionScore(BaseModel):
    name: str
    score: int
    max_score: int

class SuggestionItem(BaseModel):
    category: str
    title: str
    description: str
    rewrite_example: str = ""

class AnalysisResponse(BaseModel):
    overall_evaluation: str
    total_score: int
    strengths: list[str]
    radar_data: list[dict]
    dimension_scores: list[DimensionScore]
    high_priority_suggestions: list[SuggestionItem]
    medium_priority_suggestions: list[SuggestionItem]
    low_priority_suggestions: list[SuggestionItem]

def extract_text_from_pdf(file_path: str) -> str:
    """从PDF文件提取文本"""
    text = ""
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"PDF解析失败: {str(e)}")
    return text.strip()

POSITION_RUBRICS = {
    "技术开发": {
        "keywords": ["java", "python", "go", "rust", "前端", "后端", "全栈", "开发", "工程师", "software", "engineer", "编程", "代码", "架构", "算法", "spring", "微服务", "分布式", "数据库", "docker", "kubernetes", "devops", "测试", "运维"],
        "project_audit": """
项目/工作经历审计标准（技术岗位专用）：
1. 技术选型合理性：识别并纠正不合理的方案（例如：本地缓存应推荐 Caffeine 而非 HashMap；分布式锁应推荐 Redisson；复杂异步编排应使用 CompletableFuture）
2. 业务场景融合：拒绝纯技术堆砌。描述必须遵循"技术实现 + 业务场景 + 结果量化"的模式
3. 成果量化：优先挖掘 JVM 调优、多线程并发、分布式一致性、性能瓶颈解决等高价值信息，必须有明确的量化产出
4. 深度技术点：优先挖掘高价值技术信息，评估方案的技术深度和合理性""",
        "scoring": """
技术岗位评分标准（总分100）：
- 项目/工作经历深度（0-40分）：是否体现了复杂问题排查（死锁、调优）或成熟中间件的深度运用。技术是否解决了实际业务痛点。是否有清晰的业务闭环描述。是否有明确的量化产出（如：响应时间从2s降至0.2s，QPS提升5倍）
- 技能匹配度（0-20分）：技术栈专业度。区分"了解/熟悉/熟练掌握"，核心能力（高并发、分布式）是否突出
- 内容完整性（0-15分）：模块顺序是否合理，信息是否完整
- 结构清晰度（0-15分）：项目经历描述是否逻辑清晰、重点突出、主次分明
- 表达专业性（0-10分）：语言是否简洁专业"""
    },
    "产品/运营": {
        "keywords": ["产品经理", "产品", "运营", "用户增长", "数据分析", "pm", "需求", "原型", "axure", "用户研究", "市场", "营销", "转化率", "留存", "gmv", "da", "用户调研"],
        "project_audit": """
项目/工作经历审计标准（产品/运营岗位专用）：
1. 业务闭环能力：是否有清晰的"发现问题→提出方案→执行落地→数据验证"闭环
2. 数据驱动思维：是否具备数据敏感度，是否有A/B测试、漏斗分析、 cohort分析等实践经验
3. 用户洞察深度：是否体现对用户需求的深刻理解，是否做过用户调研、竞品分析
4. 结果量化能力：拒绝空洞描述，必须包含可量化的业务指标（如：转化率提升30%，日活增长5w，GMV提升200万）""",
        "scoring": """
产品/运营岗位评分标准（总分100）：
- 项目/工作经历深度（0-40分）：是否有完整的业务闭环。是否有明确的数据量化成果。是否体现了产品思维或运营策略
- 岗位匹配度（0-20分）：是否具备目标岗位所需的核心能力（产品sense/数据分析/用户运营等）
- 内容完整性（0-15分）：模块顺序是否合理，信息是否完整
- 结构清晰度（0-15分）：项目描述是否逻辑清晰、重点突出
- 表达专业性（0-10分）：语言是否简洁专业"""
    },
    "设计/创意": {
        "keywords": ["ui", "ux", "设计师", "设计", "视觉", "交互", "figma", "sketch", "photoshop", "ae", "插画", "品牌", "创意", "用户界面", "体验设计", "平面"],
        "project_audit": """
项目/工作经历审计标准（设计/创意岗位专用）：
1. 设计思维体现：是否展示了从用户需求到设计方案的完整思考过程
2. 设计产出量化：是否有效果数据支撑（如：设计改版后用户停留时长提升，点击率提升）
3. 专业工具掌握：是否熟练使用主流设计工具，是否有系统化的设计规范意识
4. 业务理解能力：设计方案是否考虑了业务目标和用户需求的平衡""",
        "scoring": """
设计/创意岗位评分标准（总分100）：
- 项目/作品集深度（0-40分）：是否体现了设计思维和完整的项目流程。是否有数据验证设计效果。是否有品牌或系统化设计意识
- 岗位匹配度（0-20分）：是否具备目标岗位所需的核心设计能力和工具技能
- 内容完整性（0-15分）：模块顺序是否合理，是否有作品集链接或案例展示
- 结构清晰度（0-15分）：作品描述是否逻辑清晰、重点突出
- 表达专业性（0-10分）：语言是否简洁专业"""
    },
    "市场/销售": {
        "keywords": ["销售", "市场", "商务", "bd", "客户经理", "渠道", "推广", "品牌", "公关", "市场营销", "营销", "业绩", "销售额", "客户", "招商"],
        "project_audit": """
项目/工作经历审计标准（市场/销售岗位专用）：
1. 业绩导向：是否有明确的业绩指标和量化成果（如：年销售额XX万，客户数增长XX%）
2. 策略思维：是否体现了市场策略、渠道拓展、客户维护等方面的系统性思考
3. 资源整合能力：是否展示了跨部门协作、资源调配、项目管理等综合能力
4. 行业洞察：是否体现了对行业趋势、竞品动态、客户需求的理解""",
        "scoring": """
市场/销售岗位评分标准（总分100）：
- 工作经历深度（0-40分）：是否有明确的业绩指标和量化成果。是否有策略性思维和资源整合能力
- 岗位匹配度（0-20分）：是否具备目标岗位所需的市场敏感度、销售技巧或商务能力
- 内容完整性（0-15分）：模块顺序是否合理，信息是否完整
- 结构清晰度（0-15分）：工作描述是否逻辑清晰、重点突出
- 表达专业性（0-10分）：语言是否简洁专业"""
    },
    "行政/人力/财务": {
        "keywords": ["hr", "人力", "行政", "财务", "会计", "出纳", "招聘", "培训", "绩效", "薪酬", "薪酬", "税务", "审计", "合规", "总助", "秘书", "人事", "行政管理"],
        "project_audit": """
项目/工作经历审计标准（职能岗位专用）：
1. 流程优化能力：是否体现对工作流程的优化和改进，是否提高了效率
2. 数据管理能力：是否有数据处理、报表制作、成本控制等具体经验
3. 跨部门协作：是否体现了与其他部门高效协作的能力
4. 专业资质：是否具备目标岗位所需的专业证书或资质""",
        "scoring": """
职能岗位评分标准（总分100）：
- 工作经历深度（0-40分）：是否有流程优化、效率提升、成本控制等具体成果。是否有量化数据支撑
- 岗位匹配度（0-20分）：是否具备目标岗位所需的专业技能和资质
- 内容完整性（0-15分）：模块顺序是否合理，信息是否完整
- 结构清晰度（0-15分）：工作描述是否逻辑清晰、重点突出
- 表达专业性（0-10分）：语言是否简洁专业"""
    }
}

def detect_position_type(resume_text: str, jd_text: str) -> str:
    """根据简历内容和JD自动识别目标岗位类型"""
    combined = (resume_text + " " + jd_text).lower()
    scores = {}
    for ptype, rubrics in POSITION_RUBRICS.items():
        score = sum(1 for kw in rubrics["keywords"] if kw.lower() in combined)
        scores[ptype] = score
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "技术开发"

def build_resume_analysis_prompt(resume_text: str, jd_text: str = "") -> str:
    """构建简历分析提示词，自动适配岗位类型"""
    position_type = detect_position_type(resume_text, jd_text)
    rubrics = POSITION_RUBRICS.get(position_type, POSITION_RUBRICS["技术开发"])
    
    if jd_text:
        prompt = f"""你是一位横跨多行业的资深HR和简历优化专家。
用户提供了目标岗位描述，你的核心任务是**以该岗位描述为基准**，对简历进行精准匹配分析，并给出针对性的修改建议。

## 目标岗位描述（以此为准）
{jd_text}

## 简历内容
{resume_text}

## 分析步骤

**第一步：JD要求拆解**
逐条列出岗位描述中的关键要求，分类为：
- 硬性技能/技术栈要求
- 项目/工作/行业经验要求
- 学历/资质要求
- 软性素质要求

**第二步：逐项匹配分析**
将第一步拆解出的每一条JD要求，与简历内容逐一对比：
- ✅ 匹配项：简历中哪些内容满足了该要求（引用简历原文）
- ❌ 缺失项：简历中缺少哪些JD要求的内容
- ⚠️ 待优化项：简历有相关内容但表达不够精准/不够突出

**第三步：按岗位类型执行差异化评分**
{rubrics["scoring"]}

**第四步：项目/工作经历深度审计**
{rubrics["project_audit"]}

请按以下JSON格式输出分析报告，**建议必须紧密围绕JD要求**：
{{
    "overall_evaluation": "总体评价文本（100-200字），开头说明目标岗位类型，然后明确指出该简历与目标岗位的整体匹配程度（高/中/低），以及核心差距在哪里",
    "total_score": 0-100的总分,
    "strengths": ["优势亮点1（注明匹配了JD中哪项要求）", "优势亮点2", "优势亮点3", "优势亮点4", "优势亮点5"],
    "radar_data": [
        {{"name": "项目/工作经历", "value": 0-40}},
        {{"name": "岗位匹配度", "value": 0-20}},
        {{"name": "内容完整性", "value": 0-15}},
        {{"name": "结构清晰度", "value": 0-15}},
        {{"name": "表达专业性", "value": 0-10}}
    ],
    "dimension_scores": [
        {{"name": "项目/工作经历", "score": 0-40, "max_score": 40}},
        {{"name": "岗位匹配度", "score": 0-20, "max_score": 20}},
        {{"name": "内容完整性", "score": 0-15, "max_score": 15}},
        {{"name": "结构清晰度", "score": 0-15, "max_score": 15}},
        {{"name": "表达专业性", "score": 0-10, "max_score": 10}}
    ],
    "high_priority_suggestions": [
        {{
            "category": "JD匹配/项目经历/技能匹配",
            "title": "问题标题",
            "description": "JD要求了什么 → 简历现状是什么 → 存在什么差距",
            "recommendation": "具体改进建议，包含原句vs优化句的对比示例"
        }}
    ],
    "medium_priority_suggestions": [
        {{
            "category": "JD匹配/项目经历/技能匹配",
            "title": "问题标题",
            "description": "JD要求了什么 → 简历现状是什么 → 存在什么差距",
            "recommendation": "具体改进建议，包含原句vs优化句的对比示例"
        }}
    ],
    "low_priority_suggestions": [
        {{
            "category": "项目经历/技能匹配",
            "title": "问题标题",
            "description": "问题详细描述",
            "recommendation": "具体改进建议，包含原句vs优化句的对比示例"
        }}
    ]
}}

输出要求：
1. overall_evaluation：100-200字，开头说明目标岗位类型，明确匹配程度（高/中/低），列举核心差距
2. total_score：0-100，严格按照岗位评分标准打分
3. strengths：5个优势亮点，务必注明匹配了JD中哪项要求
4. radar_data & dimension_scores：五个维度的分数，其中"岗位匹配度"严格按简历与JD的契合度打分
5. high_priority_suggestions：3-5条，**优先列出因不满足JD要求而产生的修改建议，聚焦项目经历深度、技能匹配、量化成果**
6. medium_priority_suggestions：2-4条，其他重要性较低的优化建议，关注业务相关性和内容完整性
7. low_priority_suggestions：1-2条，仅在内容有缺失时才提及
8. 每条建议必须包含recommendation字段，格式：原句：[原句内容]\\n优化句：[优化后内容]
9. 禁止虚构简历中不存在的业务背景来凑JD匹配
10. 忽略错别字：简历可能通过OCR识别提取，存在识别误差导致的错别字，不要将错别字作为问题指出，也不要建议纠正错别字
11. 忽略个人技能模块：不要对简历中"个人技能"/"专业技能"/"技能清单"等技能罗列模块的内容提建议，该模块仅做匹配度参考
12. 严禁输出任何JSON之外的文字

只返回JSON，不要有其他文字。"""
    else:
        prompt = f"""你是一位横跨多行业的资深HR和简历优化专家。请分析以下简历，自动适配目标岗位类型，并提供专业建议。

【简历内容】：
{resume_text}

第一步：判断岗位类型
根据简历内容和岗位描述（如有），判断求职者目标岗位类型。
当前判定为：{position_type}
如果明显不符合请自行修正，并在评价中说明判定依据。

第二步：按岗位类型执行差异化评分
{rubrics["scoring"]}

第三步：项目/工作经历深度审计
{rubrics["project_audit"]}

请按以下JSON格式输出分析报告：
{{
    "overall_evaluation": "总体评价文本（100-200字），需说明判断的岗位类型",
    "total_score": 0-100的总分,
    "strengths": ["优势亮点1", "优势亮点2", "优势亮点3", "优势亮点4", "优势亮点5"],
    "radar_data": [
        {{"name": "项目/工作经历", "value": 0-40}},
        {{"name": "岗位匹配度", "value": 0-20}},
        {{"name": "内容完整性", "value": 0-15}},
        {{"name": "结构清晰度", "value": 0-15}},
        {{"name": "表达专业性", "value": 0-10}}
    ],
    "dimension_scores": [
        {{"name": "项目/工作经历", "score": 0-40, "max_score": 40}},
        {{"name": "岗位匹配度", "score": 0-20, "max_score": 20}},
        {{"name": "内容完整性", "score": 0-15, "max_score": 15}},
        {{"name": "结构清晰度", "score": 0-15, "max_score": 15}},
        {{"name": "表达专业性", "score": 0-10, "max_score": 10}}
    ],
    "high_priority_suggestions": [
        {{
            "category": "项目经历/技能匹配",
            "title": "问题标题",
            "description": "问题详细描述",
            "recommendation": "具体改进建议，包含原句vs优化句的对比示例"
        }}
    ],
    "medium_priority_suggestions": [
        {{
            "category": "项目经历/技能匹配",
            "title": "问题标题",
            "description": "问题详细描述",
            "recommendation": "具体改进建议，包含原句vs优化句的对比示例"
        }}
    ],
    "low_priority_suggestions": [
        {{
            "category": "项目经历/技能匹配",
            "title": "问题标题",
            "description": "问题详细描述",
            "recommendation": "具体改进建议，包含原句vs优化句的对比示例"
        }}
    ]
}}

输出要求：
1. overall_evaluation：100-200字总体评价，说明识别到的岗位类型
2. total_score：0-100，严格按评分标准打分
3. strengths：5个优势亮点，每个不超过30字
4. radar_data & dimension_scores：五个维度的分数，注意字段名随岗位类型自动调整（技术岗用"项目经验"/"技能匹配"，其他岗用"项目/工作经历"/"岗位匹配度"）
5. high_priority_suggestions：3-5条，主要关注项目/工作经历深度和量化成果
6. medium_priority_suggestions：3-5条，主要关注岗位匹配度和业务相关性
7. low_priority_suggestions：1-2条，仅在内容有缺失时才提及
8. 每条建议必须包含recommendation字段，格式：原句：[原句内容]\\n优化句：[优化后内容]
9. 禁止虚构简历中不存在的业务背景
10. 忽略错别字：简历可能通过OCR识别提取，存在识别误差导致的错别字，不要将错别字作为问题指出，也不要建议纠正错别字
11. 忽略个人技能模块：不要对简历中"个人技能"/"专业技能"/"技能清单"等技能罗列模块的内容提建议，该模块仅做匹配度参考
12. 严禁输出任何JSON之外的文字

只返回JSON，不要有其他文字。"""
    return prompt

@router.post("/analyze")
async def analyze_resume(
    resume_file: UploadFile = File(...),
    jd_text: str = Form(""),
    user: dict = Depends(get_current_user)
):
    """上传简历并分析（需登录，消耗1次简历评估配额）"""
    # 检查是否有简历评估配额
    if not has_quota(user["user_id"], "resume_eval"):
        raise HTTPException(status_code=402, detail="简历评估次数用完啦～去签到或兑换面豆再试一次吧 💕")
    
    # 验证文件类型
    allowed_extensions = ('.pdf', '.jpg', '.jpeg', '.png')
    file_ext = os.path.splitext(resume_file.filename)[1].lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail="仅支持 PDF / 图片格式简历")
    
    # 检查文件大小（2MB）
    MAX_SIZE = 2 * 1024 * 1024
    file_content = await resume_file.read()
    if len(file_content) > MAX_SIZE:
        raise HTTPException(status_code=400, detail="🪫 简历文件超过 2MB 啦～压缩一下再试试吧 💕")
    
    # 保存临时文件
    os.makedirs(TEMP_DIR, exist_ok=True)
    temp_filename = f"{uuid.uuid4()}{file_ext}"
    temp_path = os.path.join(TEMP_DIR, temp_filename)
    
    try:
        with open(temp_path, "wb") as f:
            f.write(file_content)
        
        # 提取文本（PDF用pdfplumber，图片用OCR）
        if file_ext == '.pdf':
            resume_text = extract_text_from_pdf(temp_path)
        else:
            resume_text = extract_text_from_resume(temp_path, file_ext)
        
        if not resume_text:
            raise HTTPException(status_code=400, detail="未能从文件中提取到文本内容，请确认文件内容清晰可读")
        
        # 检测岗位类型
        position_type = detect_position_type(resume_text, jd_text)
        
        # 构建提示词
        prompt = build_resume_analysis_prompt(resume_text, jd_text)
        
        # 调用DeepSeek
        response_text = await call_deepseek_v4_flash_for_resume(prompt)
        
        print(f"[DEBUG] LLM Response: {response_text[:800]}")
        
        # 解析JSON
        json_str = extract_json_from_text(response_text)
        print(f"[DEBUG] Extracted JSON: {json_str[:600]}")
        
        analysis_result = safe_json_loads(json_str, default=None)
        print(f"[DEBUG] Parsed Result: {analysis_result}")
        
        if analysis_result is None:
            print(f"[ERROR] Failed to parse JSON response: {response_text[:500]}")
            raise HTTPException(status_code=500, detail="分析结果解析失败")
        
        # 确保所有必需字段都有默认值
        analysis_result.setdefault("overall_evaluation", "这是一份结构完整的简历，具有一定的竞争力。")
        analysis_result.setdefault("total_score", 70)
        analysis_result.setdefault("strengths", ["简历结构清晰", "项目/工作经历有亮点", "岗位匹配度高", "教育背景良好", "表达流畅"])
        analysis_result.setdefault("radar_data", [
            {"name": "项目/工作经历", "value": 25},
            {"name": "岗位匹配度", "value": 15},
            {"name": "内容完整性", "value": 10},
            {"name": "结构清晰度", "value": 12},
            {"name": "表达专业性", "value": 8}
        ])
        analysis_result.setdefault("dimension_scores", [
            {"name": "项目/工作经历", "score": 25, "max_score": 40},
            {"name": "岗位匹配度", "score": 15, "max_score": 20},
            {"name": "内容完整性", "score": 10, "max_score": 15},
            {"name": "结构清晰度", "score": 12, "max_score": 15},
            {"name": "表达专业性", "score": 8, "max_score": 10}
        ])
        analysis_result.setdefault("high_priority_suggestions", [])
        analysis_result.setdefault("medium_priority_suggestions", [])
        analysis_result.setdefault("low_priority_suggestions", [])
        
        print(f"[DEBUG] Final result: {analysis_result}")
        
        # 清理临时文件
        try:
            os.remove(temp_path)
        except:
            pass
        
        # 扣减简历评估配额
        check_and_deduct_resume_eval(user["user_id"])
        
        # 保存评估记录到数据库
        saved_record_id = None
        try:
            record_id = str(uuid.uuid4())
            now = datetime.now()
            summary = analysis_result.get("overall_evaluation", "")[:200]
            with get_db() as conn:
                cursor = conn.cursor()
                sql = """INSERT INTO resume_evaluation_records 
                         (record_id, user_id, original_filename, position_type, total_score, summary, result_json, created_at)
                         VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"""
                cursor.execute(sql, [
                    record_id,
                    user["user_id"],
                    resume_file.filename,
                    position_type,
                    analysis_result.get("total_score", 70),
                    summary,
                    json.dumps(analysis_result, ensure_ascii=False),
                    now
                ])
                conn.commit()
                saved_record_id = record_id
                print(f"[INFO] Saved evaluation record: {record_id}")
        except Exception as e:
            print(f"[ERROR] Failed to save evaluation record: {e}")
        
        # 返回结果
        return {
            "success": True,
            "data": analysis_result,
            "record_id": saved_record_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except:
            pass
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")

@router.get("/history")
async def get_history_list(
    page: int = 1,
    page_size: int = 999,
    user: dict = Depends(get_current_user_optional)
):
    """获取历史评估记录列表"""
    if not user:
        return {"success": True, "data": [], "total": 0}
    
    try:
        offset = (page - 1) * page_size
        with get_db() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) as cnt FROM resume_evaluation_records WHERE user_id = %s AND deleted != 1", [user["user_id"]])
            total_row = cur.fetchone()
            total = total_row['cnt'] if isinstance(total_row, dict) else total_row[0]
            
            cur.execute(
                "SELECT record_id, original_filename, position_type, total_score, summary, created_at "
                "FROM resume_evaluation_records WHERE user_id = %s AND deleted != 1 ORDER BY created_at DESC LIMIT %s OFFSET %s",
                [user["user_id"], page_size, offset]
            )
            records = cur.fetchall()
        
        result = []
        for r in records:
            rid = r['record_id'] if isinstance(r, dict) else r[0]
            fn = r['original_filename'] if isinstance(r, dict) else r[1]
            pt = r['position_type'] if isinstance(r, dict) else r[2]
            ts = r['total_score'] if isinstance(r, dict) else r[3]
            sm = r['summary'] if isinstance(r, dict) else r[4]
            ca = r['created_at'] if isinstance(r, dict) else r[5]
            result.append({
                "record_id": rid,
                "original_filename": fn,
                "position_type": pt,
                "total_score": ts,
                "summary": sm,
                "created_at": ca.strftime("%Y-%m-%d %H:%M") if hasattr(ca, 'strftime') else str(ca)
            })
        
        return {"success": True, "data": result, "total": total}
    
    except Exception as e:
        print(f"[ERROR] Failed to get history list: {e}")
        raise HTTPException(status_code=500, detail="获取历史记录失败")

@router.get("/history/{record_id}")
async def get_history_detail(
    record_id: str,
    user: dict = Depends(get_current_user_optional)
):
    """获取单条历史评估记录详情"""
    if not user:
        raise HTTPException(status_code=401, detail="未登录")
    
    try:
        with get_db() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT * FROM resume_evaluation_records WHERE record_id = %s AND user_id = %s AND deleted != 1",
                [record_id, user["user_id"]]
            )
            row = cur.fetchone()
        
        if not row:
            raise HTTPException(status_code=404, detail="记录不存在")
        
        rid = row['record_id'] if isinstance(row, dict) else row[1]
        fn = row['original_filename'] if isinstance(row, dict) else row[3]
        pt = row['position_type'] if isinstance(row, dict) else row[4]
        ts = row['total_score'] if isinstance(row, dict) else row[5]
        sm = row['summary'] if isinstance(row, dict) else row[6]
        rj = row['result_json'] if isinstance(row, dict) else row[7]
        ca = row['created_at'] if isinstance(row, dict) else row[8]
        
        result_json = json.loads(rj) if isinstance(rj, str) else rj
        
        return {
            "success": True,
            "data": {
                "record_id": rid,
                "original_filename": fn,
                "position_type": pt,
                "total_score": ts,
                "summary": sm,
                "result": result_json,
                "created_at": ca.strftime("%Y-%m-%d %H:%M") if hasattr(ca, 'strftime') else str(ca)
            }
        }
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] Failed to get history detail: {e}")
        raise HTTPException(status_code=500, detail="获取记录详情失败")

@router.delete("/history/{record_id}")
async def delete_history_record(
    record_id: str,
    user: dict = Depends(get_current_user_optional)
):
    """逻辑删除历史评估记录"""
    if not user:
        raise HTTPException(status_code=401, detail="未登录")
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE resume_evaluation_records SET deleted = 1 WHERE record_id = %s AND user_id = %s AND deleted != 1",
                [record_id, user["user_id"]]
            )
            conn.commit()
            deleted = cursor.rowcount
        
        if deleted == 0:
            raise HTTPException(status_code=404, detail="记录不存在")
        
        return {"success": True, "message": "删除成功"}
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] Failed to delete record: {e}")
        raise HTTPException(status_code=500, detail="删除失败")