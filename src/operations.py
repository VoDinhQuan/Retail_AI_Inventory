import hashlib, hmac, secrets
import math
from numbers import Real


def hash_password(password):
    salt = secrets.token_hex(16)
    return (
        salt
        + ":"
        + hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), 200000
        ).hex()
    )


def verify(password, encoded):
    salt, expected = encoded.split(":")
    return hmac.compare_digest(
        expected,
        hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), 200000
        ).hex(),
    )


def initialize(con, snap):
    from src.demo_accounts import accounts

    con.executescript(
        """CREATE TABLE users(username TEXT PRIMARY KEY,password_hash TEXT NOT NULL,role TEXT CHECK(role IN ('manager','staff')),store_id TEXT,active INTEGER DEFAULT 1);
    CREATE TABLE operational_stock(product_id TEXT,store_id TEXT,qty INTEGER NOT NULL CHECK(qty>=0),PRIMARY KEY(product_id,store_id));
    CREATE TABLE movements(id INTEGER PRIMARY KEY,kind TEXT CHECK(kind IN ('IN','OUT','COUNT','TRANSFER')),product_id TEXT,store_id TEXT,destination TEXT,qty INTEGER CHECK(qty>=0),status TEXT DEFAULT 'pending',created_by TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP,approved_by TEXT,approved_at TEXT,before_qty INTEGER,after_qty INTEGER,note TEXT);"""
    )
    con.executemany(
        "INSERT INTO users(username,password_hash,role,store_id) VALUES(?,?,?,?)",
        accounts(hash_password),
    )
    con.executemany(
        "INSERT INTO operational_stock VALUES(?,?,?)",
        [
            (p, s, int(q))
            for p, s, q in snap[["product_id", "store_id", "qty_clean"]].itertuples(
                index=False, name=None
            )
        ],
    )

    con.commit()


def auth(con, u, p):
    row = con.execute(
        "SELECT username,password_hash,role,store_id FROM users WHERE username=? AND active=1",
        (u,),
    ).fetchone()
    return (
        dict(username=row[0], role=row[2], store_id=row[3])
        if row and verify(p, row[1])
        else None
    )


def actor(con, u):
    row = con.execute(
        "SELECT role,store_id FROM users WHERE username=? AND active=1", (u,)
    ).fetchone()
    if not row:
        raise ValueError("Tài khoản không hợp lệ")
    return row


def _line(con, user, kind, p, s, qty, destination=None, note=""):
    """Create one pending line; p is SKU and s is source store. Stock is unchanged."""
    role, assigned = actor(con, user)
    if role != "manager" and (s != assigned or kind == "TRANSFER"):
        raise ValueError("Không có quyền")
    if (
        kind not in ("IN", "OUT", "COUNT", "TRANSFER")
        or isinstance(qty, bool)
        or not isinstance(qty, Real)
        or not math.isfinite(qty)
        or qty < 0
        or int(qty) != qty
        or (kind != "COUNT" and qty == 0)
    ):
        raise ValueError("Số lượng/loại không hợp lệ")
    if not con.execute(
        "SELECT 1 FROM products WHERE product_id=? AND active=1", (p,)
    ).fetchone():
        raise ValueError("SKU không hoạt động")
    if not con.execute("SELECT 1 FROM stores WHERE store_id=?", (s,)).fetchone():
        raise ValueError("Kho không hợp lệ")
    if kind == "TRANSFER" and (
        s == destination
        or not con.execute(
            "SELECT 1 FROM stores WHERE store_id=?", (destination,)
        ).fetchone()
    ):
        raise ValueError("Kho nhận không hợp lệ")
    return con.execute(
        "INSERT INTO movements(kind,product_id,store_id,destination,qty,created_by,note) VALUES(?,?,?,?,?,?,?)",
        (kind, p, s, destination, qty, user, note),
    ).lastrowid


def _metadata(con):
    con.execute("""CREATE TABLE IF NOT EXISTS movement_groups(
        line_id INTEGER PRIMARY KEY REFERENCES movements(id),
        document_id INTEGER NOT NULL REFERENCES movements(id),
        expected INTEGER, reason TEXT)""")
    con.execute(
        "CREATE INDEX IF NOT EXISTS ix_document ON movement_groups(document_id)"
    )


