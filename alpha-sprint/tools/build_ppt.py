"""Generate Alpha Defense PPTX for 智伴科创 · 学业管家."""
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
C_MUTED = RGBColor(0x47, 0x55, 0x69)
C_BORDER = RGBColor(0xE2, 0xE8, 0xF0)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Microsoft YaHei"


def set_bg(slide, color=C_BG):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, title, subtitle="", page_num=None):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.10))
    bar.fill.solid()
    bar.fill.fore_color.rgb = C_TEAL
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.65), Inches(0.30), Inches(11.5), Inches(0.75))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.name = FONT
    p.font.size = Pt(27)
    p.font.bold = True
    p.font.color.rgb = C_DARK
    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.font.name = FONT
        p2.font.size = Pt(12.5)
        p2.font.color.rgb = C_MUTED
        p2.space_before = Pt(2)

    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.65), Inches(1.18), Inches(12.03), Inches(0.02))
    line.fill.solid()
    line.fill.fore_color.rgb = C_BORDER
    line.line.fill.background()

    ft = slide.shapes.add_textbox(Inches(0.65), Inches(7.05), Inches(9.5), Inches(0.3))
    fp = ft.text_frame.paragraphs[0]
    fp.text = "智伴科创 · 学业管家  |  软件工程 Alpha 阶段冲刺答辩（2026-11-23 至 2026-12-06）"
    fp.font.name = FONT
    fp.font.size = Pt(10)
    fp.font.color.rgb = C_MUTED

    if page_num is not None:
        pn = slide.shapes.add_textbox(Inches(11.8), Inches(7.05), Inches(0.9), Inches(0.3))
        pp = pn.text_frame.paragraphs[0]
        pp.alignment = PP_ALIGN.RIGHT
        pp.text = f"{page_num} / 10"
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
        p.font.size = Pt(15)
        p.font.bold = True
        p.font.color.rgb = accent
        p.space_after = Pt(6)
    if bullets:
        for b in bullets:
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            p.text = f"• {b}"
            p.font.name = FONT
            p.font.size = Pt(12)
            p.font.color.rgb = C_DARK
            p.space_after = Pt(4)
            p.line_spacing = 1.18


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


# ================= SLIDE 1: COVER =================
s = prs.slides.add_slide(blank)
set_bg(s, C_DARK)
panel = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(9.4), Inches(0), Inches(3.933), Inches(7.5))
panel.fill.solid()
panel.fill.fore_color.rgb = C_TEAL
panel.line.fill.background()

tag = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.85), Inches(1.25), Inches(3.7), Inches(0.45))
tag.adjustments[0] = 0.4
tag.fill.solid()
tag.fill.fore_color.rgb = RGBColor(0x13, 0x4E, 0x4A)
tag.line.fill.background()
tp = tag.text_frame.paragraphs[0]
tp.alignment = PP_ALIGN.CENTER
tp.text = "软件工程 · 团队项目 Alpha 阶段答辩"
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
p2.text = "多源学业通知汇聚 · 大模型结构化提取 · 截止提醒看板"
p2.font.name = FONT
p2.font.size = Pt(18)
p2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)
p2.space_before = Pt(14)

info = s.shapes.add_textbox(Inches(0.85), Inches(4.75), Inches(8.0), Inches(2.0))
itf = info.text_frame
itf.word_wrap = True
lines = [
    "团队名称：智伴科创",
    "团队成员：冯柏森（3124004242） · 程飞扬（3124004240） · 张高朗（3124004262）",
    "冲刺周期：2026 年 11 月 23 日 — 2026 年 12 月 6 日（14 天）",
    "代码仓库：https://github.com/3214153741-sudo/mcp-student-todo",
]
for idx, ln in enumerate(lines):
    pp = itf.paragraphs[0] if idx == 0 else itf.add_paragraph()
    pp.text = ln
    pp.font.name = FONT
    pp.font.size = Pt(13)
    pp.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)
    pp.space_after = Pt(6)

