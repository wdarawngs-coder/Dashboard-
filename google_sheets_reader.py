"""
Google Sheets Reader — อ่านข้อมูลจาก Google Sheets (Public)
"""
import streamlit as st
import pandas as pd
import re
from urllib.parse import quote


def extract_sheet_id(url_or_id):
    """✅ สกัด Sheet ID จาก URL หรือคืนค่าถ้าเป็น ID อยู่แล้ว"""
    if not url_or_id:
        return None
    url_or_id = str(url_or_id).strip()

    if 'docs.google.com/spreadsheets' in url_or_id:
        match = re.search(r'/d/([a-zA-Z0-9-_]+)', url_or_id)
        if match:
            return match.group(1)

    if len(url_or_id) > 20 and '/' not in url_or_id:
        return url_or_id

    return None


@st.cache_data(ttl=600)
def read_google_sheet_public(sheet_id, sheet_name):
    """✅ อ่านข้อมูลจาก Google Sheets (Public)"""
    if not sheet_id:
        return None, "❌ ไม่พบ Sheet ID"
    if not sheet_name:
        return None, "❌ ไม่พบชื่อชีต"

    sheet_name_encoded = quote(str(sheet_name))
    url = (
        f"https://docs.google.com/spreadsheets/d/{sheet_id}"
        f"/gviz/tq?tqx=out:csv&sheet={sheet_name_encoded}"
    )

    try:
        df = pd.read_csv(url, header=None)
        if df is not None and not df.empty:
            return df, f"✅ สำเร็จ: {df.shape[0]} แถว, {df.shape[1]} คอลัมน์"
        else:
            return None, "❌ ข้อมูลว่างเปล่า"
    except Exception as e:
        error_msg = str(e)
        if '404' in error_msg or 'Not Found' in error_msg:
            return None, "❌ ไม่พบ Sheet — ตรวจสอบชื่อชีต"
        elif '401' in error_msg or '403' in error_msg:
            return None, "❌ ไม่มีสิทธิ์ — ต้องแชร์ Public"
        elif 'No columns' in error_msg or 'EmptyDataError' in error_msg:
            return None, f"❌ ไม่พบชีต '{sheet_name}' หรือชีตว่างเปล่า"
        else:
            return None, f"❌ Error: {error_msg}"