"""Manual and automatic inventory slips, approvals and reconciliation."""

import sqlite3

import pandas as pd
import streamlit as st
from src.operations import create, approve, approve_receipts, reject, stock_report
from src.reporting import live_stock
from src.ui_common import show, download, action, paged_table
from src.ui_navigation import open_pending
from src.ui_design import stock_preview
from src.ui_replenishment import automatic_documents


def movements(ctx):
    entry, automatic, history, report = st.tabs(
        [
            "Tạo phiếu",
            "Lập phiếu tự động",
            "Lịch sử và duyệt phiếu",
            "Báo cáo nhập – xuất – tồn",
        ],
        key="movement_tabs",
        on_change="rerun",
    )
    if entry.open:
        with entry:
            with st.container(key="movement_edit"):
                left, right = st.columns([1.8, 1])
                with left, st.container(key="ui_card_entry", border=True):
                    st.subheader("Thông tin phiếu", anchor=False)
                    movement_form(ctx, right)
    elif automatic.open:
        with automatic:
            automatic_documents(ctx)
    elif history.open:
        with history:
            movement_history(ctx)
    elif report.open:
        with report:
            stock_reports(ctx)


def movement_form(ctx, right):
    if st.session_state.pop("reset_movement", False):
        for widget in ("move_note", "extra_lines", "move_qty"):
            st.session_state.pop(widget, None)
    stores = ctx.query(
        "SELECT store_id FROM stores ORDER BY store_id"
    ).store_id.tolist()
    names = dict(
        ctx.con.execute(
            "SELECT product_id,description FROM products WHERE active=1 ORDER BY product_id"
        )
    )
    ids = list(names)
    if not stores or not ids:
        st.info("Chưa có sản phẩm hoặc kho khả dụng.")
        return
    with st.container(key="movement_fields"):
        c1, c2 = st.columns(2)
        choices = stores if ctx.manager else [ctx.store]
        if st.session_state.pop("source_from_scope", False):
            st.session_state.pop("linked_draft", None)
            for field in (
                "move_source",
                "move_note",
                "move_qty",
                "extra_lines",
                "movement_context",
            ):
                st.session_state.pop(field, None)
        source = c1.selectbox(
            "Kho nguồn",
            choices,
            index=choices.index(ctx.store) if ctx.store in choices else 0,
            key="move_source",
            disabled=not ctx.manager,
        )
        kinds = ["IN", "OUT", "COUNT"] + (["TRANSFER"] if ctx.manager else [])
        kind = c2.selectbox(
            "Loại phiếu",
            kinds,
            format_func=lambda k: dict(
                IN="Nhập kho", OUT="Xuất kho", COUNT="Kiểm kê", TRANSFER="Điều chuyển"
            )[k],
            key="move_kind",
        )
    if not source:
        st.info("Chưa có sản phẩm hoặc kho khả dụng.")
        return
    product_col, quantity_col = st.columns([3, 1])
    pid = product_col.selectbox(
        "Mã và tên sản phẩm",
        ids,
        format_func=lambda x: f"{x} · {names[x] or ''}",
        key="move_product",
    )
    context = (kind, pid, source)
    draft = st.session_state.get("linked_draft")
    current = live_stock(ctx.con, ctx.user, source, pid)
    supplier = ctx.con.execute(
        """SELECT s.name,s.lead_days FROM products p JOIN suppliers s ON p.supplier=s.name
          WHERE p.product_id=? AND s.active=1""",
        (pid,),
    ).fetchone()
    if supplier and kind == "IN":
        st.caption(
            f"Nhà cung cấp {supplier[0]} · Giao dự kiến {supplier[1]} ngày theo cấu hình"
        )
    preset = 0
    if kind == "IN" and not current.empty:
        line = current.iloc[0]
        if pd.notna(line.target):
            st.caption(
                f"Mục tiêu {line.target:.0f} · Chờ nhập {line.pending_qty} · Còn cần {line.order:.0f} đơn vị"
                if pd.notna(line.order)
                else "Cần kiểm kê trước khi nhập."
            )
        elif line.pending_qty:
            st.caption(f"Đã đề nghị {line.pending_qty} đơn vị.")
        if pd.notna(line.order) and not line.pending_qty:
            preset = int(line.order)
    if st.session_state.get("movement_context") != context:
        if not draft or draft[:3] != context:
            if (
                "move_qty" not in st.session_state
                or st.session_state.move_qty == st.session_state.get("previous_qty", 0)
            ):
                st.session_state.move_qty = preset
            st.session_state.move_note = ""
            st.session_state.extra_lines = ""
        st.session_state.movement_context = context
    qty = quantity_col.number_input(
        "Số đếm thực tế" if kind == "COUNT" else "Số lượng",
        min_value=0,
        step=1,
        key="move_qty",
    )
    st.session_state.previous_qty = qty
    dest = (
        st.selectbox(
            "Kho nhận", [x for x in stores if x != source], key="move_destination"
        )
        if kind == "TRANSFER"
        else None
    )
    if kind == "TRANSFER" and not dest:
        st.info("Cần thêm kho nhận khác kho nguồn.")
        return
    draft = st.session_state.get("linked_draft")
    if draft and (draft[:3] != (kind, pid, source) or draft[4] != dest):
        st.session_state.pop("linked_draft")
        st.session_state.move_note = ""
        draft = None
    snapshot = draft[3] if draft else None
    if snapshot:
        st.info(
            f"Đề xuất tại {dest or source} · {pid} · {names[pid]}. Kiểm tra số lượng và lý do trước khi gửi duyệt."
        )
    preview = right.container(key="ui_card_preview", border=True)
    preview.subheader("Dự kiến tồn kho", anchor=False)
    preview.caption("Theo sản phẩm và số lượng đang chọn")
    blocked = False
    if kind == "IN" and not current.empty and current.pending_qty.iloc[0] > 0:
        st.warning("Đã có phiếu chờ nhập cho mã hàng này.")
        st.button("Xem phiếu đang chờ", key="manual_pending", on_click=open_pending)
        blocked = True
    for warehouse in ([source, dest] if kind == "TRANSFER" else [source]):
        pair = (
            current
            if warehouse == source
            else live_stock(ctx.con, ctx.user, warehouse, pid)
        )
        if pair.empty or pd.isna(pair.stock.iloc[0]):
            preview.info(f"{warehouse} chưa biết tồn, cần kiểm kê.")
            blocked = blocked or kind != "COUNT"
            continue
        before = int(pair.stock.iloc[0])
        if warehouse == source and kind in ("OUT", "TRANSFER"):
            available = max(0, before - int(pair.reserved.iloc[0]))
            st.caption(f"Khả dụng {available} · Chờ xuất {int(pair.reserved.iloc[0])}")
            if qty > available:
                st.warning("Vượt lượng khả dụng sau khi trừ các phiếu đang chờ.")
                blocked = True
        after = (
            qty
            if kind == "COUNT"
            else before + qty if kind == "IN" or warehouse == dest else before - qty
        )
        with preview:
            stock_preview(warehouse, pid, before, after)
        if kind == "COUNT":
            st.info(
                f"Thừa {after-before}"
                if after > before
                else f"Thiếu {before-after}" if after < before else "Khớp tồn"
            )
        elif after < 0:
            st.error("Không đủ hàng để xuất.")
            blocked = True
        elif after < before and (after == 0 or after <= pair.minimum.iloc[0]):
            st.warning("Sau giao dịch sẽ hết hàng hoặc chạm ngưỡng tối thiểu.")
            if pd.notna(pair.target.iloc[0]):
                need = max(
                    0, int(pair.target.iloc[0]) - after - int(pair.pending_qty.iloc[0])
                )
                st.caption(
                    f"Sau khi duyệt cần bổ sung {need} đơn vị, đã trừ lượng chờ nhập."
                )
        if kind == "COUNT" and after != before:
            hint = f"Kiểm kê {pid}: hệ thống {before}, thực đếm {after}, chênh lệch {after-before:+d}."
            if not st.session_state.get("move_note") or st.session_state.get(
                "move_note"
            ) == st.session_state.get("count_hint"):
                st.session_state.move_note = hint
            st.session_state.count_hint = hint
    if kind != "COUNT" and not qty and not blocked:
        preview.caption("Nhập số lượng lớn hơn 0 để gửi phiếu.")
    with st.form("movement_form", enter_to_submit=False, border=False):
        extra = ""
        if snapshot is None:
            with st.expander("Thêm sản phẩm khác vào phiếu"):
                extra = st.text_area(
                    "Mỗi dòng gồm mã SKU và số lượng, cách nhau bằng dấu phẩy",
                    placeholder="PROD-100043,5",
                    key="extra_lines",
                )
                st.caption("Các dòng đã nhập vẫn được gửi khi thu gọn mục này.")
        note = st.text_input(
            "Ghi chú",
            key="move_note",
            placeholder="Lý do giao dịch hoặc thông tin giao nhận",
        )
        go = st.form_submit_button(
            "Tạo phiếu chờ duyệt",
            type="primary",
            key="move_submit",
            disabled=blocked or (kind != "COUNT" and qty == 0),
        )
    if go and not blocked:
        action(
            lambda: create(
                ctx.con,
                ctx.user,
                kind,
                pid,
                source,
                qty,
                dest if kind == "TRANSFER" else None,
                note,
                parse_lines(extra),
                suggestion=snapshot,
                interactive=True,
            )
        )
    preview.caption("Số dư chỉ thay đổi sau khi quản lý duyệt phiếu.")


