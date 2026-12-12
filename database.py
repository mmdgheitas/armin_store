"""مدیریت اتصال دیتابیس SQLite با حالت WAL برای تحمل ترافیک بالا.

WAL (Write-Ahead Logging) به SQLite اجازه می‌دهد همزمان چند خواننده و یک
نویسنده داشته باشد؛ یعنی در لحظه ثبت سفارش، بقیه صفحات سایت بدون قفل
شدن کار می‌کنند و هیچ خریدی از دست نمی‌رود.
"""
import sqlite3
from pathlib import Path

from flask import current_app, g

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_db():
    """دریافت اتصال دیتابیس برای درخواست جاری (یک اتصال در هر درخواست)."""
    if "db" not in g:
        db_path = Path(current_app.config["DATABASE"])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        # تنظیمات مهم برای عملکرد و تحمل همزمانی
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA cache_size=-64000")  # کش ۶۴ مگابایت
        g.db = conn
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """ساخت جداول در صورت عدم وجود."""
    db_path = Path(current_app.config["DATABASE"])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
    finally:
        conn.close()