def _ensure_stock_limits(con):
    con.execute("""CREATE TABLE IF NOT EXISTS stock_limits(
          product_id TEXT REFERENCES products(product_id), store_id TEXT REFERENCES stores(store_id),
          minimum INTEGER NOT NULL CHECK(minimum>=0), target INTEGER NOT NULL CHECK(target>minimum),
          PRIMARY KEY(product_id,store_id))""")


def set_limits(con, user, pid, store, minimum, target):
    """Lưu ngưỡng vận hành do quản lý xác nhận cho một SKU tại một kho."""
    with con:
        con.execute("BEGIN IMMEDIATE")
        if actor(con, user)[0] != "manager":
            raise ValueError("Chỉ quản lý được cấu hình ngưỡng")
        if (
            type(minimum) is not int
            or type(target) is not int
            or not 0 <= minimum < target
        ):
            raise ValueError("Mục tiêu phải lớn hơn ngưỡng tối thiểu không âm")
        _ensure_stock_limits(con)
        con.execute(
            """INSERT INTO stock_limits VALUES(?,?,?,?)
          ON CONFLICT(product_id,store_id) DO UPDATE SET minimum=excluded.minimum,target=excluded.target""",
            (pid, store, minimum, target),
        )


def has_limits(con):
    return bool(
        con.execute("SELECT 1 FROM sqlite_master WHERE name='stock_limits'").fetchone()
    )


def _validate_request(con, pid, store, source, qty, snapshot):
    """Kiểm tra lại sau khi khóa ghi để hai phiên không đặt cùng một đề xuất."""
    row = con.execute(
        """SELECT qty,minimum,target FROM operational_stock
        JOIN stock_limits USING(product_id,store_id) WHERE product_id=? AND store_id=?""",
        (pid, store),
    ).fetchone()
    if not row or tuple(row) != tuple(snapshot) or row[0] > row[1]:
        raise ValueError("Tồn hoặc ngưỡng đã đổi, hãy xem lại đề xuất")
    if qty > row[2] - row[0]:
        raise ValueError("Lượng đề nghị vượt phần thiếu đến mục tiêu")
    if source:
        donor = con.execute(
            """SELECT qty-target-COALESCE((SELECT sum(qty) FROM movements
            WHERE product_id=? AND store_id=? AND kind IN ('OUT','TRANSFER') AND status='pending'),0)
            FROM operational_stock JOIN stock_limits USING(product_id,store_id)
            WHERE product_id=? AND store_id=?""",
            (pid, source, pid, source),
        ).fetchone()
        if not donor or qty > min(donor[0], row[2] - row[0]):
            raise ValueError("Lượng dư hoặc nhu cầu đã thay đổi")


