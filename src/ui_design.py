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
    .st-key-navigation [role="radiogroup"] label{position:relative;padding-right:29px}
    .st-key-navigation [role="radiogroup"] label::after{content:"›";position:absolute;right:9px;top:50%;transform:translateY(-50%);color:#93C5FD}
    .st-key-navigation label:hover{background:#1E293B}
    .st-key-navigation label:has(input:checked){background:#1E3A5F;border-color:#3B82F6}
    .st-key-navigation label:focus-within{outline:2px solid #93C5FD;outline-offset:2px}
    .st-key-login_panel{background:#FFFFFF;border-radius:16px;padding:28px;min-height:auto}
    [class*="st-key-kpi_"],[class*="st-key-ui_card_"]{background:#FFFFFF;border-radius:10px}
    .st-key-movement_form,.st-key-product_form,.st-key-user_form,[class*="st-key-catalog_form_"]{background:#FFFFFF;border-radius:10px}
    </style>""")


def brand():
    st.html(
        '<div class="retail-brand"><div class="retail-brand-mark" aria-hidden="true">R</div><div><div class="retail-brand-name">Retail AI</div><div class="retail-brand-caption">INVENTORY INTELLIGENCE</div></div></div>'
    )


def page_header(title, icon, store):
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
