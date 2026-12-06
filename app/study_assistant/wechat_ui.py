import streamlit as st

from .db import connect
from .timeutils import display_deadline
from .wechat import init_wechat

@st.fragment(run_every="10s")
def wechat_inbox(path):
    init_wechat(path)
    with st.expander("微信自动同步 · 会话与收件箱", expanded=True):
        st.caption("安卓微信通知经手机转入。首次配对见项目《微信同步指南》。会话名按通知标题精确匹配。")
        with st.form("add_wechat_chat", clear_on_submit=True):
            name = st.text_input("订阅群名或私聊备注", max_chars=160)
            if st.form_submit_button("订阅会话") and name.strip():
                with connect(path) as conn:
                    conn.execute("INSERT OR IGNORE INTO wechat_chats VALUES (?)",(name.strip(),))
        with connect(path) as conn:
            chats = [r[0] for r in conn.execute("SELECT name FROM wechat_chats ORDER BY name")]
        if not chats:
            st.info("添加第一个会话后，在手机端为同名会话开启转发。")
            return
        chat = st.selectbox("已订阅会话", chats, key="wx_chat")
        with connect(path) as conn:
            rows = conn.execute("SELECT * FROM wechat_inbox WHERE chat=? ORDER BY posted_at DESC,id DESC",(chat,)).fetchall()
        if rows:
            records = {row["id"]: row for row in rows}
            key = st.selectbox("新通知", list(records), format_func=lambda k:
                display_deadline(records[k]["posted_at"]) + " · " + records[k]["body"][:42])
            row = records[key]
            st.text(row["body"])
            a,b = st.columns(2)
            if a.button("载入这条通知"):
                st.session_state["wx_draft"] = dict(row)
                st.session_state.pop("import_preview", None)
                st.rerun()
            if b.button("移除此通知"):
                with connect(path) as conn:
                    conn.execute("DELETE FROM wechat_inbox WHERE id=?", (key,))
                if st.session_state.get("wx_draft", {}).get("id") == key:
                    st.session_state.pop("wx_draft", None)
                    st.session_state.pop("import_preview", None)
                st.rerun()
        else:
            st.caption("等待此会话的新通知，每 10 秒刷新。")
        if st.checkbox("取消订阅并清除此会话收件箱",key=f"wx_confirm_{chat}"):
            if st.button("确认取消订阅"):
                with connect(path) as conn:
                    conn.execute("DELETE FROM wechat_chats WHERE name=?", (chat,))
                if st.session_state.get("wx_draft", {}).get("chat") == chat:
                    st.session_state.pop("wx_draft", None)
                    st.session_state.pop("import_preview", None)
                st.rerun()

