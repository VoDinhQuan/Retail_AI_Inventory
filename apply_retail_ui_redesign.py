"""UI-only redesign for Retail AI Inventory e182125. Dry run by default."""
import argparse
import hashlib
import shutil
from pathlib import Path
from datetime import datetime

EXPECTED = {
    'app.py': '5645cb612ee7aab5a426df306c0a860a9998e374',
    'src/ui_inventory.py': '5d3ded177fe30afb040a43d6025beffef892d531',
    'src/ui_common.py': 'efa7b0be82363fa023884883d2742705fd8f4edc',
    '.streamlit/config.toml': 'a0846c443f097362610d96072882371c6fccf795',
}
DESIGN = '''"""Shared visual styling; no business logic."""
import streamlit as st


def apply_theme():
    st.html("""<style>
    [data-testid="stAppViewContainer"]{background:#f1f5f9;}
    [data-testid="stHeader"]{background:rgba(241,245,249,.97);}
    .stMainBlockContainer{max-width:1600px;padding-top:3.5rem;padding-bottom:2rem;}
    [data-testid="stSidebar"]{border-right:1px solid #26354c;}
    [data-testid="stSidebar"] [role="radiogroup"]{gap:4px;}
    [data-testid="stSidebar"] [role="radiogroup"] label{border:1px solid transparent;border-radius:9px;padding:8px;margin:0;}
    [data-testid="stSidebar"] [role="radiogroup"] label:hover{background:#24364f;}
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:#1e3a60;border-color:#3b82f6;box-shadow:inset 3px 0 #60a5fa;}
    [data-testid="stSidebar"] [role="radiogroup"] label:focus-within{outline:2px solid #93c5fd;outline-offset:2px;}
    [data-testid="stMetric"]{background:white;border-radius:12px;min-height:100px;box-shadow:0 2px 5px #0f172a08;}
    [data-testid="stMetricValue"]{font-weight:700;letter-spacing:-.03em;font-variant-numeric:tabular-nums;}
    [data-testid="stForm"]{background:white;border-radius:14px;padding:1.2rem;}
    [data-testid="stDataFrame"]{border:1px solid #dce4ee;border-radius:10px;overflow:hidden;background:white;}
    [data-testid="stPlotlyChart"],[data-testid="stExpander"]{background:white;border-radius:12px;}
    .retail-brand{display:flex;gap:12px;align-items:center;margin:0 0 16px;}
    .retail-brand-mark{display:grid;place-items:center;background:#2563eb;border-radius:12px;width:42px;height:42px;color:white;font-weight:800;}
    .retail-brand-name{color:#f8fafc;font-size:19px;font-weight:750;}
    .retail-brand-caption{font-size:10px;letter-spacing:.08em;color:#b8c6dc;}
    .retail-hero{background:linear-gradient(145deg,#0f172a,#193a65);border-radius:20px;color:white;padding:clamp(24px,4vw,50px);min-height:390px;}
    .retail-hero h1{color:white!important;font-size:clamp(28px,3.4vw,44px);line-height:1.14;letter-spacing:-.035em;margin:22px 0 16px;padding:0;}
    .retail-hero p{color:#dbeafe;line-height:1.6;}
    .retail-eyebrow{font-size:11px;letter-spacing:.12em;color:#bfdbfe;font-weight:700;}
    .retail-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:28px 0;}
    .retail-stat{border:1px solid #46658c;background:#ffffff0b;border-radius:10px;padding:12px;}
    .retail-stat strong{display:block;color:white;font-size:22px;}
    .retail-stat span{font-size:11px;color:#dbeafe;}
    .retail-foot{border-top:1px solid #46658c;padding-top:16px;color:#bfdbfe;font-size:12px;}
    .retail-section{color:#475569;font-size:12px;letter-spacing:.07em;text-transform:uppercase;font-weight:750;margin:12px 0 3px;}
    @media(max-width:768px){.retail-hero{min-height:auto;padding:24px;}.retail-stat{padding:8px;}.retail-stat strong{font-size:18px;}}
    </style>""")


def brand():
    st.html("""<div class="retail-brand"><div class="retail-brand-mark" aria-hidden="true">R</div><div><div class="retail-brand-name">Retail AI</div><div class="retail-brand-caption">INVENTORY INTELLIGENCE</div></div></div>""")


def login_hero():
    st.html("""<section class="retail-hero"><div class="retail-eyebrow">RETAIL AI / INVENTORY INTELLIGENCE</div><h1>Quản lý tồn kho.<br>Chủ động quyết định.</h1><p>Không gian quản trị hàng hóa, theo dõi vận hành và dự báo lượng bán trong một hệ thống thống nhất.</p><div class="retail-stats"><div class="retail-stat"><strong>2.326</strong><span>SKU toàn hệ thống</span></div><div class="retail-stat"><strong>40</strong><span>Cửa hàng</span></div><div class="retail-stat"><strong>100</strong><span>SKU thực nghiệm</span></div></div><div class="retail-foot">3 phương pháp dự báo · 7 / 14 / 30 ngày<br>Đồ án tốt nghiệp · Dữ liệu đến 24/04/2026</div></section>""")


def section(label):
    from html import escape
    st.html(f'<div class="retail-section">{escape(label)}</div>')
'''


def replace_once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Unexpected source anchor: ' + old[:80])
    return s.replace(old, new, 1)


