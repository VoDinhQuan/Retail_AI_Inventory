"""Explicit, backed-up SQLite migration; no migration runs during page rendering."""

from pathlib import Path
import argparse
import sqlite3
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]


def connect(path=None, readonly=False):
    path = Path(path or ROOT / "data/demo.db").resolve()
    con = sqlite3.connect(
        f'{path.as_uri()}?mode={"ro" if readonly else "rw"}', uri=True, timeout=15
    )
    con.execute("PRAGMA foreign_keys=ON")
    # Operational DB contains no historical facts or experiment outputs.
    if path.name != "retail.db":
        historical = path.parent / "retail.db"
        if historical.exists():
            con.execute(
                "ATTACH DATABASE ? AS historical",
                (historical.resolve().as_uri() + "?mode=ro",),
            )
    return con


def create_demo(source, target):
    """Extract only operational tables; preserve legacy DB and refuse overwrite."""
    target = Path(target)
    if target.exists():
        raise FileExistsError(f"Existing demo protected: {target}")
    tables = [
        "categories",
        "brands",
        "units",
        "suppliers",
        "products",
        "stores",
        "store_products",
        "users",
        "operational_stock",
        "movements",
        "stock_opening",
        "stock_ledger",
        "schema_version",
    ]
    # Exclusive file creation prevents accidental replacement, even in a race.
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb"):
        pass
    with sqlite3.connect(
        f"{Path(source).resolve().as_uri()}?mode=ro", uri=True
    ) as src, sqlite3.connect(target) as dst:
        with dst:
            for table in tables:
                schema = src.execute(
                    "SELECT sql FROM sqlite_master WHERE type=? AND name=?",
                    ("table", table),
                ).fetchone()
                if not schema:
                    raise ValueError("Run migration on source first")
                dst.execute(schema[0])
                rows = src.execute(f"SELECT * FROM {table}").fetchall()
                if rows:
                    dst.executemany(
                        f"INSERT INTO {table} VALUES("
                        + ",".join("?" for _ in rows[0])
                        + ")",
                        rows,
                    )
            dst.execute("CREATE UNIQUE INDEX store_pk ON stores(store_id)")
            dst.execute(
                "CREATE INDEX ledger_store_idx ON stock_ledger(store_id,product_id,created_at)"
            )
            if dst.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Invalid extracted demo references")
    print(f"Operational demo created: {target}")