kpi_tb = s.shapes.add_textbox(Inches(9.85), Inches(1.50), Inches(3.1), Inches(4.9))
ktf = kpi_tb.text_frame
ktf.word_wrap = True
kpis = [
    ("14 天", "Alpha 完整冲刺周期"),
    ("100%", "5 项核心改进全部达成"),
    ("77 / 77", "pytest 自动化测试全通过"),
    ("0 报错", "无头 Edge 端到端实测"),
]
for idx, (num, desc) in enumerate(kpis):
    p1 = ktf.paragraphs[0] if idx == 0 else ktf.add_paragraph()
    p1.text = num
    p1.font.name = FONT
    p1.font.size = Pt(30)
    p1.font.bold = True
    p1.font.color.rgb = C_WHITE
    if idx > 0:
        p1.space_before = Pt(14)
    p2 = ktf.add_paragraph()
    p2.text = desc
    p2.font.name = FONT
    p2.font.size = Pt(12.5)
    p2.font.color.rgb = C_TEAL_LIGHT

# ================= SLIDE 2: AGENDA & OVERVIEW =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "一、答辩议程与项目定位", "面向高校学生的多源学业通知汇聚与 DDL 智能管理工具", 2)

add_card(
    s, 0.65, 1.45, 5.85, 5.25, "项目核心痛点与 Alpha 目标",
    [
        "痛点：作业/考试/通知分散在学习通、智慧树、微信群与截图录音中，人工抄录耗时且极易遗漏 DDL。",
        "核心闭环：多源采集 → 大模型结构化提取 → 人工核对确认 → SQLite 入库 → 月历看板与改期重算提醒。",
        "Alpha 阶段定位：交付本地一键可运行、无外部依赖可复现验收的桌面 Web 完整版本（v0.2.0）。",
        "防幻觉设计：所有 AI 提取结果均经人工核对表单再入库，同时提供零模型纯手填离线通道。",
    ],
    C_TEAL,
)

add_card(
    s, 6.80, 1.45, 5.88, 5.25, "本次答辩汇报结构（覆盖全部评分要点）",
    [
        "01 成员分工与预期计划（120 工时 / 100 SP 与四阶段里程碑）",
        "02 实际进度曲线与燃尽图（14 天冲刺节奏与追平过程）",
        "03 遇到的问题与解决方案（4 类典型工程障碍与落地对策）",
        "04 系统实际架构与部署流程（Streamlit + SQLite + 多模型 + 本地桥接）",
        "05 核心界面实测展示（Playwright 无头 Edge 真实运行截图）",
        "06 测试安排、工具运用与测试评述（77 项 pytest + 浏览器冒烟）",
        "07 团队成员过程体会与 Beta 阶段展望",
    ],
    C_BLUE,
)

# ================= SLIDE 3: DIVISION & PLAN =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "二、成员分工与预期计划", "14 天冲刺划分为 M1–M4 四个里程碑，总计规划 120 工时（100 SP）", 3)

tbl_shape = s.shapes.add_table(4, 5, Inches(0.65), Inches(1.45), Inches(12.03), Inches(3.2))
tbl = tbl_shape.table
for i, w in enumerate([1.5, 1.8, 5.83, 1.45, 1.45]):
    tbl.columns[i].width = Inches(w)

for c, h in enumerate(["成员 / 学号", "角色定位", "承担的核心模块与任务", "工时 / SP", "占比"]):
    style_cell(tbl.cell(0, c), h, size=11.5, bold=True, color=C_WHITE, bg=C_TEAL, align=PP_ALIGN.CENTER)

