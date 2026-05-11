#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""将 local_test.md 转换为格式化的 Word 文档 (local_test.docx)"""

from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml
import os

doc = Document()

# ── 全局样式设置 ──
style = doc.styles['Normal']
font = style.font
font.name = '微软雅黑'
font.size = Pt(10.5)
style.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

# 页面设置
for section in doc.sections:
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

# ── 辅助函数 ──

def add_heading_styled(text, level=1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x1a, 0x1a, 0x2e)
        if level == 1:
            run.font.size = Pt(18)
        elif level == 2:
            run.font.size = Pt(14)
        elif level == 3:
            run.font.size = Pt(12)
    return h

def add_para(text, bold=False, color=None, size=None, align=None, space_after=Pt(6)):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.name = '微软雅黑'
    run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    if bold:
        run.bold = True
    if color:
        run.font.color.rgb = color
    if size:
        run.font.size = size
    if align:
        p.alignment = align
    p.paragraph_format.space_after = space_after
    return p

def add_code_block(text):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.name = 'Consolas'
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x1F, 0x1F, 0x1F)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    # 灰色背景通过 shading 实现
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="F5F5F5" w:val="clear"/>')
    p.paragraph_format.element.get_or_add_pPr().append(shading)
    return p

def set_cell_shading(cell, color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color}" w:val="clear"/>')
    cell._tc.get_or_add_tcPr().append(shading)

def set_cell_text(cell, text, bold=False, size=Pt(9), color=None, align=None):
    cell.text = ''
    p = cell.paragraphs[0]
    run = p.add_run(str(text) if text is not None else '-')
    run.font.name = '微软雅黑'
    run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    run.font.size = size
    if bold:
        run.bold = True
    if color:
        run.font.color.rgb = color
    if align:
        p.alignment = align
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)

def create_table(headers, rows, col_widths=None):
    """创建格式化表格"""
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    # 表头
    header_color = "FF6B6B"
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        set_cell_shading(cell, header_color)
        set_cell_text(cell, h, bold=True, size=Pt(9), color=RGBColor(0xFF, 0xFF, 0xFF), align=WD_ALIGN_PARAGRAPH.CENTER)
    
    # 数据行
    for r_idx, row_data in enumerate(rows):
        for c_idx, val in enumerate(row_data):
            cell = table.rows[r_idx + 1].cells[c_idx]
            set_cell_text(cell, val, size=Pt(9))
            # 交替行背景
            if r_idx % 2 == 1:
                set_cell_shading(cell, "FFF5F5")
    
    # 设置列宽
    if col_widths:
        for row in table.rows:
            for i, w in enumerate(col_widths):
                if i < len(row.cells):
                    row.cells[i].width = Cm(w)
    
    doc.add_paragraph()  # 表后空行
    return table

def add_bullet(text, bold_prefix=None):
    p = doc.add_paragraph(style='List Bullet')
    if bold_prefix:
        run = p.add_run(bold_prefix)
        run.bold = True
        run.font.name = '微软雅黑'
        run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
        run.font.size = Pt(10)
        run = p.add_run(text)
        run.font.name = '微软雅黑'
        run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
        run.font.size = Pt(10)
    else:
        run = p.add_run(text)
        run.font.name = '微软雅黑'
        run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
        run.font.size = Pt(10)

def add_checklist_item(text, checked=False):
    p = doc.add_paragraph()
    prefix = '☑ ' if checked else '☐ '
    run = p.add_run(prefix + text)
    run.font.name = '微软雅黑'
    run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    run.font.size = Pt(10)


# ══════════════════════════════════════════════
# 封面
# ══════════════════════════════════════════════

doc.add_paragraph()
doc.add_paragraph()
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = title.add_run('面吧 (Mianba)')
run.font.size = Pt(28)
run.font.color.rgb = RGBColor(0xFF, 0x6B, 0x6B)
run.bold = True
run.font.name = '微软雅黑'
run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

subtitle = doc.add_paragraph()
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = subtitle.add_run('本地测试计划 & 测试用例')
run.font.size = Pt(22)
run.font.color.rgb = RGBColor(0xEE, 0x5A, 0x24)
run.font.name = '微软雅黑'
run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

doc.add_paragraph()
meta = doc.add_paragraph()
meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = meta.add_run('项目阶段：MVP（最小可行产品）\n测试策略：核心功能优先，边发版边迭代')
run.font.size = Pt(12)
run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
run.font.name = '微软雅黑'
run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

doc.add_paragraph()
doc.add_paragraph()
meta2 = doc.add_paragraph()
meta2.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = meta2.add_run(f'生成日期：2026-05-09')
run.font.size = Pt(11)
run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
run.font.name = '微软雅黑'
run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

doc.add_page_break()

# ══════════════════════════════════════════════
# 目录
# ══════════════════════════════════════════════

add_heading_styled('目录', level=1)
toc_items = [
    '一、测试总览',
    '二、测试范围与策略',
    '三、本地测试执行流程',
    '四、P0 核心模块测试用例',
    '    4.1 登录注册（Auth）',
    '    4.2 智能复盘（Interview Review）',
    '    4.3 AI 模拟面试（Mock Interview）',
    '    4.4 支付（Payment）',
    '    4.5 简历评估（Resume Evaluation）',
    '    4.6 配额发放（Quota Granting）',
    '    4.7 权益/会员管理（Membership & Benefits）',
    '五、P1 模块测试用例',
    '    5.1 签到（Sign-In）',
    '    5.2 面豆兑换（Exchange）',
    '    5.3 收藏（Favorite）',
    '    5.4 订单查询（Order Query）',
    '六、P2 模块测试用例',
    '    6.1 意见反馈（Feedback）',
    '    6.2 活动/福利（Events）',
    '    6.3 用户信息（User Info）',
    '七、全局测试项',
    '八、测试数据构造指南',
    '九、发布 Checklist',
    '十、风险与应对',
    '十一、测试执行记录',
    '十二、附录',
]
for item in toc_items:
    p = doc.add_paragraph()
    run = p.add_run(item)
    run.font.name = '微软雅黑'
    run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    run.font.size = Pt(11)
    if not item.startswith('    '):
        run.bold = True
    p.paragraph_format.space_after = Pt(2)

doc.add_page_break()

# ══════════════════════════════════════════════
# 一、测试总览
# ══════════════════════════════════════════════

add_heading_styled('一、测试总览', level=1)

add_heading_styled('1.1 测试目标', level=2)
create_table(
    ['维度', '目标'],
    [
        ['功能正确性', '所有 P0 功能主流程 100% 通过，无严重/阻塞缺陷'],
        ['边界覆盖', '核心模块边界测试覆盖 ≥ 90%，如配额为0、金额边界、文件大小极限等'],
        ['异常处理', '所有 API 在非法输入/鉴权失败/余额不足等场景下返回合理的错误码和提示'],
        ['数据一致性', '支付回调、配额扣减/发放、面豆变动等关键操作保证最终一致性'],
        ['本地可运行', '后端服务启动无误，前端页面正常渲染，API 联通'],
    ],
    col_widths=[4, 12]
)

