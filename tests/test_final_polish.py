"""Regression tests for final audit findings, using disposable operational data."""

from pathlib import Path
from contextlib import closing
import shutil
import sqlite3
import pandas as pd
import pytest
from src.database import connect
from src.reporting import inventory_view, business_totals
from src.reporting import alert_view

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def operational(tmp_path):
    shutil.copy2(ROOT / "data/demo.db", tmp_path / "demo.db")
    (tmp_path / "retail.db").hardlink_to(ROOT / "data/retail.db")
    with closing(connect(tmp_path / "demo.db")) as con:
        yield con


def test_store_universe_does_not_invent_pairs(operational):
    frame = inventory_view(operational, "staff")
    recorded = {
        r[0]
        for r in operational.execute(
            "SELECT product_id FROM store_products WHERE store_id='STR-1006' UNION SELECT product_id FROM operational_stock WHERE store_id='STR-1006'"
        )
    }
    assert set(frame.product_id) == recorded
    assert frame.store_id.eq("STR-1006").all()
    assert len(frame) < 2326
    assert frame[frame.qty.isna()].stock_state.eq("Chưa biết tồn").all()
    assert frame[frame.qty.eq(0)].stock_state.eq("Hết hàng").all()
    with pytest.raises(ValueError):
        inventory_view(operational, "staff", "STR-1007")


def test_dashboard_totals_reconcile_monthly(operational):
    for store in [None, "STR-1006"]:
        total = business_totals(operational, "manager", store)
        for column in ["gross_sales", "returns", "net_sales", "revenue", "cogs"]:
            expected = operational.execute(
                f"SELECT SUM({column}) FROM historical.sales WHERE (? IS NULL OR store_id=?)",
                (store, store),
            ).fetchone()[0]
            assert total[column] == pytest.approx(expected)
        assert total["net_sales"] == total["gross_sales"] - total["returns"]
        assert total["gross_profit"] == pytest.approx(total["revenue"] - total["cogs"])
    staff = business_totals(operational, "staff")
    manager = business_totals(operational, "manager", "STR-1006")
    assert staff == manager


def test_alerts_retain_slow_unknown_and_inactive(operational):
    pairs = inventory_view(operational, "staff")
    frame = alert_view(operational, "staff")
    assert set(frame.product_id) == set(pairs.product_id)
    slow = pairs[pairs.qty.gt(0) & pairs.recent_units.eq(0)]
    assert not slow.empty
    selected = frame.set_index("product_id").loc[slow.product_id]
    assert selected.reason.str.contains("không bán").all()
    unknown = frame[frame.stock.isna()]
    assert unknown.risk.eq("Chưa đánh giá").all()
    assert unknown.order.isna().all()
    pid = frame.product_id.iloc[0]
    with operational:
        operational.execute("UPDATE products SET active=0 WHERE product_id=?", (pid,))
    row = alert_view(operational, "staff").set_index("product_id").loc[pid]
    assert row.order == 0 and row.status == "Ngừng kinh doanh"
    long = alert_view(operational, "staff", lead=31)
    assert long[long.active.eq(1)].order.isna().all()


def test_recommendation_waits_for_rop():
    from src.policy import recommendation

    row = recommendation(20, [2] * 30)
    assert row["rop"] == 14 and row["target"] == 28
    assert (
        row["order"] == 0
        and row["replenishment_gap"] == 8
        and row["order_in_days"] == 3
    )


@pytest.mark.parametrize("qty", [-1, 0, 1.5, float("nan"), float("inf"), "2", True])
def test_invalid_movement_input(operational, qty):
    from src.operations import create

    pid = operational.execute(
        "SELECT product_id FROM operational_stock WHERE store_id='STR-1006' LIMIT 1"
    ).fetchone()[0]
    with pytest.raises(ValueError):
        create(operational, "staff", "OUT", pid, "STR-1006", qty)


def test_deactivated_product_rejected_at_approval(operational):
    from src.operations import create, approve

    pid = operational.execute(
        "SELECT product_id FROM operational_stock WHERE store_id='STR-1006' LIMIT 1"
    ).fetchone()[0]
    create(operational, "staff", "IN", pid, "STR-1006", 2)
    mid = operational.execute("SELECT MAX(id) FROM movements").fetchone()[0]
    with operational:
        operational.execute("UPDATE products SET active=0 WHERE product_id=?", (pid,))
    with pytest.raises(ValueError, match="ngừng kinh doanh"):
        approve(operational, "manager", mid)
    assert (
        operational.execute(
            "SELECT status FROM movements WHERE id=?", (mid,)
        ).fetchone()[0]
        == "pending"
    )
    assert (
        operational.execute(
            "SELECT COUNT(*) FROM stock_ledger WHERE movement_id=?", (mid,)
        ).fetchone()[0]
        == 0
    )


def test_account_service_rechecks_active_role(operational):
    from src.operations import save_user, create, auth

    with pytest.raises(ValueError):
        save_user(operational, "staff", "evil", "password123", "manager", None)
    save_user(operational, "manager", "staff", "", "staff", "STR-1006", False, True)
    assert auth(operational, "staff", "Staff123!") is None
    with pytest.raises(ValueError):
        inventory_view(operational, "staff")
    save_user(operational, "manager", "staff", "", "manager", None, True, True)
    save_user(operational, "staff", "manager", "", "staff", "STR-1006", True, True)
    with pytest.raises(ValueError):
        save_user(operational, "manager", "other", "password123", "manager", None)
    with pytest.raises(ValueError):
        save_user(operational, "staff", "staff", "", "staff", "STR-1006", True, True)


