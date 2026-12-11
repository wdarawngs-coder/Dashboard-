import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
import os
import re
from urllib.parse import quote

# ============================================
# Configuration
# ============================================
DEFAULT_FILE = 'แผนงานสุขศาสตร์ IRPC ปี 69-72.xlsx'
SHEET_NAME = 'ความร้อน'
GSHEET_ID = "1qa_5xlM0VAb7OyDg-tP6gCL875VJtRbLGQDdJEbHP38"

YEAR_ROUNDS = {
    '2569': ['Jul', 'Oct'],
    '2570': ['Jan', 'Apr', 'Jul', 'Oct'],
    '2571': ['Jan', 'Apr', 'Jul', 'Oct'],
    '2572': ['Jan', 'Apr'],
}

SKIP_KEYWORDS = ['คลังน้ำมันอยุธยา', 'คลังอยุธยา', 'TLDA', 'อยุธยา']

COL_SECTION = 1
COL_LOCATION = 2
COL_PURPOSE = 3
COL_FREQ = 4
COL_WBGT = 5
COL_WBGT_TWA = 6

ROUND_CONF = {
    '2569': {
        'Jul': {'flag': 7, 'date': 8, 'status': 9},
        'Oct': {'flag': 10, 'date': 11, 'status': 12},
    },
    '2570': {
        'Jan': {'flag': 13}, 'Apr': {'flag': 14},
        'Jul': {'flag': 15}, 'Oct': {'flag': 16},
    },
    '2571': {
        'Jan': {'flag': 17}, 'Apr': {'flag': 18},
        'Jul': {'flag': 19}, 'Oct': {'flag': 20},
    },
    '2572': {
        'Jan': {'flag': 21}, 'Apr': {'flag': 22},
    },
}

ROUND_LABELS = {
    'Jan': 'มกราคม', 'Apr': 'เมษายน',
    'Jul': 'กรกฎาคม', 'Oct': 'ตุลาคม',
}

STATUS_COLORS = {
    'ตรวจแล้ว': '#2ecc71',
    'ส่ง Test Report': '#3498db',
    'อยู่ระหว่างออกผล': '#f39c12',
    'ยกเลิก': '#95a5a6',
    'รอเปิด Permit': '#e67e22',
    'ยังไม่ตรวจ': '#e74c3c',
}

@st.cache_data(ttl=600)
def read_google_sheet_public(sheet_id, sheet_name):
    if not sheet_id or not sheet_name:
        return None, "❌ ไม่พบ Sheet ID หรือชื่อชีต"
    sheet_name_encoded = quote(str(sheet_name))
    url = (f"https://docs.google.com/spreadsheets/d/{sheet_id}"
           f"/gviz/tq?tqx=out:csv&sheet={sheet_name_encoded}")
    try:
        df = pd.read_csv(url, header=None)
        if df is not None and not df.empty:
            return df, f"✅ สำเร็จ: {df.shape[0]} แถว, {df.shape[1]} คอลัมน์"
        else:
            return None, "❌ ข้อมูลว่างเปล่า"
    except Exception as e:
        return None, f"❌ Error: {str(e)}"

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

def convert_to_be_heat(date_val):
    if pd.isna(date_val):
        return ''
    try:
        be_year = date_val.year + 600
        return f'{date_val.day:02d}/{date_val.month:02d}/{be_year}'
    except:
        return ''

def _should_skip(section_str, location_str):
    combined = f"{section_str} {location_str}"
    for kw in SKIP_KEYWORDS:
        if kw in combined:
            return True
    return False

def _detect_data_start(df):
    for i in range(len(df)):
        row = df.iloc[i]
        if len(row) < 3:
            continue
        sec = row.iloc[1]
        loc = row.iloc[2]
        if pd.isna(sec) or pd.isna(loc):
            continue
        sec_s = str(sec).strip()
        loc_s = str(loc).strip()
        if sec_s in ['Section', 'ผู้รับผิดชอบ', '', 'nan', 'None']:
            continue
        if loc_s in ['บริเวณที่ตรวจวัด', '', 'nan', 'None']:
            continue
        return i
    return 4