def parse_lines(text):
    rows = []
    for line in text.splitlines():
        if line.strip():
            sku, _, qty = line.partition(",")
            try:
                rows.append((sku.strip(), int(qty)))
            except ValueError:
                raise ValueError(
                    "Mỗi dòng cần mã SKU và số nguyên cách nhau bằng dấu phẩy"
                )
    return rows


def bulk_receipt_review(ctx, pending, kinds):
    """Keep one explicit acknowledgement for receipts actually received."""
    pending = pending[pending.kind.isin(["IN", "TRANSFER"])]
    if pending.empty:
        return
    with st.expander("Duyệt hàng loạt phiếu nhập và điều chuyển", expanded=False):
        st.caption("Chỉ chọn những phiếu đã giao nhận đủ hàng. Không bao gồm phiếu xuất hoặc kiểm kê.")
        groups = pending.groupby("document_id", sort=False)
        labels = {
            int(mid): f"#{mid} · {kinds[rows.kind.iloc[0]]} · {rows.store_id.iloc[0]}"
            + (f" → {rows.destination.iloc[0]}" if rows.kind.iloc[0] == "TRANSFER" else "")
            + f" · {rows.qty.sum():,} đơn vị"
            for mid, rows in groups
        }
        ids = list(labels)
        if st.session_state.pop("reset_bulk_receipts", False):
            for key in ("bulk_receipt_ids", "bulk_receipt_all", "bulk_receipt_confirm"):
                st.session_state.pop(key, None)
        selected_all = st.checkbox("Chọn tất cả phiếu nhập/điều chuyển trong bộ lọc", key="bulk_receipt_all")
        selected = ids if selected_all else st.multiselect(
            "Phiếu đã giao nhận", ids, format_func=labels.get, key="bulk_receipt_ids"
        )
        details = pending[pending.document_id.isin(selected)]
        if not selected:
            st.info("Chọn phiếu cần cập nhật tồn.")
            return
        st.caption(f"{len(selected):,} phiếu · {len(details):,} dòng · {details.qty.sum():,} đơn vị")
        show(details[["document_id", "product_id", "store_id", "destination", "qty"]].rename(
            columns={"qty": "Số lượng"}
        ), "Các dòng được chọn để ghi sổ")
        # Invalidate acknowledgement if selection or quantities changed.
        snapshot = tuple(sorted((int(r.document_id), int(r.id), int(r.qty)) for r in details.itertuples()))
        if st.session_state.get("bulk_receipt_snapshot") != snapshot:
            st.session_state.pop("bulk_receipt_confirm", None)
            st.session_state["bulk_receipt_snapshot"] = snapshot
        confirmed = st.checkbox("Đã kiểm tra và nhận đủ hàng cho toàn bộ phiếu đã chọn", key="bulk_receipt_confirm")
        if st.button("Duyệt các phiếu đã chọn và cập nhật tồn", key="bulk_receipt_submit", type="primary", disabled=not confirmed):
            try:
                result = approve_receipts(ctx.con, ctx.user, selected, ctx.store, confirmed=confirmed)
            except (ValueError, sqlite3.Error) as exc:
                st.error(f"Chưa ghi sổ nhóm phiếu. Không có phiếu nào được cập nhật trong lần này. {exc}")
            else:
                st.session_state["reset_bulk_receipts"] = True
                st.session_state["notice"] = f"Đã duyệt {result['documents']} phiếu, {result['lines']} dòng, {result['units']} đơn vị. Tồn kho đã cập nhật."
                st.rerun()