add_heading_styled('1.2 测试环境', level=2)
create_table(
    ['项目', '配置'],
    [
        ['后端服务', 'uvicorn main:app --reload，默认 http://localhost:8000'],
        ['数据库', 'MySQL（mianba 库），位于 localhost:3306'],
        ['前端页面', '静态 HTML，通过 FastAPI 挂载，访问 http://localhost:8000/{page_name}.html'],
        ['测试工具', '浏览器 DevTools (Network/Console)、Postman / curl、Python unittest/pytest'],
        ['依赖服务', '阿里云 SMS（需有效配置）、ZPay 易支付（需沙箱）、DeepSeek / 豆包 LLM API'],
    ],
    col_widths=[3, 13]
)

add_heading_styled('1.3 缺陷分级标准', level=2)
create_table(
    ['级别', '标签', '定义', '处理要求'],
    [
        ['P0-S0 阻塞', 'blocker', '核心流程无法走通，数据丢失/错乱，支付异常', '立即修复，阻塞发版'],
        ['P0-S1 严重', 'critical', '功能不可用，但可绕过；严重性能问题', '当天修复'],
        ['P1-S2 主要', 'major', '功能可用但体验差，边界条件未处理', '发版前修复'],
        ['P2-S3 次要', 'minor', 'UI 瑕疵，非关键路径的小问题', '记录排期修复'],
        ['P3-S4 建议', 'suggestion', '优化建议，体验提升', '迭代中处理'],
    ],
    col_widths=[3, 2.5, 6, 4.5]
)

doc.add_page_break()

# ══════════════════════════════════════════════
# 二、测试范围与策略
# ══════════════════════════════════════════════

add_heading_styled('二、测试范围与策略', level=1)

add_heading_styled('2.1 本轮测试范围（MVP 核心功能）', level=2)
create_table(
    ['优先级', '模块', '包含内容'],
    [
        ['P0', '智能复盘', '上传录音/文本复盘、AI 评分、历史记录、异步处理'],
        ['P0', 'AI 模拟面试', '创建会话、多轮问答、评分反馈、报表生成、语音/视频上传'],
        ['P0', '支付', '创建订单、ZPay 回调、订单状态流转、商品套餐'],
        ['P0', '简历评估', 'PDF 上传、OCR/文本提取、AI 分析、历史记录'],
        ['P0', '配额发放', '注册赠送、购买发放、兑换发放、过期清理'],
        ['P0', '权益/会员', '会员日配额、权限校验（导出/复制/水印）'],
        ['P0', '登录注册', '手机验证码、JWT 认证、Token 刷新、密码管理'],
        ['P1', '签到', '每日签到、面豆奖励、连续签到'],
        ['P1', '面豆兑换', '面豆 → 配额兑换、余额校验、记录查询'],
        ['P1', '收藏', '收藏/取消、列表查询'],
        ['P1', '订单查询', '历史订单、订单详情'],
        ['P2', '意见反馈', '提交反馈、反馈列表'],
        ['P2', '活动福利', '活动列表、领取福利'],
        ['P2', '用户信息', '昵称修改、个人信息展示'],
    ],
    col_widths=[2, 3, 11]
)

add_heading_styled('2.2 测试策略', level=2)
add_code_block('功能测试: 100% API 端点覆盖 + 前端主流程冒烟\n'
               '边界测试: 配额边界、金额边界、文件大小/格式边界、时间边界\n'
               '异常测试: 鉴权失败、参数非法、服务不可用、网络超时\n'
               '数据测试: 订单状态转换一致、配额扣发原子性、面豆余额正确\n'
               '兼容测试: Chrome/Firefox/Edge 最新版，移动端响应式（简要）')

doc.add_page_break()

# ══════════════════════════════════════════════
# 三、本地测试执行流程
# ══════════════════════════════════════════════

add_heading_styled('三、本地测试执行流程', level=1)

add_heading_styled('3.1 前置准备', level=2)
add_code_block('# 1. 启动后端服务\n'
               'cd e:\\trae_project\\mianba\\backend\n'
               'uvicorn main:app --reload --host 0.0.0.0 --port 8000\n\n'
               '# 2. 打开前端页面\n'
               '# 浏览器访问 http://localhost:8000/login.html')

add_heading_styled('3.2 测试数据准备', level=2)
create_table(
    ['数据项', '说明'],
    [
        ['测试手机号', '13800000001 ~ 13800000005（验证码通过短信渠道）'],
        ['测试商品', 'test_01（0.1 元复盘 x1）、test_membership（0.1 元测试会员）'],
        ['测试配额', '注册赠送复盘 x3、模拟 x1、简历评估 x1'],
        ['测试简历', '准备 3 份 PDF 简历：正常简历、空内容 PDF、大于 5MB 的 PDF'],
    ],
    col_widths=[3, 13]
)

add_heading_styled('3.3 执行顺序建议', level=2)
add_code_block('第一轮（P0 冒烟）: 登录注册 → 复盘 → 模拟面试 → 支付 → 简历评估 → 配额/权益\n'
               '第二轮（P0 边界）: 各模块边界测试并行执行\n'
               '第三轮（P1）: 签到 → 兑换 → 收藏 → 订单查询\n'
               '第四轮（P2）: 反馈 → 活动 → 用户信息')

doc.add_page_break()

# ══════════════════════════════════════════════
# 四、P0 核心模块测试用例
# ══════════════════════════════════════════════

add_heading_styled('四、P0 核心模块测试用例', level=1)

# ── 4.1 登录注册 ──
add_heading_styled('4.1 登录注册（Auth）', level=2)

add_heading_styled('4.1.1 功能测试', level=3)
create_table(
    ['编号', '用例名称', '前置条件', '测试步骤', '预期结果', '实际结果', '状态'],
    [
        ['AUTH-FT-001', '发送验证码-成功', '有效手机号', 'POST /api/send_code {"phone": "13800000001"}', '返回 {"success": true, "message": "验证码已发送"}', '', ''],
        ['AUTH-FT-002', '手机号+验证码登录-新用户', '手机号未注册', 'POST /api/login_by_phone {"phone": "13800000001", "code": "123456"}', '自动注册并返回 access_token + user_id', '', ''],
        ['AUTH-FT-003', '手机号+验证码登录-老用户', '手机号已注册', 'POST /api/login_by_phone {"phone": "13800000001", "code": "123456"}', '返回 access_token，不重复创建用户', '', ''],
        ['AUTH-FT-004', '密码登录', '已设置密码', 'POST /api/login {"phone": "13800000001", "password": "123456"}', '返回 access_token', '', ''],
        ['AUTH-FT-005', '设置密码', '已登录，未设置密码', 'POST /api/set_password {"password": "123456"}', '返回 {"success": true}', '', ''],
        ['AUTH-FT-006', '修改昵称', '已登录', 'PUT /api/user/nickname {"nickname": "测试用户"}', '返回 {"success": true}', '', ''],
        ['AUTH-FT-007', '刷新 Token', '持有有效 Token', 'POST /api/refresh_token', '返回新的 access_token', '', ''],
        ['AUTH-FT-008', '重置密码-发送验证码', '已登录', 'POST /api/password/reset/send_code', '返回 {"success": true}', '', ''],
        ['AUTH-FT-009', '重置密码-确认', '已获取验证码', 'POST /api/password/reset/confirm {"code": "123456", "password": "newpass"}', '返回 {"success": true}', '', ''],
    ],
    col_widths=[2.5, 3.5, 2.5, 4, 3.5, 2, 1.5]
)

