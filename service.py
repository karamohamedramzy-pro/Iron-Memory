# -*- coding: utf-8 -*-
"""طبقة الخدمات / المنطق التجاري: كل عمليات الملاحظات والمالية والأحداث ولوحة التحكم.
المتحكمات (routes) تبقى رفيعة وتستدعي هذه الدوال فقط."""

from datetime import date, datetime, timedelta

from database import get_db
from utils import (age_from, days_remaining, is_valid_phone,
                   normalize_phone, render_markdown, subscription_info)

NOTE_CATEGORIES = ("supplements", "gym", "other")


# ---------------------------------------------------------------------------
# أداة صلاحية الوصول إلى ملاحظة
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# لوحة التحكم (الصفحة الرئيسية)
# ---------------------------------------------------------------------------

def get_dashboard_stats(user_id):
    conn = get_db()
    try:
        today = date.today().isoformat()
        month_prefix = today[:7]

        def total(sql, params):
            row = conn.execute(sql, params).fetchone()
            return row[0] if row and row[0] is not None else 0

        stats = {
            "notes_count": total("SELECT COUNT(*) FROM notes WHERE user_id=?", (user_id,)),
            "today_income": total(
                "SELECT COALESCE(SUM(amount),0) FROM transactions "
                "WHERE user_id=? AND type='income' AND date=?", (user_id, today)),
            "today_expense": total(
                "SELECT COALESCE(SUM(amount),0) FROM transactions "
                "WHERE user_id=? AND type='expense' AND date=?", (user_id, today)),
            "month_income": total(
                "SELECT COALESCE(SUM(amount),0) FROM transactions "
                "WHERE user_id=? AND type='income' AND substr(date,1,7)=?",
                (user_id, month_prefix)),
            "month_expense": total(
                "SELECT COALESCE(SUM(amount),0) FROM transactions "
                "WHERE user_id=? AND type='expense' AND substr(date,1,7)=?",
                (user_id, month_prefix)),
            "events_count": total("SELECT COUNT(*) FROM events WHERE user_id=?", (user_id,)),
            "members_count": total("SELECT COUNT(*) FROM members WHERE user_id=?", (user_id,)),
        }
        stats["balance"] = stats["month_income"] - stats["month_expense"]
        stats["today_balance"] = stats["today_income"] - stats["today_expense"]

        upcoming = [dict(r) for r in conn.execute(
            "SELECT * FROM events WHERE user_id=? AND date(event_date) >= date('now') "
            "ORDER BY event_date ASC LIMIT 3", (user_id,))]
        for ev in upcoming:
            ev["days"], ev["days_label"] = days_remaining(ev["event_date"])

        recent_tx = [dict(r) for r in conn.execute(
            "SELECT * FROM transactions WHERE user_id=? ORDER BY date DESC, id DESC LIMIT 5",
            (user_id,))]
        return stats, upcoming, recent_tx
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# الملاحظات: قائمة (مع المشاركات)، إضافة، تعديل، حذف، مشاركة، إلغاء مشاركة
# ---------------------------------------------------------------------------

