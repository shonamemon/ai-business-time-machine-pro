# =============================================================================
#  AI Business Time Machine Pro — app.py
#  Merged entry point: Part 1 (auth, transactions, inventory, suppliers,
#  settings) + Part 2 (dashboard, analytics, ai_memory, report_generator)
# =============================================================================

import streamlit as st

# ── Page config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="AI Business Time Machine Pro",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Part 1 core imports ───────────────────────────────────────────────────────
from database import init_db, is_setup_complete, get_settings
from auth import is_logged_in, logout, render_login_form
from settings import render_first_time_setup, render_settings_page

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif !important;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: #0f172a !important;
    border-right: 1px solid #1e293b !important;
}
section[data-testid="stSidebar"] * {
    color: #cbd5e1 !important;
}
section[data-testid="stSidebar"] .stButton > button {
    background: transparent !important;
    border: 1px solid #1e293b !important;
    color: #cbd5e1 !important;
    border-radius: 8px !important;
    font-size: 0.88rem !important;
    font-weight: 500 !important;
    padding: 0.45rem 1rem !important;
    text-align: left !important;
    transition: all 0.15s ease !important;
    width: 100% !important;
    margin-bottom: 2px !important;
}
section[data-testid="stSidebar"] .stButton > button:hover {
    background: #1e293b !important;
    border-color: #6366f1 !important;
    color: #a5b4fc !important;
}

/* Active nav button (primary type override inside sidebar) */
section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #6366f1, #4f46e5) !important;
    border-color: #6366f1 !important;
    color: #ffffff !important;
}

/* Main content area */
.main .block-container {
    padding: 2rem 2.5rem 3rem !important;
    max-width: 1400px !important;
}

/* Headings */
h1, h2, h3, h4, h5 {
    font-family: 'Inter', sans-serif !important;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 6px;
    background: transparent;
    border-bottom: 1px solid #1e293b;
    padding-bottom: 0;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px 8px 0 0 !important;
    padding: 8px 18px !important;
    font-weight: 500 !important;
    font-size: 0.88rem !important;
}
.stTabs [aria-selected="true"] {
    background: rgba(99,102,241,0.12) !important;
    border-bottom: 2px solid #6366f1 !important;
    color: #a5b4fc !important;
}

