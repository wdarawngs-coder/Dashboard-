import streamlit as st
import os
import base64
from pathlib import Path

# ============================================
# ✅ Google Sheets Configuration
# ============================================
GSHEET_ID = "1qa_5xlM0VAb7OyDg-tP6gCL875VJtRbLGQDdJEbHP38"

AVAILABLE_SHEETS = [
    "ความร้อน",
    "สารเคมี",
    "เสียง",
]

# ============================================
# ตั้งค่าหน้าเว็บ
# ============================================
st.set_page_config(
    page_title="Dashboard สุขศาสตร์ IRPC",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================
# CSS
# ============================================
st.markdown("""
<style>
    /* ===== Sidebar Width ===== */
    [data-testid="stSidebar"] {
        min-width: 380px !important;
        max-width: 380px !important;
    }
    [data-testid="stSidebar"] > div:first-child {
        width: 380px !important;
        padding-top: 1.5rem !important;
        padding-left: 1.2rem !important;
        padding-right: 1.2rem !important;
    }
    [data-testid="stSidebar"] > div:first-child > div:first-child {
        padding-top: 0 !important;
        margin-top: 0 !important;
    }

    /* ===== เพิ่มระยะห่างระหว่าง element ===== */
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        gap: 0.8rem !important;
    }
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] > div {
        gap: 0.3rem !important;
        margin: 0 !important;
    }
    [data-testid="stSidebar"] .element-container {
        margin: 0 !important;
        padding: 0 !important;
    }
    [data-testid="stSidebar"] .stMarkdown {
        margin: 0 !important;
        padding: 0 !important;
    }

    /* ===== ซ่อน label ของ radio ===== */
    [data-testid="stSidebar"] .stRadio > label {
        display: none !important;
    }

    /* ===== ✅ ซ่อน file uploader ===== */
    [data-testid="stSidebar"] .stFileUploader {
        display: none !important;
    }
    [data-testid="stSidebar"] [data-testid="stFileUploader"] {
        display: none !important;
    }
    [data-testid="stSidebar"] .stFileUploader > label {
        display: none !important;
    }
    [data-testid="stSidebar"] .uploadedFile {
        display: none !important;
    }
    [data-testid="stSidebar"] [data-testid="stFileUploadDropzone"] {
        display: none !important;
    }
    [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {
        display: none !important;
    }

    /* ===== ✅ ซ่อน subheader "การโหลดข้อมูล" ===== */
    [data-testid="stSidebar"] .stSubheader {
        display: none !important;
    }
    [data-testid="stSidebar"] h3 {
        display: none !important;
    }

    /* ===== ✅ ซ่อน caption "อ่านจากชีต" ===== */
    [data-testid="stSidebar"] .stCaption {
        display: none !important;
    }
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
        display: none !important;
    }
    [data-testid="stSidebar"] .stCaption p {
        display: none !important;
    }

    /* ===== ✅ ซ่อนข้อความ "ใช้ไฟล์ default" (st.info, st.success) ===== */
    [data-testid="stSidebar"] .stAlert {
        display: none !important;
    }

    /* ===== หัวข้อ Sidebar ===== */
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] h4,
    [data-testid="stSidebar"] h5 {
        margin: 0 !important;
        padding: 0 !important;
    }
    [data-testid="stSidebar"] p {
        margin: 0 !important;
        padding: 0 !important;
    }

    /* ===== ซ่อนปุ่ม collapse ===== */
    [data-testid="stSidebar"] button[kind="header"] {
        display: none !important;
    }

    /* ===== MultiSelect Tags ===== */
    [data-testid="stSidebar"] .stMultiSelect [data-baseweb="tag"] {
        max-width: 100% !important;
        height: auto !important;
    }
    [data-testid="stSidebar"] .stMultiSelect [data-baseweb="tag"] span {
        max-width: none !important;
        overflow: visible !important;
        white-space: normal !important;
    }

    /* ===== Radio ใน Sidebar ===== */
    [data-testid="stSidebar"] .stRadio > div {
        gap: 8px !important;
    }
    [data-testid="stSidebar"] .stRadio label {
        background-color: #f0f2f6;
        padding: 12px 16px;
        border-radius: 8px;
        border: 2px solid transparent;
        transition: all 0.2s;
        cursor: pointer;
        font-weight: 500;
        font-size: 14px;
        width: 100%;
        display: block;
        margin: 0 !important;
    }
    [data-testid="stSidebar"] .stRadio label:hover {
        background-color: #e0e2e6;
        border-color: #1f4e79;
        transform: translateX(3px);
    }

    /* ===== ซ่อนเมนู ===== */
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }

    /* ===== Dataframe / Chart / Metric ===== */
    .stDataFrame { display: flex; justify-content: center; }
    .stDataFrame > div { width: 100%; max-width: 1400px; }
    .stMetric { text-align: center; }
    .stPlotlyChart { display: flex; justify-content: center; }
    h2, h3 { text-align: center; }
</style>
""", unsafe_allow_html=True)

# ============================================
# session_state
# ============================================
if 'dashboard_selector' not in st.session_state:
    st.session_state['dashboard_selector'] = "🏠 Home"

# ============================================
# Sidebar — โลโก้ IRPC
# ============================================
BASE_DIR = Path(__file__).parent if '__file__' in dir() else Path.cwd()

possible_logo_names = [
    "irpc_logo-Photoroom.png",
    "irpc_logo-Photoroom.jpg",
    "irpc_logo.png",
]

logo_path = None
for name in possible_logo_names:
    p = BASE_DIR / name
    if p.exists():
        logo_path = p
        break

logo_base64 = ""
if logo_path is not None:
    try:
        with open(logo_path, "rb") as f:
            logo_base64 = base64.b64encode(f.read()).decode()
    except Exception:
        logo_base64 = ""

if logo_base64:
    logo_html = (
        f'<img src="data:image/png;base64,{logo_base64}" '
        f'width="100" style="display:block; margin: 0 auto 8px auto;">'
    )
else:
    logo_html = '<div style="font-size:36px; text-align:center; margin-bottom: 8px;">🏭</div>'

st.sidebar.markdown(f"""
<div style="text-align: center; padding: 0; margin: 0 0 15px 0;">
    {logo_html}
    <h2 style="color: #1f4e79; font-size: 17px; margin: 0; padding: 0; line-height: 1.3;">
        Dashboard สุขศาสตร์
    </h2>
    <p style="color: #666; font-size: 12px; margin: 4px 0 0 0; padding: 0;">
        IRPC ปี 2569-2572
    </p>
</div>
<hr style="border: none; border-top: 2px solid #1f4e79; margin: 12px 0 18px 0;">
""", unsafe_allow_html=True)

# ============================================
# ✅ 1. เลือก Dashboard
# ============================================
st.sidebar.markdown(
    '<p style="color: #1f4e79; font-weight: 700; font-size: 15px; '
    'margin: 0 0 12px 0; padding: 0;">📊 เลือก Dashboard</p>',
    unsafe_allow_html=True
)

dashboard_choice = st.sidebar.radio(
    "เลือกแดชบอร์ด:",
    options=["🏠 Home", "🧪 สารเคมี", "🔊 เสียง", "🌡️ ความร้อน"],
    key="dashboard_selector",
    label_visibility="collapsed"
)

st.sidebar.markdown(
    '<hr style="border: none; border-top: 1px solid #dee2e6; '
    'margin: 18px 0;">',
    unsafe_allow_html=True
)

# ============================================
# ✅ 2. แหล่งข้อมูล (เหลือแค่ Google Sheets)
# ============================================
st.sidebar.markdown(
    '<p style="color: #1f4e79; font-weight: 700; font-size: 15px; '
    'margin: 0 0 12px 0; padding: 0;">📂 แหล่งข้อมูล</p>',
    unsafe_allow_html=True
)

# ✅ ใช้ Google Sheets เท่านั้น
st.session_state['current_source'] = 'gsheet'

# ✅ กำหนดชีตอัตโนมัติตาม Dashboard
if dashboard_choice == "🧪 สารเคมี":
    auto_sheet = "สารเคมี"
elif dashboard_choice == "🔊 เสียง":
    auto_sheet = "เสียง"
elif dashboard_choice == "🌡️ ความร้อน":
    auto_sheet = "ความร้อน"
else:
    auto_sheet = "สารเคมี"

st.session_state['current_sheet'] = auto_sheet

st.sidebar.markdown(
    '<p style="color: #2ecc71; font-size: 14px; margin: 0 0 4px 0; '
    'padding: 0; font-weight: 600;">🌐 Google Sheets</p>',
    unsafe_allow_html=True
)

st.sidebar.markdown(
    f'<p style="color: #666; font-size: 13px; margin: 0; '
    f'padding: 0;">📄 ชีตที่ใช้: <b>{auto_sheet}</b></p>',
    unsafe_allow_html=True
)

st.sidebar.markdown(
    '<hr style="border: none; border-top: 1px solid #dee2e6; '
    'margin: 18px 0;">',
    unsafe_allow_html=True
)

# ============================================
# ✅ เรียกใช้ Dashboard
# ============================================
if dashboard_choice == "🏠 Home":
    exec(open("home_dashboard.py", encoding="utf-8").read())

elif dashboard_choice == "🧪 สารเคมี":
    st.title("🧪 Dashboard ตรวจวัดสารเคมี")
    st.caption("ระบบติดตามผลการตรวจวัดสารเคมีในบรรยากาศการทำงาน")
    st.markdown(
        '<hr style="margin: 0 auto; width: 80%;">',
        unsafe_allow_html=True
    )
    exec(open("chemical_dashboard.py", encoding="utf-8").read())

elif dashboard_choice == "🔊 เสียง":
    st.title("🔊 Dashboard ตรวจวัดระดับเสียง")
    st.caption("ระบบติดตามผลการตรวจวัดระดับเสียงในพื้นที่ทำงาน")
    st.markdown(
        '<hr style="margin: 0 auto; width: 80%;">',
        unsafe_allow_html=True
    )
    exec(open("noise_dashboard.py", encoding="utf-8").read())

elif dashboard_choice == "🌡️ ความร้อน":
    st.title("🌡️ Dashboard ตรวจวัดความร้อน")
    st.caption("ระบบติดตามผลการตรวจวัดความร้อน (WBGT) ในพื้นที่ทำงาน")
    st.markdown(
        '<hr style="margin: 0 auto; width: 80%;">',
        unsafe_allow_html=True
    )
    exec(open("heat_dashboard.py", encoding="utf-8").read())