def list_notes(user_id, q="", category="", view="mine", edit_id=None):
    """إرجاع (rows, editing, flash_message_or_None). كل ملاحظة مثراة بـ content_html (ماركداون)."""
    conn = get_db()
    try:
        if view == "shared":
            # المشتركة: ما شاركتُه مع غيري (لي) + ما شُرك معي (لغيري) — ولا تظهر للأخير في قائمته الرئيسية
            where = ("((n.user_id=? AND EXISTS (SELECT 1 FROM note_shares sh "
                     "WHERE sh.note_id=n.id)) OR s.id IS NOT NULL)")
        else:
            where = "n.user_id=?"
        params = [user_id, user_id]  # الأول للـ JOIN (shared_with_id) والثاني لشرط WHERE
        if category in NOTE_CATEGORIES:
            where += " AND n.category=?"
            params.append(category)
        if q:
            where += " AND (n.title LIKE ? OR n.content LIKE ? OR n.category LIKE ?)"
            params += [f"%{q}%", f"%{q}%", f"%{q}%"]
        rows = [dict(r) for r in conn.execute(
            "SELECT n.*, s.permission AS shared_permission, u.username AS owner_username "
            "FROM notes n "
            "LEFT JOIN note_shares s ON s.note_id=n.id AND s.shared_with_id=? "
            "LEFT JOIN users u ON u.id=n.user_id "
            f"WHERE {where} "
            "ORDER BY n.pinned DESC, n.updated_at DESC",
            params)]
        for note in rows:
            if note["user_id"] == user_id:
                note["access"] = "owner"
            else:
                note["access"] = note.get("shared_permission") or "read"
            note["shared_with_me"] = note["user_id"] != user_id
            note["editable"] = note["access"] in ("owner", "write")
            note["content_html"] = render_markdown(note.get("content"))
            if note["access"] == "owner":
                note["shares"] = [dict(r) for r in conn.execute(
                    "SELECT s.id AS share_id, s.permission, u.username AS shared_username, "
                    "u.phone AS shared_phone "
                    "FROM note_shares s JOIN users u ON u.id=s.shared_with_id "
                    "WHERE s.note_id=? ORDER BY s.created_at ASC", (note["id"],))]
            else:
                note["shares"] = []
        editing = None
        flash_msg = None
        if edit_id:
            note_obj, access = get_note_access(conn, edit_id, user_id)
            if access in ("owner", "write"):
                editing = note_obj
            elif access == "read":
                flash_msg = "هذه الملاحظة مشتركة معك للقراءة فقط، لا يمكنك تعديلها."
            elif note_obj:
                flash_msg = "لا يمكنك الوصول إلى هذه الملاحظة."
        return rows, editing, flash_msg
    finally:
        conn.close()


def save_note(user_id, note_id, title, content, category, pinned):
    if not title:
        return False, "عنوان الملاحظة مطلوب."
    if category not in NOTE_CATEGORIES:
        category = "other"
    conn = get_db()
    try:
        if note_id:
            _note, access = get_note_access(conn, note_id, user_id)
            if access not in ("owner", "write"):
                return False, ("لا يمكنك تعديل هذه الملاحظة. "
                               "التعديل مسموح فقط للمالك أو لمن شُركت معه بصلاحية القراءة والكتابة.")
            if access != "owner":
                # التثبيت قرار المالك وحده: المستلِم لا يغيّره حتى لو أرسل النموذج pinned=1
                pinned = _note.get("pinned", 0)
            conn.execute(
                "UPDATE notes SET title=?, content=?, category=?, pinned=?, "
                "updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (title, content, category, pinned, note_id),
            )
            conn.commit()
            return True, "تم تعديل الملاحظة بنجاح."
        conn.execute(
            "INSERT INTO notes (user_id, title, content, category, pinned) VALUES (?,?,?,?,?)",
            (user_id, title, content, category, pinned),
        )
        conn.commit()
        return True, "تمت إضافة الملاحظة بنجاح."
    finally:
        conn.close()


def delete_note(user_id, note_id):
    conn = get_db()
    try:
        _note, access = get_note_access(conn, note_id, user_id)
        if access != "owner":
            return False, "لا يمكنك حذف هذه الملاحظة، الحذف لصاحب الملاحظة فقط."
        conn.execute("DELETE FROM notes WHERE id=? AND user_id=?", (note_id, user_id))
        conn.commit()
        return True, "تم حذف الملاحظة."
    finally:
        conn.close()


def share_note(user_id, note_id, raw_phone, permission):
    phone = normalize_phone(raw_phone)
    if permission not in ("read", "write"):
        permission = "read"
    if not is_valid_phone(phone):
        return False, "رقم الهاتف غير صحيح. أدخل رقماً من 10 أرقام مثل 0551234567."
    conn = get_db()
    try:
        _note, access = get_note_access(conn, note_id, user_id)
        if access != "owner":
            return False, "يمكن لصاحب الملاحظة فقط مشاركتها مع الآخرين."
        recipient = conn.execute(
            "SELECT id, username FROM users WHERE phone=?", (phone,)
        ).fetchone()
        if not recipient:
            return False, ("لا يوجد أي مستخدم مسجل بهذا الرقم. "
                           "تأكد من رقم الهاتف ومن أن الشخص أنشأ حسابه أولاً.")
        if recipient["id"] == user_id:
            return False, "هذه ملاحظتك أصلاً، لا يمكنك مشاركتها مع نفسك."
        conn.execute(
            "INSERT INTO note_shares (note_id, owner_id, shared_with_id, permission) "
            "VALUES (?,?,?,?) "
            "ON CONFLICT(note_id, shared_with_id) DO UPDATE SET permission=excluded.permission",
            (note_id, user_id, recipient["id"], permission),
        )
        conn.commit()
        perm_label = "قراءة وكتابة" if permission == "write" else "قراءة فقط"
        return True, (f"تمت مشاركة الملاحظة مع {recipient['username']} "
                      f"({phone}) بصلاحية: {perm_label}.")
    finally:
        conn.close()