@st.cache_data
def read_excel_file_heat(file_source, sheet_name=0, is_uploaded=False):
    try:
        if is_uploaded:
            df = pd.read_excel(file_source, sheet_name=sheet_name,
                               header=None, engine='openpyxl')
        else:
            if not os.path.exists(file_source):
                return None, f"ไม่พบไฟล์: {file_source}"
            df = pd.read_excel(file_source, sheet_name=sheet_name,
                               header=None, engine='openpyxl')
        if df is not None and not df.empty:
            return df, f"สำเร็จ: {df.shape[0]} แถว, {df.shape[1]} คอลัมน์"
    except Exception as e:
        return None, f"Error: {str(e)}"
    return None, "ไม่สามารถอ่านไฟล์ได้"

def _extract_freq(val):
    if val is None:
        return 0
    try:
        if pd.isna(val):
            return 0
    except:
        pass
    if isinstance(val, bool):
        return 0
    if isinstance(val, (int, float)):
        try:
            return int(val)
        except:
            return 0
    if isinstance(val, str):
        m = re.search(r'\d+', val)
        if m:
            return int(m.group())
    return 0

def _is_true_flag(val):
    if val is None:
        return False
    try:
        if pd.isna(val):
            return False
    except:
        pass
    if isinstance(val, bool):
        return val is True
    if isinstance(val, (int, float)):
        try:
            return float(val) == 1.0
        except:
            return False
    if isinstance(val, str):
        s = val.strip().upper()
        return s in ['TRUE', 'T', '1', 'Y', 'YES']
    return False

def _has_value(val):
    if val is None:
        return False
    try:
        if pd.isna(val):
            return False
    except:
        pass
    return True

def _is_valid_str(val):
    if val is None:
        return False
    try:
        if pd.isna(val):
            return False
    except:
        pass
    s = str(val).strip()
    return s != '' and s.lower() not in ['nan', 'none', 'nat']

def _parse_date(val):
    if val is None:
        return pd.NaT
    try:
        if pd.isna(val):
            return pd.NaT
    except:
        pass
    try:
        if isinstance(val, pd.Timestamp):
            return val
        if isinstance(val, str):
            for fmt in ['%d-%m-%y', '%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y']:
                try:
                    dt = pd.to_datetime(val, format=fmt)
                    if dt.year < 100:
                        dt = dt.replace(year=dt.year + 2500 - 543)
                    return dt
                except:
                    continue
            return pd.to_datetime(val, errors='coerce')
        if isinstance(val, (int, float)):
            return pd.to_datetime(val, origin='1899-12-30', unit='D')
    except:
        pass
    return pd.NaT

def classify_status(status_text):
    if not status_text or str(status_text).strip() == '':
        return ''

    s_raw = str(status_text)
    s_norm = re.sub(r'\s+', '', s_raw).lower()
    for c in ['\u200b', '\ufeff', '\u00a0', '\u200c', '\u200d']:
        s_norm = s_norm.replace(c, '')

    # "ยกเลิกตรวจ" ให้นับเป็นตรวจแล้ว (ต้องเช็กก่อนกลุ่ม "ยกเลิก")
    if 'ยกเลิกตรวจ' in s_norm:
        return 'ตรวจแล้ว'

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
        'สอ.3', 'สอ3', 'ตรวจแล้ว',
    ]):
        return 'ตรวจแล้ว'

    return ''

