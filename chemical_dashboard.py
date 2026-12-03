import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
import requests
import re
from io import StringIO


# ============================================
# ✅ Google Sheets Configuration
# ============================================
GSHEET_ID = "1qa_5xlM0VAb7OyDg-tP6gCL875VJtRbLGQDdJEbHP38"
GSHEET_SHEET_NAME = "สารเคมี"


# ============================================
# Configuration
# ============================================
month_order = {
    'Jan': 1, 'May': 5, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11,
}

month_names = {
    'Jan': 'มกราคม', 'May': 'พฤษภาคม', 'Aug': 'สิงหาคม', 'Sep': 'กันยายน',
    'Oct': 'ตุลาคม', 'Nov': 'พฤศจิกายน',
}

ROUND_RANGES = {
    'Jan': {'date': 9,  'status': 11},  # J=วันที่, L=สถานะ
    'May': {'date': 12, 'status': 14},  # M=วันที่, O=สถานะ
    'Aug': {'date': 15, 'status': 17},  # P=วันที่, R=สถานะ
    'Sep': {'date': 18, 'status': 20},  # S=วันที่, U=สถานะ
    'Oct': {'date': 21, 'status': 23},  # V=วันที่, X=สถานะ
    'Nov': {'date': 24, 'status': 26},  # Y=วันที่, AA=สถานะ
}

TARGET_MONTHS = list(ROUND_RANGES.keys())

DATA_START_ROW = 6       
DEFAULT_CE_YEAR = 1969
COL_PURPOSE_INDEX = 7    # H = Monitoring Purpose
COL_FREQ_INDEX = 8       # I = Frequency Times/Year

STATUS_COLORS = {
    'ตรวจแล้ว': '#2ecc71',
    'อยู่ระหว่างออกผล': '#f39c12',
    'Shutdown': '#7f8c8d',
    'ยกเลิก': '#95a5a6',
    'รอเปิด Permit': '#e67e22',
}

NOT_REQUIRED_STATUSES = ['ยกเลิก', 'Shutdown']

ALL_STATUSES = ['ตรวจแล้ว', 'อยู่ระหว่างออกผล', 'Shutdown',
                'ยกเลิก', 'รอเปิด Permit']


# ============================================
# Helper Functions
# ============================================
def clean_status_text(text):
    if text is None:
        return ''
    s = str(text)
    for word in ['(TRUE)', '(FALSE)', '(True)', '(False)',
                 '(true)', '(false)']:
        s = s.replace(word, '')
    s = s.strip()
    s = ' '.join(s.split())
    return s


def convert_to_be_chem(date_val):
    if pd.isna(date_val):
        return ''
    try:
        year_ce = date_val.year
        if year_ce < 1950:
            year_ce = DEFAULT_CE_YEAR
        if year_ce > 2100:
            year_ce = year_ce - 543
        be_year = year_ce + 543
        return f'{date_val.day:02d}/{date_val.month:02d}/{be_year}'
    except Exception:
        return ''


def parse_frequency(freq_str):
    if pd.isna(freq_str):
        return []
    freq_str = str(freq_str)

    found = re.findall(
        r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b',
        freq_str, re.IGNORECASE
    )

    thai_map = {
        'ม.ค.': 'Jan', 'ก.พ.': 'Feb', 'มี.ค.': 'Mar', 'เม.ย.': 'Apr',
        'พ.ค.': 'May', 'มิ.ย.': 'Jun', 'ก.ค.': 'Jul', 'ส.ค.': 'Aug',
        'ก.ย.': 'Sep', 'ต.ค.': 'Oct', 'พ.ย.': 'Nov', 'ธ.ค.': 'Dec',
    }
    for th, eng in thai_map.items():
        if th in freq_str:
            found.append(eng)

    seen = []
    for m in found:
        for rname in ROUND_RANGES.keys():
            if m.lower() == rname.lower() and rname not in seen:
                seen.append(rname)
                break
    return sorted(seen, key=lambda x: month_order.get(x, 0))