data = [
    ["冯柏森\n3124004242", "队长 / 前端交互\n与 AI 提取", "统筹冲刺计划、博客与 PPT；实现 Streamlit 三栏看板与样式（ui.py/task_board.py）；封装 4 家大模型适配与多模态提取（ai_clients.py/extraction.py）；维护墨刀互动原型", "42 h\n35 SP", "35.0%"],
    ["程飞扬\n3124004240", "架构设计\n与多源接入", "主导架构收敛与 SQLite 持久化（db.py/timeutils.py）；开发学习通/智慧树浏览器扩展（browser_extension/）及解析；实现安卓微信桥接（wechat_bridge.py）与指南", "40 h\n33 SP", "33.3%"],
    ["张高朗\n3124004262", "后端提醒 / 测试\n与仓库管理", "开发启动器与配置（run.py/config.py/启动.bat）；实现 APScheduler 提醒与改期重算（reminders.py）；编写 77 项 pytest 与无头浏览器冒烟脚本；维护 GitHub 与 Release", "38 h\n32 SP", "31.7%"],
]
for r_idx, row in enumerate(data, start=1):
    bg = C_WHITE if r_idx % 2 == 1 else RGBColor(0xF1, 0xF5, 0xF9)
    for c_idx, val in enumerate(row):
        align = PP_ALIGN.CENTER if c_idx in (0, 1, 3, 4) else PP_ALIGN.LEFT
        style_cell(tbl.cell(r_idx, c_idx), val, size=10.5, bold=(c_idx in (0, 4)), color=C_DARK, bg=bg, align=align)

milestones = [
    ("M1 · 11-23~11-25", "仓库重构与底座", "架构收敛决策、目录整理、SQLite 8 表与北京时间工具"),
    ("M2 · 11-26~11-29", "核心待办与提取", "待办月历看板、手动添加、4 家大模型适配与候选核对"),
    ("M3 · 11-30~12-03", "多源与提醒联调", "课程浏览器扩展、微信通知桥接、APScheduler 改期重算"),
    ("M4 · 12-04~12-06", "验收与 Alpha 交付", "77 项 pytest 全通过、无头 Edge 实测、文档与 v0.2.0 Release"),
]
for i, (dt, mt, desc) in enumerate(milestones):
    x = 0.65 + i * 3.06
    add_card(s, x, 4.92, 2.86, 1.85, f"{dt}\n{mt}", [desc], accent=[C_TEAL, C_BLUE, C_AMBER, C_TEAL][i])

# ================= SLIDE 4: BURNDOWN & PROGRESS =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "三、实际进度曲线与燃尽图", "11-26 至 11-27 经历架构切换短暂滞后，第 12 天完成全量测试追平并按期清零", 4)

s.shapes.add_picture("alpha-sprint/charts/burndown.png", Inches(0.55), Inches(1.42), width=Inches(6.05))
s.shapes.add_picture("alpha-sprint/charts/progress_curve.png", Inches(6.72), Inches(1.42), width=Inches(6.05))

add_card(
    s, 0.65, 5.05, 12.03, 1.75, "进度复盘要点",
    [
        "滞后原因（Day 4–5）：从早期 Flask + FastMCP 双服务切换到 Streamlit 本地多源架构，叠加浏览器扩展联调，进度短暂落后理想线约 9 SP。",
        "纠偏措施：通过每日晚间 15 分钟线上站会明确“核心闭环优先”，将学习复盘图表与只读看板改造延后至 Beta 阶段，集中人力打通导入、提醒与自动化测试。",
    ],
    C_TEAL,
)

# ================= SLIDE 5: PROBLEMS & SOLUTIONS =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "四、遇到的问题及解决方案", "直面架构演进、模型可靠性、时间边界与团队协作中的真实工程难题", 5)

