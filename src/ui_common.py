"""Shared presentation helpers; each session owns its SQLite connection."""

from dataclasses import dataclass
from pathlib import Path
import os
import sqlite3
import pandas as pd
import streamlit as st
from src.operations import actor
from src.database import connect

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"


def db_path():
    return Path(os.environ.get("RETAIL_DB", str(ROOT / "data/demo.db"))).resolve()


@st.cache_data(ttl=300, max_entries=64, show_spinner=False)
def historical(sql, params, path, modified):
    from contextlib import closing

    with closing(connect(path, readonly=True)) as con:
        return pd.read_sql_query(sql, con, params=params)


@dataclass
class Context:
    con: sqlite3.Connection
    user: str
    store: str | None

    @property
    def manager(self):
        return actor(self.con, self.user)[0] == "manager"

    @property
    def scope(self):
        return " WHERE store_id=?" if self.store else ""

    @property
    def args(self):
        return (self.store,) if self.store else ()

    def query(self, sql, params=()):
        return pd.read_sql_query(sql, self.con, params=params)

    def history(self, sql, params=()):
        path = db_path()
        return historical(
            sql,
            tuple(params),
            str(path),
            path.with_name("retail.db").stat().st_mtime_ns,
        )

    def require_manager(self):
        if not self.manager:
            st.error("Chức năng dành cho Quản lý.")
            st.stop()


def paged_table(frame, caption, key, *, scope, size=100, toolbar=None):
    """Limit rendering only. CSV actions always use the complete filtered frame."""
    field = f"page_{key}"
    context = f"filters_{key}"
    pages = (len(frame) + size - 1) // size
    if st.session_state.get(context) != scope:
        st.session_state[context] = scope
        st.session_state.pop(field, None)
    if pages <= 1:
        show(frame, caption)
        return
    if st.session_state.get(field, 1) > pages:
        st.session_state.pop(field, None)
    parent = toolbar if toolbar is not None else st
    controls = parent.container(
        horizontal=True,
        vertical_alignment="center",
        width="content",
        wrap=False,
        gap="xsmall",
    )
    with controls:
        st.caption(
            "Trang" if toolbar is not None else f"{len(frame):,} dòng · Trang",
            width="content",
        )
        page = st.number_input(
            "Trang",
            min_value=1,
            max_value=pages,
            step=1,
            key=field,
            width=132,
            label_visibility="collapsed",
            help="Số trang cần xem",
        )
    start = (page - 1) * size
    controls.caption(f"/ {pages:,} trang", width="content")
    show(frame.iloc[start : start + size], caption)