def is_empty(val):
    if val is None:
        return True
    try:
        if pd.isna(val):
            return True
    except Exception:
        pass
    if isinstance(val, str):
        if val.strip() in ['', 'nan', 'None', 'NaT']:
            return True
    return False


def is_date_string(text):
    if not isinstance(text, str):
        return False
    return bool(re.match(r'^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$', text.strip()))


def try_parse_date(val):
    if is_empty(val):
        return None
    try:
        if isinstance(val, pd.Timestamp):
            return val
        if isinstance(val, str):
            for fmt in ['%Y-%m-%d %H:%M:%S', '%Y-%m-%d',
                        '%d/%m/%Y', '%d-%m-%Y']:
                try:
                    return pd.to_datetime(val.strip(), format=fmt)
                except Exception:
                    continue
            parsed = pd.to_datetime(val.strip(), errors='coerce')
            if pd.notna(parsed):
                return parsed
        if isinstance(val, (int, float)):
            if 1 <= val <= 2958465:
                return pd.to_datetime(val, origin='1899-12-30', unit='D')
    except Exception:
        pass
    return None


def try_parse_status(val):
    if is_empty(val):
        return None
    if isinstance(val, bool):
        return None

    text = clean_status_text(str(val).strip())
    if not text:
        return None

    if text.upper() in ['TRUE', 'FALSE', 'T', 'F',
                         'YES', 'NO', 'Y', 'N']:
        return None

    if is_date_string(text):
        return None
    if re.match(r'^\d{1,2}/\d{1,2}/\d{2,4}$', text.strip()):
        return None

    if re.match(r'^\d+(\.\d+)?$', text):
        return None

    text_norm = re.sub(r'\s+', '', text).lower()

    status_keywords_norm = [
        'report', 'สอ.3', 'สอ3', 'รสส.',
        'ยกเลิก', 'shutdown', 'หยุดเดินเครื่อง',
        'ปิดปรับปรุง', 'permit', 'รอเปิด',
        'อยู่ระหว่าง', 'ตรวจแล้ว', 'งานเลื่อน',
        'ตรวจไม่ได้', 'ไม่มีplant', 'plantแจ้ง',
    ]

    if not any(k in text_norm for k in status_keywords_norm):
        return None

    return text


def find_date_in_row(row, round_name, n_cols):
    if round_name not in ROUND_RANGES:
        return None
    base = ROUND_RANGES[round_name]['date']

    for offset in [0, 1, 2, -1, -2]:
        pos = base + offset
        if pos < 0 or pos >= n_cols:
            continue
        val = row.iloc[pos]
        d = try_parse_date(val)
        if d is not None:
            expected_month = month_order.get(round_name, 0)
            if d.month == expected_month:
                return d

    for offset in [0, 1, 2, -1, -2]:
        pos = base + offset
        if pos < 0 or pos >= n_cols:
            continue
        val = row.iloc[pos]
        d = try_parse_date(val)
        if d is not None:
            return d
    return None


def find_status_in_row(row, round_name, n_cols):
    if round_name not in ROUND_RANGES:
        return None
    base = ROUND_RANGES[round_name]['status']

    for offset in [0, 1, -1]:
        pos = base + offset
        if pos < 0 or pos >= n_cols:
            continue
        val = row.iloc[pos]
        s = try_parse_status(val)
        if s is not None:
            return s

    return None