def test_bootstrap_refuses_wrong_zip_before_writes(monkeypatch, tmp_path):
    import src.bootstrap as bootstrap
    import json

    (tmp_path / "data/raw").mkdir(parents=True)
    (tmp_path / "data/raw/dataset.zip").write_bytes(b"not the supplied source")
    (tmp_path / "data/source_manifest.json").write_text(
        json.dumps({"data/raw/dataset.zip": "bad-hash"})
    )
    monkeypatch.setattr(bootstrap, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="fingerprint"):
        bootstrap.main(tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_experiment_checks_frozen_inputs_before_output(monkeypatch, tmp_path):
    import src.bootstrap as bootstrap
    import src.experiments as experiments

    def mismatch():
        raise ValueError("Input fingerprint mismatch")

    monkeypatch.setattr(bootstrap, "verify_inputs", mismatch)
    with pytest.raises(ValueError, match="fingerprint"):
        experiments.main(tmp_path / "new_run")
    assert not (tmp_path / "new_run").exists()


def test_transfer_not_counted_as_external_purchase(operational):
    from src.operations import create, approve, stock_report

    pid, source, dest = operational.execute(
        """SELECT a.product_id,a.store_id,b.store_id FROM operational_stock a JOIN operational_stock b ON a.product_id=b.product_id AND a.store_id<>b.store_id JOIN products p ON p.product_id=a.product_id WHERE a.qty>=2 AND p.active=1 LIMIT 1"""
    ).fetchone()
    before = stock_report(operational, "manager")
    create(operational, "manager", "TRANSFER", pid, source, 2, dest)
    mid = operational.execute("SELECT MAX(id) FROM movements").fetchone()[0]
    approve(operational, "manager", mid)
    after = stock_report(operational, "manager")
    assert after.external_received.sum() == before.external_received.sum()
    assert after.transfer_received.sum() - before.transfer_received.sum() == 2
    assert after.transfer_issued.sum() - before.transfer_issued.sum() == 2
    assert after.reconciliation_difference.dropna().eq(0).all()


def test_transfer_database_error_rolls_back_all_steps(operational):
    from src.operations import create, approve

    pid, source, dest = operational.execute(
        """SELECT a.product_id,a.store_id,b.store_id FROM operational_stock a JOIN operational_stock b ON a.product_id=b.product_id AND a.store_id<>b.store_id JOIN products p ON p.product_id=a.product_id WHERE a.qty>=2 AND p.active=1 LIMIT 1"""
    ).fetchone()
    before = operational.execute(
        "SELECT store_id,qty FROM operational_stock WHERE product_id=? ORDER BY store_id",
        (pid,),
    ).fetchall()
    create(operational, "manager", "TRANSFER", pid, source, 2, dest)
    mid = operational.execute("SELECT MAX(id) FROM movements").fetchone()[0]
    operational.execute(
        "CREATE TRIGGER injected_failure BEFORE INSERT ON stock_ledger BEGIN SELECT RAISE(ABORT,'injected ledger failure'); END"
    )
    with pytest.raises(sqlite3.IntegrityError, match="injected"):
        approve(operational, "manager", mid)
    assert (
        operational.execute(
            "SELECT store_id,qty FROM operational_stock WHERE product_id=? ORDER BY store_id",
            (pid,),
        ).fetchall()
        == before
    )
    assert (
        operational.execute(
            "SELECT status FROM movements WHERE id=?", (mid,)
        ).fetchone()[0]
        == "pending"
    )


def test_count_up_down_and_exact_full_issue(operational):
    from src.operations import create, approve, reject

    pid = operational.execute(
        "SELECT s.product_id FROM operational_stock s JOIN products p USING(product_id) WHERE s.store_id='STR-1006' AND p.active=1 LIMIT 1"
    ).fetchone()[0]
    for kind, qty, expected in [
        ("COUNT", 50, 50),
        ("COUNT", 3, 3),
        ("OUT", 3, 0),
        ("IN", 2, 2),
    ]:
        create(operational, "staff", kind, pid, "STR-1006", qty)
        mid = operational.execute("SELECT MAX(id) FROM movements").fetchone()[0]
        approve(operational, "manager", mid)
        assert (
            operational.execute(
                "SELECT qty FROM operational_stock WHERE product_id=? AND store_id='STR-1006'",
                (pid,),
            ).fetchone()[0]
            == expected
        )
        with pytest.raises(ValueError):
            reject(operational, "manager", mid)


def test_sales_period(operational):
    date = operational.execute(
        "SELECT date(min(date)) FROM historical.sales WHERE store_id='STR-1006'"
    ).fetchone()[0]
    actual = business_totals(operational, "staff", start=date, end=date)
    expected = operational.execute(
        "SELECT SUM(revenue) FROM historical.sales WHERE store_id='STR-1006' AND date(date)=?",
        (date,),
    ).fetchone()[0]
    assert actual["revenue"] == pytest.approx(expected)
    assert business_totals(operational, "staff", start="2099-01-01")["revenue"] == 0
