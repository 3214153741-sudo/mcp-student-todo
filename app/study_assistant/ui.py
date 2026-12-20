from dataclasses import replace
from datetime import datetime, time, timedelta
import json
import sqlite3

import altair as alt
import pandas as pd
import streamlit as st

from .analytics import (
    available_months, course_progress, export_backup_json, export_tasks_csv,
    export_tasks_ics, monthly_completion, monthly_kind_breakdown, six_month_trend,
)
from .config import PROVIDERS, get_settings
from .db import (
    KINDS, delete_course, delete_task, import_items, init_db, list_courses,
    list_tasks, save_course, save_task,
)
from .extraction import ExtractionError, extract_with_ai, prepare_attachment, source_content_hash, source_fingerprint
from .llm_profiles import init_profiles, resolve_settings
from .llm_ui import model_config_page
from .page_parser import parse_page
from .plugin_import import list_pending, remove_pending
from .reminders import list_notifications, mark_all_read, prepare_due_notifications
from .styles import CSS
from .task_board import render_calendar, urgency
from .timeutils import LOCAL_TZ, display_deadline, local_now, parse_deadline
from .wechat_ui import wechat_inbox


def navigate(page):
    st.session_state.page = page


def sidebar():
    with st.sidebar:
        st.markdown("## 学业管家")
        st.caption("课程任务，一处收好")
        for label, icon in (("待办", "checklist"), ("导入", "add"), ("复盘", "analytics"), ("我的", "settings")):
            st.button(label, key=f"nav_{label}", icon=f":material/{icon}:",
                      type="primary" if st.session_state.get("page", "待办") == label else "secondary",
                      use_container_width=True, on_click=navigate, args=(label,))
    return st.session_state.get("page", "待办")


def _flash():
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))


@st.fragment(run_every="30s")
def reminder_banner(path):
    prepare_due_notifications(path)
    notes = list_notifications(path)
    if notes:
        with st.expander(f"{len(notes)} 条任务需要留意", expanded=True):
            for note in notes[:5]:
                st.write(f"**{note['title']}** · {display_deadline(note['due_at'])}")
            if st.button("全部标为已读"):
                mark_all_read(path)
                st.rerun(scope="fragment")


def deadline_inputs(task=None, prefix="task", known=None):
    task = task or {}
    parsed = parse_deadline(task.get("due_at"))
    if known is None:
        known = st.checkbox("有明确截止时间", key=f"{prefix}_has_due")
    if not known:
        return None
    date_col, time_col = st.columns([1.3, 1])
    date = date_col.date_input("截止日期", value=parsed.date() if parsed else local_now().date(),
                               key=f"{prefix}_date")
    clock = time_col.time_input("具体时间", value=parsed.time().replace(tzinfo=None) if parsed else time(23, 59),
                                step=60, key=f"{prefix}_time")
    return datetime.combine(date, clock, tzinfo=LOCAL_TZ).strftime("%Y-%m-%d %H:%M")