def classify_status(status_text):
    if not status_text or str(status_text).strip() == '':
        return ''

    s_raw = str(status_text)
    s_norm = re.sub(r'\s+', '', s_raw).lower()
    for c in ['\u200b', '\ufeff', '\u00a0', '\u200c', '\u200d']:
        s_norm = s_norm.replace(c, '')

    if any(k in s_norm for k in [
        'ยกเลิก', 'ลูกค้าแจ้งยกเลิก', 'ไม่มีplant',
        'plantแจ้งsd', 'แจ้งยกเลิก', 'plantยกเลิก',
        'ยกเลิกตรวจ',
    ]):
        return 'ยกเลิก'

    if any(k in s_norm for k in [
        'shutdown', 'หยุดเดินเครื่อง', 'ปิดปรับปรุง',
    ]):
        return 'Shutdown'

    if 'อยู่ระหว่าง' in s_norm:
        return 'อยู่ระหว่างออกผล'

    if 'permit' in s_norm:
        return 'รอเปิด Permit'

    if any(k in s_norm for k in [
        'รสส.+report', 'รสส.+รายงาน', 'report+รสส.',
        'report+สอ.3', 'รายงาน+สอ.3', 'ส่งreport',
        'testreport', 'สอ.3', 'สอ3',
        'ตรวจแล้ว',
    ]):
        return 'ตรวจแล้ว'

    if any(k in s_norm for k in [
        'งานเลื่อน', 'เลื่อน', 'ตรวจวัดไม่ได้', 'ตรวจไม่ได้',
    ]):
        return ''

    return ''


# ============================================
# ✅ อ่าน Google Sheets
# ============================================
@st.cache_data(ttl=300, show_spinner=False)
def read_google_sheet(sheet_id, sheet_name):
    try:
        url = (
            f"https://docs.google.com/spreadsheets/d/{sheet_id}"
            f"/gviz/tq?tqx=out:csv&sheet={sheet_name}"
        )
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        content_type = response.headers.get('Content-Type', '')
        if 'text/html' in content_type:
            return None, "ไม่สามารถเข้าถึง Sheet ได้"

        text_preview = response.text[:200].strip().lower()
        if text_preview.startswith('<!doctype html') or \
           text_preview.startswith('<html'):
            return None, "ไม่สามารถเข้าถึง Sheet ได้"

        df = pd.read_csv(StringIO(response.text), header=None)
        if df is not None and not df.empty:
            return df, f"สำเร็จ: {df.shape[0]} แถว, {df.shape[1]} คอลัมน์"
        return None, "ไม่พบข้อมูล"
    except Exception as e:
        return None, f"Error: {str(e)}"


