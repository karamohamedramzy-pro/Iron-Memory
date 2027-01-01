# -*- coding: utf-8 -*-
"""جمع بيانات المستخدم الحالي وتصديرها (JSON وSQL): تُستعمل في زر
«تحميل بياناتي» بصفحة النسخة الخاصة ولواجهة API الداخلية.

حُذفت من هذه الوحدة دوال المزامنة الخارجية الشبكية (إرسال/جلب عبر
الإنترنت) نهائياً مع حذف صفحتها؛ لم يبق إلا ما يقرأ بيانات صاحب
الجلسة وحده من طبقة التخزين."""

from datetime import datetime

from database import PG_SCHEMA, get_db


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
            "tasks": [dict(r) for r in conn.execute(
                "SELECT task_date, text, done, created_at FROM tasks "
                "WHERE user_id=? ORDER BY task_date ASC, id ASC", (user_id,))],
        }
        return data
    finally:
        conn.close()



# ---------------------------------------------------------------------------
# تصدير نسخة SQL من القاعدة المحلية (بيانات المستخدم فقط، دون كلمات المرور)
# ---------------------------------------------------------------------------

def _sql_literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return repr(value)
    return "'" + str(value).replace("'", "''") + "'"


def generate_sql_dump(user_id):
    """توليد ملف .sql كامل: مخطط PostgreSQL + صفوف بيانات مستخدم واحد.
    عمود كلمة المرور (password_hash) يُستبعد دائماً من صفوف INSERT
    لأسباب أمنية (يبقى تعريف العمود في قسم المخطط وحده)."""
    conn = get_db()
    try:
        lines = [
            "-- Iron Memory - نسخة SQL من قاعدة PostgreSQL (بيانات مستخدم واحد)",
            "-- تم الإنشاء: " + datetime.now().isoformat(timespec="seconds"),
            "-- ملاحظة: أُستبعدت كلمة المرور (password_hash) من صفوف البيانات أمنياً.",
            "BEGIN;",
            "",
        ]
        for statement in PG_SCHEMA:
            if statement.lstrip().upper().startswith("DROP"):
                continue  # جملة تنظيف الترحيل لا تنتمي لنسخة التصدير
            lines.append(statement.rstrip(";") + ";")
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
            ("tasks", ["id", "user_id", "task_date", "text", "done", "created_at"],
             "user_id=?"),
            ("display_media", ["id", "user_id", "kind", "filename", "original_name",
                               "sort_order", "created_at"], "user_id=?"),
            ("display_settings", ["user_id", "mode", "active_video_id", "updated_at"],
             "user_id=?"),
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
