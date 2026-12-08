"""Shared presentation helpers; each session owns its SQLite connection."""

from dataclasses import dataclass
from pathlib import Path
import json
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
        return historical(sql, tuple(params), str(path), path.stat().st_mtime_ns)

    def require_manager(self):
        if not self.manager:
            st.error("Chức năng dành cho Quản lý.")
            st.stop()


def show(frame, caption="Bảng dữ liệu theo phạm vi đã chọn"):
    labels = {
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
        "target": "Tồn mục tiêu",
        "order": "Lượng đề xuất",
        "excess_units": "Lượng dư mục tiêu",
        "stockout_day": "Ngày dự kiến thiếu (từ mốc)",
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
        "role": {"manager": "Quản lý", "staff": "Nhân viên"},
    }.items():
        if column in display:
            display[column] = display[column].replace(mapping)
    st.dataframe(
        display.rename(columns=labels), hide_index=True, width="stretch", alt=caption
    )


def chart(fig, caption):
    if not fig.layout.title.text:
        fig.update_layout(title=caption)
    for trace in fig.data:
        trace.name = {"actual": "Lượng bán quan sát", "forecast": "Dự báo"}.get(
            trace.name, trace.name
        )
    fig.update_layout(
        template="plotly_white",
        margin=dict(l=12, r=12, t=44, b=12),
        font=dict(family="Arial", size=13),
        legend_title_text="",
    )
    st.plotly_chart(fig, width="stretch", alt=caption)


def download(frame, name):
    st.download_button(
        "Tải CSV",
        frame.to_csv(index=False).encode("utf-8-sig"),
        name + ".csv",
        "text/csv",
        key="download_" + name,
        icon=":material/download:",
    )


def action(fn):
    try:
        fn()
    except (ValueError, sqlite3.IntegrityError) as exc:
        st.error(str(exc))
        return
    st.session_state["notice"] = "Đã lưu thay đổi."
    st.rerun()


def audit():
    return json.loads((RES / "audit.json").read_text(encoding="utf8"))
