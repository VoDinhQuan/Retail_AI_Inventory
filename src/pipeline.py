from pathlib import Path
import zipfile, sqlite3, json, math
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from lightgbm import LGBMRegressor
import joblib
from src.policy import simulate
from src.operations import initialize

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
DB = ROOT / "data" / "retail.db"
START = pd.Timestamp("2025-06-02")
TRAIN_END = pd.Timestamp("2025-12-28")
VAL_END = pd.Timestamp("2026-03-01")
END = pd.Timestamp("2026-04-24")
KEY = ["product_id", "store_id"]
FEAT = ["lag1", "lag7", "lag14", "lag28", "mean7", "mean14", "mean28", "dow", "month"]


def load():
    with zipfile.ZipFile(ROOT / "data/raw/dataset.zip") as z:
        s = pd.read_csv(z.open(next(n for n in z.namelist() if "sales" in n)))
        i = pd.read_csv(z.open(next(n for n in z.namelist() if "inventory" in n)))
    common = {
        "Product No": "product_id",
        "Store": "store_id",
        "Supplier": "supplier",
        "Product Division": "division",
        "Product Category": "category",
        "Product Subcategory": "subcategory",
        "Product Segment": "segment",
        "Product Description": "description",
    }
    s = s.drop_duplicates().rename(
        columns={
            **common,
            "Transaction Date": "date",
            "Qty Sold": "qty",
            "Is Return": "is_return",
            "Sales Amount": "revenue",
            "Cogs": "cogs",
            "Sales Type": "sales_type",
            "Number of Transactions": "transactions",
        }
    )
    i = i.drop_duplicates().rename(
        columns={
            **common,
            "Start Date": "start",
            "End Date": "end",
            "Qty on hand": "qty_raw",
            "Stock Unit Cost Price": "unit_cost",
            "Stock Unit Selling Price": "unit_price",
            "Cost of Stocks": "stock_cost",
            "Stocks Selling Amount": "stock_value",
            "Stock Status": "stock_status",
        }
    )
    s["date"] = pd.to_datetime(s.date)
    i["start"] = pd.to_datetime(i.start)
    i["open_interval"] = i.end.eq("9999-12-31")
    i["end"] = pd.to_datetime(
        i.end.mask(i.open_interval, END.strftime("%Y-%m-%d"))
    ).clip(upper=END)
    assert i.end.ge(i.start).all()
    ordered = i.sort_values(KEY + ["start"])
    prev = ordered.groupby(KEY).end.shift()
    assert not ordered.start.le(prev).any(), "Overlapping stock intervals"
    s["gross_sales"] = s.qty.where(s.is_return.eq(0), 0)
    s["returns"] = s.qty.abs().where(s.is_return.eq(1), 0)
    assert s.gross_sales.ge(0).all()
    s["net_sales"] = s.gross_sales - s.returns
    i["qty_clean"] = i.qty_raw.clip(lower=0)
    i["negative_flag"] = i.qty_raw.lt(0)
    i["cost_clean"] = i.unit_cost.where(i.unit_cost.gt(0))
    return s, i


def snapshot(i, date):
    return i[i.start.le(date) & i.end.ge(date)].copy()


def feature(history, d):
    h = np.asarray(history)
    assert h.shape[1] >= 28
    return pd.DataFrame(
        dict(
            lag1=h[:, -1],
            lag7=h[:, -7],
            lag14=h[:, -14],
            lag28=h[:, -28],
            mean7=h[:, -7:].mean(axis=1),
            mean14=h[:, -14:].mean(axis=1),
            mean28=h[:, -28:].mean(axis=1),
            dow=d.dayofweek,
            month=d.month,
        )
    )


def forecast(history, origin, model, horizon=30):
    h = np.asarray(history, dtype=float).copy()
    out = []
    for k in range(horizon):
        f = feature(h, origin + pd.Timedelta(days=k))
        p = f.mean7.to_numpy() if model is None else model.predict(f[FEAT])
        p = np.maximum(0, p)
        out.append(p)
        h = np.column_stack([h, p])
    return np.array(out).T