def movement_history(ctx):
    sql = "SELECT *, id document_id FROM movements"
    if ctx.con.execute(
        "SELECT 1 FROM sqlite_master WHERE name='movement_groups'"
    ).fetchone():
        sql = """SELECT m.*, COALESCE(g.document_id,m.id) document_id,g.reason
                 FROM movements m LEFT JOIN movement_groups g ON g.line_id=m.id"""
    params = ()
    if ctx.store:
        sql += " WHERE store_id=? OR destination=?"
        params = (ctx.store, ctx.store)
    frame = ctx.query(sql + " ORDER BY id DESC", params)
    total_pending = frame.loc[frame.status.eq("pending"), "document_id"].nunique()
    st.caption(
        f"{total_pending:,} phiếu chờ duyệt · {frame.document_id.nunique():,} phiếu trong phạm vi"
    )
    kinds = {
        "IN": "Nhập kho",
        "OUT": "Xuất kho",
        "COUNT": "Kiểm kê",
        "TRANSFER": "Điều chuyển",
    }
    c1, c2 = st.columns(2)
    status = c1.selectbox(
        "Lọc trạng thái phiếu",
        ["Tất cả", "pending", "approved", "rejected"],
        key="move_status_filter",
        format_func=lambda value: {
            "pending": "Chờ duyệt",
            "approved": "Đã duyệt",
            "rejected": "Từ chối",
        }.get(value, value),
    )
    filter_kind = c2.selectbox(
        "Lọc loại phiếu",
        ["Tất cả", "IN", "OUT", "COUNT", "TRANSFER"],
        key="move_kind_filter",
        format_func=lambda k: kinds.get(k, k),
    )
    if status != "Tất cả":
        frame = frame[frame.status.eq(status)]
    if filter_kind != "Tất cả":
        frame = frame[frame.kind.eq(filter_kind)]
    if frame.empty:
        st.info("Chưa có phiếu phù hợp với bộ lọc.")
        return
    fields = [
        "document_id",
        "kind",
        "status",
        "product_id",
        "qty",
        "store_id",
        "destination",
        "created_at",
        "created_by",
        "approved_by",
        "approved_at",
        "note",
        "before_qty",
        "after_qty",
    ]
    if "reason" in frame:
        fields.append("reason")
    # Put review first when following a pending shortcut, history first otherwise.
    first_panel, second_panel = st.container(), st.container()
    approval, listing = (
        (first_panel, second_panel)
        if ctx.manager and status == "pending"
        else (second_panel, first_panel)
    )
    with listing:
        paged_table(
            frame[fields].rename(columns={"qty": "Số lượng"}),
            "Lịch sử theo dòng phiếu",
            "movements",
            scope=(ctx.store, status, filter_kind),
        )
    if ctx.manager:
        pending = frame[frame.status.eq("pending")]
        if not pending.empty:
            with approval, st.container(border=True, key="ui_card_approval"):
                bulk_receipt_review(ctx, pending, kinds)
                mid = st.selectbox(
                    "Phiếu chờ duyệt",
                    pending.document_id.unique().tolist(),
                    key="approve_id",
                )
                details = pending[pending.document_id.eq(mid)]
                first = details.iloc[0]
                route = first.store_id + (
                    f" → {first.destination}" if first.destination else ""
                )
                st.subheader(f"Phiếu #{mid} · {kinds[first.kind]} · {route}")
                st.caption(
                    f"{len(details)} dòng · {details.qty.sum():,} đơn vị · Người lập {first.created_by}"
                )
                show(
                    details[["product_id", "qty", "note"]].rename(
                        columns={"qty": "Số lượng"}
                    ),
                    "Kiểm tra toàn bộ dòng trước khi duyệt",
                )
                if len(details) == 1 and first.note:
                    st.text(first.note)
                label = (
                    "Đã nhận đủ hàng và xác nhận cập nhật tồn"
                    if details.kind.iloc[0] == "IN"
                    else "Xác nhận giao dịch và số lượng thực tế"
                )
                a, b = st.columns(2)
                confirmed = a.checkbox(label, key=f"confirm_{mid}")
                if a.button(
                    "Duyệt và cập nhật tồn", type="primary", key="approve_submit"
                ):
                    if confirmed:
                        action(lambda: approve(ctx.con, ctx.user, int(mid)))
                    else:
                        st.warning("Cần xác nhận trước khi duyệt.")
                reason = b.text_input(
                    "Lý do từ chối",
                    key=f"reject_{mid}",
                    placeholder="Nhập lý do để từ chối",
                )
                if b.button("Xác nhận từ chối phiếu", key="reject_submit"):
                    action(lambda: reject(ctx.con, ctx.user, int(mid), reason))
    download(frame, "phieu_kho", ctx.store)


