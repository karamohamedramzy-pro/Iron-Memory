# -*- coding: utf-8 -*-
"""منطق المزامنة الخارجية: جمع/استيراد البيانات، إعدادات الـ API،
والاتصال بالخادم الخارجي (اختبار، إرسال POST، جلب GET) عبر urllib القياسية."""

import json
import urllib.error
import urllib.request
from datetime import date, datetime

from database import get_db


def collect_user_data(user_id):
    """جمع كل بيانات المستخدم بصيغة JSON للمزامنة / التصدير / الـ API."""
    conn = get_db()
    try:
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
            "members": [],
            "tasks": [dict(r) for r in conn.execute(
                "SELECT task_date, text, done, created_at FROM tasks "
                "WHERE user_id=? ORDER BY task_date ASC, id ASC", (user_id,))],
        }
        for m in conn.execute(
                "SELECT full_name, email, phone, gender, birth_date, subscription_start, "
                "paid_until, notes, created_at FROM members WHERE user_id=? ORDER BY full_name",
                (user_id,)):
            member = dict(m)
            member["visit_dates"] = [r[0] for r in conn.execute(
                "SELECT visit_date FROM member_visits mv JOIN members mb ON mb.id=mv.member_id "
                "WHERE mb.user_id=? AND mb.full_name=? ORDER BY mv.visit_date",
                (user_id, member["full_name"]))]
            data["members"].append(member)
        return data
    finally:
        conn.close()


def import_data(user_id, data):
    """استيراد بيانات JSON (من ملف أو من API خارجي) إلى القاعدة المحلية."""
    counts = {"notes": 0, "transactions": 0, "events": 0, "members": 0, "tasks": 0}
    if not isinstance(data, dict):
        return counts
    conn = get_db()
    try:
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
                     str(t.get("category", "عام")),
                     str(t.get("date") or date.today().isoformat())[:10],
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
        for mb in data.get("members", []) or []:
            if isinstance(mb, dict) and mb.get("full_name"):
                gender = mb.get("gender") if mb.get("gender") in ("male", "female") else ""
                cur = conn.execute(
                    "INSERT INTO members (user_id, full_name, email, phone, gender, birth_date, "
                    "subscription_start, paid_until, notes) VALUES (?,?,?,?,?,?,?,?,?)",
                    (user_id, str(mb["full_name"])[:120], str(mb.get("email", "")),
                     str(mb.get("phone", "")), gender,
                     str(mb.get("birth_date", ""))[:10],
                     str(mb.get("subscription_start", ""))[:10],
                     str(mb.get("paid_until", ""))[:10],
                     str(mb.get("notes", ""))),
                )
                counts["members"] += 1
                for vd in mb.get("visit_dates", []) or []:
                    conn.execute(
                        "INSERT INTO member_visits (member_id, user_id, visit_date) VALUES (?,?,?)",
                        (cur.lastrowid, user_id, str(vd)[:10]))
        for tk in data.get("tasks", []) or []:
            if isinstance(tk, dict) and str(tk.get("text", "")).strip():
                conn.execute(
                    "INSERT INTO tasks (user_id, task_date, text, done) VALUES (?,?,?,?)",
                    (user_id, str(tk.get("task_date") or date.today().isoformat())[:10],
                     str(tk["text"])[:300], 1 if tk.get("done") else 0),
                )
                counts["tasks"] += 1
        conn.commit()
        return counts
    finally:
        conn.close()


def get_sync_settings(user_id):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM sync_settings WHERE user_id=?", (user_id,)
        ).fetchone()
        if row:
            return dict(row)
        return {"api_base_url": "", "api_endpoint": "", "api_key": "",
                "enabled": 0, "last_sync_at": None, "last_status": ""}
    finally:
        conn.close()


def save_sync_settings(user_id, base, endpoint, api_key, enabled):
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO sync_settings (user_id, api_base_url, api_endpoint, api_key, enabled) "
            "VALUES (?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET "
            "api_base_url=excluded.api_base_url, api_endpoint=excluded.api_endpoint, "
            "api_key=excluded.api_key, enabled=excluded.enabled",
            (user_id, base, endpoint, api_key, enabled),
        )
        conn.commit()
    finally:
        conn.close()


def get_api_token(user_id):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT api_token FROM users WHERE id=?", (user_id,)
        ).fetchone()
        return row["api_token"] if row else ""
    finally:
        conn.close()


def _save_sync_status(user_id, status):
    conn = get_db()
    try:
        conn.execute(
            "UPDATE sync_settings SET last_sync_at=?, last_status=? WHERE user_id=?",
            (datetime.now().isoformat(timespec="seconds"), status, user_id),
        )
        conn.commit()
    finally:
        conn.close()


def _external_headers(api_key):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        headers["X-API-Key"] = api_key
    return headers


def _full_api_url(base, endpoint):
    base = (base or "").strip().rstrip("/")
    endpoint = (endpoint or "").strip()
    if endpoint.startswith("http"):
        return endpoint
    if endpoint:
        return base + (endpoint if endpoint.startswith("/") else "/" + endpoint)
    return base


def _target_url(user_id):
    settings = get_sync_settings(user_id)
    return _full_api_url(settings["api_base_url"], settings["api_endpoint"]), settings


