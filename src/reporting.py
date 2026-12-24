"""Read-only business views. Scope follows recorded SKU/store pairs, never a grid."""

import numpy as np
import pandas as pd
from src.operations import actor


def authorized_store(con, user, store=None):
    role, assigned = actor(con, user)
    if role != "manager":
        if store is not None and store != assigned:
            raise ValueError("Không có quyền xem kho này")
        return assigned
    return store


def inventory_view(con, user, store=None, *, read_history=None):
    """Keep live pairs and quantities separate from read-only historical aggregates.

    Only the last two queries can be cached. Never cache an assignment, product
    activity, a balance or a pending document, even across two UI reruns.
    """
    store = authorized_store(con, user, store)
    latest = con.execute("SELECT date(max(date)) FROM historical.sales").fetchone()[0]
    sql = """WITH pairs AS (
      SELECT product_id,store_id FROM main.store_products WHERE (:store IS NULL OR store_id=:store)
      UNION SELECT product_id,store_id FROM main.operational_stock WHERE (:store IS NULL OR store_id=:store)
    ) SELECT p.*,k.store_id,s.qty,
      NOT EXISTS(SELECT 1 FROM historical.products hp WHERE hp.product_id=p.product_id) is_demo_product
      FROM main.products p LEFT JOIN pairs k USING(product_id)
      LEFT JOIN main.operational_stock s ON s.product_id=p.product_id AND s.store_id=k.store_id
      WHERE (:store IS NULL OR k.store_id=:store) ORDER BY p.product_id,k.store_id"""
    frame = pd.read_sql_query(sql, con, params={"store": store})
    if read_history is None:

        def read_history(query, args):
            return pd.read_sql_query(query, con, params=args)

    sales = read_history(
        """SELECT product_id,store_id,1 has_sales,
        SUM(CASE WHEN date>=date(?1,'-27 days') AND date<date(?1,'+1 day') THEN gross_sales ELSE 0 END) recent_units,
        MAX(CASE WHEN gross_sales>0 THEN substr(date,1,10) END) last_sale
        FROM historical.sales WHERE (?2 IS NULL OR store_id=?2) GROUP BY product_id,store_id""",
        (latest, store),
    )
    snapshots = read_history(
        """SELECT product_id,store_id,1 has_inventory,
        MAX(CASE WHEN start<=datetime(?1,'+1 day','-1 second') AND end>=?1 THEN 1 ELSE 0 END) has_snapshot,
        MAX(CASE WHEN start<=datetime(?1,'+1 day','-1 second') AND end>=?1 THEN cost_clean END) unit_cost
        FROM historical.inventory WHERE (?2 IS NULL OR store_id=?2) GROUP BY product_id,store_id""",
        (latest, store),
    )
    for facts in (sales, snapshots):
        frame = frame.merge(
            facts, on=["product_id", "store_id"], how="left", validate="one_to_one"
        )
    for col in ("has_sales", "has_inventory", "has_snapshot"):
        frame[col] = frame[col].eq(1).astype(int)
    frame["recent_units"] = pd.to_numeric(frame.recent_units).fillna(0)
    frame["unit_cost"] = pd.to_numeric(frame.unit_cost)
    frame["days_since_sale"] = (
        pd.Timestamp(latest) - pd.to_datetime(frame.last_sale)
    ).dt.days
    frame["stock_state"] = np.select(
        [frame.store_id.isna(), frame.qty.isna(), frame.qty.eq(0)],
        ["Chưa gắn kho", "Chưa biết tồn", "Hết hàng"],
        default="Còn hàng",
    )
    frame["slow_moving"] = frame.qty.gt(0) & frame.days_since_sale.ge(30)
    frame["stock_value"] = frame.qty * frame.unit_cost
    return frame


def business_totals(con, user, store=None, start=None, end=None):
    store = authorized_store(con, user, store)
    row = con.execute(
        """SELECT COALESCE(SUM(gross_sales),0),COALESCE(SUM(returns),0),
        COALESCE(SUM(net_sales),0),COALESCE(SUM(revenue),0),COALESCE(SUM(cogs),0)
        FROM historical.sales WHERE (? IS NULL OR store_id=?)
        AND substr(date,1,10) BETWEEN ? AND ?""",
        (store, store, str(start or "0001-01-01"), str(end or "9999-12-31")),
    ).fetchone()
    gross, returned, net, revenue, cogs = row
    return dict(
        gross_sales=gross,
        returns=returned,
        net_sales=net,
        revenue=revenue,
        cogs=cogs,
        gross_profit=revenue - cogs,
        gross_margin=100 * (revenue - cogs) / revenue if revenue != 0 else None,
    )


