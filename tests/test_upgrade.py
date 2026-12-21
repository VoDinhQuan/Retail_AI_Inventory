import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from src.experiments import features, training_set
from src.pipeline import TRAIN_END, main as legacy_main
from src.policy import simulate, recommendation
from src.database import migrate
from src.operations import (
    initialize,
    create,
    approve,
    reject,
    save_catalog,
    delete_catalog,
    save_product,
    stock_report,
)


@pytest.fixture
def upgraded():
    con = sqlite3.connect(":memory:")
    con.executescript(
        """CREATE TABLE products(product_id TEXT PRIMARY KEY,supplier TEXT,division TEXT,category TEXT,subcategory TEXT,segment TEXT,description TEXT,brand TEXT,unit TEXT,active INTEGER);
    INSERT INTO products VALUES('P','Supplier','D','C',NULL,NULL,'Product','B','U',1);
    CREATE TABLE stores(store_id TEXT PRIMARY KEY);INSERT INTO stores VALUES('STR-1006'),('S2');
    CREATE TABLE store_products(product_id TEXT,store_id TEXT);INSERT INTO store_products VALUES('P','STR-1006');"""
    )
    initialize(
        con,
        pd.DataFrame(
            [["P", "STR-1006", 10], ["P", "S2", 2]],
            columns=["product_id", "store_id", "qty_clean"],
        ),
    )
    migrate(con)
    yield con
    con.close()


def test_migration_idempotent_and_fk(upgraded):
    migrate(upgraded)
    assert upgraded.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert not upgraded.execute("PRAGMA foreign_key_check").fetchall()
    with pytest.raises(sqlite3.IntegrityError):
        with upgraded:
            upgraded.execute("INSERT INTO operational_stock VALUES('NO','S2',0)")


def test_transfer_both_warehouses_reconcile(upgraded):
    create(upgraded, "manager", "TRANSFER", "P", "STR-1006", 4, "S2")
    approve(upgraded, "manager", 1)
    ledger = upgraded.execute(
        "SELECT store_id,delta,before_qty,after_qty FROM stock_ledger ORDER BY store_id"
    ).fetchall()
    assert ledger == [("S2", 4, 2, 6), ("STR-1006", -4, 10, 6)]
    report = stock_report(upgraded, "manager")
    assert report.reconciliation_difference.eq(0).all()
    assert report.received.sum() == report.issued.sum() == 4
    assert len(stock_report(upgraded, "staff")) == 1
    with pytest.raises(ValueError):
        stock_report(upgraded, "staff", "S2")


def test_failed_approval_atomic_and_reject(upgraded):
    create(upgraded, "staff", "OUT", "P", "STR-1006", 11)
    with pytest.raises(ValueError):
        approve(upgraded, "manager", 1)
    assert upgraded.execute("SELECT COUNT(*) FROM stock_ledger").fetchone()[0] == 0
    assert upgraded.execute("SELECT status FROM movements").fetchone()[0] == "pending"
    with pytest.raises(ValueError):
        reject(upgraded, "staff", 1)
    reject(upgraded, "manager", 1)
    with pytest.raises(ValueError):
        approve(upgraded, "manager", 1)
    with pytest.raises(ValueError):
        reject(upgraded, "manager", 1)


def test_unknown_stock_count_remains_unknown_opening(upgraded):
    with upgraded:
        upgraded.execute("DELETE FROM operational_stock WHERE store_id='S2'")
        upgraded.execute("DELETE FROM stock_opening WHERE store_id='S2'")
    create(upgraded, "manager", "IN", "P", "S2", 2)
    with pytest.raises(ValueError):
        approve(upgraded, "manager", 1)
    create(upgraded, "manager", "COUNT", "P", "S2", 0)
    approve(upgraded, "manager", 2)
    row = stock_report(upgraded, "manager", "S2").iloc[0]
    assert (
        row.closing_stock == 0
        and pd.isna(row.opening_stock)
        and pd.isna(row.reconciliation_difference)
    )


def test_transfer_unknown_destination_rolls_back(upgraded):
    with upgraded:
        upgraded.execute("DELETE FROM operational_stock WHERE store_id='S2'")
    create(upgraded, "manager", "TRANSFER", "P", "STR-1006", 2, "S2")
    with pytest.raises(ValueError):
        approve(upgraded, "manager", 1)
    assert (
        upgraded.execute(
            "SELECT qty FROM operational_stock WHERE store_id='STR-1006'"
        ).fetchone()[0]
        == 10
    )
    assert upgraded.execute("SELECT COUNT(*) FROM stock_ledger").fetchone()[0] == 0


