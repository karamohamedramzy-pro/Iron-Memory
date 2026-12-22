# -*- coding: utf-8 -*-
"""
الذاكرة الحديدية - Iron Memory
تطبيق Flask لإدارة: الملاحظات + المصاريف والمداخيل اليومية + تذكيرات الأحداث المهمة
التخزين المحلي: SQLite
ربط خارجي: مزامنة عبر REST API (صفحة المزامنة الخارجية)
قوالب العرض: XHTML 1.0 Strict
"""

import io
import json
import os
import re
import secrets
import sqlite3
import urllib.error
import urllib.request
from datetime import date, datetime
from functools import wraps

from flask import (
    Flask, flash, jsonify, redirect, render_template, request,
    send_file, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "data.db")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "iron-memory-secret-key-change-me-2026")
try:
    app.json.ensure_ascii = False
except Exception:
    pass


# ---------------------------------------------------------------------------
# قاعدة البيانات المحلية (SQLite)
# ---------------------------------------------------------------------------
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT UNIQUE NOT NULL,
            email         TEXT UNIQUE NOT NULL,
            phone         TEXT,
            password_hash TEXT NOT NULL,
            api_token     TEXT,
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
    )
    conn.commit()

    # ترحيل (Migration) لقواعد البيانات القديمة: إضافة عمود الهاتف إن غاب
    cols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "phone" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN phone TEXT")
        conn.commit()
    try:
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_phone "
            "ON users(phone) WHERE phone IS NOT NULL"
        )
        conn.commit()
    except sqlite3.Error:
        pass
    # إعطاء الحساب التجريبي رقم هاتف افتراضي إن لم يكن له رقم بعد
    conn.execute(
        "UPDATE users SET phone='0550000000' "
        "WHERE username='demo' AND (phone IS NULL OR phone='')"
    )
    conn.commit()

    # إنشاء حساب تجريبي أول مرة (demo / 123456) مع بيانات توضيحية
    cur = conn.execute("SELECT COUNT(*) AS c FROM users")
    if cur.fetchone()["c"] == 0:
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
            "INSERT INTO transactions (user_id, type, title, amount, category, date, note) VALUES (?,?,?,?,?,?,?)",
            (uid, "income", "راتب شهري", 80000, "راتب", today, "دخل هذا الشهر"),
        )
        conn.execute(
            "INSERT INTO transactions (user_id, type, title, amount, category, date, note) VALUES (?,?,?,?,?,?,?)",
            (uid, "expense", "مواد غذائية", 4500, "طعام", today, "تسوق أسبوعي"),
        )
        # حدث بعد 12 يوماً من اليوم لعرض العد التنازلي
        from datetime import timedelta
        soon = (date.today() + timedelta(days=12)).isoformat()
        conn.execute(
            "INSERT INTO events (user_id, title, description, event_date, category, remind_before) VALUES (?,?,?,?,?,?)",
            (uid, "موعد مهم - مثال", "غيّر هذا التاريخ من صفحة الأحداث وسترى العد التنازلي يتحدث تلقائياً.",
             soon, "شخصي", 2),
        )
        conn.execute(
            "INSERT INTO sync_settings (user_id) VALUES (?)", (uid,)
        )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# أدوات مساعدة
# ---------------------------------------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("يرجى تسجيل الدخول أولاً.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def current_user_id():
    return session.get("user_id")


def normalize_phone(raw):
    """توحيد صيغة رقم الهاتف: إزالة المسافات والرموز،
    وتحويل البادئة الدولية الجزائرية +213 / 00213 إلى 0."""
    s = re.sub(r"[\s\-().]", "", str(raw or "").strip())
    if s.startswith("+213"):
        s = "0" + s[4:]
    elif s.startswith("00213"):
        s = "0" + s[5:]
    elif s.startswith("213") and len(s) == 12:
        s = "0" + s[3:]
    return s


def is_valid_phone(normalized):
    """رقم محلي من 10 أرقام يبدأ بـ 0، أو رقم دولي بصيغة + وأرقام."""
    if re.fullmatch(r"0\d{9}", normalized or ""):
        return True
    return bool(re.fullmatch(r"\+\d{9,14}", normalized or ""))


