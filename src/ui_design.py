"""Enterprise presentation tokens. No database, authorization or policy logic."""

from pathlib import Path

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
    .st-key-login_panel{background:#FFFFFF;border-radius:16px;padding:28px;min-height:auto}
    [class*="st-key-kpi_"],[class*="st-key-ui_card_"]{background:#FFFFFF;border-radius:10px}
    .st-key-movement_form,.st-key-product_form,.st-key-user_form,[class*="st-key-catalog_form_"]{background:#FFFFFF;border-radius:10px}
    .st-key-navigation label:has(input) > div > div:first-child:not([data-testid]){display:none}
    .st-key-navigation label:has(input) > div::before{content:"";width:18px;height:18px;flex:none;background:currentColor;mask:var(--nav-icon) center/contain no-repeat}
    .st-key-navigation label:has(input[value="0"]){--nav-icon:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%2024%2024%22%3E%3Cpath%20d%3D%22M3%203h7v7H3z%20M14%203h7v7h-7z%20M3%2014h7v7H3z%20M14%2014h7v7h-7z%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%222%22%20stroke-linejoin%3D%22round%22/%3E%3C/svg%3E")}
    .st-key-navigation label:has(input[value="1"]){--nav-icon:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%2024%2024%22%3E%3Cpath%20d%3D%22M3%207l9-4%209%204-9%204z%20M3%207v11l9%204%209-4V7%20M12%2011v11%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%222%22%20stroke-linejoin%3D%22round%22/%3E%3C/svg%3E")}
    .st-key-navigation label:has(input[value="2"]){--nav-icon:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%2024%2024%22%3E%3Cpath%20d%3D%22M3%207h17l-4-4%20M21%2017H4l4%204%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%222%22%20stroke-linejoin%3D%22round%22/%3E%3C/svg%3E")}
    .st-key-navigation label:has(input[value="3"]){--nav-icon:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%2024%2024%22%3E%3Cpath%20d%3D%22M2%2017l6-7%205%204%208-10%20M16%204h5v5%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%222%22%20stroke-linejoin%3D%22round%22/%3E%3C/svg%3E")}
    .st-key-navigation label:has(input[value="4"]){--nav-icon:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%2024%2024%22%3E%3Cpath%20d%3D%22M3%206h18%20M3%2012h18%20M3%2018h18%20M7%203v6%20M16%209v6%20M9%2015v6%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%222%22%20stroke-linejoin%3D%22round%22/%3E%3C/svg%3E")}
    .st-key-login_panel{border-top:4px solid #2563EB;margin-top:clamp(16px,8vh,84px)}
    @media(min-width:900px){section[data-testid="stSidebar"]{width:256px;min-width:256px}}
    </style>""")
    st.html(Path(__file__).resolve().parents[1] / "retail_enterprise_ui.css")


def brand():
    st.html(
        '<div class="retail-brand"><div class="retail-brand-mark" aria-hidden="true">R</div><div><div class="retail-brand-name">Retail AI</div><div class="retail-brand-caption">INVENTORY INTELLIGENCE</div></div></div>'
    )


def page_header(title, icon, store, latest):
    st.title(
        "Sản phẩm & tồn kho" if title == "Sản phẩm và tồn kho" else title,
        icon=f":material/{icon}:",
    )
    descriptions = {
        "Sản phẩm và tồn kho": "Theo dõi danh mục sản phẩm và tình trạng hàng hóa tại cửa hàng.",
        "Giao dịch kho": "Lập phiếu, duyệt giao dịch và đối soát sổ kho.",
        "Quản trị": "Quản lý hàng hóa, nhà cung cấp và tài khoản nhân viên.",
        "Dự báo và tối ưu tồn kho": "So sánh dự báo, đánh giá rủi ro và lựa chọn chính sách nhập hàng.",
        "Cảnh báo và đề xuất nhập hàng": "Xem rủi ro và số lượng cần bổ sung theo kho.",
    }
    st.caption(
        descriptions.get(
            title, "Theo dõi doanh thu, lượng bán và sức khỏe hàng tồn kho."
        )
    )
    st.caption(
        f"{'Toàn hệ thống' if store is None else store} · Lịch sử đến {latest} · Tồn vận hành demo"
    )


def section(label, description=None):
    st.subheader(label)
    if description:
        st.caption(description)


def metric_row(items, group):
    for number, (column, (label, value)) in enumerate(
        zip(st.columns(len(items)), items)
    ):
        with column.container(border=False, key=f"kpi_{group}_{number}"):
            icons = (
                ("payments", "point_of_sale", "inventory_2", "warning")
                if group == "overview"
                else ("category", "inventory_2", "production_quantity_limits", "help")
            )
            st.metric(f":material/{icons[number]}: {label}", value)


def status_style(value):
    """Colors supplement the existing Vietnamese state labels."""
    if value == "Tồn dư":
        return "background-color:#EFF6FF;color:#1D4ED8"
    if value in ("Cao", "Hết hàng", "Từ chối"):
        return "background-color:#FEF2F2;color:#991B1B;font-weight:600"
    if value in (
        "Sắp hết hàng",
        "Trung bình",
        "Chờ duyệt",
        "Cần kiểm tra",
        "Hàng chậm bán",
    ):
        return "background-color:#FFFBEB;color:#92400E;font-weight:600"
    if value in ("An toàn", "Thấp", "Còn hàng", "Đã duyệt"):
        return "background-color:#ECFDF5;color:#065F46;font-weight:600"
    if value in (
        "Thiếu dữ liệu",
        "Chưa đánh giá",
        "Chưa biết tồn",
        "Chưa gắn kho",
        "Ngừng kinh doanh",
    ):
        return "background-color:#F1F5F9;color:#475569"
    return ""
