"""Real Streamlit script tests against a disposable operational database."""

from pathlib import Path
import shutil
import pytest
from streamlit.testing.v1 import AppTest
from src.demo_accounts import accounts

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(monkeypatch, tmp_path):
    if not (ROOT / "data/demo.db").exists():
        pytest.skip("Requires local data bundle and initialized demo database")
    shutil.copy2(ROOT / "data/demo.db", tmp_path / "demo.db")
    # Connect attaches historical facts read-only alongside the disposable demo.
    (tmp_path / "retail.db").hardlink_to(ROOT / "data/retail.db")
    monkeypatch.setenv("RETAIL_DB", str(tmp_path / "demo.db"))
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)


@pytest.mark.parametrize(
    "username,password",
    [(name, password) for name, password, *_ in accounts(lambda value: value)],
)
def test_login_and_every_allowed_page(app, username, password):
    app.run()
    assert not app.exception
    app.text_input(key="login_username").set_value(username)
    app.text_input(key="login_password").set_value(password)
    app.button(key="login_submit").click().run()
    assert not app.exception
    options = list(app.radio(key="navigation").options)
    expected = [
        "Tổng quan" if username == "manager" else "Tổng quan cửa hàng",
        "Sản phẩm và tồn kho",
        "Giao dịch kho",
    ]
    expected += (
        ["Dự báo và tối ưu tồn kho", "Quản trị"]
        if username == "manager"
        else ["Cảnh báo và đề xuất nhập hàng"]
    )
    assert options == expected
    assert len(app.metric) == 4
    for page in options:
        app.radio(key="navigation").set_value(page).run()
        assert not app.exception, (page, [e.message for e in app.exception])
        assert not app.error, (page, [e.value for e in app.error])
    app.button(key="logout").click().run()
    assert not app.exception
    assert app.text_input(key="login_username")


def test_invalid_login(app):
    app.run()
    app.text_input(key="login_username").set_value("manager")
    app.text_input(key="login_password").set_value("incorrect")
    app.button(key="login_submit").click().run()
    assert app.error and not app.exception


def test_catalog_crud_and_product_editor_selection(app):
    app.session_state["user"] = "manager"
    app.run()
    app.radio(key="navigation").set_value("Quản trị").run()
    selected = app.selectbox(key="admin_product").options[1]
    app.selectbox(key="admin_product").set_value(selected).run()
    assert app.text_input(key="product_" + selected + "_id").value == selected
    app.selectbox(key="admin_product").set_value("Thêm mới").run()
    assert app.text_input(key="product_new_id").value == ""
    app.segmented_control(key="admin_section").set_value("Danh mục").run()
    app.text_input(key="catalog_categories_new_name").set_value("Acceptance category")
    app.button(key="catalog_submit_categories").click().run()
    assert not app.exception and not app.error
    app.selectbox(key="catalog_selected_categories").set_value(
        "Acceptance category"
    ).run()
    app.button(key="catalog_delete_categories").click().run()
    assert (
        "Acceptance category"
        not in app.selectbox(key="catalog_selected_categories").options
    )


def test_new_forecast_and_inventory_results(app):
    app.session_state["user"] = "manager"
    app.run()
    app.radio(key="navigation").set_value("Dự báo và tối ưu tồn kho").run()
    app.session_state["planning_tabs"] = "Đánh giá và thực nghiệm"
    app.run()
    app.selectbox(key="forecast_version").set_value(
        "Nâng cấp sau khi đã xem Test"
    ).run()
    for span in [7, 14, 30]:
        app.selectbox(key="forecast_horizon").set_value(span).run()
        assert not app.exception and not app.error
        assert app.warning
    app.radio(key="navigation").set_value("Dự báo và tối ưu tồn kho").run()
    app.selectbox(key="experiment_version").set_value(
        "Dự báo nâng cấp direct / recursive"
    ).run()
    for fraction in [0.5, 0.75, 1.0]:
        app.selectbox(key="experiment_fraction").set_value(fraction).run()
        assert not app.exception and not app.error


