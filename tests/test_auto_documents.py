import sqlite3

import pytest

from src.auto_documents import create_forecast_documents
from src.operations import approve


@pytest.fixture
def warehouse():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE users(username TEXT,role TEXT,store_id TEXT,active INTEGER);
        INSERT INTO users VALUES('lead','manager',NULL,1),('clerk','staff','A',1);
        CREATE TABLE stores(store_id TEXT PRIMARY KEY);
        INSERT INTO stores VALUES('A'),('B');
        CREATE TABLE suppliers(name TEXT,lead_days INTEGER,active INTEGER);
        INSERT INTO suppliers VALUES('Vendor',7,1);
        CREATE TABLE products(product_id TEXT PRIMARY KEY,description TEXT,supplier TEXT,active INTEGER);
        INSERT INTO products VALUES('P','Product P','Vendor',1),('Q','Product Q','Vendor',1),
            ('X','Unknown','Vendor',1),('Z','Inactive','Vendor',0),('N','No history','Vendor',1);
        CREATE TABLE store_products(product_id TEXT,store_id TEXT);
        INSERT INTO store_products VALUES('P','A'),('P','B'),('Q','A'),('X','A'),('Z','A'),('N','A');
        CREATE TABLE operational_stock(product_id TEXT,store_id TEXT,qty INTEGER,
            PRIMARY KEY(product_id,store_id));
        INSERT INTO operational_stock VALUES('P','A',2),('P','B',100),('Q','A',0),('Z','A',0),('N','A',0);
        CREATE TABLE stock_limits(product_id TEXT,store_id TEXT,minimum INTEGER,target INTEGER,
            PRIMARY KEY(product_id,store_id));
        INSERT INTO stock_limits VALUES('P','A',5,20),('P','B',10,40);
        CREATE TABLE movements(id INTEGER PRIMARY KEY,kind TEXT,product_id TEXT,
            store_id TEXT,destination TEXT,qty INTEGER,status TEXT DEFAULT 'pending',
            created_by TEXT,note TEXT,approved_by TEXT,approved_at TEXT,before_qty INTEGER,after_qty INTEGER);
        ATTACH ':memory:' AS historical;
        CREATE TABLE historical.sales(product_id TEXT,store_id TEXT,date TEXT,gross_sales REAL);
        INSERT INTO historical.sales VALUES
          ('P','A','2026-03-28',28),('P','A','2026-04-24',28),
          ('Q','A','2026-03-28',28),('Q','A','2026-04-24',28),
          ('X','A','2026-03-28',28),('X','A','2026-04-24',28),
          ('Z','A','2026-03-28',28),('Z','A','2026-04-24',28);
    """)
    yield con
    con.close()


def test_batch_prefer_transfer_and_keep_stock_until_approval(warehouse):
    result = create_forecast_documents(warehouse, 'lead', 'A')
    assert result == dict(documents=2, imports=1, transfers=1, units=53)
    rows = warehouse.execute(
        "SELECT id,kind,product_id,store_id,destination,qty,status,note FROM movements ORDER BY id"
    ).fetchall()
    transfer = next(r for r in rows if r[1] == 'TRANSFER')
    receipt = next(r for r in rows if r[1] == 'IN')
    assert transfer[2:7] == ('P','B','A',18,'pending')
    assert receipt[2:7] == ('Q','A',None,35,'pending')
    assert all('MA28' in r[-1] for r in rows)
    assert warehouse.execute("SELECT qty FROM operational_stock WHERE product_id='P' AND store_id='A'").fetchone()[0] == 2
    assert warehouse.execute("SELECT count(*) FROM stock_limits").fetchone()[0] == 2
    assert create_forecast_documents(warehouse, 'lead', 'A')['documents'] == 0
    approve(warehouse, 'lead', transfer[0])
    approve(warehouse, 'lead', receipt[0])
    assert warehouse.execute("SELECT qty FROM operational_stock WHERE product_id='P' ORDER BY store_id").fetchall() == [(20,), (82,)]
    assert warehouse.execute("SELECT qty FROM operational_stock WHERE product_id='Q'").fetchone()[0] == 35
    assert create_forecast_documents(warehouse, 'lead', 'A')['documents'] == 0


def test_staff_can_only_request_own_warehouse(warehouse):
    with pytest.raises(ValueError):
        create_forecast_documents(warehouse, 'clerk', 'B')
    result = create_forecast_documents(warehouse, 'clerk', 'A')
    assert result['documents'] == 1 and result['imports'] == 2 and result['transfers'] == 0
    assert warehouse.execute("SELECT DISTINCT kind,store_id FROM movements").fetchall() == [('IN','A')]
    assert warehouse.execute("SELECT count(DISTINCT document_id) FROM movement_groups").fetchone()[0] == 1
    with pytest.raises(ValueError):
        approve(warehouse, 'clerk', 1)


def test_donor_not_sufficient_after_reservation(warehouse):
    with warehouse:
        warehouse.execute("""INSERT INTO movements(kind,product_id,store_id,qty,status)
                           VALUES('OUT','P','B',50,'pending')""")
    result = create_forecast_documents(warehouse, 'lead', 'A')
    assert result['transfers'] == 0 and result['imports'] == 2


def test_insufficient_history_and_lead_are_skipped(warehouse):
    with warehouse:
        warehouse.execute("DELETE FROM historical.sales WHERE date='2026-03-28'")
    assert create_forecast_documents(warehouse, 'lead', 'A')['documents'] == 0
    with warehouse:
        warehouse.execute("INSERT INTO historical.sales VALUES('Q','A','2026-03-28',28)")
        warehouse.execute("UPDATE suppliers SET lead_days=24")
    assert create_forecast_documents(warehouse, 'lead', 'A')['documents'] == 0


def test_transfer_rechecks_donor_at_approval(warehouse):
    create_forecast_documents(warehouse, 'lead', 'A')
    mid = warehouse.execute("SELECT id FROM movements WHERE kind='TRANSFER'").fetchone()[0]
    with warehouse:
        warehouse.execute("UPDATE operational_stock SET qty=50 WHERE store_id='B' AND product_id='P'")
    with pytest.raises(ValueError):
        approve(warehouse, 'lead', mid)
    assert warehouse.execute("SELECT status FROM movements WHERE id=?", (mid,)).fetchone()[0] == 'pending'


def test_auto_document_panel_runs_only_on_button():
    from streamlit.testing.v1 import AppTest

    page = AppTest.from_string("""
