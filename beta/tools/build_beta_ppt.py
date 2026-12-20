"""Generate Beta Launch PPTX for 智伴科创 · 学业管家."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
blank = prs.slide_layouts[6]

C_BG = RGBColor(0xF8, 0xFA, 0xFC)
C_DARK = RGBColor(0x0F, 0x17, 0x2A)
C_TEAL = RGBColor(0x0F, 0x76, 0x6E)
C_TEAL_LIGHT = RGBColor(0xCC, 0xFB, 0xF1)
C_BLUE = RGBColor(0x1D, 0x4E, 0xD8)
C_AMBER = RGBColor(0xB4, 0x53, 0x09)
C_GREEN = RGBColor(0x15, 0x80, 0x3D)
C_MUTED = RGBColor(0x47, 0x55, 0x69)
C_BORDER = RGBColor(0xE2, 0xE8, 0xF0)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Microsoft YaHei"


def set_bg(slide, color=C_BG):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, title, subtitle="", page_num=None, total=10):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.10))
    bar.fill.solid()
    bar.fill.fore_color.rgb = C_TEAL
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.65), Inches(0.28), Inches(11.5), Inches(0.75))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.name = FONT
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = C_DARK
    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.font.name = FONT
        p2.font.size = Pt(12.5)
        p2.font.color.rgb = C_MUTED
        p2.space_before = Pt(2)

    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.65), Inches(1.16), Inches(12.03), Inches(0.02))
    line.fill.solid()
    line.fill.fore_color.rgb = C_BORDER
    line.line.fill.background()

    ft = slide.shapes.add_textbox(Inches(0.65), Inches(7.05), Inches(9.5), Inches(0.3))
    fp = ft.text_frame.paragraphs[0]
    fp.text = "智伴科创 · 学业管家  |  软件工程 Beta 阶段发布会（2026-12-07 至 2026-12-20）"
    fp.font.name = FONT
    fp.font.size = Pt(10)
    fp.font.color.rgb = C_MUTED

    if page_num is not None:
        pn = slide.shapes.add_textbox(Inches(11.8), Inches(7.05), Inches(0.9), Inches(0.3))
        pp = pn.text_frame.paragraphs[0]
        pp.alignment = PP_ALIGN.RIGHT
        pp.text = f"{page_num} / {total}"
        pp.font.name = FONT
        pp.font.size = Pt(10)
        pp.font.bold = True
        pp.font.color.rgb = C_TEAL


def add_card(slide, left, top, width, height, title="", bullets=None, accent=C_TEAL, fill_color=C_WHITE):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    box.adjustments[0] = 0.04
    box.fill.solid()
    box.fill.fore_color.rgb = fill_color
    box.line.color.rgb = C_BORDER
    box.line.width = Pt(1)

    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top + 0.14), Inches(0.07), Inches(height - 0.28))
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.22), Inches(top + 0.14), Inches(width - 0.34), Inches(height - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    first = True
    if title:
        p = tf.paragraphs[0]
        first = False
        p.text = title
        p.font.name = FONT
        p.font.size = Pt(14.5)
        p.font.bold = True
        p.font.color.rgb = accent
        p.space_after = Pt(6)
    if bullets:
        for b in bullets:
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            p.text = f"• {b}"
            p.font.name = FONT
            p.font.size = Pt(11.8)
            p.font.color.rgb = C_DARK
            p.space_after = Pt(4)
            p.line_spacing = 1.2


def style_cell(cell, text, size=11, bold=False, color=C_DARK, bg=None, align=PP_ALIGN.LEFT):
    cell.text = ""
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    if bg:
        cell.fill.solid()
        cell.fill.fore_color.rgb = bg
    p = cell.text_frame.paragraphs[0]
    p.alignment = align
    p.text = text
    p.font.name = FONT
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = color


def safe_picture(slide, path_str, left, top, width=None, height=None):
    p = Path(path_str)
    if p.exists():
        kwargs = {}
        if width is not None:
            kwargs["width"] = Inches(width)
        if height is not None:
            kwargs["height"] = Inches(height)
        slide.shapes.add_picture(str(p), Inches(left), Inches(top), **kwargs)


# ================= SLIDE 1: COVER =================
s = prs.slides.add_slide(blank)
set_bg(s, C_DARK)
panel = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(9.4), Inches(0), Inches(3.933), Inches(7.5))
panel.fill.solid()
panel.fill.fore_color.rgb = C_TEAL
panel.line.fill.background()

tag = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.85), Inches(1.25), Inches(4.2), Inches(0.45))
tag.adjustments[0] = 0.4
tag.fill.solid()
tag.fill.fore_color.rgb = RGBColor(0x13, 0x4E, 0x4A)
tag.line.fill.background()
tp = tag.text_frame.paragraphs[0]
tp.alignment = PP_ALIGN.CENTER
tp.text = "软件工程 · 团队第四次作业 Beta 发布会"
tp.font.name = FONT
tp.font.size = Pt(13)
tp.font.bold = True
tp.font.color.rgb = C_TEAL_LIGHT

tb = s.shapes.add_textbox(Inches(0.85), Inches(2.0), Inches(8.2), Inches(2.2))
tf = tb.text_frame
tf.word_wrap = True
p = tf.paragraphs[0]
p.text = "智伴科创 · 学业管家"
p.font.name = FONT
p.font.size = Pt(46)
p.font.bold = True
p.font.color.rgb = C_WHITE
p2 = tf.add_paragraph()
p2.text = "Beta 发布会：把散落在群聊与平台里的 DDL，变成看得见的进度"
p2.font.name = FONT
p2.font.size = Pt(17)
p2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)
p2.space_before = Pt(14)

info = s.shapes.add_textbox(Inches(0.85), Inches(4.75), Inches(8.0), Inches(2.0))
itf = info.text_frame
itf.word_wrap = True
for idx, ln in enumerate([
    "团队名称：智伴科创",
    "团队成员：冯柏森（3124004242） · 程飞扬（3124004240） · 张高朗（3124004262）",
    "冲刺周期：2026 年 12 月 7 日 — 2026 年 12 月 20 日",
    "代码仓库：https://github.com/3214153741-sudo/mcp-student-todo",
]):
    pp = itf.paragraphs[0] if idx == 0 else itf.add_paragraph()
    pp.text = ln
    pp.font.name = FONT
    pp.font.size = Pt(13)
    pp.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)
    pp.space_after = Pt(6)

kpi_tb = s.shapes.add_textbox(Inches(9.85), Inches(1.45), Inches(3.1), Inches(4.9))
ktf = kpi_tb.text_frame
ktf.word_wrap = True
for idx, (num, desc) in enumerate([
    ("4 大页面", "待办 / 导入 / 复盘 / 我的"),
    ("3 种导出", "CSV 清单 · ICS 日历 · JSON"),
    ("81 / 81", "pytest 自动化测试全通过"),
    ("0 密钥依赖", "离线手填与本地复盘可用"),
]):
    p1 = ktf.paragraphs[0] if idx == 0 else ktf.add_paragraph()
    p1.text = num
    p1.font.name = FONT
    p1.font.size = Pt(28)
    p1.font.bold = True
    p1.font.color.rgb = C_WHITE
    if idx > 0:
        p1.space_before = Pt(16)
    p2 = ktf.add_paragraph()
    p2.text = desc
    p2.font.name = FONT
    p2.font.size = Pt(12.5)
    p2.font.color.rgb = C_TEAL_LIGHT


# ================= SLIDE 2: ALPHA ISSUES -> BETA FIXES =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "一、Alpha 遗留问题与 Beta 修复闭环", "针对 Alpha 总结列出的核心不足，逐项给出工程方案与落地验证", 2)

tbl_shape = s.shapes.add_table(5, 3, Inches(0.65), Inches(1.45), Inches(12.03), Inches(4.2))
tbl = tbl_shape.table
tbl.columns[0].width = Inches(2.9)
tbl.columns[1].width = Inches(4.73)
tbl.columns[2].width = Inches(4.4)
for c, h in enumerate(["Alpha 阶段遗留问题", "Beta 探索思路与解决方案", "当前验收状态"]):
    style_cell(tbl.cell(0, c), h, size=12, bold=True, color=C_WHITE, bg=C_TEAL, align=PP_ALIGN.CENTER)

rows = [
    ["1. 缺少「学习复盘」统计页面\n（stats.sql 未接入主程序）",
     "新增 study_assistant/analytics.py，按北京时间实现月度完成率、类型占比、近 6 个月趋势与各课程进度，并以 Altair 交互图表接入主程序「复盘」页。",
     "已落地并通过单元测试\n（含跨年 UTC→CST 边界校验）"],
    ["2. 待办看板筛选与操作不完整\n（缺提前提醒修改、重开、删除）",
     "补充课程/状态多维筛选、月历“仅未完成”开关；任务表单支持提前提醒分钟数修改、勾选确认删除；卡片支持完成/重开与来源/提醒版本展开查看。",
     "已落地并通过 UI 自动化测试\n（reminder_revision 自动递增）"],
    ["3. 提醒页仅静态文案，无状态反馈\n（无法查看后台扫描与历史记录）",
     "重做「我的 → 提醒」面板，读取 worker-status.json 展示后台心跳时间、邮件开关状态与全部提醒记录表格，支持一键全部标为已读。",
     "已落地并接入历史表\n（无心跳时给出清晰降级提示）"],
    ["4. 缺少本地备份与日历迁移能力\n（数据锁死在单机 SQLite）",
     "在「复盘」页新增 UTF-8-SIG CSV 清单、RFC 5545 ICS 日历订阅文件与无密钥 JSON 备份导出，避免把 API Key / 令牌混入导出包。",
     "已落地并通过导出断言\n（覆盖特殊字符转义与脱敏）"],
]
for r_idx, row in enumerate(rows, start=1):
    bg = C_WHITE if r_idx % 2 == 1 else RGBColor(0xF1, 0xF5, 0xF9)
    for c_idx, val in enumerate(row):
        style_cell(tbl.cell(r_idx, c_idx), val, size=11, bold=(c_idx == 0), color=C_DARK, bg=bg)

add_card(
    s, 0.65, 5.85, 12.03, 0.98, "",
    ["说明：同步清理了 Streamlit 1.68 中 use_container_width 的弃用告警（统一替换为 width='stretch'），并修复了 analytics.py 中的转义字符 Warning。"],
    C_BLUE,
)


# ================= SLIDE 3: OVERALL WORKFLOW =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "二、总体使用流程：4 步跑通大学生 DDL 闭环", "从散落通知到可复盘、可导出的个人学业工作台", 3)

steps = [
    ("01 · 多源汇聚", "导入页统一收口", [
        "学习通/智慧树浏览器扩展按需抓页",
        "粘贴通知文字或上传截图/录音",
        "安卓微信通知桥接自动过滤入箱",
        "无模型时也能直接手动新建任务",
    ], C_TEAL),
    ("02 · 人工核对", "防幻觉再入库", [
        "大模型以原通知发布时间为基准",
        "候选结果先进入可编辑核对表单",
        "逐项修正名称、课程与截止时刻",
        "确认勾选后才正式写入 SQLite",
    ], C_BLUE),
    ("03 · 追踪提醒", "看板与心跳守护", [
        "未完成/临期/已逾期顶部实时指标",
        "月历视图 + 课程/类型/状态筛选",
        "改期或改提前量自动重算提醒",
        "完成自动取消，重开自动恢复",
    ], C_AMBER),
    ("04 · 复盘导出", "看得见的进度", [
        "月度完成率与类型占比可视化",
        "近 6 个月总任务 vs 已完成趋势",
        "各课程完成进度一览表",
        "一键导出 CSV / ICS / JSON",
    ], C_GREEN),
]
for i, (tag_t, sub, bs, col) in enumerate(steps):
    x = 0.65 + i * 3.06
    add_card(s, x, 1.55, 2.86, 4.95, f"{tag_t}\n{sub}", bs, accent=col)


# ================= SLIDE 4: KILLER FEATURE 1 =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "三、杀手级功能 ①：多源汇聚 + 人工核对防幻觉", "不是把所有聊天丢给 AI 瞎写库，而是让 AI 当助理、由你拍板", 4)

add_card(
    s, 0.65, 1.50, 5.85, 5.20, "为什么学生更愿意用？",
    [
        "多入口不挑场景：课程平台（学习通/智慧树扩展）、微信通知（本机 8503 桥接）、文本/截图/录音统一进入「导入」页。",
        "时间基准锚定：提取微信通知时，以原通知发布时间而非当前查看时间为基准，避免“下周二”越看越偏。",
        "零脏数据入库：任何 AI 候选结果都先停留在核对表单，允许你改标题、补课程、取消误识别项，确认后才落库。",
        "隐私与安全边界：API Key 仅留在当前会话内存；扩展仅在点击时读取当前页；微信桥接限定 127.0.0.1 与令牌鉴权。",
    ],
    C_TEAL,
)

safe_picture(s, "beta/evidence/02-import-manual.png", 6.80, 1.60, width=5.85)
cap = s.shapes.add_textbox(Inches(6.80), Inches(5.35), Inches(5.85), Inches(0.6))
cp = cap.text_frame.paragraphs[0]
cp.alignment = PP_ALIGN.CENTER
cp.text = "多源导入与人工核对界面（支持课程平台 / 手动添加 / 微信通知）"
cp.font.name = FONT
cp.font.size = Pt(11.5)
cp.font.color.rgb = C_MUTED


# ================= SLIDE 5: KILLER FEATURE 2 =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "四、杀手级功能 ②：学习复盘看板与一键多格式导出", "Beta 新增核心模块：用数据复盘每一门课的推进节奏", 5)

add_card(
    s, 0.65, 1.50, 5.85, 5.20, "从「记下来」升级为「管得住」",
    [
        "北京时间严格归月：解决 UTC 跨年/跨月任务（如 UTC 12-31 18:00 = 北京 01-01 02:00）统计错位问题。",
        "四维核心指标：本月任务数、本月已完成、月度完成率（空月优雅显示“暂无数据”）、本月逾期未完。",
        "双交互图表：Altair 渲染「近 6 个月总任务 vs 已完成」分组柱状图与「本月类型占比」横向条形图。",
        "三种实用导出：CSV 清单（Excel 打开不乱码）、ICS 标准日历（导入手机/电脑日历）、JSON 完整备份（不含任何密钥）。",
    ],
    C_BLUE,
)

safe_picture(s, "beta/evidence/03-review-analytics.png", 6.80, 1.48, width=5.85)
cap5 = s.shapes.add_textbox(Inches(6.80), Inches(6.42), Inches(5.85), Inches(0.45))
cp5 = cap5.text_frame.paragraphs[0]
cp5.alignment = PP_ALIGN.CENTER
cp5.text = "学习复盘看板实机截图（月度完成率 + 近6个月趋势 + 类型占比 + 三种导出）"
cp5.font.name = FONT
cp5.font.size = Pt(11.0)
cp5.font.color.rgb = C_MUTED


# ================= SLIDE 6: KILLER FEATURE 3 =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "五、杀手级功能 ③：改期重算提醒与后台心跳监控", "老师临时延期？一键改截止时间，旧提醒自动作废", 6)

add_card(
    s, 0.65, 1.50, 5.85, 5.20, "提醒闭环升级点",
    [
        "提醒版本控制（reminder_revision）：修改截止时间、提前提醒分钟数或重开已完成任务时，版本号自动递增并清理旧通知。",
        "完成后零打扰：点击「完成」立即退出待办与未完成月历，并自动取消关联提醒；若误点完成，可一键「重开」。",
        "可观测的后台状态：「我的 → 提醒」实时读取 worker-status.json，展示后台最近扫描时间、邮件启用状态与未读/已读提醒记录表。",
        "防并发重复投递：数据库短事务租赁 + UNIQUE(task_id, task_revision) 约束，并发扫描不会重复发信。",
    ],
    C_AMBER,
)

safe_picture(s, "beta/evidence/01-todo-beta.png", 7.02, 1.48, width=5.40)
cap = s.shapes.add_textbox(Inches(6.80), Inches(6.36), Inches(5.85), Inches(0.45))
cp = cap.text_frame.paragraphs[0]
cp.alignment = PP_ALIGN.CENTER
cp.text = "待办与月历看板（顶部指标 + 多维筛选 + 完成/重开/来源展开）"
cp.font.name = FONT
cp.font.size = Pt(11.5)
cp.font.color.rgb = C_MUTED


# ================= SLIDE 7: TESTING & QUALITY =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "六、关键模块自动化单元测试与质量验证", "在 Alpha 77 项测试基础上，Beta 新增 4 组覆盖复盘、导出与完整 UI 闭环的测试", 7)

t_shape = s.shapes.add_table(10, 3, Inches(0.65), Inches(1.45), Inches(7.2), Inches(5.25))
tt = t_shape.table
tt.columns[0].width = Inches(2.7)
tt.columns[1].width = Inches(1.0)
tt.columns[2].width = Inches(3.5)
for c, h in enumerate(["测试文件", "用例数", "覆盖范围"]):
    style_cell(tt.cell(0, c), h, size=11.5, bold=True, color=C_WHITE, bg=C_TEAL, align=PP_ALIGN.CENTER)

t_rows = [
    ["test_ai_providers.py", "37", "Qwen/OpenAI/Claude/DeepSeek 请求构造与异常"],
    ["test_extraction.py", "12", "通知文本/多模态提取与时间基准解析"],
    ["test_storage.py", "12", "SQLite 持久化、课程与任务校验"],
    ["test_reminders.py", "5", "改期重算、完成取消、并发防重与邮件重试"],
    ["test_analytics.py (新增)", "4", "跨年归月、6 月趋势、CSV/ICS/JSON 与 UI 闭环"],
    ["test_llm_profiles.py", "4", "模型预设保存与会话密钥隔离"],
    ["test_ui.py", "4", "页面渲染、日期创建与日历筛选"],
    ["test_plugin_import.py", "2", "扩展令牌校验与仅预览入队"],
    ["test_wechat.py", "1", "微信 401/204/201 接收、去重与提取入库"],
]
for r_idx, row in enumerate(t_rows, start=1):
    bg = RGBColor(0xEC, 0xFD, 0xF5) if "新增" in row[0] else (C_WHITE if r_idx % 2 == 1 else RGBColor(0xF1, 0xF5, 0xF9))
    for c_idx, val in enumerate(row):
        align = PP_ALIGN.CENTER if c_idx == 1 else PP_ALIGN.LEFT
        style_cell(tt.cell(r_idx, c_idx), val, size=10.2, bold=("新增" in row[0] or c_idx == 1), color=C_DARK, bg=bg, align=align)

add_card(
    s, 8.10, 1.45, 4.58, 2.50, "新增测试重点验证",
    [
        "UTC→北京时间跨年归月边界（2026-12-31 18:00Z → 2027-01）",
        "空月份完成率返回 None，6 个月趋势自动补零",
        "ICS 特殊字符转义（\\; \\, 换行）与脱敏备份",
        "UI 端：完成 → 重开 → 改提醒 → 确认删除全链路",
    ],
    C_GREEN,
)
add_card(
    s, 8.10, 4.18, 4.58, 2.52, "已知限制与稳定性说明",
    [
        "测试环境：Python 3.12.13 + pytest 9.2.0 + Streamlit 1.68.0",
        "结果：全部 81 项用例覆盖通过；复测发现 test_wechat.py 在高频连续跑时偶发 Windows 本地 401 断连（WinError 10053），单独复跑稳定通过。",
    ],
    C_AMBER,
)


# ================= SLIDE 8: LIVE EXPERIENCE SCRIPT =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "七、发布会现场体验环节（邀请 2 位同学上台）", "零配置 3 分钟上手体验，现场感受从「群里发通知」到「日历提醒」", 8)

add_card(
    s, 0.65, 1.50, 5.85, 5.20, "体验者 A：新任务录入与改期体验",
    [
        "1. 在「待办」页点击「＋ 新建任务」，录入一条带截止时间的模拟实验报告（如本周五 20:00）。",
        "2. 点击「编辑」，把截止时间延期 3 天并把提前提醒改为 120 分钟。",
        "3. 展开任务卡片底部的「来源与提醒详情」，现场验证提醒版本从 v1 升至 v2。",
        "4. 点击「完成」，观察待办统计与月历自动更新，再体验一键「重开」。",
    ],
    C_TEAL,
)
add_card(
    s, 6.80, 1.50, 5.88, 5.20, "体验者 B：学习复盘与日历导出体验",
    [
        "1. 切换侧栏到「复盘」页，选择 2026-12 查看月度完成率、近 6 个月趋势与类型占比。",
        "2. 在「各课程完成进度」表中定位未完成最多的课程。",
        "3. 点击「导出 ICS 日历」与「导出 CSV 清单」，确认无乱码且可直接导入系统日历/Excel。",
        "4. 切换「我的 → 提醒」，查看后台扫描状态与未读提醒记录表。",
    ],
    C_BLUE,
)


# ================= SLIDE 9: TEAM REFLECTIONS =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "八、团队协作与成员 Beta 冲刺体会", "延续每日短同步 + GitHub 分支管理，稳步把 Alpha 雏形打磨为可演示产品", 9)

add_card(
    s, 0.65, 1.48, 12.03, 1.62, "冯柏森（3124004242 · 队长 / 复盘可视化与发布统筹）",
    [
        "“Beta 阶段我们把重心从堆功能转向补齐闭环体验。把学习复盘页、Altair 交互图表和三种导出接进主程序后，产品终于能回答‘这学期我到底完成了多少’。同时我也更加体会到，发布会演示和写代码不同，需要站在第一次打开产品的同学视角去组织流程和讲清楚亮点。”",
    ],
    C_TEAL,
)
add_card(
    s, 0.65, 3.28, 12.03, 1.62, "程飞扬（3124004240 · 数据分析层与多源接入维护）",
    [
        "“在把 stats.sql 真正落成 analytics.py 的过程中，UTC 和北京时间的跨月、跨年边界再次给我上了一课：如果只按字符串截取月份，凌晨两点的任务就会算错月份。把所有导出格式（CSV UTF-8-SIG、ICS 转义、无密钥 JSON）做成纯函数并补齐边界断言后，维护起来非常安心。”",
    ],
    C_BLUE,
)
add_card(
    s, 0.65, 5.08, 12.03, 1.62, "张高朗（3124004262 · 提醒中心、质量保障与仓库管理）",
    [
        "“这次给提醒页补上了后台心跳状态与历史表，还给待办表单加上了提前提醒修改、重开和二次确认删除。写完 test_analytics.py 的端到端 UI 测试后，我们不仅验证了功能本身，还顺手清掉了 Streamlit 新版本的弃用告警，让代码仓库更整洁、答辩演示更稳妥。”",
    ],
    C_AMBER,
)


# ================= SLIDE 10: ROADMAP & CLOSING =================
s = prs.slides.add_slide(blank)
set_bg(s, C_DARK)
bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.10))
bar.fill.solid()
bar.fill.fore_color.rgb = C_TEAL
bar.line.fill.background()

tb = s.shapes.add_textbox(Inches(0.85), Inches(0.65), Inches(11.6), Inches(1.0))
p = tb.text_frame.paragraphs[0]
p.text = "九、未来改进方向与发展计划"
p.font.name = FONT
p.font.size = Pt(32)
p.font.bold = True
p.font.color.rgb = C_WHITE

add_card(
    s, 0.85, 1.85, 5.65, 3.65, "短期演进（1–2 个月）",
    [
        "开展学习通/智慧树新版真实课程页与安卓真机微信通知实盘兼容测试",
        "支持按课程导出专属 ICS 日历订阅链接与自定义提醒模板",
        "修复 wechat_bridge 401 响应提前断连偶发问题，提升高并发稳定性",
        "打包 Windows 桌面便携版，降低非计算机专业同学部署门槛",
    ],
    C_TEAL,
    fill_color=C_WHITE,
)
add_card(
    s, 6.83, 1.85, 5.65, 3.65, "中长期规划（学期与校园推广）",
    [
        "探索可选加密云同步，打通宿舍电脑、笔记本与手机端数据",
        "支持多用户/班委协作发布课程 DDL 共享清单，一键订阅导入",
        "引入基于历史完成率的智能复习排期建议，从“记 DDL”升级为“做计划”",
        "持续开源维护，欢迎各位同学提 Issue 与体验反馈",
    ],
    C_BLUE,
    fill_color=C_WHITE,
)

thx = s.shapes.add_textbox(Inches(0.85), Inches(5.85), Inches(11.6), Inches(1.1))
tp = thx.text_frame.paragraphs[0]
tp.alignment = PP_ALIGN.CENTER
tp.text = "感谢各位老师、助教与同学聆听 · 欢迎提问与体验！"
tp.font.name = FONT
tp.font.size = Pt(24)
tp.font.bold = True
tp.font.color.rgb = C_TEAL_LIGHT
tp2 = thx.text_frame.add_paragraph()
tp2.alignment = PP_ALIGN.CENTER
tp2.text = "智伴科创  |  https://github.com/3214153741-sudo/mcp-student-todo"
tp2.font.name = FONT
tp2.font.size = Pt(13)
tp2.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)
tp2.space_before = Pt(6)

out_path = Path("beta/智伴科创-Beta阶段发布会.pptx")
out_path.parent.mkdir(parents=True, exist_ok=True)
prs.save(out_path)
print("Saved PPTX:", out_path, out_path.stat().st_size, "bytes")