# ============================================
# แปลงข้อมูล: Wide → Long
# ============================================
@st.cache_data(show_spinner=False)
def transform_data_chem(df_raw):
    if df_raw is None or df_raw.empty:
        return None

    records = []
    n_cols = df_raw.shape[1]

    for idx in range(DATA_START_ROW, len(df_raw)):
        row = df_raw.iloc[idx]
        if row.isna().all():
            continue

        consult = row.iloc[0] if n_cols > 0 else None
        section = row.iloc[1] if n_cols > 1 else None
        workers = row.iloc[2] if n_cols > 2 else None
        location = row.iloc[3] if n_cols > 3 else None
        chemical = row.iloc[4] if n_cols > 4 else None
        sso3 = row.iloc[5] if n_cols > 5 else None
        method = row.iloc[6] if n_cols > 6 else None
        purpose = row.iloc[COL_PURPOSE_INDEX] if n_cols > COL_PURPOSE_INDEX else None
        frequency = row.iloc[COL_FREQ_INDEX] if n_cols > COL_FREQ_INDEX else None

        if is_empty(section) or is_empty(location):
            continue

        required_rounds = parse_frequency(frequency)

        if not required_rounds:
            for rname in ROUND_RANGES.keys():
                s = find_status_in_row(row, rname, n_cols)
                if s is not None:
                    required_rounds.append(rname)
            required_rounds = sorted(
                set(required_rounds),
                key=lambda x: month_order.get(x, 0)
            )

        for round_name in required_rounds:
            if round_name not in ROUND_RANGES:
                continue

            date_value = find_date_in_row(row, round_name, n_cols)
            status_val = find_status_in_row(row, round_name, n_cols)

            if status_val is None:
                continue

            status_text = clean_status_text(str(status_val))

            if not status_text or status_text.strip() == '':
                continue

            final_status = classify_status(status_text)

            if not final_status:
                continue

            is_checked = (final_status == 'ตรวจแล้ว')

            if date_value is not None:
                if pd.notna(date_value) and date_value.year < 1950:
                    try:
                        date_value = date_value.replace(year=DEFAULT_CE_YEAR)
                    except Exception:
                        pass
                if pd.notna(date_value) and date_value.year > 2100:
                    try:
                        date_value = date_value.replace(
                            year=date_value.year - 543
                        )
                    except Exception:
                        pass

            records.append({
                'Consult': str(consult) if not is_empty(consult) else '',
                'Section': str(section),
                'จำนวนพนักงาน': workers if not is_empty(workers) else None,
                'บริเวณที่ตรวจวัด': str(location),
                'รายการสารเคมี': str(chemical) if not is_empty(chemical) else '',
                'จัดทำ สอ.3': str(sso3) if not is_empty(sso3) else '',
                'Method': str(method) if not is_empty(method) else '',
                'Monitoring Purpose': str(purpose) if not is_empty(purpose) else '',
                'Frequency': str(frequency) if not is_empty(frequency) else '',
                'รอบ': round_name,
                'วันที่': date_value if date_value is not None else pd.NaT,
                'สถานะ': final_status,
                'ตรวจแล้ว': is_checked,
                'สถานะงาน_ต้นฉบับ': status_text,
                'ลำดับเดือน': month_order.get(round_name, 0),
                'เดือนไทย': month_names.get(round_name, round_name),
            })

    df_long = pd.DataFrame(records)
    if df_long.empty:
        return None

    df_long = df_long.sort_values(
        ['Section', 'ลำดับเดือน', 'วันที่']
    ).reset_index(drop=True)
    return df_long


# ============================================
# MAIN DASHBOARD
# ============================================
st.set_page_config(
    page_title="Dashboard สารเคมี IRPC",
    page_icon="🧪",
    layout="wide"
)

with st.spinner("⏳ กำลังโหลดข้อมูล..."):
    df_raw, message = read_google_sheet(GSHEET_ID, GSHEET_SHEET_NAME)

if df_raw is None:
    st.error(f"❌ {message}")
    st.stop()

df_long = transform_data_chem(df_raw)

if df_long is None or df_long.empty:
    st.error("❌ ไม่พบข้อมูล")
    st.stop()

# ---------------------------------------------------------
# ✅ จัดการหัวข้อให้แสดงชื่อ Section ต่อท้าย
# ---------------------------------------------------------
all_sections = sorted(df_long['Section'].unique())
selected_section_early = st.session_state.get('chem_section', all_sections)
section_title = ""

if (len(selected_section_early) > 0 and 
    len(selected_section_early) < len(all_sections)):
    if len(selected_section_early) == 1:
        section_title = f" {selected_section_early[0]}"
    else:
        section_title = f" ({len(selected_section_early)} Section)"

st.markdown(f"### 🧪 ตรวจวัดสารเคมี{section_title}")
st.caption("ระบบติดตามผลการตรวจวัดสารเคมีในบรรยากาศการทำงาน")

st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)


# ============================================
# SIDEBAR - ตัวกรอง
# ============================================
with st.sidebar:
    st.success(f"✅ ข้อมูล {len(df_long)} รายการ")

st.sidebar.caption(f"📊 🌐 {GSHEET_SHEET_NAME}")

st.sidebar.subheader("📊 ตัวกรองข้อมูล")


def on_section_change():
    for key in ['chem_consult', 'chem_location', 'chem_chemical',
                'chem_status', 'chem_round']:
        if key in st.session_state:
            del st.session_state[key]