add_heading_styled('4.1.2 边界测试', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['AUTH-BT-001', '手机号格式-少于11位', 'POST /api/send_code {"phone": "1380000000"}', '400 错误："手机号格式错误"', ''],
        ['AUTH-BT-002', '手机号格式-多于11位', 'POST /api/send_code {"phone": "138000000012"}', '400 错误："手机号格式错误"', ''],
        ['AUTH-BT-003', '手机号格式-含字母', 'POST /api/send_code {"phone": "1380000000a"}', '400 错误："手机号格式错误"', ''],
        ['AUTH-BT-004', '手机号格式-空字符串', 'POST /api/send_code {"phone": ""}', '400 错误："手机号格式错误"', ''],
        ['AUTH-BT-005', '登录-验证码错误', 'POST /api/login_by_phone {"phone": "13800000001", "code": "000000"}', '400 错误："验证码错误或已过期"', ''],
        ['AUTH-BT-006', '登录-验证码过期', '等待验证码过期（通常5分钟）后登录', '400 错误："验证码错误或已过期"', ''],
        ['AUTH-BT-007', '登录-未传验证码', 'POST /api/login_by_phone {"phone": "13800000001"}', '422 参数验证错误', ''],
        ['AUTH-BT-008', '设置密码-小于6位', 'POST /api/set_password {"password": "12345"}', '400 错误："密码至少6位"', ''],
        ['AUTH-BT-009', '设置密码-未登录', '不传 Authorization header', '401 未授权', ''],
        ['AUTH-BT-010', 'Token 过期', '使用过期 Token 请求需鉴权接口', '401 未授权', ''],
        ['AUTH-BT-011', 'Token 格式错误', 'Authorization: Bearer invalid_token', '401 未授权', ''],
        ['AUTH-BT-012', '并发发送验证码', '同一手机号 60s 内重复请求', '返回限频提示或 429', ''],
    ],
    col_widths=[3, 3.5, 5.5, 4, 1.5]
)

add_heading_styled('4.1.3 前端冒烟', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['AUTH-UI-001', '登录页渲染', '访问 login.html', '手机号输入框、验证码输入框、获取验证码按钮、登录按钮正常显示', ''],
        ['AUTH-UI-002', '验证码倒计时', '点击"获取验证码"', '按钮进入 60s 倒计时，不可重复点击', ''],
        ['AUTH-UI-003', '登录成功跳转', '输入正确手机号+验证码登录', '跳转到 home.html，首页正常渲染', ''],
        ['AUTH-UI-004', '未登录访问首页', '清除 Token，直接访问 home.html', '自动跳转到 login.html', ''],
    ],
    col_widths=[3, 3.5, 5.5, 4, 1.5]
)

doc.add_page_break()

# ── 4.2 智能复盘 ──
add_heading_styled('4.2 智能复盘（Interview Review）', level=2)

add_heading_styled('4.2.1 功能测试', level=3)
create_table(
    ['编号', '用例名称', '前置条件', '测试步骤', '预期结果', '状态'],
    [
        ['REV-FT-001', '上传录音文件-成功', '有复盘配额，文件 ≤ 最大时长', 'POST /api/upload_and_recognize 上传 MP3 文件', '返回 {"success": true, "record_id": "...", "segments": [...]}', ''],
        ['REV-FT-002', '文本复盘-成功', '有复盘配额', 'POST /api/analyze_text 提交 QA pairs', '返回 {"success": true, "record_id": "...", "qa_pairs": [...], "summary": "..."}', ''],
        ['REV-FT-003', '上传并分析-成功', '有复盘配额', 'POST /api/analyze 提交 dialogue_text', '返回 AI 评分和解析结果', ''],
        ['REV-FT-004', '异步上传-提交任务', '有复盘配额', 'POST /api/upload_and_analyze_async 上传文件', '返回 {"success": true, "task_id": "..."}', ''],
        ['REV-FT-005', '复盘历史列表', '已有复盘记录', 'GET /api/interview/list', '返回分页的复盘记录列表', ''],
        ['REV-FT-006', '删除复盘记录', '已有复盘记录', 'DELETE /api/interview/record/{record_id}', '返回 {"success": true, "message": "删除成功"}', ''],
        ['REV-FT-007', '复盘反馈-有用', '已有复盘记录', 'POST /api/feedback {"record_id": "...", "qa_index": 0, "useful": true}', '返回 {"success": true}', ''],
    ],
    col_widths=[2.5, 3, 3, 4, 3.5, 1.5]
)

add_heading_styled('4.2.2 边界测试', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['REV-BT-001', '无复盘配额-上传', '复盘配额为 0 时上传录音', '402 错误："无可用复盘包"', ''],
        ['REV-BT-002', '无复盘配额-分析', '复盘配额为 0 时调用分析', '402 错误："无可用复盘包"', ''],
        ['REV-BT-003', '录音超最大时长', '上传超过配额最大时长的录音', '400 错误："录音时长超出限制"', ''],
        ['REV-BT-004', '文件格式不支持', '上传 .exe / .txt 等不支持格式', '400 错误："文件格式不支持"', ''],
        ['REV-BT-005', '对话文本超长', '提交 > 25000 字的 dialogue_text', '系统自动截断前后文，正常返回分析结果', ''],
        ['REV-BT-006', '项目背景超长', '用户项目描述 > 1500 字', '系统自动截断，正常返回分析结果', ''],
        ['REV-BT-007', '重复提交分析', '同一 record_id 重复提交', '后一次覆盖前一次的结果，数据不报错', ''],
        ['REV-BT-008', '删除不存在的记录', 'DELETE 不存在的 record_id', '404 错误："记录不存在或无权删除"', ''],
        ['REV-BT-009', '删除他人记录', '使用用户A的Token删除用户B的记录', '404 错误（按 user_id 过滤，无权限）', ''],
        ['REV-BT-010', '空文件上传', '上传 0 字节的音频文件', '400 错误或 500 错误，不崩溃', ''],
        ['REV-BT-011', 'LLM 超时', 'AI 服务不可用或超时', '500 错误："复盘分析失败"', ''],
    ],
    col_widths=[3, 3.5, 5, 4.5, 1.5]
)

add_heading_styled('4.2.3 前端冒烟', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['REV-UI-001', '复盘页面渲染', '访问 interview.html', '上传区域、历史列表、开始复盘按钮正常显示', ''],
        ['REV-UI-002', '录音上传进度', '选择音频文件上传', '显示上传进度条，完成后自动跳转分析结果', ''],
        ['REV-UI-003', '文本复盘输入', '在文本框中输入面试对话', '输入正常，提交按钮可点击', ''],
        ['REV-UI-004', '分析结果展示', '复盘完成，显示分析页', '评分、QA 对、总结报告各项均正常渲染', ''],
        ['REV-UI-005', '历史记录加载', '打开复盘页面', '历史列表从 API 加载，显示最近记录', ''],
    ],
    col_widths=[3, 3.5, 5, 4.5, 1.5]
)

doc.add_page_break()

# ── 4.3 AI 模拟面试 ──
add_heading_styled('4.3 AI 模拟面试（Mock Interview）', level=2)

