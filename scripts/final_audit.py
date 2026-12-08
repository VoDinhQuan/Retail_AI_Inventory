"""Read-only audits of raw data and frozen experiments; never fits a new model."""

from pathlib import Path
import argparse
import hashlib
import json
import sqlite3
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
from src.pipeline import load, START, END, TRAIN_END, VAL_END, metrics, forecast


def save(folder, name, value):
    path = folder / name
    if path.exists():
        raise FileExistsError(path)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False, default=str), encoding="utf8"
    )


def audit_data(folder):
    sales, inv = load()
    with zipfile.ZipFile(ROOT / "data/raw/dataset.zip") as archive:
        raw = {
            n: pd.read_csv(archive.open(n))
            for n in archive.namelist()
            if n.endswith(".csv")
        }
    dictionary, summaries = [], {}
    for name, frame in raw.items():
        summaries[name] = dict(
            rows=len(frame),
            duplicates=int(frame.duplicated().sum()),
            missing=frame.isna().sum().to_dict(),
        )
        for col in frame:
            sample = frame[col].dropna()
            dictionary.append(
                dict(
                    source=name,
                    column=col,
                    dtype=str(frame[col].dtype),
                    example=str(sample.iloc[0]) if len(sample) else None,
                    missing=int(frame[col].isna().sum()),
                    distinct=int(frame[col].nunique()),
                )
            )
    pd.DataFrame(dictionary).to_csv(folder / "dictionary_examples.csv", index=False)
    with sqlite3.connect(
        f'{(ROOT/"data/retail.db").as_uri()}?mode=ro', uri=True
    ) as con:
        db_sales = pd.read_sql_query("SELECT * FROM sales", con, parse_dates=["date"])
        db_inv = pd.read_sql_query(
            "SELECT * FROM inventory", con, parse_dates=["start", "end"]
        )
        for columns, left, right in [
            (
                ["gross_sales", "returns", "net_sales", "revenue", "cogs"],
                sales,
                db_sales,
            ),
            (["qty_raw", "qty_clean", "cost_clean"], inv, db_inv),
        ]:
            for col in columns:
                np.testing.assert_allclose(left[col], right[col], equal_nan=True)
        assert len(sales) == 125751 and len(inv) == 284755
        pairs = pd.concat(
            [sales[["product_id", "store_id"]], inv[["product_id", "store_id"]]]
        ).drop_duplicates()
        assert (
            len(pairs) == 63556
            and pairs.product_id.nunique() == 2326
            and pairs.store_id.nunique() == 40
        )
        assert pd.concat([sales.supplier, inv.supplier]).nunique() == 30
        assert not pairs.duplicated().any()
        by_store = []
        snapshot = inv[inv.start.le(END) & inv.end.ge(END)]
        for store, group in pairs.groupby("store_id"):
            sold = set(sales.loc[sales.store_id.eq(store), "product_id"])
            recorded = set(inv.loc[inv.store_id.eq(store), "product_id"])
            current = snapshot[snapshot.store_id.eq(store)]
            by_store.append(
                dict(
                    store_id=store,
                    recorded_skus=len(group),
                    sales_skus=len(sold),
                    inventory_skus=len(recorded),
                    snapshot_skus=len(current),
                    zero_snapshot=int(current.qty_clean.eq(0).sum()),
                    unknown_snapshot=len(group) - len(current),
                    never_recorded_skus=2326 - len(group),
                )
            )
        pd.DataFrame(by_store).to_csv(folder / "store_coverage.csv", index=False)
        ordered = inv.sort_values(["product_id", "store_id", "start"])
        gaps = (
            ordered.start - ordered.groupby(["product_id", "store_id"]).end.shift()
        ).dt.days
        summary = dict(
            sources=summaries,
            raw_db_columns_equal=True,
            products=2326,
            stores=40,
            suppliers=30,
            pairs=63556,
            date_min=str(sales.date.min().date()),
            date_max=str(sales.date.max().date()),
            raw_zero_stock=int(inv.qty_raw.eq(0).sum()),
            negative_stock=int(inv.qty_raw.lt(0).sum()),
            nonpositive_unit_cost=int(inv.unit_cost.le(0).sum()),
            negative_unit_price=int(inv.unit_price.lt(0).sum()),
            return_rows=int(sales.is_return.eq(1).sum()),
            open_intervals=int(inv.open_interval.sum()),
            invalid_intervals=int(inv.end.lt(inv.start).sum()),
            overlap_intervals=int(gaps.le(0).sum()),
            gap_intervals=int(gaps.gt(1).sum()),
            gap_days=int((gaps[gaps.gt(1)] - 1).sum()),
            totals={
                k: float(sales[k].sum())
                for k in ["gross_sales", "returns", "net_sales", "revenue", "cogs"]
            },
        )
        summary["totals"]["gross_profit"] = (
            summary["totals"]["revenue"] - summary["totals"]["cogs"]
        )
        assert summary["overlap_intervals"] == summary["invalid_intervals"] == 0
    save(folder, "data_audit.json", summary)


