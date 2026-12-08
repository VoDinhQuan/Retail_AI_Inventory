"""Build a missing local database from the supplied raw ZIP and frozen CSVs.

No training, no overwrites, no changes to legacy models/results.
"""

import argparse
from pathlib import Path
import sqlite3
import hashlib
import json
import pandas as pd
from src.pipeline import ROOT, RES, END, KEY, load, snapshot
from src.operations import initialize
from src.database import migrate, create_demo


def verify_inputs():
    """Refuse a different ZIP or changed frozen CSV before creating any database."""
    manifest = json.loads(
        (ROOT / "data/source_manifest.json").read_text(encoding="utf8")
    )
    for relative, expected in manifest.items():
        path = ROOT / relative
        if (
            not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != expected
        ):
            raise ValueError(
                f"Input fingerprint mismatch: {relative}; use the original supplied ZIP and frozen results."
            )


def main(directory=None):
    directory = Path(directory or ROOT / "data")
    db = directory / "retail.db"
    if db.exists():
        raise FileExistsError(f"Existing database protected: {db}")
    if (directory / "demo.db").exists():
        raise FileExistsError("Existing demo.db protected")
    if not (ROOT / "data/raw/dataset.zip").exists():
        raise FileNotFoundError(
            "Supply the original dataset.zip at data/raw/dataset.zip; it is intentionally excluded from Git."
        )
    verify_inputs()
    sales, inv = load()
    products = pd.concat([sales, inv])[
        [
            "product_id",
            "supplier",
            "division",
            "category",
            "subcategory",
            "segment",
            "description",
        ]
    ].drop_duplicates("product_id")
    products["brand"] = "Unknown"
    products["unit"] = "unit"
    products["active"] = 1
    stores = pd.DataFrame({"store_id": sorted(set(sales.store_id) | set(inv.store_id))})
    pairs = pd.concat([sales[KEY], inv[KEY]]).drop_duplicates()
    frames = [
        ("products", products),
        ("stores", stores),
        ("store_products", pairs),
        (
            "sales",
            sales[
                ["date"]
                + KEY
                + [
                    "gross_sales",
                    "returns",
                    "net_sales",
                    "revenue",
                    "cogs",
                    "sales_type",
                    "transactions",
                ]
            ],
        ),
        (
            "inventory",
            inv[
                ["start", "end"]
                + KEY
                + [
                    "qty_raw",
                    "qty_clean",
                    "unit_price",
                    "cost_clean",
                    "negative_flag",
                    "open_interval",
                ]
            ],
        ),
    ]
    for table, file in [
        ("forecast", "forecast.csv"),
        ("metrics", "metrics.csv"),
        ("backtest", "backtest.csv"),
        ("simulation", "simulation.csv"),
        ("analytics", "analytics.csv"),
    ]:
        frames.append((table, pd.read_csv(RES / file)))
    directory.mkdir(parents=True, exist_ok=True)
    with db.open("xb"):
        pass
    with sqlite3.connect(db) as con:
        for table, frame in frames:
            frame.to_sql(table, con, index=False)
        con.executescript(
            "CREATE UNIQUE INDEX product_pk ON products(product_id);CREATE UNIQUE INDEX store_pk ON stores(store_id);CREATE UNIQUE INDEX pair_pk ON store_products(product_id,store_id);CREATE INDEX sales_idx ON sales(store_id,product_id,date);CREATE INDEX inv_idx ON inventory(store_id,product_id,start,end);"
        )
        initialize(con, snapshot(inv, END))
        migrate(con)
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Invalid database")
    create_demo(db, directory / "demo.db")
    print(f"Historical database built from original ZIP and frozen CSVs: {db}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", help="New data directory (default: data/)")
    main(parser.parse_args().directory)