add_heading_styled('4.3.1 功能测试', level=3)
create_table(
    ['编号', '用例名称', '前置条件', '测试步骤', '预期结果', '状态'],
    [
        ['MCK-FT-001', '创建模拟面试-基于复盘', '已有复盘记录，有模拟配额', 'POST /api/mock/create {"record_id": "...", "record_type": "interview"}', '返回 session_id、total_questions、max_duration', ''],
        ['MCK-FT-002', '开启模拟面试', 'session 状态为 pending', 'POST /api/mock/start/{session_id}', '返回时间状态 time_status，状态变更为 in_progress', ''],
        ['MCK-FT-003', '获取下一题', '面试进行中', 'GET /api/mock/next_question/{session_id}', '返回当前题目和序号', ''],
        ['MCK-FT-004', '提交回答', '面试进行中', 'POST /api/mock/answer {"session_id": "...", "answer": "..."}', '返回评分 score、feedback、next_index', ''],
        ['MCK-FT-005', '完成面试（最后一题）', '已回答完所有题', 'POST /api/mock/answer 提交最后一题', 'finished: true，返回 total_score', ''],
        ['MCK-FT-006', '获取面试结果', '面试已完成', 'GET /api/mock/result/{session_id}', '返回 session 详情、所有回答和评分、历史对比', ''],
        ['MCK-FT-007', '上传面试视频', '面试进行中或已完成', 'POST /api/mock/upload_video {"session_id": "...", "video": ...}', '返回 video_url', ''],
        ['MCK-FT-008', '获取模拟报告列表', '已有模拟报告', 'GET /api/mock/reports', '返回报告列表', ''],
        ['MCK-FT-009', '获取单份报告详情', '报告 ID 有效', 'GET /api/mock/report/{report_id}', '返回报告详情，含 QA 对和评分', ''],
    ],
    col_widths=[2.5, 3.5, 3, 4, 3, 1.5]
)

add_heading_styled('4.3.2 边界测试', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['MCK-BT-001', '无模拟配额-创建', '模拟配额为 0 时创建会话', '402 错误："模拟面试次数不足"', ''],
        ['MCK-BT-002', '复盘记录不存在', 'record_id 无效', '404 错误："面试记录不存在"', ''],
        ['MCK-BT-003', '无 QA 对的复盘', '复盘记录中没有 qa_pairs', '400 错误："该报告没有问答对"', ''],
        ['MCK-BT-004', '已完成会话-再次开启', '已完成的 session', '400 错误："面试已完成"', ''],
        ['MCK-BT-005', '已完成的会话-提交回答', '已完成的 session', '400 错误："面试已完成"', ''],
        ['MCK-BT-006', '超出时间限制', '模拟面试超时后获取下一题', '自动结束，返回 finished: true, time_ended: true', ''],
        ['MCK-BT-007', '音频文件数量不匹配', '上传的音频数与问题数不一致', '400 错误："音频文件数量与问题数量不匹配"', ''],
        ['MCK-BT-008', '所有问题已回答完毕', '已全部回答完，再次提交', '400 错误："所有问题已回答完毕"', ''],
        ['MCK-BT-009', '语音识别失败', '上传无声/噪音音频', '回答文本为 [语音识别失败]，流程继续不崩溃', ''],
    ],
    col_widths=[3, 3.5, 5, 4.5, 1.5]
)

add_heading_styled('4.3.3 前端冒烟', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['MCK-UI-001', '模拟面试页面渲染', '访问 mock.html / mock_interview.html', '题目展示区、回答输入区、提交按钮、计时器正常', ''],
        ['MCK-UI-002', '多轮对话流程', '创建会话后开始面试', '逐题回答，每题提交后显示评分和反馈，自动进入下一题', ''],
        ['MCK-UI-003', '面试完成页面', '完成所有题目', '显示总得分、每题评分、优化建议、历史对比', ''],
        ['MCK-UI-004', '视频录制上传', '点击开始录制 → 结束录制 → 上传', '视频成功上传，可在结果页查看', ''],
    ],
    col_widths=[3, 3.5, 5.5, 4, 1.5]
)

doc.add_page_break()

# ── 4.4 支付 ──
add_heading_styled('4.4 支付（Payment）', level=2)

add_heading_styled('4.4.1 功能测试', level=3)
create_table(
    ['编号', '用例名称', '前置条件', '测试步骤', '预期结果', '状态'],
    [
        ['PAY-FT-001', '创建订单-复盘商品', '已登录', 'POST /api/create_order {"product_type": "review_times", "product_id": "single_60min", "payment_type": "alipay", "quantity": 1}', '返回 {"success": true, "order_id": "...", "pay_url": "..."}', ''],
        ['PAY-FT-002', '创建订单-模拟商品', '已登录', 'POST /api/create_order {"product_type": "mock_times", "product_id": "mock_single", "payment_type": "wxpay", "quantity": 1}', '返回订单信息和支付二维码', ''],
        ['PAY-FT-003', '创建订单-套餐', '已登录', 'POST /api/create_order {"product_type": "bundle", "product_id": "bundle_1", "payment_type": "alipay", "quantity": 1}', '返回订单信息', ''],
        ['PAY-FT-004', '创建订单-会员', '已登录', 'POST /api/create_order {"product_type": "membership", "product_id": "test_membership", "payment_type": "alipay", "quantity": 1}', '返回订单信息', ''],
        ['PAY-FT-005', '查看订单详情', '订单已创建', 'GET /api/order/{order_id}', '返回订单详情，含 status: "pending"', ''],
        ['PAY-FT-006', '查看用户订单列表', '有历史订单', 'GET /api/orders', '返回用户所有订单，按时间倒序', ''],
        ['PAY-FT-007', '支付回调处理', 'ZPay 回调模拟', 'GET/POST /api/payment/callback 携带正确参数和签名', '返回 "success"，订单状态变更为 paid', ''],
        ['PAY-FT-008', '重新发起支付', '订单状态为 pending', 'POST /api/order/{order_id}/pay {"payment_type": "alipay"}', '返回新的支付二维码', ''],
    ],
    col_widths=[2.5, 3, 2.5, 5, 3, 1.5]
)

add_heading_styled('4.4.2 边界测试', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['PAY-BT-001', '不存在的商品 ID', 'POST /api/create_order 传无效 product_id', '400 错误', ''],
        ['PAY-BT-002', '数量为 0', 'POST /api/create_order {"quantity": 0}', '422 参数验证错误', ''],
        ['PAY-BT-003', '数量为负数', 'POST /api/create_order {"quantity": -1}', '422 参数验证错误', ''],
        ['PAY-BT-004', '支付类型无效', 'POST /api/create_order {"payment_type": "unionpay"}', '400 错误或不支持的支付方式', ''],
        ['PAY-BT-005', '查看他人订单', '用户A查看用户B的 order_id', '403 错误："无权访问此订单"', ''],
        ['PAY-BT-006', '不存在订单', 'GET /api/order/nonexistent_id', '404 错误："订单不存在"', ''],
        ['PAY-BT-007', '已支付订单-重新支付', '订单状态为 paid', '400 错误："订单状态不是待支付"', ''],
        ['PAY-BT-008', '支付回调-签名错误', '回调参数中 sign 不正确', '回调处理失败，但返回 "success" 避免重试', ''],
        ['PAY-BT-009', '支付回调-参数缺失', '回调参数不完整', '回调处理失败，返回 "success"', ''],
        ['PAY-BT-010', '支付回调重复通知', 'ZPay 重复发送同一条回调', '幂等处理，不重复发放配额', ''],
    ],
    col_widths=[3, 5, 5, 3, 1.5]
)