def migrate(con):
    if con.execute(
        "SELECT 1 FROM sqlite_master WHERE name='schema_version'"
    ).fetchone():
        return
    con.commit()
    con.execute("PRAGMA foreign_keys=OFF")
    try:
        con.execute("BEGIN IMMEDIATE")
        for table, column in [
            ("categories", "category"),
            ("brands", "brand"),
            ("units", "unit"),
            ("suppliers", "supplier"),
        ]:
            extra = (
                ", lead_days INTEGER NOT NULL DEFAULT 7 CHECK(lead_days BETWEEN 1 AND 365), assumed INTEGER NOT NULL DEFAULT 1 CHECK(assumed=1)"
                if table == "suppliers"
                else ""
            )
            con.execute(
                f"CREATE TABLE {table}(name TEXT PRIMARY KEY CHECK(length(trim(name))>0), active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)){extra})"
            )
            con.execute(
                f"INSERT INTO {table}(name) SELECT DISTINCT {column} FROM products WHERE {column} IS NOT NULL AND trim({column})<>''"
            )
        schemas = {
            "products": """product_id TEXT PRIMARY KEY, supplier TEXT REFERENCES suppliers(name) ON UPDATE CASCADE, division TEXT, category TEXT REFERENCES categories(name) ON UPDATE CASCADE, subcategory TEXT, segment TEXT, description TEXT, brand TEXT REFERENCES brands(name) ON UPDATE CASCADE, unit TEXT REFERENCES units(name) ON UPDATE CASCADE, active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))""",
            "users": """username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('manager','staff')), store_id TEXT REFERENCES stores(store_id), active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)), CHECK(role='manager' OR store_id IS NOT NULL)""",
            "operational_stock": """product_id TEXT NOT NULL REFERENCES products(product_id), store_id TEXT NOT NULL REFERENCES stores(store_id), qty INTEGER NOT NULL CHECK(qty>=0 AND qty=CAST(qty AS INTEGER)), PRIMARY KEY(product_id,store_id)""",
            "movements": """id INTEGER PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('IN','OUT','COUNT','TRANSFER')), product_id TEXT NOT NULL REFERENCES products(product_id), store_id TEXT NOT NULL REFERENCES stores(store_id), destination TEXT REFERENCES stores(store_id), qty INTEGER NOT NULL CHECK(qty>=0 AND qty=CAST(qty AS INTEGER) AND (kind='COUNT' OR qty>0)), status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')), created_by TEXT NOT NULL REFERENCES users(username), created_at TEXT DEFAULT CURRENT_TIMESTAMP, approved_by TEXT REFERENCES users(username), approved_at TEXT, before_qty INTEGER, after_qty INTEGER CHECK(after_qty>=0), note TEXT, CHECK((kind='TRANSFER' AND destination IS NOT NULL AND destination<>store_id) OR (kind<>'TRANSFER' AND destination IS NULL))""",
            "store_products": """product_id TEXT NOT NULL REFERENCES products(product_id), store_id TEXT NOT NULL REFERENCES stores(store_id), PRIMARY KEY(product_id,store_id)""",
        }
        for table, schema in schemas.items():
            columns = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
            names = ",".join(columns)
            con.execute(f"CREATE TABLE {table}_new({schema})")
            con.execute(f"INSERT INTO {table}_new({names}) SELECT {names} FROM {table}")
            con.execute(f"DROP TABLE {table}")
            con.execute(f"ALTER TABLE {table}_new RENAME TO {table}")
        con.execute(
            """CREATE TABLE stock_opening(product_id TEXT NOT NULL REFERENCES products(product_id),store_id TEXT NOT NULL REFERENCES stores(store_id),qty INTEGER NOT NULL CHECK(qty>=0), PRIMARY KEY(product_id,store_id))"""
        )
        con.execute("INSERT INTO stock_opening SELECT * FROM operational_stock")
        con.execute(
            """CREATE TABLE stock_ledger(id INTEGER PRIMARY KEY,movement_id INTEGER NOT NULL REFERENCES movements(id),product_id TEXT NOT NULL REFERENCES products(product_id),store_id TEXT NOT NULL REFERENCES stores(store_id),before_qty INTEGER,after_qty INTEGER NOT NULL CHECK(after_qty>=0),delta INTEGER,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,UNIQUE(movement_id,store_id))"""
        )
        con.execute(
            "CREATE INDEX ledger_store_idx ON stock_ledger(store_id,product_id,created_at)"
        )
        con.execute(
            "CREATE TABLE schema_version(version INTEGER PRIMARY KEY,applied_at TEXT DEFAULT CURRENT_TIMESTAMP)"
        )
        con.execute("INSERT INTO schema_version(version) VALUES(1)")
        violations = con.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise ValueError(f"Foreign key violations: {violations[:10]}")
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.execute("PRAGMA foreign_keys=ON")


def main(path):
    with connect(path) as con:
        if con.execute(
            "SELECT 1 FROM sqlite_master WHERE name='schema_version'"
        ).fetchone():
            print("Schema already current")
            return
        folder = (
            ROOT / "backups" / ("migration_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
        )
        folder.mkdir(parents=True, exist_ok=False)
        with sqlite3.connect(folder / "retail.db") as dest:
            con.backup(dest)
        migrate(con)
        print(
            f'Migration v1 applied; backup: {folder}; integrity: {con.execute("PRAGMA integrity_check").fetchone()[0]}'
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(ROOT / "data/retail.db"))
    parser.add_argument("--create-demo", action="store_true")
    args = parser.parse_args()
    main(args.db)
    if args.create_demo:
        create_demo(args.db, Path(args.db).parent / "demo.db")