def test_catalog_crud_and_cascade(upgraded):
    with pytest.raises(ValueError):
        save_catalog(upgraded, "staff", "brands", "New")
    save_catalog(upgraded, "manager", "brands", "New")
    delete_catalog(upgraded, "manager", "brands", "New")
    save_catalog(upgraded, "manager", "categories", "Renamed", old="C")
    assert upgraded.execute("SELECT category FROM products").fetchone()[0] == "Renamed"
    with pytest.raises(ValueError):
        delete_catalog(upgraded, "manager", "categories", "Renamed")
    save_catalog(
        upgraded, "manager", "suppliers", "Supplier", old="Supplier", lead_days=14
    )
    assert upgraded.execute("SELECT lead_days FROM suppliers").fetchone()[0] == 14


def test_product_role_and_references(upgraded):
    values = dict(
        product_id="P2",
        description="New product",
        division="D",
        category="C",
        brand="B",
        unit="U",
        supplier="Supplier",
        active=1,
    )
    with pytest.raises(ValueError):
        save_product(upgraded, "staff", values)
    save_product(upgraded, "manager", values)
    values["active"] = 0
    save_product(upgraded, "manager", values, existing="P2")
    with pytest.raises(ValueError):
        create(upgraded, "manager", "IN", "P2", "S2", 1)
    values["category"] = "Missing"
    with pytest.raises(ValueError):
        save_product(upgraded, "manager", values, existing="P2")


@pytest.mark.parametrize("horizon", [7, 14, 30])
def test_direct_labels_purged_at_split(horizon):
    dates = pd.date_range("2025-11-01", "2026-01-31")
    arr = np.arange(len(dates), dtype=float).reshape(1, -1)
    x, y, origins = training_set(arr, dates, [0], horizon)
    assert origins[-1] + pd.Timedelta(days=horizon - 1) <= TRAIN_END
    j = dates.get_loc(origins[-1])
    assert y[-1] == arr[0, j : j + horizon].sum()
    assert x.lag1.iloc[-1] == arr[0, j - 1]
    changed = arr.copy()
    changed[:, dates > TRAIN_END] = 1e9
    x2, y2, _ = training_set(changed, dates, [0], horizon)
    pd.testing.assert_frame_equal(x, x2)
    np.testing.assert_array_equal(y, y2)


def test_intermittent_features():
    arr = np.zeros((2, 35))
    arr[0, -5] = 7
    f = features(arr, pd.Timestamp("2026-01-01"), [0, 1])
    assert f.days_since_sale.tolist() == [5, 35]
    assert f.sale_ratio7.iloc[0] == pytest.approx(1 / 7)
    assert f.std7.iloc[0] > 0


def test_minmax_and_initial_pipeline():
    path = simulate(
        [5, 5, 5], [99, 99, 99], 10, 10, 0, policy="min_max", minimum=5, maximum=15
    )
    assert [r["order"] for r in path] == [0, 10, 0]
    assert path[1]["incoming"] == 10 and path[2]["received"] == 10
    assert path[2]["opening_stock"] == 10
    r = simulate([5], [5], 0, 10, 0, initial_incoming={0: 8})[0]
    assert r["received"] == 8 and r["filled"] == 5 and r["order"] == 2


def test_long_lead_and_cost_identity():
    path = simulate([10] * 4, [10] * 4, 0, 10, 0, lead=2)
    assert path[0]["received"] == path[1]["received"] == 0
    assert path[2]["received"] == 30
    for r in path:
        assert r["opening_stock"] - r["filled"] == r["ending_stock"]
        assert r["demand"] == r["filled"] + r["shortage_units"]
        assert r["cost"] == pytest.approx(r["holding"] + r["shortage"] + r["ordering"])


@pytest.mark.parametrize(
    "kwargs",
    [dict(stock=-1), dict(actual=[-1]), dict(forecast=[float("nan")]), dict(lead=0)],
)
def test_invalid_simulation(kwargs):
    args = dict(actual=[1], forecast=[1], stock=1, unit_cost=10, safety=0)
    args.update(kwargs)
    with pytest.raises(ValueError):
        simulate(**args)


def test_existing_database_fails_before_outputs(monkeypatch, tmp_path):
    import src.pipeline as pipeline

    db = tmp_path / "retail.db"
    db.write_bytes(b"protected")
    monkeypatch.setattr(pipeline, "DB", db)
    monkeypatch.setattr(
        pipeline, "load", lambda: pytest.fail("Read data before overwrite guard")
    )
    with pytest.raises(FileExistsError):
        legacy_main()
    assert db.read_bytes() == b"protected"


