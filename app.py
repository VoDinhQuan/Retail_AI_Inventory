"""Retail AI Inventory. Run: python -m streamlit run app.py"""

from contextlib import closing
from datetime import date
import streamlit as st
from src.database import connect
from src.operations import auth, actor, change_password
from src.ui_common import Context, db_path, action
from src.ui_inventory import overview
from src.ui_products import products
from src.ui_movements import movements
from src.ui_analytics import planning, alerts
from src.ui_admin import admin
from src.ui_design import apply_theme, brand, page_header, account

st.set_page_config(
    page_title="Retail AI Inventory | Phân tích bán lẻ",
    page_icon=":material/inventory_2:",
    layout="wide",
    initial_sidebar_state="auto",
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
        with st.container(key="login_panel"):
            brand()
            st.title("Đăng nhập", anchor=False)
            st.caption("Sử dụng tài khoản quản lý hoặc nhân viên kho.")
            with st.form("login", border=False):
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
        st.stop()
    user = st.session_state.user
    try:
        role, assigned = actor(con, user)
    except ValueError:
        st.session_state.clear()
        st.rerun()
    # Discard any draft and stale navigation when a role or assignment changes.
    if st.session_state.get("permissions", (role, assigned)) != (role, assigned):
        st.session_state.clear()
        st.session_state.user = user
    st.session_state.permissions = (role, assigned)
    manager = role == "manager"

    def scope_changed():
        st.session_state.source_from_scope = True
        st.session_state.pop("auto_document_store", None)

    with st.sidebar:
        brand()
        stores = [
            r[0] for r in con.execute("SELECT store_id FROM stores ORDER BY store_id")
        ]
        scope = (
            st.selectbox(
                "Phạm vi dữ liệu",
                ["Toàn hệ thống"] + stores,
                key="global_scope",
                on_change=scope_changed,
                icon=":material/storefront:",
            )
            if manager
            else assigned
        )
        if not manager:
            st.caption(f"Kho phân công: {assigned}")
    ctx = Context(con, user, None if scope == "Toàn hệ thống" else scope)
    pages = {
        "Tổng quan" if manager else "Tổng quan cửa hàng": overview,
        "Sản phẩm và tồn kho": products,
        "Giao dịch kho": movements,
    }
    if manager:
        pages.update(
            {
                "Dự báo và tối ưu tồn kho": planning,
                "Quản trị": admin,
            }
        )
    else:
        pages["Cảnh báo và đề xuất nhập hàng"] = alerts
    allowed = list(pages)
    with st.sidebar:
        st.html('<div class="ri-label">Điều hướng</div>')
        selected = st.radio(
            "Chức năng", allowed, key="navigation", label_visibility="collapsed"
        )
        account(user, manager)
        latest = ctx.history("SELECT date(max(date)) FROM historical.sales").iat[0, 0]
        latest = (
            date.fromisoformat(latest).strftime("%d/%m/%Y")
            if latest
            else "chưa xác định"
        )
        with st.expander("Đổi mật khẩu", icon=":material/lock:"):
            with st.form("password_change", clear_on_submit=True):
                old = st.text_input("Mật khẩu hiện tại", type="password")
                new = st.text_input("Mật khẩu mới", type="password")
                if st.form_submit_button("Lưu mật khẩu"):
                    action(lambda: change_password(con, user, old, new))
        if st.button(
            "Đăng xuất", icon=":material/logout:", key="logout", width="stretch"
        ):
            st.session_state.clear()
            st.rerun()
    render = pages[selected]
    scope_label = ctx.store or "Toàn hệ thống"
    if selected == "Dự báo và tối ưu tồn kho" and ctx.store:
        scope_label = f"Dự báo toàn hệ thống · Cảnh báo tại {scope_label}"
    period_slot = page_header(selected, scope_label, latest, period=render is overview)
    if "notice" in st.session_state:
        st.success(st.session_state["notice"])
        del st.session_state["notice"]
    if render is overview:
        overview(ctx, period_slot=period_slot)
    else:
        render(ctx)