add_heading_styled('4.4.3 数据一致性校验', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['PAY-DC-001', '支付成功后配额发放', '回调处理成功后查询用户配额', '对应商品类型的配额增加正确数量', ''],
        ['PAY-DC-002', '会员购买后权益生效', '购买 test_membership 并回调成功', 'user_membership 表有记录，plan_id 正确', ''],
        ['PAY-DC-003', '套餐购买-多类型配额', '购买 bundle_1（复盘x1+模拟x1）', '复盘和模拟配额各增加 1 次', ''],
        ['PAY-DC-004', '订单金额一致性', '确认订单 amount 与商品价格一致', 'single_60min 价格为 9.9，订单金额为 9.9', ''],
    ],
    col_widths=[3, 4, 4.5, 4.5, 1.5]
)

add_heading_styled('4.4.4 前端冒烟', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['PAY-UI-001', '商城页面渲染', '访问 buy.html', '商品列表、价格、购买按钮正常显示', ''],
        ['PAY-UI-002', '选择商品并下单', '点击商品 → 选择支付方式 → 提交订单', '弹出支付二维码或跳转支付页面', ''],
        ['PAY-UI-003', '订单页面渲染', '访问 orders.html', '历史订单列表、订单状态标签正常展示', ''],
        ['PAY-UI-004', '支付成功反馈', '模拟支付成功后回到订单页', '订单状态变为"已支付"，配额刷新', ''],
    ],
    col_widths=[3, 4.5, 4.5, 4, 1.5]
)

doc.add_page_break()

# ── 4.5 简历评估 ──
add_heading_styled('4.5 简历评估（Resume Evaluation）', level=2)

add_heading_styled('4.5.1 功能测试', level=3)
create_table(
    ['编号', '用例名称', '前置条件', '测试步骤', '预期结果', '状态'],
    [
        ['RES-FT-001', '上传并分析简历', '有简历评估配额，有效 PDF', 'POST /api/resume-analyzer/analyze 上传 PDF + 可选 JD 文本', '返回 {"success": true, "data": {...}, "record_id": "..."}', ''],
        ['RES-FT-002', '带 JD 分析', '同上，带 jd_text', 'POST /api/resume-analyzer/analyze 上传 PDF + jd_text', '分析报告中岗位匹配度更高，建议更精准', ''],
        ['RES-FT-003', '查看评估历史', '已有评估记录', 'GET /api/resume-analyzer/history', '返回历史记录列表，含文件名、分数、时间', ''],
        ['RES-FT-004', '查看单条评估详情', '已有评估记录', 'GET /api/resume-analyzer/history/{record_id}', '返回完整的评估结果 JSON', ''],
        ['RES-FT-005', '删除评估记录', '已有评估记录', 'DELETE /api/resume-analyzer/history/{record_id}', '返回 {"success": true, "message": "删除成功"}', ''],
    ],
    col_widths=[2.5, 3, 3, 4.5, 3, 1.5]
)

add_heading_styled('4.5.2 边界测试', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['RES-BT-001', '无配额-分析', '简历评估配额为 0', '402 错误："简历评估次数不足"', ''],
        ['RES-BT-002', '不支持的文件格式', '上传 .docx / .png / .txt 文件', '400 错误："仅支持PDF格式简历"', ''],
        ['RES-BT-003', '文件超过 5MB', '上传大于 5MB 的 PDF', '400 错误："文件大小不能超过5MB"', ''],
        ['RES-BT-004', '空 PDF 文件', '上传空白/无文本 PDF', '400 错误："未能从PDF中提取到文本内容"', ''],
        ['RES-BT-005', '无 JD 文本', '仅上传简历，不传 JD', '正常分析，岗位类型自动检测', ''],
        ['RES-BT-006', '不存在的记录详情', 'GET 不存在的 record_id', '404 错误："记录不存在"', ''],
        ['RES-BT-007', '删除他人记录', '用户A删除用户B的记录', '404 错误（按 user_id 过滤）', ''],
        ['RES-BT-008', 'LLM 返回格式异常', 'AI 返回非 JSON 格式', '500 错误："分析结果解析失败"', ''],
    ],
    col_widths=[3, 3.5, 5, 4.5, 1.5]
)

add_heading_styled('4.5.3 前端冒烟', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['RES-UI-001', '简历评估页面渲染', '访问 resume-analyzer.html', '上传区域、JD 输入框、历史记录按钮正常', ''],
        ['RES-UI-002', '文件上传交互', '选择 PDF 文件', '文件名显示、上传按钮可用', ''],
        ['RES-UI-003', '评估结果展示', '分析完成', '总分、雷达图、维度分、优劣势、改进建议都正常渲染', ''],
        ['RES-UI-004', '历史记录查看', '点击查看历史', '历史列表加载，可点击查看详情', ''],
    ],
    col_widths=[3, 3.5, 5, 4.5, 1.5]
)

doc.add_page_break()

# ── 4.6 配额发放 ──
add_heading_styled('4.6 配额发放（Quota Granting）', level=2)

add_heading_styled('4.6.1 功能测试', level=3)
create_table(
    ['编号', '用例名称', '前置条件', '测试步骤', '预期结果', '状态'],
    [
        ['QTA-FT-001', '注册赠送配额', '新用户注册登录', '查看用户信息 GET /api/user/info', '复盘 x3、模拟 x1、简历评估 x1（30天有效）', ''],
        ['QTA-FT-002', '购买赠送配额（premium）', '支付回调成功处理', '查询用户 user_quota_items', '新增对应类型的 premium 级别配额记录', ''],
        ['QTA-FT-003', '面豆兑换配额', '面豆余额充足', 'POST /api/exchange/analysis', '面豆扣减 50，复盘配额 +1（basic，30天）', ''],
        ['QTA-FT-004', '配额扣减-复盘', '有复盘配额', '调用复盘分析接口', '配额数 -1，user_quotas 表相应字段更新', ''],
        ['QTA-FT-005', '配额扣减-模拟', '有模拟配额', '创建模拟面试会话', '模拟配额 -1', ''],
        ['QTA-FT-006', '配额扣减-简历评估', '有简历评估配额', '提交简历分析', '简历评估配额 -1', ''],
        ['QTA-FT-007', '配额汇总查询', '有多个来源的配额', 'GET /api/user/info 或配额相关接口', '返回各类型配额的总数和使用情况', ''],
        ['QTA-FT-008', '扣减顺序-basic优先', '同时有 basic + premium 配额', '使用 1 次复盘', '先扣减 basic 级别配额', ''],
    ],
    col_widths=[2.5, 3, 3, 4, 3.5, 1.5]
)

add_heading_styled('4.6.2 边界测试', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['QTA-BT-001', '配额为 0-使用', '所有类型配额均为 0', '对应功能返回 402 额度不足错误', ''],
        ['QTA-BT-002', '配额刚好用完', '配额只剩 1 次，用完后再使用', '第一次成功，第二次返回 402', ''],
        ['QTA-BT-003', '配额过期', '使用已过期的配额批次', 'expire 清理逻辑自动标记 remaining 为 0', ''],
        ['QTA-BT-004', '大量配额叠加', '多次购买/兑换，同一类型多个批次', '总额汇总正确，扣减按过期时间顺序消费', ''],
        ['QTA-BT-005', 'premium 耗尽后切 basic', 'premium 用完，还有 basic', '自动切换到 basic 继续使用', ''],
        ['QTA-BT-006', '所有配额类型均耗尽', '复盘、模拟、简历评估全部为 0', '三个功能入口均提示配额不足', ''],
        ['QTA-BT-007', '并发扣减', '同时发送多个使用请求', '数据库事务保证扣减原子性，不超扣', ''],
    ],
    col_widths=[3, 4, 4.5, 4.5, 1.5]
)