def audit_ml(folder):
    import joblib
    from src.experiments import features, recursive, recursive_ma, training_set

    sales, _ = load()
    ids = pd.read_csv(ROOT / "results/selected.csv").product_id.tolist()
    dates = pd.date_range(START, END)
    arr = (
        sales[sales.product_id.isin(ids)]
        .groupby(["product_id", "date"])
        .gross_sales.sum()
        .unstack(fill_value=0)
        .reindex(index=ids, columns=dates, fill_value=0)
        .to_numpy(float)
    )
    train = sales[
        sales.date.between(START, TRAIN_END)
        & sales.division.eq("Scholar Footwear")
        & sales.gross_sales.gt(0)
    ].copy()
    train["week"] = train.date.dt.to_period("W-SUN")
    rank = (
        train.groupby("product_id")
        .agg(weeks=("week", "nunique"), units=("gross_sales", "sum"))
        .reset_index()
    )
    assert (
        rank[rank.weeks.ge(16)]
        .sort_values(["weeks", "units", "product_id"], ascending=[False, False, True])
        .head(100)
        .product_id.tolist()
        == ids
    )
    report = {}
    for relative, upgraded in [("results", False), ("results/graduation_v1", True)]:
        directory = ROOT / relative
        back = pd.read_csv(directory / "backtest.csv")
        met = pd.read_csv(directory / "metrics.csv")
        keys = ["split", "model"] + (["strategy"] if upgraded else []) + ["horizon"]
        for key, g in back.groupby(keys):
            selector = np.ones(len(met), dtype=bool)
            for name, value in zip(keys, key):
                selector &= met[name].eq(value)
            row = met.loc[selector].iloc[0]
            for name, value in metrics(g.actual, g.forecast).items():
                np.testing.assert_allclose(row[name], value, rtol=1e-10, atol=1e-10)
        config = json.loads((ROOT / "results/graduation_v1/config.json").read_text())
        catalog = (
            sales[sales.date.le(TRAIN_END)][["product_id", "category"]]
            .drop_duplicates("product_id")
            .set_index("product_id")
        )
        categories = (
            catalog.loc[ids, "category"]
            .map({v: i for i, v in enumerate(config["category_vocabulary"])})
            .to_numpy()
        )
        models = {}
        for name in ["Random Forest", "LightGBM"]:
            for span in ([1, 7, 14, 30] if upgraded else [1]):
                filename = (
                    f'{name.replace(" ","_")}_{span}d.joblib'
                    if upgraded
                    else f'{name.replace(" ","_")}.joblib'
                )
                model = joblib.load(
                    (directory / "models" if upgraded else ROOT / "models") / filename
                )
                model.n_jobs = 1
                models[name, span] = model
        compared = 0
        for (split, origin), group in back.groupby(["split", "origin"]):
            day = pd.Timestamp(origin)
            j = dates.get_loc(day)
            hi = VAL_END if split == "validation" else END
            horizon = min(30, (hi - day).days + 1)
            assert day > TRAIN_END and day + pd.Timedelta(days=horizon - 1) <= hi
            for name in ["Moving Average", "Random Forest", "LightGBM"]:
                model = None if name == "Moving Average" else models[name, 1]
                rec = (
                    recursive_ma(arr[:, :j], horizon)
                    if upgraded and model is None
                    else (
                        recursive(arr[:, :j], day, categories, model, horizon)
                        if upgraded
                        else forecast(arr[:, :j], day, model, horizon)
                    )
                )
                selected = group[group.model.eq(name)]
                for (span, strategy), g in selected.assign(
                    strategy=selected.strategy if upgraded else "recursive"
                ).groupby(["horizon", "strategy"]):
                    g = g.set_index("product_id").loc[ids]
                    prediction = (
                        np.maximum(
                            0,
                            models[name, span].predict(
                                features(arr[:, :j], day, categories)
                            ),
                        )
                        if strategy == "direct"
                        else rec[:, :span].sum(1)
                    )
                    np.testing.assert_allclose(
                        g.forecast, prediction, rtol=1e-8, atol=1e-8
                    )
                    np.testing.assert_allclose(g.actual, arr[:, j : j + span].sum(1))
                    compared += len(g)
        report[relative] = dict(
            metrics_recalculated=len(met), prediction_rows_replayed=compared
        )
        if not upgraded:
            future = pd.read_csv(directory / "forecast.csv")
            for name, g in future.groupby("model"):
                pred = forecast(
                    arr,
                    END + pd.Timedelta(days=1),
                    None if name == "Moving Average" else models[name, 1],
                    30,
                )
                matrix = (
                    g.pivot(index="product_id", columns="date", values="forecast")
                    .loc[ids]
                    .to_numpy()
                )
                np.testing.assert_allclose(matrix, pred, rtol=1e-8, atol=1e-8)
        else:
            selection = pd.read_csv(directory / "validation_selection.csv")
            for row in selection.itertuples():
                candidate = met[
                    met.split.eq("validation") & met.horizon.eq(row.horizon)
                ]
                assert np.isclose(row.WAPE, candidate.WAPE.min())
            modified = arr.copy()
            modified[:, dates > TRAIN_END] = 999999
            for span in [1, 7, 14, 30]:
                x, y, _ = training_set(arr, dates, categories, span)
                xx, yy, _ = training_set(modified, dates, categories, span)
                pd.testing.assert_frame_equal(x, xx)
                np.testing.assert_array_equal(y, yy)
    stats = []
    for split, lo, hi in [
        ("train", START, TRAIN_END),
        ("validation", TRAIN_END + pd.Timedelta(days=1), VAL_END),
        ("test", VAL_END + pd.Timedelta(days=1), END),
    ]:
        values = arr[:, (dates >= lo) & (dates <= hi)]
        stats.append(
            dict(
                split=split,
                zero_day_ratio=float((values == 0).mean()),
                mean_daily_sales=float(values.mean()),
                std_daily_sales=float(values.std()),
            )
        )
    report.update(
        distribution=stats,
        new_fit=False,
        test_used_for_selection=False,
        post_test_exploratory=True,
        train_mutation_test="passed for 1/7/14/30 day targets",
    )
    save(folder, "ml_audit.json", report)


