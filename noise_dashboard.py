import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
import requests
import re
from io import StringIO
from urllib.parse import quote


# ============================================
# ✅ Google Sheets Configuration
# ============================================
GSHEET_ID = "1qa_5xlM0VAb7OyDg-tP6gCL875VJtRbLGQDdJEbHP38"
SHEET_NAME = 'ระดับเสียง'


# ============================================
# Configuration
# ============================================
month_order = {'Jan': 1, 'Apr': 2, 'July': 3, 'Nov': 4}
month_names = {'Jan': 'มกราคม', 'Apr': 'เมษายน',
               'July': 'กรกฎาคม', 'Nov': 'พฤศจิกายน'}

ROUND_RANGES = {
    'Jan':  {'date': 12, 'status': 13},
    'Apr':  {'date': 15, 'status': 16},
    'July': {'date': 18, 'status': 19},
    'Nov':  {'date': 21, 'status': 22},
}

DEFAULT_CE_YEAR = 1969

COL_SECTION = 0
COL_LOCATION = 1
COL_FREQ = 3
COL_TWA = 4
COL_LEQ_8HR = 5
COL_LEQ_24HR = 6

STATUS_COLORS = {
    'ตรวจแล้ว': '#2ecc71',
    'ส่ง Test Report': '#3498db',
    'อยู่ระหว่างออกผล': '#f39c12',
    'Shutdown': '#7f8c8d',
    'ยกเลิก': '#95a5a6',
    'รอเปิด Permit': '#e67e22',
    'ยังไม่ตรวจ': '#e74c3c',
}

ALL_STATUSES = ['ตรวจแล้ว', 'ส่ง Test Report', 'อยู่ระหว่างออกผล',
                'Shutdown', 'ยกเลิก', 'รอเปิด Permit', 'ยังไม่ตรวจ']

NOT_REQUIRED_STATUSES = ['ยกเลิก', 'Shutdown']

CHECKBOX_CHARS = ['☐', '☑', '✓', '✔', '✗', '✘',
                  '□', '■', '☒', '⊠', '❑', '❒']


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


def convert_to_be(date_val):
    if pd.isna(date_val):
        return ''
    try:
        be_year = date_val.year + 600
        return f'{date_val.day:02d}/{date_val.month:02d}/{be_year}'
    except Exception:
        return ''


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


def has_checkbox(text):
    if not isinstance(text, str):
        return False
    return any(c in text for c in CHECKBOX_CHARS)


def parse_frequency(freq_str):
    if pd.isna(freq_str):
        return []
    try:
        freq_num = int(float(str(freq_str).strip()))
        if freq_num == 4:
            return ['Jan', 'Apr', 'July', 'Nov']
        if freq_num == 2:
            return ['Jan', 'Apr']
        if freq_num == 1:
            return ['Jan']
    except Exception:
        pass

    freq_str = str(freq_str)
    found = re.findall(
        r'\b(Jan|Apr|July|Nov)\b',
        freq_str,
        re.IGNORECASE
    )
    thai_map = {'ม.ค.': 'Jan', 'เม.ย.': 'Apr',
                'ก.ค.': 'July', 'พ.ย.': 'Nov'}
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

    if has_checkbox(text):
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

    if re.match(r'^[A-Z]{2,}\d+/\d+/\d+$', text.strip()):
        return None

    text_norm = re.sub(r'\s+', '', text).lower()

    status_keywords_norm = [
        'รสส.+report', 'รสส.+รายงาน', 'report+รสส.',
        'report+สอ.3', 'รายงาน+สอ.3', 'ส่งreport',
        'ส่งtestreport', 'testreport',
        'รอเปิดpermit', 'รอpermit', 'permit',
        'อยู่ระหว่างออกผล', 'อยู่ระหว่าง',
        'ยกเลิก', 'shutdown', 'หยุดเดินเครื่อง',
        'ปิดปรับปรุง', 'งานเลื่อน', 'เลื่อน',
        'ตรวจแล้ว', 'ยังไม่ตรวจ', 'ตรวจไม่ได้',
        'ลูกค้าแจ้ง', 'plantแจ้ง', 'plantยกเลิก',
    ]

    if not any(k in text_norm for k in status_keywords_norm):
        return None

    return text