def alert_view(
    con, user, store=None, lead=None, review=7, safety_ratio=0.25, _pairs=None
):
    """Every recorded product gets a status, including inactive/unknown/slow SKUs.

    Aggregated ML is restricted to the frozen 100 SKUs. Store MA uses observed
    sales only; no sale history is different from an observed zero-sales window.
    """
    import math
    from src.policy import recommendation

    store = authorized_store(con, user, store)
    if not 0 <= safety_ratio <= 1 or (lead is not None and lead < 1) or review < 1:
        raise ValueError("Tham số lead, review hoặc tồn an toàn không hợp lệ")
    pairs = inventory_view(con, user, store) if _pairs is None else _pairs
    if store is not None:
        pairs = pairs[pairs.store_id.eq(store)]
    if store is None:
        frame = pairs.groupby("product_id", as_index=False).agg(
            supplier=("supplier", "first"),
            active=("active", "first"),
            qty=("qty", lambda s: s.sum(min_count=1)),
            recent_units=("recent_units", "sum"),
            has_sales=("has_sales", "max"),
            days_since_sale=("days_since_sale", "min"),
        )
        recent = pairs[pairs.recent_units.gt(0)].copy()
        recent["known"] = recent.qty.notna()
        coverage = recent.groupby("product_id").known.mean()
        from src.automation import rank_forecasts

        forecasts = pd.read_sql_query(
            "SELECT * FROM historical.forecast ORDER BY date", con
        )
        metrics = pd.read_sql_query(
            "SELECT * FROM historical.metrics WHERE split='validation'", con
        )
        last = con.execute("SELECT date(max(date)) FROM historical.sales").fetchone()[0]
        paths = {}
        if last and not forecasts.empty:
            first = pd.Timestamp(last) + pd.Timedelta(days=1)
            ranked = rank_forecasts(forecasts, metrics, 30, first, {})
            for (pid, method), g in forecasts.groupby(["product_id", "model"]):
                if pid in ranked.index and ranked.at[pid, "model"] == method:
                    dates = pd.to_datetime(g.date, errors="coerce")
                    paths[pid] = g.loc[
                        dates.isin(pd.date_range(first, periods=30)), "forecast"
                    ].to_numpy(float)
    else:
        frame = pairs
        coverage = pd.Series(dtype=float)
        paths = {}
    supplier_leads = dict(
        con.execute("SELECT name,lead_days FROM suppliers").fetchall()
    )
    rows = []
    for row in frame.itertuples(index=False):
        stock = row.qty
        row_lead = int(lead if lead is not None else supplier_leads[row.supplier])
        state = (
            "Chưa biết tồn"
            if pd.isna(stock)
            else "Hết hàng" if stock == 0 else "Còn hàng"
        )
        record = dict(
            product_id=row.product_id,
            supplier=row.supplier,
            stock=stock,
            active=row.active,
            status=state,
            risk="Chưa đánh giá",
            reason="",
            order=None,
            excess_units=None,
            lead_days=row_lead,
            review_days=review,
            coverage=coverage.get(row.product_id, np.nan),
        )
        daily = (
            paths.get(row.product_id)
            if store is None
            else np.repeat(row.recent_units / 28, 30) if row.has_sales else None
        )
        reason = None
        if not row.active:
            record.update(status="Ngừng kinh doanh", order=0)
            reason = "Không đề xuất nhập SKU đã ngừng kinh doanh"
        elif pd.isna(stock):
            reason = "Chưa biết tồn; cần kiểm kê trước khi tính đề xuất"
        elif row_lead + review > 30:
            reason = "Lead Time + chu kỳ kiểm tra vượt dự báo 30 ngày"
        elif daily is None:
            reason = (
                "Không thuộc nhóm SKU ML gộp"
                if store is None
                else "Chưa có lịch sử bán tại cửa hàng"
            )
        elif store is None and (
            pd.isna(record["coverage"]) or record["coverage"] < 0.8
        ):
            reason = "Chưa đủ độ bao phủ tồn tại các cửa hàng bán gần đây"
        if reason is None:
            safety = math.ceil(daily[: row_lead + review].sum() * safety_ratio)
            record.update(
                safety=safety,
                forecast=float(daily[: row_lead + review].sum()),
                **recommendation(
                    stock, daily, row_lead, int(review), safety, periodic=True
                ),
            )
            record["reason"] = (
                "Thiếu trong Lead Time"
                if record["risk"] == "Cao"
                else (
                    "Thiếu trong thời gian bảo vệ"
                    if record["risk"] == "Trung bình"
                    else "Chưa dự kiến thiếu trong phạm vi bảo vệ"
                )
            )
        else:
            record["reason"] = reason
        if row.active and pd.notna(stock) and stock > 0 and row.recent_units == 0:
            record["status"] = (
                "Hàng chậm bán"
                if pd.notna(row.days_since_sale) and row.days_since_sale >= 30
                else "Còn tồn, không bán 28 ngày"
            )
            record["reason"] += "; còn tồn nhưng không bán trong 28 ngày, cần kiểm tra"
            if record["risk"] == "Thấp":
                record["risk"] = "Cần kiểm tra"
        if (
            row.active
            and stock == 0
            and row.recent_units == 0
            and record["risk"] == "Thấp"
        ):
            record.update(
                risk="Chưa đánh giá",
                reason="Tồn bằng 0 và không có bán gần đây; không kết luận nhu cầu thực bằng 0",
            )
        rows.append(record)
    return (
        pd.DataFrame(rows)
        if rows
        else pd.DataFrame(
            columns=[
                "product_id",
                "supplier",
                "stock",
                "active",
                "status",
                "risk",
                "reason",
                "order",
            ]
        )
    )