def task_form(path, task_id=None):
    task = next((item for item in list_tasks(path) if item["id"] == task_id), {}) if task_id else {}
    known_due = st.checkbox("有明确截止时间", key=f"edit_{task_id or 'new'}_has_due",
                            value=bool(task.get("due_at")))
    with st.form(f"task_{task_id or 'new'}"):
        title = st.text_input("任务名称 *", value=task.get("title", ""), max_chars=200)
        left, right = st.columns(2)
        courses = [course["name"] for course in list_courses(path)]
        current_course = task.get("course", "")
        course_options = [""] + list(dict.fromkeys([current_course] + courses))
        course = left.selectbox("所属课程", course_options, index=course_options.index(current_course),
                                format_func=lambda value: value or "未分类")
        kind = right.selectbox("类型", KINDS, index=KINDS.index(task.get("kind", "其他")))
        due_at = deadline_inputs(task, f"edit_{task_id or 'new'}", known_due)
        notes = st.text_area("说明", value=task.get("notes", ""), max_chars=4000)
        s_col, r_col = st.columns(2)
        status = s_col.selectbox("状态", ("待办", "进行中", "已完成"), index=("待办", "进行中", "已完成").index(task.get("status", "待办")))
        reminder_minutes = r_col.number_input(
            "提前提醒（分钟）", min_value=0, max_value=43200,
            value=int(task.get("reminder_minutes", 60)), step=15,
            help="0 表示到截止时间时提醒；改期或修改提前量会自动重算提醒。",
        )
        if st.form_submit_button("保存任务", type="primary", use_container_width=True):
            try:
                save_task(path, dict(title=title, course=course, kind=kind, status=status, due_at=due_at,
                                     notes=notes, source_quote=task.get("source_quote", ""),
                                     needs_review=False, reminder_minutes=int(reminder_minutes)), task_id)
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.session_state.pop("edit_task", None)
                if task_id is None:
                    st.session_state.show_new_task = False
                st.session_state.flash = "任务已保存。"
                st.rerun()
    if task_id is not None:
        with st.form(f"delete_task_{task_id}"):
            confirm = st.checkbox("确认删除此任务及其关联提醒记录")
            if st.form_submit_button("删除任务"):
                if not confirm:
                    st.warning("请先勾选删除确认。")
                else:
                    delete_task(path, task_id)
                    st.session_state.pop("edit_task", None)
                    st.session_state.flash = "任务已删除。"
                    st.rerun()


def tasks_page(path):
    title_col, add_col = st.columns([5, 1])
    title_col.title("待办")
    if add_col.button("＋ 新建任务", type="primary", use_container_width=True):
        st.session_state.show_new_task = not st.session_state.get("show_new_task", False)
    if st.session_state.get("show_new_task"):
        task_form(path)
    reminder_banner(path)
    tasks = list_tasks(path)
    pending = [task for task in tasks if task["status"] != "已完成"]
    now = local_now()
    overdue = sum(bool(task["due_at"] and parse_deadline(task["due_at"]) < now) for task in pending)
    soon = sum(bool(task["due_at"] and timedelta(0) <= parse_deadline(task["due_at"]) - now <= timedelta(days=3)) for task in pending)
    a, b, c = st.columns(3)
    a.metric("未完成", len(pending))
    b.metric("临期", soon)
    c.metric("已逾期", overdue)
    query, c_col, k_col, s_col = st.columns([2.2, 1, 0.9, 1.1])
    search = query.text_input("搜索任务或课程", placeholder="搜索")
    courses = list_courses(path)
    course_map = {course["name"]: course["id"] for course in courses}
    course_filter = c_col.selectbox("课程", ["全部课程", *course_map])
    kind_filter = k_col.selectbox("类型", ["全部", *KINDS])
    status_filter = s_col.selectbox(
        "筛选",
        ["全部状态", "仅未完成", "已逾期", "临期", "未定日期", "待核对", "已完成"],
    )
    cal_only_pending = st.checkbox("月历仅显示未完成任务", value=True, key="cal_only_pending")
    calendar_tasks = pending if cal_only_pending else tasks
    render_calendar(calendar_tasks, now)
    selected_date = st.session_state.get("selected_date")
    if selected_date:
        selected = datetime.strptime(selected_date, "%Y-%m-%d").date()
        st.caption(f"{selected.month} 月 {selected.day} 日 · 再次点击日期可取消筛选")
    rows = list_tasks(path, query=search, course_id=course_map.get(course_filter), kind=kind_filter)
    if status_filter == "仅未完成":
        rows = [t for t in rows if t["status"] != "已完成"]
    elif status_filter == "已完成":
        rows = [t for t in rows if t["status"] == "已完成"]
    elif status_filter == "待核对":
        rows = [t for t in rows if t["needs_review"]]
    elif status_filter in {"已逾期", "临期"}:
        rows = [t for t in rows if t["status"] != "已完成" and urgency(parse_deadline(t["due_at"]), now)[0] == status_filter]
    elif status_filter == "未定日期":
        rows = [t for t in rows if t["due_at"] is None]
    if selected_date:
        rows = [task for task in rows if task["due_at"] and parse_deadline(task["due_at"]).date().isoformat() == selected_date]
    st.caption(f"共 {len(rows)} 项任务")
    if not rows:
        st.info("没有符合条件的任务。")
    for task in rows:
        due = parse_deadline(task["due_at"])
        if task["status"] == "已完成":
            label, color = "已完成", "gray"
        else:
            label, color = urgency(due, now)
        with st.container(border=True):
            title_col, meta_col, action_col = st.columns([4, 2, 1.2])
            title_col.markdown(f"**{task['title']}**")
            meta_bits = [bit for bit in [task["course"] or "未分类", task["kind"], task["status"]] if bit]
            title_col.caption(" · ".join(meta_bits))
            meta_col.markdown(f":{color}[{label}]  \n{display_deadline(task['due_at']) or '时间待定'}")
            if action_col.button("编辑", key=f"edit_{task['id']}", use_container_width=True):
                st.session_state.edit_task = task["id"]
            if task["status"] != "已完成":
                if action_col.button("完成", key=f"done_{task['id']}", use_container_width=True):
                    save_task(path, dict(task, status="已完成"), task["id"])
                    st.session_state.flash = f"已完成：{task['title']}（关联提醒已取消）"
                    st.rerun()
            else:
                if action_col.button("重开", key=f"reopen_{task['id']}", use_container_width=True):
                    save_task(path, dict(task, status="待办"), task["id"])
                    st.session_state.flash = f"已重新打开：{task['title']}"
                    st.rerun()
            if task["needs_review"]:
                st.caption("部分信息需要核对")
            if task["notes"]:
                st.caption(task["notes"])
            with st.expander(f"来源与提醒详情 · #{task['id']}"):
                st.caption(
                    f"来源：{task['source_type']} · {task['source_label']} · "
                    f"提前提醒 {task['reminder_minutes']} 分钟 · 提醒版本 v{task['reminder_revision']}"
                )
                if task.get("source_reference_at"):
                    st.caption(f"原通知发布时间：{display_deadline(task['source_reference_at'])}")
                if task.get("source_quote"):
                    st.text(task["source_quote"])
    if st.session_state.get("edit_task"):
        st.subheader("编辑任务")
        task_form(path, st.session_state.edit_task)
        if st.button("取消编辑"):
            st.session_state.pop("edit_task", None)
            st.rerun()