def find_date_in_row(row, round_name, n_cols):
    if round_name not in ROUND_RANGES:
        return None
    base = ROUND_RANGES[round_name]['date']

    for offset in [0, -1, 1]:
        pos = base + offset
        if pos < 0 or pos >= n_cols:
            continue
        d = try_parse_date(row.iloc[pos])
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
        s = try_parse_status(row.iloc[pos])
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

    if 'testreport' in s_norm:
        return 'ส่ง Test Report'

    if any(k in s_norm for k in [
        'รสส.+report', 'รสส.+รายงาน', 'report+รสส.',
        'report+สอ.3', 'รายงาน+สอ.3', 'ส่งreport',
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
@st.cache_data(ttl=600, show_spinner=False)
def read_google_sheet_public(sheet_id, sheet_name):
    if not sheet_id or not sheet_name:
        return None, "❌ ไม่พบ Sheet ID หรือชื่อชีต"

    sheet_name_encoded = quote(str(sheet_name), safe='')
    url = (
        f"https://docs.google.com/spreadsheets/d/{sheet_id}"
        f"/gviz/tq?tqx=out:csv&sheet={sheet_name_encoded}"
    )

    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        content_type = response.headers.get('Content-Type', '')
        if 'text/html' in content_type:
            return None, f"❌ Sheet '{sheet_name}' ไม่ Public"

        df = pd.read_csv(StringIO(response.text), header=None)
        if df is not None and not df.empty:
            return df, f"✅ สำเร็จ: {df.shape[0]} แถว, {df.shape[1]} คอลัมน์"
        return None, "❌ ข้อมูลว่างเปล่า"

    except requests.exceptions.Timeout:
        return None, "❌ Error: timeout (30s)"
    except requests.exceptions.ConnectionError:
        return None, "❌ Error: ไม่สามารถเชื่อมต่อได้"
    except Exception as e:
        return None, f"❌ Error: {str(e)}"


def detect_data_start(df):
    header_keywords = ['Section', 'บริเวณ', 'ผู้รับผิดชอบ', 'Frequency',
                       'Monitoring', 'รหัส', 'Consult', 'No.', 'ลำดับ']

    for i in range(min(20, len(df))):
        row = df.iloc[i]
        non_empty_count = 0
        has_header = False
        for val in row:
            if not is_empty(val):
                non_empty_count += 1
                val_str = str(val).strip()
                for kw in header_keywords:
                    if kw.lower() in val_str.lower():
                        has_header = True
                        break

        if non_empty_count >= 5 and not has_header:
            return i

    return 3


# ============================================
# แปลงข้อมูล
# ============================================
@st.cache_data(show_spinner=False)
def transform_data(df_raw):
    if df_raw is None or df_raw.empty:
        return None

    start_row = detect_data_start(df_raw)
    records = []
    n_cols = df_raw.shape[1]

    for idx in range(start_row, len(df_raw)):
        row = df_raw.iloc[idx]
        if row.isna().all():
            continue

        section = row.iloc[COL_SECTION] if n_cols > COL_SECTION else None
        location = row.iloc[COL_LOCATION] if n_cols > COL_LOCATION else None

        if is_empty(section) or is_empty(location):
            continue

        freq_raw = row.iloc[COL_FREQ] if n_cols > COL_FREQ else None
        twa = row.iloc[COL_TWA] if n_cols > COL_TWA else None
        leq_8hr = row.iloc[COL_LEQ_8HR] if n_cols > COL_LEQ_8HR else None
        leq_24hr = row.iloc[COL_LEQ_24HR] if n_cols > COL_LEQ_24HR else None

        required_rounds = parse_frequency(freq_raw)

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

            if date_value is None:
                date_value = pd.NaT

            records.append({
                'Section': str(section),
                'บริเวณที่ตรวจวัด': str(location),
                'รอบ': round_name,
                'เดือนไทย': month_names.get(round_name, round_name),
                'วันที่': date_value,
                'สถานะ': final_status,
                'Frequency': freq_raw,
                'ลำดับเดือน': month_order.get(round_name, 0),
                'TWA': twa,
                'Leq_8hr': leq_8hr,
                'Leq_24hr': leq_24hr,
                'ตรวจแล้ว_flag': is_checked,
                'สถานะงาน_ต้นฉบับ': status_text,
            })

    df_long = pd.DataFrame(records)
    if df_long.empty:
        return None
    df_long = df_long.sort_values(
        ['Section', 'ลำดับเดือน']
    ).reset_index(drop=True)
    return df_long


# ============================================
# MAIN DASHBOARD
# ============================================
st.set_page_config(
    page_title="Dashboard เสียง IRPC",
    page_icon="🔊",
    layout="wide"
)

# ---------------------------------------------------------
# ✅ ปรับหัวข้อให้แสดงชื่อ Section เมื่อทำการกรอง
# ---------------------------------------------------------
with st.spinner(f"⏳ กำลังโหลดชีต {SHEET_NAME}..."):
    df_raw, message = read_google_sheet_public(GSHEET_ID, SHEET_NAME)

if df_raw is None:
    st.error(f"❌ {message}")
    st.stop()

df_long = transform_data(df_raw)

if df_long is None or df_long.empty:
    st.error("❌ ไม่พบข้อมูลที่สามารถแปลงได้")
    st.stop()

# สร้างตัวแปรสำหรับหัวข้อ
all_sections = sorted(df_long['Section'].unique())
selected_section_early = st.session_state.get('noise_section', all_sections)
section_title = ""

# ถ้ามีการเลือกบาง Section (ไม่ใช่ทั้งหมด) และไม่ได้เลือกว่างเปล่า ให้แสดงชื่อ
if (len(selected_section_early) > 0 and 
    len(selected_section_early) < len(all_sections)):
    if len(selected_section_early) == 1:
        section_title = f" {selected_section_early[0]}"
    else:
        section_title = f" ({len(selected_section_early)} Section)"

# ✅ ใช้ st.markdown แบบกำหนดขนาด (H3) และจัดชิดซ้าย เพื่อไม่ให้มันอยู่ตรงกลาง
st.markdown(f"### 🔊 ตรวจวัดระดับเสียง{section_title}")
st.caption("ระบบติดตามผลการตรวจวัดระดับเสียงในบรรยากาศการทำงาน")


# ============================================
# Sidebar - โหลดข้อมูล
# ============================================
with st.sidebar:
    st.success(f"✅ ข้อมูล {len(df_long)} รายการ")

st.sidebar.caption(f"📊 🌐 {SHEET_NAME}")


# ============================================
# DEBUG INFO
# ============================================
with st.expander("🔍 Debug Info", expanded=False):
    st.write(f"**Shape:** {df_raw.shape}")
    st.write(f"**Start row:** {detect_data_start(df_raw)}")

    st.write("**ROUND_RANGES:**")
    st.json(ROUND_RANGES)

    st.write("**Header (Row 3):**")
    if len(df_raw) > 3:
        header_df = pd.DataFrame({
            'Index': list(range(df_raw.shape[1])),
            'Col': [chr(65 + i) if i < 26 else f'A{chr(65+i-26)}'
                    for i in range(df_raw.shape[1])],
            'Header': [str(v) if not is_empty(v) else ''
                      for v in df_raw.iloc[3]]
        })
        st.dataframe(header_df, use_container_width=True)

    st.write("**ข้อมูล 3 แถวแรก:**")
    start_row = detect_data_start(df_raw)
    for i in range(start_row, min(start_row + 3, len(df_raw))):
        row = df_raw.iloc[i]
        st.write(f"**Row {i}:** "
                 f"Section={row.iloc[0]}, Location={row.iloc[1]}")
        row_info = pd.DataFrame({
            'Index': list(range(df_raw.shape[1])),
            'Col': [chr(65 + j) if j < 26 else f'A{chr(65+j-26)}'
                    for j in range(df_raw.shape[1])],
            'ค่า': [repr(v) if not is_empty(v) else '—'
                    for v in row]
        })
        st.dataframe(row_info, use_container_width=True)

    if df_long is not None and not df_long.empty:
        st.write("**สถานะงาน_ต้นฉบับ (ทั้งหมด):**")
        st.write(df_long['สถานะงาน_ต้นฉบับ'].value_counts())

        st.write("**สถานะที่ map ได้:**")
        st.write(df_long['สถานะ'].value_counts())

        st.write("**นับตามรอบ × สถานะ:**")
        pivot = df_long.groupby(
            ['รอบ', 'สถานะ']
        ).size().unstack(fill_value=0)
        st.dataframe(pivot, use_container_width=True)


# ============================================
# SIDEBAR - ตัวกรอง
# ============================================
st.sidebar.subheader("📊 ตัวกรองข้อมูล")


def on_section_change():
    for key in ['noise_location', 'noise_status', 'noise_round']:
        if key in st.session_state:
            del st.session_state[key]


def on_location_change():
    for key in ['noise_status', 'noise_round']:
        if key in st.session_state:
            del st.session_state[key]


def on_status_change():
    if 'noise_round' in st.session_state:
        del st.session_state['noise_round']


if st.sidebar.button("🔄 ล้างตัวกรองทั้งหมด", key="noise_clear_btn"):
    for k in list(st.session_state.keys()):
        if k.startswith('noise_'):
            del st.session_state[k]
    st.rerun()

# 1. Section
if 'noise_section' not in st.session_state:
    st.session_state['noise_section'] = all_sections

selected_section = st.sidebar.multiselect(
    "เลือก Section", options=all_sections,
    key="noise_section", on_change=on_section_change
)

df_by_section = df_long[df_long['Section'].isin(selected_section)] \
    if selected_section else df_long

# 2. บริเวณ
location_options = sorted(df_by_section['บริเวณที่ตรวจวัด'].unique())
if 'noise_location' not in st.session_state:
    st.session_state['noise_location'] = location_options

selected_locations = st.sidebar.multiselect(
    "เลือกบริเวณที่ตรวจวัด", options=location_options,
    key="noise_location", on_change=on_location_change
)

df_by_location = df_by_section[
    df_by_section['บริเวณที่ตรวจวัด'].isin(selected_locations)
] if selected_locations else df_by_section

# 3. สถานะ
status_options = sorted(df_by_location['สถานะ'].unique())
if 'noise_status' not in st.session_state:
    st.session_state['noise_status'] = status_options

selected_statuses = st.sidebar.multiselect(
    "เลือกสถานะ", options=status_options,
    key="noise_status", on_change=on_status_change
)

df_by_status = df_by_location[
    df_by_location['สถานะ'].isin(selected_statuses)
] if selected_statuses else df_by_location

# 4. รอบ
round_options = sorted(
    df_by_status['รอบ'].unique(),
    key=lambda x: month_order.get(x, 0)
)
if 'noise_round' not in st.session_state:
    st.session_state['noise_round'] = round_options

selected_rounds = st.sidebar.multiselect(
    "เลือกรอบ", options=round_options, key="noise_round"
)

if (len(selected_section) == 0 or len(selected_locations) == 0 or
        len(selected_statuses) == 0 or len(selected_rounds) == 0):
    filtered_df = df_long.iloc[0:0]
else:
    filtered_df = df_long[
        (df_long['Section'].isin(selected_section)) &
        (df_long['บริเวณที่ตรวจวัด'].isin(selected_locations)) &
        (df_long['สถานะ'].isin(selected_statuses)) &
        (df_long['รอบ'].isin(selected_rounds))
    ]

st.sidebar.info(f"📊 แสดง {len(filtered_df)} รายการ")


# ============================================
# MAIN - 6 metrics (นับแบบรายเดือน / รายรอบ)
# ============================================
# 1. จำนวนจุดตรวจ/ครั้ง
location_count = filtered_df['บริเวณที่ตรวจวัด'].nunique() if not filtered_df.empty else 0

# 2. ความถี่ในการตรวจ (Frequency สูงที่สุด)
freq_total = 0
if not filtered_df.empty:
    df_freq = filtered_df.copy()
    df_freq['Freq_Num'] = df_freq['Frequency'].astype(str).str.extract(r'(\d+)').astype(float).fillna(0)
    freq_total = int(df_freq['Freq_Num'].max()) if not df_freq['Freq_Num'].empty else 0

# 3. เป้าหมายเดือนทั้งหมด (4 เดือนตามรอบ Jan, Apr, July, Nov)
total_target = len(ROUND_RANGES)

# 4. ตรวจแล้ว (นับจำนวนเดือนที่มีการตรวจเสร็จสิ้นแล้ว หรือส่ง Test Report)
status_checked = ['ตรวจแล้ว', 'ส่ง Test Report']
if not filtered_df.empty:
    completed_months = filtered_df[filtered_df['สถานะ'].isin(status_checked)]['รอบ'].nunique()
else:
    completed_months = 0

# 5. ยังไม่ตรวจ (เดือนที่เหลือ)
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
        category_orders={'รอบ': ['Jan', 'Apr', 'July', 'Nov']}
    )
    fig1.update_traces(textposition='outside')
    fig1.update_layout(title_x=0.5, height=400)
    st.plotly_chart(fig1, use_container_width=True)
else:
    st.info("💡 ไม่มีข้อมูลที่จะแสดงกราฟ")

st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)


