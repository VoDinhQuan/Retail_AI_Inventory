"""Phân tích bán gộp trên toàn kỳ, không dùng để chọn mô hình."""

import sqlite3

import pandas as pd
import plotly.express as px
from src.pipeline import ROOT, metrics


def main(run):
    out = ROOT / "results" / "figures" / run.name
    out.mkdir(parents=True, exist_ok=False)
    with sqlite3.connect(
        (ROOT / "data/retail.db").as_uri() + "?mode=ro", uri=True
    ) as con:
        sales = pd.read_sql_query(
            """SELECT date,s.product_id,store_id,gross_sales,
            revenue,category FROM sales s LEFT JOIN products p USING(product_id)""",
            con,
            parse_dates=["date"],
        )
        stock = pd.read_sql_query("SELECT qty_raw FROM inventory", con)
    days = pd.date_range(sales.date.min(), sales.date.max())
    daily = sales.groupby("date").gross_sales.sum().reindex(days, fill_value=0)
    active = sales[sales.gross_sales > 0].groupby("product_id").date.nunique()
    sparse = 1 - active.reindex(sales.product_id.unique(), fill_value=0) / len(days)
    sparse.rename("zero_ratio").to_csv(out / "sparsity.csv")
    monthly = sales.groupby(sales.date.dt.strftime("%Y-%m")).revenue.sum()
    charts = {
        "01": px.bar(x=monthly.index, y=monthly.values, title="Doanh thu tháng"),
        "02": px.line(x=days, y=daily, title="Lượng bán theo ngày"),
        "03": px.bar(
            daily.groupby(days.dayofweek).mean(), title="Bán bình quân · 0 là thứ Hai"
        ),
        "04": px.bar(
            sales.groupby("product_id").gross_sales.sum().nlargest(10),
            title="Top SKU theo lượng",
        ),
        "05": px.bar(
            sales.groupby("store_id").revenue.sum().nlargest(10),
            title="Top kho theo doanh thu",
        ),
        "06": px.histogram(stock, x="qty_raw", title="Tồn gốc theo khoảng"),
        "07": px.histogram(sales, x="gross_sales", title="Lượng bán theo dòng"),
        "08": px.histogram(x=sparse, title="Tỷ lệ ngày không bán theo SKU"),
        "09": px.bar(
            sales.groupby("category", dropna=False).revenue.sum(),
            title="Doanh thu danh mục",
        ),
        "10": px.line(
            x=days, y=daily.rolling(28).mean(), title="Xu hướng bán bình quân 28 ngày"
        ),
    }
    for name, fig in charts.items():
        fig.write_html(out / (name + ".html"), include_plotlyjs="directory")
    bt = pd.read_csv(run / "backtest.csv")
    keys = ["split", "model", "strategy", "horizon", "product_id"]
    rows = [
        dict(
            zip(keys, key), origins=g.origin.nunique(), **metrics(g.actual, g.forecast)
        )
        for key, g in bt.groupby(keys)
    ]
    frame = pd.DataFrame(rows).sort_values("MAE", ascending=False)
    frame.to_csv(out / "sku_errors.csv", index=False)
    print(len(days), sparse.mean(), sparse.loc[bt.product_id.unique()].mean())
    print(
        frame.query("split=='test' and horizon==7 and model=='Moving Average'").head(3)
    )


if __name__ == "__main__":
    import sys
    from pathlib import Path

    main(Path(sys.argv[1]))
