import pandas as pd
import plotly.express as px
import streamlit as st
from src.ui_common import RES, show, chart, download, audit


def forecasts(ctx):
    ctx.require_manager()
    frame = ctx.history("SELECT * FROM forecast")
    if frame.empty:
        st.info("Chưa có dự báo lịch sử.")
        return
    first = pd.Timestamp(frame.date.min())
    names = dict(
        ctx.con.execute("SELECT product_id,description FROM historical.products")
    )
    st.info(
        f"{frame.product_id.nunique()} SKU chọn từ Train • bán gộp toàn hệ thống đại diện nhu cầu • dự báo lịch sử từ {first.date()}"
    )
    with st.container(border=True, key="ui_card_forecast_filters"):

        c1, c2, c3 = st.columns(3)
        pid = c1.selectbox(
            "SKU thực nghiệm",
            sorted(frame.product_id.unique()),
            key="forecast_product",
            format_func=lambda x: f"{x} · {names.get(x, x)}",
        )
        methods = frame.model.unique().tolist()
        model = c2.selectbox(
            "Phương pháp",
            methods,
            index=methods.index(audit()["best_validation_7d"]),
            key="forecast_model",
        )
        horizon = c3.selectbox(
            "Khoảng dự báo (ngày)", [7, 14, 30], key="forecast_horizon"
        )
    pred = (
        frame[frame.product_id.eq(pid) & frame.model.eq(model)]
        .sort_values("date")
        .head(horizon)
    )
    history = ctx.history(
        "SELECT substr(date,1,10) date,SUM(gross_sales) actual FROM sales WHERE product_id=? GROUP BY substr(date,1,10) ORDER BY date",
        (pid,),
    )
    history = (
        history.set_index("date")
        .reindex(
            pd.date_range(end=first - pd.Timedelta(days=1), periods=60).strftime(
                "%Y-%m-%d"
            ),
            fill_value=0,
        )
        .rename_axis("date")
        .reset_index()
        .tail(60)
    )
    st.metric(
        f"Tổng dự báo gốc từ {first.date()}", f"{pred.forecast.sum():.1f}", border=True
    )
    from src.policy import recommendation

    stock, known, total = ctx.con.execute(
        """SELECT sum(qty),count(qty),count(*)
        FROM (SELECT product_id,store_id FROM store_products UNION SELECT product_id,store_id FROM operational_stock)
        LEFT JOIN operational_stock USING(product_id,store_id)
        WHERE product_id=?""",
        (pid,),
    ).fetchone()
    st.caption(
        f"{pid} · {names.get(pid,pid)} · Bán bình quân 28 ngày cuối {history.actual.tail(28).mean():.2f} đơn vị/ngày · Tồn đã biết {stock if known else '—'} tại {known}/{total} kho"
    )
    totals = []
    for method, series in frame[frame.product_id.eq(pid)].groupby("model"):
        values = series.sort_values("date").forecast
        totals.append(
            {
                "Phương pháp": method,
                **{
                    f"{n} ngày": values.head(n).sum() if len(values) >= n else None
                    for n in (7, 14, 30)
                },
            }
        )
    show(pd.DataFrame(totals), "Tổng dự báo lịch sử toàn hệ thống")
    scores = ctx.history(
        "SELECT model,WAPE FROM metrics WHERE split='validation' AND horizon=? AND WAPE IS NOT NULL ORDER BY WAPE,model",
        (horizon,),
    )
    if not scores.empty:
        best = scores.iloc[0]
        st.caption(
            f"Đang xem {model}. Với {horizon} ngày, {best.model} có WAPE thấp nhất trên tập xác thực gốc ({best.WAPE:.2f}%). Số liệu gộp không dùng để đặt hàng cho từng kho."
        )
    if known and known == total:
        gap = max(0, pred.forecast.sum() - stock)
        st.info(
            f"Nếu không nhận thêm hàng, với tồn demo {stock} và dự báo lịch sử {pred.forecast.sum():.1f} trong {horizon} ngày, lượng thiếu ước tính là {gap:.1f}."
        )
        daily = (
            frame[frame.product_id.eq(pid) & frame.model.eq(model)]
            .sort_values("date")
            .forecast.to_numpy()
        )
        if len(daily) >= 14:
            import math

            r = recommendation(
                stock, daily, safety=math.ceil(sum(daily[:14]) * 0.25), periodic=True
            )
            day = r["stockout_day"]
            shortage = (
                (first + pd.Timedelta(days=day - 1)).date()
                if day
                else "Chưa thiếu trong kỳ"
            )
            st.caption(
                f"Rủi ro {r['risk']} · Tồn demo {stock} · đủ {r['coverage_days']} ngày trong chuỗi · thiếu từ {shortage} · đề xuất {r['order']} đơn vị. Giả định giao 7 ngày, kiểm tra 7 ngày, đệm 25%, dùng chuỗi đầy đủ."
            )
    else:
        st.caption(
            f"Biết tồn ở {known}/{total} kho có ghi nhận. Chưa đủ số liệu tính ngày thiếu toàn hệ thống."
        )
    plot = pd.concat([history, pred[["date", "forecast"]]], ignore_index=True)
    chart(
        px.line(
            plot,
            x="date",
            y=["actual", "forecast"],
            labels={"date": "Ngày", "value": "Lượng bán/ngày", "variable": "Chuỗi"},
        ),
        "Lượng bán quan sát và dự báo gốc theo ngày",
    )
    download(pred, "du_bao_lich_su")
    return pid, model, horizon