def show(frame, caption="Bảng dữ liệu theo phạm vi đã chọn"):
    labels = {
        "id": "Mã dòng",
        "product_id": "Mã SKU",
        "store_id": "Cửa hàng / kho",
        "description": "Mô tả",
        "category": "Danh mục",
        "division": "Ngành hàng",
        "supplier": "Nhà cung cấp",
        "brand": "Thương hiệu",
        "unit": "Đơn vị tính",
        "active": "Hoạt động",
        "qty": "Số lượng tồn",
        "month": "Tháng",
        "revenue": "Doanh thu ròng",
        "units": "Lượng bán",
        "gross_sales": "Lượng bán ra",
        "returns": "Hàng trả",
        "net_sales": "Bán ròng",
        "opening_stock": "Tồn đầu",
        "received": "Nhập",
        "issued": "Xuất",
        "adjustment": "Điều chỉnh kiểm kê",
        "closing_stock": "Tồn cuối",
        "reconciliation_difference": "Chênh lệch đối soát",
        "kind": "Loại phiếu",
        "status": "Trạng thái",
        "destination": "Kho nhận",
        "created_by": "Người lập",
        "approved_by": "Người duyệt",
        "created_at": "Ngày lập",
        "approved_at": "Ngày duyệt",
        "before_qty": "Tồn trước",
        "after_qty": "Tồn sau",
        "note": "Ghi chú",
        "name": "Tên",
        "lead_days": "Lead Time (ngày)",
        "assumed": "Giả định",
        "username": "Tài khoản",
        "role": "Vai trò",
        "date": "Ngày",
        "origin": "Mốc dự báo",
        "model": "Mô hình",
        "strategy": "Cách dự báo",
        "horizon": "Horizon (ngày)",
        "actual": "Lượng bán quan sát",
        "forecast": "Dự báo",
        "split": "Tập dữ liệu",
        "initial_fraction": "Tỷ lệ tồn đầu",
        "policy": "Chính sách",
        "total_cost": "Tổng chi phí",
        "holding_cost": "Chi phí giữ kho",
        "shortage_cost": "Chi phí thiếu hàng",
        "ordering_cost": "Chi phí đặt hàng",
        "demand": "Lượng bán (proxy nhu cầu)",
        "filled": "Lượng đáp ứng",
        "average_stock": "Tồn cuối tuần bình quân",
        "terminal_incoming": "Đang đặt cuối kỳ",
        "fill_rate": "Fill rate (%)",
        "coverage": "Độ bao phủ",
        "eligible": "Đủ điều kiện",
        "reason": "Lý do",
        "stock": "Tồn đã biết",
        "cost": "Giá vốn đơn vị",
        "risk": "Rủi ro",
        "safety": "Tồn an toàn",
        "rop": "Điểm đặt hàng",
        "pending_qty": "Chờ nhập",
        "processing": "Xử lý",
        "reserved": "Chờ xuất",
        "priority": "Ưu tiên",
        "action": "Gợi ý",
        "minimum": "Ngưỡng tối thiểu",
        "target": "Tồn mục tiêu",
        "order": "Lượng đề xuất",
        "excess_units": "Lượng dư mục tiêu",
        "stockout_day": "Ngày dự kiến thiếu (từ mốc)",
        "document_id": "Mã phiếu",
        "expected": "Tồn khi lập",
        "empty_day": "Ngày về 0 (từ mốc)",
        "coverage_days": "Số ngày đủ trong kỳ",
        "position": "Vị thế tồn",
        "order_in_days": "Đặt sau (ngày từ mốc)",
        "delta": "Biến động",
        "movement_id": "Mã phiếu",
    }
    labels.update(
        {
            "stock_state": "Trạng thái tồn",
            "is_demo_product": "SKU mới demo",
            "has_sales": "Có lịch sử bán",
            "has_inventory": "Có lịch sử tồn",
            "has_snapshot": "Có snapshot 24/04",
            "unit_cost": "Giá vốn đơn vị",
            "stock_value": "Giá trị tồn có giá vốn",
            "last_sale": "Ngày bán gần nhất",
            "recent_units": "Bán trong 28 ngày",
            "days_since_sale": "Ngày từ lần bán cuối",
            "slow_moving": "Chậm bán",
            "external_received": "Nhập ngoài",
            "external_issued": "Xuất ngoài",
            "transfer_received": "Điều chuyển vào",
            "transfer_issued": "Điều chuyển ra",
            "received": "Tổng vào (gồm điều chuyển)",
            "issued": "Tổng ra (gồm điều chuyển)",
            "cogs": "Giá vốn bán",
            "gross_profit": "Lợi nhuận gộp",
            "gross_margin": "Biên lợi nhuận gộp (%)",
            "replenishment_gap": "Khoảng bù tới mục tiêu",
            "review_days": "Review (ngày)",
        }
    )
    display = frame.copy()
    for column, mapping in {
        "status": {
            "pending": "Chờ duyệt",
            "approved": "Đã duyệt",
            "rejected": "Từ chối",
        },
        "kind": {
            "IN": "Nhập",
            "OUT": "Xuất",
            "COUNT": "Kiểm kê",
            "TRANSFER": "Điều chuyển",
        },
        "active": (
            {1: "Đang kinh doanh", 0: "Ngừng kinh doanh"}
            if "product_id" in frame
            else {1: "Đang hoạt động", 0: "Ngừng hoạt động"}
        ),
        "role": {"manager": "Quản lý", "staff": "Nhân viên"},
    }.items():
        if column in display:
            display[column] = display[column].replace(mapping)
    from src.ui_design import status_style

    tag_columns = {}
    if "stock_state" in display:
        colors = {
            "Còn hàng": "#059669",
            "Hết hàng": "#DC2626",
            "Chưa biết tồn": "#64748B",
            "Chưa gắn kho": "#64748B",
        }
        tag_columns[labels["stock_state"]] = st.column_config.MultiselectColumn(
            options=list(colors), color=list(colors.values())
        )
        display["stock_state"] = display["stock_state"].map(
            lambda value: [value] if pd.notna(value) else []
        )
    display = display.rename(columns=labels)
    status_columns = [
        labels[column] for column in ["status", "risk"] if column in frame
    ]
    # Respect the Styler cell limit when rendering an unpaged report.
    styled = (
        display.style.map(status_style, subset=status_columns)
        if status_columns
        and display.size <= pd.get_option("styler.render.max_elements")
        else display
    )
    st.dataframe(
        styled,
        hide_index=True,
        width="stretch",
        alt=caption,
        row_height=36,
        placeholder="—",
        column_config={
            **tag_columns,
            labels.get("description", "description"): st.column_config.TextColumn(
                width="medium"
            ),
            labels.get("reason", "reason"): st.column_config.TextColumn(width="large"),
            **{
                labels.get(name, name): st.column_config.NumberColumn(format="%.0f")
                for name in [
                    "qty",
                    "stock",
                    "order",
                    "safety",
                    "rop",
                    "minimum",
                    "reserved",
                    "pending_qty",
                    "target",
                    "replenishment_gap",
                    "lead_days",
                    "review_days",
                    "stockout_day",
                    "order_in_days",
                ]
                if name in frame
            },
            **{
                labels.get(name, name): st.column_config.NumberColumn(format="%.2f")
                for name in [
                    "revenue",
                    "cogs",
                    "gross_profit",
                    "gross_margin",
                    "total_cost",
                    "holding_cost",
                    "shortage_cost",
                    "ordering_cost",
                    "cost",
                    "stock_value",
                    "unit_cost",
                    "forecast",
                    "MAE",
                    "RMSE",
                    "WAPE",
                    "Bias",
                    "fill_rate",
                    "average_stock",
                ]
                if name in frame
            },
            **{
                labels.get(name, name): st.column_config.NumberColumn(format="percent")
                for name in ["coverage", "initial_fraction"]
                if name in frame
            },
        },
    )