probs = [
    ("问题 1：早期双服务架构迭代成本高", [
        "现象：Flask + FastMCP 双进程与手写前端难以快速支撑月历、多源核对与多模型配置。",
        "解决：收敛为 Streamlit + SQLite + 多模型 HTTP 适配层 + APScheduler，保留旧雏形于 prototype-design/早期版本/。",
    ], C_TEAL),
    ("问题 2：大模型提取存在时间误判与幻觉", [
        "现象：通知中常含“下周五”“本周三”等相对时间，直接写库易产生错误 DDL。",
        "解决：以原通知发布时间为基准推理，强制先入「人工核对区」确认后再写库，并保留无模型直接新建入口。",
    ], C_BLUE),
    ("问题 3：改期后提醒残留与重复通知入库", [
        "现象：作业延期后旧提醒未失效、完成后仍提醒；安卓微信通知可能重复投递。",
        "解决：改期自动重算提醒并作废旧记录，完成即取消提醒；微信桥接按标题订阅 + 内容去重 + 令牌鉴权（201/204/401）。",
    ], C_AMBER),
    ("问题 4：压缩包协作导致目录与文档混乱", [
        "现象：前期成员间传压缩包导致根目录无导航、设计图出现 figures/figures 重复嵌套。",
        "解决：重构为 app/、prototype-design/、alpha-sprint/ 三大目录，补齐根目录 README.md 与 .gitignore，清理冗余文件。",
    ], C_TEAL),
]
for (x, y), (t, bs, col) in zip([(0.65, 1.45), (6.80, 1.45), (0.65, 4.22), (6.80, 4.22)], probs):
    add_card(s, x, y, 5.88, 2.55, t, bs, accent=col)

# ================= SLIDE 6: ARCHITECTURE & DEPLOYMENT =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "五、系统实际架构与部署流程", "轻量化本地分层架构：无需云端服务器，单机 Python 3.12 即可一键启动全套能力", 6)

layers = [
    ("展示与交互层", "Streamlit 1.67+（待办月历看板 / 三通道导入核对 / 我的设置）+ Edge/Chrome 浏览器扩展（Manifest V3）", C_TEAL),
    ("业务与适配层", "extraction.py 多模态提取 · ai_clients.py 四家模型适配（Qwen/OpenAI/Claude/DeepSeek）· plugin_import.py · wechat.py", C_BLUE),
    ("后台与桥接层", "APScheduler 提醒进程（reminder_worker.py，改期重算/邮件可选）· 课程接收端口 8765 · 微信桥接 127.0.0.1:8503", C_AMBER),
    ("数据持久化层", "SQLite 单文件本地数据库（data/study.db，8 张核心表，外键与索引完整，时间统一按北京时间存储与展示）", C_DARK),
]
for i, (lt, ld, col) in enumerate(layers):
    add_card(s, 0.65, 1.45 + i * 1.35, 7.35, 1.18, lt, [ld], accent=col)

add_card(
    s, 8.28, 1.45, 4.40, 5.23, "本地部署与启动流程",
    [
        "1. 环境准备：安装 Python 3.12 并加入 PATH。",
        "2. 克隆仓库并创建虚拟环境：py -3.12 -m venv .venv。",
        "3. 安装依赖：pip install -r app/requirements.txt。",
        "4. 一键启动：双击 app/启动.bat 或执行 python app/run.py，自动拉起 8501 网页、8765 扩展接收与提醒进程。",
        "5. 扩展与微信（可选）：Edge 开发者模式加载 app/browser_extension/；另开终端运行 python app/wechat_bridge.py。",
        "6. 配置安全：API Key 仅保存在当前会话或本地 .env（已加入 .gitignore），不上传仓库。",
    ],
    C_TEAL,
)

# ================= SLIDE 7: LIVE UI DEMO SCREENSHOTS =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "六、核心功能实测展示（真实运行态截图）", "基于 Playwright + 本机无头 Edge 在独立临时数据库下真实运行抓取，页面 0 报错", 7)

