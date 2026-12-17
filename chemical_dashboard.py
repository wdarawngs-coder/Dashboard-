import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import datetime
import requests
import re
from io import StringIO
from urllib.parse import quote
import time


# ============================================
# ✅ Google Sheets Configuration
# ============================================
GSHEET_ID = "1qa_5xlM0VAb7OyDg-tP6gCL875VJtRbLGQDdJEbHP38"
GSHEET_SHEET_NAME = "สารเคมี"      # ชีตเดียว มีข้อมูลทุกปี (ต่อคอลัมน์ไปทางขวา)
GSHEET_GID = "985340998"           # gid ของแท็บ สารเคมี (ดูจาก URL ...edit?gid=XXXX)

# ปีที่ต้องมีแท็บเสมอ (ถ้ายังไม่มีข้อมูลจะแสดงว่า "ไม่มีข้อมูล")
DASHBOARD_YEARS = ['2569', '2570', '2571', '2572']

LOGIC_VERSION = 4   # เพิ่มเลขเมื่อแก้กติกาสถานะ (กันแคชเก่าค้าง)
EMPTY_TEXT = 'ไม่มี'
BLANK_STATUS = 'ไม่มี'   # ช่องว่าง (ไม่ได้ติ๊ก/ไม่มีสถานะ) ไม่นับเป็นงานที่ต้องตรวจ


# ============================================
# Configuration
# ============================================
month_order = {'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4, 'May': 5, 'Jun': 6,
               'Jul': 7, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12}

month_names = {
    'Jan': 'มกราคม', 'Feb': 'กุมภาพันธ์', 'Mar': 'มีนาคม', 'Apr': 'เมษายน',
    'May': 'พฤษภาคม', 'Jun': 'มิถุนายน', 'Jul': 'กรกฎาคม',
    'Aug': 'สิงหาคม', 'Sep': 'กันยายน', 'Oct': 'ตุลาคม',
    'Nov': 'พฤศจิกายน', 'Dec': 'ธันวาคม',
}

# คำที่ใช้จับชื่อรอบจากหัวตาราง (พิมพ์เล็ก) — คำอังกฤษต้องเป็นคำเต็ม
ROUND_KEYWORDS = {
    'Jan': ['jan', 'january', 'ม.ค', 'มกราคม'],
    'Feb': ['feb', 'february', 'ก.พ', 'กุมภาพันธ์'],
    'Mar': ['mar', 'march', 'มี.ค', 'มีนาคม'],
    'Apr': ['apr', 'april', 'เม.ย', 'เมษายน'],
    'May': ['may', 'พ.ค', 'พฤษภาคม'],
    'Jun': ['jun', 'june', 'มิ.ย', 'มิถุนายน'],
    'Jul': ['jul', 'july', 'ก.ค', 'กรกฎาคม'],
    'Aug': ['aug', 'august', 'ส.ค', 'สิงหาคม'],
    'Sep': ['sep', 'sept', 'september', 'ก.ย', 'กันยายน'],
    'Oct': ['oct', 'october', 'ต.ค', 'ตุลาคม'],
    'Nov': ['nov', 'november', 'พ.ย', 'พฤศจิกายน'],
    'Dec': ['dec', 'december', 'ธ.ค', 'ธันวาคม'],
}

# ✅ ตั้งตำแหน่งคอลัมน์เองได้ (ถ้าไม่ว่าง จะใช้ค่านี้แทนการตรวจจับอัตโนมัติ)
# รูปแบบ: 'ปี พ.ศ.': {'รอบ': {'flag': คอลัมน์ติ๊ก, 'date': คอลัมน์วันที่, 'status': คอลัมน์สถานะ}}
# index เริ่มที่ 0 (A=0, B=1, ...) ใส่เฉพาะคอลัมน์ที่มี
ROUND_CONF_MANUAL = {
    # '2569': {
    #     'Jan': {'date': 9, 'status': 11},
    #     'May': {'date': 12, 'status': 14},
    # },
    # '2570': {'Jan': {'flag': 27}},
}

# โครงสร้างเดิม (ไม่มีปี) ใช้เป็น fallback เมื่อตรวจจับปีไม่เจอเลย
LEGACY_YEAR = '2569'
LEGACY_ROUND_CONF = {
    LEGACY_YEAR: {
        'Jan': {'date': 9,  'status': 11},
        'May': {'date': 12, 'status': 14},
        'Aug': {'date': 15, 'status': 17},
        'Sep': {'date': 18, 'status': 20},
        'Oct': {'date': 21, 'status': 23},
        'Nov': {'date': 24, 'status': 26},
    }
}

DATA_START_ROW = 6       # แถวแรกของข้อมูล (แถวก่อนหน้านี้คือหัวตาราง)
COL_CONSULT = 0
COL_SECTION = 1
COL_WORKERS = 2
COL_LOCATION = 3
COL_CHEMICAL = 4
COL_SSO3 = 5
COL_METHOD = 6
COL_PURPOSE = 7
COL_FREQ = 8
HEADER_SKIP_ROWS = 1  # ข้ามแถวที่ 1 ของชีต (ไม่เกี่ยวกับงาน) ตอนอ่านหัวตาราง
FIRST_ROUND_COL = 9      # คอลัมน์ก่อนหน้านี้ไม่ใช่ข้อมูลรอบ