def test_store_filters_empty_results_and_supplier_lead_state(app):
    import os
    import sqlite3

    app.session_state["user"] = "manager"
    app.run()
    app.selectbox(key="global_scope").set_value("STR-1006").run()
    app.radio(key="navigation").set_value("Sản phẩm và tồn kho").run()
    assert not app.exception
    table = app.dataframe[0].value
    assert table["Cửa hàng / kho"].eq("STR-1006").all()
    assert table["Mã SKU"].nunique() < 2326
    app.text_input(key="products_search").set_value("no such SKU xyz").run()
    assert app.dataframe[0].value.empty and app.info and not app.exception
    with sqlite3.connect(os.environ["RETAIL_DB"]) as con:
        names = [
            r[0]
            for r in con.execute("SELECT name FROM suppliers ORDER BY name LIMIT 2")
        ]
        con.execute("UPDATE suppliers SET lead_days=3 WHERE name=?", (names[0],))
        con.execute("UPDATE suppliers SET lead_days=14 WHERE name=?", (names[1],))
    app.radio(key="navigation").set_value("Dự báo và tối ưu tồn kho").run()
    app.session_state["planning_tabs"] = "Cảnh báo và đề xuất nhập hàng"
    app.run()
    app.session_state["history_scenario"] = True
    app.run()
    app.selectbox(key="alert_supplier").set_value(names[0]).run()
    app.slider(key=f"alert_lead_{names[0]}_3").set_value(10).run()
    app.selectbox(key="alert_supplier").set_value(names[1]).run()
    assert app.slider(key=f"alert_lead_{names[1]}_14").value == 14
    with sqlite3.connect(os.environ["RETAIL_DB"]) as con:
        con.execute("UPDATE suppliers SET lead_days=31 WHERE name=?", (names[1],))
    app.run()
    assert app.slider(key=f"alert_lead_{names[1]}_31").value == 31
    assert app.warning and not app.exception


def test_role_change_and_disabled_account_during_session(app):
    import os
    import sqlite3

    app.session_state["user"] = "manager"
    app.run()
    app.radio(key="navigation").set_value("Quản trị").run()
    with sqlite3.connect(os.environ["RETAIL_DB"]) as con:
        con.execute(
            "UPDATE users SET role='staff',store_id='STR-1006' WHERE username='manager'"
        )
    app.run()
    assert not app.exception
    assert len(app.radio(key="navigation").options) == 4
    assert "Quản trị" not in app.radio(key="navigation").options
    with sqlite3.connect(os.environ["RETAIL_DB"]) as con:
        con.execute("UPDATE users SET active=0 WHERE username='manager'")
    app.run()
    assert app.text_input(key="login_username") and not app.exception


def test_batch_and_report(app):
    import os
    import sqlite3
    from datetime import date

    with sqlite3.connect(os.environ["RETAIL_DB"]) as con:
        store = con.execute("""SELECT store_id FROM operational_stock
            JOIN products USING(product_id) WHERE active=1 GROUP BY store_id
            HAVING count(*)>=2 LIMIT 1""").fetchone()[0]
        items = con.execute(
            """SELECT product_id,qty FROM operational_stock
            JOIN products USING(product_id) WHERE active=1 AND store_id=? LIMIT 2""",
            (store,),
        ).fetchall()
    app.session_state["user"] = "manager"
    app.run()
    app.radio(key="navigation").set_value("Giao dịch kho").run()
    app.selectbox(key="move_source").set_value(store)
    app.selectbox(key="move_product").set_value(items[0][0])
    app.number_input(key="move_qty").set_value(2).run()
    app.text_area(key="extra_lines").set_value(items[1][0] + ",3")
    app.button(key="move_submit").click().run()
    assert not app.exception and not app.error
    app.session_state["movement_tabs"] = "Lịch sử và duyệt phiếu"
    app.run()
    assert not app.exception
    app.button(key="approve_submit").click().run()
    assert app.warning and not app.exception
    with sqlite3.connect(os.environ["RETAIL_DB"]) as con:
        for pid, before in items:
            assert (
                con.execute(
                    "SELECT qty FROM operational_stock WHERE store_id=? AND product_id=?",
                    (store, pid),
                ).fetchone()[0]
                == before
            )
    app.checkbox(key=f"confirm_{app.selectbox(key='approve_id').value}").check()
    app.button(key="approve_submit").click().run()
    assert not app.exception and not app.error
    with sqlite3.connect(os.environ["RETAIL_DB"]) as con:
        for (pid, before), qty in zip(items, [2, 3]):
            assert (
                con.execute(
                    "SELECT qty FROM operational_stock WHERE store_id=? AND product_id=?",
                    (store, pid),
                ).fetchone()[0]
                == before + qty
            )
    app.session_state["movement_tabs"] = "Báo cáo nhập – xuất – tồn"
    app.run()
    app.date_input(key="ledger_start").set_value(date(2020, 1, 1)).run()
    assert not app.error and not app.exception