def create(
    con,
    user,
    kind,
    p,
    s,
    qty,
    destination=None,
    note="",
    extra=(),
    *,
    suggestion=None,
    interactive=False,
):
    """Mã dòng đầu là mã phiếu chung. Ghi toàn bộ hoặc hủy."""
    lines = [(p, qty), *extra]
    if len({sku for sku, _ in lines}) != len(lines):
        raise ValueError("SKU trùng trong phiếu")
    with con:
        con.execute("BEGIN IMMEDIATE")
        role, assigned = actor(con, user)
        if role != "manager" and (assigned != s or kind == "TRANSFER"):
            raise ValueError("Không có quyền thao tác kho")
        if kind != "TRANSFER" and destination is not None:
            raise ValueError("Chỉ phiếu điều chuyển có kho nhận")
        _metadata(con)
        if suggestion is not None and len(lines) != 1:
            raise ValueError("Vui lòng lập riêng phiếu theo đề xuất")
        header = None
        for sku, amount in lines:
            if kind in ("IN", "TRANSFER"):
                receiving = destination if kind == "TRANSFER" else s
                if con.execute(
                    """SELECT 1 FROM movements WHERE product_id=? AND status='pending'
                    AND ((kind='IN' AND store_id=?) OR (kind='TRANSFER' AND destination=?))""",
                    (sku, receiving, receiving),
                ).fetchone():
                    raise ValueError(
                        "SKU tại kho này đã có phiếu chờ nhập hoặc điều chuyển đến"
                    )
                if suggestion is not None:
                    _validate_request(
                        con,
                        sku,
                        receiving,
                        s if kind == "TRANSFER" else None,
                        amount,
                        suggestion,
                    )
            if interactive:
                if con.execute(
                    """SELECT 1 FROM movements WHERE status='pending' AND created_by=?
                   AND kind=? AND product_id=? AND store_id=? AND qty=? AND destination IS ? AND note=?""",
                    (user, kind, sku, s, amount, destination, note),
                ).fetchone():
                    raise ValueError("Phiếu giống hệt đang chờ duyệt")
                if kind in ("TRANSFER", "OUT", "IN"):
                    for warehouse in ([s, destination] if kind == "TRANSFER" else [s]):
                        stock = con.execute(
                            "SELECT qty FROM operational_stock WHERE product_id=? AND store_id=?",
                            (sku, warehouse),
                        ).fetchone()
                        if not stock:
                            raise ValueError(f"{sku} tại {warehouse} chưa kiểm kê")
                        if warehouse == s and kind != "IN":
                            reserved = con.execute(
                                """SELECT COALESCE(SUM(qty),0) FROM movements
                                WHERE product_id=? AND store_id=? AND status='pending'
                                AND kind IN ('OUT','TRANSFER')""",
                                (sku, s),
                            ).fetchone()[0]
                            if amount > stock[0] - reserved:
                                raise ValueError(
                                    f"{sku} không đủ lượng khả dụng để xuất"
                                )
            mid = _line(con, user, kind, sku, s, amount, destination, note)
            if kind == "TRANSFER" and suggestion is not None:
                con.execute("""CREATE TABLE IF NOT EXISTS suggested_transfers(
                    line_id INTEGER PRIMARY KEY REFERENCES movements(id))""")
                con.execute("INSERT INTO suggested_transfers VALUES(?)", (mid,))
            header = header or mid
            con.execute(
                """INSERT INTO movement_groups(line_id,document_id,expected)
                VALUES(?,?,(SELECT qty FROM operational_stock
                WHERE product_id=? AND store_id=?))""",
                (mid, header, sku, s),
            )
            if (
                kind == "COUNT"
                and con.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='stock_ledger'"
                ).fetchone()
            ):
                con.execute("""CREATE TABLE IF NOT EXISTS count_marks(
                    line_id INTEGER PRIMARY KEY REFERENCES movements(id),
                    last_entry INTEGER NOT NULL)""")
                con.execute(
                    """INSERT INTO count_marks SELECT ?, COALESCE(MAX(id),0)
                    FROM stock_ledger""",
                    (mid,),
                )
        return header


def _members(con, mid):
    _metadata(con)
    rows = con.execute(
        """SELECT line_id FROM movement_groups WHERE document_id=(
        SELECT document_id FROM movement_groups WHERE line_id=?)""",
        (mid,),
    ).fetchall()
    return [row[0] for row in rows] or [mid]


def approve(con, user, mid):
    """Atomically validate, post both transfer legs, and close a pending document."""
    with con:
        con.execute("BEGIN IMMEDIATE")
        if actor(con, user)[0] != "manager":
            raise ValueError("Chỉ quản lý được duyệt")
        for line in _members(con, mid):
            _post(con, user, line)