def evaluation(ctx, pid, model, horizon):
    with st.expander("Phân tích nâng cao", key="forecast_advanced"):
        version = st.selectbox(
            "Bộ kết quả",
            ["Kết quả gốc", "Nâng cấp sau khi đã xem Test"],
            key="forecast_version",
        )
        advanced = st.container()
    new = version != "Kết quả gốc"
    st.subheader("So sánh mô hình và cách dự báo")
    folder = (
        RES / "review21"
        if (RES / "review21/metrics.csv").exists()
        else RES / "graduation_v1"
    )
    path = folder / "metrics.csv"
    if new and not path.exists():
        st.info("Chưa chạy src.experiments.")
        return
    met = pd.read_csv(path) if new else ctx.history("SELECT * FROM metrics")
    split = st.radio(
        "Tập đánh giá", ["validation", "test"], horizontal=True, key="forecast_split"
    )
    met = met[met.horizon.eq(horizon) & met.split.eq(split)].copy()
    show(met, "MAE, RMSE, WAPE và Bias theo phương pháp và horizon")
    with advanced:
        if new:
            st.warning(
                "Thực nghiệm thăm dò sau khi đã quan sát Test cũ. Chỉ dùng Validation chọn phương án; Test này không còn là holdout hoàn toàn mới."
            )
            met["method"] = met.model + " / " + met.strategy
            chart(
                px.bar(
                    met,
                    x="method",
                    y="WAPE",
                    labels={"method": "Phương pháp", "WAPE": "WAPE (%)"},
                ),
                "So sánh WAPE các mô hình dự báo trực tiếp và đệ quy",
            )
            strategy = st.selectbox(
                "Cách dự báo",
                ["recursive"] + (["direct"] if model != "Moving Average" else []),
                key="forecast_strategy",
                format_func=lambda v: (
                    "Trực tiếp tổng horizon"
                    if v == "direct"
                    else "Đệ quy từng ngày rồi cộng"
                ),
            )
            back = pd.read_csv(folder / "backtest.csv")
            bt = back[
                back.product_id.eq(pid)
                & back.model.eq(model)
                & back.strategy.eq(strategy)
                & back.horizon.eq(horizon)
                & back.split.eq(split)
            ].sort_values("origin")
            if bt.empty:
                st.info("Không có backtest phù hợp bộ lọc.")
                return
            latest = bt.iloc[-1]
            st.metric(
                f"Tổng dự báo nâng cấp {horizon} ngày tại mốc {latest.origin}",
                f"{latest.forecast:.1f}",
                border=True,
            )
            chart(
                px.line(
                    bt,
                    x="origin",
                    y=["actual", "forecast"],
                    markers=True,
                    labels={
                        "origin": "Mốc dự báo lịch sử",
                        "value": f"Tổng lượng bán {horizon} ngày",
                        "variable": "Chuỗi",
                    },
                ),
                "Backtest nâng cấp theo SKU trên tổng lượng bán từng horizon",
            )
            show(bt, "Backtest nâng cấp đúng SKU, mô hình, strategy, horizon và split")
            download(bt, "backtest_nang_cap")
            st.caption(
                "Đây là tổng tại các mốc backtest đã lưu, không phải dự báo mới từ hôm nay. Direct không được chia thành chuỗi ngày giả định."
            )
        else:
            bt = ctx.history(
                "SELECT * FROM backtest WHERE product_id=? AND horizon=? AND split=? AND model=? ORDER BY origin",
                (pid, horizon, split, model),
            )
            chart(
                px.line(bt, x="origin", y=["actual", "forecast"], markers=True),
                "Tổng lượng bán thực tế và dự báo tại các mốc đánh giá lịch sử",
            )
        st.caption(
            "Bias = trung bình (dự báo − thực tế), dương là dự báo cao. Moving Average vẫn được chọn bằng WAPE Validation; không giả định ML luôn tốt hơn."
        )


