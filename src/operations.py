from src.replenishment import setup, sync
import hashlib,hmac,secrets

def hash_password(password):
    salt=secrets.token_hex(16); return salt+':'+hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),200000).hex()
def verify(password, encoded):
    salt,expected=encoded.split(':'); return hmac.compare_digest(expected,hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),200000).hex())
def initialize(con,snap):
    setup(con)
    con.executescript('''CREATE TABLE users(username TEXT PRIMARY KEY,password_hash TEXT NOT NULL,role TEXT CHECK(role IN ('manager','staff')),store_id TEXT,active INTEGER DEFAULT 1);
    CREATE TABLE operational_stock(product_id TEXT,store_id TEXT,qty INTEGER NOT NULL CHECK(qty>=0),PRIMARY KEY(product_id,store_id));
    CREATE TABLE movements(id INTEGER PRIMARY KEY,kind TEXT CHECK(kind IN ('IN','OUT','COUNT','TRANSFER')),product_id TEXT,store_id TEXT,destination TEXT,qty INTEGER CHECK(qty>=0),status TEXT DEFAULT 'pending',created_by TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP,approved_by TEXT,approved_at TEXT,before_qty INTEGER,after_qty INTEGER,note TEXT);''')
    con.executemany('INSERT INTO users(username,password_hash,role,store_id) VALUES(?,?,?,?)',[('manager',hash_password('Manager123!'),'manager',None),('staff',hash_password('Staff123!'),'staff','STR-1006')]);con.executemany('INSERT INTO operational_stock VALUES(?,?,?)',[(p,s,int(q)) for p,s,q in snap[['product_id','store_id','qty_clean']].itertuples(index=False,name=None)])
def auth(con,u,p):
    row=con.execute('SELECT username,password_hash,role,store_id FROM users WHERE username=? AND active=1',(u,)).fetchone(); return dict(username=row[0],role=row[2],store_id=row[3]) if row and verify(p,row[1]) else None
def actor(con,u):
    row=con.execute('SELECT role,store_id FROM users WHERE username=? AND active=1',(u,)).fetchone()
    if not row: raise ValueError('Tài khoản không hợp lệ')
    return row

def create(con,user,kind,p,s,qty,destination=None,note=''):
    role,assigned=actor(con,user)
    if role!='manager' and (s!=assigned or kind=='TRANSFER'): raise ValueError('Không có quyền')
    if kind not in ('IN','OUT','COUNT','TRANSFER') or qty<0 or int(qty)!=qty or (kind!='COUNT' and qty==0): raise ValueError('Số lượng/loại không hợp lệ')
    if not con.execute('SELECT 1 FROM products WHERE product_id=? AND active=1',(p,)).fetchone(): raise ValueError('SKU không hoạt động')
    if not con.execute('SELECT 1 FROM stores WHERE store_id=?',(s,)).fetchone(): raise ValueError('Kho không hợp lệ')
    if kind=='TRANSFER' and (s==destination or not con.execute('SELECT 1 FROM stores WHERE store_id=?',(destination,)).fetchone()): raise ValueError('Kho nhận không hợp lệ')
    with con:
        con.execute('INSERT INTO movements(kind,product_id,store_id,destination,qty,created_by,note) VALUES(?,?,?,?,?,?,?)',(kind,p,s,destination,qty,user,note))
        if kind in ('IN','TRANSFER'):
            sync(con,destination or s,p)
def approve(con,user,mid):
    if actor(con,user)[0]!='manager':raise ValueError('Chỉ quản lý được duyệt')
    with con:
        con.execute('BEGIN IMMEDIATE'); row=con.execute("SELECT kind,product_id,store_id,destination,qty FROM movements WHERE id=? AND status='pending'",(mid,)).fetchone()
        if not row: raise ValueError('Phiếu không còn chờ duyệt')
        kind,p,s,d,q=row; stock=con.execute('SELECT qty FROM operational_stock WHERE product_id=? AND store_id=?',(p,s)).fetchone(); before=stock[0] if stock else None
        if before is None and kind!='COUNT': raise ValueError('Tồn chưa biết, cần kiểm kê trước')
        after=q if kind=='COUNT' else before+q if kind=='IN' else before-q
        if after<0: raise ValueError('Không đủ hàng')
        if kind=='TRANSFER':
            dest=con.execute('SELECT qty FROM operational_stock WHERE product_id=? AND store_id=?',(p,d)).fetchone()
            if dest is None: raise ValueError('Kho nhận cần kiểm kê trước')
            con.execute('UPDATE operational_stock SET qty=? WHERE product_id=? AND store_id=?',(dest[0]+q,p,d))
        con.execute('INSERT INTO operational_stock VALUES(?,?,?) ON CONFLICT(product_id,store_id) DO UPDATE SET qty=excluded.qty',(p,s,after));con.execute("UPDATE movements SET status='approved',approved_by=?,approved_at=CURRENT_TIMESTAMP,before_qty=?,after_qty=? WHERE id=?",(user,before,after,mid))
        sync(con,s,p)
        if kind == 'TRANSFER':
            sync(con,d,p)