def test_smart_dashboard_request(app):
    import os
    import sqlite3
    from src.operations import set_limits

    with sqlite3.connect(os.environ["RETAIL_DB"]) as c:
        pid = c.execute(
            """SELECT product_id FROM operational_stock JOIN products USING(product_id)
            WHERE store_id='STR-1006' AND active=1 AND product_id NOT IN
            (SELECT product_id FROM movements WHERE status='pending') LIMIT 1"""
        ).fetchone()[0]
        c.execute(
            "UPDATE operational_stock SET qty=10 WHERE product_id=? AND store_id='STR-1006'",
            (pid,),
        )
        c.commit()
        set_limits(c, "manager", pid, "STR-1006", 10, 60)
    app.session_state["user"] = "staff"
    app.run()
    assert not app.exception
    app.session_state["home_details"] = True
    app.run()
    app.selectbox(key="home_sku").set_value(pid).run()
    tag = "home_STR-1006_" + pid
    app.button(key=tag + "_request").click().run()
    assert not app.exception and not app.error
    assert app.radio(key="navigation").value == "Giao dịch kho"
    assert app.selectbox(key="move_product").value == pid
    assert app.selectbox(key="move_source").value == "STR-1006"
    assert app.number_input(key="move_qty").value == 50
    assert "60" in app.text_input(key="move_note").value
    with sqlite3.connect(os.environ["RETAIL_DB"]) as c:
        assert not c.execute(
            "SELECT id FROM movements WHERE product_id=? AND status='pending'", (pid,)
        ).fetchall()
    app.button(key="move_submit").click().run()
    assert not app.exception and not app.error
    app.radio(key="navigation").set_value("Tổng quan cửa hàng").run()
    assert not any(w.key == tag + "_request" for w in app.button)
    with sqlite3.connect(os.environ["RETAIL_DB"]) as c:
        assert (
            c.execute(
                """SELECT qty FROM movements WHERE kind='IN' AND status='pending'
            AND product_id=? AND store_id='STR-1006'""",
                (pid,),
            ).fetchall()
            == [(50,)]
        )
        assert (
            c.execute(
                "SELECT qty FROM operational_stock WHERE product_id=? AND store_id='STR-1006'",
                (pid,),
            ).fetchone()[0]
            == 10
        )


def test_auto_forecast_choice(app):
    app.session_state["user"] = "manager"
    app.run()
    app.radio(key="navigation").set_value("Dự báo và tối ưu tồn kho").run()
    assert not app.exception
    sku = app.selectbox(key="forecast_product")
    assert app.selectbox(key="forecast_horizon").value == 7
    assert sku.value == sku.options[0].split(" · ")[0]
    other = sku.options[-1].split(" · ")[0]
    sku.set_value(other).run()
    app.selectbox(key="forecast_horizon").set_value(14).run()
    assert not app.exception and app.selectbox(key="forecast_product").value == other
    app.run()
    assert app.selectbox(key="forecast_product").value == other


def test_dashboard_dates_and_link(app):
    import os
    import sqlite3
    from datetime import date, timedelta

    app.session_state["user"] = "staff"
    app.run()
    with sqlite3.connect(
        os.path.join(os.path.dirname(os.environ["RETAIL_DB"]), "retail.db")
    ) as con:
        lo, hi = con.execute(
            "SELECT date(min(date)), date(max(date)) FROM sales"
        ).fetchone()
        first, last = date.fromisoformat(lo), date.fromisoformat(hi)
    assert app.selectbox(key="sales_period").value == "90 ngày gần nhất"
    expected = max(first, last - timedelta(days=89))
    assert any(
        f"{expected:%d/%m/%Y} – {last:%d/%m/%Y}" in item.value for item in app.caption
    )
    app.selectbox(key="sales_period").set_value("Toàn bộ dữ liệu").run()
    assert not app.exception
    assert any(
        f"{first:%d/%m/%Y} – {last:%d/%m/%Y}" in item.value for item in app.caption
    )
    app.selectbox(key="sales_period").set_value("Tùy chỉnh thời gian").run()
    assert not app.exception
    assert app.date_input(key="sales_start").value == first
    assert app.date_input(key="sales_end").value == last
    app.date_input(key="sales_start").set_value(expected).run()
    assert not app.exception
    app.button(key="goto_Hết hàng").click().run()
    assert (
        not app.exception
        and app.selectbox(key="products_stock_state").value == "Hết hàng"
    )
    assert app.dataframe[0].value["Số lượng tồn"].eq(0).all()


