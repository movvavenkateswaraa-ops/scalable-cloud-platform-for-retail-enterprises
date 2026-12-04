"""SQLite storage shared by all app instances. Each store's data is kept separate."""
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS stores (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY, store_id INTEGER NOT NULL REFERENCES stores(id),
    name TEXT NOT NULL, price REAL NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0));
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY, store_id INTEGER NOT NULL REFERENCES stores(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL, total REAL NOT NULL);
"""


class NotFound(Exception):
    pass


class OutOfStock(Exception):
    pass


class Database:
    def __init__(self, path="retail.db"):
        self.path = path
        with self._connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:  # commits on success, rolls back on error
                yield db
        finally:
            db.close()

    def _query(self, sql, args=()):
        with self._connect() as db:
            return [dict(row) for row in db.execute(sql, args)]

    def create_store(self, name):
        with self._connect() as db:
            cur = db.execute("INSERT INTO stores (name) VALUES (?)", (name,))
            return {"id": cur.lastrowid, "name": name}

    def stores(self):
        return self._query("SELECT * FROM stores")

    def require_store(self, store_id):
        if not self._query("SELECT 1 FROM stores WHERE id=?", (store_id,)):
            raise NotFound("store not found")

    def add_product(self, store_id, name, price, stock):
        self.require_store(store_id)
        with self._connect() as db:
            cur = db.execute(
                "INSERT INTO products (store_id, name, price, stock) VALUES (?,?,?,?)",
                (store_id, name, price, stock))
            return {"id": cur.lastrowid, "name": name, "price": price, "stock": stock}

    def products(self, store_id):
        self.require_store(store_id)
        return self._query("SELECT * FROM products WHERE store_id=?", (store_id,))

    def place_order(self, store_id, product_id, quantity):
        with self._connect() as db:
            # Single conditional update, so concurrent orders cannot oversell.
            cur = db.execute(
                "UPDATE products SET stock = stock - ? WHERE id=? AND store_id=? AND stock >= ?",
                (quantity, product_id, store_id, quantity))
            product = db.execute(
                "SELECT price FROM products WHERE id=? AND store_id=?",
                (product_id, store_id)).fetchone()
            if product is None:
                raise NotFound("product not found")
            if cur.rowcount == 0:
                raise OutOfStock("not enough stock")
            total = round(product["price"] * quantity, 2)
            cur = db.execute(
                "INSERT INTO orders (store_id, product_id, quantity, total) VALUES (?,?,?,?)",
                (store_id, product_id, quantity, total))
            return {"id": cur.lastrowid, "product_id": product_id,
                    "quantity": quantity, "total": total}

    def report(self, store_id):
        self.require_store(store_id)
        return self._query(
            "SELECT COUNT(*) AS orders, COALESCE(SUM(quantity),0) AS items_sold, "
            "ROUND(COALESCE(SUM(total),0),2) AS revenue FROM orders WHERE store_id=?",
            (store_id,))[0]