def get_note_access(conn, note_id, user_id):
    """إرجاع (note_dict, access) حيث access = owner | write | read | None."""
    row = conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    if not row:
        return None, None
    note = dict(row)
    if note["user_id"] == user_id:
        return note, "owner"
    share = conn.execute(
        "SELECT permission FROM note_shares WHERE note_id=? AND shared_with_id=?",
        (note_id, user_id),
    ).fetchone()
    if share:
        return note, share["permission"]
    return note, None


def days_remaining(event_date_str):
    """حساب عدد الأيام المتبقية حتى تاريخ الحدث."""
    try:
        d = datetime.strptime(event_date_str[:10], "%Y-%m-%d").date()
    except Exception:
        return None, ""
    diff = (d - date.today()).days
    if diff > 1:
        label = f"يتبقى {diff} يوم"
    elif diff == 1:
        label = "يتبقى يوم واحد (غداً)"
    elif diff == 0:
        label = "اليوم! الحدث اليوم"
    elif diff == -1:
        label = "فات منذ يوم واحد"
    else:
        label = f"فات منذ {-diff} يوم"
    return diff, label


def collect_user_data(user_id):
    """جمع كل بيانات المستخدم بصيغة JSON للمزامنة / التصدير."""
    conn = get_db()
    data = {
        "app": "iron-memory",
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "notes": [dict(r) for r in conn.execute(
            "SELECT title, content, category, pinned, created_at, updated_at "
            "FROM notes WHERE user_id=? ORDER BY pinned DESC, updated_at DESC", (user_id,))],
        "transactions": [dict(r) for r in conn.execute(
            "SELECT type, title, amount, category, date, note, created_at "
            "FROM transactions WHERE user_id=? ORDER BY date DESC, id DESC", (user_id,))],
        "events": [dict(r) for r in conn.execute(
            "SELECT title, description, event_date, category, remind_before, created_at "
            "FROM events WHERE user_id=? ORDER BY event_date ASC", (user_id,))],
    }
    conn.close()
    return data


def import_data(user_id, data):
    """استيراد بيانات JSON (من ملف أو من API خارجي) إلى القاعدة المحلية."""
    counts = {"notes": 0, "transactions": 0, "events": 0}
    if not isinstance(data, dict):
        return counts
    conn = get_db()
    for n in data.get("notes", []) or []:
        if isinstance(n, dict) and n.get("title"):
            conn.execute(
                "INSERT INTO notes (user_id, title, content, category, pinned) VALUES (?,?,?,?,?)",
                (user_id, str(n["title"])[:200], str(n.get("content", "")),
                 str(n.get("category", "عام")), 1 if n.get("pinned") else 0),
            )
            counts["notes"] += 1
    for t in data.get("transactions", []) or []:
        if isinstance(t, dict) and t.get("title") and t.get("amount") is not None:
            typ = "income" if t.get("type") == "income" else "expense"
            conn.execute(
                "INSERT INTO transactions (user_id, type, title, amount, category, date, note) "
                "VALUES (?,?,?,?,?,?,?)",
                (user_id, typ, str(t["title"])[:200], float(t["amount"]),
                 str(t.get("category", "عام")), str(t.get("date") or date.today().isoformat())[:10],
                 str(t.get("note", ""))),
            )
            counts["transactions"] += 1
    for e in data.get("events", []) or []:
        if isinstance(e, dict) and e.get("title") and e.get("event_date"):
            conn.execute(
                "INSERT INTO events (user_id, title, description, event_date, category, remind_before) "
                "VALUES (?,?,?,?,?,?)",
                (user_id, str(e["title"])[:200], str(e.get("description", "")),
                 str(e["event_date"])[:10], str(e.get("category", "عام")),
                 int(e.get("remind_before", 0) or 0)),
            )
            counts["events"] += 1
    conn.commit()
    conn.close()
    return counts


def external_headers(api_key):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        headers["X-API-Key"] = api_key
    return headers


def full_api_url(base, endpoint):
    base = (base or "").strip().rstrip("/")
    endpoint = (endpoint or "").strip()
    if endpoint.startswith("http"):
        return endpoint
    if endpoint:
        return base + (endpoint if endpoint.startswith("/") else "/" + endpoint)
    return base


