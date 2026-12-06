# 智伴科创 · 学业管家（Alpha 阶段）

> 面向同时跟进多门课程的高校学生，提供**多源学业通知汇聚、大模型结构化提取、人工核对入库、月历待办看板与截止提醒**的一体化本地桌面 Web 工具。

## 仓库目录导航

| 目录 / 文件 | 说明 |
|---|---|
| `app/` | 当前可运行主程序（Streamlit Web 界面 + SQLite 持久化 + 多模型 HTTP 适配层 + APScheduler 提醒进程 + 浏览器扩展 + 安卓微信通知桥接 + 77 项自动化测试） |
| `alpha-sprint/` | Alpha 阶段（2026-11-23 至 2026-12-06）冲刺交付物：冲刺计划、冲刺总结博客、答辩 PPT、图表与无头浏览器实测截图 |
| `prototype-design/` | 原型与概要设计归档：墨刀互动版 HTML、系统/数据库设计说明书（PDF/HTML）、全套 UML/ER/架构图、SQL 建表与统计脚本，以及早期 Flask+MCP 雏形 |

## 核心功能

- **待办与月历看板**：展示未完成 / 临期 / 已逾期统计、任务搜索与类型筛选、按月日历视图，支持新建、改期、标记完成及删除。
- **多源导入与人工核对**：
  - **课程平台插件**（Edge / Chrome 扩展 `app/browser_extension/`）：在学习通、智慧树等已登录页面按需抓取当前页元素，经本机 `8765` 端口进入待核对队列。
  - **手动添加**：支持粘贴文本或上传截图、录音、文档，由大模型提取候选任务并经人工修改确认后再入库，亦支持不调用模型直接新建。
  - **微信通知桥接**（`app/wechat_bridge.py`）：接收安卓端转发的指定群/私聊通知（`127.0.0.1:8503`），按标题订阅过滤与去重后进入收件箱。
- **多模型适配**：内置 Qwen（通义千问）、OpenAI / GPT、Claude、DeepSeek 适配与模型列表拉取、连接测试能力，会话内安全保留 API Key。
- **截止提醒**：后台提醒进程基于 APScheduler 按北京时间扫描临期/逾期任务，改期后自动重算提醒、完成后自动取消提醒，支持可选 SMTP 邮件推送。

## 快速启动（Windows / Python 3.12）

```powershell
cd app
py -3.12 -m venv ..\.venv
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\.venv\Scripts\python.exe run.py
```

启动后浏览器访问 `http://127.0.0.1:8501`。如需联调微信通知桥接，在另一终端运行：

```powershell
..\.venv\Scripts\python.exe wechat_bridge.py
```

详细操作与交接说明参见 [prototype-design/团队交接.md](prototype-design/团队交接.md) 与 [app/微信同步指南.md](app/微信同步指南.md)。

## 自动化测试与验证

```powershell
# 单元测试与集成测试（77 项）
.venv\Scripts\python.exe -m pytest app/tests -v

# 离线互动原型无头浏览器验证
.venv\Scripts\python.exe prototype-design\交互原型\维护\验证互动版.py

# 真实 Streamlit 应用无头浏览器冒烟验证
.venv\Scripts\python.exe alpha-sprint\tools\smoke_ui.py
```

## Alpha 阶段交付物

- 冲刺计划：[alpha-sprint/智伴科创-Alpha冲刺计划.md](alpha-sprint/智伴科创-Alpha冲刺计划.md)
- 冲刺总结：[alpha-sprint/智伴科创-冲刺总结.md](alpha-sprint/智伴科创-冲刺总结.md)
- 答辩 PPT：[alpha-sprint/智伴科创-Alpha阶段答辩.pptx](alpha-sprint/智伴科创-Alpha阶段答辩.pptx)

## 团队成员

- **团队名称**：智伴科创
- **成员**：冯柏森（3124004242）、程飞扬（3124004240）、张高朗（3124004262）