# ============================================
# กราฟ 2 (แสดงครบทุก Section)
# ============================================
st.subheader("🏭 สถานะการตรวจแยกตาม Section")

if not filtered_df.empty:
    section_status = filtered_df.groupby(
        ['Section', 'สถานะ']
    ).size().reset_index(name='จำนวน')
    
    section_status['Section_Name'] = section_status['Section'].astype(str)
    n_sections = section_status['Section'].nunique()
    chart_width = max(1500, n_sections * 50)

    fig3 = px.bar(
        section_status, 
        x='Section_Name',
        y='จำนวน', 
        color='สถานะ',
        title=f'สถานะการตรวจแยกตาม Section ({n_sections} Section)',
        barmode='stack',
        color_discrete_map=STATUS_COLORS,
        text='จำนวน'
    )
    fig3.update_traces(textposition='inside')
    fig3.update_xaxes(type='category', categoryorder='total descending')
    
    fig3.update_layout(
        title_x=0.5, 
        height=600,
        xaxis_tickangle=-45, 
        width=chart_width,
        margin=dict(l=50, r=50, t=80, b=150)
    )
    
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
        'สถานะ': lambda x: list(x),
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
            lambda r: ((r['ตรวจแล้ว_นับ'] + r['ส่ง Test Report_นับ'])
                       / r['งานที่ต้องทำ_calc'] * 100)
            if r['งานที่ต้องทำ_calc'] > 0 else 0,
            axis=1
        )
    ).round(1).astype(str) + '%'

    summary_section = summary_section.sort_values(['Section'])

    st.dataframe(
        summary_section[[
            'Section', 'บริเวณที่ตรวจวัด', 'จุดตรวจ',
            'ตรวจแล้ว_นับ', 'ส่ง Test Report_นับ',
            'อยู่ระหว่างออกผล_นับ', 'Shutdown_นับ',
            'ยกเลิก_นับ', 'รอเปิด Permit_นับ',
            'เปอร์เซ็นต์ความคืบหน้า'
        ]].rename(columns={
            'บริเวณที่ตรวจวัด': 'จำนวนบริเวณ',
            'จุดตรวจ': 'จำนวนครั้งที่ตรวจ',
            'ตรวจแล้ว_นับ': 'ตรวจแล้ว',
            'ส่ง Test Report_นับ': 'ส่ง Test Report',
            'อยู่ระหว่างออกผล_นับ': 'อยู่ระหว่างออกผล',
            'Shutdown_นับ': 'Shutdown',
            'ยกเลิก_นับ': 'ยกเลิก',
            'รอเปิด Permit_นับ': 'รอเปิด Permit',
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
    display_df['วันที่'] = display_df['วันที่'].apply(convert_to_be)
    display_df = display_df.sort_values(
        ['Section', 'วันที่_เรียง', 'บริเวณที่ตรวจวัด']
    ).drop(columns=['วันที่_เรียง', 'ตรวจแล้ว_flag'])

    st.dataframe(
        display_df[[
            'Section', 'บริเวณที่ตรวจวัด', 'รอบ', 'วันที่',
            'TWA', 'Leq_8hr', 'Leq_24hr', 'สถานะ',
            'Frequency', 'สถานะงาน_ต้นฉบับ'
        ]],
        use_container_width=True, hide_index=True
    )

else:
    st.warning("⚠️ ไม่มีข้อมูล — กรุณาเลือกตัวกรอง")


# ============================================
# FOOTER
# ============================================
st.markdown('<hr style="margin: 0 auto; width: 80%;">',
            unsafe_allow_html=True)

st.markdown(
    f'<div style="text-align: center; color: #666; padding: 5px 0;">'
    f'📅 อัปเดตล่าสุด: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</div>',
    unsafe_allow_html=True
)
st.markdown(
    f'<div style="text-align: center; color: #666; padding: 5px 0;">'
    f'🔊 Dashboard สุขศาสตร์อุตสาหกรรม (เสียง) v40.0</div>',
    unsafe_allow_html=True
)
st.markdown(
    f'<div style="text-align: center; color: #666; padding: 5px 0;">'
    f'📊 จำนวนข้อมูลทั้งหมด: {len(df_long)} รายการ</div>',
    unsafe_allow_html=True
)
# ============================================
# FOOTER (โค้ดเดิม)
# ============================================
st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)
# ... โค้ด footer เดิม ...
# ... โค้ด footer เดิม ...

# ✅ เพิ่ม 2 บรรทัดนี้ต่อท้ายสุดเพื่อบันทึกค่าให้หน้า Home
st.session_state['noise_progress'] = progress_pct
# ============================================
# FOOTER (โค้ดเดิม)
# ============================================
st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)
# ... โค้ด footer เดิม ...

# ✅ เพิ่มบรรทัดนี้เพื่อบันทึกค่าให้หน้า Home
st.session_state['noise_progress'] = progress_pct
st.session_state['noise_progress'] = progress_pct