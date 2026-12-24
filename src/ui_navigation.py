"""Session navigation only. Callbacks never post inventory."""

import streamlit as st


def open_movement(kind, pid, store, qty=0, note="", snapshot=None, destination=None):
    """Chuyển trang bằng callback. Chỉ ghi phiếu khi người dùng gửi form."""
    state = st.session_state
    state.pop("reset_movement", None)
    state.pop("source_from_scope", None)
    state.navigation = "Giao dịch kho"
    state.movement_tabs = "Tạo phiếu"
    state.move_kind = kind
    state.move_product = pid
    state.move_source = store
    state.move_qty = qty
    state.move_note = note
    state.extra_lines = ""
    if destination:
        state.move_destination = destination
    state["linked_draft"] = (kind, pid, store, snapshot, destination)


def open_pending():
    st.session_state.navigation = "Giao dịch kho"
    st.session_state.movement_tabs = "Lịch sử và duyệt phiếu"
    st.session_state.move_status_filter = "pending"
    st.session_state.move_kind_filter = "Tất cả"


def open_automatic():
    st.session_state.navigation = "Giao dịch kho"
    st.session_state.movement_tabs = "Lập phiếu tự động"


def open_alerts():
    st.session_state.planning_tabs = "Cảnh báo và đề xuất nhập hàng"


def open_stock_filter(status):
    st.session_state.navigation = "Sản phẩm và tồn kho"
    st.session_state.products_stock_state = status
    st.session_state.product_tabs = "Danh sách sản phẩm"
    st.session_state.products_active = "Đang kinh doanh"
    st.session_state.products_search = ""
    for key in ("products_division", "products_category"):
        st.session_state[key] = "Tất cả"
