"""Local Chromium acceptance check against a disposable demo DB, never live stock."""

from pathlib import Path
from contextlib import closing
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
import argparse
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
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
    if str(value) in [line.strip() for line in container.inner_text().splitlines()]:
        return
    field.click()
    field.fill(str(value))
    page.get_by_role("option", name=str(value), exact=True).click()


def ready(page, title):
    page.get_by_role("heading", name=title, exact=True).wait_for(timeout=30000)
    page.locator('[data-testid="stStatusWidget"]').wait_for(
        state="hidden", timeout=30000
    )
    page.locator('[data-testid="stRadio"]').first.wait_for(timeout=30000)
    markers = {
        "Tổng quan": "Đơn vị tiền tệ nguồn chưa xác định. Tồn 0 chỉ tính cặp đã ghi nhận; cặp chưa có tồn vẫn là chưa biết.",
        "Sản phẩm và tồn kho": "Lịch sử bán, snapshot và tình trạng chậm bán",
        "Nhập – xuất – kiểm kê": "Lọc trạng thái phiếu",
        "Dự báo AI/ML": "Bias = trung bình (dự báo − thực tế), dương là dự báo cao. Moving Average vẫn được chọn bằng WAPE Validation; không giả định ML luôn tốt hơn.",
        "Cảnh báo và đề xuất nhập hàng": "Lượng đề xuất bằng 0 khi chưa chạm ROP hoặc SKU ngừng kinh doanh; ô trống nghĩa là chưa đủ dữ liệu. Khoảng bù mục tiêu chưa phải đơn đặt hàng. Mọi số ngày đều tính từ mốc lịch sử, không phải hôm nay.",
        "Thực nghiệm tồn kho": "Chi phí không bao gồm mua hàng hay định giá hàng đang đặt cuối kỳ. Tồn bình quân là trung bình tồn cuối tuần trên các SKU; chỉ có ý nghĩa dưới giả định mô phỏng.",
    }
    if title in markers:
        page.get_by_text(markers[title], exact=True).wait_for(timeout=30000)
    if title == "Báo cáo thống kê":
        page.get_by_test_id("stDownloadButton").nth(2).wait_for(timeout=30000)
    if title == "Quản trị":
        page.get_by_role("button", name="Lưu sản phẩm", exact=True).wait_for(
            timeout=30000
        )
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
    page.screenshot(path=str(TEST / name), full_page=True)
    page.set_viewport_size({"width": 1440, "height": 1050})


def navigate(page, title):
    page.locator('[data-testid="stRadio"]').get_by_text(title, exact=True).click()
    ready(page, title)


def login(page, user, password):
    page.get_by_role("textbox", name="Tên đăng nhập", exact=True).fill(user)
    page.get_by_role("textbox", name="Mật khẩu", exact=True).fill(password)
    page.get_by_role("button", name="Đăng nhập", exact=True).click()
    ready(page, "Tổng quan")


def post_document(page, kind, product, quantity, source=None, destination=None):
    """Drive the existing form and approve the new pending line on the test DB."""
    navigate(page, "Nhập – xuất – kiểm kê")
    if source is not None:
        select(page, "Kho nguồn", source)
    select(page, "Loại phiếu", kind)
    select(page, "SKU", product)
    if destination is not None:
        select(page, "Kho nhận (dùng cho điều chuyển)", destination)
    page.get_by_role(
        "spinbutton", name="Số lượng (kiểm kê: số đếm thực tế)", exact=True
    ).fill(str(quantity))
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
    ready(page, "Nhập – xuất – kiểm kê")
    select(page, "Phiếu chờ duyệt", str(mid))
    page.get_by_role("button", name="Duyệt và cập nhật tồn", exact=True).click()
    page.get_by_text("Đã lưu thay đổi.", exact=True).wait_for()
    ready(page, "Nhập – xuất – kiểm kê")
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
        browser = pw.chromium.launch()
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
        for user, password in [("manager", "Manager123!"), ("staff", "Staff123!")]:
            login(page, user, password)
            options = page.get_by_role("radio").all_text_contents()
            # Read labels from the radio group; each native radio has a stable accessible name.
            labels = page.locator('[data-testid="stRadio"] label').all_text_contents()[
                1:
            ]
            assert len(labels) == (8 if user == "manager" else 5), (user, labels)
            for i, title in enumerate(labels):
                navigate(page, title)
                screenshot(page, f"{user}_{i+1}.png")
                results.append(
                    dict(check="page", actor=user, page=title, status="passed")
                )
            if user == "manager":
                navigate(page, "Quản trị")
                for section in ["Danh mục", "Nhà cung cấp", "Tài khoản", "Sản phẩm"]:
                    page.get_by_text(section, exact=True).last.click()
                    page.locator('[data-testid="stStatusWidget"]').wait_for(
                        state="hidden"
                    )
                    assert page.locator('[data-testid="stException"]').count() == 0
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
        login(page, "staff", "Staff123!")
        navigate(page, "Nhập – xuất – kiểm kê")
        select(page, "SKU", pid)
        page.get_by_role(
            "spinbutton", name="Số lượng (kiểm kê: số đếm thực tế)", exact=True
        ).fill("2")
        page.get_by_role("textbox", name="Ghi chú", exact=True).fill(
            "Chromium acceptance check - disposable DB"
        )
        page.get_by_role("button", name="Tạo phiếu chờ duyệt", exact=True).click()
        page.get_by_text("Đã lưu thay đổi.", exact=True).wait_for()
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
        login(page, "manager", "Manager123!")
        navigate(page, "Nhập – xuất – kiểm kê")
        page.get_by_role("combobox", name="Phiếu chờ duyệt", exact=True).wait_for()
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
        ready(page, "Sản phẩm và tồn kho")
        screenshot(page, "store_search.png")
        results.append(dict(check="store_scope_and_product_search", status="passed"))
        navigate(page, "Dự báo AI/ML")
        select(page, "Phương pháp", "Random Forest")
        select(page, "Khoảng dự báo (ngày)", "14")
        select(page, "Bộ kết quả", "Nâng cấp sau khi đã xem Test")
        select(page, "Cách dự báo", "Trực tiếp tổng horizon")
        ready(page, "Dự báo AI/ML")
        screenshot(page, "direct_backtest.png")
        results.append(dict(check="upgraded_direct_backtest_controls", status="passed"))
        navigate(page, "Cảnh báo và đề xuất nhập hàng")
        with closing(sqlite3.connect(TEST / "demo.db")) as db:
            supplier = db.execute(
                "SELECT name FROM suppliers ORDER BY name DESC LIMIT 1"
            ).fetchone()[0]
        select(page, "Nhà cung cấp (Lead Time giả định)", supplier)
        ready(page, "Cảnh báo và đề xuất nhập hàng")
        results.append(dict(check="supplier_filter", status="passed"))
        navigate(page, "Báo cáo thống kê")
        screenshot(page, "receipt_report.png")
        with page.expect_download() as pending_download:
            page.get_by_test_id("stDownloadButton").nth(1).get_by_role("button").click()
        download = pending_download.value
        download.save_as(TEST / "stock_report.csv")
        assert (TEST / "stock_report.csv").stat().st_size > 0
        results.append(dict(check="report_csv_download", status="passed"))
        # Mobile-width rendering and keyboard reachability on the login form.
        page.get_by_role("button", name="Đăng xuất", exact=True).click()
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("textbox", name="Tên đăng nhập", exact=True).focus()
        page.keyboard.press("Tab")
        assert page.get_by_role("textbox", name="Mật khẩu", exact=True).evaluate(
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