doc.add_page_break()

# ── 4.7 权益/会员管理 ──
add_heading_styled('4.7 权益/会员管理（Membership & Benefits）', level=2)

add_heading_styled('4.7.1 功能测试', level=3)
create_table(
    ['编号', '用例名称', '前置条件', '测试步骤', '预期结果', '状态'],
    [
        ['MBR-FT-001', '会员日配额-复盘', '购买月卡，会员有效', '一天内首次使用复盘', 'consume_membership_quota 返回 true，review_used + 1', ''],
        ['MBR-FT-002', '会员日配额-模拟', '同上', '一天内首次使用模拟', '模拟日配额 + 1', ''],
        ['MBR-FT-003', '会员日配额-超限', '当天已用完日配额', '再次使用', '返回 false，回退到检查普通配额', ''],
        ['MBR-FT-004', '会员日配额-次日重置', '当天用完日配额', '第二天再次使用', '日配额重置，可正常使用', ''],
        ['MBR-FT-005', '会员过期-失效', '会员已过期', '尝试使用会员权益', 'consume_membership_quota 返回 false', ''],
        ['MBR-FT-006', 'Premium 权益-导出', '购买过 premium 包', '调用 /api/mock/report/{id}', 'can_export: true, can_copy: true', ''],
        ['MBR-FT-007', 'Basic 权益-无导出权限', '仅 basic 配额', '调用 /api/mock/report/{id}', 'can_export: false, can_copy: false', ''],
        ['MBR-FT-008', '会员权益-最大时长', '会员用户使用复盘', 'get_user_max_review_duration 返回会员套餐的 max_duration', ''],
        ['MBR-FT-009', 'Premium 权益-最大时长', 'premium 用户使用复盘', '返回对应商品的 max_duration', ''],
        ['MBR-FT-010', 'Basic 权益-最大时长', 'basic 用户使用复盘', '返回 30 分钟', ''],
    ],
    col_widths=[2.5, 3.5, 3, 4, 3, 1.5]
)

add_heading_styled('4.7.2 边界测试', level=3)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['MBR-BT-001', '会员到期当天', '会员最后一天有效', '到期前可使用，到期后不可用', ''],
        ['MBR-BT-002', '终身会员-永不过期', '购买 lifetime', 'expire_at 为 null，始终有效', ''],
        ['MBR-BT-003', '会员+次数包叠加', '同时有会员和 premium 次数包', '权益取并集，最大时长取最高值', ''],
        ['MBR-BT-004', '多次购买同一商品', '购买同一 product_id 多次', '配额叠加为多个批次，过期时间分别计算', ''],
        ['MBR-BT-005', '时长权限-无配额无会员', '配额和会员均为空', 'get_user_max_review_duration 返回 0', ''],
    ],
    col_widths=[3, 4, 4.5, 4.5, 1.5]
)

doc.add_page_break()

# ══════════════════════════════════════════════
# 五、P1 模块测试用例
# ══════════════════════════════════════════════

add_heading_styled('五、P1 模块测试用例', level=1)

add_heading_styled('5.1 签到（Sign-In）', level=2)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['SGN-FT-001', '首次签到', 'POST /api/sign/in', '成功签到，获得随机 1-30 面豆', ''],
        ['SGN-FT-002', '今日已签到-重复签到', '当日已签到后再次请求', '400 错误："今日已签到"', ''],
        ['SGN-FT-003', '查询签到状态-已签到', '今日已签到，GET /api/sign/status', 'signed_in: true，含连续天数', ''],
        ['SGN-FT-004', '查询签到状态-未签到', '今日未签到，GET /api/sign/status', 'signed_in: false', ''],
        ['SGN-FT-005', '连续签到统计', '连续签到多天', '连续天数递增，中断后重置为 1', ''],
        ['SGN-FT-006', '面豆余额更新', '签到成功后', '用户 cocoa_beans 增加对应的随机数量', ''],
    ],
    col_widths=[3, 3.5, 4.5, 5, 1.5]
)

add_heading_styled('5.2 面豆兑换（Exchange）', level=2)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['EXC-FT-001', '兑换复盘', 'POST /api/exchange/analysis（面豆 ≥ 50）', '成功，面豆 -50，复盘配额 +1', ''],
        ['EXC-FT-002', '兑换模拟面试', 'POST /api/exchange/mock（面豆 ≥ 100）', '成功，面豆 -100，模拟配额 +1', ''],
        ['EXC-FT-003', '兑换简历评估', 'POST /api/exchange/resume_eval（面豆 ≥ 20）', '成功，面豆 -20，简历评估配额 +1', ''],
        ['EXC-FT-004', '面豆不足-兑换复盘', '面豆 < 50', '400 错误：面豆不足提示', ''],
        ['EXC-FT-005', '面豆不足-兑换模拟', '面豆 < 100', '400 错误', ''],
        ['EXC-FT-006', '面豆不足-兑换简历评估', '面豆 < 20', '400 错误', ''],
        ['EXC-FT-007', '面豆刚好够-兑换', '面豆 = 50 兑换复盘', '成功，面豆变为 0', ''],
        ['EXC-FT-008', '面豆记录查询', '多次兑换后', 'cocoa_bean_records 表中有对应的收入和支出记录', ''],
    ],
    col_widths=[3, 4, 4.5, 4.5, 1.5]
)

add_heading_styled('5.3 收藏（Favorite）', level=2)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['FAV-FT-001', '收藏-未收藏状态', 'POST /api/favorite/toggle {"target_type": "quiz", "target_id": "1"}', '收藏成功，返回 favorited: true', ''],
        ['FAV-FT-002', '取消收藏-已收藏', '再次 toggle 同一内容', '取消成功，返回 favorited: false', ''],
        ['FAV-FT-003', '收藏列表', 'GET /api/favorite/list', '返回已收藏的内容列表', ''],
        ['FAV-FT-004', '收藏不存在的内容', 'toggle 不存在的 target_id', '收藏记录仍可创建（宽松校验），或返回错误', ''],
    ],
    col_widths=[3, 4, 5, 4, 1.5]
)

add_heading_styled('5.4 订单查询（Order Query）', level=2)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['ORD-FT-001', '订单列表-有订单', '用户有历史订单', '返回订单列表，含所有字段', ''],
        ['ORD-FT-002', '订单列表-无订单', '新用户无订单', '返回空列表 {"success": true, "orders": []}', ''],
        ['ORD-FT-003', '订单详情-各种状态', '查询不同状态的订单', '字段 status 正确：pending / paid / expired', ''],
        ['ORD-FT-004', '订单按时间排序', '多个订单', '订单列表按 created_at 倒序排列', ''],
    ],
    col_widths=[3, 3.5, 5, 4.5, 1.5]
)

doc.add_page_break()

# ══════════════════════════════════════════════
# 六、P2 模块测试用例
# ══════════════════════════════════════════════

add_heading_styled('六、P2 模块测试用例', level=1)

