import pandas as pd
import plotly.express as px
import streamlit as st
from src.ui_common import RES, show, chart, download
from src.automation import METHODS, rank_forecasts, validation_scores, change_text


def forecasts(ctx):
    ctx.require_manager()
    frame = ctx.history("SELECT * FROM historical.forecast")
    if frame.empty:
        st.info("Chưa có dự báo lịch sử.")
        return
    last = ctx.history("SELECT date(max(date)) last FROM historical.sales").iloc[0, 0]
    if not last:
        st.info("Thiếu mốc bán cuối để kiểm tra chuỗi dự báo.")
        return
    first = pd.Timestamp(last) + pd.Timedelta(days=1)
    names = dict(
        ctx.con.execute("SELECT product_id,description FROM historical.products")
    )
    recent = (
        ctx.history(
            """SELECT product_id,sum(gross_sales) units FROM historical.sales
        WHERE date>=date(?,'-27 days') AND date<date(?,'+1 day') GROUP BY product_id""",
            (last, last),
        )
        .set_index("product_id")
        .units
    )
    metrics = ctx.history(
        "SELECT model,split,horizon,WAPE FROM historical.metrics WHERE split='validation'"
    )
    st.caption("Lượng bán toàn hệ thống đại diện cho nhu cầu. Mở thẻ Cảnh báo và đề xuất nhập hàng để tự lập phiếu theo dự báo tại từng kho.")
    with st.container(border=True, key="ui_card_forecast_filters"):
        left, right = st.columns([3, 1])
        horizon = right.selectbox(
            "Khoảng dự báo (ngày)", [7, 14, 30], key="forecast_horizon"
        )
        ranked = rank_forecasts(frame, metrics, horizon, first, recent)
        if ranked.empty:
            st.warning("Không có chuỗi ngày đầy đủ. Hãy chọn kỳ khác.")
            return
        missing = frame.product_id.nunique() - len(ranked)
        if missing:
            st.caption(f"{missing} SKU thiếu chuỗi hợp lệ cho kỳ này.")
        chosen = st.session_state.get("manual_sku")
        if (
            st.session_state.get("rank_period") != horizon
            or st.session_state.get("forecast_product") not in ranked.index
        ):
            st.session_state.forecast_product = (
                chosen if chosen in ranked.index else ranked.index[0]
            )
            st.session_state.rank_period = horizon

        def remember():
            st.session_state.manual_sku = st.session_state.forecast_product

        pid = left.selectbox(
            "SKU thực nghiệm",
            ranked.index.tolist(),
            key="forecast_product",
            on_change=remember,
            format_func=lambda x: f"{x} · {names.get(x,x)} · Dự báo {ranked.at[x,'total']:,.1f} đơn vị",
        )
    model = ranked.at[pid, "model"]
    score = ranked.at[pid, "WAPE"]
    if pd.isna(score):
        st.warning(
            f"Thiếu WAPE xác thực hợp lệ. Dùng {model} dự phòng vì có đủ chuỗi ngày."
        )
    else:
        st.caption(
            f"Hệ thống tự động lựa chọn {model} dựa trên sai số WAPE thấp nhất trên tập xác thực trong các chuỗi đủ {horizon} ngày ({score:.2f}%)."
        )
    frame = frame[frame.product_id.eq(pid) & frame.model.isin(METHODS)].copy()
    frame["date"] = pd.to_datetime(frame.date, errors="coerce").dt.strftime("%Y-%m-%d")
    frame["forecast"] = pd.to_numeric(frame.forecast, errors="coerce")
    frame = frame[frame.date.ge(str(first.date()))].sort_values("date")
    pred = frame[frame.model.eq(model)].head(horizon)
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
    for col, label, value in zip(
        st.columns(3),
        (f"Dự báo {horizon} ngày", f"Đã bán {horizon} ngày trước", "Dự báo mỗi ngày"),
        (pred.forecast.sum(), history.actual.tail(horizon).sum(), pred.forecast.mean()),
    ):
        col.metric(label, f"{value:,.1f}", border=True)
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
    previous = history.actual.tail(horizon).sum()
    comment = change_text("Dự báo", pred.forecast.sum(), previous)
    if comment:
        st.caption(f"{comment} so với {horizon} ngày bán ngay trước mốc dự báo.")
    if pred.forecast.eq(0).all():
        st.info("Toàn bộ kỳ dự báo bằng 0. Chưa thể kết luận nhu cầu thực bằng 0.")
    plot = pd.concat([history, pred[["date", "forecast"]]], ignore_index=True).rename(
        columns={"actual": "Đã bán", "forecast": "Dự báo"}
    )
    figure = px.line(
        plot,
        x="date",
        y=["Đã bán", "Dự báo"],
        color_discrete_sequence=["#2563EB", "#D97706"],
        labels={"date": "Ngày", "value": "Đơn vị mỗi ngày", "variable": "Chuỗi"},
    )
    figure.update_traces(
        hovertemplate="%{x|%d/%m/%Y} · %{y:.2f} đơn vị<extra>%{fullData.name}</extra>"
    )
    if plot[["Đã bán", "Dự báo"]].min().min() >= 0:
        figure.update_yaxes(
            range=[0, max(1, 1.1 * plot[["Đã bán", "Dự báo"]].max().max())]
        )
    figure.update_traces(selector={"name": "Dự báo"}, line_color="#087F73", line_dash="dash")
    figure.update_xaxes(type="date", tickformat="%d/%m")
    figure.add_vrect(x0=str(first.date()), x1=pred.date.iloc[-1],
                     fillcolor="#0D9488", opacity=0.09, line_width=0, layer="below")
    chart(figure, f"Lượng bán và dự báo từ {first.strftime('%d/%m/%Y')}")
    totals = []
    for method in METHODS:
        valid = frame[frame.model.eq(method)]
        row = {"Phương pháp": method}
        for n in (7, 14, 30):
            dates = pd.date_range(first, periods=n).strftime("%Y-%m-%d").tolist()
            part = valid[valid.date.isin(dates)]
            row[f"{n} ngày"] = (
                part.forecast.sum()
                if part.date.tolist() == dates
                and part.forecast.between(0, float("inf"), inclusive="left").all()
                else None
            )
        totals.append(row)
    with st.expander("So sánh các phương pháp dự báo"):
        show(pd.DataFrame(totals), "Tổng dự báo lịch sử toàn hệ thống")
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
        supplier = ctx.con.execute(
            """SELECT lead_days FROM products p JOIN suppliers s ON p.supplier=s.name
            WHERE p.product_id=? AND s.active=1""",
            (pid,),
        ).fetchone()
        lead = int(supplier[0]) if supplier else None
        protect = lead + 7 if lead else None
        if (
            protect
            and len(daily) >= protect
            and frame[frame.model.eq(model)].date.head(protect).tolist()
            == pd.date_range(first, periods=protect).strftime("%Y-%m-%d").tolist()
            and pd.Series(daily[:protect])
            .between(0, float("inf"), inclusive="left")
            .all()
        ):
            daily = daily[:protect]
            import math

            r = recommendation(
                stock,
                daily,
                lead=lead,
                safety=math.ceil(sum(daily) * 0.25),
                periodic=True,
            )
            day = r["stockout_day"]
            shortage = (
                (first + pd.Timedelta(days=day - 1)).date()
                if day
                else "Chưa thiếu trong kỳ"
            )
            st.caption(
                f"Rủi ro {r['risk']} · Tồn demo {stock} · đủ {r['coverage_days']} ngày trong chuỗi · thiếu từ {shortage} · đề xuất {r['order']} đơn vị. Giao {lead} ngày, kiểm tra 7 ngày, đệm 25%. ROP {r['rop']}, mục tiêu {r['target']}."
            )
        else:
            st.caption("Thiếu cấu hình giao hàng hoặc chuỗi dự báo cho toàn kỳ bảo vệ.")
    else:
        st.caption(
            f"Biết tồn ở {known}/{total} kho có ghi nhận. Chưa đủ số liệu tính ngày thiếu toàn hệ thống."
        )
    download(pred, "du_bao_lich_su")
    return pid, model, horizon


