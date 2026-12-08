"""Enterprise presentation tokens. No database, authorization or policy logic."""

import streamlit as st

PALETTE = {
    "navy": "#0F172A",
    "blue": "#2563EB",
    "teal": "#0D9488",
    "canvas": "#F1F5F9",
    "card": "#FFFFFF",
    "border": "#E2E8F0",
    "text": "#0F172A",
    "muted": "#64748B",
    "success": "#059669",
    "warning": "#D97706",
    "danger": "#DC2626",
}


def apply_theme():
    """Scope optional CSS to authored markup and public widget-key classes."""
    st.html("""<style>
    .retail-brand{display:flex;gap:12px;align-items:center;padding:4px 0 16px}
    .retail-brand-mark{display:grid;place-items:center;background:#2563EB;border-radius:10px;width:40px;height:40px;color:white;font-weight:800;font-size:23px}
    .retail-brand-name{color:#FFFFFF;font-size:20px;font-weight:700;line-height:1.2}
    .retail-brand-caption{font-size:10px;letter-spacing:.1em;color:#CBD5E1;margin-top:5px}
    .st-key-navigation label{border:1px solid transparent;border-radius:8px;padding:7px 8px;margin:2px 0;width:100%;box-sizing:border-box}
    .st-key-navigation label:hover{background:#1E293B}
    .st-key-navigation label:has(input:checked){background:#1E3A5F;border-color:#3B82F6}
    .st-key-navigation label:focus-within{outline:2px solid #93C5FD;outline-offset:2px}
    .st-key-login_panel{background:#FFFFFF;border-radius:16px;padding:28px;min-height:490px}
    .st-key-login_shell{min-height:calc(100dvh - 8rem);display:flex;flex-direction:column;justify-content:center}
    [class*="st-key-kpi_"],[class*="st-key-ui_card_"]{background:#FFFFFF;border-radius:10px}
    .st-key-movement_form,.st-key-product_form,.st-key-user_form,[class*="st-key-catalog_form_"]{background:#FFFFFF;border-radius:10px}
    .retail-hero{background:#0F172A;border-radius:16px;color:white;padding:38px;min-height:490px;box-sizing:border-box}
    .retail-hero h1{color:#FFFFFF;font-size:clamp(30px,3vw,44px);line-height:1.18;letter-spacing:-.035em;margin:25px 0 20px;padding:0}
    .retail-hero p{color:#CBD5E1;font-size:16px;line-height:1.65;max-width:520px}
    .retail-eyebrow{font-size:11px;letter-spacing:.12em;color:#99F6E4;font-weight:700}
    .retail-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:30px 0}
    .retail-stat{border:1px solid #334155;border-radius:10px;padding:16px 12px}
    .retail-stat strong{display:block;color:#FFFFFF;font-size:27px;font-variant-numeric:tabular-nums}
    .retail-stat span{font-size:12px;color:#CBD5E1}
    .retail-foot{border-top:1px solid #334155;padding-top:18px;color:#CBD5E1;font-size:12px;line-height:1.7}
    @media(max-width:768px){.retail-hero{min-height:auto;padding:25px}.st-key-login_panel{min-height:auto;padding:20px}.retail-stat{padding:10px}.retail-stat strong{font-size:22px}}
    </style>""")


def brand():
    st.html(
        '<div class="retail-brand"><div class="retail-brand-mark" aria-hidden="true">R</div><div><div class="retail-brand-name">Retail AI</div><div class="retail-brand-caption">INVENTORY INTELLIGENCE</div></div></div>'
    )


def login_hero():
    st.html("""<section class="retail-hero" aria-label="Retail AI Inventory">
    <div class="retail-eyebrow">RETAIL MANAGEMENT &amp; INTELLIGENCE</div>
    <h1>Hiểu lượng bán.<br>Chủ động tồn kho.</h1>
    <p>Một không gian làm việc cho hàng hóa, vận hành kho và phân tích dự báo bán lẻ.</p>
    <div class="retail-stats">
      <div class="retail-stat"><strong>2.326</strong><span>SKU trong dữ liệu</span></div>
      <div class="retail-stat"><strong>40</strong><span>Cửa hàng</span></div>
      <div class="retail-stat"><strong>100</strong><span>SKU thực nghiệm</span></div>
    </div>
    <div class="retail-foot">Moving Average · Random Forest · LightGBM<br>Dự báo 7 / 14 / 30 ngày · Dữ liệu đến 24/04/2026</div>
    </section>""")


def page_header(title, icon, store):
    st.caption("RETAIL AI  /  KHÔNG GIAN LÀM VIỆC")
    st.title(title, icon=f":material/{icon}:")
    st.caption(
        f"{'Toàn hệ thống' if store is None else store} · Lịch sử đến 24/04/2026 · Tồn vận hành demo"
    )


def section(label, description=None):
    st.subheader(label)
    if description:
        st.caption(description)


def metric_row(items, group):
    for number, (column, (label, value)) in enumerate(
        zip(st.columns(len(items)), items)
    ):
        with column.container(border=True, key=f"kpi_{group}_{number}"):
            st.metric(label, value)


def status_style(value):
    """Colors supplement the existing Vietnamese state labels."""
    if value in ("Cao", "Hết hàng", "Từ chối"):
        return "background-color:#FEF2F2;color:#991B1B;font-weight:600"
    if value in ("Trung bình", "Chờ duyệt", "Cần kiểm tra", "Hàng chậm bán"):
        return "background-color:#FFFBEB;color:#92400E;font-weight:600"
    if value in ("Thấp", "Còn hàng", "Đã duyệt"):
        return "background-color:#ECFDF5;color:#065F46;font-weight:600"
    if value in ("Chưa đánh giá", "Chưa biết tồn", "Chưa gắn kho", "Ngừng kinh doanh"):
        return "background-color:#F1F5F9;color:#475569"
    return ""