shots = [
    ("alpha-sprint/evidence/01-todo-seeded.png", "待办与月历看板（未完成/临期/逾期 + 搜索筛选）", 0.55),
    ("alpha-sprint/evidence/02-import-manual.png", "多源导入页（课程平台 / 手动添加 / 微信通知）", 4.65),
    ("alpha-sprint/evidence/03-profile-models.png", "多模型配置页（4 家服务商切换与连接测试）", 8.75),
]
for img, cap, x in shots:
    fr = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(1.45), Inches(3.98), Inches(4.45))
    fr.adjustments[0] = 0.03
    fr.fill.solid()
    fr.fill.fore_color.rgb = C_WHITE
    fr.line.color.rgb = C_BORDER
    s.shapes.add_picture(img, Inches(x + 0.09), Inches(1.56), width=Inches(3.80))
    tb = s.shapes.add_textbox(Inches(x + 0.12), Inches(5.22), Inches(3.74), Inches(0.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.text = cap
    p.font.name = FONT
    p.font.size = Pt(11.5)
    p.font.bold = True
    p.font.color.rgb = C_DARK

add_card(
    s, 0.55, 6.08, 12.18, 0.80, "",
    [
        "实测交互核验：已完成“初始化种子数据 → 待办看板渲染 → 关键词搜索过滤（显示匹配项、隐藏非匹配项）→ 切换导入/我的/模型/提醒页”全链路自动化验证。"
    ],
    C_TEAL,
)

# ================= SLIDE 8: TESTING =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "七、测试工作安排、工具运用与测试评述", "单元测试 + 集成测试 + 离线原型验证 + 真实应用无头浏览器 E2E 四层质量防线", 8)

t_shape = s.shapes.add_table(9, 3, Inches(0.65), Inches(1.45), Inches(6.65), Inches(5.25))
tt = t_shape.table
tt.columns[0].width = Inches(2.55)
tt.columns[1].width = Inches(1.0)
tt.columns[2].width = Inches(3.10)
for c, h in enumerate(["测试模块 / 工具", "用例数", "覆盖核心场景与结果"]):
    style_cell(tt.cell(0, c), h, size=11.5, bold=True, color=C_WHITE, bg=C_TEAL, align=PP_ALIGN.CENTER)

t_rows = [
    ["test_ai_providers.py", "37", "Qwen/OpenAI/Claude/DeepSeek 适配（通过）"],
    ["test_extraction.py", "12", "通知文本/多模态候选提取与时间解析（通过）"],
    ["test_storage.py", "12", "SQLite 增删改查、课程与状态校验（通过）"],
    ["test_reminders.py", "5", "改期重算、完成取消、临期/逾期判定（通过）"],
    ["test_llm_profiles.py", "4", "模型预设、密钥会话保持与切换（通过）"],
    ["test_ui.py", "4", "界面核心辅助逻辑与看板筛选（通过）"],
    ["test_plugin_import.py / wechat", "3", "课程扩展入队、微信 201/204/401 去重（通过）"],
    ["Playwright + 无头 Edge", "2 套脚本", "互动原型 PASS；真实应用 4 页实测 0 报错"],
]
for r_idx, row in enumerate(t_rows, start=1):
    bg = C_WHITE if r_idx % 2 == 1 else RGBColor(0xF1, 0xF5, 0xF9)
    for c_idx, val in enumerate(row):
        align = PP_ALIGN.CENTER if c_idx == 1 else PP_ALIGN.LEFT
        style_cell(tt.cell(r_idx, c_idx), val, size=10.5, bold=(c_idx == 1), color=C_DARK, bg=bg, align=align)

add_card(
    s, 7.58, 1.45, 5.10, 2.45, "测试工具选型与隔离策略",
    [
        "pytest 9.2.0：6.11 秒跑完 77 项测试，全部通过（0 failed）。",
        "Playwright + 本机 Edge：无界面端到端验证真实渲染与搜索交互。",
        "零副作用隔离：使用 TemporaryDirectory 临时库、独立端口，清空全部外部 API Key 与 SMTP 开关，确保可复现。",
    ],
    C_BLUE,
)

add_card(
    s, 7.58, 4.10, 5.10, 2.60, "项目测试评述与局限",
    [
        "已充分保障：核心数据库持久化、四家模型请求构造、改期重算提醒、微信幂等去重与页面基础交互质量可靠。",
        "诚实列出局限：真实学习通/智慧树新版 DOM、安卓真机通知栏转发与线上收费模型实盘接口尚未做真机长测，已列为 Beta 专项验收项。",
    ],
    C_AMBER,
)

# ================= SLIDE 9: REFLECTIONS & WORKLOAD =================
s = prs.slides.add_slide(blank)
set_bg(s)
add_header(s, "八、成员过程体会与工作量复盘", "三人分工互补、高频同步，在真实工程约束下完成从设计到可用产品的跨越", 9)

s.shapes.add_picture("alpha-sprint/charts/workload.png", Inches(0.55), Inches(1.48), width=Inches(5.65))

add_card(
    s, 0.65, 4.95, 5.45, 1.80, "团队协作改进成效",
    [
        "每日晚间 15 分钟线上站会同步阻塞，架构决策当日拍板。",
        "告别压缩包互传，统一 GitHub 仓库结构与自动化回归验证。",
    ],
    C_TEAL,
)

add_card(
    s, 6.42, 1.45, 6.26, 1.65, "冯柏森（35.0% · 队长 / 前端与 AI）",
    [
        "“范围收敛比贪大求全更重要。收敛到 Streamlit + 多模型统一适配并强化人工核对后，开发节奏明显提速，单元测试也让迭代更有底气。”"
    ],
    C_TEAL,
)

add_card(
    s, 6.42, 3.28, 6.26, 1.65, "程飞扬（33.3% · 架构与多源接入）",
    [
        "“设计文档里的一句话，落地代码时都是无数边界条件：北京时间跨月、微信重复推送幂等去重、扩展本机端口安全校验，解耦后维护清晰得多。”"
    ],
    C_BLUE,
)

add_card(
    s, 6.42, 5.11, 6.26, 1.65, "张高朗（31.7% · 后端提醒与测试）",
    [
        "“把仓库彻底理顺并配上 77 项 pytest 和无头浏览器冒烟脚本后，每次改动几秒就能验证回归，尤其是改期重算提醒逻辑终于能放心演示。”"
    ],
    C_AMBER,
)

# ================= SLIDE 10: SUMMARY & BETA ROADMAP =================
s = prs.slides.add_slide(blank)
set_bg(s, C_DARK)
bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.10))
bar.fill.solid()
bar.fill.fore_color.rgb = C_TEAL
bar.line.fill.background()

