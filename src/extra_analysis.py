"""Optional small sensitivity check and recorded-stock turnover proxy."""

from pathlib import Path
import sqlite3, math
import pandas as pd
import argparse
from src.pipeline import VAL_END
from src.policy import simulate

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"


def main(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    with sqlite3.connect(
        (ROOT / "data/retail.db").as_uri() + "?mode=ro", uri=True
    ) as con:
        inv = pd.read_sql_query(
            "SELECT product_id,store_id,start,end,qty_clean,cost_clean FROM inventory",
            con,
            parse_dates=["start", "end"],
        )
        sales = pd.read_sql_query(
            "SELECT product_id,store_id,date,gross_sales,cogs FROM sales",
            con,
            parse_dates=["date"],
        )
    end = sales.date.max()
    start = end - pd.Timedelta(days=27)
    clip = inv[inv.start.le(end) & inv.end.ge(start)].copy()
    clip["days"] = (clip.end.clip(upper=end) - clip.start.clip(lower=start)).dt.days + 1
    clip["value_days"] = clip.qty_clean * clip.cost_clean * clip.days
    a = clip.groupby("product_id").agg(
        recorded_cost_days=("value_days", lambda x: x.sum(min_count=1)),
        observed_pair_days=("days", "sum"),
    )
    a["avg_recorded_stock_cost"] = a.recorded_cost_days / 28
    a["cogs_28d"] = (
        sales[sales.date.between(start, end)].groupby("product_id").cogs.sum()
    )
    a["turnover_28d_proxy"] = a.cogs_28d / a.avg_recorded_stock_cost.where(
        a.avg_recorded_stock_cost.gt(0)
    )
    a.reset_index().to_csv(output / "turnover.csv", index=False)
    sim = pd.read_csv(RES / "simulation.csv")
    pred = pd.read_csv(RES / "backtest.csv")
    ids = sim.product_id.unique()
    initial = (
        inv[inv.start.le(VAL_END) & inv.end.ge(VAL_END)]
        .groupby("product_id")
        .agg(stock=("qty_clean", "sum"), cost=("cost_clean", "median"))
    )
    d = pd.date_range(end=VAL_END, periods=28)
    hist = (
        sales[sales.date.isin(d) & sales.product_id.isin(ids)]
        .groupby(["product_id", "date"])
        .gross_sales.sum()
        .unstack(fill_value=0)
        .reindex(index=ids, columns=d, fill_value=0)
    )
    rows = []
    for label, lead, holding, shortage in [
        ("no_buffer", 1, 0.2, 0.5),
        ("base", 1, 0.2, 0.5),
        ("lead_2w", 2, 0.2, 0.5),
        ("holding_30pct", 1, 0.3, 0.5),
        ("shortage_100pct", 1, 0.2, 1.0),
    ]:
        for (pid, model), g in pred[
            (pred.split == "test") & (pred.horizon == 7) & pred.product_id.isin(ids)
        ].groupby(["product_id", "model"]):
            g = g.sort_values("origin")
            std = float(hist.loc[pid].to_numpy().reshape(4, 7).sum(1).std(ddof=1))
            ss = (
                0
                if label == "no_buffer"
                else math.ceil(1.645 * std * math.sqrt(lead + 1))
            )
            for r in simulate(
                g.actual.to_numpy(),
                g.forecast.to_numpy(),
                initial.loc[pid, "stock"],
                initial.loc[pid, "cost"],
                ss,
                lead,
                holding,
                shortage,
            ):
                rows.append(dict(scenario=label, model=model, **r))
    result = (
        pd.DataFrame(rows)
        .groupby(["scenario", "model"])
        .agg(cost=("cost", "sum"), demand=("demand", "sum"), filled=("filled", "sum"))
        .reset_index()
    )
    result["fill_rate"] = 100 * result.filled / result.demand
    result.to_csv(output / "sensitivity.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    main(parser.parse_args().output)