def save_sync_status(user_id, status):
    conn = get_db()
    conn.execute(
        "UPDATE sync_settings SET last_sync_at=?, last_status=? WHERE user_id=?",
        (datetime.now().isoformat(timespec="seconds"), status, user_id),
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# صفحات المصادقة: تسجيل الدخول وإنشاء حساب
# ---------------------------------------------------------------------------
@app.route("/")
@login_required
def dashboard():
    uid = current_user_id()
    conn = get_db()
    today = date.today().isoformat()
    month_prefix = today[:7]  # YYYY-MM

    def total(sql, params):
        row = conn.execute(sql, params).fetchone()
        return row[0] if row and row[0] is not None else 0

    stats = {
        "notes_count": total("SELECT COUNT(*) FROM notes WHERE user_id=?", (uid,)),
        "today_income": total(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='income' AND date=?",
            (uid, today)),
        "today_expense": total(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='expense' AND date=?",
            (uid, today)),
        "month_income": total(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='income' AND substr(date,1,7)=?",
            (uid, month_prefix)),
        "month_expense": total(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='expense' AND substr(date,1,7)=?",
            (uid, month_prefix)),
        "events_count": total("SELECT COUNT(*) FROM events WHERE user_id=?", (uid,)),
    }
    stats["balance"] = stats["month_income"] - stats["month_expense"]
    stats["today_balance"] = stats["today_income"] - stats["today_expense"]

    upcoming = [dict(r) for r in conn.execute(
        "SELECT * FROM events WHERE user_id=? AND date(event_date) >= date('now') "
        "ORDER BY event_date ASC LIMIT 3", (uid,))]
    for ev in upcoming:
        ev["days"], ev["days_label"] = days_remaining(ev["event_date"])

    recent_tx = [dict(r) for r in conn.execute(
        "SELECT * FROM transactions WHERE user_id=? ORDER BY date DESC, id DESC LIMIT 5", (uid,))]
    conn.close()
    return render_template("dashboard.html", stats=stats, upcoming=upcoming,
                           recent_tx=recent_tx, today=date.today())


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = normalize_phone(request.form.get("phone", ""))
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not username or not email or not phone or not password:
            flash("يرجى ملء جميع الحقول بما فيها رقم الهاتف.", "error")
            return redirect(url_for("register"))
        if not is_valid_phone(phone):
            flash("رقم الهاتف غير صحيح. أدخل رقماً من 10 أرقام مثل 0551234567.", "error")
            return redirect(url_for("register"))
        if password != confirm:
            flash("كلمتا المرور غير متطابقتين.", "error")
            return redirect(url_for("register"))
        if len(password) < 6:
            flash("كلمة المرور يجب أن تكون 6 أحرف على الأقل.", "error")
            return redirect(url_for("register"))

        conn = get_db()
        exists = conn.execute(
            "SELECT id FROM users WHERE username=? OR email=? OR phone=?",
            (username, email, phone),
        ).fetchone()
        if exists:
            conn.close()
            flash("اسم المستخدم أو البريد الإلكتروني أو رقم الهاتف مستعمل من قبل.", "error")
            return redirect(url_for("register"))

        token = secrets.token_hex(16)
        cur = conn.execute(
            "INSERT INTO users (username, email, phone, password_hash, api_token) "
            "VALUES (?,?,?,?,?)",
            (username, email, phone, generate_password_hash(password), token),
        )
        uid = cur.lastrowid
        conn.execute("INSERT INTO sync_settings (user_id) VALUES (?)", (uid,))
        conn.commit()
        conn.close()

        session["user_id"] = uid
        session["username"] = username
        flash("تم إنشاء حسابك بنجاح. مرحباً بك في الذاكرة الحديدية.", "success")
        return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username=? OR email=? OR phone=?",
            (username, username.lower(), normalize_phone(username)),
        ).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash("تم تسجيل الدخول بنجاح.", "success")
            return redirect(url_for("dashboard"))
        flash("بيانات الدخول غير صحيحة. تحقق من اسم المستخدم وكلمة المرور.", "error")
        return redirect(url_for("login"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("تم تسجيل الخروج.", "success")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# الجزء الأول: الملاحظات (إضافة / تعديل / حذف)
# ---------------------------------------------------------------------------
@app.route("/notes")
@login_required
def notes():
    uid = current_user_id()
    q = request.args.get("q", "").strip()
    edit_id = request.args.get("edit", type=int)
    conn = get_db()

    # ملاحظاتي + الملاحظات المشتركة معي (قراءة فقط أو قراءة وكتابة)
    if q:
        rows = [dict(r) for r in conn.execute(
            "SELECT n.*, s.permission AS shared_permission, u.username AS owner_username "
            "FROM notes n "
            "LEFT JOIN note_shares s ON s.note_id=n.id AND s.shared_with_id=? "
            "LEFT JOIN users u ON u.id=n.user_id "
            "WHERE (n.user_id=? OR s.id IS NOT NULL) "
            "AND (n.title LIKE ? OR n.content LIKE ?) "
            "ORDER BY n.pinned DESC, n.updated_at DESC",
            (uid, uid, f"%{q}%", f"%{q}%"))]
    else:
        rows = [dict(r) for r in conn.execute(
            "SELECT n.*, s.permission AS shared_permission, u.username AS owner_username "
            "FROM notes n "
            "LEFT JOIN note_shares s ON s.note_id=n.id AND s.shared_with_id=? "
            "LEFT JOIN users u ON u.id=n.user_id "
            "WHERE (n.user_id=? OR s.id IS NOT NULL) "
            "ORDER BY n.pinned DESC, n.updated_at DESC",
            (uid, uid))]

    for note in rows:
        if note["user_id"] == uid:
            note["access"] = "owner"
        else:
            note["access"] = note.get("shared_permission") or "read"
        note["shared_with_me"] = note["user_id"] != uid
        note["editable"] = note["access"] in ("owner", "write")
        # الأشخاص الذين شاركتُ معهم هذه الملاحظة (تظهر للمالك فقط)
        if note["access"] == "owner":
            note["shares"] = [dict(r) for r in conn.execute(
                "SELECT s.id AS share_id, s.permission, u.username AS shared_username, "
                "u.phone AS shared_phone "
                "FROM note_shares s JOIN users u ON u.id=s.shared_with_id "
                "WHERE s.note_id=? ORDER BY s.created_at ASC", (note["id"],))]
        else:
            note["shares"] = []

    editing = None
    if edit_id:
        note_obj, access = get_note_access(conn, edit_id, uid)
        if access in ("owner", "write"):
            editing = note_obj
        elif access == "read":
            flash("هذه الملاحظة مشتركة معك للقراءة فقط، لا يمكنك تعديلها.", "error")
        elif note_obj:
            flash("لا يمكنك الوصول إلى هذه الملاحظة.", "error")
    conn.close()
    return render_template("notes.html", notes=rows, editing=editing, q=q)


@app.route("/notes/save", methods=["POST"])
@login_required
def notes_save():
    uid = current_user_id()
    note_id = request.form.get("id", type=int)
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    category = request.form.get("category", "عام").strip() or "عام"
    pinned = 1 if request.form.get("pinned") else 0
    if not title:
        flash("عنوان الملاحظة مطلوب.", "error")
        return redirect(url_for("notes"))
    conn = get_db()
    if note_id:
        _note, access = get_note_access(conn, note_id, uid)
        if access not in ("owner", "write"):
            conn.close()
            flash("لا يمكنك تعديل هذه الملاحظة. "
                  "التعديل مسموح فقط للمالك أو لمن شُركت معه بصلاحية القراءة والكتابة.",
                  "error")
            return redirect(url_for("notes"))
        conn.execute(
            "UPDATE notes SET title=?, content=?, category=?, pinned=?, updated_at=CURRENT_TIMESTAMP "
            "WHERE id=?",
            (title, content, category, pinned, note_id),
        )
        flash("تم تعديل الملاحظة بنجاح.", "success")
    else:
        conn.execute(
            "INSERT INTO notes (user_id, title, content, category, pinned) VALUES (?,?,?,?,?)",
            (uid, title, content, category, pinned),
        )
        flash("تمت إضافة الملاحظة بنجاح.", "success")
    conn.commit()
    conn.close()
    return redirect(url_for("notes"))


@app.route("/notes/delete/<int:note_id>", methods=["POST"])
@login_required
def notes_delete(note_id):
    uid = current_user_id()
    conn = get_db()
    _note, access = get_note_access(conn, note_id, uid)
    if access != "owner":
        conn.close()
        flash("لا يمكنك حذف هذه الملاحظة، الحذف لصاحب الملاحظة فقط.", "error")
        return redirect(url_for("notes"))
    conn.execute("DELETE FROM notes WHERE id=? AND user_id=?", (note_id, uid))
    conn.commit()
    conn.close()
    flash("تم حذف الملاحظة.", "success")
    return redirect(url_for("notes"))


@app.route("/notes/<int:note_id>/share", methods=["POST"])
@login_required
def notes_share(note_id):
    """مشاركة ملاحظة مع مستخدم آخر عبر رقم هاتفه (قراءة فقط أو قراءة وكتابة)."""
    uid = current_user_id()
    phone = normalize_phone(request.form.get("phone", ""))
    permission = request.form.get("permission", "read")
    if permission not in ("read", "write"):
        permission = "read"
    if not is_valid_phone(phone):
        flash("رقم الهاتف غير صحيح. أدخل رقماً من 10 أرقام مثل 0551234567.", "error")
        return redirect(url_for("notes"))
    conn = get_db()
    _note, access = get_note_access(conn, note_id, uid)
    if access != "owner":
        conn.close()
        flash("يمكن لصاحب الملاحظة فقط مشاركتها مع الآخرين.", "error")
        return redirect(url_for("notes"))
    recipient = conn.execute(
        "SELECT id, username FROM users WHERE phone=?", (phone,)
    ).fetchone()
    if not recipient:
        conn.close()
        flash("لا يوجد أي مستخدم مسجل بهذا الرقم. "
              "تأكد من رقم الهاتف ومن أن الشخص أنشأ حسابه أولاً.", "error")
        return redirect(url_for("notes"))
    if recipient["id"] == uid:
        conn.close()
        flash("هذه ملاحظتك أصلاً، لا يمكنك مشاركتها مع نفسك.", "error")
        return redirect(url_for("notes"))
    conn.execute(
        "INSERT INTO note_shares (note_id, owner_id, shared_with_id, permission) "
        "VALUES (?,?,?,?) "
        "ON CONFLICT(note_id, shared_with_id) DO UPDATE SET permission=excluded.permission",
        (note_id, uid, recipient["id"], permission),
    )
    conn.commit()
    conn.close()
    perm_label = "قراءة وكتابة" if permission == "write" else "قراءة فقط"
    flash(f"تمت مشاركة الملاحظة مع {recipient['username']} "
          f"({phone}) بصلاحية: {perm_label}.", "success")
    return redirect(url_for("notes"))


@app.route("/notes/<int:note_id>/unshare/<int:share_id>", methods=["POST"])
@login_required
def notes_unshare(note_id, share_id):
    """إلغاء مشاركة ملاحظة مع شخص (لصاحب الملاحظة فقط)."""
    uid = current_user_id()
    conn = get_db()
    _note, access = get_note_access(conn, note_id, uid)
    if access != "owner":
        conn.close()
        flash("يمكن لصاحب الملاحظة فقط إلغاء المشاركة.", "error")
        return redirect(url_for("notes"))
    conn.execute(
        "DELETE FROM note_shares WHERE id=? AND note_id=? AND owner_id=?",
        (share_id, note_id, uid),
    )
    conn.commit()
    conn.close()
    flash("تم إلغاء المشاركة مع هذا الشخص.", "success")
    return redirect(url_for("notes"))


# ---------------------------------------------------------------------------
# الجزء الثاني: المصاريف والمداخيل اليومية (إضافة / تعديل / حذف)
# ---------------------------------------------------------------------------
@app.route("/finances")
@login_required
def finances():
    uid = current_user_id()
    type_filter = request.args.get("type", "all")
    edit_id = request.args.get("edit", type=int)
    conn = get_db()

    where = "user_id=?"
    params = [uid]
    if type_filter in ("income", "expense"):
        where += " AND type=?"
        params.append(type_filter)
    rows = [dict(r) for r in conn.execute(
        f"SELECT * FROM transactions WHERE {where} ORDER BY date DESC, id DESC", params)]

    today = date.today().isoformat()
    today_income = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='income' AND date=?",
        (uid, today)).fetchone()[0]
    today_expense = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='expense' AND date=?",
        (uid, today)).fetchone()[0]
    month_income = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='income' AND substr(date,1,7)=?",
        (uid, today[:7])).fetchone()[0]
    month_expense = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='expense' AND substr(date,1,7)=?",
        (uid, today[:7])).fetchone()[0]

    editing = None
    if edit_id:
        row = conn.execute(
            "SELECT * FROM transactions WHERE id=? AND user_id=?", (edit_id, uid)).fetchone()
        editing = dict(row) if row else None
    conn.close()
    summary = {
        "today_income": today_income, "today_expense": today_expense,
        "today_balance": today_income - today_expense,
        "month_income": month_income, "month_expense": month_expense,
        "month_balance": month_income - month_expense,
    }
    return render_template("finances.html", transactions=rows, editing=editing,
                           summary=summary, type_filter=type_filter, today=today)