def unshare_note(user_id, note_id, share_id):
    conn = get_db()
    try:
        _note, access = get_note_access(conn, note_id, user_id)
        if access != "owner":
            return False, "يمكن لصاحب الملاحظة فقط إلغاء المشاركة."
        conn.execute(
            "DELETE FROM note_shares WHERE id=? AND note_id=? AND owner_id=?",
            (share_id, note_id, user_id),
        )
        conn.commit()
        return True, "تم إلغاء المشاركة مع هذا الشخص."
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# المداخيل والمصاريف
# ---------------------------------------------------------------------------

def list_finances(user_id, type_filter="all", q="", edit_id=None):
    conn = get_db()
    try:
        where = "user_id=?"
        params = [user_id]
        if type_filter in ("income", "expense"):
            where += " AND type=?"
            params.append(type_filter)
        if q:
            where += " AND (title LIKE ? OR category LIKE ? OR note LIKE ?)"
            params += [f"%{q}%", f"%{q}%", f"%{q}%"]
        rows = [dict(r) for r in conn.execute(
            f"SELECT * FROM transactions WHERE {where} ORDER BY date DESC, id DESC", params)]
        today = date.today().isoformat()

        def amount_sum(sql, extra):
            return conn.execute(sql, (user_id, *extra)).fetchone()[0]

        summary = {
            "today_income": amount_sum(
                "SELECT COALESCE(SUM(amount),0) FROM transactions "
                "WHERE user_id=? AND type='income' AND date=?", (today,)),
            "today_expense": amount_sum(
                "SELECT COALESCE(SUM(amount),0) FROM transactions "
                "WHERE user_id=? AND type='expense' AND date=?", (today,)),
            "month_income": amount_sum(
                "SELECT COALESCE(SUM(amount),0) FROM transactions "
                "WHERE user_id=? AND type='income' AND substr(date,1,7)=?", (today[:7],)),
            "month_expense": amount_sum(
                "SELECT COALESCE(SUM(amount),0) FROM transactions "
                "WHERE user_id=? AND type='expense' AND substr(date,1,7)=?", (today[:7],)),
        }
        summary["today_balance"] = summary["today_income"] - summary["today_expense"]
        summary["month_balance"] = summary["month_income"] - summary["month_expense"]
        editing = None
        if edit_id:
            row = conn.execute(
                "SELECT * FROM transactions WHERE id=? AND user_id=?",
                (edit_id, user_id)).fetchone()
            editing = dict(row) if row else None
        return rows, summary, editing
    finally:
        conn.close()


def month_summary(user_id, year, month):
    """ملخص شهر محدد: الدخل والمصاريف والصافي (يعرض عند الطلب فقط)."""
    try:
        year = int(year); month = int(month)
        if not (1 <= month <= 12 and 2000 <= year <= 2100):
            return None
    except (TypeError, ValueError):
        return None
    prefix = f"{year:04d}-{month:02d}"
    conn = get_db()
    try:
        def total(typ):
            return conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM transactions "
                "WHERE user_id=? AND type=? AND substr(date,1,7)=?",
                (user_id, typ, prefix)).fetchone()[0]
        income, expense = total("income"), total("expense")
        return {"month": prefix, "income": income, "expense": expense,
                "balance": income - expense}
    finally:
        conn.close()


