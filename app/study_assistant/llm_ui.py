import streamlit as st

from .ai_clients import AIError, fetch_models, test_connection
from .config import PROVIDERS
from .llm_profiles import OPTION_DEFAULTS, draft_settings, list_profiles, save_profile


def clear_editor_secrets():
    pass


def model_config_page(settings):
    st.subheader("模型")
    st.caption("用于整理课程页面元素，以及识别通知文字、图片和录音。")
    provider = st.selectbox("服务商", list(PROVIDERS), index=list(PROVIDERS).index(settings.provider),
                            format_func=lambda key: PROVIDERS[key].label, key="ai_provider")
    profiles = list_profiles(settings.db_path, provider)
    active = next((profile for profile in profiles if profile["active"]), profiles[0] if profiles else None)
    profile_id = active["id"] if active else None
    model = active["model"] if active else PROVIDERS[provider].model
    base_url = active["base_url"] if active else PROVIDERS[provider].base_url
    options = active["options"] if active else dict(OPTION_DEFAULTS)

    visible = st.checkbox("隐藏 API Key", value=False, key=f"hide_key_{provider}",
                          help="默认直接显示，方便核对。需要时手动隐藏。")
    key = st.text_input("API Key", type="password" if visible else "default",
                        key=f"api_key_{provider}",
                        help="仅保留在当前应用会话内存中，不写入项目目录、数据库或插件。重启后需重新填写。")
    model_key = f"models_{provider}"
    model_options = list(dict.fromkeys([model] + st.session_state.get(model_key, [])))
    model = st.selectbox("模型", model_options, index=model_options.index(model), key=f"model_{provider}")
    with st.expander("高级设置"):
        base_url = st.text_input("API 地址", value=base_url, key=f"base_{provider}")
        max_tokens = st.number_input("最大输出长度", min_value=128, max_value=16000,
                                     value=options["max_output_tokens"], step=512, key=f"tokens_{provider}")
        timeout = st.number_input("超时时间（秒）", min_value=10, max_value=180, value=options["timeout_seconds"], key=f"timeout_{provider}")
    data = {"name": PROVIDERS[provider].label, "provider": provider, "model": model, "base_url": base_url,
            "options": dict(options, max_output_tokens=int(max_tokens), timeout_seconds=int(timeout))}
    a, b, c = st.columns(3)
    if a.button("获取模型列表", use_container_width=True):
        try:
            resolved = draft_settings(settings.db_path, data, key)
            st.session_state[model_key] = fetch_models(resolved)
            st.session_state.setdefault("session_keys", {})[provider] = key
            st.success("模型列表已更新，请从下拉框选择。")
            st.rerun()
        except (AIError, ValueError) as exc:
            st.error(str(exc))
    if b.button("测试连接", use_container_width=True):
        try:
            resolved = draft_settings(settings.db_path, data, key)
            with st.spinner("正在连接……"):
                latency = test_connection(resolved)
            st.session_state.setdefault("session_keys", {})[provider] = key
            st.success(f"连接正常 · {latency} ms")
        except (AIError, ValueError) as exc:
            st.error(str(exc))
    if c.button("使用此配置", type="primary", use_container_width=True):
        try:
            save_profile(settings.db_path, data, key, profile_id=profile_id)
            st.session_state.setdefault("session_keys", {})[provider] = key
            st.session_state.flash = "配置已使用；API Key 仅在当前会话保留。"
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
