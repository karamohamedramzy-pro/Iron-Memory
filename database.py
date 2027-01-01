# -*- coding: utf-8 -*-
"""طبقة قاعدة البيانات المحلية SQLite: الاتصال، إنشاء الجداول، الترحيل، وبذر الحساب التجريبي.
هذه هي الطبقة الوحيدة التي تعرف تفاصيل التخزين؛ بقية الوحدات تستعملها عبر دوالها."""

import os
import re
import secrets
import sqlite3
from datetime import date, timedelta

from flask import current_app, has_app_context
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATABASE = os.path.join(BASE_DIR, "data.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT UNIQUE NOT NULL,
    email         TEXT UNIQUE NOT NULL,
    phone         TEXT,
    password_hash TEXT NOT NULL,
    api_token     TEXT,
    google_sub    TEXT,
    created_at    TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title      TEXT NOT NULL,
    content    TEXT,
    category   TEXT DEFAULT 'عام',
    pinned     INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS note_shares (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    note_id           INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    owner_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    shared_with_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    permission        TEXT NOT NULL DEFAULT 'read'
                      CHECK (permission IN ('read', 'write')),
    created_at        TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (note_id, shared_with_id)
);

CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type        TEXT NOT NULL CHECK (type IN ('income', 'expense')),
    title       TEXT NOT NULL,
    amount      REAL NOT NULL,
    category    TEXT DEFAULT 'عام',
    date        TEXT NOT NULL,
    note        TEXT,
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS events (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title          TEXT NOT NULL,
    description    TEXT,
    event_date     TEXT NOT NULL,
    category       TEXT DEFAULT 'عام',
    remind_before  INTEGER DEFAULT 0,
    created_at     TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS display_media (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind          TEXT NOT NULL CHECK (kind IN ('image', 'video')),
    filename      TEXT NOT NULL,
    original_name TEXT DEFAULT '',
    sort_order    INTEGER DEFAULT 0,
    created_at    TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_display_media_user
    ON display_media(user_id, kind, sort_order);

CREATE TABLE IF NOT EXISTS display_settings (
    user_id          INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    mode             TEXT DEFAULT 'images' CHECK (mode IN ('images', 'video')),
    active_video_id  INTEGER,
    updated_at       TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tasks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    task_date  TEXT NOT NULL,
    text       TEXT NOT NULL,
    done       INTEGER DEFAULT 0 CHECK (done IN (0, 1)),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_tasks_user_date ON tasks(user_id, task_date, id);

CREATE TABLE IF NOT EXISTS sync_settings (
    user_id      INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    api_base_url TEXT DEFAULT '',
    api_endpoint TEXT DEFAULT '',
    api_key      TEXT DEFAULT '',
    enabled      INTEGER DEFAULT 0,
    last_sync_at TEXT,
    last_status  TEXT DEFAULT ''
);
"""


def resolve_db_path(db_path=None):
    if db_path:
        return db_path
    if has_app_context():
        return current_app.config.get("DATABASE", DEFAULT_DATABASE)
    return DEFAULT_DATABASE


def _pg_url(db_url=None):
    """رابط PostgreSQL/Supabase من المعامل الصريح أو الإعدادات أو البيئة."""
    if db_url:
        return db_url
    if has_app_context():
        url = current_app.config.get("DATABASE_URL", "")
        if url:
            return url
    return (os.environ.get("IRON_MEMORY_DATABASE_URL")
            or os.environ.get("DATABASE_URL") or "")


def is_postgres(db_url=None):
    return _pg_url(db_url).startswith(("postgres://", "postgresql://"))


class PgRow(dict):
    """صف PostgreSQL يدعم الوصول بالاسم وبالترتيب الرقمي مثل sqlite3.Row."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


_TABLES_WITH_ID = {"users", "notes", "note_shares", "transactions",
                   "events", "display_media", "tasks"}


def _pg_convert(sql):
    """ترجمة عناصر الاستفهام ? في SQL التطبيق إلى %s الخاصة بـ psycopg2."""
    return sql.replace("?", "%s")


def _pg_prepare(sql):
    """تكييف جملة تطبيق واحدة مع PostgreSQL؛ يعيد (الجملة، هل نعيد id)."""
    s = sql.strip().rstrip(";")
    if s.upper().startswith("INSERT OR IGNORE"):
        s = "INSERT" + s[len("INSERT OR IGNORE"):]
        s = s + " ON CONFLICT DO NOTHING"
    wants_id = False
    m = re.match(r"(?is)INSERT\s+INTO\s+(\w+)", s)
    if (m and m.group(1).lower() in _TABLES_WITH_ID
            and "RETURNING" not in s.upper() and "ON CONFLICT" not in s.upper()):
        s = s + " RETURNING id"
        wants_id = True
    return s, wants_id


class _PgResult:
    """غلاف نتيجة psycopg2 بواجهة sqlite3.Cursor نفسها (lastrowid/fetch*)."""

    def __init__(self, cur, first=None, has_first=False):
        self._cur = cur
        self._first = first
        self._has_first = has_first
        self.lastrowid = first.get("id") if has_first and first else None

    @property
    def rowcount(self):
        return self._cur.rowcount

    def fetchone(self):
        if self._has_first:
            self._has_first = False
            return self._first
        row = self._cur.fetchone()
        return PgRow(row) if row is not None else None

    def fetchall(self):
        rows = [PgRow(r) for r in self._cur.fetchall()]
        if self._has_first and self._first is not None:
            rows = [self._first] + rows
            self._has_first = False
        return rows

    def __iter__(self):
        return iter(self.fetchall())


class _PgConnection:
    """اتصال Supabase/PostgreSQL يترجم SQL التطبيق (SQLite) تلقائياً."""

    def __init__(self, url):
        import psycopg2
        self._conn = psycopg2.connect(url)

    def execute(self, sql, params=()):
        import psycopg2.extras
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        prepared, wants_id = _pg_prepare(sql)
        cur.execute(_pg_convert(prepared), tuple(params) if params else None)
        if wants_id:
            first = cur.fetchone()
            return _PgResult(cur, PgRow(first) if first else None, True)
        return _PgResult(cur)

    def executemany(self, sql, seq_params):
        import psycopg2.extras
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        prepared, _ = _pg_prepare(sql)
        cur.executemany(_pg_convert(prepared), list(seq_params))
        return _PgResult(cur)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def get_db(db_path=None, db_url=None):
    """فتح اتصال: PostgreSQL/Supabase عند ضبط DATABASE_URL، وإلا SQLite المحلية."""
    url = _pg_url(db_url)
    if url.startswith(("postgres://", "postgresql://")):
        return _PgConnection(url)
    conn = sqlite3.connect(resolve_db_path(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _migrate(conn):
    """ترحيل قواعد قديمة: إضافة عمود الهاتف وفهرس تفرده إن غابا."""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "phone" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN phone TEXT")
    if "google_sub" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN google_sub TEXT")
    try:
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_google_sub "
            "ON users(google_sub) WHERE google_sub IS NOT NULL"
        )
    except sqlite3.Error:
        pass
    try:
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_phone "
            "ON users(phone) WHERE phone IS NOT NULL"
        )
    except sqlite3.Error:
        pass
    conn.execute(
        "UPDATE users SET phone='0550000000' "
        "WHERE username='demo' AND (phone IS NULL OR phone='')"
    )


def _seed_demo(conn):
    """إنشاء الحساب التجريبي demo/123456 مع بيانات توضيحية أول مرة فقط."""
    count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    if count:
        return
    token = secrets.token_hex(16)
    cur = conn.execute(
        "INSERT INTO users (username, email, phone, password_hash, api_token) "
        "VALUES (?, ?, ?, ?, ?)",
        ("demo", "demo@ironmemory.local", "0550000000",
         generate_password_hash("123456"), token),
    )
    uid = cur.lastrowid
    today = date.today().isoformat()
    conn.execute(
        "INSERT INTO notes (user_id, title, content, category, pinned) VALUES (?,?,?,?,?)",
        (uid, "مرحباً بك في الذاكرة الحديدية",
         "هنا يمكنك تدوين ملاحظاتك المهمة، تتبع مصاريفك ومداخيلك اليومية، "
         "ومعرفة كم يوماً تبقى حتى أحداثك المهمة.",
         "ترحيب", 1),
    )
    conn.execute(
        "INSERT INTO transactions (user_id, type, title, amount, category, date, note) "
        "VALUES (?,?,?,?,?,?,?)",
        (uid, "income", "راتب شهري", 80000, "راتب", today, "دخل هذا الشهر"),
    )
    conn.execute(
        "INSERT INTO transactions (user_id, type, title, amount, category, date, note) "
        "VALUES (?,?,?,?,?,?,?)",
        (uid, "expense", "مواد غذائية", 4500, "طعام", today, "تسوق أسبوعي"),
    )
    soon = (date.today() + timedelta(days=12)).isoformat()
    conn.execute(
        "INSERT INTO events (user_id, title, description, event_date, category, remind_before) "
        "VALUES (?,?,?,?,?,?)",
        (uid, "موعد مهم - مثال",
         "غيّر هذا التاريخ من صفحة الأحداث وسترى العد التنازلي يتحدث تلقائياً.",
         soon, "شخصي", 2),
    )
    conn.execute("INSERT INTO sync_settings (user_id) VALUES (?)", (uid,))


def init_db(db_path=None, db_url=None):
    """إنشاء الجداول والترحيل والبذر (SQLite). آمنة للتكرار عند كل بدء تشغيل.

    في وضع PostgreSQL/Supabase لا تُنشأ الجداول من الكود: تُدار من Supabase
    SQL Editor (schema.supabase.sql) ولا يُبذَر أي مستخدم — وهنا نكتفي بفحص
    الاتصال فقط."""
    if is_postgres(db_url):
        conn = get_db(db_path, db_url)
        try:
            conn.execute("SELECT 1 AS ok").fetchone()
        finally:
            conn.close()
        return
    conn = get_db(db_path)
    try:
        conn.executescript(SCHEMA)
        _migrate(conn)
        _seed_demo(conn)
        conn.commit()
    finally:
        conn.close()