def on_consult_change():
    for key in ['chem_location', 'chem_chemical', 'chem_status', 'chem_round']:
        if key in st.session_state:
            del st.session_state[key]


def on_location_change():
    for key in ['chem_chemical', 'chem_status', 'chem_round']:
        if key in st.session_state:
            del st.session_state[key]


def on_chemical_change():
    for key in ['chem_status', 'chem_round']:
        if key in st.session_state:
            del st.session_state[key]


def on_status_change():
    if 'chem_round' in st.session_state:
        del st.session_state['chem_round']


if st.sidebar.button("🔄 ล้างตัวกรองทั้งหมด", key="chem_clear_btn"):
    for k in list(st.session_state.keys()):
        if k.startswith('chem_'):
            del st.session_state[k]
    st.rerun()

# 1. Section
if 'chem_section' not in st.session_state:
    st.session_state['chem_section'] = all_sections

selected_section = st.sidebar.multiselect(
    "เลือก Section", options=all_sections, key="chem_section",
    on_change=on_section_change
)

if selected_section:
    df_by_section = df_long[df_long['Section'].isin(selected_section)]
else:
    df_by_section = df_long

# 2. Consult
consult_options = sorted(df_by_section['Consult'].unique())
if 'chem_consult' not in st.session_state:
    st.session_state['chem_consult'] = consult_options

selected_consults = st.sidebar.multiselect(
    "เลือก Consult", options=consult_options, key="chem_consult",
    on_change=on_consult_change
)

if selected_consults:
    df_by_consult = df_by_section[df_by_section['Consult'].isin(selected_consults)]
else:
    df_by_consult = df_by_section

# 3. บริเวณ
location_options = sorted(df_by_consult['บริเวณที่ตรวจวัด'].unique())
if 'chem_location' not in st.session_state:
    st.session_state['chem_location'] = location_options

selected_locations = st.sidebar.multiselect(
    "เลือกบริเวณที่ตรวจวัด", options=location_options, key="chem_location",
    on_change=on_location_change
)

if selected_locations:
    df_by_location = df_by_consult[
        df_by_consult['บริเวณที่ตรวจวัด'].isin(selected_locations)
    ]
else:
    df_by_location = df_by_consult

# 4. สารเคมี
chemical_options = sorted(df_by_location['รายการสารเคมี'].unique())
if 'chem_chemical' not in st.session_state:
    st.session_state['chem_chemical'] = chemical_options

selected_chemicals = st.sidebar.multiselect(
    "เลือกสารเคมี", options=chemical_options, key="chem_chemical",
    on_change=on_chemical_change
)

if selected_chemicals:
    df_by_chem = df_by_location[
        df_by_location['รายการสารเคมี'].isin(selected_chemicals)
    ]
else:
    df_by_chem = df_by_location

# 5. สถานะ
status_options = sorted(df_by_chem['สถานะ'].unique())
if 'chem_status' not in st.session_state:
    st.session_state['chem_status'] = status_options

selected_statuses = st.sidebar.multiselect(
    "เลือกสถานะ", options=status_options, key="chem_status",
    on_change=on_status_change
)

if selected_statuses:
    df_by_status = df_by_chem[df_by_chem['สถานะ'].isin(selected_statuses)]
else:
    df_by_status = df_by_chem

# 6. รอบ
round_options = sorted(
    df_by_status['รอบ'].unique(),
    key=lambda x: month_order.get(x, 0)
)
if 'chem_round' not in st.session_state:
    st.session_state['chem_round'] = round_options

selected_rounds = st.sidebar.multiselect(
    "เลือกรอบ", options=round_options, key="chem_round"
)

if (len(selected_section) == 0 or len(selected_consults) == 0 or
        len(selected_locations) == 0 or len(selected_chemicals) == 0 or
        len(selected_statuses) == 0 or len(selected_rounds) == 0):
    filtered_df = df_long.iloc[0:0]