def approve_receipts(con, user, document_ids, store=None, *, confirmed=False):
    """Post explicitly confirmed inbound/transfer documents in one transaction."""
    if not confirmed:
        raise ValueError("Cần xác nhận đã giao nhận đủ hàng")
    ids = list(dict.fromkeys(document_ids))
    if not ids:
        raise ValueError("Chọn ít nhất một phiếu")
    result = {"documents": len(ids), "lines": 0, "units": 0}
    with con:
        con.execute("BEGIN IMMEDIATE")
        if actor(con, user)[0] != "manager":
            raise ValueError("Chỉ quản lý được duyệt")
        seen = set()
        for mid in ids:
            members = _members(con, mid)
            if seen.intersection(members):
                raise ValueError("Phiếu bị chọn trùng")
            for line in members:
                row = con.execute(
                    "SELECT kind,status,store_id,destination,qty FROM movements WHERE id=?",
                    (line,),
                ).fetchone()
                if not row or row[1] != "pending" or row[0] not in ("IN", "TRANSFER"):
                    raise ValueError(f"Phiếu #{mid} không còn hợp lệ để duyệt hàng loạt")
                if store and store not in (row[2], row[3]):
                    raise ValueError(f"Phiếu #{mid} nằm ngoài phạm vi kho")
            for line in members:
                qty = con.execute("SELECT qty FROM movements WHERE id=?", (line,)).fetchone()[0]
                _post(con, user, line)
                seen.add(line)
                result["lines"] += 1
                result["units"] += qty
    return result


def _post(con, user, mid):
    row = con.execute(
        "SELECT kind,product_id,store_id,destination,qty FROM movements WHERE id=? AND status='pending'",
        (mid,),
    ).fetchone()
    if not row:
        raise ValueError("Phiếu không còn chờ duyệt")
    kind, p, s, d, q = row
    if not con.execute(
        "SELECT 1 FROM products WHERE product_id=? AND active=1", (p,)
    ).fetchone():
        raise ValueError(
            "SKU đã ngừng kinh doanh; hãy từ chối phiếu hoặc kiểm tra lại trạng thái"
        )
    stock = con.execute(
        "SELECT qty FROM operational_stock WHERE product_id=? AND store_id=?",
        (p, s),
    ).fetchone()
    before = stock[0] if stock else None
    if before is None and kind != "COUNT":
        raise ValueError("Tồn chưa biết, cần kiểm kê trước")
    if kind == "COUNT":
        # Đối chiếu mốc sổ để phát hiện cả hai giao dịch bù trừ nhau.
        if con.execute(
            "SELECT 1 FROM sqlite_master WHERE name='count_marks'"
        ).fetchone():
            changed = con.execute(
                """SELECT 1 FROM count_marks c JOIN stock_ledger l
                ON l.id>c.last_entry WHERE c.line_id=? AND l.product_id=? AND l.store_id=?""",
                (mid, p, s),
            ).fetchone()
            if changed:
                raise ValueError("Sổ kho đã thay đổi, cần đếm lại")
        snapshot = con.execute(
            "SELECT expected FROM movement_groups WHERE line_id=?", (mid,)
        ).fetchone()
        if snapshot is None or snapshot[0] != before:
            raise ValueError("Tồn đã thay đổi hoặc thiếu mốc kiểm kê, cần đếm lại")
    after = q if kind == "COUNT" else before + q if kind == "IN" else before - q
    if after < 0:
        raise ValueError("Không đủ hàng")
    if kind == "TRANSFER":
        dest = con.execute(
            "SELECT qty FROM operational_stock WHERE product_id=? AND store_id=?",
            (p, d),
        ).fetchone()
        if dest is None:
            raise ValueError("Kho nhận cần kiểm kê trước")
        # Kiểm tra lại phần dư sau các cam kết khác ngay khi duyệt đề xuất.
        if (
            con.execute(
                "SELECT 1 FROM sqlite_master WHERE name='suggested_transfers'"
            ).fetchone()
            and con.execute(
                "SELECT 1 FROM suggested_transfers WHERE line_id=?", (mid,)
            ).fetchone()
        ):
            reserved = con.execute(
                """SELECT COALESCE(SUM(qty),0) FROM movements WHERE id<>? AND
                product_id=? AND store_id=? AND status='pending' AND kind IN ('TRANSFER','OUT')""",
                (mid, p, s),
            ).fetchone()[0]
            limits = dict(
                con.execute(
                    "SELECT store_id,target FROM stock_limits WHERE product_id=?", (p,)
                )
            )
            if (
                s not in limits
                or d not in limits
                or after - reserved < limits[s]
                or dest[0] + q > limits[d]
            ):
                raise ValueError(
                    "Tồn hoặc ngưỡng đã đổi. Hãy từ chối và kiểm tra lại gợi ý điều chuyển."
                )
        con.execute(
            "UPDATE operational_stock SET qty=? WHERE product_id=? AND store_id=?",
            (dest[0] + q, p, d),
        )
        if con.execute(
            "SELECT 1 FROM sqlite_master WHERE name='stock_ledger'"
        ).fetchone():
            con.execute(
                "INSERT INTO stock_ledger(movement_id,product_id,store_id,before_qty,after_qty,delta) VALUES(?,?,?,?,?,?)",
                (mid, p, d, dest[0], dest[0] + q, q),
            )
    con.execute(
        "INSERT INTO operational_stock VALUES(?,?,?) ON CONFLICT(product_id,store_id) DO UPDATE SET qty=excluded.qty",
        (p, s, after),
    )
    con.execute(
        "UPDATE movements SET status='approved',approved_by=?,approved_at=CURRENT_TIMESTAMP,before_qty=?,after_qty=? WHERE id=?",
        (user, before, after, mid),
    )
    if con.execute("SELECT 1 FROM sqlite_master WHERE name='stock_ledger'").fetchone():
        con.execute(
            "INSERT INTO stock_ledger(movement_id,product_id,store_id,before_qty,after_qty,delta) VALUES(?,?,?,?,?,?)",
            (
                mid,
                p,
                s,
                before,
                after,
                after - before if before is not None else None,
            ),
        )