def test_operational_connection_cannot_write_history(tmp_path):
    from src.database import connect

    with sqlite3.connect(tmp_path / "demo.db") as con:
        con.execute("CREATE TABLE demo(id INTEGER)")
    with sqlite3.connect(tmp_path / "retail.db") as con:
        con.execute("CREATE TABLE sales(qty INTEGER)")
    con = connect(tmp_path / "demo.db")
    try:
        assert con.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == 0
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            con.execute("INSERT INTO sales VALUES(99)")
    finally:
        con.close()


def test_frozen_skus_selected_only_from_train():
    from src.pipeline import ROOT, START, TRAIN_END

    db = ROOT / "data/retail.db"
    if not db.exists():
        pytest.skip("Requires original local dataset")
    with sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True) as con:
        train = pd.read_sql_query(
            """SELECT s.product_id,s.date,s.gross_sales FROM sales s JOIN products p USING(product_id)
        WHERE p.division='Scholar Footwear' AND s.gross_sales>0 AND s.date>=? AND s.date<?""",
            con,
            params=(str(START.date()), str((TRAIN_END + pd.Timedelta(days=1)).date())),
            parse_dates=["date"],
        )
    train["week"] = train.date.dt.to_period("W-SUN")
    rank = (
        train.groupby("product_id")
        .agg(weeks=("week", "nunique"), units=("gross_sales", "sum"))
        .reset_index()
    )
    expected = (
        rank[rank.weeks.ge(16)]
        .sort_values(["weeks", "units", "product_id"], ascending=[False, False, True])
        .head(100)
        .product_id.tolist()
    )
    assert expected == pd.read_csv(ROOT / "results/selected.csv").product_id.tolist()


def test_group_rollback(upgraded):
    c = upgraded
    c.execute("INSERT INTO products(product_id,description,active) VALUES('Q','Q',1)")
    c.execute("INSERT INTO operational_stock VALUES('Q','S2',1)")
    c.commit()
    mid = create(c, "manager", "OUT", "P", "S2", 1, extra=[("Q", 2)])
    with pytest.raises(ValueError):
        approve(c, "manager", mid)
    assert c.execute("SELECT COUNT(*) FROM stock_ledger").fetchone()[0] == 0
    reject(c, "manager", mid, "Thiếu")
    assert (
        c.execute(
            "SELECT COUNT(*) FROM movement_groups WHERE reason='Thiếu'"
        ).fetchone()[0]
        == 2
    )
    mid = create(c, "manager", "IN", "P", "S2", 1, extra=[("Q", 2)])
    approve(c, "manager", mid)
    assert stock_report(c, "manager", "S2").received.sum() == 3


def test_stale_and_dates(upgraded):
    c = upgraded
    count = create(c, "manager", "COUNT", "P", "S2", 4)
    approve(c, "manager", create(c, "manager", "IN", "P", "S2", 3))
    with pytest.raises(ValueError, match="đếm lại"):
        approve(c, "manager", count)
    assert stock_report(c, "manager", "S2", end="2000-01-01").closing_stock.item() == 2
    assert (
        stock_report(c, "manager", "S2", start="2099-01-01").opening_stock.item() == 5
    )


def test_periodic():
    r = recommendation(8, [1] * 14, periodic=True)
    assert (r["order"], r["order_in_days"], r["empty_day"], r["stockout_day"]) == (
        6,
        0,
        8,
        9,
    )
    assert simulate([2], [5], 4, 1, 0, protection=[7])[0]["order"] == 3


def test_change_password(upgraded):
    from src.operations import change_password, auth

    with pytest.raises(ValueError):
        change_password(upgraded, "staff", "wrong", "new-password")
    change_password(upgraded, "staff", "Staff123!", "new-password")
    assert auth(upgraded, "staff", "new-password")
    assert not auth(upgraded, "staff", "Staff123!")