# ============================================
# แปลงข้อมูล
# ============================================
@st.cache_data
def transform_data_heat(df_raw):
    if df_raw is None or df_raw.empty:
        return None

    actual_start = _detect_data_start(df_raw)
    records = []
    yearly_summary = []
    skipped_ayutthaya = []
    skipped_empty = []
    skipped_shutdown = 0

    for idx in range(actual_start, len(df_raw)):
        row = df_raw.iloc[idx]
        if row.isna().all():
            continue
        if COL_SECTION >= len(row) or COL_LOCATION >= len(row):
            continue

        section = row.iloc[COL_SECTION]
        location = row.iloc[COL_LOCATION]
        if not _is_valid_str(section) or not _is_valid_str(location):
            continue

        section_str = str(section).strip()
        location_str = str(location).strip()

        if section_str in ['Section', 'ผู้รับผิดชอบ']:
            continue
        if location_str in ['บริเวณที่ตรวจวัด']:
            continue

        if _should_skip(section_str, location_str):
            skipped_ayutthaya.append((idx, section_str, location_str))
            continue

        purpose = row.iloc[COL_PURPOSE] if COL_PURPOSE < len(row) else None
        wbgt = row.iloc[COL_WBGT] if COL_WBGT < len(row) else None
        wbgt_twa = (row.iloc[COL_WBGT_TWA]
                    if COL_WBGT_TWA < len(row) else None)
        freq_raw = row.iloc[COL_FREQ] if COL_FREQ < len(row) else None
        freq = _extract_freq(freq_raw)

        for year_be, rounds_in_year in YEAR_ROUNDS.items():
            total_year = 0
            checked_year = 0
            in_progress_year = 0
            not_checked_year = 0
            waiting_year = 0
            round_details = []

            for round_name in rounds_in_year:
                conf = ROUND_CONF.get(year_be, {}).get(round_name, {})
                if 'flag' not in conf:
                    continue

                flag_pos = conf.get('flag')
                date_pos = conf.get('date')
                status_pos = conf.get('status')

                flag_val = (row.iloc[flag_pos]
                            if flag_pos is not None and flag_pos < len(row)
                            else None)
                date_val = (row.iloc[date_pos]
                            if date_pos is not None and date_pos < len(row)
                            else None)
                status_val = (row.iloc[status_pos]
                              if status_pos is not None and status_pos < len(row)
                              else None)

                if status_pos is not None:
                    status_text_raw = ''
                    if status_val is not None and not pd.isna(status_val):
                        status_text_raw = str(status_val).strip()

                    if (not status_text_raw or
                            status_text_raw.lower() in
                            ['nan', 'none', 'nat', '']):
                        skipped_empty.append(
                            (idx, section_str, location_str,
                             year_be, round_name)
                        )
                        continue

                    final_status = classify_status(status_text_raw)

                    if not final_status:
                        skipped_empty.append(
                            (idx, section_str, location_str,
                             year_be, round_name)
                        )
                        continue

                else:
                    if _has_value(flag_val):
                        is_checked = _is_true_flag(flag_val)
                        if is_checked:
                            final_status = 'ตรวจแล้ว'
                            status_text_raw = '(flag=TRUE)'
                        else:
                            final_status = 'ยังไม่ตรวจ'
                            status_text_raw = '(flag=FALSE)'
                    else:
                        final_status = 'ยังไม่ตรวจ'
                        status_text_raw = '(ไม่มีข้อมูล)'

                # ✅ ✅ ✅ กรอง Shutdown ทิ้งตรงนี้เลย
                if final_status == 'Shutdown':
                    skipped_shutdown += 1
                    continue

                total_year += 1
                if final_status == 'ตรวจแล้ว':
                    checked_year += 1
                elif final_status == 'อยู่ระหว่างออกผล':
                    in_progress_year += 1
                elif final_status == 'ยังไม่ตรวจ':
                    not_checked_year += 1
                elif final_status == 'รอเปิด Permit':
                    waiting_year += 1

                round_details.append({
                    'ปี': year_be, 'รอบ': round_name,
                    'รอบ_ไทย': ROUND_LABELS.get(round_name, round_name),
                    'วันที่': _parse_date(date_val),
                    'สถานะ': final_status,
                    'สถานะงาน_ต้นฉบับ': status_text_raw,
                })

            if total_year == 0:
                continue

            pct = round(checked_year / total_year * 100, 1)

            yearly_summary.append({
                'Section': section_str,
                'บริเวณที่ตรวจวัด': location_str,
                'Monitoring': str(purpose) if pd.notna(purpose) else '',
                'ปี': year_be, 'Frequency': freq,
                'จำนวนที่ต้องตรวจ': total_year,
                'จำนวนตรวจแล้ว': checked_year,
                'จำนวนอยู่ระหว่างออกผล': in_progress_year,
                'จำนวนยังไม่ตรวจ': not_checked_year,
                'จำนวนรอเปิด Permit': waiting_year,
                'เปอร์เซ็นต์': pct,
                'WBGT': wbgt if pd.notna(wbgt) else None,
                'WBGT_TWA': wbgt_twa if pd.notna(wbgt_twa) else None,
                'รายละเอียดรอบ': round_details,
            })

            for rd in round_details:
                records.append({
                    'Section': section_str,
                    'บริเวณที่ตรวจวัด': location_str,
                    'Monitoring': str(purpose) if pd.notna(purpose) else '',
                    'ปี': year_be, 'รอบ': rd['รอบ'],
                    'รอบ_ไทย': rd['รอบ_ไทย'],
                    'วันที่': rd['วันที่'], 'สถานะ': rd['สถานะ'],
                    'Frequency': freq,
                    'สถานะงาน_ต้นฉบับ': rd['สถานะงาน_ต้นฉบับ'],
                    'WBGT': wbgt if pd.notna(wbgt) else None,
                    'WBGT_TWA': wbgt_twa if pd.notna(wbgt_twa) else None,
                })

    df_records = pd.DataFrame(records) if records else None
    df_yearly = pd.DataFrame(yearly_summary) if yearly_summary else None

    if df_records is not None and not df_records.empty:
        df_records = df_records.sort_values(
            ['ปี', 'Section', 'บริเวณที่ตรวจวัด', 'รอบ']
        ).reset_index(drop=True)

    if df_yearly is not None and not df_yearly.empty:
        df_yearly = df_yearly.sort_values(
            ['ปี', 'Section', 'บริเวณที่ตรวจวัด']
        ).reset_index(drop=True)

    return {
        'records': df_records,
        'yearly': df_yearly,
        'debug': {
            'actual_start': actual_start,
            'skipped_ayutthaya': skipped_ayutthaya,
            'skipped_empty_count': len(skipped_empty),
            'skipped_shutdown_count': skipped_shutdown,
        }
    }

