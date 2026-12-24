"""Saved forecast comparisons and inventory simulations. No model fitting."""

import pandas as pd
import streamlit as st
import plotly.express as px
from src.automation import METHODS, validation_scores
from src.ui_common import RES, chart, download, show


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
    with st.expander(
        "Phân tích nâng cao", key="inventory_advanced", on_change="rerun"
    ) as panel:
        if not panel.open:
            return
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
        if not (folder / "simulation.csv").is_file():
            st.info("Thiếu dữ liệu mô phỏng chi tiết của bộ kết quả này.")
            return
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
