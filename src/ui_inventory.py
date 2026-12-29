"""Overview, sales period and historical business report."""

from datetime import timedelta
import pandas as pd
import plotly.express as px
import streamlit as st
from src.automation import change_text, sales_period_bounds
from src.reporting import business_totals, overview_stock
from src.ui_common import chart, download, show, paged_table
from src.ui_design import metric_row, section
from src.ui_navigation import open_automatic, open_pending, open_stock_filter
from src.ui_replenishment import replenishment

SALES_PERIODS = {
    "7 ngày gần nhất": 7,
    "30 ngày gần nhất": 30,
    "90 ngày gần nhất": 90,
    "180 ngày gần nhất (khoảng 6 tháng)": 180,
    "365 ngày gần nhất (khoảng 12 tháng)": 365,
    "Toàn bộ dữ liệu": None,
    "Tùy chỉnh thời gian": None,
}


def sales_period_filter(earliest, latest, slot=None):
    if earliest is None or latest is None:
        st.info("Chưa có lịch sử bán hàng để chọn kỳ thống kê.")
        return None, None
    filters = slot if slot is not None else st
    dates = st
    period = filters.selectbox(
        "Kỳ bán hàng lịch sử",
        list(SALES_PERIODS),
        index=2,
        key="sales_period",
        icon=":material/date_range:",
        label_visibility="collapsed",
        help="Kỳ này chỉ lọc doanh thu, lượng bán và phân tích bán hàng.",
    )
    if period == "Tùy chỉnh thời gian":
        default_start, default_end = st.session_state.get(
            "sales_last_range", sales_period_bounds(earliest, latest, 90)
        )
        left, right = dates.columns(2)
        start = left.date_input(
            "Từ ngày bán",
            min(max(default_start, earliest), latest),
            min_value=earliest,
            max_value=latest,
            format="DD/MM/YYYY",
            key="sales_start",
        )
        end = right.date_input(
            "Đến ngày bán",
            min(max(default_end, earliest), latest),
            min_value=earliest,
            max_value=latest,
            format="DD/MM/YYYY",
            key="sales_end",
        )
    else:
        start, end = sales_period_bounds(earliest, latest, SALES_PERIODS[period])
        st.session_state.sales_last_range = (start, end)
        dates.caption(
            f"Kỳ bán {start:%d/%m/%Y} – {end:%d/%m/%Y} · Tồn kho và phiếu chờ tính theo hiện tại"
        )
    return start, end