# ============================================
# อ่านข้อมูล
# ============================================
df_raw = None
message = ""
source_label = ""

current_source = st.session_state.get('current_source', 'gsheet')
current_sheet = st.session_state.get('current_sheet', SHEET_NAME)

if current_source == 'gsheet':
    df_raw, message = read_google_sheet_public(GSHEET_ID, current_sheet)
    source_label = f"🌐 Google Sheets — {current_sheet}"
elif current_source == 'excel':
    if os.path.exists(DEFAULT_FILE):
        df_raw, message = read_excel_file_heat(DEFAULT_FILE, current_sheet)
        source_label = f"📁 {DEFAULT_FILE}"
    else:
        st.error(f"❌ ไม่พบไฟล์: {DEFAULT_FILE}")
        st.stop()
elif current_source == 'upload':
    uploaded = st.session_state.get('uploaded_file')
    if uploaded:
        df_raw, message = read_excel_file_heat(
            uploaded, current_sheet, is_uploaded=True
        )
        source_label = f"📤 {uploaded.name}"
    else:
        st.info("💡 กรุณาอัปโหลดไฟล์ Excel ใน Sidebar")
        st.stop()

with st.sidebar:
    if df_raw is None:
        st.error(message)
        st.stop()
    else:
        st.success(message)

with st.sidebar:
    data = transform_data_heat(df_raw)
    if data is None or data.get('records') is None or data['records'].empty:
        st.error("❌ ไม่พบข้อมูลที่สามารถแปลงได้")
        st.stop()
    else:
        st.success(f"✅ แปลงข้อมูลสำเร็จ: {len(data['records'])} รายการ")

df_records = data['records']
df_yearly = data['yearly']

st.sidebar.caption(f"📊 {source_label}")

# ✅ Debug
with st.sidebar.expander("🔍 Debug", expanded=False):
    st.write(f"**ข้ามเพราะ status ว่าง:** "
             f"{data['debug']['skipped_empty_count']} records")
    st.write(f"**ข้ามเพราะคลังอยุธยา:** "
             f"{len(data['debug']['skipped_ayutthaya'])} records")
    st.write(f"**ข้ามเพราะ Shutdown:** "
             f"{data['debug'].get('skipped_shutdown_count', 0)} records")

    if not df_records.empty:
        st.write("**สถานะที่ map ได้:**")
        st.write(df_records['สถานะ'].value_counts())
        st.write("**นับตามปี × รอบ:**")
        p = df_records.groupby(['ปี', 'รอบ']).size().unstack(fill_value=0)
        st.write(p)
        st.write("**นับตามปี × สถานะ:**")
        p2 = df_records.groupby(['ปี', 'สถานะ']).size().unstack(fill_value=0)
        st.write(p2)