def test_smart_flow(upgraded):
    from src.operations import set_limits
    from src.reporting import live_stock

    c = upgraded
    store = "STR-1006"
    with c:
        for table in ("operational_stock", "stock_opening"):
            c.execute(f"UPDATE {table} SET qty=50 WHERE store_id=?", (store,))
    set_limits(c, "manager", "P", store, 10, 60)

    def state():
        return live_stock(c, "staff").iloc[0]

    out = create(c, "staff", "OUT", "P", store, 40, interactive=True)
    assert state().stock == 50
    with pytest.raises(ValueError):
        create(c, "staff", "OUT", "P", store, 40, interactive=True)
    approve(c, "manager", out)
    assert (state().stock, state().status, state().order) == (10, "Sắp hết hàng", 50)

    def request(qty):
        return create(
            c, "staff", "IN", "P", store, qty, suggestion=(10, 10, 60), interactive=True
        )

    short = request(20)
    assert (state().stock, state().pending_qty, state().order) == (10, 20, 30)
    with pytest.raises(ValueError):
        request(30)
    reject(c, "manager", short, "Chưa nhận")
    assert state().order == 50
    receipt = request(50)
    with pytest.raises(ValueError):
        request(50)
    assert state().stock == 10
    approve(c, "manager", receipt)
    with pytest.raises(ValueError):
        approve(c, "manager", receipt)
    with pytest.raises(ValueError):
        request(50)
    assert (state().stock, state().status, state().order, state().pending_qty) == (
        60,
        "An toàn",
        0,
        0,
    )
    report = stock_report(c, "staff").iloc[0]
    assert (
        report.opening_stock,
        report.issued,
        report.received,
        report.closing_stock,
        report.reconciliation_difference,
    ) == (50, 40, 50, 60, 0)


def test_smart_transfer(upgraded):
    from src.operations import set_limits
    from src.reporting import live_stock

    c = upgraded
    store = "STR-1006"
    with pytest.raises(ValueError):
        set_limits(c, "staff", "P", store, 2, 4)
    with pytest.raises(ValueError):
        live_stock(c, "staff", "S2")
    assert live_stock(c, "staff").iloc[0].status == "Thiếu dữ liệu"
    set_limits(c, "manager", "P", store, 2, 4)
    set_limits(c, "manager", "P", "S2", 2, 9)
    assert live_stock(c, "staff").iloc[0].excess_units == 6
    with pytest.raises(ValueError):
        create(c, "manager", "TRANSFER", "P", store, 7, "S2", suggestion=(2, 2, 9))
    mid = create(c, "manager", "TRANSFER", "P", store, 6, "S2", suggestion=(2, 2, 9))
    assert live_stock(c, "staff").iloc[0].excess_units == 0
    with pytest.raises(ValueError):
        create(c, "manager", "IN", "P", "S2", 1)
    approve(c, "manager", mid)
    assert live_stock(c, "manager").stock.sum() == 12
    with pytest.raises(ValueError):
        create(c, "staff", "OUT", "P", store, 5, interactive=True)


def test_count_offsetting_changes(upgraded):
    c = upgraded
    count = create(c, "manager", "COUNT", "P", "S2", 5)
    for kind in ["IN", "OUT"]:
        approve(c, "manager", create(c, "manager", kind, "P", "S2", 1))
    with pytest.raises(ValueError, match="đếm lại"):
        approve(c, "manager", count)


def test_pending_outbound_capacity(upgraded):
    create(upgraded, "staff", "OUT", "P", "STR-1006", 7, interactive=True)
    with pytest.raises(ValueError, match="khả dụng"):
        create(
            upgraded, "manager", "TRANSFER", "P", "STR-1006", 4, "S2", interactive=True
        )


def test_low_after_small_receipt(upgraded):
    from src.operations import set_limits
    from src.reporting import live_stock

    set_limits(upgraded, "manager", "P", "S2", 5, 20)
    approve(upgraded, "manager", create(upgraded, "manager", "IN", "P", "S2", 2))
    row = live_stock(upgraded, "manager", "S2").iloc[0]
    assert row.status == "Sắp hết hàng" and row.order == 16


def test_recheck_transfer_target(upgraded):
    from src.operations import set_limits

    c = upgraded
    set_limits(c, "manager", "P", "STR-1006", 1, 4)
    set_limits(c, "manager", "P", "S2", 2, 8)
    mid = create(
        c, "manager", "TRANSFER", "P", "STR-1006", 6, "S2", suggestion=(2, 2, 8)
    )
    set_limits(c, "manager", "P", "STR-1006", 1, 8)
    with pytest.raises(ValueError, match="điều chuyển"):
        approve(c, "manager", mid)
    assert (
        c.execute(
            "SELECT qty FROM operational_stock WHERE store_id='STR-1006'"
        ).fetchone()[0]
        == 10
    )


def test_limit_request_and_duplicate_account(upgraded):
    from src.operations import set_limits, save_user

    set_limits(upgraded, "manager", "P", "S2", 2, 9)
    with pytest.raises(ValueError, match="vượt"):
        create(upgraded, "manager", "IN", "P", "S2", 8, suggestion=(2, 2, 9))
    with pytest.raises(ValueError, match="đã được sử dụng"):
        save_user(upgraded, "manager", "STAFF", "temporary", "staff", "S2")
