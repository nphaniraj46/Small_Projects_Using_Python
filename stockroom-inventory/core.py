"""Inventory domain and SQLite persistence. A separate sample store per visitor."""
import re
import sqlite3
import time
from contextlib import closing

SAMPLE = [('KB-101','Mechanical keyboard',18),('MS-202','Wireless mouse',32),
          ('CB-303','USB-C cable',5),('HB-404','USB hub',0),
          ('ST-505','Laptop stand',12),('HP-606','Studio headphones',4)]
SCHEMA = """
CREATE TABLE IF NOT EXISTS stores (id TEXT PRIMARY KEY, touched INTEGER);
CREATE TABLE IF NOT EXISTS products (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 store TEXT REFERENCES stores(id) ON DELETE CASCADE,
 sku TEXT NOT NULL, name TEXT NOT NULL,
 stock INTEGER NOT NULL CHECK(stock BETWEEN 0 AND 1000000),
 UNIQUE(store,sku));
CREATE TABLE IF NOT EXISTS movements (
 id INTEGER PRIMARY KEY, store TEXT REFERENCES stores(id) ON DELETE CASCADE,
 product INTEGER, sku TEXT, delta INTEGER, balance INTEGER,
 reason TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS history ON movements(store,id);
"""

class Problem(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)

def label(value, limit=60):
    if not isinstance(value,str) or not 0 < len(value.strip()) <= limit or not value.isprintable():
        raise Problem(400, f'Enter printable text of 1 to {limit} characters.')
    return value.strip()

def number(value, minimum=0):
    if type(value) is not int or not minimum <= value <= 1000000:
        raise Problem(400,'Enter a whole number within the allowed range.')
    return value

class Inventory:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db:
            db.executescript(SCHEMA)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        return db

    @staticmethod
    def record(db, store, pid, delta, reason):
        db.execute("""INSERT INTO movements(store,product,sku,delta,balance,reason)
            SELECT store,id,sku,?,stock,? FROM products WHERE store=? AND id=?""",
            (delta,reason,store,pid))

    def request(self, store, method, path, data=None, query=None):
        if data is None:
            data = {}
        if not isinstance(data,dict):
            raise Problem(400,'A JSON object is required.')
        try:
            with closing(self.connect()) as db, db:
                db.execute('BEGIN IMMEDIATE')
                now = int(time.time())
                db.execute('DELETE FROM stores WHERE touched < ?', (now-86400,))
                reset = (method,path)==('POST','reset')
                if reset:
                    db.execute('DELETE FROM stores WHERE id=?',(store,))
                if db.execute('INSERT OR IGNORE INTO stores VALUES(?,?)',(store,now)).rowcount:
                    db.executemany('INSERT INTO products(store,sku,name,stock) VALUES(?,?,?,?)',
                                   [(store,*p) for p in SAMPLE])
                else:
                    db.execute('UPDATE stores SET touched=? WHERE id=?',(now,store))
                if reset:
                    return {'reset':True},200
                return self.route(db,store,method,path,data,query or {})
        except sqlite3.IntegrityError as exc:
            raise Problem(409,'That SKU already exists.') from exc
        except sqlite3.OperationalError as exc:
            raise Problem(503,'Database unavailable. Try again.') from exc

    def route(self, db, store, method, path, data, query):
        if path=='transactions' and method=='GET':
            rows=db.execute("""SELECT product,sku,delta,balance,reason,created FROM movements
                WHERE store=? ORDER BY id DESC LIMIT 50""",(store,))
            return [dict(r) for r in rows],200
        if path=='products' and method=='GET':
            q=query.get('q','').strip()[:80]
            condition={'all':'1','available':'stock>0','low':'stock BETWEEN 1 AND 5','out':'stock=0'}.get(query.get('status','all'))
            if not condition:
                raise Problem(400,'Unknown stock filter.')
            rows=db.execute("""SELECT id,sku,name,stock FROM products WHERE store=?
                AND instr(lower(sku||' '||name),lower(?))>0 AND """+condition+' ORDER BY id',(store,q))
            return [dict(r) for r in rows],200
        code=200
        if path=='products' and method=='POST':
            if data.keys()-{'sku','name','stock'}:
                raise Problem(400,'Unknown product field.')
            sku=label(data.get('sku'),24).upper()
            if not re.fullmatch('[A-Z0-9_-]+',sku):
                raise Problem(400,'Use letters, digits, underscore or hyphen for SKU.')
            name=label(data.get('name'))
            stock=number(data.get('stock',0))
            if db.execute('SELECT count(*) FROM products WHERE store=?',(store,)).fetchone()[0]>=100:
                raise Problem(409,'Demo limit is 100 products.')
            pid=db.execute('INSERT INTO products(store,sku,name,stock) VALUES(?,?,?,?)',
                           (store,sku,name,stock)).lastrowid
            self.record(db,store,pid,stock,'Opening stock')
            code=201
        else:
            match=re.fullmatch(r'products/([0-9]{1,18})(/stock)?',path)
            if not match:
                raise Problem(404,'Endpoint not found.')
            pid=int(match[1])
            row=db.execute('SELECT stock FROM products WHERE store=? AND id=?',(store,pid)).fetchone()
            if not row:
                raise Problem(404,'Product not found.')
            if match[2]:
                if method!='POST':
                    raise Problem(405,'Use POST to adjust stock.')
                if data.keys()-{'delta','reason'}:
                    raise Problem(400,'Unknown adjustment field.')
                delta=number(data.get('delta'),-1000000)
                if not delta:
                    raise Problem(400,'Adjustment cannot be zero.')
                if not 0<=row['stock']+delta<=1000000:
                    raise Problem(409,'Resulting stock must be between 0 and 1,000,000.')
                db.execute('UPDATE products SET stock=stock+? WHERE store=? AND id=?',(delta,store,pid))
                self.record(db,store,pid,delta,label(data.get('reason','Adjustment'),80))
            elif method=='PATCH':
                if set(data)!={'name'}:
                    raise Problem(400,'Only name can be edited. Use /stock for quantities.')
                db.execute('UPDATE products SET name=? WHERE store=? AND id=?',(label(data['name']),store,pid))
            elif method=='DELETE':
                if row['stock']:
                    raise Problem(409,'Remove all stock before deleting this product.')
                self.record(db,store,pid,0,'Product deleted')
                db.execute('DELETE FROM products WHERE store=? AND id=?',(store,pid))
                return {'deleted':pid},200
            elif method!='GET':
                raise Problem(405,'Unsupported method.')
        return dict(db.execute('SELECT id,sku,name,stock FROM products WHERE store=? AND id=?',(store,pid)).fetchone()),code
