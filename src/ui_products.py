"""Product lookup, scoped actions and inventory analysis."""

import pandas as pd
import plotly.express as px
import streamlit as st
from src.reporting import inventory_view, live_stock
from src.ui_common import RES, chart, download, show, paged_table
from src.ui_design import metric_row
from src.ui_navigation import open_movement


def products(ctx):
    display = inventory_view(ctx.con, ctx.user, ctx.store, read_history=ctx.history)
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
            ("SKU–kho hết hàng", f"{pairs.qty.eq(0).sum():,}"),
            ("SKU–kho chưa biết tồn", f"{pairs.qty.isna().sum():,}"),
        ],
        "products",
    )
    with st.container(key="product_filters"):
        search, c3, advanced, export = st.columns(
            [3.6, 1.8, 1.1, 1.0], vertical_alignment="bottom"
        )
        term = search.text_input(
            "Tìm mã hoặc tên sản phẩm",
            key="products_search",
            icon=":material/search:",
            placeholder="Nhập mã SKU hoặc mô tả sản phẩm…",
        )
        display = display[
            display.product_id.str.contains(term, case=False, regex=False)
            | display.description.fillna("").str.contains(term, case=False, regex=False)
        ]
        more = advanced.popover(
            "Bộ lọc", icon=":material/tune:", width="stretch", key="product_more"
        )
        more.markdown("**Lọc theo ngành, danh mục và kinh doanh**")
        division = more.selectbox(
            "Ngành hàng",
            ["Tất cả"] + sorted(display.division.dropna().unique()),
            key="products_division",
        )
        if division != "Tất cả":
            display = display[display.division.eq(division)]
        category = more.selectbox(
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
        active = more.selectbox(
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
        display = display.copy()
        display["action"] = display.action.mask(
            display.slow_moving.eq(True) & display.status.eq("An toàn"),
            "Tạm hạn chế nhập",
        )
        display["status"] = display.status.fillna(display.stock_state)
        display.loc[display.qty.isna(), "status"] = display.stock_state
        display.loc[display.active.eq(0), "status"] = "Ngừng kinh doanh"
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
    listing, analysis = st.tabs(
        ["Danh sách sản phẩm", "Phân tích tồn kho"],
        key="product_tabs",
        on_change="rerun",
    )
    if listing.open:
        with listing:
            compact = [
                "product_id",
                "description",
                "store_id",
                "qty",
                "status",
                "pending_qty",
                "order",
                "action",
            ]
            toolbar = st.container(
                horizontal=True, vertical_alignment="center", key="product_toolbar"
            )
            toolbar.caption(
                f"{display.product_id.nunique():,} SKU · {len(display):,} dòng tồn kho"
            )
            detail = toolbar.toggle("Hiện đủ cột", key="products_full_columns")
            visible = display[columns if detail else compact].copy()
            if not detail:
                # Keep the source text intact for search, exports and full view.
                visible["description"] = visible.description.str.replace(
                    r"^PROD-\d+\s+SEG-\d+\s+(?=\S)", "", regex=True
                )
            paged_table(
                visible,
                "Số dư và đề xuất theo kho",
                "products",
                toolbar=toolbar,
                scope=(ctx.store, term, division, category, stock_state, active),
            )
            if display.empty:
                st.info("Không có sản phẩm phù hợp bộ lọc.")
                return
            with st.expander(
                "Lịch sử và thao tác nhanh", key="quick_history", on_change="rerun"
            ) as quick:
                if not quick.open:
                    return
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
    elif analysis.open:
        with analysis:
            if display.empty:
                st.info("Không có sản phẩm phù hợp bộ lọc.")
                return
            with st.expander(
                "Lịch sử bán và tình trạng chậm bán",
                expanded=not ctx.manager,
                key="product_snapshots",
                on_change="rerun",
            ) as history_panel:
                if history_panel.open:
                    paged_table(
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
                        ],
                        "Dữ liệu lịch sử",
                        "product_history",
                        scope=(
                            ctx.store,
                            term,
                            division,
                            category,
                            stock_state,
                            active,
                        ),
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
                a = ctx.history("SELECT * FROM historical.analytics")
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
