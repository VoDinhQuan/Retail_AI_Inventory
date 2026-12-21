"""Min/max replenishment. All writes share the inventory transaction."""
from datetime import date, timedelta


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS reorder_rules(
        store_id TEXT, product_id TEXT, minimum INTEGER, target INTEGER,
        lead INTEGER, enabled INTEGER, PRIMARY KEY(store_id,product_id))""")
    db.execute("""CREATE TABLE IF NOT EXISTS supply_orders(
        id INTEGER PRIMARY KEY, store_id TEXT, product_id TEXT,
        qty INTEGER NOT NULL CHECK(qty>0), received INTEGER DEFAULT 0,
        status TEXT DEFAULT 'draft', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        supplier TEXT, ordered_by TEXT, eta TEXT, closed_by TEXT,
        CHECK(received BETWEEN 0 AND qty))""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS one_draft
        ON supply_orders(store_id,product_id) WHERE status='draft'""")


def manager(db, user):
    from src.operations import actor
    if actor(db, user)[0] != 'manager':
        raise ValueError("Chỉ quản lý được thực hiện thao tác này")


def sync(db, store, pid):
    """Reserve pending manual receipts too, but never treat them as on hand."""
    key = (store, pid)
    row = db.execute("""SELECT minimum,target,qty FROM reorder_rules
        JOIN operational_stock USING(store_id,product_id)
        JOIN products USING(product_id)
        WHERE store_id=? AND product_id=? AND active=1 AND enabled=1""", key).fetchone()
    need = 0
    if row:
        low, high, stock = row
        incoming = db.execute("""SELECT COALESCE(SUM(qty-received),0)
            FROM supply_orders WHERE store_id=? AND product_id=?
            AND status='ordered'""", key).fetchone()[0]
        pending = db.execute("""SELECT COALESCE(SUM(qty),0) FROM movements
            WHERE product_id=? AND status='pending' AND
            ((kind='IN' AND store_id=?) OR (kind='TRANSFER' AND destination=?))""",
            (pid,store,store)).fetchone()[0]
        position = stock + incoming + pending
        if position <= low:
            need = high - position
    if need:
        db.execute("""INSERT INTO supply_orders(store_id,product_id,qty)
            VALUES(?,?,?) ON CONFLICT(store_id,product_id) WHERE status='draft'
            DO UPDATE SET qty=excluded.qty""", (*key,need))
    else:
        db.execute("""UPDATE supply_orders SET status='void'
            WHERE store_id=? AND product_id=? AND status='draft'""", key)


def configure(db,user,store,pid,low,high,lead,enabled):
    with db:
        db.execute('BEGIN IMMEDIATE')
        manager(db,user)
        if not (0 <= low < high and lead >= 1):
            raise ValueError("Mức mục tiêu phải lớn hơn ngưỡng đặt hàng")
        if not db.execute("""SELECT 1 FROM operational_stock
            WHERE store_id=? AND product_id=?""",(store,pid)).fetchone():
            raise ValueError("Cần kiểm kê SKU tại kho trước")
        db.execute("INSERT OR REPLACE INTO reorder_rules VALUES(?,?,?,?,?,?)",
                   (store,pid,low,high,lead,int(enabled)))
        sync(db,store,pid)


def process(db,user,oid,action,amount=0,supplier='',expected=None):
    with db:
        db.execute('BEGIN IMMEDIATE')
        manager(db,user)
        row = db.execute("""SELECT store_id,product_id,qty,received,status
            FROM supply_orders WHERE id=?""",(oid,)).fetchone()
        if not row or (expected is not None and tuple(row[2:]) != expected):
            raise ValueError("Đơn đã thay đổi. Tải lại trang.")
        store,pid,qty,received,status = row
        if action == 'order' and status == 'draft':
            sync(db,store,pid)
            current = db.execute("""SELECT lead FROM reorder_rules JOIN supply_orders
                USING(store_id,product_id) WHERE id=? AND status='draft' AND qty=?""",
                (oid,qty)).fetchone()
            if not current or not supplier.strip():
                raise ValueError("Kiểm tra lại nhu cầu và tên nhà cung cấp")
            eta = date.today() + timedelta(days=current[0])
            db.execute("""UPDATE supply_orders SET status='ordered',supplier=?,
                ordered_by=?,eta=? WHERE id=?""",(supplier.strip(),user,eta.isoformat(),oid))
        elif action == 'cancel' and status == 'ordered':
            db.execute("UPDATE supply_orders SET status='cancelled',closed_by=? WHERE id=?",
                       (user,oid))
        elif action == 'receive' and status == 'ordered':
            if type(amount) is not int or not 0 < amount <= qty-received:
                raise ValueError("Số thực nhận vượt phần còn lại hoặc không hợp lệ")
            before = db.execute("""SELECT qty FROM operational_stock
                WHERE store_id=? AND product_id=?""",(store,pid)).fetchone()[0]
            db.execute("""UPDATE operational_stock SET qty=qty+?
                WHERE store_id=? AND product_id=?""",(amount,store,pid))
            db.execute("""INSERT INTO movements(kind,product_id,store_id,qty,status,
                created_by,approved_by,approved_at,before_qty,after_qty,note)
                VALUES('IN',?,?,?,'approved',?,?,CURRENT_TIMESTAMP,?,?,?)""",
                (pid,store,amount,user,user,before,before+amount,f"Nhận đơn #{oid}"))
            done = received+amount == qty
            db.execute("""UPDATE supply_orders SET received=received+?,status=?,
                closed_by=? WHERE id=?""",(amount,'received' if done else 'ordered',
                                           user if done else None,oid))
        else:
            raise ValueError("Trạng thái đơn không hợp lệ")
        sync(db,store,pid)


def reject(db,user,mid):
    with db:
        db.execute('BEGIN IMMEDIATE')
        manager(db,user)
        row = db.execute("""SELECT store_id,product_id,destination FROM movements
            WHERE id=? AND status='pending'""",(mid,)).fetchone()
        if not row:
            raise ValueError("Phiếu đã xử lý")
        db.execute("""UPDATE movements SET status='rejected',approved_by=?,
            approved_at=CURRENT_TIMESTAMP WHERE id=?""",(user,mid))
        sync(db,row[2] or row[0],row[1])