else:
    filtered_df = df_long[
        (df_long['Section'].isin(selected_section)) &
        (df_long['Consult'].isin(selected_consults)) &
        (df_long['บริเวณที่ตรวจวัด'].isin(selected_locations)) &
        (df_long['รายการสารเคมี'].isin(selected_chemicals)) &
        (df_long['สถานะ'].isin(selected_statuses)) &
        (df_long['รอบ'].isin(selected_rounds))
    ]

st.sidebar.info(f"📊 แสดง {len(filtered_df)} รายการ")


# ============================================
# MAIN - 6 metrics (นับแบบรายเดือน / รายรอบ เหมือนหน้าเสียง)
# ============================================
# 1. จำนวนจุดตรวจ/ครั้ง
location_count = filtered_df['บริเวณที่ตรวจวัด'].nunique() if not filtered_df.empty else 0

# 2. ความถี่ในการตรวจ (Frequency สูงที่สุด)
freq_total = 0
if not filtered_df.empty:
    df_freq = filtered_df.copy()
    df_freq['Freq_Num'] = df_freq['Frequency'].astype(str).str.extract(r'(\d+)').astype(float).fillna(0)
    freq_total = int(df_freq['Freq_Num'].max()) if not df_freq['Freq_Num'].empty else 0

# 3. เป้าหมายเดือนทั้งหมด (นับตามรอบเดือนในข้อมูลที่กรอง)
total_target = filtered_df['รอบ'].nunique() if not filtered_df.empty else 0

# 4. ตรวจแล้ว (นับจำนวนเดือนที่มีสถานะ 'ตรวจแล้ว')
if not filtered_df.empty:
    completed_months = filtered_df[filtered_df['สถานะ'] == 'ตรวจแล้ว']['รอบ'].nunique()
else:
    completed_months = 0

# 5. ยังไม่ตรวจ (จำนวนเดือนที่เหลือ)
not_checked_months = max(0, total_target - completed_months)

# 6. ความคืบหน้า & ยังไม่ถึงกำหนดตรวจ
progress_pct = (completed_months / total_target * 100) if total_target > 0 else 0
not_yet_due_pct = (not_checked_months / total_target * 100) if total_target > 0 else 0


# เริ่มแสดงผล
col1, col2, col3 = st.columns(3)

with col1:
    st.metric("📍 จำนวนจุดตรวจ/ครั้ง", location_count)
with col2:
    st.metric("⏱️ ความถี่ในการตรวจ (ครั้ง/ปี)", freq_total)
with col3:
    st.metric("✅ ตรวจแล้ว (เดือน)", completed_months)

st.markdown("<br>", unsafe_allow_html=True)

col4, col5, col6 = st.columns(3)

with col4:
    st.metric("⏳ ยังไม่ตรวจ (เดือน)", not_checked_months)
with col5:
    st.metric("📈 ความคืบหน้า", f"{progress_pct:.1f}%")
with col6:
    st.metric("📅 ยังไม่ถึงกำหนดตรวจ", f"{not_yet_due_pct:.1f}%")

st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)


# ============================================
# กราฟ 1
# ============================================
st.subheader("📊 สถานะการตรวจวัดแยกตามรอบ")

if not filtered_df.empty:
    status_by_round = filtered_df.groupby(
        ['รอบ', 'สถานะ']
    ).size().reset_index(name='จำนวน')
    status_by_round['ลำดับเดือน'] = status_by_round['รอบ'].map(month_order)
    status_by_round = status_by_round.sort_values('ลำดับเดือน')

    fig1 = px.bar(
        status_by_round, x='รอบ', y='จำนวน', color='สถานะ',
        title='จำนวนการตรวจแยกตามรอบและสถานะ',
        barmode='group',
        color_discrete_map=STATUS_COLORS,
        text='จำนวน',
    )
    fig1.update_traces(textposition='outside')
    fig1.update_layout(title_x=0.5, height=400)
    st.plotly_chart(fig1, use_container_width=True)