/* Primary buttons */
.stButton > button[kind="primary"],
.stFormSubmitButton > button {
    background: linear-gradient(135deg, #6366f1, #4f46e5) !important;
    border: none !important;
    color: white !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    transition: opacity 0.15s ease !important;
}
.stButton > button[kind="primary"]:hover,
.stFormSubmitButton > button:hover {
    opacity: 0.88 !important;
}

/* Inputs */
input[type="text"], input[type="password"], input[type="number"],
textarea, .stSelectbox select {
    border-radius: 8px !important;
    border: 1px solid #334155 !important;
}

/* Dataframe */
.stDataFrame {
    border-radius: 10px !important;
    overflow: hidden !important;
}

/* Metrics */
[data-testid="stMetricValue"] {
    font-size: 1.35rem !important;
    font-weight: 700 !important;
}

/* Divider */
hr { border-color: #1e293b !important; }

/* Expander */
.streamlit-expanderHeader {
    border-radius: 8px !important;
    font-weight: 500 !important;
}

/* Alert boxes */
.stAlert { border-radius: 10px !important; }

/* Scrollbar */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: #334155; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #475569; }
</style>
""", unsafe_allow_html=True)

# ── Bootstrap database (creates all tables on first run) ──────────────────────
init_db()

# ── First-time setup wizard ───────────────────────────────────────────────────
if not is_setup_complete():
    render_first_time_setup()
    st.stop()

# ── Session state defaults ────────────────────────────────────────────────────
_session_defaults = {
    "logged_in": False,
    "username": "",
    "user_id": None,
    "page": "Dashboard",
    "ai_chat_history": [],
}
for _key, _val in _session_defaults.items():
    if _key not in st.session_state:
        st.session_state[_key] = _val

# ── Login gate ────────────────────────────────────────────────────────────────
if not is_logged_in():
    _settings = get_settings()
    _biz_name = _settings["business_name"] if _settings else "Business Time Machine Pro"

    _, _col, _ = st.columns([1, 1.4, 1])
    with _col:
        st.markdown("<div style='height:60px'></div>", unsafe_allow_html=True)
        st.markdown(
            "<div style='text-align:center;margin-bottom:28px'>"
            "<div style='font-size:3rem'>🏢</div>"
            f"<h1 style='font-size:1.55rem;font-weight:700;color:#f1f5f9;margin:10px 0 4px'>{_biz_name}</h1>"
            "<p style='color:#64748b;font-size:0.85rem'>AI Business Time Machine Pro</p>"
            "</div>",
            unsafe_allow_html=True,
        )
        render_login_form()
    st.stop()

# ── Sidebar navigation ────────────────────────────────────────────────────────
_settings = get_settings()
_biz_name = _settings["business_name"] if _settings else "Business"

# All navigation items — Part 1 + Part 2
NAV_ITEMS = [
    ("📊", "Dashboard"),       # Part 2 — dashboard.py
    ("📈", "Analytics"),       # Part 2 — analytics.py
    ("💰", "Transactions"),    # Part 1 — transactions.py
    ("📦", "Inventory"),       # Part 1 — inventory.py
    ("🤝", "Suppliers"),       # Part 1 — suppliers.py
    ("🤖", "AI Memory"),       # Part 2 — ai_memory.py
    ("📄", "Reports"),         # Part 2 — report_generator.py
    ("⚙️", "Settings"),        # Part 1 — settings.py
]

with st.sidebar:
    # Brand header
    st.markdown(
        f"<div style='padding:14px 4px 18px'>"
        f"<div style='font-size:1.4rem'>🏢</div>"
        f"<div style='font-size:0.98rem;font-weight:700;color:#f1f5f9;margin-top:6px'>"
        f"{_biz_name}</div>"
        f"<div style='font-size:0.72rem;color:#475569;margin-top:2px'>"
        f"AI Business Time Machine Pro</div>"
        f"</div>",
        unsafe_allow_html=True,
    )

    # Logged-in user badge
    st.markdown(
        f"<div style='background:#1e293b;border-radius:8px;padding:9px 13px;"
        f"margin-bottom:14px;font-size:0.8rem;color:#94a3b8'>"
        f"👤 <strong style='color:#a5b4fc'>{st.session_state['username']}</strong></div>",
        unsafe_allow_html=True,
    )

    # Navigation buttons
    _current_page = st.session_state.get("page", "Dashboard")
    for _icon, _name in NAV_ITEMS:
        _is_active = _current_page == _name
        _btn_type = "primary" if _is_active else "secondary"
        if st.button(
            f"{_icon}  {_name}",
            key=f"nav_{_name}",
            use_container_width=True,
            type=_btn_type,
        ):
            st.session_state["page"] = _name
            st.rerun()

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    st.divider()

    # Logout
    if st.button("🚪  Logout", use_container_width=True, key="logout_btn"):
        logout()
        st.rerun()

    st.markdown(
        "<div style='margin-top:18px;font-size:0.68rem;color:#1e293b;text-align:center'>"
        "v1.0 · Part 1 + Part 2</div>",
        unsafe_allow_html=True,
    )

# ── Page router ───────────────────────────────────────────────────────────────
_page = st.session_state.get("page", "Dashboard")

# ── Dashboard (Part 2) ────────────────────────────────────────────────────────
if _page == "Dashboard":
    from dashboard import render_dashboard
    render_dashboard()

# ── Analytics (Part 2) ────────────────────────────────────────────────────────
elif _page == "Analytics":
    from analytics import render_analytics_page
    render_analytics_page()

# ── Transactions (Part 1) ─────────────────────────────────────────────────────
elif _page == "Transactions":
    from transactions import render_transactions_page
    render_transactions_page()

# ── Inventory (Part 1) ────────────────────────────────────────────────────────
elif _page == "Inventory":
    from inventory import render_inventory_page
    render_inventory_page()

# ── Suppliers (Part 1) ────────────────────────────────────────────────────────
elif _page == "Suppliers":
    from suppliers import render_suppliers_page
    render_suppliers_page()

# ── AI Memory (Part 2) ────────────────────────────────────────────────────────
elif _page == "AI Memory":
    from ai_memory import render_ai_memory_page
    render_ai_memory_page()

# ── Reports / PDF (Part 2) ────────────────────────────────────────────────────
elif _page == "Reports":
    from report_generator import render_reports_page
    render_reports_page()

# ── Settings (Part 1) ─────────────────────────────────────────────────────────
elif _page == "Settings":
    render_settings_page()