add_heading_styled('6.1 意见反馈（Feedback）', level=2)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['FDB-FT-001', '提交反馈-登录用户', 'POST /api/user/feedback {"type": "suggestion", "content": "建议..."}', '返回 {"success": true}', ''],
        ['FDB-FT-002', '提交反馈-公开反馈', 'POST /api/feedback/public {"name": "用户", "content": "好评"}', '返回 {"success": true}', ''],
        ['FDB-FT-003', '查看我的反馈', '已有反馈记录', '返回我的所有反馈列表', ''],
        ['FDB-FT-004', '查看公开反馈', 'GET /api/feedback/public', '返回公开反馈（前50条）', ''],
        ['FDB-FT-005', '反馈内容为空', 'POST 空 content', '422 或 400 错误', ''],
    ],
    col_widths=[3, 4.5, 4.5, 4, 1.5]
)

add_heading_styled('6.2 活动/福利（Events）', level=2)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['EVT-FT-001', '活动列表', 'GET /api/events/list', '返回当前可用活动列表', ''],
        ['EVT-FT-002', '领取福利-活动存在', 'POST /api/events/claim', '领取成功，配额或面豆发放', ''],
        ['EVT-FT-003', '重复领取', '领取后再次 claim', '400 错误：已领取', ''],
        ['EVT-FT-004', '领取记录', 'GET /api/events/records', '返回领取历史', ''],
    ],
    col_widths=[3, 4, 4.5, 4.5, 1.5]
)

add_heading_styled('6.3 用户信息（User Info）', level=2)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['USR-FT-001', '获取用户信息', 'GET /api/user/info', '返回用户信息包含 phone、nickname、avatar、cocoa_beans、quota 等', ''],
        ['USR-FT-002', '修改昵称-正常', 'PUT /api/user/nickname {"nickname": "新昵称"}', '更新成功', ''],
        ['USR-FT-003', '修改昵称-空字符串', '{"nickname": ""}', '400 错误', ''],
        ['USR-FT-004', '修改昵称-超长', '{"nickname": "A...（>50字）"}', '400 或自动截断', ''],
    ],
    col_widths=[3, 4, 4.5, 4.5, 1.5]
)

doc.add_page_break()

# ══════════════════════════════════════════════
# 七、全局测试项
# ══════════════════════════════════════════════

add_heading_styled('七、全局测试项', level=1)

add_heading_styled('7.1 鉴权安全测试', level=2)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['SEC-FT-001', '未登录访问需鉴权接口', '所有 POST/PUT/DELETE 接口不传 Token', '401 未授权', ''],
        ['SEC-FT-002', 'Token 伪造', '使用任意伪造的 JWT', 'JWT 解码失败，401', ''],
        ['SEC-FT-003', '越权访问他人数据', '用用户A的 Token 操作用户B的数据', '403 或被 user_id 过滤返回空/404', ''],
        ['SEC-FT-004', 'SQL 注入', '参数中传 SQL 注入 payload', '参数化为空或无效值，不泄露数据', ''],
        ['SEC-FT-005', 'XSS', '昵称/反馈内容中包含 <script>alert(1)</script>', '存储时不过滤，但渲染时 HTML 转义', ''],
    ],
    col_widths=[3, 4, 4.5, 4.5, 1.5]
)

add_heading_styled('7.2 后端稳定性测试', level=2)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['STB-FT-001', '服务启动', 'uvicorn main:app --reload', '无报错，端口监听正常', ''],
        ['STB-FT-002', '数据库迁移', '清库后重启', '自动建表，数据初始化（商品/会员套餐）', ''],
        ['STB-FT-003', '连续多次请求', '高频调用同一 API（如 50 次/秒）', '服务不崩溃，返回正常响应或 429', ''],
        ['STB-FT-004', '大文件上传', '上传 50MB 文件', '服务不 OOM，返回文件大小超限错误', ''],
        ['STB-FT-005', 'LLM 超时兜底', '暂停 LLM 服务后调用分析', '返回 500 错误，不挂起', ''],
    ],
    col_widths=[3, 4, 4.5, 4.5, 1.5]
)

add_heading_styled('7.3 前端兼容性测试', level=2)
create_table(
    ['编号', '用例名称', '测试步骤', '预期结果', '状态'],
    [
        ['CMP-UI-001', 'Chrome 浏览器', '所有页面在 Chrome 最新版打开', '正常渲染，功能正常', ''],
        ['CMP-UI-002', 'Firefox 浏览器', '所有页面在 Firefox 最新版打开', '正常渲染，功能正常', ''],
        ['CMP-UI-003', 'Edge 浏览器', '所有页面在 Edge 最新版打开', '正常渲染，功能正常', ''],
        ['CMP-UI-004', '移动端视口', 'Chrome DevTools 模拟 iPhone/Android 屏幕', '页面布局自适应，不溢出', ''],
    ],
    col_widths=[3, 4, 4.5, 4.5, 1.5]
)

doc.add_page_break()

# ══════════════════════════════════════════════
# 八、测试数据构造指南
# ══════════════════════════════════════════════

add_heading_styled('八、测试数据构造指南', level=1)

add_heading_styled('8.1 快速构造测试数据', level=2)

add_para('1. 快速注册测试用户（通过 API）', bold=True)
add_code_block('POST /api/login_by_phone\n'
               '{\n'
               '    "phone": "13800000001",\n'
               '    "code": "123456"  # 需确保验证码有效\n'
               '}')

add_para('2. 手动插入测试配额（直接操作数据库）', bold=True)
add_code_block("INSERT INTO user_quota_items (uuid, user_id, quota_type, source, remaining, expires_at, level, created_at)\n"
               "VALUES \n"
               "('uuid-1', 'test-user-id', 'review', 'register', 3, DATE_ADD(NOW(), INTERVAL 30 DAY), 'basic', NOW()),\n"
               "('uuid-2', 'test-user-id', 'mock', 'register', 1, DATE_ADD(NOW(), INTERVAL 30 DAY), 'basic', NOW()),\n"
               "('uuid-3', 'test-user-id', 'resume_eval', 'register', 1, DATE_ADD(NOW(), INTERVAL 30 DAY), 'basic', NOW());")

add_para('3. 手动插入面豆余额', bold=True)
add_code_block("UPDATE users SET cocoa_beans = 200 WHERE user_id = 'test-user-id';")

add_para('4. 插入测试复盘记录（含 QA 对）', bold=True)
add_code_block("INSERT INTO interview_records (record_id, user_id, audio_filename, full_text, created_at)\n"
               "VALUES ('test-record-001', 'test-user-id', '测试面试.mp3', '面试对话内容...', NOW());")

add_heading_styled('8.2 测试商品清单（本地可用）', level=2)
create_table(
    ['商品 ID', '名称', '价格', '用途'],
    [
        ['test_01', '测试商品', '0.1 元', '快速测试支付流程'],
        ['test_membership', '测试会员', '0.1 元', '快速测试会员权益'],
        ['single_60min', '高级复盘', '9.9 元', '复盘购买流程测试'],
        ['mock_single', '模拟体验', '12.9 元', '模拟面试购买测试'],
        ['bundle_1', '初试锋芒', '19.9 元', '套餐购买测试'],
        ['monthly', '面侠·月卡', '79.9 元', '会员购买测试'],
    ],
    col_widths=[4, 3, 3, 6]
)

doc.add_page_break()

# ══════════════════════════════════════════════
# 九、发布 Checklist
# ══════════════════════════════════════════════

add_heading_styled('九、发布 Checklist', level=1)

