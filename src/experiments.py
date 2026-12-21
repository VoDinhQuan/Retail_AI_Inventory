"""Post-test exploratory experiments. Never updates legacy results or the database."""

from pathlib import Path
import argparse
from time import perf_counter
import hashlib
import json
import platform
import sqlite3
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import plotly.express as px
from sklearn.ensemble import RandomForestRegressor
from lightgbm import LGBMRegressor
from src.pipeline import ROOT, START, TRAIN_END, VAL_END, END, metrics

HORIZONS = (7, 14, 30)


def features(history, day, categories):
    """All sales features end strictly before the prediction origin."""
    h = np.asarray(history, dtype=float)
    if h.ndim != 2 or h.shape[1] < 28:
        raise ValueError("At least 28 historical days required")
    values = {f"lag{k}": h[:, -k] for k in (1, 2, 3, 7, 14, 21, 28)}
    for k in (7, 14, 28):
        values[f"mean{k}"] = h[:, -k:].mean(1)
        values[f"std{k}"] = h[:, -k:].std(1)
        values[f"sale_ratio{k}"] = (h[:, -k:] > 0).mean(1)
    values["max7"] = h[:, -7:].max(1)
    values["trend"] = values["mean7"] - h[:, -14:-7].mean(1)
    values["zero28"] = (h[:, -28:] == 0).mean(1)
    values["weekend"] = int(day.dayofweek >= 5)
    positive = h > 0
    # A never-sold series is censored at the available history length.
    values["days_since_sale"] = np.where(
        positive.any(1), np.argmax(positive[:, ::-1], axis=1) + 1, h.shape[1]
    )
    values.update(dow=day.dayofweek, month=day.month, category=categories)
    return pd.DataFrame(values)


def training_set(arr, dates, categories, horizon, cutoff=TRAIN_END):
    xs, ys, origins = [], [], []
    for j in range(28, len(dates) - horizon + 1):
        # Purge origins whose multi-day target crosses the split boundary.
        if dates[j + horizon - 1] > cutoff:
            break
        xs.append(features(arr[:, :j], dates[j], categories))
        ys.append(arr[:, j : j + horizon].sum(1))
        origins.append(dates[j])
    if not xs:
        raise ValueError("No complete training labels")
    return pd.concat(xs, ignore_index=True), np.concatenate(ys), origins


def estimators(alternative=False):
    return {
        "Random Forest": RandomForestRegressor(
            n_estimators=100,
            max_depth=7 if alternative else 9,
            min_samples_leaf=12 if alternative else 5,
            random_state=42,
            n_jobs=1,
        ),
        "LightGBM": LGBMRegressor(
            n_estimators=120,
            num_leaves=9 if alternative else 15,
            objective="poisson" if alternative else "regression",
            learning_rate=0.05,
            random_state=42,
            n_jobs=1,
            verbosity=-1,
        ),
    }


def recursive(history, origin, categories, model, horizon):
    h = history.copy()
    output = []
    for step in range(horizon):
        p = np.maximum(
            0, model.predict(features(h, origin + pd.Timedelta(days=step), categories))
        )
        output.append(p)
        h = np.column_stack((h, p))
    return np.array(output).T


