import math
from datetime import timedelta
from src.automation import suggested_limits, change_text, sales_period_bounds
import pandas as pd
import plotly.express as px
import streamlit as st
from src.operations import create, approve, reject, stock_report, set_limits
from src.ui_common import show, chart, download, action, RES
from src.reporting import inventory_view, business_totals, live_stock
from src.ui_design import section, metric_row


def open_movement(kind, pid, store, qty=0, note="", snapshot=None, destination=None):
    """Chuyển trang bằng callback. Chỉ ghi phiếu khi người dùng gửi form."""
    state = st.session_state
    state.pop("reset_movement", None)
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


def replenishment(ctx, data, key):
    """Một thao tác dùng chung cho tổng quan và trang cảnh báo."""
    if data.empty:
        st.info("Chưa có SKU hoạt động trong phạm vi này.")
        return
    urgent = data[data.risk.isin(["Cao", "Trung bình"]) | data.pending_qty.gt(0)]
    if not urgent.empty:
        show(
            urgent.drop(columns="priority").head(10),
            "Ưu tiên hết hàng và tồn thấp, đã trừ lượng chờ nhập",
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
            "Cần quản lý thiết lập ngưỡng. Dự báo lịch sử không dùng để lập phiếu hiện tại."
        )
        return
    snapshot = (stock, int(row.minimum), int(row.target))
    if not row.order:
        st.caption(
            f"Tồn trên ngưỡng {snapshot[1]} · mục tiêu {snapshot[2]}. Chưa cần nhập."
        )
        return
    st.caption("Thời điểm đề nghị: ngay tại kỳ kiểm tra này.")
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


def open_stock_filter(status):
    st.session_state.navigation = "Sản phẩm và tồn kho"
    st.session_state.products_stock_state = status
    st.session_state.products_search = ""
    for key in ("products_division", "products_category", "products_active"):
        st.session_state[key] = "Tất cả"


SALES_PERIODS = {
    "7 ngày gần nhất": 7,
    "30 ngày gần nhất": 30,
    "90 ngày gần nhất": 90,
    "180 ngày gần nhất (khoảng 6 tháng)": 180,
    "365 ngày gần nhất (khoảng 12 tháng)": 365,
    "Toàn bộ dữ liệu": None,
    "Tùy chỉnh thời gian": None,
}


def sales_period_filter(earliest, latest):
    if earliest is None or latest is None:
        st.info("Chưa có lịch sử bán hàng để chọn kỳ thống kê.")
        return None, None
    with st.expander("Kỳ bán hàng lịch sử"):
        period = st.selectbox(
            "Khoảng thời gian",
            list(SALES_PERIODS),
            index=2,
            key="sales_period",
        )
        if period == "Tùy chỉnh thời gian":
            default_start, default_end = st.session_state.get(
                "sales_last_range", sales_period_bounds(earliest, latest, 90)
            )
            left, right = st.columns(2)
            start = left.date_input(
                "Từ ngày bán", min(max(default_start, earliest), latest),
                min_value=earliest, max_value=latest,
                format="DD/MM/YYYY", key="sales_start",
            )
            end = right.date_input(
                "Đến ngày bán", min(max(default_end, earliest), latest),
                min_value=earliest, max_value=latest,
                format="DD/MM/YYYY", key="sales_end",
            )
        else:
            start, end = sales_period_bounds(earliest, latest, SALES_PERIODS[period])
            st.session_state.sales_last_range = (start, end)
            st.caption(f"{start:%d/%m/%Y} – {end:%d/%m/%Y}")
        st.caption(
            f"Dữ liệu bán từ {earliest:%d/%m/%Y} đến {latest:%d/%m/%Y}. "
            "Doanh thu, lượng bán và biểu đồ theo kỳ đã chọn. Tồn và phiếu chờ theo hiện tại."
        )
    return start, end


