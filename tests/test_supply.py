import sqlite3
import pandas as pd
import pytest
from src.operations import initialize, create, approve
from src.replenishment import configure, process, reject, setup


@pytest.fixture
def db():
    c = sqlite3.connect(':memory:')
    c.executescript("""
    CREATE TABLE products(product_id TEXT,active INTEGER,description TEXT,supplier TEXT);
    INSERT INTO products VALUES('P',1,'Giày','Kho A');
    CREATE TABLE stores(store_id TEXT);
    INSERT INTO stores VALUES('STR-1006'),('B');
    """)
    initialize(c,pd.DataFrame([('P','STR-1006',10),('P','B',0)],
                              columns=['product_id','store_id','qty_clean']))
    c.commit()
    setup(c)
    yield c
    c.close()


def rule(c,low=10):
    configure(c,'manager','STR-1006','P',low,20,3,True)


def drafts(c):
    return c.execute("SELECT qty FROM supply_orders WHERE status='draft'").fetchall()


def stock(c):
    return c.execute("SELECT qty FROM operational_stock WHERE store_id='STR-1006'").fetchone()[0]


def test_depletion(db):
    rule(db,0)
    create(db,'staff','OUT','P','STR-1006',10)
    assert not drafts(db)
    approve(db,'manager',1)
    assert drafts(db)==[(20,)] and stock(db)==0
    rule(db,0)
    assert drafts(db)==[(20,)]


def test_partial(db):
    rule(db)
    process(db,'manager',1,'order',supplier='A')
    assert stock(db)==10
    process(db,'manager',1,'receive',4)
    assert stock(db)==14 and not drafts(db)
    with pytest.raises(ValueError):
        process(db,'manager',1,'receive',7)
    with pytest.raises(ValueError):
        process(db,'manager',1,'receive',4,expected=(10,0,'ordered'))
    process(db,'manager',1,'receive',6)
    with pytest.raises(ValueError):
        process(db,'manager',1,'receive',6)
    assert stock(db)==20
    assert db.execute('SELECT before_qty,after_qty FROM movements ORDER BY id').fetchall()==[(10,14),(14,20)]


def test_cancel(db):
    rule(db)
    process(db,'manager',1,'order',supplier='A')
    process(db,'manager',1,'cancel')
    assert drafts(db)==[(10,)] and stock(db)==10


def test_pending(db):
    rule(db)
    create(db,'staff','IN','P','STR-1006',5)
    assert not drafts(db)
    reject(db,'manager',1)
    assert drafts(db)==[(10,)]


def test_transfer(db):
    configure(db,'manager','B','P',0,10,3,True)
    rule(db,5)
    create(db,'manager','TRANSFER','P','STR-1006',5,'B')
    assert not drafts(db)
    approve(db,'manager',1)
    assert drafts(db)==[(15,)]


def test_staff(db):
    with pytest.raises(ValueError):
        configure(db,'staff','B','P',0,10,3,True)
    rule(db)
    with pytest.raises(ValueError):
        process(db,'staff',1,'order',supplier='A')


def test_disabled(db):
    rule(db)
    configure(db,'manager','STR-1006','P',10,20,3,False)
    assert not drafts(db)