def data_audit(con, output):
    from src.pipeline import load
    import zipfile

    sales, inv = load()
    with zipfile.ZipFile(ROOT / "data/raw/dataset.zip") as z:
        raw = {
            name: pd.read_csv(z.open(name))
            for name in z.namelist()
            if name.endswith(".csv")
        }
    quality = []
    dictionary = []
    for name, frame in raw.items():
        quality.append(
            dict(
                source=name,
                rows=len(frame),
                exact_duplicates=int(frame.duplicated().sum()),
                missing=frame.isna().sum().to_dict(),
            )
        )
        for col in frame:
            dictionary.append(
                dict(
                    source=name,
                    field=col,
                    dtype=str(frame[col].dtype),
                    missing=int(frame[col].isna().sum()),
                    distinct=int(frame[col].nunique()),
                )
            )
    ordered = inv.sort_values(["product_id", "store_id", "start"])
    previous = ordered.groupby(["product_id", "store_id"]).end.shift()
    gaps = (ordered.start - previous).dt.days
    report = dict(
        sources=quality,
        products=con.execute("SELECT COUNT(*) FROM products").fetchone()[0],
        stores=con.execute("SELECT COUNT(*) FROM stores").fetchone()[0],
        negative_stock_rows=int(inv.negative_flag.sum()),
        unknown_stock_rows=int(inv.qty_raw.isna().sum()),
        return_rows=int(sales.is_return.eq(1).sum()),
        return_units=float(sales.returns.sum()),
        inventory_gap_intervals=int(gaps.gt(1).sum()),
        inventory_gap_days=int((gaps[gaps.gt(1)] - 1).sum()),
        open_intervals=int(inv.open_interval.sum()),
        overlap_intervals=int(gaps.le(0).sum()),
        invalid_intervals=int(inv.end.lt(inv.start).sum()),
        orphan_sales_products=con.execute(
            "SELECT COUNT(*) FROM sales s LEFT JOIN products p USING(product_id) WHERE p.product_id IS NULL"
        ).fetchone()[0],
        orphan_inventory_stores=con.execute(
            "SELECT COUNT(*) FROM inventory i LEFT JOIN stores s USING(store_id) WHERE s.store_id IS NULL"
        ).fetchone()[0],
        observed_sales_are_demand=False,
        sqlite_integrity=con.execute("PRAGMA integrity_check").fetchone()[0],
    )
    (output / "data_quality.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf8"
    )
    pd.DataFrame(dictionary).to_csv(output / "source_dictionary.csv", index=False)
    return report


