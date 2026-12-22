import sqlite3
from datetime import date, datetime, timedelta
from typing import Any, Optional

from werkzeug.security import check_password_hash, generate_password_hash

from config import Config


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                currency TEXT NOT NULL DEFAULT 'د.ج',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'عام',
                is_pinned INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                tx_type TEXT NOT NULL CHECK (tx_type IN ('income', 'expense')),
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL DEFAULT 'عام',
                tx_date TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                event_date TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'شخصي',
                priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('high', 'medium', 'low')),
                is_recurring INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS api_settings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE,
                storage_mode TEXT NOT NULL DEFAULT 'local' CHECK (storage_mode IN ('local', 'api')),
                api_base_url TEXT NOT NULL DEFAULT '',
                api_key TEXT NOT NULL DEFAULT '',
                auth_header_name TEXT NOT NULL DEFAULT 'Authorization',
                auth_prefix TEXT NOT NULL DEFAULT 'Bearer',
                health_endpoint TEXT NOT NULL DEFAULT '/health',
                notes_endpoint TEXT NOT NULL DEFAULT '/notes',
                transactions_endpoint TEXT NOT NULL DEFAULT '/transactions',
                events_endpoint TEXT NOT NULL DEFAULT '/events',
                last_sync_at TEXT,
                last_sync_status TEXT,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def seed_demo_user_if_empty() -> None:
    """Create a starter demo account with realistic Arabic sample data when DB is brand new."""
    conn = get_connection()
    try:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count > 0:
            return
        now = _now_str()
        today = date.today()
        cur = conn.execute(
            """
            INSERT INTO users (full_name, username, email, password_hash, currency, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "أحمد بن علي",
                "demo",
                "demo@ironmemory.local",
                generate_password_hash("demo1234"),
                Config.DEFAULT_CURRENCY,
                now,
            ),
        )
        user_id = cur.lastrowid

        conn.execute(
            """
            INSERT INTO api_settings (user_id, storage_mode, updated_at)
            VALUES (?, 'local', ?)
            """,
            (user_id, now),
        )

        sample_notes = [
            (
                "خطة تطوير مشروع الذاكرة الحديدية",
                "التركيز هذا الأسبوع على تنظيم الملاحظات اليومية، مراجعة المصاريف في نهاية كل مساء، ومزامنة النسخة الاحتياطية مع قاعدة البيانات الخارجية.",
                "العمل",
                1,
            ),
            (
                "قائمة الكتب المقترحة للقراءة",
                "1. العادات الذرية\n2. التفكير السريع والبطيء\n3. إدارة الوقت والأولويات بذكاء.",
                "تعليم",
                0,
            ),
            (
                "تذكير بمشتريات المنزل",
                "قهوة، زيت زيتون، خبز تقليدي، خضروات موسمية، ومستلزمات المكتب.",
                "شخصي",
                0,
            ),
        ]
        for title, content, category, is_pinned in sample_notes:
            conn.execute(
                """
                INSERT INTO notes (user_id, title, content, category, is_pinned, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, title, content, category, is_pinned, now, now),
            )

        sample_transactions = [
            ("income", "الراتب الشهري", 85000.0, "راتب", (today - timedelta(days=5)).isoformat(), "تحويل بنكي شهري"),
            ("expense", "مشتريات البقالة الأسبوعية", 6400.0, "طعام", (today - timedelta(days=3)).isoformat(), "خضروات ومواد أساسية"),
            ("expense", "فاتورة الإنترنت", 2600.0, "فواتير", (today - timedelta(days=2)).isoformat(), "اشتراك الألياف البصرية"),
            ("income", "مشروع تصميم مستقل", 18000.0, "عمل حر", (today - timedelta(days=1)).isoformat(), "دفعة تطوير موقع"),
            ("expense", "مواصلات ووقود", 1800.0, "نقل", today.isoformat(), "تعبئة الوقود اليومية"),
            ("expense", "قهوة ولقاء عمل", 750.0, "طعام", today.isoformat(), "اجتماع مع عميل"),
        ]
        for tx_type, title, amount, category, tx_date, desc in sample_transactions:
            conn.execute(
                """
                INSERT INTO transactions (user_id, tx_type, title, amount, category, tx_date, description, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, tx_type, title, amount, category, tx_date, desc, now, now),
            )

        sample_events = [
            ("دفع فاتورة الكهرباء والغاز", (today + timedelta(days=3)).isoformat(), "فواتير", "high", 0, "التسديد قبل نهاية المهلة لتفادي الغرامة."),
            ("اجتماع مراجعة المشروع الفصلي", today.isoformat(), "عمل", "high", 0, "تجهيز تقرير الإنجاز والأرقام المالية."),
            ("تجديد اشتراك الاستضافة والنطاق", (today + timedelta(days=14)).isoformat(), "عمل", "medium", 1, "التحقق من صلاحية بطاقة الدفع."),
            ("عيد ميلاد الوالدة", (today + timedelta(days=42)).isoformat(), "عائلة", "high", 1, "تجهيز هدية مميزة وحجز العشاء."),
            ("فحص طبي دوري", (today - timedelta(days=2)).isoformat(), "صحة", "low", 0, "مراجعة نتائج التحاليل السابقة."),
        ]
        for title, ev_date, category, priority, recurring, ev_notes in sample_events:
            conn.execute(
                """
                INSERT INTO events (user_id, title, event_date, category, priority, is_recurring, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, title, ev_date, category, priority, recurring, ev_notes, now, now),
            )

        conn.commit()
    finally:
        conn.close()