def transform(original):
    app = original['app.py']
    app = replace_once(app, 'from src.ui_admin import admin', 'from src.ui_admin import admin\nfrom src.ui_design import apply_theme, brand, login_hero')
    app = replace_once(app, 'if not db_path().is_file():', 'apply_theme()\nif not db_path().is_file():')
    start = app.index('        left, right = st.columns([3, 2])')
    end = app.index('        with right:', start)
    app = app[:start] + '        left, right = st.columns([1.3, 1], gap="large", vertical_alignment="center")\n        with left:\n            login_hero()\n' + app[end:]
    app = replace_once(app, '                st.subheader("Đăng nhập hệ thống")', '                st.subheader("Đăng nhập hệ thống")\n                st.caption("Sử dụng tài khoản được cấp để truy cập không gian làm việc.")')
    app = replace_once(app, '        st.title("Retail AI", icon=":material/inventory_2:")\n        st.caption("INVENTORY & ANALYTICS")', '        brand()')
    inv = original['src/ui_inventory.py']
    inv = replace_once(inv, 'from src.reporting import inventory_view, business_totals, alert_view', 'from src.reporting import inventory_view, business_totals, alert_view\nfrom src.ui_design import section')
    inv = replace_once(inv, '    for start in (0, 4):\n        for col, (label, value)', '    for start in (0, 4):\n        section("01 / Hiệu quả kinh doanh · lịch sử" if start == 0 else "02 / Tình trạng tồn kho · demo")\n        for col, (label, value)')
    inv = replace_once(inv, '    st.subheader("Xu hướng doanh thu")', '''    assessed = alerts.risk.isin(["Cao", "Trung bình", "Thấp"]).sum()
    with st.container(border=True):
        st.markdown("**Độ bao phủ đánh giá rủi ro**")
        st.caption(f"{assessed:,}/{len(alerts):,} SKU có mức rủi ro Cao / Trung bình / Thấp; các SKU còn lại không mặc định an toàn.")
        st.progress(float(assessed / len(alerts)) if len(alerts) else 0.0)
    section("03 / Phân tích kinh doanh")
    st.subheader("Xu hướng doanh thu")''')
    inv = replace_once(inv, '    show(frame)\n    categories = ctx.history(', '    with st.expander("Chi tiết doanh thu theo tháng"):\n        show(frame)\n    categories = ctx.history(')
    common = original['src/ui_common.py']
    common = replace_once(common, 'margin=dict(l=12, r=12, t=44, b=12),\n        font=dict(family="Arial", size=13),', 'margin=dict(l=22, r=20, t=55, b=25),\n        paper_bgcolor="#FFFFFF",\n        plot_bgcolor="#FFFFFF",\n        colorway=["#2563EB", "#0D9488", "#D97706", "#7C3AED", "#DC2626", "#64748B"],\n        font=dict(family="Segoe UI, Arial, sans-serif", size=13, color="#334155"),\n        title_font=dict(size=15, color="#0F172A"),')
    common = replace_once(common, '    st.plotly_chart(fig, width="stretch", alt=caption)', '    fig.update_xaxes(gridcolor="#E2E8F0")\n    fig.update_yaxes(gridcolor="#E2E8F0")\n    st.plotly_chart(fig, width="stretch", alt=caption)')
    theme = original['.streamlit/config.toml']
    for old, new in {'#175CD3':'#2563EB','#FFFFFF':'#F1F5F9','#F2F5FA':'#FFFFFF','#172B4D':'#0F172A','#D6DEEA':'#DCE4EE','#10233F':'#0F172A','#1C3556':'#1E293B','#425975':'#334155','baseRadius = "8px"':'baseRadius = "10px"','paddingTop = "1.5rem"':'paddingTop = "1.5rem"'}.items():
        theme = theme.replace(old,new)
    return {'app.py':app,'src/ui_inventory.py':inv,'src/ui_common.py':common,'.streamlit/config.toml':theme,'src/ui_design.py':DESIGN}


def git_blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',default='.')
    p.add_argument('--apply',action='store_true')
    args=p.parse_args()
    root=Path(args.project).resolve()
    originals={}; raws={}
    for rel,sha in EXPECTED.items():
        path=root/rel
        if not path.is_file():
            raise SystemExit(f'Missing {path}. Run inside project root.')
        raw=path.read_bytes(); normal=raw.replace(b'\r\n',b'\n')
        if sha not in (git_blob(raw),git_blob(normal)):
            raise SystemExit(f'{rel} differs from e182125; no files changed. Adapt manually.')
        raws[rel]=raw; originals[rel]=normal.decode('utf-8-sig')
    if (root/'src/ui_design.py').exists():
        raise SystemExit('src/ui_design.py already exists; no files changed.')
    changes=transform(originals)
    for rel,s in changes.items():
        if rel.endswith('.py'): compile(s,rel,'exec')
    print('Source fingerprints and Python syntax verified:', *changes,sep='\n')
    if not args.apply:
        print('Dry run only. Add --apply to write.')
        return
    backup=root/'backups'/('ui_redesign_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    for rel in EXPECTED:
        target=backup/rel; target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(root/rel,target)
    try:
        for rel,s in changes.items():
            raw=raws.get(rel,b'')
            if raw.startswith(b'\xef\xbb\xbf'): s='\ufeff'+s
            if b'\r\n' in raw: s=s.replace('\n','\r\n')
            (root/rel).write_bytes(s.encode('utf8'))
    except Exception:
        for rel in EXPECTED: shutil.copy2(backup/rel,root/rel)
        (root/'src/ui_design.py').unlink(missing_ok=True)
        raise
    print('UI applied. Backup:',backup)
    print('Restart Streamlit and run pytest/browser checks. No database, model, result or Git changes.')


if __name__=='__main__':
    main()
