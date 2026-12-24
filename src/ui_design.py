"""Enterprise presentation tokens. No database, authorization or policy logic."""

from pathlib import Path

import streamlit as st


def apply_theme():
    """Load shared styles once per rendering pass, including navigation icons."""
    st.html(Path(__file__).resolve().parents[1] / "retail_enterprise_ui.css")


def brand():
    st.html(
        '<div class="retail-brand" translate="no"><div class="retail-brand-mark" aria-hidden="true">R</div><div><div class="retail-brand-name">Retail AI</div><div class="retail-brand-caption">QUẢN LÝ TỒN KHO</div></div></div>'
    )


def page_header(title, icon, store, latest):
    with st.container(key="page_heading", gap="xsmall"):
        st.title(
            "Sản phẩm & tồn kho" if title == "Sản phẩm và tồn kho" else title,
            anchor=False,
            icon=f":material/{icon}:",
        )
        st.caption(f"{store or 'Toàn hệ thống'} · Lịch sử đến {latest} · Kho demo")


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