def overview(ctx):
    bounds = ctx.history(
        "SELECT date(min(date)) lo,date(max(date)) hi FROM historical.sales"
    ).iloc[0]
    latest = pd.Timestamp(bounds.hi).date() if bounds.hi else None
    earliest = pd.Timestamp(bounds.lo).date() if bounds.lo else None
    start, end = sales_period_filter(earliest, latest)
    if start and end and start > end:
        st.warning("Ngày bắt đầu sau ngày kết thúc. Vui lòng chọn lại kỳ bán.")
        return
    where = " WHERE substr(date,1,10) BETWEEN ? AND ?" + (
        " AND store_id=?" if ctx.store else ""
    )
    args = (str(start or "0001-01-01"), str(end or "9999-12-31"), *ctx.args)
    if start and end:
        st.caption(
            f"Kỳ bán: {start:%d/%m/%Y} – {end:%d/%m/%Y} "
            f"· {(end - start).days + 1:,} ngày"
        )

    with st.spinner("Đang tải chỉ số trong phạm vi đã chọn…"):
        total = business_totals(ctx.con, ctx.user, ctx.store, start, end)
        comments = []
        if start and end and latest and end <= latest:
            prior = start - timedelta(days=(end - start).days + 1)
            if prior >= earliest:
                coverage = ctx.history(
                    "SELECT date(min(date)) lo,date(max(date)) hi FROM historical.sales"
                    + ctx.scope,
                    ctx.args,
                ).iloc[0]
                if (
                    coverage.lo
                    and coverage.lo <= str(prior)
                    and coverage.hi >= str(end)
                ):
                    previous = business_totals(
                        ctx.con, ctx.user, ctx.store, prior, start - timedelta(days=1)
                    )
                    comments = [
                        change_text(label, total[k], previous[k])
                        for k, label in [
                            ("revenue", "Doanh thu"),
                            ("gross_sales", "Lượng bán"),
                        ]
                    ]
                    comments = [t for t in comments if t]
        inventory = inventory_view(ctx.con, ctx.user, ctx.store)
        alerts = live_stock(ctx.con, ctx.user, ctx.store)
    summary, report = st.tabs(["Chỉ số chính", "Báo cáo kinh doanh"])
    with report:
        with st.expander("Doanh thu, giá vốn và lợi nhuận theo tháng"):
            business_report(ctx, where, args)
    with summary:
        metric_row(
            [
                ("Doanh thu ròng lịch sử", f"{total['revenue']:,.0f}"),
                ("Lượng bán ra quan sát", f"{total['gross_sales']:,.0f}"),
                ("Tồn kho demo đã biết", f"{inventory.qty.sum():,.0f}"),
                (
                    "SKU tại kho có nguy cơ thiếu",
                    f"{alerts.risk.isin(['Cao','Trung bình']).sum():,}",
                ),
            ],
            "overview",
        )
        st.caption(
            f"{inventory.product_id.nunique():,} SKU · {1 if ctx.store else inventory.store_id.nunique()} cửa hàng · Đơn vị tiền tệ nguồn chưa xác định."
        )
        st.info(
            f"{inventory.loc[inventory.qty.isna(), 'product_id'].nunique():,} SKU có kho chưa biết tồn. {alerts.risk.eq('Chưa đánh giá').sum():,} cặp SKU–kho thiếu ngưỡng hoặc tồn để đánh giá."
        )
        grouped = ctx.con.execute(
            "SELECT 1 FROM sqlite_master WHERE name='movement_groups'"
        ).fetchone()
        identifier = "COALESCE(g.document_id,m.id)" if grouped else "m.id"
        join = " LEFT JOIN movement_groups g ON g.line_id=m.id" if grouped else ""
        pending = ctx.query(
            f"SELECT {identifier} document_id,m.kind,m.product_id,m.qty,m.store_id,m.destination FROM movements m"
            + join
            + " WHERE m.status='pending'"
            + (" AND (m.store_id=? OR m.destination=?)" if ctx.store else ""),
            (ctx.store, ctx.store) if ctx.store else (),
        )
        if comments:
            st.caption(
                " · ".join(comments) + f" so với kỳ trước ({(end-start).days+1} ngày)."
            )
        excess = alerts.get("excess_units", pd.Series(dtype=float)).gt(0).sum()
        st.subheader("Việc cần xử lý")
        buttons = st.columns(4)
        for button, status, count in zip(
            buttons, ["Hết hàng", "Sắp hết hàng", "Tồn dư"],
            [alerts.status.eq("Hết hàng").sum(), alerts.status.eq("Sắp hết hàng").sum(),
             alerts.status.eq("Tồn dư").sum()],
        ):
            button.button(
                f"{status} · {count:,}", on_click=open_stock_filter,
                args=(status,), key="goto_" + status, width="stretch",
            )
        buttons[3].button(
            f"Phiếu chờ · {pending.document_id.nunique():,}",
            on_click=open_pending, width="stretch",
        )
        st.caption(f"{alerts.order.gt(0).sum():,} cặp SKU–kho cần bổ sung · {excess:,} dư sau giữ chỗ")
        with st.expander("Ưu tiên nhập và phiếu chờ duyệt"):
            replenishment(ctx, alerts, "home")
            show(pending, "Dòng chờ duyệt")
            if not pending.empty:
                st.button("Mở lịch sử phiếu chờ", on_click=open_pending)
        overview_charts(ctx, where, args)
        with st.expander("Sản phẩm bán chạy và phân tích ABC"):
            sales = ctx.history(
                "SELECT product_id,sum(gross_sales) units,sum(revenue) revenue FROM sales"
                + where
                + " GROUP BY product_id ORDER BY revenue DESC",
                args,
            )
            if sales.empty:
                st.info("Không có giao dịch bán trong kỳ.")
                return
            chart(
                px.bar(sales.nlargest(10, "units"), x="product_id", y="units"),
                "Top 10 theo lượng bán giảm dần",
            )
            positive = sales[sales.revenue.gt(0)].copy()
            if not positive.empty:
                positive["share"] = positive.revenue.cumsum() / positive.revenue.sum()
                positive["abc"] = pd.cut(
                    positive.share, [0, 0.8, 0.95, 1.001], labels=["A", "B", "C"]
                )
                chart(
                    px.line(positive.reset_index(drop=True), y="share"),
                    "Pareto theo thứ hạng doanh thu dương",
                )
                chart(
                    px.bar(
                        positive.groupby(
                            "abc", observed=True, as_index=False
                        ).revenue.sum(),
                        x="abc",
                        y="revenue",
                    ),
                    "ABC theo doanh thu dương trong phạm vi chọn",
                )


