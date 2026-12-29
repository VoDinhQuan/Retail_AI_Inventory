"""Generate pending demo warehouse documents from store-level demand forecasts."""

from collections import defaultdict
import math

from src.automation import suggested_limits
from src.operations import actor, _ensure_stock_limits, _line, _metadata, _validate_request, _post
from src.reporting import live_stock


def create_forecast_documents(con, user, store, *, simulate_receipt=False, apply_limits=False):
    """One explicit run, with fresh stock and history under a write lock.

    Forecasts are store-level MA28 at the historical cutoff. The confirmed
    limits take precedence. Missing limits may be estimated for this run only
    or saved for eligible SKU/store pairs when the manager explicitly authorizes it.
    Normally keep stock unchanged. The explicit manager-only demo simulation
    posts only the documents created in this transaction, clearly marked as
    simulated receipts. Forecasts never create sales/issues.
    """
    with con:
        con.execute("BEGIN IMMEDIATE")
        role, assigned = actor(con, user)
        if (simulate_receipt or apply_limits) and role != "manager":
            raise ValueError("Chỉ quản lý được áp dụng ngưỡng hoặc mô phỏng giao nhận")
        if not store or (role != "manager" and store != assigned):
            raise ValueError("Chọn đúng kho cần bổ sung")
        if not con.execute("SELECT 1 FROM stores WHERE store_id=?", (store,)).fetchone():
            raise ValueError("Kho không hợp lệ")
        last = con.execute("SELECT date(max(date)) FROM historical.sales").fetchone()[0]
        if not last:
            return {"documents": 0, "imports": 0, "transfers": 0, "units": 0}
        history = {
            p: units / 28
            for p, units in con.execute(
                """SELECT product_id, SUM(CASE WHEN date>=date(?,'-27 days')
                          AND date<date(?,'+1 day') THEN gross_sales ELSE 0 END)
                   FROM historical.sales WHERE store_id=? GROUP BY product_id
                   HAVING date(MIN(date))<=date(?,'-27 days')""",
                (last, last, store, last),
            )
            if units is not None and math.isfinite(units) and units > 0
        }
        suppliers = {
            p: (name, lead)
            for p, name, lead in con.execute(
                """SELECT p.product_id,s.name,s.lead_days FROM products p
                   JOIN suppliers s ON p.supplier=s.name
                   WHERE p.active=1 AND s.active=1"""
            )
        }
        rows = live_stock(con, user, None if role == "manager" else store)
        limits_created = 0
        fresh_limits = set()
        if apply_limits:
            # Classify even well-stocked products, not just those needing an order.
            new_limits = []
            for row in rows[rows.store_id.eq(store)].itertuples(index=False):
                if (
                    not math.isfinite(row.stock) or math.isfinite(row.target)
                    or row.product_id not in history or row.product_id not in suppliers
                ):
                    continue
                _, lead = suppliers[row.product_id]
                if lead is None or not 1 <= lead <= 23:
                    continue
                proposal = suggested_limits(history[row.product_id], lead)
                if proposal is not None:
                    new_limits.append((row.product_id, store, proposal[0], proposal[1]))
            if new_limits:
                _ensure_stock_limits(con)
                for item in new_limits:
                    inserted = con.execute(
                        "INSERT INTO stock_limits(product_id,store_id,minimum,target) VALUES(?,?,?,?) "
                        "ON CONFLICT(product_id,store_id) DO NOTHING", item
                    ).rowcount
                    limits_created += inserted
                    if inserted:
                        fresh_limits.add(item[0])
                rows = live_stock(con, user, None)
        donors = defaultdict(list)
        if role == "manager":
            for row in rows.itertuples(index=False):
                if row.store_id != store and row.excess_units > 0 and not row.pending_qty:
                    donors[row.product_id].append(row)
            for candidates in donors.values():
                candidates.sort(key=lambda row: (-row.excess_units, row.store_id))
        _metadata(con)
        con.execute("""CREATE TABLE IF NOT EXISTS suggested_transfers(
                    line_id INTEGER PRIMARY KEY REFERENCES movements(id))""")
        headers = {}
        new_lines = []
        result = {"documents": 0, "imports": 0, "transfers": 0, "units": 0}
        for row in rows[rows.store_id.eq(store)].itertuples(index=False):
            pid = row.product_id
            if (
                pid not in history or pid not in suppliers or row.pending_qty
                or not math.isfinite(row.stock)
            ):
                continue
            supplier, lead = suppliers[pid]
            if lead is None or not 1 <= lead <= 23:
                continue
            rate = history[pid]
            saved = math.isfinite(row.minimum) and math.isfinite(row.target)
            if saved:
                minimum, target = int(row.minimum), int(row.target)
            else:
                proposal = suggested_limits(rate, lead)
                if proposal is None:
                    continue
                minimum, target, _ = proposal
            stock = int(row.stock)
            if stock > minimum or target <= stock:
                continue
            qty = target - stock
            # One inbound document per SKU/warehouse; no partial transfer +
            # purchase overlap. Use a donor only if it covers the whole shortage.
            source, destination, kind = store, None, "IN"
            if saved:
                donor = next((d for d in donors[pid] if d.excess_units >= qty), None)
                if donor is not None:
                    source, destination, kind = donor.store_id, store, "TRANSFER"
            if saved:
                _validate_request(con, pid, store, source if destination else None,
                                  qty, (stock, minimum, target))
            basis = ("ngưỡng MA28 vừa được quản lý xác nhận" if pid in fresh_limits else
                     "ngưỡng đã lưu" if saved else "ngưỡng MA28 ước tính cho kỳ này")
            note = (
                f"Tự động | MA28 tại {store} đến {last}: {rate:.2f}/ngày; "
                f"dự báo 7 ngày {rate*7:.1f}; giao {lead} ngày; {basis}: "
                f"tối thiểu {minimum}, mục tiêu {target}, tồn {stock}, cần {qty}. "
                "Dữ liệu lịch sử dùng cho demo."
            )
            if simulate_receipt:
                note += " MÔ PHỎNG giao nhận đủ hàng; không phải giao nhận thực tế."
            mid = _line(con, user, kind, pid, source, qty, destination, note)
            new_lines.append(mid)
            group = (kind, source, destination, supplier if kind == "IN" else None)
            header = headers.setdefault(group, mid)
            con.execute(
                """INSERT INTO movement_groups(line_id,document_id,expected)
                   VALUES(?,?,(SELECT qty FROM operational_stock
                   WHERE product_id=? AND store_id=?))""",
                (mid, header, pid, source),
            )
            if kind == "TRANSFER":
                con.execute("INSERT INTO suggested_transfers VALUES(?)", (mid,))
            result["imports" if kind == "IN" else "transfers"] += 1
            result["units"] += qty
        if simulate_receipt:
            for mid in new_lines:
                _post(con, user, mid)
        result["documents"] = len(headers)
        if apply_limits:
            result["limits"] = limits_created
        return result