def evaluation(ctx, pid, model, horizon):
    model = st.selectbox(
        "Phương pháp xem lại", METHODS, index=METHODS.index(model), key="forecast_model"
    )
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
    validation = met[met.strategy.eq("recursive")] if "strategy" in met else met
    scores = validation_scores(validation, horizon)
    if not scores.empty:
        st.caption(
            f"{scores.idxmin()} có WAPE xác thực thấp nhất trong các phương pháp đệ quy ở kỳ {horizon} ngày ({scores.min():.2f}%)."
        )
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
            "Bias = trung bình (dự báo − thực tế), dương là dự báo cao. Lựa chọn tự động chỉ dùng tập xác thực gốc."
        )


def automatic_documents(ctx):
    """Chạy dự báo và lập phiếu chờ duyệt cho một kho, không cần chọn SKU."""
    from src.auto_documents import create_forecast_documents
    import sqlite3

    with st.container(border=True, key="ui_card_auto_documents"):
        st.subheader("Tự động lập phiếu từ dự báo")
        st.caption(
            "MA28 tại kho, theo mốc bán lịch sử. Dùng ngưỡng đã lưu hoặc "
            "ước tính ngưỡng từ dự báo nếu chưa có. Chỉ áp dụng cho kho demo."
        )
        if ctx.store:
            store = ctx.store
            st.write(f"Kho xử lý: **{store}**")
        else:
            stores = ctx.query("SELECT store_id FROM stores ORDER BY store_id")
            store = st.selectbox(
                "Kho cần bổ sung", stores.store_id.tolist(), key="auto_document_store"
            )
        st.caption(
            "Tự tạo phiếu nhập, ưu tiên điều chuyển đủ lượng từ kho dư an toàn "
            "nếu có ngưỡng đã xác nhận. Phiếu xuất bán chỉ ghi khi có giao dịch thực tế."
        )
        if st.button(
            "Chạy dự báo và tự lập phiếu", key="auto_document_run",
            type="primary", width="stretch", disabled=not store,
        ):
            try:
                with st.spinner("Đang tính nhu cầu và tạo các phiếu chờ duyệt…"):
                    result = create_forecast_documents(ctx.con, ctx.user, store)
            except (ValueError, sqlite3.Error) as exc:
                st.error(f"Chưa tạo được phiếu: {exc}")
            else:
                if result["documents"]:
                    st.session_state["notice"] = (
                        f"Đã tạo {result['documents']} phiếu chờ duyệt · "
                        f"{result['imports']} dòng nhập · {result['transfers']} dòng điều chuyển · "
                        f"{result['units']} đơn vị. Tồn kho chưa thay đổi."
                    )
                    st.rerun()
                else:
                    st.info("Không có đề xuất đủ điều kiện hoặc đã có phiếu chờ.")
        from src.ui_inventory import open_pending
        st.button("Xem phiếu chờ duyệt", key="auto_document_pending",
                  on_click=open_pending, width="stretch")


