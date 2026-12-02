"""Lưu trữ SQLite — mọi câu SQL đều dùng placeholder (?) để chống SQL injection."""
import sqlite3
import threading

from werkzeug.security import check_password_hash, generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL REFERENCES users(id),
    name TEXT NOT NULL,
    price REAL
);
"""


class Store:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.db.executescript(SCHEMA)

    def add_user(self, username, password):
        with self.lock, self.db:
            self.db.execute("INSERT OR IGNORE INTO users(username, pw_hash) VALUES (?, ?)",
                            (username, generate_password_hash(password)))

    def check_login(self, username, password):
        row = self.db.execute("SELECT id, pw_hash FROM users WHERE username = ?", (username,)).fetchone()
        return row["id"] if row and check_password_hash(row["pw_hash"], password) else None

    def create_item(self, owner_id, name, price=None):
        with self.lock, self.db:
            cur = self.db.execute("INSERT INTO items(owner_id, name, price) VALUES (?, ?, ?)",
                                  (owner_id, name, price))
        return self.get_item(cur.lastrowid)

    def get_item(self, item_id):
        row = self.db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        return dict(row) if row else None

    def list_items(self, owner_id):
        rows = self.db.execute("SELECT * FROM items WHERE owner_id = ? ORDER BY id", (owner_id,))
        return [dict(r) for r in rows]

    def update_item(self, item_id, fields):
        cols = {k: v for k, v in fields.items() if k in ("name", "price")}  # whitelist cột
        if cols:
            sets = ", ".join(f"{k} = ?" for k in cols)
            with self.lock, self.db:
                self.db.execute(f"UPDATE items SET {sets} WHERE id = ?", (*cols.values(), item_id))
        return self.get_item(item_id)

    def delete_item(self, item_id):
        with self.lock, self.db:
            self.db.execute("DELETE FROM items WHERE id = ?", (item_id,))