@app.route("/finances/save", methods=["POST"])
@login_required
def finances_save():
    uid = current_user_id()
    tx_id = request.form.get("id", type=int)
    typ = request.form.get("type", "expense")
    if typ not in ("income", "expense"):
        typ = "expense"
    title = request.form.get("title", "").strip()
    amount_raw = request.form.get("amount", "").strip()
    category = request.form.get("category", "عام").strip() or "عام"
    tx_date = request.form.get("date", "").strip() or date.today().isoformat()
    note = request.form.get("note", "").strip()
    try:
        amount = float(amount_raw)
        if amount < 0:
            amount = abs(amount)
    except (TypeError, ValueError):
        flash("المبلغ غير صحيح. أدخل رقماً صحيحاً.", "error")
        return redirect(url_for("finances"))
    if not title:
        flash("عنوان الحركة المالية مطلوب.", "error")
        return redirect(url_for("finances"))
    conn = get_db()
    if tx_id:
        conn.execute(
            "UPDATE transactions SET type=?, title=?, amount=?, category=?, date=?, note=? "
            "WHERE id=? AND user_id=?",
            (typ, title, amount, category, tx_date, note, tx_id, uid),
        )
        flash("تم تعديل الحركة المالية بنجاح.", "success")
    else:
        conn.execute(
            "INSERT INTO transactions (user_id, type, title, amount, category, date, note) "
            "VALUES (?,?,?,?,?,?,?)",
            (uid, typ, title, amount, category, tx_date, note),
        )
        flash("تمت إضافة الحركة المالية بنجاح.", "success")
    conn.commit()
    conn.close()
    return redirect(url_for("finances"))