add_heading_styled('9.1 MVP 发布准入标准', level=2)
create_table(
    ['检查项', '标准', '通过条件'],
    [
        ['P0 用例通过率', '≥ 95%', '所有 P0 功能测试用例通过'],
        ['P0 阻塞缺陷', '0 个', '无 P0-S0 级别未关闭缺陷'],
        ['P0 严重缺陷', '≤ 2 个', '无 P0-S1 级别未关闭缺陷，或有但已确认规避方案'],
        ['支付流程', '完整走通', '从下单 → 回调 → 配额发放全链路验证通过'],
        ['核心接口', '不报错', '复盘/模拟/简历评估/登录/支付 5 个核心模块 API 正常返回'],
        ['服务启动', '正常', '后端 uvicorn main:app 启动无报错'],
        ['数据迁移', '自动', '从零启动时数据库自动建表、商品初始化'],
    ],
    col_widths=[3, 3, 10]
)

add_heading_styled('9.2 上线前检查', level=2)
add_checklist_item('所有 P0 测试用例执行完毕，结果记录在 local_test.md 中')
add_checklist_item('支付回调在本地模拟通过（可使用 curl 模拟 ZPay 回调）')
add_checklist_item('数据库迁移脚本经过验证（从空库启动正常）')
add_checklist_item('配置文件中的密钥/Token 已检查，无硬编码泄露')
add_checklist_item('前端页面无 404 资源加载错误')
add_checklist_item('后端日志级别调整为生产环境配置')
add_checklist_item('CORS 配置已确认（如有跨域需求）')
add_checklist_item('各页面间导航链接正确（不跳 404）')

doc.add_page_break()

# ══════════════════════════════════════════════
# 十、风险与应对
# ══════════════════════════════════════════════

add_heading_styled('十、风险与应对', level=1)
create_table(
    ['风险项', '影响', '概率', '应对措施'],
    [
        ['阿里云 SMS 服务不可用', '用户无法登录注册', '低', '本地测试用固定验证码 123456 绕过'],
        ['ZPay 支付服务不可用', '无法下单支付', '中', '本地 Mock 回调接口，验证订单状态流转'],
        ['LLM API 超时/限流', '复盘/模拟/简历评估不可用', '中', '前端加 loading 态和超时提示，后端设置超时兜底'],
        ['SQLite 并发写入冲突', '高并发下数据不一致', '低', 'MVP 阶段可接受，后续迁移 MySQL'],
        ['语音识别 ASR 失败', '复盘录音无法转文字', '中', '提供文本复盘替代方案'],
        ['文件上传 OSS 失败', '录音/视频/简历无法存储', '中', '本地 Temp 目录兜底，返回错误提示'],
    ],
    col_widths=[4, 4, 1.5, 6.5]
)

doc.add_page_break()

# ══════════════════════════════════════════════
# 十一、测试执行记录
# ══════════════════════════════════════════════

add_heading_styled('十一、测试执行记录', level=1)
create_table(
    ['测试轮次', '日期', '测试人', '执行模块', '通过/总数', '阻塞缺陷', '严重缺陷', '备注'],
    [
        ['第1轮-P0冒烟', '', '', '登录注册、复盘、模拟面试', '/', '', '', ''],
        ['第2轮-P0边界', '', '', '边界测试', '/', '', '', ''],
        ['第3轮-P1功能', '', '', '签到、兑换、收藏', '/', '', '', ''],
        ['第4轮-P2回归', '', '', '反馈、活动、用户信息', '/', '', '', ''],
        ['第5轮-全局回归', '', '', '鉴权、稳定性、兼容性', '/', '', '', ''],
    ],
    col_widths=[3, 2.5, 2, 4, 2, 2, 2, 2.5]
)

doc.add_page_break()

# ══════════════════════════════════════════════
# 十二、附录
# ══════════════════════════════════════════════

add_heading_styled('十二、附录', level=1)

add_heading_styled('12.1 常用 curl 测试命令', level=2)

add_para('1. 发送验证码', bold=True)
add_code_block('curl -X POST http://localhost:8000/api/send_code ^\n'
               '  -H "Content-Type: application/json" ^\n'
               '  -d "{\\"phone\\": \\"13800000001\\"}"')

add_para('2. 登录（手机号+验证码）', bold=True)
add_code_block('curl -X POST http://localhost:8000/api/login_by_phone ^\n'
               '  -H "Content-Type: application/json" ^\n'
               '  -d "{\\"phone\\": \\"13800000001\\", \\"code\\": \\"123456\\"}"')

add_para('3. 获取用户信息', bold=True)
add_code_block('curl http://localhost:8000/api/user/info ^\n'
               '  -H "Authorization: Bearer YOUR_TOKEN"')

add_para('4. 创建订单', bold=True)
add_code_block('curl -X POST http://localhost:8000/api/create_order ^\n'
               '  -H "Content-Type: application/json" ^\n'
               '  -H "Authorization: Bearer YOUR_TOKEN" ^\n'
               '  -d "{\\"product_type\\": \\"review_times\\", \\"product_id\\": \\"test_01\\", \\"payment_type\\": \\"alipay\\", \\"quantity\\": 1}"')

add_para('5. 模拟支付回调', bold=True)
add_code_block('curl -X GET "http://localhost:8000/api/payment/callback?pid=1647009&out_trade_no=ORDER_ID&trade_no=TEST123&money=0.10&sign=SIGN&sign_type=MD5"')

add_para('6. 签到', bold=True)
add_code_block('curl -X POST http://localhost:8000/api/sign/in ^\n'
               '  -H "Authorization: Bearer YOUR_TOKEN"')

add_para('7. 面豆兑换复盘', bold=True)
add_code_block('curl -X POST http://localhost:8000/api/exchange/analysis ^\n'
               '  -H "Authorization: Bearer YOUR_TOKEN"')

add_para('8. 复盘历史列表', bold=True)
add_code_block('curl http://localhost:8000/api/interview/list ^\n'
               '  -H "Authorization: Bearer YOUR_TOKEN"')

add_para('9. 模拟面试报告列表', bold=True)
add_code_block('curl http://localhost:8000/api/mock/reports ^\n'
               '  -H "Authorization: Bearer YOUR_TOKEN"')

add_heading_styled('12.2 数据库快速查询', level=2)
add_code_block('-- 查看所有用户\n'
               'SELECT user_id, phone, nickname, cocoa_beans FROM users;\n\n'
               '-- 查看用户配额汇总\n'
               'SELECT user_id, review_quota, mock_quota, review_premium, review_basic FROM user_quotas;\n\n'
               '-- 查看用户配额批次明细\n'
               'SELECT * FROM user_quota_items WHERE user_id = \'user-id\' AND remaining > 0 ORDER BY created_at;\n\n'
               '-- 查看用户订单\n'
               'SELECT * FROM orders WHERE user_id = \'user-id\' ORDER BY created_at DESC;\n\n'
               '-- 查看用户签到记录\n'
               'SELECT * FROM sign_ins WHERE user_id = \'user-id\' ORDER BY sign_date DESC;\n\n'
               '-- 查看面豆变动记录\n'
               'SELECT * FROM cocoa_bean_records WHERE user_id = \'user-id\' ORDER BY created_at DESC;')

# ══════════════════════════════════════════════
# 保存
# ══════════════════════════════════════════════

output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'local_test.docx')
doc.save(output_path)
print(f'✅ Word 文档已生成: {output_path}')
