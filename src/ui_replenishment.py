"""Store-level actions shared by alerts, overview and movements."""

import math
import pandas as pd
import streamlit as st
from src.automation import suggested_limits
from src.operations import set_limits
from src.reporting import live_stock
from src.ui_common import action, download, show
from src.ui_navigation import open_movement, open_pending


def automatic_documents(ctx):
    """Chạy dự báo và lập phiếu chờ duyệt cho một kho, không cần chọn SKU."""
    from src.auto_documents import create_forecast_documents
    import sqlite3

    with st.container(key="auto_layout"):
        entry, notes = st.columns([1.75, 1])
    with entry, st.container(border=True, key="ui_card_auto_documents"):
        st.subheader("Tự động lập phiếu từ dự báo", anchor=False)
        st.caption(
            "Tính lượng cần bổ sung từ mức bán trung bình 28 ngày tại kho đã chọn."
        )
        if ctx.store:
            store = ctx.store
            st.badge(f"Kho xử lý · {store}", icon=":material/storefront:")
        else:
            stores = ctx.query("SELECT store_id FROM stores ORDER BY store_id")
            store = st.selectbox(
                "Kho cần bổ sung", stores.store_id.tolist(), key="auto_document_store"
            )
        st.caption(
            "Ưu tiên điều chuyển khi kho khác đủ hàng dư, sau đó lập phiếu nhập cho các mã còn lại."
            if ctx.manager
            else "Nhân viên chỉ được lập phiếu nhập cho kho được phân công."
        )
        simulate = False
        apply_limits = False
        if ctx.manager:
            apply_limits = st.checkbox(
                "Áp dụng ngưỡng MA28 cho mã đủ dữ liệu chưa có ngưỡng",
                key=f"auto_apply_limits_{store}",
                help="Quản lý xác nhận lưu các ngưỡng ước tính. Áp dụng cả mã còn nhiều hàng để phân loại sắp hết hoặc tồn dư. Không sửa ngưỡng đã lưu.",
            )
            simulation_key = f"auto_receive_demo_{store}"
            if st.session_state.pop("reset_auto_receive_demo", False):
                st.session_state.pop(simulation_key, None)
            simulate = st.checkbox(
                "Mô phỏng đã giao nhận đủ hàng và cập nhật tồn ngay",
                key=simulation_key,
                help="Chỉ dùng cho kho demo. Toàn bộ phiếu mới được ghi sổ ngay, có ghi chú mô phỏng. Phiếu cũ không bị thay đổi.",
            )
            if simulate:
                st.warning("Chế độ mô phỏng: không dùng để xác nhận hàng chưa nhận trong thực tế.")
        run, queue = st.columns([3, 2])
        queue.button(
            "Xem phiếu chờ duyệt",
            key="auto_document_pending",
            on_click=open_pending,
            width="stretch",
            icon=":material/fact_check:",
        )
        if run.button(
            "Tạo phiếu và cập nhật tồn demo" if simulate else "Chạy dự báo và tự lập phiếu",
            key="auto_document_run",
            type="primary",
            width="stretch",
            disabled=not store,
            icon=":material/auto_awesome:",
        ):
            try:
                with st.spinner("Đang tính nhu cầu và tạo các phiếu chờ duyệt…"):
                    options = {}
                    if simulate:
                        options["simulate_receipt"] = True
                    if apply_limits:
                        options["apply_limits"] = True
                    result = create_forecast_documents(ctx.con, ctx.user, store, **options)
            except sqlite3.Error:
                st.error(
                    "Không thể ghi phiếu. Kiểm tra kết nối cơ sở dữ liệu rồi thử lại."
                )
            except ValueError as exc:
                st.error(f"Chưa tạo được phiếu: {exc}")
            else:
                if result["documents"] or result.get("limits", 0):
                    st.session_state["reset_auto_receive_demo"] = True
                    state = "và ghi sổ mô phỏng" if simulate else "chờ duyệt"
                    ending = "Đã cập nhật tồn kho demo." if simulate and result["documents"] else "Tồn kho chưa thay đổi."
                    st.session_state["notice"] = (
                        f"Đã tạo {result['documents']} phiếu {state} · "
                        f"{result['imports']} dòng nhập · {result['transfers']} dòng điều chuyển · "
                        f"{result['units']} đơn vị. {ending}"
                        + (f" Đã áp dụng {result['limits']} bộ ngưỡng MA28." if result.get("limits") else "")
                    )
                    st.rerun()
                else:
                    st.info("Không có đề xuất đủ điều kiện hoặc đã có phiếu chờ.")
    with notes, st.container(key="ui_card_steps", border=True):
        st.subheader("Quy trình xác nhận", anchor=False)
        st.markdown("**1.** Kiểm tra kho và chạy dự báo.")
        st.markdown("**2.** Xem từng dòng trong phiếu chờ duyệt.")
        st.markdown("**3.** Quản lý xác nhận khi hàng đã giao nhận.")
        st.caption("Phiếu chờ duyệt chưa làm thay đổi tồn. Có thể xác nhận nhiều phiếu cùng lúc trong Lịch sử và duyệt phiếu.")
    with st.expander("Cách tính và điều kiện lập phiếu"):
        st.write(
            "Dùng ngưỡng đã lưu. Nếu chưa có, hệ thống ước tính ngưỡng từ lượng bán, thời gian giao, chu kỳ 7 ngày và đệm 25%. Khi quản lý chọn áp dụng ngưỡng, kết quả được lưu để phân loại tồn kho."
        )
        st.caption(
            "Bỏ qua mã đã chờ nhập, chưa kiểm kê, thiếu lịch sử bán dương hoặc có thời gian giao trên 23 ngày. Xuất bán và kiểm kê cần số liệu thực tế."
        )