def alerts(ctx):
    from src.reporting import alert_view, live_stock
    from src.ui_inventory import replenishment

    automatic_documents(ctx)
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
    settings = st.session_state.setdefault("scenario_by_supplier", {})
    with st.expander("Cấu hình nâng cao", key="ui_card_alert_filters"):
        supplier = st.selectbox(
            "Nhà cung cấp (Lead Time giả định)",
            suppliers.name.tolist(),
            key="alert_supplier",
        )
        suggested = int(suppliers.set_index("name").loc[supplier, "lead_days"])
        st.caption(f"Lead Time quản lý: {suggested} ngày (giả định).")
        defaults = settings.get((supplier, suggested), (suggested, 7, 25))
        lead_col, review_col, buffer_col = st.columns(3)
        lead = lead_col.slider(
            "Lead Time kịch bản (ngày)",
            1,
            365,
            defaults[0],
            key=f"alert_lead_{supplier}_{suggested}",
        )
        review = review_col.slider(
            "Chu kỳ kiểm tra (ngày)", 1, 30, defaults[1], key=f"alert_review_{supplier}"
        )
        buffer = buffer_col.slider(
            "Tồn an toàn (% nhu cầu bảo vệ)",
            0,
            100,
            defaults[2],
            key=f"alert_buffer_{supplier}",
        )
    settings[supplier, suggested] = (lead, review, buffer)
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
        "Toàn hệ thống: ML/baseline được đánh giá trên nhóm SKU gộp, chọn theo Validation gốc cho chuỗi 30 ngày; ngoài phạm vi phải ghi thiếu dự báo."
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
    download(frame, "de_xuat_nhap", ctx.store)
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
