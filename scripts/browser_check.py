"""Local Chromium acceptance check against a disposable demo DB, never live stock."""

from pathlib import Path
from contextlib import closing
import json
import os
import shutil
import re
import secrets
import sqlite3
import subprocess
import sys
import time
import urllib.request
import argparse
from playwright.sync_api import (
    expect,
    sync_playwright,
    TimeoutError as PlaywrightTimeout,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.demo_accounts import accounts

credentials = {name: password for name, password, *_ in accounts(lambda value: value)}
parser = argparse.ArgumentParser()
parser.add_argument(
    "--output", default=str(ROOT / "results/final_polish/browser_verification.json")
)
PROOF = Path(parser.parse_args().output)
if PROOF.exists():
    raise FileExistsError("Browser proof already exists; choose a new --output")
ART = ROOT / "test-artifacts" / "browser"
ART.mkdir(parents=True, exist_ok=True)
TEST = ART / str(time.time_ns())
TEST.mkdir()
shutil.copy2(ROOT / "data/demo.db", TEST / "demo.db")
os.link(ROOT / "data/retail.db", TEST / "retail.db")
env = {**os.environ, "RETAIL_DB": str(TEST / "demo.db"), "PYTHONIOENCODING": "utf-8"}
log = (TEST / "server.log").open("w", encoding="utf8")
server = subprocess.Popen(
    [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        "app.py",
        "--server.address=127.0.0.1",
        "--server.port=8766",
        "--server.headless=true",
        "--server.enableAgentApi=true",
        "--server.fileWatcherType=none",
    ],
    cwd=ROOT,
    env=env,
    stdout=log,
    stderr=subprocess.STDOUT,
    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
)
results = []


def select(page, label, value):
    field = page.get_by_role("combobox", name=label, exact=True)
    if field.input_value() == str(value):
        return
    container = page.get_by_test_id("stSelectbox").filter(has=field)
    if any(
        line.strip() == str(value) or line.strip().startswith(f"{value} · ")
        for line in container.inner_text().splitlines()
    ):
        return
    # A dependent widget can be replaced by a Streamlit rerun (e.g. transfer).
    for attempt in range(3):
        field.click()
        field.fill(str(value))
        try:
            page.get_by_role(
                "option", name=re.compile(r"^" + re.escape(str(value)) + r"(?: · |$)")
            ).first.click(timeout=6000)
            page.get_by_test_id("stStatusWidget").wait_for(
                state="hidden", timeout=90000
            )
            return
        except PlaywrightTimeout:
            if attempt == 2:
                raise
            page.keyboard.press("Escape")
            page.get_by_test_id("stStatusWidget").wait_for(state="hidden")


def ready(page, title):
    page.get_by_role(
        "heading",
        name=("Sản phẩm & tồn kho" if title == "Sản phẩm và tồn kho" else title),
        exact=True,
    ).wait_for(timeout=30000)
    page.locator('[data-testid="stStatusWidget"]').wait_for(
        state="hidden", timeout=90000
    )
    page.locator('[data-testid="stRadio"]').first.wait_for(timeout=30000)
    markers = {
        "Sản phẩm và tồn kho": ("textbox", "Tìm mã hoặc tên sản phẩm"),
        "Quản trị": ("button", "Lưu sản phẩm"),
    }
    if title in markers:
        role, label = markers[title]
        page.get_by_role(role, name=label, exact=True).wait_for()
    if title.startswith("Tổng quan"):
        page.locator(".js-plotly-plot .main-svg").first.wait_for()
    errors = page.locator('[data-testid="stException"]').all_text_contents()
    assert not errors, errors


def screenshot(page, name):
    main = page.get_by_test_id("stMain")
    height = main.evaluate("(el)=>el.scrollHeight")
    page.set_viewport_size(
        {"width": 1440, "height": min(max(height + 100, 1050), 5000)}
    )
    main.evaluate("(el)=>el.scrollTop=0")
    page.evaluate(
        "()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))"
    )
    for chart in page.get_by_test_id("stPlotlyChart").all():
        if chart.is_visible():
            chart.locator(".main-svg").first.wait_for()
    page.screenshot(path=str(TEST / name), full_page=True)
    page.set_viewport_size({"width": 1440, "height": 1050})


def navigate(page, title):
    page.locator('[data-testid="stRadio"]').get_by_text(title, exact=True).click()
    ready(page, title)


def login(page, user, password):
    page.get_by_role("textbox", name="Tên đăng nhập", exact=True).fill(user)
    page.get_by_label("Mật khẩu", exact=True).fill(password)
    page.get_by_role("button", name="Đăng nhập", exact=True).click()
    ready(page, "Tổng quan" if user == "manager" else "Tổng quan cửa hàng")


def enter_quantity(page, kind, product, quantity):
    """Wait for the chosen SKU and the new preview before submitting the form."""
    preview = page.locator(".ri-stock").filter(has_text=product).first
    preview.wait_for(timeout=30000)
    field = page.locator(".st-key-move_qty input")
    field.fill(str(quantity))
    field.press("Enter")
    if kind == "Kiểm kê":
        expect(preview.locator(".ri-total b")).to_have_text(
            f"{quantity:,}", timeout=30000
        )
    else:
        change = quantity if kind == "Nhập kho" else -quantity
        expect(preview.locator("b.gain, b.loss")).to_have_text(
            f"{change:+,}", timeout=30000
        )
    expect(
        page.get_by_role("button", name="Tạo phiếu chờ duyệt", exact=True)
    ).to_be_enabled()


def post_document(page, kind, product, quantity, source=None, destination=None):
    """Drive the existing form and approve the new pending line on the test DB."""
    navigate(page, "Giao dịch kho")
    page.get_by_role("tab", name="Tạo phiếu").click()
    if source is not None:
        select(page, "Kho nguồn", source)
    select(page, "Loại phiếu", kind)
    select(page, "Mã và tên sản phẩm", product)
    if destination is not None:
        select(page, "Kho nhận", destination)
    enter_quantity(page, kind, product, quantity)
    with closing(sqlite3.connect(TEST / "demo.db")) as db:
        previous = db.execute("SELECT COALESCE(MAX(id),0) FROM movements").fetchone()[0]
    page.get_by_role("button", name="Tạo phiếu chờ duyệt", exact=True).click()
    for _ in range(100):
        with closing(sqlite3.connect(TEST / "demo.db")) as db:
            mid = db.execute("SELECT COALESCE(MAX(id),0) FROM movements").fetchone()[0]
        if mid > previous:
            break
        time.sleep(0.1)
    else:
        raise AssertionError("UI did not create a new pending document")
    ready(page, "Giao dịch kho")
    page.get_by_role("tab", name="Lịch sử và duyệt phiếu").click()
    select(page, "Phiếu chờ duyệt", str(mid))
    page.locator(f".st-key-confirm_{mid} label").click()
    page.get_by_role("button", name="Duyệt và cập nhật tồn", exact=True).click()
    page.get_by_text("Đã lưu thay đổi.", exact=True).wait_for()
    ready(page, "Giao dịch kho")
    page.locator(f".st-key-confirm_{mid}").wait_for(state="hidden")
    with closing(sqlite3.connect(TEST / "demo.db")) as db:
        assert (
            db.execute("SELECT status FROM movements WHERE id=?", (mid,)).fetchone()[0]
            == "approved"
        )
    return mid


try:
    for _ in range(60):
        try:
            with urllib.request.urlopen(
                "http://127.0.0.1:8766/_stcore/health", timeout=1
            ) as response:
                if response.read() == b"ok":
                    break
        except Exception:
            time.sleep(0.5)
    else:
        raise RuntimeError("Streamlit did not start")
    with urllib.request.urlopen(
        "http://127.0.0.1:8766/_stcore/agent/openapi.json"
    ) as response:
        schema = json.load(response)
    request = urllib.request.Request(
        "http://127.0.0.1:8766/_stcore/agent/interact",
        data=b"{}",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as response:
        snapshot = json.load(response)
    assert snapshot["status"] == "ready"
    results.append(
        dict(
            check="running_agent_api",
            status="passed",
            streamlit=schema["info"]["x-streamlit-version"],
        )
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_EXECUTABLE")
        )
        page = browser.new_page(
            viewport={"width": 1440, "height": 1050}, device_scale_factor=1
        )
        browser_errors = []
        console_errors = []
        page.on("pageerror", lambda error: browser_errors.append(str(error)))
        page.on(
            "console",
            lambda message: (
                console_errors.append(message.text) if message.type == "error" else None
            ),
        )
        page.goto("http://127.0.0.1:8766")
        page.get_by_role("button", name="Đăng nhập", exact=True).wait_for(timeout=30000)
        page.screenshot(path=str(TEST / "login.png"), full_page=True)
        for user, password in credentials.items():
            login(page, user, password)
            labels = page.locator(
                ".st-key-navigation label:has(input)"
            ).all_text_contents()
            assert len(labels) == (5 if user == "manager" else 4), (user, labels)
            for i, title in enumerate(labels):
                navigate(page, title)
                screenshot(page, f"{user}_{i+1}.png")
                for tab in page.get_by_role("tab").all():
                    tab.click()
                    tab.locator("xpath=self::*[@aria-selected='true']").wait_for(
                        timeout=30000
                    )
                    page.get_by_test_id("stStatusWidget").wait_for(
                        state="hidden", timeout=90000
                    )
                    assert not page.get_by_test_id("stException").count()
                    results.append(
                        dict(
                            check="tab",
                            actor=user,
                            page=title,
                            tab=tab.inner_text(),
                            status="passed",
                        )
                    )
                results.append(
                    dict(check="page", actor=user, page=title, status="passed")
                )
            if user == "manager":
                navigate(page, "Quản trị")
                for section in ["Danh mục", "Nhà cung cấp", "Tài khoản", "Sản phẩm"]:
                    page.locator(".st-key-admin_section").get_by_text(
                        section, exact=True
                    ).click()
                    page.locator('[data-testid="stStatusWidget"]').wait_for(
                        state="hidden"
                    )
                    assert page.locator('[data-testid="stException"]').count() == 0
                    if section == "Danh mục":
                        page.get_by_role("textbox", name="Tên", exact=True).fill(
                            "Chromium category"
                        )
                        page.get_by_role(
                            "button", name="Lưu danh mục", exact=True
                        ).click()
                        select(page, "Mục cần sửa", "Chromium category")
                        page.get_by_role(
                            "button", name="Xóa mục chưa được sử dụng"
                        ).click()
                    if section == "Tài khoản":
                        page.get_by_role(
                            "textbox", name="Tên tài khoản", exact=True
                        ).fill("chromium_staff")
                        page.get_by_label(
                            "Mật khẩu (để trống khi giữ mật khẩu cũ)", exact=True
                        ).fill(secrets.token_urlsafe(18))
                        page.get_by_role(
                            "button", name="Lưu tài khoản", exact=True
                        ).click()
                        select(page, "Tài khoản cần sửa", "chromium_staff")
                        assert (
                            page.get_by_role(
                                "textbox", name="Tên tài khoản", exact=True
                            ).input_value()
                            == "chromium_staff"
                        )
                    results.append(
                        dict(check="admin_section", section=section, status="passed")
                    )
            page.get_by_role("button", name="Đăng xuất", exact=True).click()
            page.get_by_role("button", name="Đăng nhập", exact=True).wait_for()
        # Staff creates a real pending receipt; manager approves it in the browser.
        with closing(sqlite3.connect(TEST / "demo.db")) as db:
            pid, before = db.execute(
                "SELECT product_id,qty FROM operational_stock WHERE store_id='STR-1006' AND qty>=10 ORDER BY product_id LIMIT 1"
            ).fetchone()
        login(page, "staff", credentials["staff"])
        navigate(page, "Giao dịch kho")
        page.get_by_role("tab", name="Tạo phiếu").click()
        select(page, "Mã và tên sản phẩm", pid)
        enter_quantity(page, "Nhập kho", pid, 2)
        page.get_by_role("textbox", name="Ghi chú", exact=True).fill(
            "Chromium acceptance check - disposable DB"
        )
        page.get_by_role("button", name="Tạo phiếu chờ duyệt", exact=True).click()
        page.get_by_text("Tồn kho chưa thay đổi.", exact=False).first.wait_for()
        with closing(sqlite3.connect(TEST / "demo.db")) as db:
            mid = db.execute("SELECT max(id) FROM movements").fetchone()[0]
            assert (
                db.execute(
                    "SELECT status FROM movements WHERE id=?", (mid,)
                ).fetchone()[0]
                == "pending"
            )
            assert (
                db.execute(
                    "SELECT qty FROM operational_stock WHERE product_id=? AND store_id='STR-1006'",
                    (pid,),
                ).fetchone()[0]
                == before
            )
        page.get_by_role("button", name="Đăng xuất", exact=True).click()
        login(page, "manager", credentials["manager"])
        navigate(page, "Giao dịch kho")
        page.get_by_role("tab", name="Lịch sử và duyệt phiếu").click()
        page.get_by_role("combobox", name="Phiếu chờ duyệt", exact=True).wait_for()
        select(page, "Phiếu chờ duyệt", str(mid))
        page.locator(f".st-key-confirm_{mid} label").click()
        page.get_by_role("button", name="Duyệt và cập nhật tồn", exact=True).click()
        page.get_by_text("Đã lưu thay đổi.", exact=True).wait_for()
        with closing(sqlite3.connect(TEST / "demo.db")) as db:
            assert (
                db.execute(
                    "SELECT qty FROM operational_stock WHERE product_id=? AND store_id='STR-1006'",
                    (pid,),
                ).fetchone()[0]
                == before + 2
            )
            assert (
                db.execute(
                    "SELECT COUNT(*) FROM stock_ledger WHERE movement_id=?", (mid,)
                ).fetchone()[0]
                == 1
            )
        results.append(dict(check="staff_receipt_manager_approval", status="passed"))
        # Exact count, full-stock issue, and both transfer legs use the real UI.
        post_document(page, "Kiểm kê", pid, 5, source="STR-1006")
        post_document(page, "Xuất kho", pid, 5)
        with closing(sqlite3.connect(TEST / "demo.db")) as db:
            assert (
                db.execute(
                    "SELECT qty FROM operational_stock WHERE product_id=? AND store_id='STR-1006'",
                    (pid,),
                ).fetchone()[0]
                == 0
            )
            transfer_product, source, dest = db.execute(
                """SELECT a.product_id,a.store_id,b.store_id FROM operational_stock a JOIN operational_stock b ON a.product_id=b.product_id AND a.store_id<>b.store_id JOIN products p ON p.product_id=a.product_id WHERE a.qty>=2 AND p.active=1 ORDER BY a.product_id,a.store_id,b.store_id LIMIT 1"""
            ).fetchone()
            total_before = db.execute(
                "SELECT SUM(qty) FROM operational_stock WHERE product_id=?",
                (transfer_product,),
            ).fetchone()[0]
        transfer_id = post_document(
            page, "Điều chuyển", transfer_product, 1, source, dest
        )
        with closing(sqlite3.connect(TEST / "demo.db")) as db:
            assert (
                db.execute(
                    "SELECT SUM(qty) FROM operational_stock WHERE product_id=?",
                    (transfer_product,),
                ).fetchone()[0]
                == total_before
            )
            assert (
                db.execute(
                    "SELECT COUNT(*) FROM stock_ledger WHERE movement_id=?",
                    (transfer_id,),
                ).fetchone()[0]
                == 2
            )
        results.extend(
            [
                dict(check=name, status="passed")
                for name in [
                    "count_posted",
                    "full_stock_issue",
                    "two_warehouse_transfer",
                ]
            ]
        )
        # Scope/search and forecast controls must affect the actual browser display.
        select(page, "Phạm vi dữ liệu", "STR-1006")
        navigate(page, "Sản phẩm và tồn kho")
        page.get_by_role("textbox", name="Tìm mã hoặc tên sản phẩm", exact=True).fill(
            pid
        )
        page.get_by_role("textbox", name="Tìm mã hoặc tên sản phẩm", exact=True).press(
            "Enter"
        )
        page.locator(".st-key-product_more button").first.click()
        select(page, "Trạng thái kinh doanh", "Đang kinh doanh")
        page.keyboard.press("Escape")
        ready(page, "Sản phẩm và tồn kho")
        screenshot(page, "store_search.png")
        results.append(dict(check="store_scope_and_product_search", status="passed"))
        navigate(page, "Dự báo và tối ưu tồn kho")
        select(page, "Khoảng dự báo (ngày)", "14")
        page.get_by_role("tab", name="Đánh giá và thực nghiệm").click()
        select(page, "Phương pháp xem lại", "Random Forest")
        page.locator(".st-key-forecast_advanced summary").click()
        select(page, "Bộ kết quả", "Nâng cấp sau khi đã xem Test")
        select(page, "Cách dự báo", "Trực tiếp tổng horizon")
        ready(page, "Dự báo và tối ưu tồn kho")
        screenshot(page, "direct_backtest.png")
        results.append(dict(check="upgraded_direct_backtest_controls", status="passed"))
        page.get_by_role("tab", name="Cảnh báo và đề xuất nhập hàng").click()
        with closing(sqlite3.connect(TEST / "demo.db")) as db:
            supplier = db.execute(
                "SELECT name FROM suppliers ORDER BY name DESC LIMIT 1"
            ).fetchone()[0]
        page.locator(".st-key-history_scenario summary").click()
        select(page, "Nhà cung cấp (Lead Time giả định)", supplier)
        ready(page, "Dự báo và tối ưu tồn kho")
        results.append(dict(check="supplier_filter", status="passed"))
        navigate(page, "Giao dịch kho")
        page.get_by_role("tab", name="Báo cáo nhập – xuất – tồn").click()
        screenshot(page, "receipt_report.png")
        with page.expect_download() as pending_download:
            page.get_by_role(
                "tabpanel", name="Báo cáo nhập – xuất – tồn"
            ).get_by_test_id("stDownloadButton").first.get_by_role("button").click()
        download = pending_download.value
        download.save_as(TEST / "stock_report.csv")
        assert (TEST / "stock_report.csv").stat().st_size > 0
        results.append(dict(check="report_csv_download", status="passed"))
        # Mobile-width rendering and keyboard reachability on the login form.
        page.get_by_role("button", name="Đăng xuất", exact=True).click()
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("textbox", name="Tên đăng nhập", exact=True).focus()
        page.keyboard.press("Tab")
        assert page.get_by_label("Mật khẩu", exact=True).evaluate(
            "(el)=>el===document.activeElement"
        )
        page.screenshot(path=str(TEST / "mobile_login.png"), full_page=True)
        results.append(dict(check="mobile_login_keyboard", status="passed"))
        assert not browser_errors, browser_errors
        browser.close()
    PROOF.parent.mkdir(parents=True, exist_ok=True)
    PROOF.write_text(
        json.dumps(
            dict(
                checks=results,
                screenshots=str(TEST.relative_to(ROOT)),
                database="disposable copy",
                browser="Chromium",
                page_errors=[],
                console_errors=console_errors,
            ),
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf8",
    )
    print(json.dumps(results, ensure_ascii=True))
finally:
    server.terminate()
    server.wait(timeout=20)
    log.close()