def reject(con, user, mid, reason="Không ghi lý do"):
    if not reason.strip():
        raise ValueError("Vui lòng nhập lý do từ chối")
    with con:
        con.execute("BEGIN IMMEDIATE")
        if actor(con, user)[0] != "manager":
            raise ValueError("Chỉ quản lý được từ chối")
        for mid in _members(con, mid):
            changed = con.execute(
                "UPDATE movements SET status='rejected',approved_by=?,approved_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'",
                (user, mid),
            ).rowcount
            if changed != 1:
                raise ValueError("Phiếu không còn chờ duyệt")
            con.execute(
                "INSERT OR IGNORE INTO movement_groups(line_id,document_id) VALUES(?,?)",
                (mid, mid),
            )
            con.execute(
                "UPDATE movement_groups SET reason=? WHERE line_id=?", (reason, mid)
            )


CATALOGS = {
    "categories": "category",
    "brands": "brand",
    "units": "unit",
    "suppliers": "supplier",
}


def save_catalog(con, user, table, name, old=None, active=True, lead_days=7):
    if actor(con, user)[0] != "manager":
        raise ValueError("Chỉ quản lý được sửa danh mục")
    if table not in CATALOGS:
        raise ValueError("Danh mục không hợp lệ")
    name = name.strip()
    if not name:
        raise ValueError("Tên không được trống")
    if table == "suppliers" and (
        not isinstance(lead_days, int) or not 1 <= lead_days <= 365
    ):
        raise ValueError("Lead Time từ 1 đến 365 ngày")
    with con:
        if old is None:
            con.execute(
                f"INSERT INTO {table}(name,active) VALUES(?,?)", (name, int(active))
            )
        else:
            if (
                con.execute(
                    f"UPDATE {table} SET name=?,active=? WHERE name=?",
                    (name, int(active), old),
                ).rowcount
                != 1
            ):
                raise ValueError("Không tìm thấy danh mục")
        if table == "suppliers":
            con.execute(
                "UPDATE suppliers SET lead_days=? WHERE name=?", (lead_days, name)
            )


def delete_catalog(con, user, table, name):
    if actor(con, user)[0] != "manager" or table not in CATALOGS:
        raise ValueError("Không có quyền")
    if con.execute(
        f"SELECT 1 FROM products WHERE {CATALOGS[table]}=?", (name,)
    ).fetchone():
        raise ValueError("Danh mục đang được dùng; hãy ngừng hoạt động để giữ lịch sử")
    with con:
        if con.execute(f"DELETE FROM {table} WHERE name=?", (name,)).rowcount != 1:
            raise ValueError("Không tìm thấy danh mục")


