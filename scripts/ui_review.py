"""Capture the frozen and redesigned UI at the requested desktop viewports."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import tempfile
import urllib.request
import zipfile
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--stage", choices=["before", "after"], required=True)
args = parser.parse_args()
run = ROOT / "test-artifacts/enterprise_ui" / f"{args.stage}_{time.time_ns()}"
run.mkdir(parents=True, exist_ok=False)
app_root = ROOT
if args.stage == "before":
    archive = run / "baseline.zip"
    subprocess.run(
        ["git", "archive", "--format=zip", f"--output={archive}", "e182125"],
        cwd=ROOT,
        check=True,
    )
    app_root = Path(tempfile.mkdtemp(prefix="retail-ui-baseline-"))
    with zipfile.ZipFile(archive) as zipped:
        zipped.extractall(app_root)
data = run / "data"
data.mkdir()
shutil.copy2(ROOT / "data/demo.db", data / "demo.db")
os.link(ROOT / "data/retail.db", data / "retail.db")
port = 8774 if args.stage == "before" else 8775
log = (run / "server.log").open("w", encoding="utf8")
server = subprocess.Popen(
    [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(app_root / "app.py"),
        "--server.headless=true",
        "--server.address=127.0.0.1",
        f"--server.port={port}",
        "--server.fileWatcherType=none",
        "--server.enableAgentApi=true",
    ],
    cwd=app_root,
    env={**os.environ, "RETAIL_DB": str(data / "demo.db"), "PYTHONIOENCODING": "utf-8"},
    stdout=log,
    stderr=subprocess.STDOUT,
    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
)


def ready(page, title):
    page.get_by_role("heading", name=title, exact=True).wait_for(timeout=30000)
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
        page.get_by_test_id("stDownloadButton").nth(2).wait_for()
    if title == "Quản trị":
        page.get_by_role("button", name="Lưu sản phẩm", exact=True).wait_for()
    page.get_by_test_id("stStatusWidget").wait_for(state="hidden", timeout=30000)
    assert not page.get_by_test_id("stException").count()


records = []
errors = []
console = []
try:
    for _ in range(80):
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/_stcore/health", timeout=1
            ) as response:
                if response.read() == b"ok":
                    break
        except Exception:
            time.sleep(0.25)
    else:
        raise RuntimeError("Streamlit did not start")
    with urllib.request.urlopen(
        f"http://127.0.0.1:{port}/_stcore/agent/openapi.json"
    ) as response:
        protocol = json.load(response)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width, height in [(1920, 1080), (1440, 900), (1366, 768)]:
            context = browser.new_context(
                viewport={"width": width, "height": height}, device_scale_factor=1
            )
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on(
                "console",
                lambda message: (
                    console.append(message.text) if message.type == "error" else None
                ),
            )
            page.goto(f"http://127.0.0.1:{port}")
            page.get_by_role("button", name="Đăng nhập", exact=True).wait_for()
            page.get_by_role("textbox", name="Tên đăng nhập", exact=True).wait_for()
            page.get_by_role("textbox", name="Mật khẩu", exact=True).wait_for()
            page.get_by_test_id("stStatusWidget").wait_for(
                state="hidden", timeout=30000
            )
            page.evaluate(
                "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
            )
            if args.stage == "after":
                color = page.get_by_role(
                    "button", name="Đăng nhập", exact=True
                ).evaluate("(el)=>getComputedStyle(el).backgroundColor")
                assert color == "rgb(37, 99, 235)", (
                    "Primary theme was not applied",
                    color,
                )
            page.screenshot(path=str(run / f"login_{width}.png"))
            for user, password in [("manager", "Manager123!"), ("staff", "Staff123!")]:
                page.get_by_role("textbox", name="Tên đăng nhập", exact=True).fill(user)
                page.get_by_role("textbox", name="Mật khẩu", exact=True).fill(password)
                page.get_by_role("button", name="Đăng nhập", exact=True).click()
                ready(page, "Tổng quan")
                sidebar = page.get_by_test_id("stSidebar")
                if args.stage == "after":
                    assert (
                        sidebar.evaluate("(el)=>getComputedStyle(el).backgroundColor")
                        == "rgb(15, 23, 42)"
                    )
                labels = (
                    sidebar.get_by_test_id("stRadio")
                    .locator("label")
                    .all_text_contents()[1:]
                )
                assert len(labels) == (8 if user == "manager" else 5)
                for number, title in enumerate(labels, 1):
                    sidebar.get_by_test_id("stRadio").get_by_text(
                        title, exact=True
                    ).click()
                    ready(page, title)
                    page.get_by_test_id("stMain").evaluate("(el)=>el.scrollTop=0")
                    page.evaluate(
                        "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
                    )
                    filename = f"{user}_{number}_{width}.png"
                    page.screenshot(path=str(run / filename))
                    overflow = page.evaluate(
                        "document.documentElement.scrollWidth > innerWidth+1"
                    )
                    assert not overflow, (title, width)
                    records.append(
                        dict(
                            actor=user,
                            page=title,
                            width=width,
                            height=height,
                            screenshot=filename,
                            document_overflow=overflow,
                            status="passed",
                        )
                    )
                page.get_by_role("button", name="Đăng xuất", exact=True).click()
                page.get_by_role("button", name="Đăng nhập", exact=True).wait_for()
            context.close()
        browser.close()
    assert not errors, errors
    result = dict(
        stage=args.stage,
        reference="e182125" if args.stage == "before" else "working UI",
        screenshots=str(run.relative_to(ROOT)),
        viewports=[[1920, 1080], [1440, 900], [1366, 768]],
        checks=records,
        page_errors=errors,
        console_errors=console,
        streamlit=protocol["info"]["x-streamlit-version"],
    )
    (run / "verification.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(
        json.dumps(
            {
                "stage": args.stage,
                "page_checks": len(records),
                "screenshots": str(run),
                "console_errors": console,
            }
        )
    )
finally:
    server.terminate()
    server.wait(timeout=20)
    log.close()