def stock_reports(ctx):
    st.caption(
        "Chọn ngày theo UTC hoặc để trống để xem toàn kỳ. Tồn chưa biết được để trống."
    )
    left, right = st.columns(2)
    start = left.date_input(
        "Từ ngày", value=None, format="DD/MM/YYYY", key="ledger_start"
    )
    end = right.date_input(
        "Đến ngày", value=None, format="DD/MM/YYYY", key="ledger_end"
    )
    if start and end and start > end:
        st.warning("Ngày bắt đầu sau ngày kết thúc")
        return
    report = stock_report(ctx.con, ctx.user, ctx.store, start, end)
    st.caption(
        f"Nhập ngoài: {report.external_received.sum():,.0f} • Xuất ngoài: {report.external_issued.sum():,.0f} • Điều chuyển vào: {report.transfer_received.sum():,.0f} • Điều chuyển ra: {report.transfer_issued.sum():,.0f}. Điều chuyển nội bộ không được tính là nhập mới toàn hệ thống."
    )
    complete = report.dropna(subset=["opening_stock", "closing_stock"])
    if not complete.empty:
        st.caption(
            f"Đối soát {len(complete):,} dòng đủ số dư · Đầu {complete.opening_stock.sum():,.0f} + nhập {complete.received.sum():,.0f} − xuất {complete.issued.sum():,.0f} + điều chỉnh ({complete.adjustment.sum():,.0f}) = cuối {complete.closing_stock.sum():,.0f}"
        )
    if len(complete) != len(report):
        st.info(f"{len(report)-len(complete)} dòng chưa đủ số dư để đối soát.")
    paged_table(
        report,
        "Đối soát tồn đầu, nhập, xuất, kiểm kê và tồn cuối",
        "balance",
        scope=(ctx.store, start, end),
    )
    if report.reconciliation_difference.dropna().ne(0).any():
        st.error("Có chênh lệch đối soát; cần kiểm tra sổ kho.")
    download(report, "nhap_xuat_ton", ctx.store, (start, end))
    with st.expander(
        "Sổ biến động chi tiết", key="ledger_details", on_change="rerun"
    ) as panel:
        if panel.open:
            ledger = ctx.query(
                """SELECT l.*,m.kind,m.created_by,m.approved_by FROM stock_ledger l
                   JOIN movements m ON m.id=l.movement_id
                   WHERE (? IS NULL OR l.store_id=?)
                     AND substr(l.created_at,1,10) BETWEEN ? AND ?
                   ORDER BY l.id DESC""",
                (
                    ctx.store,
                    ctx.store,
                    str(start or "0001-01-01"),
                    str(end or "9999-12-31"),
                ),
            )
            paged_table(
                ledger,
                "Sổ biến động nhập, xuất và kiểm kê",
                "ledger",
                scope=(ctx.store, start, end),
            )
            download(ledger, "so_bien_dong", ctx.store, (start, end))