def get_transaction(user_id, tx_id):
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM transactions WHERE id=? AND user_id=?",
                           (tx_id, user_id)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def save_transaction(user_id, tx_id, typ, title, amount_raw, category, tx_date, note):
    if typ not in ("income", "expense"):
        typ = "expense"
    try:
        amount = float(amount_raw)
        if amount < 0:
            amount = abs(amount)
    except (TypeError, ValueError):
        return False, "المبلغ غير صحيح. أدخل رقماً صحيحاً."
    if not title:
        return False, "عنوان الحركة المالية مطلوب."
    tx_date = tx_date or date.today().isoformat()
    conn = get_db()
    try:
        if tx_id:
            conn.execute(
                "UPDATE transactions SET type=?, title=?, amount=?, category=?, date=?, note=? "
                "WHERE id=? AND user_id=?",
                (typ, title, amount, category, tx_date, note, tx_id, user_id),
            )
            conn.commit()
            return True, "تم تعديل الحركة المالية بنجاح."
        conn.execute(
            "INSERT INTO transactions (user_id, type, title, amount, category, date, note) "
            "VALUES (?,?,?,?,?,?,?)",
            (user_id, typ, title, amount, category, tx_date, note),
        )
        conn.commit()
        return True, "تمت إضافة الحركة المالية بنجاح."
    finally:
        conn.close()


def delete_transaction(user_id, tx_id):
    conn = get_db()
    try:
        conn.execute("DELETE FROM transactions WHERE id=? AND user_id=?", (tx_id, user_id))
        conn.commit()
        return True, "تم حذف الحركة المالية."
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# المواعيد والأحداث
# ---------------------------------------------------------------------------

def list_events(user_id, q="", edit_id=None):
    conn = get_db()
    try:
        if q:
            rows = [dict(r) for r in conn.execute(
                "SELECT * FROM events WHERE user_id=? AND "
                "(title LIKE ? OR description LIKE ? OR category LIKE ?) "
                "ORDER BY event_date ASC",
                (user_id, f"%{q}%", f"%{q}%", f"%{q}%"))]
        else:
            rows = [dict(r) for r in conn.execute(
                "SELECT * FROM events WHERE user_id=? ORDER BY event_date ASC", (user_id,))]
        editing = None
        if edit_id:
            row = conn.execute(
                "SELECT * FROM events WHERE id=? AND user_id=?",
                (edit_id, user_id)).fetchone()
            editing = dict(row) if row else None
        for ev in rows:
            ev["days"], ev["days_label"] = days_remaining(ev["event_date"])
            ev["description_html"] = render_markdown(ev.get("description"))
        return rows, editing
    finally:
        conn.close()


def get_event(user_id, event_id):
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM events WHERE id=? AND user_id=?",
                           (event_id, user_id)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_note_for_edit(user_id, note_id):
    """ملاحظة قابلة للتعديل على صفحة التعديل الديناميكية، أو (None, رسالة خطأ)."""
    conn = get_db()
    try:
        note_obj, access = get_note_access(conn, note_id, user_id)
        if access in ("owner", "write"):
            note_obj["access"] = access
            return note_obj, None
        if access == "read":
            return None, "هذه الملاحظة مشتركة معك للقراءة فقط، لا يمكنك تعديلها."
        return None, "لا يمكنك الوصول إلى هذه الملاحظة."
    finally:
        conn.close()


def save_event(user_id, event_id, title, description, event_date, category, remind_before):
    if not title or not event_date:
        return False, "عنوان الحدث وتاريخه مطلوبان."
    conn = get_db()
    try:
        if event_id:
            conn.execute(
                "UPDATE events SET title=?, description=?, event_date=?, category=?, remind_before=? "
                "WHERE id=? AND user_id=?",
                (title, description, event_date, category, remind_before, event_id, user_id),
            )
            conn.commit()
            return True, "تم تعديل الحدث بنجاح."
        conn.execute(
            "INSERT INTO events (user_id, title, description, event_date, category, remind_before) "
            "VALUES (?,?,?,?,?,?)",
            (user_id, title, description, event_date, category, remind_before),
        )
        conn.commit()
        return True, "تمت إضافة الحدث بنجاح."
    finally:
        conn.close()


