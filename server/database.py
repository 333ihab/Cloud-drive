import sqlite3
import os

DB_NAME = "cloud.db"

def get_db():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    db = get_db()

    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password_hash BLOB,
            is_admin INTEGER DEFAULT 0
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            filename TEXT,
            version INTEGER,
            last_modified REAL,
            deleted INTEGER DEFAULT 0
        )
    """)

    db.commit()

def reset_db():
    if os.path.exists(DB_NAME):
        os.remove(DB_NAME)