STATUS_COLORS = {
    'ตรวจแล้ว': '#2ecc71',
    'ส่ง Test Report': '#3498db',
    'อยู่ระหว่างออกผล': '#f39c12',
    'Shutdown': '#7f8c8d',
    'ยกเลิก': '#95a5a6',
    'รอเปิด Permit': '#e67e22',
    'ยังไม่ตรวจ': '#e74c3c',
    'ไม่มี': '#d5d8dc',
}

NOT_REQUIRED_STATUSES = ['ยกเลิก', 'Shutdown', 'ไม่มี']

ALL_STATUSES = ['ตรวจแล้ว', 'อยู่ระหว่างออกผล', 'Shutdown',
                'ยกเลิก', 'รอเปิด Permit', 'ไม่มี']

CHECKBOX_CHARS = ['☐', '☑', '✓', '✔', '✗', '✘',
                  '□', '■', '☒', '⊠', '❑', '❒']


# ============================================
# Helper Functions
# ============================================
def col_letter(i):
    s = ''
    i += 1
    while i > 0:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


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
        # ข้อมูลเก็บปีแบบย่อ (เช่น 69) ซึ่งถูกอ่านเป็น 1969 จึงบวก 600
        be_year = date_val.year + 600 if date_val.year < 2400 else date_val.year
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


def show_or_none(val):
    """ช่องว่างแสดงเป็น 'ไม่มี' ตัวเลขลงท้าย .0 ตัดทิ้ง"""
    if is_empty(val):
        return EMPTY_TEXT
    if isinstance(val, (float, np.floating)) and float(val).is_integer():
        return str(int(val))
    return str(val)


def is_bool_like(val):
    if isinstance(val, (bool, np.bool_)):
        return True
    return isinstance(val, str) and val.strip().upper() in ('TRUE', 'FALSE')


def is_true_flag(val):
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    return isinstance(val, str) and val.strip().upper() == 'TRUE'


def is_date_string(text):
    if not isinstance(text, str):
        return False
    t = text.strip()
    return bool(re.match(r'^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$', t)
                or re.match(r'^\d{4}-\d{2}-\d{2}', t))


def try_parse_date(val):
    if is_empty(val) or is_bool_like(val):
        return None
    try:
        if isinstance(val, pd.Timestamp):
            return val
        if isinstance(val, str):
            for fmt in ['%Y-%m-%d %H:%M:%S', '%Y-%m-%d',
                        '%d/%m/%Y', '%d-%m-%Y', '%d/%m/%y', '%d-%m-%y']:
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
    if is_bool_like(val):
        return None

    text = clean_status_text(str(val).strip())
    if not text:
        return None

    if any(c in text for c in CHECKBOX_CHARS):
        return None

    if text.upper() in ['TRUE', 'FALSE', 'T', 'F',
                         'YES', 'NO', 'Y', 'N']:
        return None

    if is_date_string(text):
        return None

    if re.match(r'^\d+(\.\d+)?$', text):
        return None

    if re.match(r'^[A-Z]{2,}\d+/\d+/\d+$', text.strip()):
        return None

    text_norm = re.sub(r'\s+', '', text).lower()

    status_keywords_norm = [
        'report', 'สอ.3', 'สอ3', 'รสส.',
        'ยกเลิก', 'shutdown', 'หยุดเดินเครื่อง',
        'ปิดปรับปรุง', 'permit', 'รอเปิด',
        'อยู่ระหว่าง', 'ตรวจแล้ว', 'งานเลื่อน',
        'ตรวจไม่ได้', 'ไม่มีplant', 'plantแจ้ง',
        'ยังไม่ถึงแผน',
    ]

    if not any(k in text_norm for k in status_keywords_norm):
        return None

    return text


def classify_status(status_text):
    if not status_text or str(status_text).strip() == '':
        return ''

    s_raw = str(status_text)
    s_norm = re.sub(r'\s+', '', s_raw).lower()
    for c in ['​', '﻿', ' ', '‌', '‍']:
        s_norm = s_norm.replace(c, '')

    # สถานะ "ยังไม่ถึงแผนตรวจฯ" ให้คิดว่า "ยังไม่ตรวจ"
    if 'ยังไม่ถึงแผน' in s_norm:
        return 'ยังไม่ตรวจ'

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
# ✅ อ่าน Google Sheets (มีระบบ Retry)
# ============================================
@st.cache_data(ttl=300, show_spinner=False)
def read_google_sheet(sheet_id, sheet_name, gid=None, retries=3):
    """อ่านชีต Google Sheets (สาธารณะ)
    - ถ้ามี gid ใช้ export CSV ก่อน: ได้ค่าตามที่เห็นในชีตครบ รวมหัวตารางในคอลัมน์ช่องติ๊ก
      (gviz จะทิ้งข้อความในคอลัมน์ที่ชนิดข้อมูลเป็น checkbox/วันที่)
    - ถ้า export ไม่ได้ ถอยไปใช้ gviz
    """
    if not sheet_id or not (sheet_name or gid):
        return None, "ไม่พบ Sheet ID หรือชื่อชีต"

    urls = []
    if gid:
        urls.append((
            f"https://docs.google.com/spreadsheets/d/{sheet_id}"
            f"/export?format=csv&gid={gid}", "export"))
    if sheet_name:
        urls.append((
            f"https://docs.google.com/spreadsheets/d/{sheet_id}"
            f"/gviz/tq?tqx=out:csv&sheet={quote(str(sheet_name), safe='')}",
            "gviz"))

    last_err = "ไม่สามารถโหลดข้อมูลได้"
    for url, mode in urls:
        for attempt in range(retries):
            try:
                response = requests.get(url, timeout=30)
                response.raise_for_status()

                content_type = response.headers.get('Content-Type', '')
                head = response.text[:200].strip().lower()
                if ('text/html' in content_type or head.startswith('<!doctype html')
                        or head.startswith('<html')):
                    last_err = f"Sheet '{sheet_name}' ไม่ Public หรือเข้าถึงไม่ได้ ({mode})"
                    break

                df = pd.read_csv(StringIO(response.text), header=None)
                if df is not None and not df.empty:
                    return df, (f"สำเร็จ ({mode}): {df.shape[0]} แถว, "
                                f"{df.shape[1]} คอลัมน์")
                last_err = "ไม่พบข้อมูล"
                break

            except (requests.exceptions.Timeout,
                    requests.exceptions.ConnectionError):
                last_err = "เชื่อมต่อไม่ได้/หมดเวลา"
                if attempt < retries - 1:
                    time.sleep(1)
            except Exception as e:
                last_err = f"Error ({mode}): {str(e)}"
                break

    return None, last_err