from types import SimpleNamespace
from unittest.mock import patch
import streamlit as st
from src.ui_replenishment import automatic_documents
def create(*args):
    st.session_state.runs = st.session_state.get('runs', 0) + 1
    return dict(documents=1, imports=2, transfers=0, units=12)
if 'notice' in st.session_state:
    st.success(st.session_state.pop('notice'))
with patch('src.auto_documents.create_forecast_documents', side_effect=create):
    automatic_documents(SimpleNamespace(store='A', user='lead', con=None, manager=True))
""", default_timeout=15).run()
    assert not page.exception
    assert "runs" not in page.session_state
    page.button(key="auto_document_run").click().run()
    assert not page.exception
    assert page.session_state["runs"] == 1
    assert "Tồn kho chưa thay đổi" in page.success[0].value
    page.run()
    assert page.session_state["runs"] == 1


def test_dashboard_summary_separates_stock_from_alerts(warehouse):
    from src.reporting import overview_stock

    summary, alerts = overview_stock(warehouse, "clerk")
    assert summary == {"skus": 5, "stores": 1, "units": 2, "unknown": 1}
    assert set(alerts.product_id) == {"P", "Q", "N", "X"}
    assert set(alerts.loc[alerts.status.eq("Hết hàng"), "product_id"]) == {"Q", "N"}
    with pytest.raises(ValueError):
        overview_stock(warehouse, "clerk", "B")
    current, _ = overview_stock(warehouse, "lead")
    assert current["units"] == 102 and current["stores"] == 2
    create_forecast_documents(warehouse, "lead", "A")
    after, alerts = overview_stock(warehouse, "clerk")
    assert after == summary
    assert alerts.pending_qty.sum() == 53


def test_apply_limits_classifies_known_stock_without_overwriting(warehouse):
    from src.reporting import live_stock
    with warehouse:
        warehouse.execute("UPDATE operational_stock SET qty=1 WHERE product_id='Q'")
        for pid, qty in [('R', 60), ('S', 10)]:
            warehouse.execute("INSERT INTO products VALUES(?,?, 'Vendor',1)", (pid,pid))
            warehouse.execute("INSERT INTO store_products VALUES(?,'A')", (pid,))
            warehouse.execute("INSERT INTO operational_stock VALUES(?,'A',?)", (pid,qty))
            warehouse.executemany("INSERT INTO historical.sales VALUES(?,'A',?,28)",
                                  [(pid,'2026-03-28'),(pid,'2026-04-24')])
    result = create_forecast_documents(warehouse,'lead','A',apply_limits=True)
    assert result['limits'] == 3
    rows = live_stock(warehouse,'lead','A').set_index('product_id')
    assert rows.loc['Q','status'] == 'Sắp hết hàng'
    assert rows.loc['S','status'] == 'Sắp hết hàng'
    assert rows.loc['R','status'] == 'Tồn dư'
    assert rows.loc['P','minimum'] == 5
    assert rows.loc['Q','stock'] == 1
    assert warehouse.execute("SELECT product_id FROM stock_limits WHERE product_id IN ('X','N','Z')").fetchall() == []
    again = create_forecast_documents(warehouse,'lead','A',apply_limits=True)
    assert again['limits'] == 0 and again['documents'] == 0


def test_simulation_updates_only_new_and_known_stock(warehouse):
    with pytest.raises(ValueError):
        create_forecast_documents(warehouse,'clerk','A',simulate_receipt=True)
    result = create_forecast_documents(warehouse,'lead','A',simulate_receipt=True,apply_limits=True)
    assert result == dict(documents=2,imports=1,transfers=1,units=53,limits=1)
    assert warehouse.execute("SELECT qty FROM operational_stock WHERE product_id='P' ORDER BY store_id").fetchall() == [(20,),(82,)]
    assert warehouse.execute("SELECT qty FROM operational_stock WHERE product_id='Q'").fetchone() == (35,)
    assert warehouse.execute("SELECT qty FROM operational_stock WHERE product_id='X'").fetchone() is None
    assert warehouse.execute("SELECT count(*) FROM movements WHERE status='approved' AND note LIKE '%MÔ PHỎNG%'").fetchone() == (2,)
    assert create_forecast_documents(warehouse,'lead','A',simulate_receipt=True)['documents'] == 0


def test_simulation_preserves_old_pending(warehouse):
    with warehouse:
        warehouse.execute("INSERT INTO movements(kind,product_id,store_id,qty,status) VALUES('IN','Q','A',3,'pending')")
    result = create_forecast_documents(warehouse,'lead','A',simulate_receipt=True)
    assert result['documents'] == 1
    assert warehouse.execute("SELECT status FROM movements WHERE product_id='Q'").fetchone() == ('pending',)
    assert warehouse.execute("SELECT qty FROM operational_stock WHERE product_id='Q'").fetchone() == (0,)


def test_bulk_receipt_confirmation_and_atomic_approval(warehouse):
    from src.operations import approve_receipts
    create_forecast_documents(warehouse,'lead','A')
    ids = [r[0] for r in warehouse.execute("SELECT id FROM movements ORDER BY kind DESC")]
    with pytest.raises(ValueError):
        approve_receipts(warehouse,'lead',ids)
    with pytest.raises(ValueError):
        approve_receipts(warehouse,'clerk',ids,confirmed=True)
    with pytest.raises(ValueError):
        approve_receipts(warehouse,'lead',ids,store='B',confirmed=True)
    assert warehouse.execute("SELECT DISTINCT status FROM movements").fetchall() == [('pending',)]
    assert warehouse.execute("SELECT qty FROM operational_stock WHERE product_id='P' AND store_id='A'").fetchone() == (2,)
    assert approve_receipts(warehouse,'lead',ids,store='A',confirmed=True) == dict(documents=2,lines=2,units=53)
    with pytest.raises(ValueError):
        approve_receipts(warehouse,'lead',ids,confirmed=True)
    assert warehouse.execute("SELECT qty FROM operational_stock WHERE product_id='P' AND store_id='A'").fetchone() == (20,)