def _stock_rows(con, user, store=None, pid=None, *, active_only=True):
    """Tồn thực ghi nhận và phiếu chờ tách biệt, không dùng dự báo đã hết hạn."""
    from src.operations import has_limits

    store = authorized_store(con, user, store)
    limits = (
        "stock_limits"
        if has_limits(con)
        else "(SELECT NULL product_id,NULL store_id,NULL minimum,NULL target WHERE 0)"
    )
    frame = pd.read_sql_query(
        f"""
        WITH pairs AS (
          SELECT product_id,store_id FROM operational_stock
          WHERE (:store IS NULL OR store_id=:store) AND (:pid IS NULL OR product_id=:pid)
          UNION SELECT product_id,store_id FROM store_products
          WHERE (:store IS NULL OR store_id=:store) AND (:pid IS NULL OR product_id=:pid)
        ), pending AS (
          SELECT product_id,COALESCE(destination,store_id) store_id,sum(qty) pending_qty
          FROM movements WHERE status='pending' AND kind IN ('IN','TRANSFER') GROUP BY 1,2
        ), outgoing AS (
          SELECT product_id,store_id,sum(qty) reserved FROM movements
          WHERE status='pending' AND kind IN ('OUT','TRANSFER') GROUP BY 1,2
        )
        SELECT product_id,store_id,description,active,qty stock,minimum,target,
               COALESCE(pending_qty,0) pending_qty,COALESCE(reserved,0) reserved
        FROM pairs JOIN products USING(product_id)
        LEFT JOIN operational_stock USING(product_id,store_id)
        LEFT JOIN {limits} USING(product_id,store_id)
        LEFT JOIN pending USING(product_id,store_id)
        LEFT JOIN outgoing USING(product_id,store_id)
        WHERE :active_only=0 OR active=1
    """,
        con,
        params={"store": store, "pid": pid, "active_only": int(active_only)},
    )
    for col in ["stock", "minimum", "target"]:
        frame[col] = pd.to_numeric(frame[col])
    return frame


def live_stock(con, user, store=None, pid=None):
    return _classify(_stock_rows(con, user, store, pid).drop(columns="active"))


def overview_stock(con, user, store=None):
    """Read current balances once. Do not scan historical snapshots for KPIs."""
    store = authorized_store(con, user, store)
    rows = _stock_rows(con, user, store, active_only=False)
    summary = {
        "skus": (
            rows.product_id.nunique()
            if store
            else con.execute("SELECT COUNT(*) FROM main.products").fetchone()[0]
        ),
        "stores": rows.store_id.nunique(),
        "unknown": int(rows.stock.isna().sum()),
        "units": rows.stock.sum(min_count=1),
    }
    return summary, _classify(rows.loc[rows.active.eq(1)].drop(columns="active"))


def _classify(frame):
    known = frame.stock.notna() & frame.target.notna()
    low = known & frame.stock.le(frame.minimum)
    empty = frame.stock.eq(0)
    frame["status"] = np.select(
        [empty, low, frame.stock.gt(frame.target), known],
        ["Hết hàng", "Sắp hết hàng", "Tồn dư", "An toàn"],
        default="Thiếu dữ liệu",
    )
    frame["risk"] = np.select(
        [empty, low, known], ["Cao", "Trung bình", "Thấp"], default="Chưa đánh giá"
    )
    frame["order"] = (
        (frame.target - frame.stock - frame.pending_qty)
        .clip(lower=0)
        .where(low, 0)
        .where(known)
    )
    frame["excess_units"] = (frame.stock - frame.target - frame.reserved).clip(lower=0)
    frame["processing"] = np.where(frame.pending_qty.gt(0), "Đang chờ nhập hàng", "")
    frame["priority"] = np.select(
        [empty, low, frame.pending_qty.gt(0), frame.excess_units.gt(0), ~known],
        [0, 1, 2, 3, 4],
        default=5,
    )
    frame["action"] = np.select(
        [
            frame.stock.isna(),
            frame.pending_qty.gt(0),
            frame.order.gt(0),
            frame.target.isna(),
            frame.excess_units.gt(0),
        ],
        [
            "Cần kiểm kê",
            "Theo dõi phiếu chờ",
            "Cần bổ sung hàng",
            "Xác nhận ngưỡng",
            "Xem xét điều chuyển",
        ],
        default="Theo dõi thêm",
    )
    return frame.sort_values(
        ["priority", "order", "stock", "product_id"],
        ascending=[True, False, True, True],
        na_position="last",
    )
