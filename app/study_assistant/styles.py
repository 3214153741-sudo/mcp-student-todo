CSS = """
<style>
:root { --ink:#292c27; --muted:#72776e; --line:#dfe2d9; --paper:#fafaf7; --accent:#355e4b; }
.stApp { background:var(--paper); color:var(--ink); }
#MainMenu, footer, header[data-testid="stHeader"] { display:none; }
[data-testid="stSidebar"] { background:#f1f2ed; border-right:1px solid var(--line); }
[data-testid="stSidebar"] .stButton button { text-align:left; border:0; }
[data-testid="stSidebar"] .stButton button[kind="primary"] { background:#e0e7df; color:var(--accent); }
.block-container { max-width:1120px; padding-top:2.5rem; padding-bottom:4rem; }
h1 { font-size:1.8rem; letter-spacing:0; font-weight:650; }
h2,h3 { letter-spacing:0; font-weight:600; }
.stButton button, .stFormSubmitButton button { border-radius:7px; box-shadow:none; }
.stTextInput input, .stTextArea textarea, [data-baseweb="select"] > div { border-radius:7px; }
[data-testid="stMetric"] { background:white; border:1px solid var(--line); padding:14px 18px; border-radius:8px; }
[data-testid="stMetricValue"] { font-size:1.7rem; }
[data-testid="stExpander"] { border-color:var(--line); }
.weekday { text-align:center; color:var(--muted); font-size:12px; padding:7px 0; }
.blank { min-height:40px; }
@media (max-width:640px) { .block-container { padding:1rem; } }
</style>
"""
BRAND = ""