def audit_inventory(folder):
    from src.policy import simulate

    result = {}
    for relative in ["results/inventory_v1", "results/inventory_graduation_v1"]:
        directory = ROOT / relative
        frame = pd.read_csv(directory / "simulation.csv")
        summary = pd.read_csv(directory / "summary.csv")
        eligible = pd.read_csv(directory / "eligibility.csv")
        assert eligible.eligible.sum() == 27
        keys = ["initial_fraction", "policy", "model", "strategy"]
        for key, g in frame.groupby(keys):
            selector = np.ones(len(summary), dtype=bool)
            for name, value in zip(keys, key):
                selector &= summary[name].eq(value)
            row = summary[selector].iloc[0]
            for metric, column in [
                ("total_cost", "cost"),
                ("holding_cost", "holding"),
                ("shortage_cost", "shortage"),
                ("ordering_cost", "ordering"),
                ("demand", "demand"),
                ("filled", "filled"),
            ]:
                np.testing.assert_allclose(row[metric], g[column].sum())
            np.testing.assert_allclose(row.average_stock, g.ending_stock.mean())
            np.testing.assert_allclose(
                row.fill_rate, 100 * g.filled.sum() / g.demand.sum()
            )
            np.testing.assert_allclose(
                row.terminal_incoming,
                g.sort_values("week").groupby("product_id").tail(1).incoming.sum(),
            )
        for key, g in frame.groupby(keys + ["product_id"]):
            g = g.sort_values("week")
            np.testing.assert_allclose(g.opening_stock - g.filled, g.ending_stock)
            np.testing.assert_allclose(g.demand - g.filled, g.shortage_units)
            np.testing.assert_allclose(g.cost, g.holding + g.shortage + g.ordering)
            np.testing.assert_allclose(g.received.iloc[1:], g.order.iloc[:-1])
            np.testing.assert_allclose(
                g.opening_stock.iloc[1:].to_numpy(),
                g.ending_stock.iloc[:-1].to_numpy() + g.received.iloc[1:].to_numpy(),
            )
        result[relative] = dict(
            skus=27,
            rows=len(frame),
            summary_rows=len(summary),
            flow_cost_arrival_checks="passed",
        )
    # Recalculate all legacy sensitivity rows, without changing the stored output.
    from src.pipeline import snapshot

    sales, inv = load()
    initial = (
        snapshot(inv, VAL_END)
        .groupby("product_id")
        .agg(stock=("qty_clean", "sum"), cost=("cost_clean", "median"))
    )
    selected = pd.read_csv(ROOT / "results/simulation.csv").product_id.unique()
    dates = pd.date_range("2026-02-02", "2026-03-01")
    hist = (
        sales[sales.product_id.isin(selected) & sales.date.isin(dates)]
        .groupby(["product_id", "date"])
        .gross_sales.sum()
        .unstack(fill_value=0)
        .reindex(index=selected, columns=dates, fill_value=0)
    )
    pred = pd.read_csv(ROOT / "results/backtest.csv")
    saved = pd.read_csv(ROOT / "results/sensitivity.csv")
    for scenario, lead, holding, shortage in [
        ("base", 1, 0.2, 0.5),
        ("lead_2w", 2, 0.2, 0.5),
        ("holding_30pct", 1, 0.3, 0.5),
        ("shortage_100pct", 1, 0.2, 1.0),
    ]:
        for model in pred.model.unique():
            rows = []
            for pid in selected:
                g = pred[
                    pred.split.eq("test")
                    & pred.horizon.eq(7)
                    & pred.product_id.eq(pid)
                    & pred.model.eq(model)
                ].sort_values("origin")
                safety = int(
                    np.ceil(
                        1.645
                        * hist.loc[pid].to_numpy().reshape(4, 7).sum(1).std(ddof=1)
                        * np.sqrt(lead + 1)
                    )
                )
                rows.extend(
                    simulate(
                        g.actual.to_numpy(),
                        g.forecast.to_numpy(),
                        initial.loc[pid, "stock"],
                        initial.loc[pid, "cost"],
                        safety,
                        lead,
                        holding,
                        shortage,
                    )
                )
            row = saved[saved.scenario.eq(scenario) & saved.model.eq(model)].iloc[0]
            np.testing.assert_allclose(row.cost, sum(r["cost"] for r in rows))
            np.testing.assert_allclose(
                row.fill_rate,
                100 * sum(r["filled"] for r in rows) / sum(r["demand"] for r in rows),
            )
    result["sensitivity_rows_recomputed"] = len(saved)
    save(folder, "inventory_audit.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--section", choices=["data", "ml", "inventory"], required=True)
    parser.add_argument("--output", default=str(ROOT / "results/final_polish"))
    args = parser.parse_args()
    folder = Path(args.output)
    folder.mkdir(parents=True, exist_ok=True)
    {"data": audit_data, "ml": audit_ml, "inventory": audit_inventory}[args.section](
        folder
    )
    print(args.section + " audit passed")
