#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成万会 AI应用工程师 简历 Word文档"""
from docx import Document
from docx.shared import Pt, Inches, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import os

doc = Document()

# ==================== 全局样式设置 ====================
style = doc.styles['Normal']
font = style.font
font.name = '微软雅黑'
font.size = Pt(10.5)
font.color.rgb = RGBColor(0x33, 0x33, 0x33)
style.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

for section in doc.sections:
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(1.5)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)


def add_section_heading(text):
    """添加带下划线的小节标题"""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(12)
    run.font.color.rgb = RGBColor(0x1A, 0x47, 0x8A)
    run.font.name = '微软雅黑'
    run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '6')
    bottom.set(qn('w:space'), '1')
    bottom.set(qn('w:color'), '1A478A')
    pBdr.append(bottom)
    pPr.append(pBdr)


def add_bullet(text, bold_prefix=None):
    """添加带可选加粗前缀的项目符号"""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.left_indent = Cm(0.5)
    if bold_prefix:
        run_b = p.add_run(u'● ' + bold_prefix)
        run_b.bold = True
        run_b.font.size = Pt(10)
        run_b.font.name = '微软雅黑'
        run_b.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
        run_n = p.add_run(text)
        run_n.font.size = Pt(10)
        run_n.font.name = '微软雅黑'
        run_n.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    else:
        run = p.add_run(u'● ' + text)
        run.font.size = Pt(10)
        run.font.name = '微软雅黑'
        run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')


def add_sub_text(text, size=9.5, color=None):
    """添加次级说明文字"""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.left_indent = Cm(0.5)
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.font.name = '微软雅黑'
    run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    if color:
        run.font.color.rgb = color


# =====================================================
# 1. 头部信息
# =====================================================
header = doc.add_paragraph()
header.alignment = WD_ALIGN_PARAGRAPH.CENTER
header.paragraph_format.space_after = Pt(0)
run = header.add_run(u'万  会')
run.bold = True
run.font.size = Pt(22)
run.font.color.rgb = RGBColor(0x1A, 0x47, 0x8A)
run.font.name = '微软雅黑'
run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

contact_line = doc.add_paragraph()
contact_line.alignment = WD_ALIGN_PARAGRAPH.CENTER
contact_line.paragraph_format.space_before = Pt(2)
contact_line.paragraph_format.space_after = Pt(0)
run = contact_line.add_run('18659569032  |  1204147661@qq.com')
run.font.size = Pt(10)
run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
run.font.name = '微软雅黑'
run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

job_line = doc.add_paragraph()
job_line.alignment = WD_ALIGN_PARAGRAPH.CENTER
job_line.paragraph_format.space_before = Pt(0)
job_line.paragraph_format.space_after = Pt(6)
run = job_line.add_run('求职意向: AI应用开发工程师 / 全栈开发实习生  (26届 - 2026年6月毕业)')
run.font.size = Pt(10)
run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
run.font.name = '微软雅黑'
run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

# =====================================================
# 2. 个人优势
# =====================================================
add_section_heading('个人优势')

advantages = [
    '独立实现 RAG 架构的 AI 客服系统，熟悉大模型 API 调用与 Prompt Engineering',
    '深度使用 Cursor / Claude Code / Trae 等 AI 编码工具完成毕业设计，开发效率提升约 70%',
    '具备全栈开发能力，能从数据库设计到前端交互独立交付完整项目',
    '自驱力强，主动学习 AI 技术并落地实践；计算机基础扎实，专业排名前 30%',
]
for item in advantages:
    add_bullet(item)

# =====================================================
# 3. 专业技能
# =====================================================
add_section_heading('专业技能')

skill_groups = [
    ('编程语言: ', 'Python(熟练), 了解 Go、Java 基础'),
    ('Web 开发: ', 'Flask、Jinja2、SQLite、RESTful API, 原生 HTML/CSS/JavaScript/AJAX'),
    ('AI & LLM: ', 'DeepSeek API、RAG 架构、Prompt Engineering、LangChain、TF-IDF、jieba'),
    ('数据可视化: ', 'Matplotlib、WordCloud'),
    ('AI 编码工具: ', 'Cursor、Claude Code、Trae(深度使用, 贯穿开发全流程)'),
    ('其他: ', 'Git、Linux 基础、Postman'),
]
for prefix, text in skill_groups:
    add_bullet(text, bold_prefix=prefix)

# =====================================================
# 4. 教育经历
# =====================================================
add_section_heading('教育经历')

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(4)
p.paragraph_format.space_after = Pt(2)
run = p.add_run('厦门大学嘉庚学院')
run.bold = True
run.font.size = Pt(10.5)
run.font.name = '微软雅黑'
run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
run2 = p.add_run('  |  软件工程  |  本科  |  2024.09 - 2026.06')
run2.font.size = Pt(10.5)
run2.font.name = '微软雅黑'
run2.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