def delete_event(user_id, event_id):
    conn = get_db()
    try:
        conn.execute("DELETE FROM events WHERE id=? AND user_id=?", (event_id, user_id))
        conn.commit()
        return True, "تم حذف الحدث."
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# مهام اليوم: قائمة يومية بتاريخها (القديمة تُحذف فقط بعد تحذير ونسخ)
# ---------------------------------------------------------------------------

def _today_str():
    return date.today().isoformat()


def get_tasks_panel(user_id):
    """حالة لوحة مهام اليوم: مهام اليوم + مهام قديمة تنتظر قرار الحذف."""
    today = _today_str()
    conn = get_db()
    try:
        rows = [dict(r) for r in conn.execute(
            "SELECT * FROM tasks WHERE user_id=? ORDER BY task_date ASC, id ASC",
            (user_id,))]
    finally:
        conn.close()
    return {
        "today": today,
        "today_tasks": [t for t in rows if t["task_date"] == today],
        "stale_tasks": [t for t in rows if t["task_date"] != today],
    }


def _has_stale_tasks(conn, user_id, today):
    row = conn.execute(
        "SELECT COUNT(*) AS c FROM tasks WHERE user_id=? AND task_date != ?",
        (user_id, today)).fetchone()
    return bool(row and row["c"])


def add_task(user_id, text):
    text = (text or "").strip()
    if not text:
        return False, "اكتب نص المهمة أولاً."
    today = _today_str()
    conn = get_db()
    try:
        if _has_stale_tasks(conn, user_id, today):
            return False, ("توجد مهام من أيام سابقة: انسخها أو احذفها نهائياً "
                           "أولاً لتبدأ مهام اليوم.")
        conn.execute(
            "INSERT INTO tasks (user_id, task_date, text) VALUES (?, ?, ?)",
            (user_id, today, text[:300]))
        conn.commit()
        return True, "تمت إضافة المهمة بنجاح."
    finally:
        conn.close()


def toggle_task(user_id, task_id):
    conn = get_db()
    try:
        conn.execute(
            "UPDATE tasks SET done = 1 - done WHERE id=? AND user_id=?",
            (task_id, user_id))
        conn.commit()
        return True, ""
    finally:
        conn.close()


def delete_task(user_id, task_id):
    conn = get_db()
    try:
        conn.execute("DELETE FROM tasks WHERE id=? AND user_id=?", (task_id, user_id))
        conn.commit()
        return True, "تم حذف المهمة."
    finally:
        conn.close()


def clear_all_tasks(user_id):
    conn = get_db()
    try:
        conn.execute("DELETE FROM tasks WHERE user_id=?", (user_id,))
        conn.commit()
        return True, "تم حذف كل المهام."
    finally:
        conn.close()


def clear_stale_tasks(user_id):
    """حذف كل مهام الأيام السابقة (≠ اليوم) بعد اطلاع المستخدم عليها."""
    conn = get_db()
    try:
        conn.execute(
            "DELETE FROM tasks WHERE user_id=? AND task_date != ?",
            (user_id, _today_str()))
        conn.commit()
        return True, "تم حذف المهام القديمة. قائمة مهام اليوم جاهزة."
    finally:
        conn.close()