else:
    st.info("💡 ไม่มีข้อมูลที่จะแสดงกราฟ")

st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)


# ============================================
# กราฟ 2
# ============================================
st.subheader("🧪 สารเคมีที่ตรวจวัดทั้งหมด")

if not filtered_df.empty:
    chemical_counts = filtered_df['รายการสารเคมี'].value_counts().reset_index()
    chemical_counts.columns = ['รายการสารเคมี', 'จำนวน']
    chart_height = max(400, len(chemical_counts) * 30 + 100)

    fig2 = px.bar(
        chemical_counts, x='จำนวน', y='รายการสารเคมี', orientation='h',
        title=f'สารเคมีที่มีการตรวจวัด (ทั้งหมด {len(chemical_counts)} รายการ)',
        color='จำนวน', color_continuous_scale='Blues', text='จำนวน'
    )
    fig2.update_traces(textposition='outside')
    fig2.update_layout(title_x=0.5, height=chart_height,
                       yaxis=dict(autorange='reversed'))
    st.plotly_chart(fig2, use_container_width=True)
else:
    st.info("💡 ไม่มีข้อมูลที่จะแสดงกราฟ")

st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)


# ============================================
# กราฟ 3
# ============================================
st.subheader("🏭 สถานะการตรวจแยกตาม Section")

if not filtered_df.empty:
    section_status = filtered_df.groupby(
        ['Section', 'สถานะ']
    ).size().reset_index(name='จำนวน')
    n_sections = section_status['Section'].nunique()
    chart_width = max(800, n_sections * 80)

    fig3 = px.bar(
        section_status, x='Section', y='จำนวน', color='สถานะ',
        title=f'สถานะการตรวจแยกตาม Section (ทั้งหมด {n_sections} Section)',
        barmode='stack',
        color_discrete_map=STATUS_COLORS,
        text='จำนวน'
    )
    fig3.update_traces(textposition='inside')
    fig3.update_layout(title_x=0.5, height=500,
                       xaxis_tickangle=-45, width=chart_width)
    st.plotly_chart(fig3, use_container_width=False)
else:
    st.info("💡 ไม่มีข้อมูลที่จะแสดงกราฟ")

st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)


# ============================================
# ตารางสรุปตาม Section
# ============================================
st.subheader("📍 รายละเอียดการตรวจวัดแยกตาม Section")