edu_items = [
    u'专业排名: 前 30%  |  荣誉: 国家励志奖学金、校三等奖学金(多次)  |  副班长',
    u'主修课程: 计算机组成原理(94)  人工智能基础与应用(90)  Linux 操作系统应用(90)  Web 前端框架技术(90)  Harmony 鸿蒙应用开发(88)  Python 应用程序设计(87)',
]
for item in edu_items:
    add_bullet(item)

# =====================================================
# 5. 实习经历
# =====================================================
add_section_heading('实习经历')

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(4)
p.paragraph_format.space_after = Pt(2)
run = p.add_run('灵智 AI 机器人编程中心')
run.bold = True
run.font.size = Pt(10.5)
run.font.name = '微软雅黑'
run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
run2 = p.add_run('  |  编程老师  |  2024.03 - 2024.07')
run2.font.size = Pt(10.5)
run2.font.name = '微软雅黑'
run2.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

intern_items = [
    '独立负责 3 个班级的图形化编程教学, 自主设计课程并完成实操指导',
    '使用 Claude Code 等 AI 工具辅助生成教学 PPT 与示例代码, 备课效率提升约 50%',
]
for item in intern_items:
    add_bullet(item)

# =====================================================
# 6. 项目经验 (核心)
# =====================================================
add_section_heading('项目经验')

# 项目标题
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(6)
p.paragraph_format.space_after = Pt(2)
run = p.add_run('基于 Flask 的智能点餐系统(毕业设计)')
run.bold = True
run.font.size = Pt(11)
run.font.color.rgb = RGBColor(0x1A, 0x47, 0x8A)
run.font.name = '微软雅黑'
run.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

add_sub_text('Flask  |  Jinja2  |  SQLite  |  DeepSeek API  |  RAG  |  LangChain  |  TF-IDF  |  Cursor / Claude Code / Trae', color=RGBColor(0x88, 0x88, 0x88))

# 项目描述
project_items = [
    ('[AI 智能客服系统] ',
     '设计三层 RAG 架构: '
     '(1) TF-IDF + jieba 中文分词 + 余弦相似度构建本地知识库检索层, 从商品数据库与 FAQ 文档中检索 Top-K 匹配文档; '
     '(2) 实时从 SQLite 注入商品目录作为动态上下文; '
     '(3) 调用 DeepSeek API 生成自然语言回复。'
     '用户提问「推荐辣的菜」「有什么优惠」时, 系统自动检索匹配文档并生成精准回答。'),

    ('[Prompt Engineering 实践] ',
     '设计四层动态 System Prompt: 角色设定 -> 商品目录注入 -> 知识库命中增强 -> 页面上下文自适应; '
     '配合对话历史窗口管理(保留 40 条防 Token 溢出)、标题加权检索策略, 显著提升回答准确率。'),

    ('[LangChain 集成] ',
     '基于 BaseRetriever 接口自定义 TFIDFRetriever, 封装 TF-IDF 检索为标准 LangChain Retriever; '
     '构建「检索 -> 上下文格式化 -> LLM 生成」标准问答链, 预留 Agent 工具调用扩展点。'),

    ('[全栈业务闭环] ',
     '独立完成需求分析 -> 数据库设计(9 张表: 用户/商品/订单/地址/收藏/评价/分类/审核/通知, 支撑 20+ API 接口) '
     '-> 后端接口(10 个 Blueprint 模块) -> 前端交互, '
     '实现用户认证(三角色权限体系)、菜品 CRUD、购物车(满 1000 元享 7.5 折促销引擎)、订单结算、商品评价(评分+文字)、'
     '商家后台数据看板(Matplotlib 每日销售额折线图 + 商品销量柱状图 + WordCloud 商品词云, 辅助商家识别畅销品类)。'),

    ('[AI 辅助开发] ',
     '全程使用 Cursor / Claude Code / Trae 协同编程, 通过 AI 生成代码骨架、辅助 Debug SQL 联表查询、重构 AJAX 异步交互逻辑, 开发效率提升约 70%。'),

    ('[架构抽象能力] ',
     '将 TF-IDF 检索引擎封装为可复用模块(TFIDFSearcher / TFIDFRetriever 类), '
     '支持文档动态加载、增量更新词表、阈值调参, 具备通用 AI 基础设施组件的设计思维。'),
]
for prefix, text in project_items:
    add_bullet(text, bold_prefix=prefix)

# =====================================================
# 保存
# =====================================================
output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '万会_简历_优化版.docx')
doc.save(output_path)
print('Done: ' + output_path)