def test_sales_period_filter_without_demo_database():
    from datetime import date

    page = AppTest.from_string("""
from datetime import date
import streamlit as st
from src.ui_inventory import sales_period_filter
start, end = sales_period_filter(date(2024, 1, 1), date(2026, 4, 24))
st.write(f"{start} / {end}")
""")
    page.run()
    assert not page.exception
    assert page.markdown[-1].value == "2026-01-25 / 2026-04-24"
    for option, expected in [
        ("7 ngày gần nhất", "2026-04-18"),
        ("30 ngày gần nhất", "2026-03-26"),
        ("180 ngày gần nhất (khoảng 6 tháng)", "2025-10-27"),
        ("365 ngày gần nhất (khoảng 12 tháng)", "2025-04-25"),
        ("Toàn bộ dữ liệu", "2024-01-01"),
    ]:
        page.selectbox(key="sales_period").set_value(option).run()
        assert not page.exception
        assert page.markdown[-1].value == f"{expected} / 2026-04-24"
    page.selectbox(key="sales_period").set_value("Tùy chỉnh thời gian").run()
    assert page.date_input(key="sales_start").value == date(2024, 1, 1)
    page.date_input(key="sales_start").set_value(date(2026, 2, 1)).run()
    page.date_input(key="sales_end").set_value(date(2026, 3, 1)).run()
    assert not page.exception
    assert page.markdown[-1].value == "2026-02-01 / 2026-03-01"
    page.run()
    assert page.markdown[-1].value == "2026-02-01 / 2026-03-01"
    page.selectbox(key="sales_period").set_value("90 ngày gần nhất").run()
    assert not page.exception
    assert page.markdown[-1].value == "2026-01-25 / 2026-04-24"


def test_shortcuts_read_without_writing(app):
    import os
    import sqlite3

    def documents():
        with sqlite3.connect(os.environ["RETAIL_DB"]) as con:
            return con.execute("SELECT count(*) FROM movements").fetchone()[0]

    before = documents()
    app.session_state["user"] = "manager"
    app.run()
    app.button(key="home_auto").click().run()
    assert not app.exception and app.button(key="auto_document_run")
    app.button(key="auto_document_pending").click().run()
    assert app.selectbox(key="move_status_filter").value == "pending"
    app.radio(key="navigation").set_value("Dự báo và tối ưu tồn kho").run()
    assert len(app.get("plotly_chart")) == 1
    assert not app.dataframe
    app.session_state["forecast_compare"] = True
    app.run()
    assert len(app.dataframe) == 1
    app.button(key="forecast_to_alerts").click().run()
    assert not app.exception and app.button(key="auto_document_run")
    assert documents() == before


def test_scope_follows_selected_store_and_resets_draft(app):
    app.session_state["user"] = "manager"
    app.run()
    app.radio(key="navigation").set_value("Giao dịch kho").run()
    stores = app.selectbox(key="global_scope").options
    for store in [stores[-1], stores[1]]:
        app.text_area(key="extra_lines").set_value("OTHER,10")
        app.text_input(key="move_note").set_value("ghi chú kho cũ")
        app.selectbox(key="global_scope").set_value(store).run()
        assert not app.exception
        assert app.selectbox(key="move_source").value == store
        assert not app.text_area(key="extra_lines").value
        assert not app.text_input(key="move_note").value


def test_table_returns_to_first_page_after_filter():
    view = AppTest.from_string("""
import streamlit as st
import pandas as pd
from src.ui_common import paged_table
store = st.selectbox("Kho", ["A","B"])
paged_table(pd.DataFrame({"qty": range(205)}), "Tồn kho", "demo", scope=store)
""").run()
    assert len(view.dataframe[0].value) == 100
    view.number_input(key="page_demo").set_value(3).run()
    assert len(view.dataframe[0].value) == 5
    view.selectbox[0].set_value("B").run()
    assert view.number_input(key="page_demo").value == 1
    assert list(view.dataframe[0].value.iloc[:, 0]) == list(range(100))


def test_compact_list_keeps_search_and_full_description(app):
    import os
    import sqlite3

    original = "PROD-111111 SEG-222222 Giày mẫu giao diện"
    with sqlite3.connect(os.environ["RETAIL_DB"]) as con:
        sku = con.execute(
            "SELECT product_id FROM products ORDER BY product_id LIMIT 1"
        ).fetchone()[0]
        con.execute(
            "UPDATE products SET description=? WHERE product_id=?", (original, sku)
        )
    app.session_state["user"] = "manager"
    app.run()
    app.radio(key="navigation").set_value("Sản phẩm và tồn kho").run()
    app.text_input(key="products_search").set_value(original).run()
    assert not app.exception
    compact = app.dataframe[0].value
    assert set(compact["Mã SKU"]) == {sku}
    assert set(compact["Mô tả"]) == {"Giày mẫu giao diện"}
    app.toggle(key="products_full_columns").set_value(True).run()
    assert set(app.dataframe[0].value["Mô tả"]) == {original}
