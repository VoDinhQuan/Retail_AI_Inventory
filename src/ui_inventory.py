import pandas as pd
import plotly.express as px
import streamlit as st
from src.operations import create, approve, reject, stock_report
from src.ui_common import show, chart, download, action, RES
from src.reporting import inventory_view, business_totals, alert_view
from src.ui_design import section


def overview(ctx):
    from src.ui_design import metric_row

    with st.spinner("Đang tải chỉ số trong phạm vi đã chọn…"):
        total = business_totals(ctx.con, ctx.user, ctx.store)
        inventory = inventory_view(ctx.con, ctx.user, ctx.store)
        alerts = alert_view(ctx.con, ctx.user, ctx.store, _pairs=inventory)
    business = [
        ("Doanh thu ròng lịch sử", f"{total['revenue']:,.0f}"),
        ("Lượng bán ra quan sát", f"{total['gross_sales']:,.0f}"),
        ("SKU trong phạm vi", f"{inventory.product_id.nunique():,}"),
        (
            "Cửa hàng trong phạm vi",
            f"{1 if ctx.store else inventory.store_id.nunique():,}",
        ),
    ]
    health = [
        ("Tồn demo đã biết", f"{inventory.qty.sum():,.0f}"),
        ("Cặp SKU–kho tồn 0", f"{inventory.qty.eq(0).sum():,}"),
        ("SKU có nguy cơ thiếu", f"{alerts.risk.isin(['Cao','Trung bình']).sum():,}"),
        (
            "SKU dư mức mục tiêu",
            f"{alerts.get('excess_units',pd.Series(dtype=float)).gt(0).sum():,}",
        ),
    ]
    if ctx.manager:
        section(
            "Hiệu quả kinh doanh",
            "Toàn kỳ dữ liệu lịch sử · Đơn vị tiền tệ nguồn chưa xác định",
        )
        metric_row(business, "business")
        metric_row(
            [
                ("Giá vốn bán", f"{total['cogs']:,.0f}"),
                ("Lợi nhuận gộp", f"{total['gross_profit']:,.0f}"),
                (
                    "Biên lợi nhuận gộp",
                    (
                        f"{total['gross_margin']:.2f}%"
                        if total["gross_margin"] is not None
                        else "Chưa có"
                    ),
                ),
            ],
            "financial",
        )
    section(
        "Sức khỏe tồn kho" if ctx.manager else "Tình hình kho được phân công",
        "Trạng thái vận hành demo · không phải tồn kho trực tiếp của doanh nghiệp",
    )
    metric_row(health, "inventory")
    assessed = alerts.risk.isin(["Cao", "Trung bình", "Thấp"]).sum()
    with st.container(border=True, key="ui_card_coverage"):
        left, right = st.columns([2, 1])
        with left:
            st.markdown("**Độ bao phủ đánh giá rủi ro**")
            st.caption(
                f"{assessed:,}/{len(alerts):,} SKU có mức rủi ro Cao / Trung bình / Thấp; các SKU còn lại không mặc định an toàn."
            )
            st.progress(float(assessed / len(alerts)) if len(alerts) else 0.0)
        with right:
            st.metric(
                "SKU chưa đủ dữ liệu", f"{alerts.risk.eq('Chưa đánh giá').sum():,}"
            )
        st.caption(
            f"{inventory.qty.isna().sum():,} dòng chưa có số tồn. Cảnh báo dùng Lead Time nhà cung cấp, review 7 ngày, buffer 25%."
        )
    if not ctx.manager:
        section(
            "Giao dịch gần đây",
            "Chỉ kho được phân công · mở trang Nhập – xuất – kiểm kê để thao tác",
        )
        recent = ctx.query(
            "SELECT id,kind,product_id,qty,status,created_at FROM movements WHERE store_id=? OR destination=? ORDER BY id DESC LIMIT 5",
            (ctx.store, ctx.store),
        )
        if recent.empty:
            st.info("Chưa có phiếu tại kho được phân công.")
        else:
            show(recent, "Năm giao dịch gần nhất tại kho được phân công")
        with st.expander("Hiệu quả bán hàng lịch sử tại cửa hàng"):
            metric_row(business, "store_business")
    section(
        "Phân tích kinh doanh", "Doanh thu và danh mục cùng phạm vi cửa hàng đã chọn"
    )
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
            title="Danh mục dẫn đầu",
        )
        figure.update_yaxes(
            tickvals=categories.category,
            ticktext=[
                "<br>".join(textwrap.wrap(str(value), 23))
                for value in categories.category
            ],
            automargin=True,
        )
        chart(figure, "Doanh thu danh mục đúng phạm vi cửa hàng đã chọn", height=360)
    with st.expander("Chi tiết doanh thu theo tháng"):
        show(frame)
        st.caption(
            f"Hàng trả: {total['returns']:,.0f} • Bán ròng: {total['net_sales']:,.0f}"
        )
    st.caption(
        f"Giá trị tồn demo có giá vốn: {inventory.stock_value.sum():,.0f}; {(inventory.qty.notna() & inventory.unit_cost.isna()).sum():,} cặp có số tồn nhưng chưa có giá vốn, không gán giá vốn 0."
    )
    st.caption(
        "Đơn vị tiền tệ nguồn chưa xác định. Tồn 0 chỉ tính cặp đã ghi nhận; cặp chưa có tồn vẫn là chưa biết."
    )