def main(output, alternative=False):
    from src.bootstrap import verify_inputs

    verify_inputs()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    (output / "models").mkdir()
    with sqlite3.connect(
        f'file:{(ROOT/"data/retail.db").as_posix()}?mode=ro', uri=True
    ) as con:
        audit = data_audit(con, output)
        ids = pd.read_csv(ROOT / "results/selected.csv").product_id.tolist()
        sales = pd.read_sql_query(
            "SELECT product_id,date,gross_sales FROM sales", con, parse_dates=["date"]
        )
    # Category metadata comes from raw Train, never the editable demo catalog.
    from src.pipeline import load

    raw_sales, _ = load()
    products = (
        raw_sales[raw_sales.date.le(TRAIN_END)][["product_id", "category"]]
        .drop_duplicates("product_id")
        .set_index("product_id")
    )
    # Fit the static category vocabulary only on selected products present in Train.
    vocab = sorted(products.loc[ids, "category"].fillna("Unknown").unique())
    category = (
        products.loc[ids, "category"]
        .fillna("Unknown")
        .map({v: i for i, v in enumerate(vocab)})
        .to_numpy()
    )
    dates = pd.date_range(START, END)
    y = (
        sales[sales.product_id.isin(ids)]
        .groupby(["product_id", "date"])
        .gross_sales.sum()
        .unstack(fill_value=0)
        .reindex(index=ids, columns=dates, fill_value=0)
    )
    arr = y.to_numpy(float)
    fitted, training, timings = {}, [], []
    for horizon in (1, *HORIZONS):
        x, target, origins = training_set(arr, dates, category, horizon)
        for name, model in estimators(alternative).items():
            start = perf_counter()
            model.fit(x, target)
            timings.append(
                dict(model=name, horizon=horizon, seconds=perf_counter() - start)
            )
            fitted[horizon, name] = model
            joblib.dump(
                model, output / "models" / f'{name.replace(" ", "_")}_{horizon}d.joblib'
            )
        training.append(
            dict(
                horizon=horizon,
                rows=len(x),
                last_origin=str(origins[-1].date()),
                last_target_date=str(
                    (origins[-1] + pd.Timedelta(days=horizon - 1)).date()
                ),
            )
        )
    pd.DataFrame(timings).to_csv(output / "timings.csv", index=False)
    rows = []
    for split, lo, hi in [
        ("validation", TRAIN_END + pd.Timedelta(days=1), VAL_END),
        ("test", VAL_END + pd.Timedelta(days=1), END),
    ]:
        for origin in pd.date_range(lo, hi, freq="7D"):
            j = dates.get_loc(origin)
            horizon = min(30, (hi - origin).days + 1)
            if horizon < 7:
                continue
            rec = {
                name: recursive(arr[:, :j], origin, category, fitted[1, name], horizon)
                for name in estimators()
            }
            f = features(arr[:, :j], origin, category)
            for span in HORIZONS:
                if span > horizon:
                    continue
                actual = arr[:, j : j + span].sum(1)
                forecasts = [
                    (
                        "Moving Average",
                        "recursive",
                        recursive_ma(arr[:, :j], span).sum(1),
                    )
                ]
                for name in estimators():
                    forecasts.extend(
                        [
                            (name, "recursive", rec[name][:, :span].sum(1)),
                            (
                                name,
                                "direct",
                                np.maximum(0, fitted[span, name].predict(f)),
                            ),
                        ]
                    )
                for name, strategy, values in forecasts:
                    rows.extend(
                        dict(
                            split=split,
                            origin=str(origin.date()),
                            product_id=pid,
                            model=name,
                            strategy=strategy,
                            horizon=span,
                            actual=float(a),
                            forecast=float(p),
                        )
                        for pid, a, p in zip(ids, actual, values)
                    )
    backtest = pd.DataFrame(rows)
    met = pd.DataFrame(
        [
            dict(
                zip(["split", "model", "strategy", "horizon"], key),
                **metrics(g.actual, g.forecast),
            )
            for key, g in backtest.groupby(["split", "model", "strategy", "horizon"])
        ]
    )
    # Selection uses validation only. Test remains descriptive after prior exposure.
    chosen = (
        met[met.split.eq("validation")]
        .sort_values(["horizon", "WAPE", "model", "strategy"])
        .groupby("horizon")
        .head(1)
    )
    backtest.to_csv(output / "backtest.csv", index=False)
    met.to_csv(output / "metrics.csv", index=False)
    chosen.to_csv(output / "validation_selection.csv", index=False)
    for split in ("validation", "test"):
        frame = met[met.split.eq(split)].copy()
        frame["method"] = frame.model + " / " + frame.strategy
        px.bar(
            frame,
            x="horizon",
            y="WAPE",
            color="method",
            barmode="group",
            title=f"WAPE {split} — post-test exploratory",
        ).write_html(output / f"{split}_wape.html", include_plotlyjs=True)
    config = dict(
        created_utc=datetime.now(timezone.utc).isoformat(),
        post_test_exploratory=True,
        warning="Legacy Test was already observed; this is not a new untouched holdout.",
        scope=f"{len(ids)} frozen Train-selected pooled SKUs; observed gross sales, not latent demand",
        train_end=str(TRAIN_END.date()),
        validation_end=str(VAL_END.date()),
        test_end=str(END.date()),
        seed=42,
        category_vocabulary=vocab,
        category_constant=len(vocab) == 1,
        training=training,
        python=platform.python_version(),
        models={k: v.get_params() for k, v in estimators(alternative).items()},
        selected_sha256=hashlib.sha256(
            (ROOT / "results/selected.csv").read_bytes()
        ).hexdigest(),
        raw_sha256=hashlib.sha256(
            (ROOT / "data/raw/dataset.zip").read_bytes()
        ).hexdigest(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        audit=audit,
    )
    (output / "config.json").write_text(
        json.dumps(config, indent=2, default=str), encoding="utf8"
    )
    (output / "source_snapshot.py").write_bytes(Path(__file__).read_bytes())
    from importlib.metadata import version

    (output / "environment.json").write_text(
        json.dumps(
            {
                name: version(name)
                for name in [
                    "pandas",
                    "numpy",
                    "scikit-learn",
                    "lightgbm",
                    "joblib",
                    "plotly",
                ]
            },
            indent=2,
        ),
        encoding="utf8",
    )
    importance = []
    for (span, name), model in fitted.items():
        importance.extend(
            dict(horizon=span, model=name, feature=f, importance=float(v))
            for f, v in zip(x.columns, model.feature_importances_)
        )
    pd.DataFrame(importance).to_csv(output / "feature_importance.csv", index=False)
    print(chosen.to_string(index=False))


def recursive_ma(history, horizon):
    h = history.copy()
    values = []
    for _ in range(horizon):
        p = h[:, -7:].mean(1)
        values.append(p)
        h = np.column_stack((h, p))
    return np.array(values).T


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", required=True, help="New, non-existing run directory"
    )
    parser.add_argument("--alternative", action="store_true")
    args = parser.parse_args()
    main(args.output, args.alternative)