def get_nearest_event(user_id):
    """أقرب حدث قادم (اليوم فما بعده)؛ وإن لم يوجد فآخر حدث مضى."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM events WHERE user_id=? AND event_date >= ? "
            "ORDER BY event_date ASC, id ASC LIMIT 1",
            (user_id, _today_str())).fetchone()
        if row is None:
            row = conn.execute(
                "SELECT * FROM events WHERE user_id=? "
                "ORDER BY event_date DESC, id DESC LIMIT 1",
                (user_id,)).fetchone()
        if row is None:
            return None
        ev = dict(row)
        ev["days"], ev["days_label"] = days_remaining(ev["event_date"])
        return ev
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# الأعضاء (خدمة الصالة الرياضية): ملفات شخصية، اشتراكات، وتسجيل الحضور
# ---------------------------------------------------------------------------

def _clean_date(value):
    value = (value or "").strip()[:10]
    if not value:
        return ""
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return value
    except ValueError:
        return ""


def _enrich_member(conn, member, with_visits=False):
    """إثراء سجل العضو بمعلومات الاشتراك والحضور والعمر."""
    m = dict(member)
    m.update(subscription_info(m.get("subscription_start"), m.get("paid_until")))
    m["age"] = age_from(m.get("birth_date"))
    today = date.today().isoformat()
    agg = conn.execute(
        "SELECT COUNT(*) AS total, MAX(visit_date) AS last_visit "
        "FROM member_visits WHERE member_id=?", (m["id"],)).fetchone()
    m["visits_total"] = agg["total"]
    m["last_visit"] = agg["last_visit"]
    m["visited_today"] = bool(agg["last_visit"] and agg["last_visit"][:10] == today)
    m["visits_this_month"] = conn.execute(
        "SELECT COUNT(*) AS c FROM member_visits WHERE member_id=? "
        "AND substr(visit_date,1,7)=?", (m["id"], today[:7])).fetchone()["c"]
    if with_visits:
        m["visits"] = [dict(r) for r in conn.execute(
            "SELECT * FROM member_visits WHERE member_id=? "
            "ORDER BY visit_date DESC, id DESC", (m["id"],))]
    return m


def list_members(user_id, q=""):
    """قائمة الأعضاء مرتبة: من اشترك وحضر اليوم أولاً، ثم النشطون بحسب آخر حضور."""
    conn = get_db()
    try:
        if q:
            like = f"%{q}%"
            rows = conn.execute(
                "SELECT * FROM members WHERE user_id=? AND "
                "(full_name LIKE ? OR phone LIKE ? OR email LIKE ?)",
                (user_id, like, like, like)).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM members WHERE user_id=? ORDER BY full_name",
                (user_id,)).fetchall()
        members = [_enrich_member(conn, r) for r in rows]

        def sort_key(m):
            lv = m.get("last_visit") or "0000-01-01"
            try:
                ordinal = datetime.strptime(lv[:10], "%Y-%m-%d").date().toordinal()
            except ValueError:
                ordinal = 0
            return (0 if m["is_active"] else 1,
                    0 if m["visited_today"] else 1,
                    -ordinal,
                    m["full_name"])

        members.sort(key=sort_key)
        return members
    finally:
        conn.close()


def get_member(user_id, member_id, with_visits=True):
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM members WHERE id=? AND user_id=?",
                           (member_id, user_id)).fetchone()
        if not row:
            return None
        return _enrich_member(conn, row, with_visits=with_visits)
    finally:
        conn.close()


def save_member(user_id, member_id, full_name, email, phone, gender,
                birth_date, subscription_start, paid_until, notes):
    full_name = (full_name or "").strip()
    if not full_name:
        return False, "الاسم الكامل للعضو مطلوب."
    phone = (phone or "").strip()
    if phone:
        phone = normalize_phone(phone)
        if not is_valid_phone(phone):
            return False, "رقم هاتف العضو غير صحيح. أدخل رقماً من 10 أرقام مثل 0551234567."
    if gender not in ("male", "female"):
        gender = ""
    subscription_start = _clean_date(subscription_start) or date.today().isoformat()
    paid_until = _clean_date(paid_until)
    birth_date = _clean_date(birth_date)
    conn = get_db()
    try:
        if member_id:
            cur = conn.execute(
                "UPDATE members SET full_name=?, email=?, phone=?, gender=?, birth_date=?, "
                "subscription_start=?, paid_until=?, notes=? WHERE id=? AND user_id=?",
                (full_name, (email or "").strip(), phone, gender, birth_date,
                 subscription_start, paid_until, (notes or "").strip(),
                 member_id, user_id))
            conn.commit()
            if cur.rowcount == 0:
                return False, "العضو غير موجود."
            return True, "تم تحديث بيانات العضو بنجاح."
        conn.execute(
            "INSERT INTO members (user_id, full_name, email, phone, gender, birth_date, "
            "subscription_start, paid_until, notes) VALUES (?,?,?,?,?,?,?,?,?)",
            (user_id, full_name, (email or "").strip(), phone, gender, birth_date,
             subscription_start, paid_until, (notes or "").strip()))
        conn.commit()
        return True, "تمت إضافة العضو بنجاح."
    finally:
        conn.close()


def delete_member(user_id, member_id):
    conn = get_db()
    try:
        conn.execute("DELETE FROM member_visits WHERE member_id=? AND user_id=?",
                     (member_id, user_id))
        cur = conn.execute("DELETE FROM members WHERE id=? AND user_id=?",
                           (member_id, user_id))
        conn.commit()
        if cur.rowcount == 0:
            return False, "العضو غير موجود."
        return True, "تم حذف العضو."
    finally:
        conn.close()


def renew_subscription(user_id, member_id):
    """تجديد الاشتراك شهراً: من تاريخ الانتهاء إن كان سارياً، وإلا من اليوم."""
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM members WHERE id=? AND user_id=?",
                           (member_id, user_id)).fetchone()
        if not row:
            return False, "العضو غير موجود."
        today = date.today()
        until = None
        try:
            until = datetime.strptime((row["paid_until"] or "")[:10], "%Y-%m-%d").date()
        except ValueError:
            until = None
        base = until if (until and until >= today) else today
        new_until = base + timedelta(days=30)
        start = (row["subscription_start"] or "").strip() or today.isoformat()
        conn.execute(
            "UPDATE members SET paid_until=?, subscription_start=? WHERE id=? AND user_id=?",
            (new_until.isoformat(), start, member_id, user_id))
        conn.commit()
        return True, "تم تجديد الاشتراك بنجاح."
    finally:
        conn.close()


def record_visit(user_id, member_id):
    """تسجيل حضور العضو اليوم (تدريب)."""
    conn = get_db()
    try:
        row = conn.execute("SELECT id FROM members WHERE id=? AND user_id=?",
                           (member_id, user_id)).fetchone()
        if not row:
            return False, "العضو غير موجود."
        conn.execute(
            "INSERT INTO member_visits (member_id, user_id, visit_date) VALUES (?,?,?)",
            (member_id, user_id, date.today().isoformat()))
        conn.commit()
        return True, "تم تسجيل حضور العضو اليوم."
    finally:
        conn.close()


def get_latest_notes(user_id, limit=3, pinned_first=True):
    """أحدث الملاحظات للعرض في ملخص صفحة الخدمات:
    المثبتة أولاً ثم الأحدث تعديلاً (أو الأحدث فعلياً عند pinned_first=False
    لبطاقة الصفحة الرئيسية)، مع إمكانية القراءة لمن له الحق."""
    order = "n.pinned DESC, n.updated_at DESC, n.id DESC" if pinned_first \
        else "n.updated_at DESC, n.id DESC"
    conn = get_db()
    try:
        rows = [dict(r) for r in conn.execute(
            "SELECT n.*, s.permission AS shared_permission, u.username AS owner_username "
            "FROM notes n "
            "LEFT JOIN note_shares s ON s.note_id=n.id AND s.shared_with_id=? "
            "LEFT JOIN users u ON u.id=n.user_id "
            "WHERE (n.user_id=? OR s.id IS NOT NULL) "
            f"ORDER BY {order} LIMIT ?",
            (user_id, user_id, limit))]
        for note in rows:
            if note["user_id"] == user_id:
                note["access"] = "owner"
            else:
                note["access"] = note.get("shared_permission") or "read"
            note["shared_with_me"] = note["user_id"] != user_id
            note["editable"] = note["access"] in ("owner", "write")
            note["content_html"] = render_markdown(note.get("content"))
        return rows
    finally:
        conn.close()


def get_note_view(user_id, note_id):
    """ملاحظة كاملة لصفحة القراءة مع صلاحية الوصول، أو (None, رسالة)."""
    conn = get_db()
    try:
        note_obj, access = get_note_access(conn, note_id, user_id)
        if not note_obj or access is None:
            return None, "لا يمكنك الوصول إلى هذه الملاحظة."
        owner = conn.execute("SELECT username FROM users WHERE id=?",
                             (note_obj["user_id"],)).fetchone()
        note_obj["owner_username"] = owner["username"] if owner else ""
        note_obj["access"] = access
        note_obj["shared_with_me"] = note_obj["user_id"] != user_id
        note_obj["editable"] = access in ("owner", "write")
        note_obj["content_html"] = render_markdown(note_obj.get("content"))
        return note_obj, None
    finally:
        conn.close()
