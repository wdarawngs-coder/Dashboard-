import streamlit as st
import plotly.graph_objects as go
from datetime import datetime
from pathlib import Path

def render_home():
    """แสดงหน้า Home / Landing Page"""
    
    # Logo
    BASE_DIR = Path(__file__).parent if '__file__' in dir() else Path.cwd()
    possible_logo_names = ["irpc_logo-Photoroom.png", "irpc_logo-Photoroom.jpg", "irpc_logo.png"]
    logo_path = None
    for name in possible_logo_names:
        p = BASE_DIR / name
        if p.exists():
            logo_path = p
            break
            
    col_l, col_c, col_r = st.columns([2, 1, 2])
    with col_c:
        if logo_path:
            try:
                st.image(str(logo_path), width=250)
            except:
                st.markdown('<div style="text-align:center;font-size:90px;">🏭</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div style="text-align:center;font-size:90px;">🏭</div>', unsafe_allow_html=True)
    
    # Hero Section
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #1f4e79 0%, #2E86AB 50%, #4ECDC4 100%);
        padding: 60px 40px; border-radius: 20px; text-align: center; color: white;
        margin-bottom: 40px; margin-top: 20px; box-shadow: 0 10px 30px rgba(31, 78, 121, 0.3);
    ">
        <h1 style="color: white; font-size: 46px; margin: 0; font-weight: 700; text-shadow: 2px 2px 4px rgba(0,0,0,0.2);">
            Dashboard สุขศาสตร์อุตสาหกรรม
        </h1>
        <h3 style="color: #e8f4f8; font-size: 22px; margin: 20px 0 0 0; font-weight: 400;">
            บริษัท ไออาร์พีซี จำกัด (มหาชน)
        </h3>
        <p style="color: #d4e9f2; font-size: 17px; margin-top: 25px; font-weight: 300;">
            ระบบติดตามและประเมินภาวะแวดล้อมในการทำงานด้านสุขศาสตร์อุตสาหกรรม
        </p>
        <p style="color: #b8dce8; font-size: 15px; margin-top: 8px;">
            แผนงาน ปี 2569 - 2572
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ============================================
    # 📊 Overall Progress (วงกลม + Metrics)
    # ============================================
    st.markdown("""
    <h3 style="text-align: center; color: #1f4e79; font-size: 24px; margin: 40px 0 25px 0;">
        📈 ความคืบหน้ารวมทุกด้าน
    </h3>
    """, unsafe_allow_html=True)

    # ตัวเลือกปี: ทุกปีรวม หรือเลือกดูทีละปี
    YEARS = ['2569', '2570', '2571', '2572']
    CATEGORIES = [
        ('🧪 สารเคมี', 'chem_progress_by_year', '#2E86AB'),
        ('🔊 เสียง', 'noise_progress_by_year', '#f39c12'),
        ('🌡️ ความร้อน', 'heat_progress_by_year', '#e74c3c'),
    ]

    def _get(key, year):
        d = st.session_state.get(key, {}) or {}
        v = d.get(year, d.get(int(year)))
        return None if v is None else float(v)

    def _fmt(v):
        return "—" if v is None else f"{v:.1f}%"

    ALL_LABEL = "ทุกปีรวม"
    year_choice = st.radio(
        "แสดงความคืบหน้าของ:",
        options=[ALL_LABEL] + [f"ปี {y}" for y in YEARS],
        horizontal=True, key="home_year_filter",
    )

    # ดึงค่าที่หน้าอื่นคำนวณไว้แล้ว
    if year_choice == ALL_LABEL:
        chem_p = st.session_state.get('chem_progress', 0)
        noise_p = st.session_state.get('noise_progress', 0)
        heat_p = st.session_state.get('heat_progress', 0)
        vals = [chem_p, noise_p, heat_p]
    else:
        sel_year = year_choice.replace("ปี ", "")
        chem_p = _get('chem_progress_by_year', sel_year)
        noise_p = _get('noise_progress_by_year', sel_year)
        heat_p = _get('heat_progress_by_year', sel_year)
        vals = [chem_p, noise_p, heat_p]

    # เปอร์เซ็นต์รวม = ค่าเฉลี่ยของด้านที่มีข้อมูล
    have = [v for v in vals if v is not None]
    overall_pct = sum(have) / len(have) if have else None
    _pct_for_chart = overall_pct if overall_pct is not None else 0

    # แบ่งคอลัมน์: ซ้าย(กราฟวงกลม) 1 ส่วน, ขวา(รายละเอียด) 2 ส่วน
    col_chart, col_details = st.columns([1, 2])

    with col_chart:
        # สร้างกราฟ Donut Chart
        fig = go.Figure(data=[go.Pie(
            values=[_pct_for_chart, 100 - _pct_for_chart],
            labels=['ความคืบหน้า', 'ยังไม่เสร็จ'],
            hole=0.7,
            marker_colors=['#2ecc71', '#e0e0e0'],
            textinfo='none',
            hoverinfo='label+percent',
            direction='clockwise',
            sort=False
        )])
        
        # ใส่ตัวเลขเปอร์เซ็นต์ตรงกลางวงกลม
        fig.add_annotation(
            text=f"<b>{_fmt(overall_pct)}</b>",
            x=0.5, y=0.5,
            font=dict(size=28, color='#1f4e79'),
            showarrow=False
        )

        fig.update_layout(
            showlegend=False,
            margin=dict(l=10, r=10, t=10, b=10),
            height=280,
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)'
        )
        
        st.plotly_chart(fig, use_container_width=True)
        st.markdown(f"<p style='text-align: center; color: #666; font-weight: bold; margin-top: -15px;'>ความคืบหน้ารวม ({year_choice})</p>", unsafe_allow_html=True)

    with col_details:
        # แสดงรายละเอียดแต่ละด้าน
        st.markdown("<br>", unsafe_allow_html=True)
        st.metric(label="🧪 สารเคมี", value=_fmt(chem_p))
        st.metric(label="🔊 เสียง", value=_fmt(noise_p))
        st.metric(label="🌡️ ความร้อน", value=_fmt(heat_p))

    # ============================================
    # 📅 ความคืบหน้ารายปี
    # ============================================
    st.markdown("""
    <h3 style="text-align: center; color: #1f4e79; font-size: 24px; margin: 50px 0 25px 0;">
        📅 ความคืบหน้าแยกรายปี
    </h3>
    """, unsafe_allow_html=True)

    # การ์ดรายปี: แต่ละปีแสดงรายด้าน + ค่าเฉลี่ย (เฉพาะด้านที่มีข้อมูล)
    year_cols = st.columns(len(YEARS))
    for col, y in zip(year_cols, YEARS):
        vals = [_get(key, y) for _, key, _ in CATEGORIES]
        have = [v for v in vals if v is not None]
        avg = sum(have) / len(have) if have else None
        rows = "".join(
            f'<div style="display:flex; justify-content:space-between; '
            f'padding:4px 0; font-size:15px; color:#333;">'
            f'<span>{name}</span><b>{_fmt(v)}</b></div>'
            for (name, _, _), v in zip(CATEGORIES, vals)
        )
        with col:
            st.markdown(f"""
            <div style="background:#f8f9fa; padding:20px; border-radius:12px;
                        border-top:4px solid #2E86AB; min-height:210px;">
                <div style="text-align:center; font-size:18px; font-weight:700;
                            color:#1f4e79;">ปี {y}</div>
                <div style="text-align:center; font-size:32px; font-weight:700;
                            color:#2ecc71; margin:8px 0 12px 0;">{_fmt(avg)}</div>
                {rows}
            </div>
            """, unsafe_allow_html=True)

    # แจ้งด้านที่ยังไม่ส่งข้อมูลรายปีมา (ยังไม่เปิดหน้านั้น / หน้านั้น error / ยังไม่ได้เพิ่มโค้ด)
    _missing = [name for name, key, _ in CATEGORIES
                if key not in st.session_state]
    if _missing:
        st.warning(
            "ยังไม่ได้รับข้อมูลรายปีจาก: " + ", ".join(_missing) +
            " — ให้เปิดหน้า Dashboard นั้นก่อน 1 ครั้งแล้วกลับมาที่ Home "
            "(ถ้าเปิดแล้วยังขึ้นแบบนี้ แปลว่าหน้านั้นยังมี error หรือยังไม่ได้ใส่โค้ดบันทึกรายปี)"
        )

    st.markdown(
        "<p style='text-align:center; color:#888; font-size:13px; margin-top:12px;'>"
        "ค่าเฉลี่ยของแต่ละปีคิดจากด้านที่มีข้อมูลเท่านั้น • \"—\" = ยังไม่มีข้อมูลปีนั้น"
        "</p>", unsafe_allow_html=True)

    # กราฟเปรียบเทียบ
    fig_year = go.Figure()
    for name, key, color in CATEGORIES:
        ys = [_get(key, y) for y in YEARS]
        fig_year.add_trace(go.Bar(
            x=[f"ปี {y}" for y in YEARS],
            y=[v if v is not None else 0 for v in ys],
            name=name, marker_color=color,
            text=[_fmt(v) for v in ys], textposition='outside',
        ))
    fig_year.update_layout(
        barmode='group', height=380, yaxis=dict(range=[0, 115], title='%'),
        margin=dict(l=10, r=10, t=20, b=10),
        legend=dict(orientation='h', y=-0.15, x=0.5, xanchor='center'),
    )
    st.plotly_chart(fig_year, use_container_width=True)

    st.info("💡 *หมายเหตุ: ตัวเลขจะอัปเดตเมื่อคุณคลิกเข้าไปดูในหน้า Dashboard ของแต่ละหมวดหมู่แล้ว*")

    # ============================================
    # ข้อมูลที่ให้บริการ (3 กล่อง)
    # ============================================
    st.markdown("<br><br>", unsafe_allow_html=True)
    st.markdown("""
    <h3 style="text-align: center; color: #1f4e79; font-size: 24px; margin: 40px 0 25px 0;">
        📋 ข้อมูลที่ให้บริการ
    </h3>
    """, unsafe_allow_html=True)
    
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        st.markdown("""
        <div style="background: #f8f9fa; padding: 25px; border-radius: 12px; text-align: center; border-left: 4px solid #667eea;">
            <div style="font-size: 36px;">📊</div>
            <div style="font-size: 28px; font-weight: 700; color: #1f4e79; margin: 10px 0;">3</div>
            <div style="font-size: 14px; color: #666;">ประเภทการตรวจ</div>
        </div>
        """, unsafe_allow_html=True)
    with col_b:
        st.markdown("""
        <div style="background: #f8f9fa; padding: 25px; border-radius: 12px; text-align: center; border-left: 4px solid #f5576c;">
            <div style="font-size: 36px;">🏭</div>
            <div style="font-size: 28px; font-weight: 700; color: #1f4e79; margin: 10px 0;">34+</div>
            <div style="font-size: 14px; color: #666;">พื้นที่ตรวจวัด</div>
        </div>
        """, unsafe_allow_html=True)
    with col_c:
        st.markdown("""
        <div style="background: #f8f9fa; padding: 25px; border-radius: 12px; text-align: center; border-left: 4px solid #fda085;">
            <div style="font-size: 36px;">📅</div>
            <div style="font-size: 28px; font-weight: 700; color: #1f4e79; margin: 10px 0;">4</div>
            <div style="font-size: 14px; color: #666;">ปีที่ติดตาม</div>
        </div>
        """, unsafe_allow_html=True)
    
    # ============================================
    # วิธีใช้งาน
    # ============================================
    st.markdown("<br><br>", unsafe_allow_html=True)
    st.markdown("""
    <div style="background: #e8f4f8; padding: 35px; border-radius: 15px; border-left: 5px solid #2E86AB; margin-top: 20px;">
        <h3 style="color: #1f4e79; margin-top: 0; font-size: 22px;">💡 วิธีใช้งาน</h3>
        <ol style="color: #333; font-size: 16px; line-height: 2.2; margin: 0; padding-left: 20px;">
            <li><b>เลือก Dashboard</b> ที่ต้องการจากเมนูด้านซ้าย (🧪 สารเคมี / 🔊 เสียง / 🌡️ ความร้อน)</li>
            <li><b>กรองข้อมูล</b> ตาม Section / บริเวณ / สถานะ ที่ต้องการ</li>
            <li><b>ดูกราฟและตาราง</b> เพื่อติดตามความคืบหน้า</li>
        </ol>
    </div>
    """, unsafe_allow_html=True)
    
    # ============================================
    # Footer
    # ============================================
    st.markdown("<br><br>", unsafe_allow_html=True)
    st.markdown(f"""
    <div style="text-align: center; color: #666; padding: 25px 0; border-top: 1px solid #ddd; margin-top: 30px;">
        <p style="margin: 5px 0; font-size: 15px;">🏭 <b>Dashboard สุขศาสตร์อุตสาหกรรม</b></p>
        <p style="margin: 8px 0; font-size: 14px;">บริษัท ไออาร์พีซี จำกัด (มหาชน) — แผนงาน ปี 2569-2572</p>
        <p style="margin: 15px 0 0 0; font-size: 12px; color: #999;">📅 อัปเดตล่าสุด: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}</p>
    </div>
    """, unsafe_allow_html=True)

# ✅ รันเมื่อถูก exec()
render_home()