def _source(platform, label, text, reference_at=None):
    reference_at = reference_at or local_now()
    return {"fingerprint": source_fingerprint(platform, text, None, reference_at),
            "content_hash": source_content_hash(platform, text, None), "source_type": platform,
            "label": label[:200], "text": text[:30000], "reference_at": reference_at.isoformat(timespec="seconds")}


def _preview(path):
    preview = st.session_state.get("import_preview")
    if not preview:
        return
    result, source = preview["result"], preview["source"]
    st.subheader("核对并保存")
    st.caption(f"{source['source_type']} · {source['label']} · 勾选需要的内容，确认后才会保存。")
    for warning in result["warnings"]:
        st.warning(warning)
    if not result["tasks"] and not result["courses"]:
        st.info("没有找到明确的任务。")
        if st.button("关闭"):
            st.session_state.pop("import_preview", None)
            st.rerun()
        return
    generation = preview["generation"]
    for index, task in enumerate(result["tasks"]):
        st.session_state.setdefault(f"preview_{generation}_{index}_has_due", bool(task.get("due_at")))
        st.checkbox(f"任务 {index + 1} 有明确截止时间", key=f"preview_{generation}_{index}_has_due")
    with st.form(f"confirm_{generation}"):
        task_rows, course_rows = [], []
        if result["tasks"]:
            for index, task in enumerate(result["tasks"]):
                with st.container(border=True):
                    selected = st.checkbox("保存", value=task.get("selected", True), key=f"select_{generation}_{index}")
                    title = st.text_input("任务名称", value=task["title"], key=f"title_{generation}_{index}", max_chars=200)
                    a, b = st.columns(2)
                    course = a.text_input("课程", value=task.get("course", ""), key=f"course_{generation}_{index}")
                    kind = b.selectbox("类型", KINDS, index=KINDS.index(task.get("kind", "其他")), key=f"kind_{generation}_{index}")
                    due = deadline_inputs(task, f"preview_{generation}_{index}",
                                          st.session_state[f"preview_{generation}_{index}_has_due"])
                    notes = st.text_area("说明", value=task.get("notes", ""), key=f"notes_{generation}_{index}")
                    task_rows.append(dict(task, selected=selected, title=title, course=course, kind=kind,
                                          due_at=due, notes=notes, reminder_minutes=60))
        if result["courses"]:
            for index, course in enumerate(result["courses"]):
                with st.expander(course["name"]):
                    selected = st.checkbox("保存课程信息", value=True, key=f"course_select_{generation}_{index}")
                    course_rows.append({**{key: _clean(value) for key, value in course.items() if key != "selected"}, "selected": selected})
        if st.form_submit_button("保存选中内容", type="primary", use_container_width=True):
            tasks = [task for task in task_rows if task.pop("selected")]
            courses = [course for course in course_rows if course.pop("selected")]
            try:
                added, duplicate = import_items(path, tasks, courses, source)
            except (ValueError, sqlite3.IntegrityError) as exc:
                st.error(str(exc))
            else:
                if preview.get("pending_id"):
                    remove_pending(path, preview["pending_id"])
                st.session_state.pop("import_preview", None)
                st.session_state.flash = f"已保存 {added} 项新任务，跳过 {duplicate} 项重复任务。"
                st.rerun()