# ============================================
# ตัวกรอง
# ============================================
st.sidebar.subheader("📊 ตัวกรองข้อมูล")


def on_section_change():
    for key in ['heat_location', 'heat_status']:
        if key in st.session_state:
            del st.session_state[key]


all_sections = sorted(df_yearly['Section'].unique())
if 'heat_section' not in st.session_state:
    st.session_state['heat_section'] = all_sections

selected_section = st.sidebar.multiselect(
    "เลือก Section", options=all_sections,
    key="heat_section", on_change=on_section_change
)

loc_source = (df_yearly[df_yearly['Section'].isin(selected_section)]
              if selected_section else df_yearly)
location_options = sorted(loc_source['บริเวณที่ตรวจวัด'].unique())

if 'heat_location' not in st.session_state:
    st.session_state['heat_location'] = location_options

selected_locations = st.sidebar.multiselect(
    "เลือกบริเวณที่ตรวจวัด", options=location_options,
    key="heat_location"
)

status_options = sorted(df_records['สถานะ'].unique())
if 'heat_status' not in st.session_state:
    st.session_state['heat_status'] = status_options

selected_statuses = st.sidebar.multiselect(
    "เลือกสถานะ", options=status_options, key="heat_status"
)


def _filter_common(df):
    if df is None or df.empty:
        return df
    f = df.copy()
    if selected_section:
        f = f[f['Section'].isin(selected_section)]
    if selected_locations:
        f = f[f['บริเวณที่ตรวจวัด'].isin(selected_locations)]
    return f


# ============================================
# MAIN DASHBOARD
# ============================================

tab_overview, tab_2569, tab_2570, tab_2571, tab_2572 = st.tabs([
    "📊 ภาพรวมทั้งหมด", "📅 ปี 2569", "📅 ปี 2570",
    "📅 ปี 2571", "📅 ปี 2572",
])


