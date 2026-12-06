import calendar
from collections import defaultdict
from datetime import timedelta

import streamlit as st

from .timeutils import parse_deadline


def urgency(due, now):
    if due is None:
        return "时间待定", "gray"
    remaining = due - now
    if remaining < timedelta(0):
        return "已逾期", "red"
    if remaining <= timedelta(days=3):
        return "临期", "orange"
    return "", "green"


def render_calendar(tasks, now):
    today = now.date()
    current = st.session_state.get("ddl_month", today.replace(day=1))
    prev, reset, nxt = st.columns(3)
    if prev.button("上一月", key="ddl_prev", use_container_width=True):
        current = (current - timedelta(days=1)).replace(day=1)
    if reset.button("本月", key="ddl_today", use_container_width=True):
        current = today.replace(day=1)
    if nxt.button("下一月", key="ddl_next", use_container_width=True):
        current = (current + timedelta(days=32)).replace(day=1)
    st.session_state.ddl_month = current
    st.caption(f"{current.year} 年 {current.month} 月")
    by_day = defaultdict(list)
    for task in tasks:
        due = parse_deadline(task["due_at"])
        if due and (due.year, due.month) == (current.year, current.month):
            by_day[due.day].append((due, task))
    columns = st.columns(7)
    for index, name in enumerate("一二三四五六日"):
        columns[index].markdown(f"<div class='weekday'>周{name}</div>", unsafe_allow_html=True)
    for week in calendar.Calendar().monthdayscalendar(current.year, current.month):
        columns = st.columns(7)
        for weekday, day in enumerate(week):
            if not day:
                columns[weekday].markdown("<div class='blank'></div>", unsafe_allow_html=True)
                continue
            date = current.replace(day=day)
            selected = st.session_state.get("selected_date") == date.isoformat()
            events = by_day[day]
            label = f"{day} 日" + (f" · {len(events)} 项" if events else "")
            if columns[weekday].button(label, key=f"day_{current:%Y%m}_{day}",
                    type="primary" if selected else "secondary", use_container_width=True,
                    help="\n".join(f"{due:%H:%M} {task['title']}" for due, task in events) or "点击查看或新建任务"):
                st.session_state.selected_date = None if selected else date.isoformat()
                st.rerun()