def overview(ctx, *, period_slot=None):
    bounds = ctx.history(
        "SELECT date(min(date)) lo,date(max(date)) hi FROM historical.sales"
    ).iloc[0]
    latest = pd.Timestamp(bounds.hi).date() if bounds.hi else None
    earliest = pd.Timestamp(bounds.lo).date() if bounds.lo else None
    start, end = sales_period_filter(earliest, latest, period_slot)
    if start and end and start > end:
        st.warning("Ngày bắt đầu sau ngày kết thúc. Vui lòng chọn lại kỳ bán.")
        return
    where = " WHERE substr(date,1,10) BETWEEN ? AND ?" + (
        " AND store_id=?" if ctx.store else ""
    )
    args = (str(start or "0001-01-01"), str(end or "9999-12-31"), *ctx.args)
    summary, report = st.tabs(
        ["Chỉ số chính", "Báo cáo kinh doanh"], key="overview_tabs", on_change="rerun"
    )
    if report.open:
        with report:
            business_report(ctx, where, args)
        return
    with st.spinner("Đang tải chỉ số trong phạm vi đã chọn…"):
        total = business_totals(ctx.con, ctx.user, ctx.store, start, end)
        comments = ["Trong kỳ bán", "Đơn vị trong kỳ"]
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
                    for i, key in enumerate(("revenue", "gross_sales")):
                        trend = change_text("", total[key], previous[key]).strip()
                        if trend:
                            comments[i] = f"{trend.capitalize()} so với kỳ trước"
        inventory, alerts = overview_stock(ctx.con, ctx.user, ctx.store)
    with summary:
        metric_row(
            [
                ("Doanh thu ròng", f"{total['revenue']:,.0f}"),
                ("Số lượng đã bán", f"{total['gross_sales']:,.0f}"),
                (
                    "Tồn đã biết",
                    (
                        f"{inventory['units']:,.0f}"
                        if pd.notna(inventory["units"])
                        else "—"
                    ),
                ),
                (
                    "SKU–kho có nguy cơ thiếu",
                    f"{alerts.risk.isin(['Cao','Trung bình']).sum():,}",
                ),
            ],
            "overview",
            [
                *comments,
                f"{inventory['skus']:,} SKU ở {inventory['stores']:,} kho",
                "Hết hoặc sắp hết hàng",
            ],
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
        with st.container(key="overview_middle"):
            trend, tasks = st.columns([1.95, 1], gap="small")
            with trend:
                revenue_trend(
                    ctx,
                    where,
                    args,
                    daily=bool(start and end and (end - start).days < 90),
                )
            with tasks, st.container(key="ui_card_tasks", border=True, gap="small"):
                st.subheader("Việc cần xử lý", anchor=False)
                for status, icon in (
                    ("Hết hàng", "remove_shopping_cart"),
                    ("Sắp hết hàng", "schedule"),
                    ("Tồn dư", "inventory_2"),
                ):
                    count = alerts.status.eq(status).sum()
                    st.button(
                        f"{status} **{count:,}**",
                        icon=f":material/{icon}:",
                        on_click=open_stock_filter,
                        args=(status,),
                        key="goto_" + status,
                        width="stretch",
                    )
                no_limits = alerts.stock.notna() & alerts.target.isna()
                if no_limits.any():
                    st.caption(
                        f"{no_limits.sum():,} cặp có tồn ghi nhận nhưng chưa có ngưỡng. "
                        "Sắp hết và tồn dư chỉ tính được khi có ngưỡng."
                    )
                st.button(
                    f"Phiếu chờ duyệt **{pending.document_id.nunique():,}**",
                    icon=":material/assignment:",
                    on_click=open_pending,
                    key="goto_pending",
                    width="stretch",
                )
                st.button(
                    "Lập phiếu tự động",
                    icon=":material/auto_awesome:",
                    type="primary",
                    key="home_auto",
                    on_click=open_automatic,
                    width="stretch",
                )
        with st.expander(
            "Ưu tiên nhập và phiếu chờ duyệt", key="home_details", on_change="rerun"
        ) as details:
            if details.open:
                replenishment(ctx, alerts, "home")
                if not pending.empty:
                    paged_table(
                        pending.rename(columns={"qty": "Số lượng"}),
                        "Dòng chờ duyệt",
                        "home_pending",
                        scope=ctx.store,
                    )
                    st.button("Mở lịch sử phiếu chờ", on_click=open_pending)
        category_chart(ctx, where, args)
        st.caption(
            f"{inventory['unknown']:,} cặp SKU–kho chưa biết tồn · "
            f"{alerts.risk.eq('Chưa đánh giá').sum():,} cặp chưa đủ dữ liệu đánh giá rủi ro · "
            "Nguồn chưa xác định đơn vị tiền tệ."
        )
        with st.expander(
            "Sản phẩm bán chạy và phân tích ABC", key="home_abc", on_change="rerun"
        ) as abc:
            if not abc.open:
                return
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


def revenue_trend(ctx, where, args, daily=False):
    length = 10 if daily else 7
    frame = ctx.history(
        f"SELECT substr(date,1,{length}) month,SUM(revenue) revenue FROM historical.sales"
        + where
        + " GROUP BY month ORDER BY month",
        args,
    )
    if frame.empty:
        st.info("Chưa có dữ liệu bán trong kỳ đã chọn.")
        return
    name = "Doanh thu theo ngày" if daily else "Doanh thu theo tháng"
    figure = px.line(frame, x="month", y="revenue", markers=len(frame) <= 15)
    figure.update_xaxes(
        type="date", tickformat="%d/%m" if daily else "%m/%Y", nticks=7, title=None
    )
    figure.update_yaxes(title=None, rangemode="tozero", nticks=6)
    date_format = "%d/%m/%Y" if daily else "%m/%Y"
    figure.update_traces(
        line_color="#345be6",
        line_width=2.6,
        fill="tozeroy",
        fillcolor="rgba(52,91,230,.09)",
        marker=dict(size=8, line=dict(width=2, color="white")),
        hovertemplate="%{x|" + date_format + "}<br>Doanh thu %{y:,.0f}<extra></extra>",
    )
    chart(figure, name, height=276)


def category_chart(ctx, where, args):
    categories = ctx.history(
        "SELECT p.category,SUM(s.revenue) revenue FROM sales s JOIN historical.products p USING(product_id)"
        + where
        + " GROUP BY p.category ORDER BY revenue DESC LIMIT 10",
        args,
    )
    if categories.empty:
        return
    categories["category"] = categories.category.fillna("Chưa phân loại")
    # A separate y tick per category keeps long names from overlapping.
    figure = px.bar(
        categories, x="revenue", y="category", orientation="h", text="revenue"
    )
    figure.update_traces(
        marker_color="#109886",
        width=0.55,
        texttemplate="%{x:,.0f}",
        textposition="auto",
        hovertemplate="%{y}<br>Doanh thu %{x:,.0f}<extra></extra>",
    )
    figure.update_xaxes(title=None, nticks=6)
    figure.update_yaxes(
        title=None,
        autorange="reversed",
        automargin=True,
        tickvals=categories.category,
        ticks="outside",
        tickcolor="rgba(0,0,0,0)",
        ticklen=9,
        ticktext=[
            str(c) if len(str(c)) <= 36 else str(c)[:34] + "…"
            for c in categories.category
        ],
    )
    chart(figure, "Doanh thu theo danh mục", height=85 + len(categories) * 35)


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
    show(frame)
    download(frame, "bao_cao_ban_hang", ctx.store, args[:2])