# ---- User helpers ----

def create_user(full_name: str, username: str, email: str, password: str) -> Optional[int]:
    conn = get_connection()
    now = _now_str()
    try:
        cur = conn.execute(
            """
            INSERT INTO users (full_name, username, email, password_hash, currency, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (full_name.strip(), username.strip(), email.strip().lower(), generate_password_hash(password), Config.DEFAULT_CURRENCY, now),
        )
        user_id = cur.lastrowid
        conn.execute(
            "INSERT INTO api_settings (user_id, storage_mode, updated_at) VALUES (?, 'local', ?)",
            (user_id, now),
        )
        conn.commit()
        return user_id
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def authenticate_user(identifier: str, password: str) -> Optional[dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ? OR email = ?",
            (identifier.strip(), identifier.strip().lower()),
        ).fetchone()
        if row and check_password_hash(row["password_hash"], password):
            return dict(row)
        return None
    finally:
        conn.close()


def get_user_by_id(user_id: int) -> Optional[dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_user_currency(user_id: int, currency: str) -> None:
    conn = get_connection()
    try:
        conn.execute("UPDATE users SET currency = ? WHERE id = ?", (currency, user_id))
        conn.commit()
    finally:
        conn.close()


# ---- API Settings helpers ----

def get_api_settings(user_id: int) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM api_settings WHERE user_id = ?", (user_id,)).fetchone()
        if row:
            return dict(row)
        now = _now_str()
        conn.execute(
            "INSERT INTO api_settings (user_id, storage_mode, updated_at) VALUES (?, 'local', ?)",
            (user_id, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM api_settings WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


def save_api_settings(user_id: int, payload: dict[str, Any]) -> None:
    current = get_api_settings(user_id)
    api_key = payload.get("api_key", "")
    # Preserve existing key if the user left the password field blank unless explicitly cleared
    if not api_key and not payload.get("clear_api_key"):
        api_key = current["api_key"]
    elif payload.get("clear_api_key"):
        api_key = ""

    storage_mode = payload.get("storage_mode", "local")
    if storage_mode not in ("local", "api"):
        storage_mode = "local"

    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE api_settings
            SET storage_mode = ?,
                api_base_url = ?,
                api_key = ?,
                auth_header_name = ?,
                auth_prefix = ?,
                health_endpoint = ?,
                notes_endpoint = ?,
                transactions_endpoint = ?,
                events_endpoint = ?,
                updated_at = ?
            WHERE user_id = ?
            """,
            (
                storage_mode,
                payload.get("api_base_url", "").strip().rstrip("/"),
                api_key.strip(),
                (payload.get("auth_header_name", "Authorization").strip() or "Authorization"),
                payload.get("auth_prefix", "Bearer").strip(),
                _normalize_endpoint(payload.get("health_endpoint", "/health"), "/health"),
                _normalize_endpoint(payload.get("notes_endpoint", "/notes"), "/notes"),
                _normalize_endpoint(payload.get("transactions_endpoint", "/transactions"), "/transactions"),
                _normalize_endpoint(payload.get("events_endpoint", "/events"), "/events"),
                _now_str(),
                user_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def update_sync_status(user_id: int, status_text: str) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE api_settings SET last_sync_at = ?, last_sync_status = ?, updated_at = ? WHERE user_id = ?",
            (_now_str(), status_text, _now_str(), user_id),
        )
        conn.commit()
    finally:
        conn.close()


def _normalize_endpoint(value: str, fallback: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        return fallback
    if not cleaned.startswith("/"):
        cleaned = "/" + cleaned
    return cleaned


# ---- Notes CRUD ----

def list_notes(user_id: int, search: str = "", category: str = "") -> list[dict[str, Any]]:
    query = "SELECT * FROM notes WHERE user_id = ?"
    params: list[Any] = [user_id]
    if search.strip():
        like = f"%{search.strip()}%"
        query += " AND (title LIKE ? OR content LIKE ?)"
        params.extend([like, like])
    if category.strip():
        query += " AND category = ?"
        params.append(category.strip())
    query += " ORDER BY is_pinned DESC, updated_at DESC, id DESC"
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute(query, params).fetchall()]
    finally:
        conn.close()


def create_note(user_id: int, title: str, content: str, category: str, is_pinned: int = 0) -> int:
    now = _now_str()
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO notes (user_id, title, content, category, is_pinned, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, title.strip(), content.strip(), category.strip() or "عام", 1 if is_pinned else 0, now, now),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_note(user_id: int, note_id: int, title: str, content: str, category: str, is_pinned: int = 0) -> bool:
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            UPDATE notes
            SET title = ?, content = ?, category = ?, is_pinned = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (title.strip(), content.strip(), category.strip() or "عام", 1 if is_pinned else 0, _now_str(), note_id, user_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def toggle_note_pin(user_id: int, note_id: int) -> bool:
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            UPDATE notes
            SET is_pinned = CASE WHEN is_pinned = 1 THEN 0 ELSE 1 END,
                updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (_now_str(), note_id, user_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_note(user_id: int, note_id: int) -> bool:
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


# ---- Transactions CRUD ----

def list_transactions(
    user_id: int,
    tx_type: str = "",
    category: str = "",
    date_filter: str = "",
    month_filter: str = "",
    search: str = "",
) -> list[dict[str, Any]]:
    query = "SELECT * FROM transactions WHERE user_id = ?"
    params: list[Any] = [user_id]
    if tx_type in ("income", "expense"):
        query += " AND tx_type = ?"
        params.append(tx_type)
    if category.strip():
        query += " AND category = ?"
        params.append(category.strip())
    if date_filter.strip():
        query += " AND tx_date = ?"
        params.append(date_filter.strip())
    elif month_filter.strip():
        query += " AND tx_date LIKE ?"
        params.append(f"{month_filter.strip()}%")
    if search.strip():
        like = f"%{search.strip()}%"
        query += " AND (title LIKE ? OR description LIKE ?)"
        params.extend([like, like])
    query += " ORDER BY tx_date DESC, id DESC"
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute(query, params).fetchall()]
    finally:
        conn.close()


def create_transaction(
    user_id: int,
    tx_type: str,
    title: str,
    amount: float,
    category: str,
    tx_date: str,
    description: str = "",
) -> int:
    now = _now_str()
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO transactions (user_id, tx_type, title, amount, category, tx_date, description, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, tx_type, title.strip(), round(float(amount), 2), category.strip() or "عام", tx_date.strip(), description.strip(), now, now),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_transaction(
    user_id: int,
    tx_id: int,
    tx_type: str,
    title: str,
    amount: float,
    category: str,
    tx_date: str,
    description: str = "",
) -> bool:
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            UPDATE transactions
            SET tx_type = ?, title = ?, amount = ?, category = ?, tx_date = ?, description = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (tx_type, title.strip(), round(float(amount), 2), category.strip() or "عام", tx_date.strip(), description.strip(), _now_str(), tx_id, user_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_transaction(user_id: int, tx_id: int) -> bool:
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM transactions WHERE id = ? AND user_id = ?", (tx_id, user_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


# ---- Events CRUD ----

def list_events(user_id: int) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM events WHERE user_id = ? ORDER BY event_date ASC, id DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def create_event(
    user_id: int,
    title: str,
    event_date: str,
    category: str,
    priority: str,
    is_recurring: int = 0,
    notes: str = "",
) -> int:
    now = _now_str()
    if priority not in ("high", "medium", "low"):
        priority = "medium"
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO events (user_id, title, event_date, category, priority, is_recurring, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, title.strip(), event_date.strip(), category.strip() or "شخصي", priority, 1 if is_recurring else 0, notes.strip(), now, now),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_event(
    user_id: int,
    event_id: int,
    title: str,
    event_date: str,
    category: str,
    priority: str,
    is_recurring: int = 0,
    notes: str = "",
) -> bool:
    if priority not in ("high", "medium", "low"):
        priority = "medium"
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            UPDATE events
            SET title = ?, event_date = ?, category = ?, priority = ?, is_recurring = ?, notes = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (title.strip(), event_date.strip(), category.strip() or "شخصي", priority, 1 if is_recurring else 0, notes.strip(), _now_str(), event_id, user_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_event(user_id: int, event_id: int) -> bool:
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM events WHERE id = ? AND user_id = ?", (event_id, user_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def export_user_data(user_id: int) -> dict[str, Any]:
    return {
        "exported_at": _now_str(),
        "app": Config.APP_NAME,
        "notes": list_notes(user_id),
        "transactions": list_transactions(user_id),
        "events": list_events(user_id),
    }


def clear_and_import_user_data(user_id: int, data: dict[str, Any], replace: bool = False) -> dict[str, int]:
    """Import notes, transactions, and events into local SQLite database."""
    imported = {"notes": 0, "transactions": 0, "events": 0}
    now = _now_str()
    conn = get_connection()
    try:
        if replace:
            conn.execute("DELETE FROM notes WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM transactions WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM events WHERE user_id = ?", (user_id,))

        for item in data.get("notes", []) or []:
            title = str(item.get("title", "")).strip()
            content = str(item.get("content", "")).strip()
            if not title and not content:
                continue
            exists = conn.execute(
                "SELECT id FROM notes WHERE user_id = ? AND title = ? AND content = ?",
                (user_id, title or "بدون عنوان", content),
            ).fetchone()
            if not exists:
                conn.execute(
                    """
                    INSERT INTO notes (user_id, title, content, category, is_pinned, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        title or "بدون عنوان",
                        content,
                        str(item.get("category", "عام")).strip() or "عام",
                        1 if item.get("is_pinned") else 0,
                        str(item.get("created_at") or now),
                        str(item.get("updated_at") or now),
                    ),
                )
                imported["notes"] += 1

        for item in data.get("transactions", []) or []:
            title = str(item.get("title", "")).strip()
            tx_type = str(item.get("tx_type", "expense")).strip().lower()
            if tx_type not in ("income", "expense"):
                tx_type = "expense"
            try:
                amount = round(float(item.get("amount", 0)), 2)
            except (TypeError, ValueError):
                continue
            tx_date = str(item.get("tx_date", date.today().isoformat())).strip()
            if not title:
                continue
            exists = conn.execute(
                "SELECT id FROM transactions WHERE user_id = ? AND title = ? AND amount = ? AND tx_date = ? AND tx_type = ?",
                (user_id, title, amount, tx_date, tx_type),
            ).fetchone()
            if not exists:
                conn.execute(
                    """
                    INSERT INTO transactions (user_id, tx_type, title, amount, category, tx_date, description, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        tx_type,
                        title,
                        amount,
                        str(item.get("category", "عام")).strip() or "عام",
                        tx_date,
                        str(item.get("description", "")).strip(),
                        str(item.get("created_at") or now),
                        str(item.get("updated_at") or now),
                    ),
                )
                imported["transactions"] += 1

        for item in data.get("events", []) or []:
            title = str(item.get("title", "")).strip()
            event_date = str(item.get("event_date", "")).strip()
            if not title or not event_date:
                continue
            priority = str(item.get("priority", "medium")).strip().lower()
            if priority not in ("high", "medium", "low"):
                priority = "medium"
            exists = conn.execute(
                "SELECT id FROM events WHERE user_id = ? AND title = ? AND event_date = ?",
                (user_id, title, event_date),
            ).fetchone()
            if not exists:
                conn.execute(
                    """
                    INSERT INTO events (user_id, title, event_date, category, priority, is_recurring, notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        title,
                        event_date,
                        str(item.get("category", "شخصي")).strip() or "شخصي",
                        priority,
                        1 if item.get("is_recurring") else 0,
                        str(item.get("notes", "")).strip(),
                        str(item.get("created_at") or now),
                        str(item.get("updated_at") or now),
                    ),
                )
                imported["events"] += 1

        conn.commit()
    finally:
        conn.close()
    return imported