def test_connection(user_id):
    url, settings = _target_url(user_id)
    if not url:
        return False, "لم يتم إدخال رابط الـ API بعد. احفظ الإعدادات أولاً."
    try:
        req = urllib.request.Request(url, headers=_external_headers(settings["api_key"]), method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            status = f"الاتصال ناجح (HTTP {resp.status})"
            _save_sync_status(user_id, status)
            return True, status + " — الخادم الخارجي يستجيب."
    except Exception as exc:
        status = f"فشل الاتصال: {exc}"
        _save_sync_status(user_id, status)
        return False, status


def push_data(user_id):
    """إرسال بياناتنا المحلية إلى قاعدة البيانات الخارجية عبر POST JSON."""
    url, settings = _target_url(user_id)
    if not url:
        return False, "حدد رابط الـ API في الإعدادات أولاً ثم احفظه."
    payload = json.dumps(collect_user_data(user_id), ensure_ascii=False).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=payload,
                                     headers=_external_headers(settings["api_key"]), method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8", "ignore")[:200]
            status = f"تم الإرسال بنجاح (HTTP {resp.status})"
            _save_sync_status(user_id, status)
            return True, status + ". " + body
    except urllib.error.HTTPError as exc:
        _save_sync_status(user_id, f"خطأ HTTP {exc.code}")
        return False, f"رفض الخادم الخارجي البيانات (HTTP {exc.code}). تأكد من الرابط ومفتاح API."
    except Exception as exc:
        _save_sync_status(user_id, f"فشل الإرسال: {exc}")
        return False, f"تعذر الاتصال بالخادم الخارجي: {exc}"


def pull_data(user_id):
    """جلب البيانات من الـ API الخارجي (GET) واستيرادها محلياً."""
    url, settings = _target_url(user_id)
    if not url:
        return False, "حدد رابط الـ API في الإعدادات أولاً ثم احفظه."
    try:
        req = urllib.request.Request(url, headers=_external_headers(settings["api_key"]), method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8", "ignore")
        data = json.loads(raw)
        if isinstance(data, dict) and "notes" not in data and isinstance(data.get("data"), dict):
            data = data["data"]
        counts = import_data(user_id, data)
        status = (f"تم الجلب بنجاح: {counts['notes']} ملاحظة، "
                  f"{counts['transactions']} حركة مالية، {counts['events']} حدث، "
                  f"{counts['members']} عضو، {counts['tasks']} مهمة")
        _save_sync_status(user_id, status)
        return True, (status + ". تنبيه: قد تتكرر السجلات إذا جلبت نفس البيانات مرتين.")
    except json.JSONDecodeError:
        _save_sync_status(user_id, "استجابة غير صالحة JSON")
        return False, "الخادم الخارجي لم يرجع JSON صالحاً بالصيغة المتوقعة."
    except Exception as exc:
        _save_sync_status(user_id, f"فشل الجلب: {exc}")
        return False, f"تعذر الجلب من الخادم الخارجي: {exc}"


# ---------------------------------------------------------------------------
# تصدير نسخة SQL من القاعدة المحلية (بيانات المستخدم فقط، دون كلمات المرور)
# ---------------------------------------------------------------------------

def _sql_literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return repr(value)
    return "'" + str(value).replace("'", "''") + "'"


def generate_sql_dump(user_id):
    """توليد ملف .sql كامل: مخطط الجداول + صفوف بيانات مستخدم واحد.
    عمود كلمة المرور (password_hash) يُستبعد دائماً لأسباب أمنية."""
    conn = get_db()
    try:
        lines = [
            "-- Iron Memory - نسخة SQL من القاعدة المحلية",
            "-- تم الإنشاء: " + datetime.now().isoformat(timespec="seconds"),
            "-- ملاحظة: أُستبعدت كلمة المرور (password_hash) لأسباب أمنية.",
            "PRAGMA foreign_keys=OFF;",
            "BEGIN TRANSACTION;",
            "",
        ]
        for row in conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name"):
            if row[0]:
                lines.append(row[0] + ";")
        lines.append("")
        tables = [
            ("users", ["id", "username", "email", "phone", "api_token", "created_at"],
             "id=?"),
            ("notes", ["id", "user_id", "title", "content", "category", "pinned",
                       "created_at", "updated_at"], "user_id=?"),
            ("note_shares", ["id", "note_id", "owner_id", "shared_with_id",
                             "permission", "created_at"], "owner_id=?"),
            ("transactions", ["id", "user_id", "type", "title", "amount", "category",
                              "date", "note", "created_at"], "user_id=?"),
            ("events", ["id", "user_id", "title", "description", "event_date",
                        "category", "remind_before", "created_at"], "user_id=?"),
            ("members", ["id", "user_id", "full_name", "email", "phone", "gender",
                         "birth_date", "subscription_start", "paid_until", "notes",
                         "created_at"], "user_id=?"),
            ("member_visits", ["id", "member_id", "user_id", "visit_date", "created_at"],
             "user_id=?"),
            ("tasks", ["id", "user_id", "task_date", "text", "done", "created_at"],
             "user_id=?"),
            ("sync_settings", ["user_id", "api_base_url", "api_endpoint", "api_key",
                               "enabled", "last_sync_at", "last_status"], "user_id=?"),
        ]
        for table, cols, where in tables:
            rows = conn.execute(
                f"SELECT {', '.join(cols)} FROM {table} WHERE {where}", (user_id,)).fetchall()
            for row in rows:
                values = ", ".join(_sql_literal(row[c]) for c in cols)
                lines.append(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({values});")
            if rows:
                lines.append("")
        lines.append("COMMIT;")
        return "\n".join(lines) + "\n"
    finally:
        conn.close()
