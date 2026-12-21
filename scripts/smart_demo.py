"""Chuẩn bị bản sao riêng để trình diễn ngưỡng tồn. Chạy python -m scripts.smart_demo."""
from pathlib import Path
import os
import sqlite3
import subprocess
import sys
import tempfile

from src.operations import set_limits

ROOT = Path(__file__).resolve().parents[1]


def prepare():
    base = ROOT / "test-artifacts"
    base.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="smart-demo-", dir=base))
    for name in ("demo.db", "retail.db"):
        source = (ROOT / "data" / name).as_uri() + "?mode=ro"
        with sqlite3.connect(source, uri=True) as src, sqlite3.connect(folder / name) as dest:
            src.backup(dest)
    path = folder / "demo.db"
    with sqlite3.connect(path) as con:
        con.execute("PRAGMA foreign_keys=ON")
        actor = con.execute("SELECT username FROM users WHERE role='manager' AND active=1 ORDER BY username LIMIT 1").fetchone()
        pair = con.execute("""SELECT u.username,s.store_id,s.product_id FROM users u
            JOIN operational_stock s USING(store_id) JOIN products p USING(product_id)
            WHERE u.role='staff' AND u.active=1 AND p.active=1
            AND NOT EXISTS(SELECT 1 FROM movements m WHERE m.product_id=s.product_id)
            ORDER BY u.username,s.product_id LIMIT 1""").fetchone()
        if not actor or not pair:
            raise ValueError("Cần quản lý, nhân viên và SKU chưa có phiếu để chạy demo")
        staff, store, pid = pair
        # Số dư giả định chỉ nằm trong bản sao thử nghiệm.
        con.execute("UPDATE operational_stock SET qty=50 WHERE product_id=? AND store_id=?", (pid,store))
        con.execute("INSERT OR REPLACE INTO stock_opening VALUES(?,?,50)", (pid,store))
        con.commit()
        set_limits(con, actor[0], pid, store, 10, 60)
    print(f"DEMO | {path} | {staff} | {store} | {pid} | 50 -> 10 -> 60", flush=True)
    return path


if __name__ == "__main__":
    path = prepare()
    subprocess.run(
        [sys.executable, "-m", "streamlit", "run", "app.py", "--server.address=127.0.0.1"],
        cwd=ROOT, env={**os.environ, "RETAIL_DB": str(path)}, check=True
    )