def render_year(year_be, tab, year_rounds):
    with tab:
        yr_yearly = df_yearly[df_yearly['ปี'] == year_be].copy()
        yr_records = df_records[df_records['ปี'] == year_be].copy()
        yr_yearly = _filter_common(yr_yearly)
        yr_records = _filter_common(yr_records)

        if selected_statuses and not yr_records.empty:
            yr_records = yr_records[
                yr_records['สถานะ'].isin(selected_statuses)
            ]

        col1, col2, col3, col4, col5, col6 = st.columns(6)
        with col1:
            st.metric("📋 จุดตรวจ", len(yr_records))
        with col2:
            st.metric("📍 จุด (ไม่ซ้ำ)",
                      yr_records['บริเวณที่ตรวจวัด'].nunique()
                      if not yr_records.empty else 0)
        with col3:
            completed = yr_records[
                yr_records['สถานะ'] == 'ตรวจแล้ว'
            ].shape[0] if not yr_records.empty else 0
            st.metric("✅ ตรวจแล้ว", completed)
        with col4:
            in_progress = yr_records[
                yr_records['สถานะ'] == 'อยู่ระหว่างออกผล'
            ].shape[0] if not yr_records.empty else 0
            st.metric("🔄 ระหว่าง", in_progress)
        with col5:
            waiting = yr_records[
                yr_records['สถานะ'] == 'รอเปิด Permit'
            ].shape[0] if not yr_records.empty else 0
            st.metric("⏳ รอเปิด Permit", waiting)
        with col6:
            total_req = (yr_yearly['จำนวนที่ต้องตรวจ'].sum()
                         if not yr_yearly.empty else 0)
            total_chk = (yr_yearly['จำนวนตรวจแล้ว'].sum()
                         if not yr_yearly.empty else 0)
            pct = round(total_chk / total_req * 100, 1) if total_req > 0 else 0
            st.metric(f"📈 % ปี {year_be}", f"{pct:.1f}%")

        st.markdown('<hr style="margin: 0 auto; width: 80%;">',
                    unsafe_allow_html=True)

        col_left, col_right = st.columns([2, 1])

        with col_left:
            st.subheader("📈 เปอร์เซ็นต์ตาม Section")
            if not yr_yearly.empty:
                by_sec = yr_yearly.groupby('Section').agg({
                    'จำนวนที่ต้องตรวจ': 'sum',
                    'จำนวนตรวจแล้ว': 'sum'
                }).reset_index()
                by_sec['เปอร์เซ็นต์'] = (
                    by_sec['จำนวนตรวจแล้ว'] / by_sec['จำนวนที่ต้องตรวจ'] * 100
                ).round(1).fillna(0)

                fig_sec = px.bar(
                    by_sec, x='Section', y='เปอร์เซ็นต์',
                    text='เปอร์เซ็นต์', color='เปอร์เซ็นต์',
                    color_continuous_scale='Blugrn', range_y=[0, 105]
                )
                fig_sec.update_traces(
                    texttemplate='%{text:.1f}%', textposition='outside'
                )
                fig_sec.update_layout(
                    height=420, xaxis_tickangle=-45,
                    coloraxis_showscale=False
                )
                st.plotly_chart(fig_sec, use_container_width=True,
                                key=f'fig_sec_{year_be}')

        with col_right:
            st.subheader("📋 สถานะ")
            if not yr_records.empty:
                ss = yr_records['สถานะ'].value_counts().reset_index()
                ss.columns = ['สถานะ', 'จำนวน']
                fig_pie = px.pie(
                    ss, values='จำนวน', names='สถานะ',
                    color='สถานะ', color_discrete_map=STATUS_COLORS,
                    hole=0.5
                )
                fig_pie.update_traces(
                    textposition='inside', textinfo='percent+label'
                )
                fig_pie.update_layout(height=420, showlegend=False)
                st.plotly_chart(fig_pie, use_container_width=True,
                                key=f'fig_pie_{year_be}')

        st.subheader(f"📅 สรุปตาม Section — ปี {year_be}")
        if not yr_yearly.empty:
            show_yearly = yr_yearly[[
                'Section', 'บริเวณที่ตรวจวัด', 'Monitoring',
                'จำนวนที่ต้องตรวจ', 'จำนวนตรวจแล้ว',
                'จำนวนอยู่ระหว่างออกผล', 'จำนวนยังไม่ตรวจ',
                'เปอร์เซ็นต์', 'WBGT', 'WBGT_TWA'
            ]].copy()
            show_yearly['เปอร์เซ็นต์'] = show_yearly['เปอร์เซ็นต์'].apply(
                lambda x: f"{x:.1f}%"
            )
            show_yearly = show_yearly.rename(columns={
                'จำนวนที่ต้องตรวจ': 'ต้องตรวจ',
                'จำนวนตรวจแล้ว': 'ตรวจแล้ว',
                'จำนวนอยู่ระหว่างออกผล': 'ระหว่าง',
                'จำนวนยังไม่ตรวจ': 'ยังไม่ตรวจ',
            })
            st.dataframe(show_yearly, use_container_width=True,
                         hide_index=True)

        with st.expander(f"📄 ข้อมูลระดับรอบ ปี {year_be}"):
            if not yr_records.empty:
                dd = yr_records.copy()
                dd['วันที่_เรียง'] = dd['วันที่']
                dd['วันที่'] = dd['วันที่'].apply(convert_to_be_heat)
                dd = dd.sort_values(
                    ['Section', 'วันที่_เรียง', 'บริเวณที่ตรวจวัด']
                ).drop(columns=['วันที่_เรียง'])
                st.dataframe(
                    dd[['Section', 'บริเวณที่ตรวจวัด', 'Monitoring',
                        'รอบ_ไทย', 'วันที่', 'สถานะ',
                        'สถานะงาน_ต้นฉบับ', 'Frequency']].rename(
                        columns={'รอบ_ไทย': 'รอบ'}),
                    use_container_width=True, hide_index=True
                )


