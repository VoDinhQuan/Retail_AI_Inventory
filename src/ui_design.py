"""Enterprise presentation tokens. No database, authorization or policy logic."""

from pathlib import Path
from html import escape

import streamlit as st


def apply_theme():
    """Load shared styles once per rendering pass, including navigation icons."""
    st.html(Path(__file__).resolve().parents[1] / "retail_enterprise_ui.css")


def brand():
    st.html("""
    <div class="ri-brand" translate="no">
      <div><strong>Retail <span>AI</span></strong><small>Quản lý tồn kho</small></div>
    </div>
    """)


def account(user, manager):
    role = "Quản lý" if manager else "Nhân viên"
    st.html(f"""<div class="ri-account">
        <span aria-hidden="true">{escape(user[:1].upper())}</span>
        <div><strong>{escape(user)}</strong><small>{role}</small></div>
    </div>""")


def page_header(title, store, latest, *, period=False):
    """Leave the sales period beside the title on the overview only."""
    with st.container(key="page_heading", gap="xsmall"):
        left, right = st.columns([2.4, 1], vertical_alignment="center")
        with left:
            st.title(
                "Sản phẩm & tồn kho" if title == "Sản phẩm và tồn kho" else title,
                anchor=False,
            )
            st.html(f"""<div class="ri-context">
              <span>{escape(store)}</span><span>Lịch sử đến {escape(latest)}</span>
              <span class="ri-demo">Kho demo</span></div>""")
        if period:
            return right
    return None


def stock_preview(warehouse, pid, before, after):
    """A compact preview for one line, including both legs of a transfer."""
    color = "loss" if after < before else "gain" if after > before else "same"
    st.html(f"""
    <div class="ri-stock">
      <div class="ri-route"><strong>{escape(warehouse)}</strong><span>{escape(pid)}</span></div>
      <div>Tồn hiện tại <b>{before:,}</b></div>
      <div>Thay đổi <b class="{color}">{after-before:+,}</b></div>
      <div class="ri-total">Tồn sau duyệt <b>{after:,}</b></div>
    </div>
    """)


def section(label, description=None):
    st.subheader(label)
    if description:
        st.caption(description)


def metric_row(items, group, details=()):
    icons = {
        "overview": ("payments", "shopping_bag", "inventory_2", "warning_amber"),
        "products": (
            "category",
            "inventory_2",
            "production_quantity_limits",
            "help_outline",
        ),
        "forecast": ("query_stats", "shopping_bag", "calendar_month"),
    }
    with st.container(key=f"metrics_{group}"):
        columns = st.columns(len(items), gap="small")
        for number, (column, (label, value)) in enumerate(zip(columns, items)):
            with column.container(key=f"kpi_{group}_{number}", gap="xsmall"):
                st.metric(f":material/{icons[group][number]}: {label}", value)
                if details:
                    st.caption(details[number])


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