def products(ctx):
    section(
        "Danh mục hàng hóa",
        "Tìm kiếm và lọc trong phạm vi đã chọn · tồn chưa biết được giữ riêng",
    )
    with st.container(border=True, key="ui_card_product_filters"):
        term = st.text_input("Tìm mã hoặc tên sản phẩm", key="products_search")
        display = inventory_view(ctx.con, ctx.user, ctx.store)
        display = display[
            display.product_id.str.contains(term, case=False, regex=False)
            | display.description.fillna("").str.contains(term, case=False, regex=False)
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
    st.caption(
        f"{display.product_id.nunique():,} SKU phù hợp. Cửa hàng chỉ liệt kê cặp từng ghi nhận hoặc đã xác lập tồn demo; không đưa SKU chưa từng có tại kho thành tồn chưa biết."
    )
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
    download(display, "san_pham_ton_kho")
    if display.empty:
        st.info("Không có sản phẩm phù hợp bộ lọc.")
        return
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
            ["ABC", "Hàng chậm bán", "Biến động bất thường", "Luân chuyển gần đúng"],
        )
        a = ctx.history("SELECT * FROM analytics")
        a = a[a.product_id.isin(display.product_id)]
        if choice == "ABC":
            chart(
                px.bar(
                    a.groupby("abc", as_index=False).revenue.sum(), x="abc", y="revenue"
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
    section("Tạo phiếu kho", "Nhập, xuất, kiểm kê và điều chuyển theo quyền được cấp")
    stores = ctx.query(
        "SELECT store_id FROM stores ORDER BY store_id"
    ).store_id.tolist()
    ids = ctx.query(
        "SELECT product_id FROM products WHERE active=1 ORDER BY product_id"
    ).product_id.tolist()
    with st.container(key="ui_card_movement_form"), st.form("movement_form"):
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
        product_col, quantity_col = st.columns([3, 1])
        pid = product_col.selectbox("SKU", ids, key="move_product")
        qty = quantity_col.number_input(
            "Số lượng (kiểm kê: số đếm thực tế)", min_value=0, step=1, key="move_qty"
        )
        dest = (
            st.selectbox(
                "Kho nhận (dùng cho điều chuyển)", stores, key="move_destination"
            )
            if ctx.manager
            else None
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
            )
        )
    st.caption(
        "Chỉ cập nhật tồn khi Quản lý duyệt. Kho chưa có số tồn phải kiểm kê trước khi nhập, xuất hoặc điều chuyển."
    )
    sql = "SELECT * FROM movements"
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
            mid = st.selectbox("Phiếu chờ duyệt", pending.id.tolist(), key="approve_id")
            a, b = st.columns(2)
            if a.button("Duyệt và cập nhật tồn", type="primary", key="approve_submit"):
                action(lambda: approve(ctx.con, ctx.user, int(mid)))
            if b.button("Từ chối phiếu", key="reject_submit"):
                action(lambda: reject(ctx.con, ctx.user, int(mid)))
    download(frame, "phieu_kho")


def reports(ctx):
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
    st.subheader("Nhập – xuất – tồn demo")
    st.caption(
        "Kỳ báo cáo từ thời điểm migration v1 đến hiện tại. Tồn đầu + nhập − xuất + điều chỉnh = tồn cuối. Điều chuyển ghi tại cả hai kho; tồn đầu chưa biết giữ trống."
    )
    report = stock_report(ctx.con, ctx.user, ctx.store)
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
    show(ledger, "Sổ biến động nhập, xuất và kiểm kê demo")
    download(ledger, "so_bien_dong")