def plugin_import(settings):
    st.markdown("### 从课程平台导入")
    st.caption("在学习通或智慧树的作业、考试、通知页面点击浏览器插件。只有点击后才读取当前页。")
    pending = list_pending(settings.db_path)
    if not pending:
        st.info("暂无待核对的页面。安装插件后，在课程页面点击“提取本页任务”。")
        with st.expander("插件安装（Edge / Chrome）"):
            st.markdown("1. 打开 `edge://extensions`，开启“开发人员模式”。\n2. 点击“加载解压缩的扩展”，选择项目中的 `browser_extension` 文件夹。\n3. 启动学业管家，在课程页面点击插件。")
        return
    for batch in pending:
        with st.container(border=True):
            st.write(f"**{batch['platform']} · {batch['title']}**")
            st.caption(f"已读取 {len(batch.get('elements', []))} 个相关元素")
            a, b = st.columns([3, 1])
            if a.button("AI 整理为任务", key=f"ai_{batch['id']}", type="primary",
                        help="直接分析作业、考试和通知相关元素；忽略视频播放器等无关控件"):
                try:
                    if not settings.ai_ready:
                        raise ExtractionError("请先在“我的”中配置模型。")
                    elements = batch.get("elements", [])
                    material = "以下是浏览器插件读取到的相关 DOM 元素（kind/text/link/id），不是任务结论。请忽略视频播放器、倍速、清晰度等控件，按元素字段提取真实作业、考试和通知任务。\n" + json.dumps(elements, ensure_ascii=False)
                    with st.spinner("正在整理页面元素……"):
                        result = extract_with_ai(settings, text=material, attachment=None,
                            source_type=batch["platform"], reference_at=local_now())
                    st.session_state.import_preview = {"generation": batch["id"], "result": result,
                        "source": _source(batch["platform"], batch["title"], material), "pending_id": batch["id"]}
                except ExtractionError as exc:
                    st.error(str(exc))
            with a.expander("本地解析（备用）"):
                st.caption("不调用 AI，仅识别规则明确的标题与时间。")
                if st.button("使用本地解析", key=f"local_{batch['id']}"):
                    result = parse_page(batch["text"], batch["title"])
                    st.session_state.import_preview = {"generation": batch["id"], "result": result,
                        "source": _source(batch["platform"], batch["title"], batch["text"]), "pending_id": batch["id"]}
            if b.button("移除", key=f"discard_{batch['id']}"): 
                remove_pending(settings.db_path, batch["id"])
                st.rerun()


