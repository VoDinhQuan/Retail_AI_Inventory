"""Weekly inventory comparison using frozen forecasts and pre-Test parameters."""

import argparse
import json
import math
import hashlib
from pathlib import Path
import sqlite3
import pandas as pd
import numpy as np
import plotly.express as px
from src.pipeline import ROOT, VAL_END
from src.policy import simulate


def main(output, predictions):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    with sqlite3.connect(
        f'file:{(ROOT/"data/retail.db").as_posix()}?mode=ro', uri=True
    ) as con:
        inv = pd.read_sql_query(
            "SELECT * FROM inventory", con, parse_dates=["start", "end"]
        )
        sales = pd.read_sql_query(
            "SELECT product_id,store_id,date,gross_sales FROM sales",
            con,
            parse_dates=["date"],
        )
    ids = pd.read_csv(ROOT / "results/selected.csv").product_id.tolist()
    snap = inv[inv.start.le(VAL_END) & inv.end.ge(VAL_END)]
    recent = sales[
        sales.date.between(VAL_END - pd.Timedelta(days=27), VAL_END)
        & sales.gross_sales.gt(0)
    ]
    pairs = recent[["product_id", "store_id"]].drop_duplicates()
    known = set(map(tuple, snap[["product_id", "store_id"]].to_numpy()))
    pairs["known"] = [
        tuple(row) in known for row in pairs[["product_id", "store_id"]].to_numpy()
    ]
    coverage = pairs.groupby("product_id").known.mean()
    initial = snap.groupby("product_id").agg(
        stock=("qty_clean", lambda x: x.sum(min_count=1)), cost=("cost_clean", "median")
    )
    eligibility = (
        pd.DataFrame({"product_id": ids})
        .set_index("product_id")
        .join(initial)
        .join(coverage.rename("coverage"))
    )
    eligibility["eligible"] = (
        eligibility.stock.notna()
        & eligibility.cost.gt(0)
        & eligibility.coverage.ge(0.8)
    )
    eligibility["reason"] = np.select(
        [
            eligibility.stock.isna(),
            ~eligibility.cost.gt(0),
            ~eligibility.coverage.ge(0.8),
        ],
        ["unknown_stock", "invalid_cost", "coverage_below_80pct"],
        default="eligible",
    )
    eligibility.reset_index().to_csv(output / "eligibility.csv", index=False)
    days = pd.date_range(VAL_END - pd.Timedelta(days=27), VAL_END)
    hist = (
        recent.groupby(["product_id", "date"])
        .gross_sales.sum()
        .unstack(fill_value=0)
        .reindex(index=ids, columns=days, fill_value=0)
    )
    # Use daily-recursive predictions for weekly placement. Direct totals are not a daily path.
    pred = pd.read_csv(predictions)
    if "strategy" not in pred:
        pred["strategy"] = "legacy_recursive"
    pred = pred[pred.split.eq("test")]
    keys = ["origin", "model", "strategy", "product_id"]
    totals = pred.loc[pred.horizon.eq(14), keys + ["forecast"]]
    pred = pred[pred.horizon.eq(7)].merge(
        totals.rename(columns={"forecast": "protection"}), on=keys, validate="1:1"
    )
    if pred.empty:
        raise ValueError("Missing matched 7 and 14 day forecasts")
    rows = []
    for pid, init in eligibility[eligibility.eligible].iterrows():
        weeks = hist.loc[pid].to_numpy().reshape(4, 7).sum(1)
        ss = math.ceil(1.645 * weeks.std(ddof=1) * math.sqrt(2))
        minimum = math.ceil(weeks.mean() + ss)
        maximum = math.ceil(weeks.mean() * 2 + ss)
        for (model, strategy), g in pred[pred.product_id.eq(pid)].groupby(
            ["model", "strategy"]
        ):
            g = g.sort_values("origin")
            for fraction in (0.5, 0.75, 1.0):
                for policy in ("order_up_to", "min_max"):
                    path = simulate(
                        g.actual.to_numpy(),
                        g.forecast.to_numpy(),
                        math.floor(init.stock * fraction),
                        init.cost,
                        ss,
                        protection=g.protection.to_numpy(),
                        policy=policy,
                        minimum=minimum,
                        maximum=maximum,
                    )
                    for origin, r in zip(g.origin, path):
                        rows.append(
                            dict(
                                product_id=pid,
                                model=model,
                                strategy=strategy,
                                policy=policy,
                                initial_fraction=fraction,
                                origin=origin,
                                safety=ss,
                                minimum=minimum,
                                maximum=maximum,
                                **r,
                            )
                        )
    frame = pd.DataFrame(rows)
    frame.to_csv(output / "simulation.csv", index=False)
    summary = (
        frame.groupby(["initial_fraction", "policy", "model", "strategy"])
        .agg(
            orders=("order", lambda q: q.gt(0).sum()),
            shortage_units=("shortage_units", "sum"),
            total_cost=("cost", "sum"),
            holding_cost=("holding", "sum"),
            shortage_cost=("shortage", "sum"),
            ordering_cost=("ordering", "sum"),
            demand=("demand", "sum"),
            filled=("filled", "sum"),
            average_stock=("ending_stock", "mean"),
            terminal_incoming=("incoming", "sum"),
        )
        .reset_index()
    )
    # Terminal incoming is counted only at the last week for each SKU.
    terminal = (
        frame.sort_values("week")
        .groupby(["initial_fraction", "policy", "model", "strategy", "product_id"])
        .tail(1)
        .groupby(["initial_fraction", "policy", "model", "strategy"])
        .incoming.sum()
    )
    summary["terminal_incoming"] = [
        terminal.loc[tuple(r)]
        for r in summary[
            ["initial_fraction", "policy", "model", "strategy"]
        ].itertuples(index=False, name=None)
    ]
    summary["fill_rate"] = np.where(
        summary.demand > 0, 100 * summary.filled / summary.demand, np.nan
    )
    summary.to_csv(output / "summary.csv", index=False)
    px.bar(
        summary,
        x="initial_fraction",
        y="total_cost",
        color="policy",
        facet_col="model",
        facet_row="strategy",
        barmode="group",
        title="Hypothetical initial inventory scenarios",
    ).write_html(output / "cost_scenarios.html", include_plotlyjs=True)
    config = dict(
        eligible_skus=int(eligibility.eligible.sum()),
        selected_skus=len(ids),
        post_test_exploratory=True,
        initial_fractions=[0.5, 0.75, 1.0],
        assumed=True,
        protection_days=14,
        lead_weeks=1,
        review_weeks=1,
        holding_rate=0.2,
        shortage_rate=0.5,
        order_fee=5,
        minimum="pre-Test weekly mean * lead + safety",
        maximum="pre-Test weekly mean * (lead+review) + safety",
        event_order="receive at week start; order using position before weekly sales; sell; charge ending-stock holding",
        demand="observed gross sales proxy; lost sales; no initial pipeline",
        limitations="weekly timing only, no exact stockout day; no purchase cost or terminal pipeline valuation; partial pooled stock above 80% coverage; average_stock is mean SKU-week ending stock",
        predictions=str(predictions),
    )
    (output / "config.json").write_text(json.dumps(config, indent=2), encoding="utf8")
    (output / "source_snapshot.py").write_bytes(Path(__file__).read_bytes())
    (output / "prediction_sha256.txt").write_text(
        hashlib.sha256(Path(predictions).read_bytes()).hexdigest(), encoding="utf8"
    )
    print(json.dumps(config, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--predictions", default="results/backtest.csv")
    args = parser.parse_args()
    main(args.output, args.predictions)