def save_product(con, user, values, existing=None):
    if actor(con, user)[0] != "manager":
        raise ValueError("Chỉ quản lý được sửa sản phẩm")
    if (
        not values.get("product_id", "").strip()
        or not values.get("description", "").strip()
    ):
        raise ValueError("Thiếu mã hoặc mô tả")
    if (
        not existing
        and con.execute(
            "SELECT 1 FROM products WHERE product_id=? COLLATE NOCASE",
            (values["product_id"].strip(),),
        ).fetchone()
    ):
        raise ValueError("Mã sản phẩm đã tồn tại, kể cả sản phẩm đã ngừng kinh doanh")
    for table, column in CATALOGS.items():
        value = values.get(column)
        if (
            not value
            or not con.execute(
                f"SELECT 1 FROM {table} WHERE name=? AND active=1", (value,)
            ).fetchone()
        ):
            # Allow retaining an inactive historical reference, but not assigning a new one.
            previous = (
                con.execute(
                    f"SELECT {column} FROM products WHERE product_id=?", (existing,)
                ).fetchone()
                if existing
                else None
            )
            if not previous or previous[0] != value:
                raise ValueError(f"Danh mục {column} chưa hoạt động")
    columns = [
        "description",
        "division",
        "category",
        "brand",
        "unit",
        "supplier",
        "active",
    ]
    with con:
        if existing:
            if (
                con.execute(
                    "UPDATE products SET "
                    + ",".join(c + "=?" for c in columns)
                    + " WHERE product_id=?",
                    tuple(values.get(c) for c in columns) + (existing,),
                ).rowcount
                != 1
            ):
                raise ValueError("Không tìm thấy SKU")
        else:
            con.execute(
                "INSERT INTO products(product_id,"
                + ",".join(columns)
                + ") VALUES("
                + ",".join("?" for _ in range(8))
                + ")",
                (values["product_id"].strip(),) + tuple(values.get(c) for c in columns),
            )


def stock_report(con, user, store=None, start=None, end=None):
    """Reconcile demo stock from migration anchor; unknown opening remains NULL."""
    import pandas as pd

    role, assigned = actor(con, user)
    if role != "manager":
        if store is not None and store != assigned:
            raise ValueError("Không có quyền xem kho")
        store = assigned
    if start and end and str(start) > str(end):
        raise ValueError("Ngày bắt đầu sau ngày kết thúc")
    sql = """WITH bounds AS (SELECT ? lo, ? hi),
    prior AS (SELECT product_id,store_id,MAX(id) last_id FROM stock_ledger,bounds
      WHERE date(created_at)<lo GROUP BY product_id,store_id),
    later AS (SELECT product_id,store_id,MIN(id) next_id FROM stock_ledger,bounds
      WHERE date(created_at)>hi GROUP BY product_id,store_id),
    flow AS (
      SELECT l.product_id,l.store_id,
      SUM(CASE WHEN m.kind='IN' OR (m.kind='TRANSFER' AND l.store_id=m.destination) THEN l.delta ELSE 0 END) received,
      SUM(CASE WHEN m.kind='OUT' OR (m.kind='TRANSFER' AND l.store_id=m.store_id) THEN -l.delta ELSE 0 END) issued,
      SUM(CASE WHEN m.kind='COUNT' THEN l.delta ELSE 0 END) adjustment,
      SUM(CASE WHEN m.kind='IN' THEN l.delta ELSE 0 END) external_received,
      SUM(CASE WHEN m.kind='OUT' THEN -l.delta ELSE 0 END) external_issued,
      SUM(CASE WHEN m.kind='TRANSFER' AND l.store_id=m.destination THEN l.delta ELSE 0 END) transfer_received,
      SUM(CASE WHEN m.kind='TRANSFER' AND l.store_id=m.store_id THEN -l.delta ELSE 0 END) transfer_issued
      FROM stock_ledger l JOIN movements m ON m.id=l.movement_id CROSS JOIN bounds
      WHERE date(l.created_at) BETWEEN lo AND hi GROUP BY l.product_id,l.store_id)
      SELECT s.product_id,s.store_id,p.description,COALESCE(a.after_qty,o.qty) opening_stock,COALESCE(f.received,0) received,COALESCE(f.issued,0) issued,
      COALESCE(f.adjustment,0) adjustment,CASE WHEN b.id IS NULL THEN s.qty ELSE b.before_qty END closing_stock,
      COALESCE(f.external_received,0) external_received,COALESCE(f.external_issued,0) external_issued,
      COALESCE(f.transfer_received,0) transfer_received,COALESCE(f.transfer_issued,0) transfer_issued
      FROM operational_stock s JOIN products p USING(product_id)
      LEFT JOIN stock_opening o USING(product_id,store_id)
      LEFT JOIN flow f USING(product_id,store_id)
      LEFT JOIN prior USING(product_id,store_id)
      LEFT JOIN later USING(product_id,store_id)
      LEFT JOIN stock_ledger a ON a.id=prior.last_id
      LEFT JOIN stock_ledger b ON b.id=later.next_id"""
    params = [str(start or "0001-01-01"), str(end or "9999-12-31")]
    report = pd.read_sql_query(
        sql
        + (" WHERE s.store_id=?" if store else "")
        + " ORDER BY s.store_id,s.product_id",
        con,
        params=params + ([store] if store else []),
    )
    report["reconciliation_difference"] = (
        report.closing_stock
        - report.opening_stock
        - report.received
        + report.issued
        - report.adjustment
    )
    return report