def manual_import(settings):
    st.markdown("### 手动添加")
    st.caption("粘贴通知，或上传截图、图片、录音、文档。无需选择资料类型。")
    text = st.text_area("通知文字", height=140, placeholder="例如：下周三 18:00 前提交第三章习题")
    attachment = st.file_uploader("图片、录音或文件", type=["png", "jpg", "jpeg", "webp", "mp3", "wav", "m4a", "mp4"],
                                  accept_multiple_files=False)
    if st.button("提取任务", type="primary"):
        try:
            if not text.strip() and attachment is None:
                raise ExtractionError("请粘贴通知文字，或上传图片、录音、文件。")
            if not settings.ai_ready:
                raise ExtractionError("请先在“我的”中配置模型。也可在待办页直接新建任务。")
            with st.spinner("正在提取……"):
                result = extract_with_ai(settings, text=text,
                    attachment=prepare_attachment(attachment.name, attachment.getvalue()) if attachment else None,
                    source_type="个人备忘", reference_at=local_now())
            st.session_state.import_preview = {"generation": int(local_now().timestamp()), "result": result,
                "source": _source("个人备忘", attachment.name if attachment else "手动输入", text)}
        except ExtractionError as exc:
            st.error(str(exc))
    with st.expander("不提取，直接新建任务"):
        task_form(settings.db_path)


def import_page(settings):
    st.title("导入")
    platform_tab, manual_tab, wechat_tab = st.tabs(["课程平台", "手动添加", "微信通知"])
    with platform_tab:
        plugin_import(settings)
    with manual_tab:
        manual_import(settings)
    with wechat_tab:
        wechat_inbox(settings.db_path)
        row = st.session_state.get("wx_draft")
        if row:
            st.caption(f"来自 {row['chat']} · {display_deadline(row['posted_at'])}")
            body = st.text_area("核对后发送的通知正文", value=row["body"], key=f"wx_body_{row['event_key']}", max_chars=12000)
            if st.button(f"发送至 {settings.provider_label} 并提取", key="wx_extract"):
                st.session_state.pop("import_preview", None)
                try:
                    if not settings.ai_ready:
                        raise ExtractionError("请先在「我的 → 模型」中配置模型。")
                    stamp = datetime.fromisoformat(row["posted_at"]).astimezone(LOCAL_TZ)
                    result = extract_with_ai(settings, text=body, attachment=None, source_type="微信通知", reference_at=stamp)
                    source = _source("微信通知",row["chat"],body,stamp)
                    source["fingerprint"] = source["content_hash"] = row["event_key"]
                    st.session_state.import_preview = {"generation": "wx_" + row["event_key"], "result": result, "source": source}
                except (ValueError, ExtractionError) as exc:
                    st.error(str(exc))
            if st.button("关闭本次微信草稿"):
                st.session_state.pop("wx_draft", None)
                st.session_state.pop("import_preview", None)
                st.rerun()
    _preview(settings.db_path)


def courses_page(path):
    st.subheader("课程")
    courses = list_courses(path)
    for course in courses:
        with st.expander(f"{course['name']} · {course['done_count']}/{course['task_count']} 已完成"):
            with st.form(f"course_{course['id']}"):
                name = st.text_input("课程名称", value=course["name"], max_chars=100)
                assessment = st.text_area("评分规则", value=course["assessment"])
                scope = st.text_area("考试范围", value=course["exam_scope"])
                notes = st.text_area("备注", value=course["notes"])
                if st.form_submit_button("保存课程"):
                    try:
                        save_course(path, dict(name=name, assessment=assessment, exam_scope=scope, notes=notes), course["id"])
                        st.session_state.flash = "课程信息已更新。"
                        st.rerun()
                    except (ValueError, sqlite3.IntegrityError) as exc:
                        st.error(str(exc))
            if st.button("删除课程", key=f"delete_course_{course['id']}"):
                delete_course(path, course["id"])
                st.session_state.flash = "课程已删除，关联任务保留为未分类。"
                st.rerun()
    with st.expander("新建课程"):
        with st.form("new_course"):
            name = st.text_input("课程名称", max_chars=100)
            assessment = st.text_area("评分规则")
            scope = st.text_area("考试范围")
            notes = st.text_area("备注")
            if st.form_submit_button("创建课程"):
                try:
                    save_course(path, dict(name=name, assessment=assessment, exam_scope=scope, notes=notes))
                    st.session_state.flash = "课程已创建。"
                    st.rerun()
                except (ValueError, sqlite3.IntegrityError) as exc:
                    st.error(str(exc))