@app.route("/finances/delete/<int:tx_id>", methods=["POST"])
@login_required
def finances_delete(tx_id):
    conn = get_db()
    conn.execute("DELETE FROM transactions WHERE id=? AND user_id=?",
                 (tx_id, current_user_id()))
    conn.commit()
    conn.close()
    flash("تم حذف الحركة المالية.", "success")
    return redirect(url_for("finances"))


# ---------------------------------------------------------------------------
# الجزء الثالث: تواريخ وأحداث مهمة + العد التنازلي (إضافة / تعديل / حذف)
# ---------------------------------------------------------------------------
@app.route("/events")
@login_required
def events():
    uid = current_user_id()
    edit_id = request.args.get("edit", type=int)
    conn = get_db()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM events WHERE user_id=? ORDER BY event_date ASC", (uid,))]
    editing = None
    if edit_id:
        row = conn.execute(
            "SELECT * FROM events WHERE id=? AND user_id=?", (edit_id, uid)).fetchone()
        editing = dict(row) if row else None
    conn.close()
    for ev in rows:
        ev["days"], ev["days_label"] = days_remaining(ev["event_date"])
    return render_template("events.html", events=rows, editing=editing, today=date.today())


@app.route("/events/save", methods=["POST"])
@login_required
def events_save():
    uid = current_user_id()
    event_id = request.form.get("id", type=int)
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    event_date = request.form.get("event_date", "").strip()
    category = request.form.get("category", "عام").strip() or "عام"
    try:
        remind_before = int(request.form.get("remind_before", 0) or 0)
    except ValueError:
        remind_before = 0
    if not title or not event_date:
        flash("عنوان الحدث وتاريخه مطلوبان.", "error")
        return redirect(url_for("events"))
    conn = get_db()
    if event_id:
        conn.execute(
            "UPDATE events SET title=?, description=?, event_date=?, category=?, remind_before=? "
            "WHERE id=? AND user_id=?",
            (title, description, event_date, category, remind_before, event_id, uid),
        )
        flash("تم تعديل الحدث بنجاح.", "success")
    else:
        conn.execute(
            "INSERT INTO events (user_id, title, description, event_date, category, remind_before) "
            "VALUES (?,?,?,?,?,?)",
            (uid, title, description, event_date, category, remind_before),
        )
        flash("تمت إضافة الحدث بنجاح.", "success")
    conn.commit()
    conn.close()
    return redirect(url_for("events"))