def overview_charts(ctx, where, args):
    frame = ctx.history(
        "SELECT substr(date,1,7) month,SUM(revenue) revenue,SUM(gross_sales) units FROM sales"
        + where
        + " GROUP BY month ORDER BY month",
        args,
    )
    if frame.empty:
        return
    categories = ctx.history(
        "SELECT p.category,SUM(s.revenue) revenue FROM sales s JOIN historical.products p USING(product_id)"
        + where
        + " GROUP BY p.category ORDER BY revenue DESC LIMIT 10",
        args,
    )
    line, bar = st.columns([1.1, 1], gap="medium")
    with line:
        chart(
            px.line(
                frame,
                x="month",
                y="revenue",
                markers=True,
                labels={"month": "Tháng", "revenue": "Doanh thu ròng"},
                title="Xu hướng doanh thu",
            ),
            "Doanh thu theo tháng trong dữ liệu lịch sử",
            height=360,
        )
    with bar:
        import textwrap

        figure = px.bar(
            categories,
            x="revenue",
            y="category",
            orientation="h",
            labels={"category": "", "revenue": "Doanh thu ròng"},
            title="Danh mục theo doanh thu",
        )
        figure.update_yaxes(
            tickvals=categories.category,
            ticktext=[
                "<br>".join(textwrap.wrap(str(value), 23))
                for value in categories.category
            ],
            automargin=True,
        )
        chart(figure, "Doanh thu theo danh mục trong phạm vi đã chọn", height=360)