tb = s.shapes.add_textbox(Inches(0.85), Inches(0.65), Inches(11.6), Inches(1.0))
p = tb.text_frame.paragraphs[0]
p.text = "九、Alpha 总结与 Beta 阶段展望"
p.font.name = FONT
p.font.size = Pt(32)
p.font.bold = True
p.font.color.rgb = C_WHITE

add_card(
    s, 0.85, 1.85, 5.65, 3.65, "Alpha 阶段核心交付",
    [
        "完整可运行本地应用（app/，一键启动，77 项测试全通过）",
        "真实运行态无头浏览器端到端冒烟验证（0 报错）",
        "规范化 GitHub 仓库 + v0.2.0 Release + 根目录 README",
        "冲刺计划、冲刺总结博客、3 分钟 Vlog 与本答辩 PPT",
    ],
    C_TEAL,
    fill_color=C_WHITE,
)

add_card(
    s, 6.83, 1.85, 5.65, 3.65, "Beta 阶段重点演进计划",
    [
        "接入「学习复盘」月度完成率、类型占比与近 6 个月趋势图表",
        "结合同学试用反馈，统一待办看板与导入页编辑交互口径",
        "开展学习通/智慧树真实课程页与安卓真机微信通知实盘联调",
        "探索轻量云同步与多端数据备份能力",
    ],
    C_BLUE,
    fill_color=C_WHITE,
)

thx = s.shapes.add_textbox(Inches(0.85), Inches(5.85), Inches(11.6), Inches(1.1))
tp = thx.text_frame.paragraphs[0]
tp.alignment = PP_ALIGN.CENTER
tp.text = "感谢各位老师与同学聆听 · 欢迎批评指正！"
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

out_path = Path("alpha-sprint/智伴科创-Alpha阶段答辩.pptx")
prs.save(out_path)
print("Saved PPTX:", out_path, out_path.stat().st_size, "bytes")