# ============================================
# ✅ ตรวจจับคอลัมน์ ปี × รอบ จากหัวตาราง
# ============================================
# คอลัมน์ที่ไม่ใช้ (ช่วงตัวอักษรแบบชีต เช่น ("AA", "AQ")) จะถูกเคลียร์เป็นว่างก่อนตรวจจับ
# ตั้งเป็น None ถ้าไม่ต้องการข้าม
SKIP_COL_RANGE = None


def _col_index(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + (ord(ch) - 64)
    return n - 1


# ช่วงคอลัมน์ของแต่ละปี (ตามชีต) ใช้แทนการอ่านป้ายปีจากหัวตาราง
YEAR_COL_OVERRIDE = {
    2570: ("AA", "AU"),
    2571: ("AV", "BP"),
    2572: ("BQ", "CK"),
}


def override_year(c):
    """ปีที่กำหนดตามช่วงคอลัมน์ (ถ้ามี)"""
    for y, (a, b) in YEAR_COL_OVERRIDE.items():
        if _col_index(a) <= c <= _col_index(b):
            return y
    return None


def blank_skipped_cols(df):
    """เคลียร์คอลัมน์ที่ไม่ใช้ (คงตำแหน่งคอลัมน์เดิมไว้)"""
    if df is None or not SKIP_COL_RANGE:
        return df
    a, b = _col_index(SKIP_COL_RANGE[0]), _col_index(SKIP_COL_RANGE[1])
    df = df.astype(object).copy()
    df.iloc[:, a:min(b + 1, df.shape[1])] = None
    return df


def build_schedule_mask(df_raw):
    """ใช้ช่องติ๊กในช่วงที่ข้าม (SKIP_COL_RANGE) เป็นตัวบอกว่าแถวไหน "มีกำหนดตรวจ" ในรอบนั้น
    ช่องสีดำ (ไม่มีกำหนด) เป็นช่องว่างจริง ส่วนช่องที่มีกล่องติ๊ก (TRUE/FALSE) = มีกำหนด
    คืนค่า {(ปี, รอบ): set ของ index แถวที่มีกำหนด}"""
    if df_raw is None or not SKIP_COL_RANGE:
        return {}
    a, b = _col_index(SKIP_COL_RANGE[0]), _col_index(SKIP_COL_RANGE[1])
    texts = get_header_texts(df_raw, DATA_START_ROW)
    hrows = get_header_rows(df_raw, DATA_START_ROW)
    mask = {}
    covered = set()
    for c in range(max(a, FIRST_ROUND_COL), min(b + 1, df_raw.shape[1])):
        if not texts[c]:
            continue
        y = find_year(texts[c])
        r = find_round_nearest(hrows[c])
        if not y or not r:
            continue
        covered.add((str(y), r))
        col = df_raw.iloc[DATA_START_ROW:, c]
        rows = {i for i, v in zip(col.index, col) if is_bool_like(v)}
        if rows:
            mask.setdefault((str(y), r), set()).update(rows)
    mask[('__covered__', '')] = covered
    return mask


def is_example_row(row):
    """แถวตัวอย่าง (มีคำว่า "ตัวอย่าง" ในเซลล์ใดก็ได้) ไม่นับเป็นข้อมูลจริง"""
    for v in row:
        if not is_empty(v) and 'ตัวอย่าง' in str(v):
            return True
    return False



def find_year(text):
    """หาปี พ.ศ. จากข้อความหัวตาราง รับเฉพาะปีที่สมเหตุสมผล (>= ปีแรกของแผนงาน)
    - เลข 4 หลัก เช่น 2570
    - เลข 2 หลักต้องมีคำว่า "ปี" / "พ.ศ." นำหน้า เช่น "ปี 70" (กันเลขอื่นในหัวตารางหลุดมา)"""
    min_year = int(min(DASHBOARD_YEARS))
    max_year = min_year + 30
    for m in re.finditer(r'(?<!\d)(25[6-9]\d)(?!\d)', text):
        y = int(m.group(1))
        if min_year <= y <= max_year:
            return y
    m = re.search(r'(?:ปี|พ\.ศ\.?)\s*([6-9]\d)(?!\d)', text)
    if m:
        y = 2500 + int(m.group(1))
        if min_year <= y <= max_year:
            return y
    return None


def find_round(text):
    t = text.lower()
    for rname, keys in ROUND_KEYWORDS.items():
        for k in keys:
            if k.isascii():
                # คำอังกฤษต้องเป็นคำเต็ม เช่น "Octave" ไม่นับเป็น "Oct"
                if re.search(r'(?<![a-z])' + k + r'(?![a-z])', t):
                    return rname
            elif k in t:
                return rname
    return None


def col_role_counts(series):
    """นับว่าคอลัมน์นี้มีข้อมูลแบบ status / date / flag อย่างละกี่ช่อง"""
    n_date = n_flag = n_status = 0
    for v in series:
        if is_empty(v):
            continue
        if is_bool_like(v):
            n_flag += 1
        elif isinstance(v, pd.Timestamp) or (
                isinstance(v, str) and is_date_string(v)):
            n_date += 1
        elif isinstance(v, (int, float)):
            continue
        elif try_parse_status(v) is not None:
            n_status += 1
    return {'status': n_status, 'date': n_date, 'flag': n_flag}


def detect_col_role(series):
    counts = col_role_counts(series)
    if sum(counts.values()) == 0:
        return None
    return max(['status', 'date', 'flag'], key=lambda k: counts[k])


def get_header_rows(df_raw, n_header):
    """ข้อความหัวตารางของแต่ละคอลัมน์ แยกรายแถว (เติมค่าจากเซลล์ merge ไปทางขวา)
    คืนค่า list ต่อคอลัมน์ ของ list ข้อความรายแถว (บน -> ล่าง)"""
    n_cols = df_raw.shape[1]
    rows = [[] for _ in range(n_cols)]
    for r in range(HEADER_SKIP_ROWS, min(n_header, len(df_raw))):
        last = ''
        for c in range(n_cols):
            if c >= FIRST_ROUND_COL:
                v = df_raw.iat[r, c]
                if not is_empty(v):
                    last = str(v).strip()
                rows[c].append(last)
            else:
                rows[c].append('')
    return rows


def find_round_nearest(row_texts):
    """เลือกรอบจากแถวหัวตารางที่ใกล้ข้อมูลที่สุดก่อน (ล่างขึ้นบน)
    กันกรณีแถวบนเขียนหลายเดือนแล้วไปบัง เช่น May ถูกอ่านเป็น Jan"""
    for t in reversed(row_texts):
        if t:
            r = find_round(t)
            if r:
                return r
    return None


def get_header_texts(df_raw, n_header):
    """ข้อความหัวตารางของแต่ละคอลัมน์ (เติมค่าจากเซลล์ที่ merge ไปทางขวา)"""
    n_cols = df_raw.shape[1]
    header_texts = [''] * n_cols
    for r in range(HEADER_SKIP_ROWS, min(n_header, len(df_raw))):
        last = ''
        for c in range(FIRST_ROUND_COL, n_cols):
            v = df_raw.iat[r, c]
            if not is_empty(v):
                last = str(v).strip()
            header_texts[c] = (header_texts[c] + ' ' + last).strip()
    return header_texts


def header_debug_df(df_raw):
    """ตารางช่วยดูว่าแต่ละคอลัมน์มีหัวตาราง/ข้อมูลอะไร ตรวจจับเป็นอะไร"""
    texts = get_header_texts(df_raw, DATA_START_ROW)
    hrows = get_header_rows(df_raw, DATA_START_ROW)
    data_part = df_raw.iloc[DATA_START_ROW:]
    rows = []
    for c in range(FIRST_ROUND_COL, df_raw.shape[1]):
        col = data_part.iloc[:, c]
        sample = [str(v) for v in col if not is_empty(v)][:3]
        rows.append({
            'คอลัมน์': f"{col_letter(c)} ({c})",
            'หัวตาราง (รวมทุกแถวหัว)': texts[c],
            'ปีที่จับได้': (override_year(c) or find_year(texts[c])) if texts[c] else None,
            'รอบที่จับได้': find_round_nearest(hrows[c]) if texts[c] else None,
            'ชนิดข้อมูล': detect_col_role(col),
            'จำนวนช่องที่มีค่า': int(col.notna().sum()),
            'ตัวอย่างข้อมูล': ' | '.join(sample),
        })
    return pd.DataFrame(rows)


def build_round_conf(df_raw):
    """คืนค่า ({ปี: {รอบ: {flag/date/status: index}}}, โหมด)"""
    if ROUND_CONF_MANUAL:
        return {str(y): r for y, r in ROUND_CONF_MANUAL.items()}, "manual"

    n_cols = df_raw.shape[1]
    header_texts = get_header_texts(df_raw, DATA_START_ROW)
    header_rows = get_header_rows(df_raw, DATA_START_ROW)

    # ปีเริ่มต้น: อ่านจากหัวเรื่องมุมบนซ้าย (เช่น "... ปี 2569") ใช้กับบล็อกแรกที่ไม่มีป้ายปี
    _title = ' '.join(str(df_raw.iat[r, c]) for r in range(HEADER_SKIP_ROWS, min(3, len(df_raw)))
                      for c in range(min(FIRST_ROUND_COL, df_raw.shape[1]))
                      if not is_empty(df_raw.iat[r, c]))
    _default_year = find_year(_title) or int(DASHBOARD_YEARS[0])

    groups = {}
    last_year = _default_year
    for c in range(FIRST_ROUND_COL, n_cols):
        text = header_texts[c]
        if not text:
            continue
        y = override_year(c) or find_year(text)
        if y is not None:
            last_year = y
        year = y if y is not None else last_year
        rname = find_round_nearest(header_rows[c])
        if year is None or rname is None:
            continue
        groups.setdefault((year, rname), []).append(c)

    conf = {}
    data_part = df_raw.iloc[DATA_START_ROW:]
    for (year, rname), cols in groups.items():
        best = {}   # role -> (count, col)
        for c in cols:
            counts = col_role_counts(data_part.iloc[:, c])
            for role, n in counts.items():
                if n > 0 and (role not in best or n > best[role][0]):
                    best[role] = (n, c)
        conf.setdefault(str(year), {})[rname] = {
            role: c for role, (n, c) in best.items()}

    if any(b for rounds in conf.values() for b in rounds.values()):
        return conf, "auto"

    return LEGACY_ROUND_CONF, "legacy"


def conf_to_df(conf):
    rows = []
    for year in sorted(conf.keys()):
        for rname in sorted(conf[year].keys(),
                            key=lambda x: month_order.get(x, 0)):
            b = conf[year][rname]

            def fmt(k):
                return f"{col_letter(b[k])} ({b[k]})" if k in b else '—'
            rows.append({'ปี': year, 'รอบ': rname,
                         'ช่องติ๊ก (flag)': fmt('flag'),
                         'วันที่ (date)': fmt('date'),
                         'สถานะ (status)': fmt('status')})
    return pd.DataFrame(rows)


def show_raw_preview(df_raw, n_rows=30):
    st.write(f"Shape: {df_raw.shape} | แถวเริ่มข้อมูล = {DATA_START_ROW}")
    preview = df_raw.head(n_rows).copy()
    preview.columns = [f"{col_letter(i)} ({i})"
                       for i in range(preview.shape[1])]
    st.dataframe(preview.astype(str), use_container_width=True)


# ============================================
# แปลงข้อมูล: Wide → Long
# ============================================
@st.cache_data(show_spinner=False)
def transform_data_chem(df_raw, round_conf, sched=None, logic_ver=0):
    # logic_ver: เปลี่ยนเลขนี้เมื่อแก้กติกาสถานะ เพื่อล้างแคชเก่าอัตโนมัติ
    sched = sched or {}
    _covered = sched.get(('__covered__', ''), set())

    def scheduled_rows(year_key, round_name):
        """แถวที่มีกำหนดตรวจ: ใช้กล่องติ๊กของปีนั้น ถ้าตารางติ๊กของปีนั้นไม่มีรอบนี้
        (เช่น ตารางติ๊กไม่ครอบคลุม) ให้ใช้กำหนดของรอบเดียวกันจากปีที่ใกล้ที่สุดแทน"""
        key = (str(year_key), round_name)
        if key in _covered:
            return sched.get(key, ())
        others = [(abs(int(k[0]) - int(year_key)), k) for k in sched
                  if k[1] == round_name and k[0].isdigit()]
        if others:
            return sched[min(others)[1]]
        return ()

    if df_raw is None or df_raw.empty or not round_conf:
        return None

    records = []
    n_cols = df_raw.shape[1]

    def cell(row, pos):
        if pos is None or pos < 0 or pos >= n_cols:
            return None
        return row.iloc[pos]

    def find_status(row, base):
        # ลองคอลัมน์ที่กำหนด แล้วเผื่อ +1, -1 (เหมือนโค้ดเดิม)
        if base is None:
            return None
        for off in (0, 1, -1):
            t = try_parse_status(cell(row, base + off))
            if t is not None:
                return t
        return None

    def find_date(row, base):
        if base is None:
            return None
        for off in (0, 1, 2, -1, -2):
            d = try_parse_date(cell(row, base + off))
            if d is not None:
                return d
        return None

    for idx in range(DATA_START_ROW, len(df_raw)):
        row = df_raw.iloc[idx]
        if row.isna().all():
            continue
        if is_example_row(row):
            continue

        consult = cell(row, COL_CONSULT)
        section = cell(row, COL_SECTION)
        workers = cell(row, COL_WORKERS)
        location = cell(row, COL_LOCATION)
        chemical = cell(row, COL_CHEMICAL)
        sso3 = cell(row, COL_SSO3)
        method = cell(row, COL_METHOD)
        purpose = cell(row, COL_PURPOSE)
        frequency = cell(row, COL_FREQ)

        if is_empty(section) or is_empty(location):
            continue

        for year_key in sorted(round_conf.keys()):
            rounds = round_conf[year_key]
            for round_name in sorted(
                    rounds.keys(), key=lambda x: month_order.get(x, 0)):
                conf = rounds[round_name]
                flag_val = cell(row, conf.get('flag'))

                status_text = ''
                final_status = ''

                parsed = find_status(row, conf.get('status'))
                if parsed is not None:
                    status_text = clean_status_text(parsed)
                    final_status = classify_status(status_text)
                elif not is_empty(flag_val) and is_bool_like(flag_val):
                    if is_true_flag(flag_val):
                        final_status = 'ตรวจแล้ว'
                        status_text = '(flag=TRUE)'
                    elif 'status' not in conf:
                        # บล็อกที่มีแต่ช่องติ๊ก: FALSE = ช่องว่าง
                        final_status = BLANK_STATUS
                        status_text = '(ช่องว่าง)'

                if not final_status:
                    if idx in scheduled_rows(year_key, round_name):
                        # รอบนี้มีกำหนดตรวจ (มีกล่องติ๊ก) แต่ยังไม่กรอกสถานะ = ยังไม่ตรวจ
                        final_status = 'ยังไม่ตรวจ'
                        status_text = '(ยังไม่กรอกสถานะ)'
                    else:
                        # ไม่มีกำหนด/ไม่มีสถานะ = ช่องว่าง -> "ไม่มี" (ไม่นับเป็นงานที่ต้องทำ)
                        final_status = BLANK_STATUS
                        status_text = '(ช่องว่าง)'

                d = find_date(row, conf.get('date'))
                if d is None:
                    d = pd.NaT

                records.append({
                    'ปี': str(year_key),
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
                    'วันที่': d,
                    'สถานะ': final_status,
                    'ตรวจแล้ว': final_status == 'ตรวจแล้ว',
                    'สถานะงาน_ต้นฉบับ': status_text,
                    'ลำดับเดือน': month_order.get(round_name, 0),
                    'เดือนไทย': month_names.get(round_name, round_name),
                })

    df_long = pd.DataFrame(records)
    if df_long.empty:
        return None

    df_long = df_long.sort_values(
        ['Section', 'ปี', 'ลำดับเดือน', 'วันที่']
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

# 🔄 ปุ่มรีเฟรชข้อมูล: ล้างแคชแล้วโหลดชีตใหม่ทันที
if st.sidebar.button(
    "🔄 รีเฟรชข้อมูล", key="chem_refresh_btn",
    help="ดึงข้อมูลล่าสุดจาก Google Sheets"):
    st.cache_data.clear()
    st.rerun()
st.sidebar.caption("กดเมื่อแก้ชีตแล้วอยากเห็นผลทันที")

with st.spinner("⏳ กำลังโหลดข้อมูล..."):
    df_raw, message = read_google_sheet(GSHEET_ID, GSHEET_SHEET_NAME, GSHEET_GID)
    sched_mask = build_schedule_mask(df_raw)
    df_raw = blank_skipped_cols(df_raw)

if df_raw is None:
    st.error(f"❌ {message}")
    st.stop()

round_conf, conf_mode = build_round_conf(df_raw)
df_long = transform_data_chem(df_raw, round_conf, sched_mask, logic_ver=LOGIC_VERSION)

if df_long is None or df_long.empty:
    st.error("❌ ไม่พบข้อมูลที่สามารถแปลงได้")
    st.write(f"โหมดตรวจจับคอลัมน์: **{conf_mode}**")
    conf_df = conf_to_df(round_conf)
    if not conf_df.empty:
        st.write("**คอลัมน์ที่ตรวจจับได้:**")
        st.dataframe(conf_df, use_container_width=True, hide_index=True)
    st.write(f"**หัวตารางและข้อมูลของทุกคอลัมน์ (ตั้งแต่คอลัมน์ "
             f"{col_letter(FIRST_ROUND_COL)}):**")
    hdr = header_debug_df(df_raw)
    st.dataframe(hdr[hdr['จำนวนช่องที่มีค่า'] > 0].astype(str),
                 use_container_width=True, hide_index=True)
    st.write("**แถวหัวตาราง (แถว 0-8) เฉพาะคอลัมน์ที่มีข้อความ:**")
    head = df_raw.head(9).copy()
    head.columns = [f"{col_letter(i)} ({i})" for i in range(head.shape[1])]
    head = head.loc[:, head.notna().any()]
    st.dataframe(head.astype(str).T, use_container_width=True)
    st.write("**ข้อมูลดิบ 30 แถวแรก** (ชื่อคอลัมน์ = ตัวอักษร + index):")
    show_raw_preview(df_raw)
    st.info("ถ้าคอลัมน์ที่ตรวจจับไม่ตรง ให้กรอก ROUND_CONF_MANUAL ที่ต้นไฟล์")
    st.stop()

# ---------------------------------------------------------
# หัวข้อ แสดงชื่อ Section ต่อท้ายเมื่อกรอง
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

loaded_years = sorted(df_long['ปี'].unique())
year_label = (f"ปี {loaded_years[0]}" if len(loaded_years) == 1
              else f"ปี {loaded_years[0]}-{loaded_years[-1]}")

st.markdown(f"### 🧪 ตรวจวัดสารเคมี{section_title}")
st.caption(f"ระบบติดตามผลการตรวจวัดสารเคมีในบรรยากาศการทำงาน ({year_label})")


# ============================================
# DEBUG INFO
# ============================================
with st.expander("🔍 Debug Info", expanded=False):
    st.write(f"**Shape:** {df_raw.shape}")
    st.write(f"**โหมดตรวจจับคอลัมน์:** {conf_mode}")

    st.write("**คอลัมน์ที่ตรวจจับได้ (ปี × รอบ):**")
    st.dataframe(conf_to_df(round_conf), use_container_width=True,
                 hide_index=True)

    st.write(f"**หัวตารางและข้อมูลของทุกคอลัมน์ (ตั้งแต่คอลัมน์ "
             f"{col_letter(FIRST_ROUND_COL)}):**")
    st.dataframe(header_debug_df(df_raw).astype(str),
                 use_container_width=True, hide_index=True)

    st.write("**จำนวนรายการแยกตามปี:**")
    st.write(df_long['ปี'].value_counts().sort_index())

    st.write("**ข้อมูลดิบ 30 แถวแรก:**")
    show_raw_preview(df_raw)

    st.write("**สถานะงาน_ต้นฉบับ (ทั้งหมด):**")
    st.write(df_long['สถานะงาน_ต้นฉบับ'].value_counts())

    st.write("**นับตามปี × รอบ × สถานะ:**")
    pivot = df_long.groupby(
        ['ปี', 'รอบ', 'สถานะ']
    ).size().unstack(fill_value=0)
    st.dataframe(pivot, use_container_width=True)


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
# MAIN - ฟังก์ชันแสดงผล (ใช้ซ้ำทุกแท็บ)
# ============================================
def calc_metrics(df):
    """คืนค่า (จุดตรวจ, ความถี่, ตรวจแล้ว, ยังไม่ตรวจ, % ความคืบหน้า, % ยังไม่ถึงกำหนด)"""
    if df is None or df.empty:
        return 0, 0, 0, 0, 0.0, 0.0

    location_count = df['บริเวณที่ตรวจวัด'].nunique()

    freq_num = (df['Frequency'].astype(str).str.extract(r'(\d+)')[0]
                .astype(float).fillna(0))
    freq_total = int(freq_num.max()) if not freq_num.empty else 0

    completed = int(df['สถานะ'].isin(
        ['ตรวจแล้ว', 'ส่ง Test Report']).sum())
    not_checked = int(df['สถานะ'].isin(
        ['รอเปิด Permit', 'อยู่ระหว่างออกผล', 'ยังไม่ตรวจ']).sum())

    total_required = completed + not_checked
    progress = (completed / total_required * 100) if total_required > 0 else 0
    not_yet_due = (not_checked / total_required * 100) if total_required > 0 else 0
    return (location_count, freq_total, completed, not_checked,
            progress, not_yet_due)


HR = '<hr style="margin: 0 auto; width: 80%;">'


def render_dashboard(df, kp):
    """แสดง metric + กราฟ + ตาราง จากข้อมูล df (kp = prefix กันคีย์ซ้ำระหว่างแท็บ)"""
    if df is None or df.empty:
        if kp != 'all' and kp[1:] not in set(df_long['ปี']):
            st.info(f"💡 ไม่มีข้อมูลปี {kp[1:]} ในชีต")
        else:
            st.info("💡 ไม่มีข้อมูลในส่วนนี้ (ตามตัวกรองที่เลือก)")
        return

    (location_count, freq_total, completed, not_checked,
     progress, not_yet_due) = calc_metrics(df)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("📍 จำนวนจุดตรวจ/ครั้ง", location_count)
    with col2:
        st.metric("⏱️ ความถี่ในการตรวจ (ครั้ง/ปี)", freq_total)
    with col3:
        st.metric("✅ ตรวจแล้ว", completed)

    st.markdown("<br>", unsafe_allow_html=True)

    col4, col5, col6 = st.columns(3)
    with col4:
        st.metric("⏳ ยังไม่ตรวจ", not_checked)
    with col5:
        st.metric("📈 ความคืบหน้า", f"{progress:.1f}%")
    with col6:
        st.metric("📅 ยังไม่ถึงกำหนดตรวจ", f"{not_yet_due:.1f}%")

    st.markdown(HR, unsafe_allow_html=True)

    # ถ้าทุกรายการเป็น "ไม่มี" (เช่น ยังไม่ถึงแผนตรวจฯ) จะไม่มีอะไรให้วาดกราฟ
    if (df['สถานะ'] != BLANK_STATUS).sum() == 0:
        st.info("💡 ยังไม่มีงานที่ต้องตรวจในส่วนนี้ (ทุกรายการเป็น \"ไม่มี\" / ยังไม่ถึงแผนตรวจฯ) จึงยังไม่มีกราฟสถานะ")
        return

    # ---------- กราฟ: แยกตามปี (เฉพาะภาพรวม) ----------
    if kp == 'all' and df['ปี'].nunique() > 1:
        st.subheader("📅 ความคืบหน้าแยกตามปี")
        by_year = df[df['สถานะ'] != BLANK_STATUS].groupby(['ปี', 'สถานะ']).size().reset_index(name='จำนวน')
        fig_y = px.bar(
            by_year, x='ปี', y='จำนวน', color='สถานะ',
            barmode='stack', text='จำนวน',
            color_discrete_map=STATUS_COLORS,
            title='จำนวนการตรวจแยกตามปีและสถานะ'
        )
        fig_y.update_traces(textposition='inside')
        fig_y.update_xaxes(type='category',
                       categoryorder='array',
                       categoryarray=sorted(by_year['ปี'].unique()))
        fig_y.update_layout(title_x=0.5, height=400)
        st.plotly_chart(fig_y, use_container_width=True, key=f'{kp}_fig_year')
        st.markdown(HR, unsafe_allow_html=True)

    # ---------- กราฟ 1: ตามรอบ ----------
    st.subheader("📊 สถานะการตรวจวัดแยกตามรอบ")
    status_by_round = df[df['สถานะ'] != BLANK_STATUS].groupby(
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
        category_orders={'รอบ': [r for r in month_order
                                 if r in set(status_by_round['รอบ'])]}
    )
    fig1.update_traces(textposition='outside')
    fig1.update_layout(title_x=0.5, height=400)
    st.plotly_chart(fig1, use_container_width=True, key=f'{kp}_fig1')

    st.markdown(HR, unsafe_allow_html=True)

    # ---------- กราฟ 2: สารเคมี ----------
    st.subheader("🧪 สารเคมีที่ตรวจวัดทั้งหมด")
    chemical_counts = df['รายการสารเคมี'].replace('', EMPTY_TEXT) \
        .value_counts().reset_index()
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
    st.plotly_chart(fig2, use_container_width=True, key=f'{kp}_fig2')

    st.markdown(HR, unsafe_allow_html=True)

    # ---------- กราฟ 3: ตาม Section ----------
    st.subheader("🏭 สถานะการตรวจแยกตาม Section")
    section_status = df[df['สถานะ'] != BLANK_STATUS].groupby(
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
    fig3.update_xaxes(type='category')
    fig3.update_layout(title_x=0.5, height=500,
                       xaxis_tickangle=-45, width=chart_width)
    st.plotly_chart(fig3, use_container_width=False, key=f'{kp}_fig3')

    st.markdown(HR, unsafe_allow_html=True)

    # ---------- ตารางสรุปตาม Section ----------
    st.subheader("📍 รายละเอียดการตรวจวัดแยกตาม Section")
    summary_section = df.groupby(['Section']).agg({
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
        - summary_section['ไม่มี_นับ']
    )

    summary_section['เปอร์เซ็นต์ความคืบหน้า'] = (
        summary_section.apply(
            lambda r: (r['ตรวจแล้ว_นับ'] / r['งานที่ต้องทำ_calc'] * 100)
            if r['งานที่ต้องทำ_calc'] > 0 else 0,
            axis=1
        )
    ).round(1).astype(str) + '%'

    summary_section = summary_section.sort_values(['Section'])
    summary_section['Consult'] = summary_section['Consult'].apply(show_or_none)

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

    st.markdown(HR, unsafe_allow_html=True)

    # ---------- สรุปสถานะ ----------
    st.subheader("📋 สรุปสถานะทั้งหมด")
    status_summary = df.loc[df['สถานะ'] != BLANK_STATUS, 'สถานะ'].value_counts().reset_index()
    status_summary.columns = ['สถานะ', 'จำนวน']

    pcol1, pcol2 = st.columns([2, 1])
    with pcol1:
        fig5 = px.pie(
            status_summary, values='จำนวน', names='สถานะ',
            title='สัดส่วนสถานะการตรวจวัด',
            color='สถานะ',
            color_discrete_map=STATUS_COLORS
        )
        fig5.update_layout(title_x=0.5, height=350)
        st.plotly_chart(fig5, use_container_width=True, key=f'{kp}_fig5')
    with pcol2:
        st.dataframe(status_summary, use_container_width=True,
                     hide_index=True)

    st.markdown(HR, unsafe_allow_html=True)

    # ---------- ข้อมูลทั้งหมด ----------
    st.subheader("📄 ข้อมูลทั้งหมด")
    display_df = df.copy()
    display_df['วันที่_เรียง'] = display_df['วันที่']
    display_df['วันที่'] = display_df['วันที่'].apply(convert_to_be)

    text_cols = ['Consult', 'Section', 'บริเวณที่ตรวจวัด',
                 'รายการสารเคมี', 'Method', 'Frequency', 'สถานะ']
    for col in text_cols:
        display_df[col] = display_df[col].apply(clean_status_text)

    display_df = display_df.sort_values(
        ['Section', 'ปี', 'วันที่_เรียง', 'บริเวณที่ตรวจวัด']
    ).drop(columns=['วันที่_เรียง'])

    table_cols = ['ปี', 'Consult', 'Section', 'บริเวณที่ตรวจวัด',
                  'รายการสารเคมี', 'Method', 'Frequency', 'รอบ', 'วันที่',
                  'สถานะ', 'สถานะงาน_ต้นฉบับ']
    display_df = display_df[table_cols].copy()
    for c in ['Consult', 'รายการสารเคมี', 'Method', 'Frequency',
              'วันที่', 'สถานะงาน_ต้นฉบับ']:
        display_df[c] = display_df[c].apply(show_or_none)

    st.dataframe(display_df, use_container_width=True, hide_index=True)


# ============================================
# แท็บ: ภาพรวม + รายปี
# ============================================
if filtered_df.empty:
    st.warning("⚠️ ไม่มีข้อมูล — กรุณาเลือกตัวกรอง")

year_list = sorted(set(DASHBOARD_YEARS) | set(df_long['ปี'].unique()))
tabs = st.tabs(["📊 ภาพรวมทั้งหมด"] + [f"📅 ปี {y}" for y in year_list])

with tabs[0]:
    render_dashboard(filtered_df, 'all')

for tab, y in zip(tabs[1:], year_list):
    with tab:
        render_dashboard(filtered_df[filtered_df['ปี'] == y], f'y{y}')

# ค่าความคืบหน้ารวมทุกปี (ตามตัวกรอง) ส่งให้หน้า Home
progress_pct = calc_metrics(filtered_df)[4]


# ============================================
# FOOTER
# ============================================
st.markdown(HR, unsafe_allow_html=True)

now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

st.markdown(
    f'<div style="text-align: center; color: #666; padding: 5px 0;">'
    f'📅 อัปเดตล่าสุด: {now_str}</div>',
    unsafe_allow_html=True
)

st.markdown(
    f'<div style="text-align: center; color: #666; padding: 5px 0;">'
    f'🧪 Dashboard สารเคมี v42.0 ({year_label})</div>',
    unsafe_allow_html=True
)

# ✅ บันทึกค่าให้หน้า Home
st.session_state['chem_progress'] = progress_pct
# % ความคืบหน้ารายปี ให้หน้า Home (None = ไม่มีข้อมูลปีนั้น)
_progress_by_year = {}
for _y in year_list:
    _m = calc_metrics(filtered_df[filtered_df['ปี'] == _y])
    _progress_by_year[_y] = _m[4] if (_m[2] + _m[3]) > 0 else None
st.session_state['chem_progress_by_year'] = _progress_by_year