def products(ctx):
    listing, analysis = st.tabs(["Danh sách sản phẩm", "Phân tích tồn kho"])
    with listing:
        display = inventory_view(ctx.con, ctx.user, ctx.store)
        live = live_stock(ctx.con, ctx.user, ctx.store)
        display = display.merge(
            live[
                [
                    "product_id",
                    "store_id",
                    "priority",
                    "action",
                    "processing",
                    "minimum",
                    "target",
                    "status",
                    "pending_qty",
                    "order",
                    "reserved",
                ]
            ],
            on=["product_id", "store_id"],
            how="left",
            validate="one_to_one",
        )
        display = display.sort_values(
            ["priority", "order", "qty"],
            ascending=[True, False, True],
            na_position="last",
        )
        pairs = display[display.store_id.notna()]
        metric_row(
            [
                ("SKU trong phạm vi", f"{display.product_id.nunique():,}"),
                (
                    "Tồn đã biết (đơn vị)",
                    f"{pairs.qty.sum():,.0f}" if pairs.qty.notna().any() else "—",
                ),
                ("Cặp SKU–kho hết hàng", f"{pairs.qty.eq(0).sum():,}"),
                ("Cặp SKU–kho chưa biết tồn", f"{pairs.qty.isna().sum():,}"),
            ],
            "products",
        )
        with st.container(border=True, key="ui_card_product_filters"):
            search, c3 = st.columns([2, 1])
            term = search.text_input(
                "Tìm mã hoặc tên sản phẩm",
                key="products_search",
                placeholder="Nhập mã SKU hoặc mô tả sản phẩm…",
            )
            display = display[
                display.product_id.str.contains(term, case=False, regex=False)
                | display.description.fillna("").str.contains(
                    term, case=False, regex=False
                )
            ]
            c1, c2, c4 = st.expander("Lọc theo ngành, danh mục và kinh doanh").columns(3)
            division = c1.selectbox(
                "Ngành hàng",
                ["Tất cả"] + sorted(display.division.dropna().unique()),
                key="products_division",
            )
            if division != "Tất cả":
                display = display[display.division.eq(division)]
            category = c2.selectbox(
                "Danh mục",
                ["Tất cả"] + sorted(display.category.dropna().unique()),
                key="products_category",
            )
            if category != "Tất cả":
                display = display[display.category.eq(category)]
            stock_state = c3.selectbox(
                "Trạng thái tồn",
                [
                    "Tất cả",
                    "Còn hàng",
                    "Hết hàng",
                    "Sắp hết hàng",
                    "An toàn",
                    "Tồn dư",
                    "Thiếu dữ liệu",
                    "Chưa biết tồn",
                    "Chưa gắn kho",
                ],
                key="products_stock_state",
            )
            active = c4.selectbox(
                "Trạng thái kinh doanh",
                ["Tất cả", "Đang kinh doanh", "Ngừng kinh doanh"],
                key="products_active",
            )
            filters = [str(x) for x in (division, category, active) if x != "Tất cả"]
            if filters:
                st.caption("Đang lọc theo " + " · ".join(filters))
            if stock_state != "Tất cả":
                display = display[
                    display.stock_state.eq(stock_state) | display.status.eq(stock_state)
                ]
            if active != "Tất cả":
                display = display[display.active.eq(int(active == "Đang kinh doanh"))]
            display["action"] = display.action.mask(
                display.slow_moving.eq(True) & display.status.eq("An toàn"),
                "Tạm hạn chế nhập",
            )
            counts, export = st.columns([4, 1], vertical_alignment="center")
            counts.caption(
                f"{display.product_id.nunique():,} SKU phù hợp · {len(display):,} dòng tồn kho"
            )
            display = display.copy()
            display["status"] = display.status.fillna(display.stock_state)
            display.loc[display.qty.isna(), "status"] = display.stock_state
            columns = [
                "product_id",
                "description",
                "store_id",
                "qty",
                "status",
                "minimum",
                "target",
                "action",
                "processing",
                "pending_qty",
                "reserved",
                "order",
                "active",
                "supplier",
            ]
            with export:
                download(display[columns], "san_pham_ton_kho", ctx.store)
        show(display[columns], "Tồn ghi nhận và ngưỡng theo kho · ô trống là chưa biết")
        if display.empty:
            st.info("Không có sản phẩm phù hợp bộ lọc.")
            return
        with st.expander("Lịch sử và thao tác nhanh"):
            names = (
                display.drop_duplicates("product_id")
                .set_index("product_id")
                .description.to_dict()
            )
            pid = st.selectbox(
                "Sản phẩm",
                list(names),
                format_func=lambda x: f"{x} · {names[x]}",
                key="detail_product",
            )
            rows = display[display.product_id.eq(pid)]
            stores = rows.store_id.dropna().tolist()
            if not stores and ctx.manager:
                stores = [
                    r[0]
                    for r in ctx.con.execute(
                        "SELECT store_id FROM stores ORDER BY store_id"
                    )
                ]
            if stores:
                store = st.selectbox("Kho giao dịch", stores, key="detail_store")
                pair = rows[rows.store_id.eq(store)]
                item = rows.iloc[0]
                st.write(
                    f"**{pid} · {item.description}** · {item.category} · {item.brand} · {item.unit} · {item.supplier}"
                )
                if not pair.empty:
                    item = pair.iloc[0]
                    available = (
                        max(0, item.qty - item.reserved)
                        if pd.notna(item.qty) and pd.notna(item.reserved)
                        else "—"
                    )
                    avg = (
                        f"{item.recent_units/28:.2f}"
                        if item.has_sales
                        else "chưa đủ dữ liệu"
                    )
                    st.caption(
                        f"{store} · Tồn {item.qty if pd.notna(item.qty) else '—'} · Khả dụng {available} · Bán bình quân 28 ngày cuối {avg} · {item.status}"
                    )
                    if item.slow_moving:
                        st.caption(
                            f"{int(item.days_since_sale)} ngày chưa bán tại mốc lịch sử. Xem xét hạn chế nhập thêm."
                        )
                history = ctx.query(
                    """SELECT id,kind,qty,status,store_id,destination,created_by,created_at,approved_by,approved_at
                    FROM movements WHERE product_id=? AND (store_id=? OR destination=?) ORDER BY id DESC""",
                    (pid, store, store),
                )
                if history.empty:
                    st.caption("Chưa có phiếu tại kho này.")
                else:
                    show(history, "Lịch sử giao dịch của sản phẩm")
                if rows.active.iloc[0]:
                    left, right = st.columns(2)
                    left.button(
                        "Kiểm kê",
                        key="quick_count",
                        on_click=open_movement,
                        args=("COUNT", pid, store),
                    )
                    if (
                        not pair.empty
                        and pair.qty.notna().all()
                        and not pair.pending_qty.iloc[0]
                    ):
                        row = pair.iloc[0]
                        amount = int(row.order) if pd.notna(row.order) else 0
                        snapshot = (
                            (int(row.qty), int(row.minimum), int(row.target))
                            if amount
                            else None
                        )
                        note = (
                            f"Bổ sung từ {snapshot[0]} lên {snapshot[2]} đơn vị"
                            if amount
                            else ""
                        )
                        right.button(
                            "Nhập hàng",
                            key="quick_in",
                            on_click=open_movement,
                            args=("IN", pid, store, amount, note, snapshot),
                        )
    with analysis:
        with st.expander("Lịch sử bán, snapshot và tình trạng chậm bán"):
            show(
                display[
                    [
                        "product_id",
                        "store_id",
                        "has_sales",
                        "has_inventory",
                        "has_snapshot",
                        "is_demo_product",
                        "recent_units",
                        "last_sale",
                        "days_since_sale",
                        "slow_moving",
                    ]
                ]
            )
        if ctx.manager:
            choice = st.selectbox(
                "Phân tích lịch sử toàn hệ thống",
                [
                    "ABC",
                    "Hàng chậm bán",
                    "Biến động bất thường",
                    "Luân chuyển gần đúng",
                ],
            )
            st.caption(
                {
                    "ABC": "Nhóm A đóng góp doanh thu cao, cần ưu tiên theo dõi. Kiểm tra hàng dư trước khi nhập.",
                    "Hàng chậm bán": "Còn tồn ghi nhận và ít nhất 30 ngày không bán. Xem xét hạn chế nhập thêm.",
                    "Biến động bất thường": "So sánh hai kỳ 28 ngày. Nếu bán tăng mạnh, hãy kiểm tra lượng khả dụng.",
                    "Luân chuyển gần đúng": "Giá vốn 28 ngày chia giá trị tồn bình quân đã ghi nhận. Thiếu khoảng tồn có thể làm lệch tỷ lệ.",
                }[choice]
            )
            a = ctx.history("SELECT * FROM analytics")
            a = a[a.product_id.isin(display.product_id)]
            if choice == "ABC":
                chart(
                    px.bar(
                        a.groupby("abc", as_index=False).revenue.sum(),
                        x="abc",
                        y="revenue",
                    ),
                    "Doanh thu theo nhóm ABC",
                )
            elif choice == "Hàng chậm bán":
                show(a[a.slow_moving.eq(1)])
            elif choice == "Biến động bất thường":
                show(a[a.unusual.eq(1)])
            elif (RES / "turnover.csv").exists():
                turnover = pd.read_csv(RES / "turnover.csv")
                show(turnover[turnover.product_id.isin(display.product_id)])
            st.caption(
                "Hàng chậm: còn tồn ghi nhận, ≥30 ngày không bán. Turnover là proxy trên phần tồn đã biết, không phải tuổi hàng hay vòng quay chính xác."
            )