def alerts(ctx):
    from src.reporting import alert_view, live_stock
    from src.ui_inventory import replenishment

    st.subheader("Bổ sung hàng theo tồn tại kho")
    replenishment(ctx, live_stock(ctx.con, ctx.user, ctx.store), "alerts")
    st.subheader("Kịch bản dự báo lịch sử")

    st.caption(
        "Chỉ để đối chiếu lịch sử, không dùng lập phiếu. Kịch bản giả định chưa có hàng về."
    )
    suppliers = ctx.query("SELECT name,lead_days FROM suppliers ORDER BY name")
    if suppliers.empty:
        st.info("Chưa có nhà cung cấp để thiết lập Lead Time.")
        return
    with st.container(border=True, key="ui_card_alert_filters"):
        supplier = st.selectbox(
            "Nhà cung cấp (Lead Time giả định)",
            suppliers.name.tolist(),
            key="alert_supplier",
        )
        suggested = int(suppliers.set_index("name").loc[supplier, "lead_days"])
        st.caption(f"Lead Time quản lý: {suggested} ngày (giả định).")
        lead_col, review_col, buffer_col = st.columns(3)
        lead = lead_col.slider(
            "Lead Time kịch bản (ngày)",
            1,
            365,
            suggested,
            key=f"alert_lead_{supplier}_{suggested}",
        )
        review = review_col.slider(
            "Chu kỳ kiểm tra (ngày)", 1, 30, 7, key="alert_review"
        )
        buffer = buffer_col.slider(
            "Tồn an toàn (% nhu cầu bảo vệ)", 0, 100, 25, key="alert_buffer"
        )
    if lead + review > 30:
        st.warning("Lead Time + review vượt dự báo 30 ngày; không tự suy diễn đề xuất.")
    frame = alert_view(ctx.con, ctx.user, ctx.store, lead, review, buffer / 100)
    frame = frame[frame.supplier.eq(supplier)].copy()
    if "stockout_day" in frame:
        last = ctx.con.execute(
            "SELECT date(max(date)) FROM historical.sales"
        ).fetchone()[0]
        frame["Ngày thiếu (kịch bản)"] = (
            pd.Timestamp(last) + pd.to_timedelta(frame.stockout_day, unit="D")
        ).dt.strftime("%d/%m/%Y")
    risk_col, state_col = st.columns(2)
    risk = risk_col.selectbox(
        "Lọc mức rủi ro",
        ["Tất cả", "Cao", "Trung bình", "Thấp", "Chưa đánh giá", "Cần kiểm tra"],
        key="alert_risk",
    )
    if risk != "Tất cả":
        frame = frame[frame.risk.eq(risk)]
    states = ["Tất cả"] + sorted(frame.status.unique())
    state = state_col.selectbox("Lọc tình trạng hàng", states, key="alert_status")
    if state != "Tất cả":
        frame = frame[frame.status.eq(state)]
    st.info(
        "Toàn hệ thống: ML/baseline được đánh giá trên nhóm SKU gộp, mặc định MA chọn bằng Validation; ngoài phạm vi phải ghi thiếu dự báo."
        if ctx.store is None
        else "Cửa hàng: Moving Average 28 ngày, chỉ trên SKU từng ghi nhận tại cửa hàng. Không có bán 28 ngày khác với không có lịch sử bán."
    )
    if frame.empty:
        st.info("Không có SKU phù hợp bộ lọc.")
        return
    frame = frame.sort_values(
        "order", ascending=False, kind="stable", na_position="last"
    )
    show(
        frame,
        "Cảnh báo đầy đủ: tồn 0, chưa biết, thiếu dự báo, chậm bán và ngừng kinh doanh",
    )
    download(frame, "de_xuat_nhap")
    st.caption(
        "Giả định kiểm tra tại mốc dữ liệu. Đặt ngay phần thiếu đến mức mục tiêu, ROP chỉ để tham khảo. SKU ngừng kinh doanh không đặt; ô trống nghĩa là chưa đủ dữ liệu. Khoảng bù mục tiêu chưa phải đơn đặt hàng. Mọi số ngày đều tính từ mốc lịch sử, không phải hôm nay."
    )


