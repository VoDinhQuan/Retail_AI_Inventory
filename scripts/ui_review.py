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
run = ROOT / "test-artifacts/premium_ui" / f"{args.stage}_{time.time_ns()}"
run.mkdir(parents=True, exist_ok=False)
app_root = ROOT
if args.stage == "before":
    archive = run / "baseline.zip"
    subprocess.run(
        ["git", "archive", "--format=zip", f"--output={archive}", "0caf76e"],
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
    page.get_by_role(
        "heading",
        name=(
            "Sản phẩm & tồn kho"
            if title == "Sản phẩm và tồn kho" and args.stage == "after"
            else title
        ),
        exact=True,
    ).wait_for(timeout=30000)
    if title.startswith("Tổng quan"):
        page.locator(".js-plotly-plot .main-svg").first.wait_for()
    if title == "Sản phẩm và tồn kho":
        page.get_by_role("textbox", name="Tìm mã hoặc tên sản phẩm").wait_for()
        page.get_by_text(
            "Lịch sử bán, snapshot và tình trạng chậm bán", exact=True
        ).wait_for(state="attached")
        page.get_by_test_id("stDataFrame").first.wait_for()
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
                ready(page, "Tổng quan" if user == "manager" else "Tổng quan cửa hàng")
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
                assert len(labels) == (5 if user == "manager" else 4)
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
        reference="0caf76e" if args.stage == "before" else "working UI",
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