@app.route("/events/delete/<int:event_id>", methods=["POST"])
@login_required
def events_delete(event_id):
    conn = get_db()
    conn.execute("DELETE FROM events WHERE id=? AND user_id=?",
                 (event_id, current_user_id()))
    conn.commit()
    conn.close()
    flash("تم حذف الحدث.", "success")
    return redirect(url_for("events"))


# ---------------------------------------------------------------------------
# الصفحة الثانية: الربط مع قاعدة بيانات خارجية باستعمال API
# ---------------------------------------------------------------------------
@app.route("/sync")
@login_required
def sync_page():
    uid = current_user_id()
    conn = get_db()
    settings = conn.execute(
        "SELECT * FROM sync_settings WHERE user_id=?", (uid,)).fetchone()
    user = conn.execute("SELECT api_token FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    if not settings:
        settings = {"api_base_url": "", "api_endpoint": "", "api_key": "",
                    "enabled": 0, "last_sync_at": None, "last_status": ""}
    return render_template("sync.html", settings=dict(settings),
                           api_token=user["api_token"] if user else "")


@app.route("/sync/settings", methods=["POST"])
@login_required
def sync_settings_save():
    uid = current_user_id()
    base = request.form.get("api_base_url", "").strip()
    endpoint = request.form.get("api_endpoint", "").strip()
    api_key = request.form.get("api_key", "").strip()
    enabled = 1 if request.form.get("enabled") else 0
    conn = get_db()
    conn.execute(
        "INSERT INTO sync_settings (user_id, api_base_url, api_endpoint, api_key, enabled) "
        "VALUES (?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET "
        "api_base_url=excluded.api_base_url, api_endpoint=excluded.api_endpoint, "
        "api_key=excluded.api_key, enabled=excluded.enabled",
        (uid, base, endpoint, api_key, enabled),
    )
    conn.commit()
    conn.close()
    flash("تم حفظ إعدادات المزامنة الخارجية.", "success")
    return redirect(url_for("sync_page"))


@app.route("/sync/test", methods=["POST"])
@login_required
def sync_test():
    uid = current_user_id()
    conn = get_db()
    s = conn.execute("SELECT * FROM sync_settings WHERE user_id=?", (uid,)).fetchone()
    conn.close()
    url = full_api_url(s["api_base_url"], s["api_endpoint"]) if s else ""
    if not url:
        flash("لم يتم إدخال رابط الـ API بعد. احفظ الإعدادات أولاً.", "error")
        return redirect(url_for("sync_page"))
    try:
        req = urllib.request.Request(url, headers=external_headers(s["api_key"]), method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            status = f"الاتصال ناجح (HTTP {resp.status})"
            save_sync_status(uid, status)
            flash(status + " — الخادم الخارجي يستجيب.", "success")
    except Exception as exc:
        status = f"فشل الاتصال: {exc}"
        save_sync_status(uid, status)
        flash(status, "error")
    return redirect(url_for("sync_page"))


@app.route("/sync/push", methods=["POST"])
@login_required
def sync_push():
    """إرسال بياناتنا المحلية إلى قاعدة البيانات الخارجية عبر POST JSON."""
    uid = current_user_id()
    conn = get_db()
    s = conn.execute("SELECT * FROM sync_settings WHERE user_id=?", (uid,)).fetchone()
    conn.close()
    url = full_api_url(s["api_base_url"], s["api_endpoint"]) if s else ""
    if not url:
        flash("حدد رابط الـ API في الإعدادات أولاً ثم احفظه.", "error")
        return redirect(url_for("sync_page"))
    payload = json.dumps(collect_user_data(uid), ensure_ascii=False).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=payload,
                                     headers=external_headers(s["api_key"]), method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8", "ignore")[:200]
            status = f"تم الإرسال بنجاح (HTTP {resp.status})"
            save_sync_status(uid, status)
            flash(status + ". " + body, "success")
    except urllib.error.HTTPError as exc:
        save_sync_status(uid, f"خطأ HTTP {exc.code}")
        flash(f"رفض الخادم الخارجي البيانات (HTTP {exc.code}). تأكد من الرابط ومفتاح API.", "error")
    except Exception as exc:
        save_sync_status(uid, f"فشل الإرسال: {exc}")
        flash(f"تعذر الاتصال بالخادم الخارجي: {exc}", "error")
    return redirect(url_for("sync_page"))


@app.route("/sync/pull", methods=["POST"])
@login_required
def sync_pull():
    """جلب البيانات من الـ API الخارجي (GET) واستيرادها محلياً."""
    uid = current_user_id()
    conn = get_db()
    s = conn.execute("SELECT * FROM sync_settings WHERE user_id=?", (uid,)).fetchone()
    conn.close()
    url = full_api_url(s["api_base_url"], s["api_endpoint"]) if s else ""
    if not url:
        flash("حدد رابط الـ API في الإعدادات أولاً ثم احفظه.", "error")
        return redirect(url_for("sync_page"))
    try:
        req = urllib.request.Request(url, headers=external_headers(s["api_key"]), method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8", "ignore")
        data = json.loads(raw)
        # بعض الـ APIs تغلف البيانات داخل مفتاح مثل data
        if isinstance(data, dict) and "notes" not in data and isinstance(data.get("data"), dict):
            data = data["data"]
        counts = import_data(uid, data)
        status = (f"تم الجلب بنجاح: {counts['notes']} ملاحظة، "
                  f"{counts['transactions']} حركة مالية، {counts['events']} حدث")
        save_sync_status(uid, status)
        flash(status + ". تنبيه: قد تتكرر السجلات إذا جلبت نفس البيانات مرتين.", "success")
    except json.JSONDecodeError:
        flash("الخادم الخارجي لم يرجع JSON صالحاً بالصيغة المتوقعة.", "error")
        save_sync_status(uid, "استجابة غير صالحة JSON")
    except Exception as exc:
        flash(f"تعذر الجلب من الخادم الخارجي: {exc}", "error")
        save_sync_status(uid, f"فشل الجلب: {exc}")
    return redirect(url_for("sync_page"))


@app.route("/sync/export")
@login_required
def sync_export():
    data = collect_user_data(current_user_id())
    buf = io.BytesIO(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    return send_file(buf, mimetype="application/json", as_attachment=True,
                     download_name="iron_memory_export.json")


@app.route("/sync/import", methods=["POST"])
@login_required
def sync_import():
    file = request.files.get("file")
    if not file or not file.filename:
        flash("اختر ملف JSON أولاً.", "error")
        return redirect(url_for("sync_page"))
    try:
        data = json.loads(file.read().decode("utf-8"))
        counts = import_data(current_user_id(), data)
        flash(f"تم الاستيراد: {counts['notes']} ملاحظة، "
              f"{counts['transactions']} حركة مالية، {counts['events']} حدث.", "success")
    except Exception as exc:
        flash(f"تعذر استيراد الملف: {exc}", "error")
    return redirect(url_for("sync_page"))


# ---------------------------------------------------------------------------
# API خاص بنا: يسمح لقاعدة بيانات / تطبيق خارجي بالاتصال بنا
# حماية: ترويسة X-API-Key يجب أن تطابق رمز المستخدم الظاهر في صفحة المزامنة
# ---------------------------------------------------------------------------
def user_by_token():
    token = request.headers.get("X-API-Key", "") or request.args.get("api_key", "")
    if not token:
        return None
    conn = get_db()
    user = conn.execute("SELECT id FROM users WHERE api_token=?", (token,)).fetchone()
    conn.close()
    return user["id"] if user else None


@app.route("/api/v1/data")
def api_data():
    uid = user_by_token()
    if not uid:
        return jsonify({"error": "invalid or missing API key"}), 401
    return jsonify(collect_user_data(uid))


@app.route("/api/v1/health")
def api_health():
    return jsonify({"status": "ok", "app": "الذاكرة الحديدية"})


# ---------------------------------------------------------------------------
# تهيئة القاعدة عند الاستيراد أيضاً (عند التشغيل عبر Gunicorn أو WSGI
# على الاستضافة، وليس عبر python app.py فقط) - دالة init_db آمنة للتكرار
init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
