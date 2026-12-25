"""Forecast exploration and scoped alerts, loaded only on request."""

import pandas as pd
import plotly.express as px
import streamlit as st
from src.ui_common import show, chart, download, paged_table
from src.automation import METHODS, rank_forecasts, change_text
from src.ui_navigation import open_alerts
from src.ui_design import metric_row
from src.ui_replenishment import automatic_documents, replenishment
from src.ui_research import evaluation, experiments


def forecasts(ctx, *, render_chart=True):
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
    if "forecast_horizon" not in st.session_state:
        st.session_state.forecast_horizon = st.session_state.get("last_horizon", 7)
    with st.container(key="forecast_filters"):
        left, right = st.columns([3, 1])
        horizon = right.selectbox(
            "Khoảng dự báo (ngày)",
            [7, 14, 30],
            key="forecast_horizon",
            icon=":material/date_range:",
        )
        st.session_state.last_horizon = horizon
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
            "Sản phẩm theo lượng dự báo",
            ranked.index.tolist(),
            key="forecast_product",
            icon=":material/search:",
            on_change=remember,
            format_func=lambda x: f"{x} · {names.get(x,x)} · Dự báo {ranked.at[x,'total']:,.1f} đơn vị",
        )
    model = ranked.at[pid, "model"]
    if not render_chart:
        return pid, model, horizon
    score = ranked.at[pid, "WAPE"]
    frame = frame[frame.product_id.eq(pid) & frame.model.isin(METHODS)].copy()
    frame["date"] = pd.to_datetime(frame.date, errors="coerce").dt.strftime("%Y-%m-%d")
    frame["forecast"] = pd.to_numeric(frame.forecast, errors="coerce")
    frame = frame[frame.date.ge(str(first.date()))].sort_values("date")
    pred = frame[frame.model.eq(model)].head(horizon)
    history = ctx.history(
        """SELECT substr(date,1,10) date,SUM(gross_sales) actual FROM historical.sales
        WHERE product_id=? AND date>=date(?,'-59 days') AND date<date(?,'+1 day')
        GROUP BY substr(date,1,10) ORDER BY date""",
        (pid, last, last),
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
    metric_row(
        [
            (f"Dự báo {horizon} ngày", f"{pred.forecast.sum():,.1f}"),
            (
                f"Đã bán {horizon} ngày trước",
                f"{history.actual.tail(horizon).sum():,.1f}",
            ),
            ("Dự báo mỗi ngày", f"{pred.forecast.mean():,.1f}"),
        ],
        "forecast",
    )
    from src.policy import recommendation

    stock, known, total = ctx.con.execute(
        """SELECT sum(qty),count(qty),count(*)
        FROM (SELECT product_id,store_id FROM store_products WHERE product_id=?
              UNION SELECT product_id,store_id FROM operational_stock WHERE product_id=?)
        LEFT JOIN operational_stock USING(product_id,store_id)""",
        (pid, pid),
    ).fetchone()
    previous = history.actual.tail(horizon).sum()
    comment = change_text("Dự báo", pred.forecast.sum(), previous)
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
    figure.update_traces(
        selector={"name": "Dự báo"}, line_color="#087F73", line_dash="dash"
    )
    figure.update_xaxes(type="date", tickformat="%d/%m", title=None, nticks=7)
    figure.add_vrect(
        x0=str(first.date()),
        x1=pred.date.iloc[-1],
        fillcolor="#0D9488",
        opacity=0.09,
        line_width=0,
        layer="below",
    )
    with st.container(key="forecast_results"):
        graph, method = st.columns([2.05, 1])
        with graph:
            chart(figure, f"Lượng bán và dự báo từ {first:%d/%m/%Y}", height=296)
        with method, st.container(key="ui_card_method", border=True):
            st.subheader("Phương pháp dự báo", anchor=False)
            st.badge(f"{model} · Tự động", icon=":material/check_circle:", color="blue")
            if pd.isna(score):
                st.warning(
                    "Thiếu WAPE xác thực. Dùng phương pháp dự phòng có đủ chuỗi ngày."
                )
            else:
                st.markdown(f"**WAPE {score:.2f}%**")
                st.caption(
                    f"Sai số thấp nhất trên tập xác thực trong các phương pháp đủ dữ liệu cho kỳ {horizon} ngày."
                )
            if comment:
                st.write(f"{comment} so với {horizon} ngày trước đó.")
            st.button(
                "Cảnh báo và lập phiếu theo kho",
                key="forecast_to_alerts",
                on_click=open_alerts,
                icon=":material/arrow_forward:",
                icon_position="right",
                width="stretch",
                type="primary",
            )
    st.caption(
        f"Bình quân 28 ngày cuối {history.actual.tail(28).mean():.2f} đơn vị/ngày · Tồn demo {stock if known else '—'} tại {known}/{total} kho có số liệu."
    )
    with st.expander(
        "So sánh các phương pháp dự báo", key="forecast_compare", on_change="rerun"
    ) as compare:
        if compare.open:
            forecast_comparison(frame, first)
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
        st.caption("Chưa đủ số liệu tồn để ước tính ngày thiếu toàn hệ thống.")
    download(pred, "du_bao_lich_su")
    return pid, model, horizon


def alerts(ctx):
    from src.reporting import live_stock

    automatic_documents(ctx)
    st.subheader("Bổ sung hàng theo tồn tại kho")
    replenishment(ctx, live_stock(ctx.con, ctx.user, ctx.store), "alerts")
    with st.expander(
        "Kịch bản dự báo lịch sử", key="history_scenario", on_change="rerun"
    ) as panel:
        if panel.open:
            historical_scenario(ctx)


def historical_scenario(ctx):
    from src.reporting import alert_view

    st.caption(
        "Kịch bản tham khảo, giả định chưa có hàng về. Thay đổi ở đây không lập phiếu."
    )
    suppliers = ctx.query("SELECT name,lead_days FROM suppliers ORDER BY name")
    if suppliers.empty:
        st.info("Chưa có nhà cung cấp để thiết lập Lead Time.")
        return
    settings = st.session_state.setdefault("scenario_by_supplier", {})
    with st.container(key="ui_card_alert_filters"):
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
        "Toàn hệ thống dùng chuỗi 30 ngày của nhóm SKU thực nghiệm. Các mã ngoài nhóm có thể thiếu dự báo."
        if ctx.store is None
        else "Cửa hàng: Moving Average 28 ngày, chỉ trên SKU từng ghi nhận tại cửa hàng. Không có bán 28 ngày khác với không có lịch sử bán."
    )
    if frame.empty:
        st.info("Không có SKU phù hợp bộ lọc.")
        return
    frame = frame.sort_values(
        "order", ascending=False, kind="stable", na_position="last"
    )
    paged_table(
        frame,
        "Kịch bản cảnh báo",
        "scenario",
        scope=(ctx.store, supplier, lead, review, buffer, risk, state),
    )
    download(frame, "de_xuat_nhap", ctx.store)
    st.caption(
        "Số ngày tính từ mốc lịch sử. Ô trống là thiếu dữ liệu. Lượng bổ sung chỉ dùng cho mô phỏng."
    )


def planning(ctx):
    ctx.require_manager()
    forecast, risk, study = st.tabs(
        ["Dự báo nhu cầu", "Cảnh báo và đề xuất nhập hàng", "Đánh giá và thực nghiệm"],
        key="planning_tabs",
        on_change="rerun",
    )
    if forecast.open:
        with forecast:
            forecasts(ctx)
    elif risk.open:
        with risk:
            alerts(ctx)
    elif study.open:
        with study:
            selection = forecasts(ctx, render_chart=False)
            if selection:
                evaluation(ctx, *selection)
            experiments(ctx)


def forecast_comparison(frame, first):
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
    show(pd.DataFrame(totals), "Tổng dự báo lịch sử toàn hệ thống")