def chart(fig, caption, height=390):
    heading = fig.layout.title.text or caption
    for trace in fig.data:
        if trace.name in ("actual", "forecast") and trace.type == "scatter":
            trace.update(
                line=dict(
                    color="#0D9488" if trace.name == "forecast" else "#1D4ED8",
                    dash="dash" if trace.name == "forecast" else "solid",
                )
            )
        trace.name = {"actual": "Lượng bán quan sát", "forecast": "Dự báo"}.get(
            trace.name, trace.name
        )
    fig.update_layout(
        template="plotly_white",
        title=None,
        margin=dict(l=4, r=16, t=12, b=8),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        colorway=["#2563EB", "#0D9488", "#D97706", "#7C3AED", "#DC2626", "#64748B"],
        font=dict(family="Segoe UI, Arial, sans-serif", size=13, color="#334155"),
        title_font=dict(size=15, color="#0F172A"),
        legend_title_text="",
        height=height,
        legend=dict(orientation="h", y=-0.14, x=0),
        hovermode=(
            "x unified" if all(t.type == "scatter" for t in fig.data) else "closest"
        ),
    )
    fig.update_xaxes(
        showgrid=False, automargin=True, tickfont=dict(color="#596b86", size=12)
    )
    fig.update_yaxes(
        gridcolor="#e8edf5",
        zerolinecolor="#e8edf5",
        automargin=True,
        tickfont=dict(color="#596b86", size=12),
    )
    with st.container(border=True, key=f"ui_card_chart_{caption}"):
        st.subheader(heading, anchor=False)
        st.plotly_chart(
            fig,
            width="stretch",
            alt=caption,
            theme=None,
            config={"displaylogo": False, "scrollZoom": False},
        )


def download(frame, name, store=None, period=None):
    from datetime import date
    import re

    scope = re.sub(r"[^\w-]", "_", str(store or "toan_he_thong"))
    stamp = date.today().isoformat()
    if period:
        start, end = period
        stamp = f"{start or 'dau'}_{end or 'cuoi'}"

    st.download_button(
        "Tải CSV",
        lambda: frame.to_csv(index=False).encode("utf-8-sig"),
        f"{name}_{scope}_{stamp}.csv",
        "text/csv",
        on_click="ignore",
        key="download_" + name,
        icon=":material/download:",
    )


def action(fn):
    try:
        result = fn()
    except sqlite3.Error:
        st.error("Không thể lưu. Kiểm tra dữ liệu trùng, ràng buộc hoặc khóa ghi.")
        return
    except ValueError as exc:
        st.error(str(exc))
        return
    if type(result) is int:
        st.session_state.pop("linked_draft", None)
        st.session_state["reset_movement"] = True
    st.session_state["notice"] = (
        f"Đã tạo phiếu #{result} chờ duyệt. Tồn kho chưa thay đổi."
        if type(result) is int
        else "Đã lưu thay đổi."
    )
    st.rerun()