if not filtered_df.empty:
    summary_section = filtered_df.groupby(['Section']).agg({
        'บริเวณที่ตรวจวัด': 'nunique',
        'รายการสารเคมี': 'nunique',
        'สถานะ': lambda x: list(x),
        'Consult': 'first'
    }).reset_index()

    summary_section['จุดตรวจ'] = summary_section['สถานะ'].apply(len)
    for status in ALL_STATUSES:
        summary_section[f'{status}_นับ'] = summary_section['สถานะ'].apply(
            lambda x, s=status: sum(1 for v in x if v == s)
        )

    summary_section['งานที่ต้องทำ_calc'] = (
        summary_section['จุดตรวจ']
        - summary_section['ยกเลิก_นับ']
        - summary_section['Shutdown_นับ']
    )
    
    summary_section['เปอร์เซ็นต์ความคืบหน้า'] = (
        summary_section.apply(
            lambda r: (r['ตรวจแล้ว_นับ'] / r['งานที่ต้องทำ_calc'] * 100)
            if r['งานที่ต้องทำ_calc'] > 0 else 0,
            axis=1
        )
    ).round(1).astype(str) + '%'

    summary_section = summary_section.sort_values(['Section'])

    st.dataframe(
        summary_section[[
            'Section', 'Consult', 'บริเวณที่ตรวจวัด', 'รายการสารเคมี',
            'จุดตรวจ', 'ตรวจแล้ว_นับ', 'อยู่ระหว่างออกผล_นับ',
            'Shutdown_นับ', 'ยกเลิก_นับ', 'รอเปิด Permit_นับ',
            'เปอร์เซ็นต์ความคืบหน้า'
        ]].rename(columns={
            'บริเวณที่ตรวจวัด': 'จำนวนบริเวณ',
            'รายการสารเคมี': 'จำนวนสารเคมี',
            'จุดตรวจ': 'จำนวนครั้งที่ตรวจ',
            'ตรวจแล้ว_นับ': 'ตรวจแล้ว',
            'อยู่ระหว่างออกผล_นับ': 'อยู่ระหว่างออกผล',
            'Shutdown_นับ': 'Shutdown',
            'ยกเลิก_นับ': 'ยกเลิก',
            'รอเปิด Permit_นับ': 'รอเปิด Permit'
        }),
        use_container_width=True, hide_index=True
    )

    st.markdown('<hr style="margin: 0 auto; width: 80%;">',
                unsafe_allow_html=True)

    st.subheader("📋 สรุปสถานะทั้งหมด")
    status_summary = filtered_df['สถานะ'].value_counts().reset_index()
    status_summary.columns = ['สถานะ', 'จำนวน']

    col1, col2 = st.columns([2, 1])
    with col1:
        if not status_summary.empty:
            fig5 = px.pie(
                status_summary, values='จำนวน', names='สถานะ',
                title='สัดส่วนสถานะการตรวจวัด',
                color='สถานะ',
                color_discrete_map=STATUS_COLORS
            )
            fig5.update_layout(title_x=0.5, height=350)
            st.plotly_chart(fig5, use_container_width=True)
    with col2:
        st.dataframe(status_summary, use_container_width=True,
                     hide_index=True)

    st.markdown('<hr style="margin: 0 auto; width: 80%;">',
                unsafe_allow_html=True)

    st.subheader("📄 ข้อมูลทั้งหมด")

    display_df = filtered_df.copy()
    display_df['วันที่_เรียง'] = display_df['วันที่']
    display_df['วันที่'] = display_df['วันที่'].apply(convert_to_be_chem)

    text_cols = ['Consult', 'Section', 'บริเวณที่ตรวจวัด',
                 'รายการสารเคมี', 'Method', 'Frequency', 'สถานะ']
    for col in text_cols:
        if col in display_df.columns:
            display_df[col] = display_df[col].apply(clean_status_text)

    display_df = display_df.sort_values(
        ['Section', 'วันที่_เรียง', 'บริเวณที่ตรวจวัด']
    ).drop(columns=['วันที่_เรียง'])

    st.dataframe(
        display_df[[
            'Consult', 'Section', 'บริเวณที่ตรวจวัด', 'รายการสารเคมี',
            'Method', 'Frequency', 'รอบ', 'วันที่', 'สถานะ',
            'สถานะงาน_ต้นฉบับ'
        ]],
        use_container_width=True, hide_index=True
    )

else:
    st.warning("⚠️ ไม่มีข้อมูล — กรุณาเลือกตัวกรอง")


# ============================================
# FOOTER
# ============================================
st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)

now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

st.markdown(
    f'<div style="text-align: center; color: #666; padding: 5px 0;">'
    f'📅 อัปเดตล่าสุด: {now_str}</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div style="text-align: center; color: #666; padding: 5px 0;">'
    '🧪 Dashboard สารเคมี v41.7 (โครงสร้างสอดคล้องกับหน้าเสียง)</div>',
    unsafe_allow_html=True
)
# ============================================
# FOOTER (โค้ดเดิม)
# ============================================
st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)
# ... โค้ด footer เดิม ...
# ... โค้ด footer เดิม ...

# ✅ เพิ่ม 2 บรรทัดนี้ต่อท้ายสุดเพื่อบันทึกค่าให้หน้า Home
st.session_state['chem_progress'] = progress_pct