with tab_overview:
    filtered_yearly = _filter_common(df_yearly)
    filtered_records = _filter_common(df_records)

    if selected_statuses and not filtered_records.empty:
        filtered_records = filtered_records[
            filtered_records['สถานะ'].isin(selected_statuses)
        ]

    col1, col2, col3, col4, col5, col6 = st.columns(6)
    with col1:
        st.metric("📋 จุดตรวจ (รอบ)", len(filtered_records))
    with col2:
        st.metric("📍 จุด (ไม่ซ้ำ)",
                  filtered_records['บริเวณที่ตรวจวัด'].nunique()
                  if not filtered_records.empty else 0)
    with col3:
        completed = filtered_records[
            filtered_records['สถานะ'] == 'ตรวจแล้ว'
        ].shape[0] if not filtered_records.empty else 0
        st.metric("✅ ตรวจแล้ว", completed)
    with col4:
        in_progress = filtered_records[
            filtered_records['สถานะ'] == 'อยู่ระหว่างออกผล'
        ].shape[0] if not filtered_records.empty else 0
        st.metric("🔄 ระหว่าง", in_progress)
    with col5:
        waiting = filtered_records[
            filtered_records['สถานะ'] == 'รอเปิด Permit'
        ].shape[0] if not filtered_records.empty else 0
        st.metric("⏳ รอเปิด Permit", waiting)
    with col6:
        total_req = (filtered_yearly['จำนวนที่ต้องตรวจ'].sum()
                     if not filtered_yearly.empty else 0)
        total_chk = (filtered_yearly['จำนวนตรวจแล้ว'].sum()
                     if not filtered_yearly.empty else 0)
        pct = round(total_chk / total_req * 100, 1) if total_req > 0 else 0
        st.metric("📈 เปอร์เซ็นต์รวม", f"{pct:.1f}%")

    st.markdown('<hr style="margin: 0 auto; width: 80%;">',
                unsafe_allow_html=True)

    st.subheader("📈 เปอร์เซ็นต์ความคืบหน้า แยกตามปี")
    if not filtered_yearly.empty:
        by_year = filtered_yearly.groupby('ปี').agg({
            'จำนวนที่ต้องตรวจ': 'sum', 'จำนวนตรวจแล้ว': 'sum'
        }).reset_index()
        by_year['เปอร์เซ็นต์'] = (
            by_year['จำนวนตรวจแล้ว'] / by_year['จำนวนที่ต้องตรวจ'] * 100
        ).round(1).fillna(0)

        fig_year = px.bar(
            by_year, x='ปี', y='เปอร์เซ็นต์', text='เปอร์เซ็นต์',
            color='เปอร์เซ็นต์', color_continuous_scale='Blugrn',
            range_y=[0, 105]
        )
        fig_year.update_traces(texttemplate='%{text:.1f}%',
                                textposition='outside')
        fig_year.update_layout(height=400, coloraxis_showscale=False)
        st.plotly_chart(fig_year, use_container_width=True,
                        key='fig_year_overview')

    st.subheader("📊 จำนวนแยกตามปีและสถานะ")
    if not filtered_yearly.empty:
        by_year2 = filtered_yearly.groupby('ปี').agg({
            'จำนวนที่ต้องตรวจ': 'sum',
            'จำนวนตรวจแล้ว': 'sum',
            'จำนวนอยู่ระหว่างออกผล': 'sum',
            'จำนวนรอเปิด Permit': 'sum',
            'จำนวนยังไม่ตรวจ': 'sum',
        }).reset_index()

        by_year_melt = by_year2.melt(
            id_vars='ปี',
            value_vars=['จำนวนตรวจแล้ว', 'จำนวนอยู่ระหว่างออกผล',
                        'จำนวนรอเปิด Permit', 'จำนวนยังไม่ตรวจ'],
            var_name='สถานะ', value_name='จำนวน'
        )
        by_year_melt['สถานะ'] = by_year_melt['สถานะ'].replace({
            'จำนวนตรวจแล้ว': 'ตรวจแล้ว',
            'จำนวนอยู่ระหว่างออกผล': 'อยู่ระหว่างออกผล',
            'จำนวนรอเปิด Permit': 'รอเปิด Permit',
            'จำนวนยังไม่ตรวจ': 'ยังไม่ตรวจ',
        })

        fig_year2 = px.bar(
            by_year_melt, x='ปี', y='จำนวน', color='สถานะ',
            barmode='stack', text='จำนวน',
            color_discrete_map=STATUS_COLORS
        )
        fig_year2.update_traces(textposition='inside')
        fig_year2.update_layout(height=400)
        st.plotly_chart(fig_year2, use_container_width=True,
                        key='fig_year2_overview')

    st.subheader("🗓️ ยอดรวมต่อปี")
    if not filtered_yearly.empty:
        by_year_tbl = filtered_yearly.groupby('ปี').agg({
            'จำนวนที่ต้องตรวจ': 'sum',
            'จำนวนตรวจแล้ว': 'sum',
            'จำนวนอยู่ระหว่างออกผล': 'sum',
            'จำนวนรอเปิด Permit': 'sum',
            'จำนวนยังไม่ตรวจ': 'sum',
            'บริเวณที่ตรวจวัด': 'nunique',
        }).reset_index().rename(columns={
            'จำนวนที่ต้องตรวจ': 'ต้องตรวจ',
            'จำนวนตรวจแล้ว': 'ตรวจแล้ว',
            'จำนวนอยู่ระหว่างออกผล': 'ระหว่าง',
            'จำนวนรอเปิด Permit': 'รอ Permit',
            'จำนวนยังไม่ตรวจ': 'ยังไม่ตรวจ',
            'บริเวณที่ตรวจวัด': 'จำนวนจุด'
        })
        by_year_tbl['เปอร์เซ็นต์'] = (
            by_year_tbl['ตรวจแล้ว'] / by_year_tbl['ต้องตรวจ'] * 100
        ).round(1).apply(lambda x: f"{x:.1f}%")
        st.dataframe(by_year_tbl, use_container_width=True, hide_index=True)