def analytics_page(path):
    st.title("学习复盘")
    st.caption("基于北京时间统计月度完成率、任务类型占比与近 6 个月趋势，支持一键导出备份与日历订阅文件。")
    now = local_now()
    months = available_months(path, now)
    selected_month = st.selectbox("统计月份", months, index=0, key="review_month")
    stats = monthly_completion(path, selected_month, now)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("本月任务数", stats["total"])
    k2.metric("本月已完成", stats["completed"])
    pct_text = f"{stats['completion_pct']:.1f}%" if stats["completion_pct"] is not None else "暂无数据"
    k3.metric("月度完成率", pct_text)
    k4.metric("本月逾期未完", stats["overdue"])
    if stats["undated_pending"]:
        st.caption(f"另有 {stats['undated_pending']} 项未设定截止时间的待办任务未计入月度分母。")

    left, right = st.columns([1.35, 1])
    with left:
        st.subheader("近 6 个月任务趋势")
        trend_rows = six_month_trend(path, selected_month)
        trend_df = pd.DataFrame([
            {"月份": row["month"], "指标": "总任务", "数量": row["total"]}
            for row in trend_rows
        ] + [
            {"月份": row["month"], "指标": "已完成", "数量": row["completed"]}
            for row in trend_rows
        ])
        trend_chart = (
            alt.Chart(trend_df)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("月份:N", title=None, axis=alt.Axis(labelAngle=0)),
                xOffset="指标:N",
                y=alt.Y("数量:Q", title="任务数", axis=alt.Axis(tickMinStep=1)),
                color=alt.Color("指标:N", scale=alt.Scale(domain=["总任务", "已完成"], range=["#cbd5e1", "#355e4b"])),
                tooltip=["月份", "指标", "数量"],
            )
            .properties(height=270)
        )
        st.altair_chart(trend_chart, width="stretch")
    with right:
        st.subheader("本月类型占比")
        kinds = monthly_kind_breakdown(path, selected_month)
        if not kinds:
            st.info("所选月份暂无带截止时间的任务。")
        else:
            kind_df = pd.DataFrame(kinds).rename(columns={"kind": "类型", "count": "数量", "pct": "占比(%)"})
            kind_chart = (
                alt.Chart(kind_df)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, color="#355e4b")
                .encode(
                    x=alt.X("占比(%):Q", title="占比 (%)", scale=alt.Scale(domain=[0, 100])),
                    y=alt.Y("类型:N", sort="-x", title=None),
                    tooltip=["类型", "数量", "占比(%)"],
                )
                .properties(height=270)
            )
            st.altair_chart(kind_chart, width="stretch")

    st.subheader("各课程完成进度")
    progress_rows = course_progress(path, now)
    if not progress_rows:
        st.info("暂无课程任务数据，添加任务后自动生成。")
    else:
        df_course = pd.DataFrame([
            {
                "课程": r["course"],
                "总任务": r["total"],
                "已完成": r["completed"],
                "逾期": r["overdue"],
                "完成率": f"{r['completion_pct']:.1f}%" if r["completion_pct"] is not None else "暂无数据",
            }
            for r in progress_rows
        ])
        st.dataframe(df_course, hide_index=True, width="stretch")

    st.subheader("数据导出与备份")
    st.caption("导出文件仅包含课程与任务数据，不包含任何 API Key、令牌或邮件密码。")
    all_tasks = list_tasks(path)
    c1, c2, c3 = st.columns(3)
    c1.download_button(
        "导出 CSV 清单", data=export_tasks_csv(all_tasks),
        file_name=f"study-tasks-{selected_month}.csv", mime="text/csv", use_container_width=True,
    )
    c2.download_button(
        "导出 ICS 日历", data=export_tasks_ics(all_tasks, now),
        file_name=f"study-ddl-{selected_month}.ics", mime="text/calendar", use_container_width=True,
    )
    c3.download_button(
        "导出 JSON 备份", data=export_backup_json(path),
        file_name=f"study-backup-{selected_month}.json", mime="application/json", use_container_width=True,
    )