def replenishment(ctx, data, key):
    """Một thao tác dùng chung cho tổng quan và trang cảnh báo."""
    if data.empty:
        st.info("Chưa có SKU hoạt động trong phạm vi này.")
        return
    urgent = data[data.risk.isin(["Cao", "Trung bình"]) | data.pending_qty.gt(0)]
    if not urgent.empty:
        st.caption("10 dòng ưu tiên theo tình trạng tồn và lượng cần bổ sung")
        show(
            urgent[
                [
                    "product_id",
                    "store_id",
                    "stock",
                    "status",
                    "pending_qty",
                    "order",
                    "action",
                ]
            ].head(10),
            "10 dòng cần ưu tiên",
        )
    label = st.selectbox(
        "Xử lý tại kho",
        [
            "Cần xử lý",
            "Tất cả",
            "Hết hàng",
            "Sắp hết hàng",
            "Đang chờ nhập hàng",
            "An toàn",
            "Tồn dư",
            "Thiếu dữ liệu",
        ],
        index=0 if not urgent.empty else 1,
        key=key + "_state",
    )
    if label == "Cần xử lý":
        data = urgent
    elif label != "Tất cả":
        data = data[data.status.eq(label) | data.processing.eq(label)]
    if data.empty:
        st.info(
            "Không có sản phẩm phù hợp. Chọn Tất cả để xem các kho khác trong phạm vi."
        )
        return
    if not ctx.store:
        store = st.selectbox(
            "Kho cần xử lý", data.store_id.unique().tolist(), key=key + "_store"
        )
        data = data[data.store_id.eq(store)]
    by_id = data.set_index("product_id")
    pid = st.selectbox(
        "Tìm mã hoặc tên sản phẩm",
        by_id.index.tolist(),
        format_func=lambda x: f"{x} · {by_id.at[x,'description']}",
        key=key + "_sku",
    )
    row = by_id.loc[pid]
    if key == "alerts":
        download(data[data.product_id.eq(pid)], "ton_van_hanh", row.store_id)
    store = row.store_id
    tag = f"{key}_{store}_{pid}"
    st.write(
        f"**{pid} · {row.description}** · {store} · {row.status} · Rủi ro {row.risk}"
    )
    if pd.isna(row.stock):
        st.info("Chưa biết tồn. Hãy kiểm kê trước khi nhập hoặc điều chuyển.")
        st.button(
            "Kiểm kê ngay",
            key=tag + "_count",
            on_click=open_movement,
            args=("COUNT", pid, store),
        )
        return
    stock = int(row.stock)
    st.caption(
        f"Tồn ghi nhận {stock} · Chờ nhập {row.pending_qty} · Chờ xuất {row.reserved}"
    )
    history = ctx.history(
        """WITH period AS (SELECT date(max(date)) last_day FROM historical.sales)
        SELECT last_day, (SELECT date(min(date)) FROM historical.sales WHERE product_id=? AND store_id=?) first_seen,
          (SELECT sum(gross_sales) FROM historical.sales
          WHERE product_id=? AND store_id=? AND date>=date(last_day,'-27 days')
          AND date<date(last_day,'+1 day')) units FROM period""",
        (pid, store, pid, store),
    ).iloc[0]
    enough = (
        history.first_seen
        and (pd.Timestamp(history.last_day) - pd.Timestamp(history.first_seen)).days
        >= 27
    )
    rate = history.units / 28 if enough and pd.notna(history.units) else 0
    if rate > 0:
        days = math.floor(stock / rate)
        if days < 30:
            when = (pd.Timestamp(history.last_day) + pd.Timedelta(days=days + 1)).date()
        st.caption(
            f"Tham khảo riêng tại {store} · MA 28 ngày đến {history.last_day}: {rate:.2f}/ngày, ước tính 7 ngày {rate*7:.1f}. "
            + (
                f"Đủ {days} ngày, thiếu từ {when} theo mốc cũ."
                if days < 30
                else "Đủ trong 30 ngày theo mốc cũ."
            )
            + " Dữ liệu lịch sử, cần xác nhận ngưỡng vận hành."
        )
    else:
        st.caption(
            "Chưa đủ số bán dương trong 28 ngày cuối để ước tính ngày thiếu tại kho."
        )
    if ctx.manager:
        supplier = ctx.con.execute(
            """SELECT s.name,s.lead_days FROM products p JOIN suppliers s ON p.supplier=s.name
            WHERE p.product_id=? AND s.active=1""",
            (pid,),
        ).fetchone()
        with st.expander("Ngưỡng theo SKU và kho"):
            lead = int(supplier[1]) if supplier else None
            proposal = suggested_limits(rate, lead)
            if proposal:
                st.caption(
                    f"{supplier[0]} · giao {lead} ngày, kiểm tra 7 ngày, đệm 25% nhu cầu bảo vệ = {proposal[2]} đơn vị. ROP gợi ý {proposal[0]}, mục tiêu {proposal[1]}."
                )
            if pd.notna(row.target):
                st.caption(
                    "Giữ ngưỡng đã lưu. Chỉ thay đổi khi quản lý bấm Lưu ngưỡng."
                )
            if pd.isna(row.target):
                st.caption(
                    "Tham khảo lịch sử tại kho, làm tròn lên. Kiểm tra tính phù hợp trước khi lưu."
                    if proposal
                    else "Thiếu thời gian giao hoặc lịch sử bán. Nhập hai mức theo chính sách kho."
                )
            with st.form(tag + "_limits"):
                low = st.number_input(
                    "Ngưỡng tối thiểu",
                    0,
                    value=(
                        int(row.minimum)
                        if pd.notna(row.minimum)
                        else proposal[0] if proposal else None
                    ),
                    key=tag + "_min",
                )
                high = st.number_input(
                    "Mức tồn mục tiêu",
                    1,
                    value=(
                        int(row.target)
                        if pd.notna(row.target)
                        else (proposal[1] if proposal else None)
                    ),
                    key=tag + "_max",
                )
                if st.form_submit_button("Lưu ngưỡng", key=tag + "_save"):
                    action(lambda: set_limits(ctx.con, ctx.user, pid, store, low, high))
    if row.pending_qty:
        st.button("Xem phiếu đang chờ", key=tag + "_pending", on_click=open_pending)
        st.info(
            f"Đang chờ nhập hàng · {row.pending_qty} đơn vị chưa cộng tồn. "
            + (
                f"Còn thiếu {int(row.order)} theo quy tắc ngưỡng."
                if pd.notna(row.order)
                else ""
            )
        )
        return
    if pd.isna(row.target):
        st.info(
            "Chưa lưu ngưỡng cho SKU này. Quản lý có thể đặt ngưỡng, hoặc dùng chế độ tự động để ước tính cho lần chạy."
        )
        return
    snapshot = (stock, int(row.minimum), int(row.target))
    if not row.order:
        st.caption(
            f"Tồn trên ngưỡng {snapshot[1]} · mục tiêu {snapshot[2]}. Chưa cần nhập."
        )
        return
    reason = f"Tồn {stock} ≤ ngưỡng {snapshot[1]}. Mục tiêu {snapshot[2]} − tồn {stock} = {int(row.order)} đơn vị."
    st.info(reason)
    st.button(
        "Tạo phiếu nhập",
        type="primary",
        key=tag + "_request",
        on_click=open_movement,
        args=("IN", pid, store, int(row.order), reason, snapshot),
    )
    if ctx.manager:
        donors = live_stock(ctx.con, ctx.user, pid=pid)
        donors = donors[donors.excess_units.gt(0)].sort_values(
            "excess_units", ascending=False
        )
        if not donors.empty:
            donor = donors.iloc[0]
            amount = int(min(row.order, donor.excess_units))
            st.caption(
                f"{donor.store_id} dư an toàn {donor.excess_units:.0f}. Chuyển {amount} đến {store} thì nguồn còn {donor.stock-amount:.0f}, kho nhận có {stock+amount}."
            )
            st.button(
                f"Tạo phiếu điều chuyển {amount} đơn vị",
                key=tag + "_transfer",
                on_click=open_movement,
                args=("TRANSFER", pid, donor.store_id, amount, reason, snapshot, store),
            )
