import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from src.policy import recommendation, simulate
from src.pipeline import feature, forecast, metrics
from src.operations import initialize, auth, create, approve


def test_features_past_only():
    h = np.arange(1, 29).reshape(1, -1)
    f = feature(h, pd.Timestamp("2026-01-01"))
    assert f.lag1.iloc[0] == 28
    assert f.mean7.iloc[0] == 25
    assert f.lag28.iloc[0] == 1


def test_recursive_baseline():
    p = forecast(np.ones((2, 28)) * 3, pd.Timestamp("2026-01-01"), None, 30)
    assert p.shape == (2, 30)
    assert np.allclose(p, 3)


def test_metrics():
    assert metrics([2, 4], [1, 5])["WAPE"] == pytest.approx(100 / 3)


def test_policy():
    r = recommendation(10, [2] * 30, lead=7, review=7, safety=4)
    assert r["rop"] == 18 and r["order"] == 22 and r["stockout_day"] == 6


def test_simulation():
    r = simulate([10, 5], [10, 5], 3, 10, 0)
    assert r[0]["filled"] == 3 and r[0]["shortage_units"] == 7
    assert r[1]["filled"] == 5
    assert all(x["ending_stock"] >= 0 for x in r)


@pytest.fixture
def db():
    c = sqlite3.connect(":memory:")
    c.executescript(
        'CREATE TABLE products(product_id TEXT PRIMARY KEY,active INT);INSERT INTO products VALUES("P",1);CREATE TABLE stores(store_id TEXT PRIMARY KEY);INSERT INTO stores VALUES("STR-1006"),("S2");'
    )
    initialize(
        c,
        pd.DataFrame(
            [["P", "STR-1006", 10], ["P", "S2", 2]],
            columns=["product_id", "store_id", "qty_clean"],
        ),
    )
    yield c
    c.close()


def test_login(db):
    assert auth(db, "manager", "Manager123!")["role"] == "manager"
    assert auth(db, "manager", "bad") is None


def test_permissions(db):
    with pytest.raises(ValueError):
        create(db, "staff", "OUT", "P", "S2", 1)
    create(db, "staff", "OUT", "P", "STR-1006", 3)
    with pytest.raises(ValueError):
        approve(db, "staff", 1)
    approve(db, "manager", 1)
    assert (
        db.execute(
            'SELECT qty FROM operational_stock WHERE store_id="STR-1006"'
        ).fetchone()[0]
        == 7
    )
    with pytest.raises(ValueError):
        approve(db, "manager", 1)


def test_no_negative_and_transfer(db):
    create(db, "manager", "OUT", "P", "STR-1006", 11)
    with pytest.raises(ValueError):
        approve(db, "manager", 1)
    create(db, "manager", "TRANSFER", "P", "STR-1006", 4, "S2")
    approve(db, "manager", 2)
    assert db.execute("SELECT SUM(qty) FROM operational_stock").fetchone()[0] == 12


def test_data_results():
    root = Path(__file__).resolve().parents[1]
    a = pd.read_csv(root / "results/backtest.csv")
    assert a.forecast.ge(0).all()
    assert a[a.split.eq("test")].origin.min() == "2026-03-02"
    assert set(a.horizon) == {7, 14, 30}
    assert (
        a.groupby(["split", "origin", "model", "horizon"])
        .product_id.nunique()
        .eq(100)
        .all()
    )