def reminders_page(settings):
    st.subheader("提醒")
    st.write("打开待办页即可查看逾期和临期任务；后台进程每 30 秒扫描一次到期提醒。")
    status_file = settings.data_dir / "worker-status.json"
    worker_info = None
    if status_file.exists():
        try:
            worker_info = json.loads(status_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            worker_info = None
    c1, c2, c3 = st.columns(3)
    if worker_info:
        c1.metric("后台扫描状态", "运行记录正常")
        c2.metric("最近扫描", display_deadline(worker_info.get("at")) or "未知")
        c3.metric("邮件提醒", "已启用" if worker_info.get("email_enabled") else "未启用")
    else:
        c1.metric("后台扫描状态", "未检测到心跳")
        c2.metric("最近扫描", "—")
        c3.metric("邮件提醒", "已启用" if settings.email_ready else "未启用")
    st.caption("邮件提醒为可选项，可在 `.env` 中配置 SMTP；不配置不影响界面内横幅和待办页提醒。")
    prepare_due_notifications(settings.db_path)
    history = list_notifications(settings.db_path, unread_only=False)
    unread = [item for item in history if not item.get("read_at")]
    st.markdown(f"**提醒记录**（共 {len(history)} 条，未读 {len(unread)} 条）")
    if unread and st.button("全部标为已读", key="rem_page_read_all"):
        mark_all_read(settings.db_path)
        st.session_state.flash = "已将全部提醒标记为已读。"
        st.rerun()
    if not history:
        st.info("暂无已触发的提醒记录。任务进入提前提醒窗口后会自动出现在这里。")
    else:
        df = pd.DataFrame([
            {
                "任务": item["title"],
                "课程": item.get("course") or "未分类",
                "截止时间": display_deadline(item.get("due_at")) or "时间待定",
                "状态": "未读" if not item.get("read_at") else "已读",
                "邮件状态": item.get("email_status", "pending"),
                "触发时间": display_deadline(item.get("created_at")) or "—",
                "重试次数": item.get("attempts", 0),
            }
            for item in history
        ])
        st.dataframe(df, hide_index=True, width="stretch")


def _clean(value):
    return "" if value is None or pd.isna(value) else str(value).strip()


def main():
    st.set_page_config(page_title="学业管家", page_icon=":material/checklist:", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    try:
        init_db(get_settings().db_path)
        init_profiles(get_settings().db_path)
        provider = st.session_state.get("ai_provider")
        settings = resolve_settings(provider)
        session_key = st.session_state.get("session_keys", {}).get(settings.provider, "")
        if session_key:
            settings = replace(settings, api_key=session_key)
    except ValueError as exc:
        st.error(str(exc))
        return
    page = sidebar()
    _flash()
    if page == "待办":
        tasks_page(settings.db_path)
    elif page == "导入":
        import_page(settings)
    elif page == "复盘":
        analytics_page(settings.db_path)
    else:
        st.title("我的")
        section = st.radio("设置", ["课程", "模型", "提醒"], horizontal=True, label_visibility="collapsed")
        if section == "课程":
            courses_page(settings.db_path)
        elif section == "模型":
            model_config_page(settings)
        else:
            reminders_page(settings)
