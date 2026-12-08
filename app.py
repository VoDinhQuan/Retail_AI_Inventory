"""Retail AI Inventory. Run: python -m streamlit run app.py"""

from contextlib import closing
import streamlit as st
from src.database import connect
from src.operations import auth, actor
from src.ui_common import Context, db_path
from src.ui_inventory import overview, products, movements, reports
from src.ui_analytics import forecasts, alerts, experiments
from src.ui_admin import admin
from src.ui_design import apply_theme, brand, login_hero, page_header

st.set_page_config(
    page_title="Retail AI Inventory | Phân tích bán lẻ",
    page_icon=":material/inventory_2:",
    layout="wide",
)
apply_theme()
if not db_path().is_file():
    st.error(
        "Chưa có database. Xem README để cài đặt; không tự tạo hoặc ghi đè database."
    )
    st.stop()
if not (db_path().parent / "retail.db").is_file():
    st.error(
        "Thiếu retail.db bên cạnh demo.db. Xem README để khôi phục hoặc bootstrap từ ZIP gốc."
    )
    st.stop()

with closing(connect(db_path())) as con:
    if not con.execute(
        "SELECT 1 FROM sqlite_master WHERE name='schema_version'"
    ).fetchone():
        st.error(
            "Database cần nâng cấp an toàn. Chạy: python -m src.database (tự sao lưu trước migration)."
        )
        st.stop()
    if "user" not in st.session_state:
        with st.container(key="login_shell"):
            left, right = st.columns([1.3, 1], gap="large", vertical_alignment="center")
            with left:
                login_hero()
            with right, st.container(border=True, key="login_panel"):
                st.badge(
                    "Kết nối không gian làm việc", icon=":material/lock:", color="blue"
                )
                with st.form("login", border=False):
                    st.subheader("Đăng nhập hệ thống")
                    st.caption(
                        "Sử dụng tài khoản được cấp để truy cập không gian làm việc."
                    )
                    username = st.text_input("Tên đăng nhập", key="login_username")
                    password = st.text_input(
                        "Mật khẩu", type="password", key="login_password"
                    )
                    submitted = st.form_submit_button(
                        "Đăng nhập", type="primary", width="stretch", key="login_submit"
                    )
                if submitted:
                    result = auth(con, username, password)
                    if result:
                        st.session_state.user = result["username"]
                        st.rerun()
                    else:
                        st.error("Thông tin đăng nhập không hợp lệ")
                st.caption(
                    "Tài khoản demo chỉ dùng trên localhost. Quản lý duyệt phiếu; Nhân viên thao tác trong kho được phân công."
                )
        st.stop()
    user = st.session_state.user
    try:
        role, assigned = actor(con, user)
    except ValueError:
        del st.session_state.user
        st.rerun()
    manager = role == "manager"
    with st.sidebar:
        brand()
        st.badge(
            "Quản lý" if manager else "Nhân viên",
            icon=":material/person:",
            color="blue",
        )
        st.caption(user)
        stores = [
            r[0] for r in con.execute("SELECT store_id FROM stores ORDER BY store_id")
        ]
        scope = (
            st.selectbox(
                "Phạm vi dữ liệu", ["Toàn hệ thống"] + stores, key="global_scope"
            )
            if manager
            else assigned
        )
        if not manager:
            st.caption(f"Kho phân công: {assigned}")
    ctx = Context(con, user, None if scope == "Toàn hệ thống" else scope)
    pages = {
        "Tổng quan": (overview, "dashboard"),
        "Sản phẩm và tồn kho": (products, "inventory_2"),
        "Nhập – xuất – kiểm kê": (movements, "swap_horiz"),
        "Dự báo AI/ML": (forecasts, "query_stats"),
        "Cảnh báo và đề xuất nhập hàng": (alerts, "notifications_active"),
        "Thực nghiệm tồn kho": (experiments, "science"),
        "Báo cáo thống kê": (reports, "bar_chart"),
        "Quản trị": (admin, "settings"),
    }
    allowed = (
        list(pages)
        if manager
        else [
            name
            for name in pages
            if name not in ("Dự báo AI/ML", "Thực nghiệm tồn kho", "Quản trị")
        ]
    )
    with st.sidebar:
        selected = st.radio("Chức năng", allowed, key="navigation")
        st.caption("Dữ liệu đến 24/04/2026 • Kho demo riêng")
        if st.button(
            "Đăng xuất", icon=":material/logout:", key="logout", width="stretch"
        ):
            for key in list(st.session_state):
                del st.session_state[key]
            st.rerun()
    render, icon = pages[selected]
    page_header(
        selected,
        icon,
        None if selected in ("Dự báo AI/ML", "Thực nghiệm tồn kho") else ctx.store,
    )
    if "notice" in st.session_state:
        st.success(st.session_state["notice"])
        del st.session_state["notice"]
    render(ctx)