def experiments(ctx):
    ctx.require_manager()
    with st.container(border=True, key="ui_card_experiment_filters"):
        with st.expander("Nguồn dữ liệu nghiên cứu"):
            version = st.selectbox(
                "Nguồn dự báo mô phỏng",
                ["Dự báo recursive gốc", "Dự báo nâng cấp direct / recursive"],
                key="experiment_version",
            )
        folder = RES / (
            "inventory_v1"
            if version == "Dự báo recursive gốc"
            else (
                "inventory21"
                if (RES / "inventory21/config.json").exists()
                else "inventory_graduation_v1"
            )
        )
        config = folder / "config.json"
        if not config.exists():
            st.info("Chạy src.inventory_experiments để tạo kết quả.")
            return
        import json

        settings = json.loads(config.read_text())
        st.info(
            f"{settings['eligible_skus']}/{settings['selected_skus']} SKU đủ điều kiện; mô phỏng kho gộp, lượng bán quan sát, Lead Time 1 tuần. Các mức tồn đầu là giả định."
        )
        fraction = st.selectbox(
            "Tồn đầu so với mức ghi nhận",
            [0.5, 0.75, 1.0],
            format_func=lambda x: f"{x:.0%}",
            key="experiment_fraction",
        )
    all_results = pd.read_csv(folder / "summary.csv")
    result = all_results[all_results.initial_fraction.eq(fraction)]
    with st.expander("Bảng kết quả chi tiết"):
        show(
            result,
            "Chi phí, fill rate và tồn cuối tuần bình quân trong kịch bản giả định",
        )
    st.caption("Tồn kho bình quân cuối tuần và chi phí theo từng chính sách")
    show(
        result[
            ["model", "policy", "strategy", "total_cost", "fill_rate", "average_stock"]
        ],
        "So sánh chính sách",
    )
    chart(
        px.bar(
            result,
            x="model",
            y="total_cost",
            color="policy",
            facet_col="strategy",
            barmode="group",
            labels={"total_cost": "Tổng chi phí giả định", "model": "Mô hình"},
        ),
        "Tổng chi phí Order-up-to và Min-Max theo mô hình và cách dự báo",
    )
    chart(
        px.bar(
            result,
            x="model",
            y="fill_rate",
            color="policy",
            facet_col="strategy",
            barmode="group",
            labels={"fill_rate": "Fill rate (%)", "model": "Mô hình"},
        ),
        "Tỷ lệ đáp ứng lượng bán theo chính sách và cách dự báo",
    )
    download(result, "ket_qua_mo_phong")
    with st.expander("Phân tích nâng cao", key="inventory_advanced"):
        components = result.melt(
            id_vars=["model", "policy", "strategy"],
            value_vars=["holding_cost", "shortage_cost", "ordering_cost"],
            var_name="component",
            value_name="cost",
        )
        components["method"] = components.model + " / " + components.policy
        chart(
            px.bar(
                components,
                x="method",
                y="cost",
                color="component",
                facet_col="strategy",
                labels={
                    "method": "Mô hình / chính sách",
                    "cost": "Chi phí giả định",
                    "component": "Thành phần",
                },
            ),
            "Thành phần chi phí giữ kho, thiếu hàng và đặt hàng",
        )
        path = pd.read_csv(folder / "simulation.csv")
        path = path[path.initial_fraction.eq(fraction)]
        paths = path.groupby(
            ["model", "policy", "strategy", "week"], as_index=False
        ).ending_stock.mean()
        paths["method"] = paths.model + " / " + paths.policy
        chart(
            px.line(
                paths,
                x="week",
                y="ending_stock",
                color="method",
                facet_col="strategy",
                labels={
                    "week": "Tuần thử nghiệm",
                    "ending_stock": "Tồn cuối tuần bình quân/SKU",
                },
            ),
            "Biến động tồn cuối tuần trong cùng kịch bản tồn đầu",
        )
        if (RES / "sensitivity21/sensitivity.csv").exists():
            st.subheader("Độ nhạy Lead Time và chi phí — kết quả gốc")
            st.caption(
                "Cùng nhóm SKU đủ điều kiện và nhu cầu quan sát, tồn đầu 100%; chỉ thay tham số được ghi ở tên kịch bản. Không quy toàn bộ hiệu quả chính sách cho Machine Learning."
            )
            sensitivity = pd.read_csv(RES / "sensitivity21/sensitivity.csv")
            show(sensitivity)
            chart(
                px.bar(
                    sensitivity,
                    x="scenario",
                    y="cost",
                    color="model",
                    barmode="group",
                    labels={"scenario": "Kịch bản giả định", "cost": "Tổng chi phí"},
                ),
                "Độ nhạy chi phí theo Lead Time và giả định chi phí",
            )
        show(
            pd.read_csv(folder / "eligibility.csv"),
            "Phạm vi SKU đủ điều kiện và lý do loại",
        )
        st.caption(
            "Min-Max dùng trung bình 4 tuần trước Test, không phụ thuộc mô hình nên các dòng mô hình có cùng kết quả. Nhận hàng đầu tuần → đặt hàng → bán → tính giữ kho cuối tuần. Không suy ra ngày thiếu hàng chính xác từ mô phỏng tuần."
        )
        st.caption(
            "Chi phí không bao gồm mua hàng hay định giá hàng đang đặt cuối kỳ. Tồn bình quân là trung bình tồn cuối tuần trên các SKU; chỉ có ý nghĩa dưới giả định mô phỏng."
        )


def planning(ctx):
    ctx.require_manager()
    forecast, risk, study = st.tabs(
        ["Dự báo nhu cầu", "Cảnh báo và đề xuất nhập hàng", "Đánh giá và thực nghiệm"]
    )
    with forecast:
        selection = forecasts(ctx)
    with risk:
        alerts(ctx)
    with study:
        if selection:
            evaluation(ctx, *selection)
        experiments(ctx)