render_year('2569', tab_2569, YEAR_ROUNDS['2569'])
render_year('2570', tab_2570, YEAR_ROUNDS['2570'])
render_year('2571', tab_2571, YEAR_ROUNDS['2571'])
render_year('2572', tab_2572, YEAR_ROUNDS['2572'])


st.markdown('<hr style="margin: 0 auto; width: 80%;">',
            unsafe_allow_html=True)
st.markdown(
    f'<div style="text-align: center; color: #666; padding: 5px 0;">'
    f'📅 อัปเดตล่าสุด: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</div>',
    unsafe_allow_html=True
)
st.markdown(
    f'<div style="text-align: center; color: #666; padding: 5px 0;">'
    f'🌡️ Dashboard ความร้อน v32.0 — ไม่นับ Shutdown</div>',
    unsafe_allow_html=True
)
# ============================================
# FOOTER (โค้ดเดิม)
# ============================================
st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)
# ... โค้ด footer เดิม ...
# ... โค้ด footer เดิม ...

# ✅ เพิ่ม 3 บรรทัดนี้ต่อท้ายสุดเพื่อบันทึกค่าให้หน้า Home (เอาเฉพาะปีล่าสุด)
latest_year = df_yearly['ปี'].max()
latest_df = df_yearly[df_yearly['ปี'] == latest_year]
latest_req = latest_df['จำนวนที่ต้องตรวจ'].sum()
latest_chk = latest_df['จำนวนตรวจแล้ว'].sum()
overall_progress = (latest_chk / latest_req * 100) if latest_req > 0 else 0
st.session_state['heat_progress'] = overall_progress
# ============================================
# FOOTER (โค้ดเดิม)
# ============================================
st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)
# ... โค้ด footer เดิม ...

# ============================================
# FOOTER (โค้ดเดิม)
# ============================================
st.markdown('<hr style="margin: 0 auto; width: 80%;">', unsafe_allow_html=True)
# ... โค้ด footer เดิม ...

# ✅ บันทึกค่าภาพรวมทุกปีลง Session State (เพื่อให้หน้า Home แสดงผล)
total_req = df_yearly['จำนวนที่ต้องตรวจ'].sum()
total_chk = df_yearly['จำนวนตรวจแล้ว'].sum()
overall_progress = (total_chk / total_req * 100) if total_req > 0 else 0
st.session_state['heat_progress'] = overall_progress
# ✅ เพิ่มต่อท้ายสุดของ dashboard ความร้อน (ต่อจาก st.session_state['heat_progress'] = overall_progress)
_by_year = {}
for _y, _g in df_yearly.groupby('ปี'):
    _req = _g['จำนวนที่ต้องตรวจ'].sum()
    _chk = _g['จำนวนตรวจแล้ว'].sum()
    _by_year[str(_y)] = (_chk / _req * 100) if _req > 0 else None
st.session_state['heat_progress_by_year'] = _by_year