def movements(ctx):
    entry, history, report = st.tabs(
        ["Tạo phiếu", "Lịch sử và duyệt phiếu", "Báo cáo nhập – xuất – tồn"],
        key="movement_tabs",
        on_change="rerun",
    )
    if entry.open:
        with entry:
            movement_form(ctx)
    elif history.open:
        with history:
            movement_history(ctx)
    elif report.open:
        with report:
            stock_reports(ctx)


def movement_form(ctx):
    if st.session_state.pop("reset_movement", False):
        for widget in ("move_note", "extra_lines", "move_qty"):
            st.session_state.pop(widget, None)
    stores = ctx.query(
        "SELECT store_id FROM stores ORDER BY store_id"
    ).store_id.tolist()
    ids = ctx.query(
        "SELECT product_id FROM products WHERE active=1 ORDER BY product_id"
    ).product_id.tolist()
    with st.container(key="ui_card_movement_form", border=True):
        c1, c2 = st.columns(2)
        source = c1.selectbox(
            "Kho nguồn", stores if ctx.manager else [ctx.store], key="move_source"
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
    if not ids or not source:
        st.info("Chưa có sản phẩm hoặc kho khả dụng.")
        return
    names = dict(ctx.con.execute("SELECT product_id,description FROM products"))
    product_col, quantity_col = st.columns([3, 1])
    pid = product_col.selectbox(
        "Mã và tên sản phẩm", ids,
        format_func=lambda x: f"{x} · {names[x] or ''}", key="move_product"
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
            if st.session_state.get("move_qty", 0) == st.session_state.get(
                "previous_qty", 0
            ):
                st.session_state.move_qty = preset
            st.session_state.move_note = ""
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
    blocked = False
    if kind == "IN" and not current.empty and current.pending_qty.iloc[0] > 0:
        st.warning("Kho đã có phiếu chờ nhập. Hãy kiểm tra phiếu hiện có.")
        blocked = True
    for warehouse in ([source, dest] if kind == "TRANSFER" else [source]):
        pair = (
            current
            if warehouse == source
            else live_stock(ctx.con, ctx.user, warehouse, pid)
        )
        if pair.empty or pd.isna(pair.stock.iloc[0]):
            st.info(f"{warehouse} chưa biết tồn, cần kiểm kê.")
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
        with st.container(key=f"stock_preview_{warehouse}", border=True):
            st.caption(f"{warehouse} · {pid} · Dự kiến sau khi duyệt dòng này")
            for col, label, number in zip(
                st.columns(3), ("Tồn hiện tại", "Thay đổi", "Tồn sau duyệt"),
                (f"{before:,}", f"{after-before:+,}", f"{after:,}"),
            ):
                col.metric(label, number)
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
    with st.form("movement_form", enter_to_submit=False):
        extra = ""
        if snapshot is None:
            with st.expander("Thêm sản phẩm khác vào phiếu"):
                extra = st.text_area(
                    "Mỗi dòng gồm mã SKU và số lượng, cách nhau bằng dấu phẩy",
                    placeholder="PROD-100043,5", key="extra_lines",
                )
                st.caption("Các dòng đã nhập vẫn được gửi khi thu gọn mục này.")
        note = st.text_input("Ghi chú", key="move_note")
        go = st.form_submit_button(
            "Tạo phiếu chờ duyệt", type="primary", key="move_submit", disabled=blocked or (kind != "COUNT" and qty == 0)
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
    st.caption(
        "Chỉ cập nhật tồn khi Quản lý duyệt. Kho chưa có số tồn phải kiểm kê trước khi nhập, xuất hoặc điều chuyển."
    )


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
    section("Lịch sử và phê duyệt", "Theo dõi từng phiếu trước và sau khi cập nhật tồn")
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
    )
    if status != "Tất cả":
        frame = frame[frame.status.eq(status)]
    if filter_kind != "Tất cả":
        frame = frame[frame.kind.eq(filter_kind)]
    show(frame, "Lịch sử phiếu ở cả kho nguồn và kho nhận")
    if ctx.manager:
        pending = frame[frame.status.eq("pending")]
        if not pending.empty:
            mid = st.selectbox(
                "Phiếu chờ duyệt",
                pending.document_id.unique().tolist(),
                key="approve_id",
            )
            details = pending[pending.document_id.eq(mid)]
            show(details, "Kiểm tra toàn bộ dòng trước khi duyệt")
            label = (
                "Đã nhận đủ hàng và xác nhận cập nhật tồn"
                if details.kind.iloc[0] == "IN"
                else "Xác nhận giao dịch và số lượng thực tế"
            )
            confirmed = st.checkbox(label, key=f"confirm_{mid}")
            a, b = st.columns(2)
            if a.button("Duyệt và cập nhật tồn", type="primary", key="approve_submit"):
                if confirmed:
                    action(lambda: approve(ctx.con, ctx.user, int(mid)))
                else:
                    st.warning("Cần xác nhận trước khi duyệt.")
            reason = st.text_input("Lý do từ chối", key=f"reject_{mid}")
            if b.button("Xác nhận từ chối phiếu", key="reject_submit"):
                action(lambda: reject(ctx.con, ctx.user, int(mid), reason))
    download(frame, "phieu_kho", ctx.store)


def business_report(ctx, where, args):
    section(
        "Kết quả kinh doanh",
        "Doanh thu, giá vốn, lượng bán và hàng trả trong dữ liệu lịch sử",
    )
    frame = ctx.history(
        "SELECT substr(date,1,7) month,SUM(revenue) revenue,SUM(cogs) cogs,SUM(revenue-cogs) gross_profit,100.0*SUM(revenue-cogs)/NULLIF(SUM(revenue),0) gross_margin,SUM(gross_sales) gross_sales,SUM(returns) returns,SUM(net_sales) net_sales FROM sales"
        + where
        + " GROUP BY month ORDER BY month",
        args,
    )
    st.subheader("Doanh thu và lượng bán lịch sử")
    show(frame)
    download(frame, "bao_cao_ban_hang", ctx.store, args[:2])


def stock_reports(ctx):
    st.subheader("Nhập – xuất – tồn demo")
    st.caption(
        "Ngày UTC theo sổ sau migration v1. Để trống để xem toàn kỳ. Tồn đầu + nhập − xuất + điều chỉnh = tồn cuối. Điều chuyển ghi tại cả hai kho; tồn đầu chưa biết giữ trống."
    )
    start = st.date_input("Từ ngày", value=None, key="ledger_start")
    end = st.date_input("Đến ngày", value=None, key="ledger_end")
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
    show(report, "Đối soát tồn đầu, nhập, xuất, kiểm kê và tồn cuối")
    if report.reconciliation_difference.dropna().ne(0).any():
        st.error("Có chênh lệch đối soát; cần kiểm tra sổ kho.")
    download(report, "nhap_xuat_ton", ctx.store, (start, end))
    sql = "SELECT l.*,m.kind,m.created_by,m.approved_by FROM stock_ledger l JOIN movements m ON m.id=l.movement_id"
    ledger = ctx.query(
        sql + (" WHERE l.store_id=?" if ctx.store else "") + " ORDER BY l.id DESC",
        ctx.args,
    )
    if start:
        ledger = ledger[ledger.created_at.str[:10] >= str(start)]
    if end:
        ledger = ledger[ledger.created_at.str[:10] <= str(end)]
    show(ledger, "Sổ biến động nhập, xuất và kiểm kê demo")
    download(ledger, "so_bien_dong", ctx.store, (start, end))