def save_user(con, user, name, password, role, store, active=True, existing=False):
    """Account changes are authorized in the service, including an active-session check."""
    name = name.strip()
    if (
        not name
        or role not in ("staff", "manager")
        or ((not existing or password) and len(password) < 8)
    ):
        raise ValueError(
            "Tài khoản/vai trò không hợp lệ; mật khẩu mới phải có ít nhất 8 ký tự"
        )
    with con:
        con.execute("BEGIN IMMEDIATE")
        if actor(con, user)[0] != "manager":
            raise ValueError("Chỉ quản lý được sửa tài khoản")
        if name == user and (role != "manager" or not active):
            raise ValueError("Không được tự khóa hoặc hạ quyền tài khoản đang dùng")
        if (
            role == "staff"
            and not con.execute(
                "SELECT 1 FROM stores WHERE store_id=?", (store,)
            ).fetchone()
        ):
            raise ValueError("Kho phân công không hợp lệ")
        if (
            not existing
            and con.execute(
                "SELECT 1 FROM users WHERE username=? COLLATE NOCASE", (name,)
            ).fetchone()
        ):
            raise ValueError("Tên tài khoản đã được sử dụng")
        assigned = store if role == "staff" else None
        if existing:
            if (
                con.execute(
                    "UPDATE users SET role=?,store_id=?,active=? WHERE username=?",
                    (role, assigned, int(active), name),
                ).rowcount
                != 1
            ):
                raise ValueError("Không tìm thấy tài khoản")
            if password:
                con.execute(
                    "UPDATE users SET password_hash=? WHERE username=?",
                    (hash_password(password), name),
                )
        else:
            con.execute(
                "INSERT INTO users(username,password_hash,role,store_id,active) VALUES(?,?,?,?,?)",
                (name, hash_password(password), role, assigned, int(active)),
            )


def change_password(con, user, old, new):
    """Xác minh lại tài khoản đang hoạt động trước khi đổi mật khẩu."""
    with con:
        con.execute("BEGIN IMMEDIATE")
        if not auth(con, user, old):
            raise ValueError("Mật khẩu hiện tại không đúng")
        if len(new) < 8 or old == new:
            raise ValueError("Dùng mật khẩu khác có ít nhất 8 ký tự")
        con.execute(
            "UPDATE users SET password_hash=? WHERE username=?",
            (hash_password(new), user),
        )
