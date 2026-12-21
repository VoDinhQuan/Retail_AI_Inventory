import pandas as pd
import plotly.express as px
import streamlit as st
from src.operations import create, approve, reject, stock_report
from src.ui_common import show, chart, download, action, RES
from src.reporting import inventory_view, business_totals, alert_view
from src.ui_design import section, metric_row


def overview(ctx):

    with st.spinner("Đang tải chỉ số trong phạm vi đã chọn…"):
        total = business_totals(ctx.con, ctx.user, ctx.store)
        inventory = inventory_view(ctx.con, ctx.user, ctx.store)
        alerts = alert_view(ctx.con, ctx.user, ctx.store, _pairs=inventory)
    summary, report = st.tabs(["Chỉ số chính", "Báo cáo kinh doanh"])
    with report:
        with st.expander("Doanh thu, giá vốn và lợi nhuận theo tháng"):
            business_report(ctx)
    with summary:
        metric_row(
            [
                ("Doanh thu ròng lịch sử", f"{total['revenue']:,.0f}"),
                ("Lượng bán ra quan sát", f"{total['gross_sales']:,.0f}"),
                ("Tồn kho demo đã biết", f"{inventory.qty.sum():,.0f}"),
                (
                    "Sản phẩm có nguy cơ thiếu hàng",
                    f"{alerts.risk.isin(['Cao','Trung bình']).sum():,}",
                ),
            ],
            "overview",
        )
        st.caption(
            f"{inventory.product_id.nunique():,} SKU · {1 if ctx.store else inventory.store_id.nunique()} cửa hàng · Đơn vị tiền tệ nguồn chưa xác định."
        )
        st.info(
            f"{inventory.loc[inventory.qty.isna(), 'product_id'].nunique():,} SKU có kho chưa biết tồn. {alerts.risk.eq('Chưa đánh giá').sum():,} SKU chưa đủ dữ liệu đánh giá rủi ro."
        )
        pending = ctx.query(
            "SELECT id,kind,product_id,qty,store_id FROM movements WHERE status='pending'"
            + (" AND (store_id=? OR destination=?)" if ctx.store else ""),
            (ctx.store, ctx.store) if ctx.store else (),
        )
        excess = alerts.get("excess_units", pd.Series(dtype=float)).gt(0).sum()
        st.caption(f"{excess} SKU dư so với mục tiêu · {len(pending)} dòng chờ duyệt")
        overview_charts(ctx)
        with st.expander("Ưu tiên nhập và phiếu chờ duyệt"):
            show(
                alerts[alerts.order.gt(0)]
                .sort_values("order", ascending=False)
                .head(10),
                "Top cần nhập",
            )
            show(pending, "Dòng chờ duyệt")
        with st.expander("Sản phẩm bán chạy và phân tích ABC"):
            sales = ctx.history(
                "SELECT product_id,sum(gross_sales) units,sum(revenue) revenue FROM sales"
                + ctx.scope
                + " GROUP BY product_id ORDER BY revenue DESC",
                ctx.args,
            )
            chart(
                px.bar(sales.nlargest(10, "units"), x="product_id", y="units"),
                "Top 10 theo lượng bán",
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


def overview_charts(ctx):
    frame = ctx.history(
        "SELECT substr(date,1,7) month,SUM(revenue) revenue,SUM(gross_sales) units FROM sales"
        + ctx.scope
        + " GROUP BY month ORDER BY month",
        ctx.args,
    )
    categories = ctx.history(
        "SELECT p.category,SUM(s.revenue) revenue FROM sales s JOIN historical.products p USING(product_id)"
        + (" WHERE s.store_id=?" if ctx.store else "")
        + " GROUP BY p.category ORDER BY revenue DESC LIMIT 10",
        ctx.args,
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
            term = st.text_input(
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
            c1, c2, c3, c4 = st.columns(4)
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
                ["Tất cả", "Còn hàng", "Hết hàng", "Chưa biết tồn", "Chưa gắn kho"],
                key="products_stock_state",
            )
            active = c4.selectbox(
                "Trạng thái kinh doanh",
                ["Tất cả", "Đang kinh doanh", "Ngừng kinh doanh"],
                key="products_active",
            )
            if stock_state != "Tất cả":
                display = display[display.stock_state.eq(stock_state)]
            if active != "Tất cả":
                display = display[display.active.eq(int(active == "Đang kinh doanh"))]
            counts, export = st.columns([4, 1], vertical_alignment="center")
            counts.caption(
                f"{display.product_id.nunique():,} SKU phù hợp · {len(display):,} dòng tồn kho"
            )
            with export:
                download(display, "san_pham_ton_kho")
        show(
            display[
                [
                    "product_id",
                    "description",
                    "supplier",
                    "store_id",
                    "qty",
                    "stock_state",
                    "active",
                ]
            ],
            "Sản phẩm và tồn kho demo; ô trống là chưa biết",
        )
        if display.empty:
            st.info("Không có sản phẩm phù hợp bộ lọc.")
            return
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
    with st.form("movement_form"):
        product_col, quantity_col = st.columns([3, 1])
        pid = product_col.selectbox("SKU", ids, key="move_product")
        qty = quantity_col.number_input(
            "Số lượng (kiểm kê: số đếm thực tế)", min_value=0, step=1, key="move_qty"
        )
        dest = (
            st.selectbox(
                "Kho nhận (dùng cho điều chuyển)", stores, key="move_destination"
            )
            if kind == "TRANSFER"
            else None
        )
        extra = st.text_area(
            "Dòng bổ sung (mỗi dòng ghi SKU,số lượng)", key="extra_lines"
        )
        note = st.text_input("Ghi chú", key="move_note")
        go = st.form_submit_button(
            "Tạo phiếu chờ duyệt", type="primary", key="move_submit"
        )
    if go:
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
            a, b = st.columns(2)
            if a.button("Duyệt và cập nhật tồn", type="primary", key="approve_submit"):
                action(lambda: approve(ctx.con, ctx.user, int(mid)))
            reason = st.text_input("Lý do từ chối")
            if b.button("Từ chối phiếu", key="reject_submit"):
                action(lambda: reject(ctx.con, ctx.user, int(mid), reason))
    download(frame, "phieu_kho")


def business_report(ctx):
    section(
        "Kết quả kinh doanh",
        "Doanh thu, giá vốn, lượng bán và hàng trả trong dữ liệu lịch sử",
    )
    frame = ctx.history(
        "SELECT substr(date,1,7) month,SUM(revenue) revenue,SUM(cogs) cogs,SUM(revenue-cogs) gross_profit,100.0*SUM(revenue-cogs)/NULLIF(SUM(revenue),0) gross_margin,SUM(gross_sales) gross_sales,SUM(returns) returns,SUM(net_sales) net_sales FROM sales"
        + ctx.scope
        + " GROUP BY month ORDER BY month",
        ctx.args,
    )
    st.subheader("Doanh thu và lượng bán lịch sử")
    show(frame)
    download(frame, "bao_cao_ban_hang")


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
    show(report, "Đối soát tồn đầu, nhập, xuất, kiểm kê và tồn cuối")
    if report.reconciliation_difference.dropna().ne(0).any():
        st.error("Có chênh lệch đối soát; cần kiểm tra sổ kho.")
    download(report, "nhap_xuat_ton")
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
    download(ledger, "so_bien_dong")