def metrics(a, p):
    a = np.asarray(a)
    e = np.asarray(p) - a
    return dict(
        MAE=float(abs(e).mean()),
        RMSE=float(np.sqrt((e**2).mean())),
        WAPE=float(abs(e).sum() / a.sum() * 100) if a.sum() else None,
        Bias=float(e.mean()),
    )


def main():
    # Refuse before touching models or CSVs, not after the experiment has run.
    if DB.exists():
        raise FileExistsError(
            "Existing database protected. Use src.experiments for new runs."
        )
    if any(RES.glob("*.csv")) or any((ROOT / "models").glob("*.joblib")):
        raise FileExistsError(
            "Existing legacy results/models protected. Use src.bootstrap to build a missing DB or src.experiments for a new run."
        )
    RES.mkdir(parents=True, exist_ok=True)
    (ROOT / "models").mkdir(parents=True, exist_ok=True)
    DB.parent.mkdir(parents=True, exist_ok=True)
    s, i = load()
    products = pd.concat([s, i])[
        [
            "product_id",
            "supplier",
            "division",
            "category",
            "subcategory",
            "segment",
            "description",
        ]
    ].drop_duplicates("product_id")
    products["brand"] = "Unknown"
    products["unit"] = "unit"
    products["active"] = 1
    stores = pd.DataFrame({"store_id": sorted(set(s.store_id) | set(i.store_id))})
    pairs = pd.concat([s[KEY], i[KEY]]).drop_duplicates()
    tr = s[
        s.date.between(START, TRAIN_END)
        & s.division.eq("Scholar Footwear")
        & s.gross_sales.gt(0)
    ].copy()
    tr["week"] = tr.date.dt.to_period("W-SUN")
    rank = (
        tr.groupby("product_id")
        .agg(weeks=("week", "nunique"), units=("gross_sales", "sum"))
        .reset_index()
    )
    selected = (
        rank[rank.weeks.ge(16)]
        .sort_values(["weeks", "units", "product_id"], ascending=[False, False, True])
        .head(100)
    )
    ids = selected.product_id.tolist()
    selected.to_csv(RES / "selected.csv", index=False)
    dates = pd.date_range(START, END)
    y = (
        s[s.product_id.isin(ids)]
        .groupby(["product_id", "date"])
        .gross_sales.sum()
        .unstack(fill_value=0)
        .reindex(index=ids, columns=dates, fill_value=0)
    )
    arr = y.to_numpy(float)
    X = []
    Y = []
    for j, d in enumerate(dates):
        if j >= 28 and d <= TRAIN_END:
            X.append(feature(arr[:, :j], d))
            Y.append(arr[:, j])
    x = pd.concat(X, ignore_index=True)
    target = np.concatenate(Y)
    models = {
        "Moving Average": None,
        "Random Forest": RandomForestRegressor(
            n_estimators=100, max_depth=9, min_samples_leaf=5, random_state=42, n_jobs=2
        ),
        "LightGBM": LGBMRegressor(
            n_estimators=120,
            num_leaves=15,
            learning_rate=0.05,
            random_state=42,
            n_jobs=2,
            verbosity=-1,
        ),
    }
    for name, m in models.items():
        if m is not None:
            m.fit(x[FEAT], target)
            joblib.dump(m, ROOT / "models" / f'{name.replace(" ","_")}.joblib')
    rows = []
    daily = []
    for split, lo, hi in [
        ("validation", TRAIN_END + pd.Timedelta(days=1), VAL_END),
        ("test", VAL_END + pd.Timedelta(days=1), END),
    ]:
        for origin in pd.date_range(lo, hi, freq="7D"):
            j = dates.get_loc(origin)
            h = min(30, (hi - origin).days + 1)
            if h < 7:
                continue
            for name, m in models.items():
                p = forecast(arr[:, :j], origin, m, h)
                actual = arr[:, j : j + h]
                for span in (7, 14, 30):
                    if h >= span:
                        rows.extend(
                            dict(
                                split=split,
                                origin=origin.date().isoformat(),
                                product_id=pid,
                                model=name,
                                horizon=span,
                                actual=a,
                                forecast=b,
                            )
                            for pid, a, b in zip(
                                ids, actual[:, :span].sum(1), p[:, :span].sum(1)
                            )
                        )
                if split == "test":
                    daily.extend(
                        dict(
                            origin=origin.date().isoformat(),
                            product_id=pid,
                            date=(origin + pd.Timedelta(days=k)).date().isoformat(),
                            model=name,
                            actual=actual[n, k],
                            forecast=p[n, k],
                        )
                        for n, pid in enumerate(ids)
                        for k in range(h)
                    )
    preds = pd.DataFrame(rows)
    met = pd.DataFrame(
        [
            dict(split=k[0], model=k[1], horizon=k[2], **metrics(g.actual, g.forecast))
            for k, g in preds.groupby(["split", "model", "horizon"])
        ]
    )
    best = (
        met[(met.split == "validation") & (met.horizon == 7)]
        .sort_values("WAPE")
        .iloc[0]
        .model
    )
    preds.to_csv(RES / "backtest.csv", index=False)
    met.to_csv(RES / "metrics.csv", index=False)
    pd.DataFrame(daily).to_csv(RES / "test_daily.csv", index=False)
    initial = snapshot(i, VAL_END)
    recent = s[
        s.date.between(VAL_END - pd.Timedelta(days=27), VAL_END) & s.gross_sales.gt(0)
    ][KEY].drop_duplicates()
    known = set(map(tuple, initial[KEY].to_numpy()))
    coverage = (
        recent.assign(known=[tuple(a) in known for a in recent[KEY].to_numpy()])
        .groupby("product_id")
        .known.mean()
    )
    init = initial.groupby("product_id").agg(
        stock=("qty_clean", "sum"), cost=("cost_clean", "median")
    )
    elig = [
        p
        for p in ids
        if p in init.index
        and pd.notna(init.loc[p, "cost"])
        and coverage.get(p, 0) >= 0.8
    ]
    sim = []
    for pid in elig:
        n = ids.index(pid)
        j = dates.get_loc(VAL_END + pd.Timedelta(days=1))
        sigma = float(np.std(arr[n, j - 28 : j].reshape(4, 7).sum(1), ddof=1))
        ss = math.ceil(1.645 * sigma * math.sqrt(2))
        for model in models:
            g = preds[
                (preds.split == "test")
                & (preds.horizon == 7)
                & (preds.product_id == pid)
                & (preds.model == model)
            ].sort_values("origin")
            for r in simulate(
                g.actual.to_numpy(),
                g.forecast.to_numpy(),
                int(init.loc[pid, "stock"]),
                float(init.loc[pid, "cost"]),
                ss,
            ):
                sim.append(dict(product_id=pid, model=model, **r))
    sim = pd.DataFrame(sim)
    sim.to_csv(RES / "simulation.csv", index=False)
    summary = (
        sim.groupby("model")
        .agg(
            cost=("cost", "sum"),
            demand=("demand", "sum"),
            filled=("filled", "sum"),
            holding=("holding", "sum"),
            shortage=("shortage", "sum"),
            ordering=("ordering", "sum"),
            average_stock=("ending_stock", "mean"),
        )
        .reset_index()
    )
    summary["fill_rate"] = 100 * summary.filled / summary.demand
    summary.to_csv(RES / "simulation_summary.csv", index=False)
    final = []
    origin = END + pd.Timedelta(days=1)
    for name, m in models.items():
        p = forecast(arr, origin, m)
        final.extend(
            dict(
                product_id=pid,
                model=name,
                date=(origin + pd.Timedelta(days=k)).date().isoformat(),
                forecast=p[n, k],
            )
            for n, pid in enumerate(ids)
            for k in range(30)
        )
    future = pd.DataFrame(final)
    future.to_csv(RES / "forecast.csv", index=False)
    abc = (
        s.groupby("product_id")
        .agg(
            revenue=("revenue", "sum"),
            gross_sales=("gross_sales", "sum"),
            cogs=("cogs", "sum"),
        )
        .sort_values("revenue", ascending=False)
    )
    positive = abc.revenue.clip(lower=0)
    before = (positive.cumsum() - positive) / positive.sum()
    abc["abc"] = np.select([before < 0.8, before < 0.95], ["A", "B"], default="C")
    last = s[s.gross_sales.gt(0)].groupby("product_id").date.max()
    abc["days_since_sale"] = (END - last).dt.days
    recent28 = (
        s[s.date.gt(END - pd.Timedelta(days=28))]
        .groupby("product_id")
        .gross_sales.sum()
    )
    prior28 = (
        s[
            s.date.gt(END - pd.Timedelta(days=56))
            & s.date.le(END - pd.Timedelta(days=28))
        ]
        .groupby("product_id")
        .gross_sales.sum()
    )
    abc["recent28"] = recent28.reindex(abc.index, fill_value=0)
    abc["prior28"] = prior28.reindex(abc.index, fill_value=0)
    abc["unusual"] = ((abc.recent28 - abc.prior28).abs() >= 5) & (
        (abc.recent28 - abc.prior28).abs() >= 0.5 * abc.prior28.clip(lower=1)
    )
    snap = snapshot(i, END)
    abc["snapshot_stock"] = snap.groupby("product_id").qty_clean.sum()
    abc["slow_moving"] = abc.snapshot_stock.gt(0) & abc.days_since_sale.ge(30)
    abc["sales_to_stock_28d"] = abc.recent28 / abc.snapshot_stock.where(
        abc.snapshot_stock.gt(0)
    )
    abc.reset_index().to_csv(RES / "analytics.csv", index=False)
    if DB.exists():
        raise FileExistsError(
            "Move or back up existing retail.db before rebuilding; operational data would be lost."
        )
    with sqlite3.connect(DB) as con:
        for table, frame in [
            ("products", products),
            ("stores", stores),
            ("store_products", pairs),
            (
                "sales",
                s[
                    ["date"]
                    + KEY
                    + [
                        "gross_sales",
                        "returns",
                        "net_sales",
                        "revenue",
                        "cogs",
                        "sales_type",
                        "transactions",
                    ]
                ],
            ),
            (
                "inventory",
                i[
                    ["start", "end"]
                    + KEY
                    + [
                        "qty_raw",
                        "qty_clean",
                        "unit_price",
                        "cost_clean",
                        "negative_flag",
                        "open_interval",
                    ]
                ],
            ),
            ("forecast", future),
            ("metrics", met),
            ("backtest", preds),
            ("simulation", sim),
            ("analytics", abc.reset_index()),
        ]:
            frame.to_sql(table, con, index=False)
        con.executescript(
            "CREATE UNIQUE INDEX product_pk ON products(product_id); CREATE UNIQUE INDEX store_pk ON stores(store_id); CREATE UNIQUE INDEX pair_pk ON store_products(product_id,store_id); CREATE INDEX sales_idx ON sales(store_id,product_id,date); CREATE INDEX inv_idx ON inventory(store_id,product_id,start,end);"
        )
        initialize(con, snap)
    audit = dict(
        sales_rows=len(s),
        inventory_rows=len(i),
        products=len(products),
        stores=len(stores),
        pairs=len(pairs),
        negative_stock=int(i.negative_flag.sum()),
        open_intervals=int(i.open_interval.sum()),
        selected=len(ids),
        training_rows=len(x),
        simulation_skus=len(elig),
        best_validation_7d=best,
        train_end=str(TRAIN_END.date()),
        validation_end=str(VAL_END.date()),
        data_end=str(END.date()),
        forecast_scope="pooled SKU; observed gross sales proxy; recursive daily; fixed train fit",
    )
    (RES / "audit.json").write_text(json.dumps(audit, indent=2))
    print(json.dumps(audit, indent=2))
    print(met.to_string(index=False))
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
