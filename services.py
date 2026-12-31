# -*- coding: utf-8 -*-
"""متحكمات صفحات الخدمات: الملاحظات، المالية، الأحداث، والأعضاء (الصالة الرياضية).
كل دالة هنا رفيعة: تقرأ النموذج، تنادي طبقة service.py، ثم تعرض القالب أو تعيد التوجيه.
الإضافة والتعديل صفحات ديناميكية مستقلة لراحة المستخدم."""

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

import service
from auth import login_required

bp = Blueprint("services", __name__)


def _legacy_edit_redirect(kind, edit_id, target_endpoint):
    """دعم روابط قديمة من شكل ?edit=ID بتحويلها للصفحة الديناميكية."""
    if edit_id:
        return redirect(url_for(target_endpoint,
                                **{kind: edit_id}))
    return None


# ---------------------------------------------------------------------------
# الملاحظات (بماركداون وتصنيفات الصالة الرياضية الثابتة)
# ---------------------------------------------------------------------------
@bp.route("/notes")
@login_required
def notes():
    legacy = _legacy_edit_redirect("note_id", request.args.get("edit", type=int),
                                   "services.note_edit")
    if legacy:
        return legacy
    view = request.args.get("view", "mine")
    if view not in ("mine", "shared"):
        view = "mine"
    rows, _editing, flash_msg = service.list_notes(
        session["user_id"],
        q=request.args.get("q", "").strip(),
        category=request.args.get("category", "").strip(),
        view=view,
    )
    if flash_msg:
        flash(flash_msg, "error")
    return render_template("notes.html", notes=rows, view=view,
                           q=request.args.get("q", "").strip(),
                           category=request.args.get("category", "").strip(),
                           note_categories=service.NOTE_CATEGORIES)


@bp.route("/notes/new")
@login_required
def note_new():
    return render_template("note_form.html", editing=None,
                           note_categories=service.NOTE_CATEGORIES)


@bp.route("/notes/<int:note_id>/edit")
@login_required
def note_edit(note_id):
    note_obj, err = service.get_note_for_edit(session["user_id"], note_id)
    if err:
        flash(err, "error")
        return redirect(url_for("services.notes"))
    return render_template("note_form.html", editing=note_obj,
                           note_categories=service.NOTE_CATEGORIES)


@bp.route("/notes/<int:note_id>")
@login_required
def note_view(note_id):
    """صفحة قراءة الملاحظة كاملة (ديناميكية) بكل محتواها المنسق."""
    note_obj, err = service.get_note_view(session["user_id"], note_id)
    if err:
        flash(err, "error")
        return redirect(url_for("services.notes"))
    return render_template("note_view.html", note=note_obj,
                           note_categories=service.NOTE_CATEGORIES)


@bp.route("/notes/save", methods=["POST"])
@login_required
def notes_save():
    ok, msg = service.save_note(
        session["user_id"],
        request.form.get("id", type=int),
        request.form.get("title", "").strip(),
        request.form.get("content", "").strip(),
        request.form.get("category", "other").strip() or "other",
        1 if request.form.get("pinned") else 0,
    )
    flash(msg, "success" if ok else "error")
    return redirect(url_for("services.notes"))


@bp.route("/notes/delete/<int:note_id>", methods=["POST"])
@login_required
def notes_delete(note_id):
    ok, msg = service.delete_note(session["user_id"], note_id)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("services.notes"))


@bp.route("/notes/<int:note_id>/share", methods=["POST"])
@login_required
def notes_share(note_id):
    ok, msg = service.share_note(
        session["user_id"], note_id,
        request.form.get("phone", ""),
        request.form.get("permission", "read"),
    )
    flash(msg, "success" if ok else "error")
    return redirect(url_for("services.notes"))


@bp.route("/notes/<int:note_id>/unshare/<int:share_id>", methods=["POST"])
@login_required
def notes_unshare(note_id, share_id):
    ok, msg = service.unshare_note(session["user_id"], note_id, share_id)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("services.notes"))


# ---------------------------------------------------------------------------
# المالية: مداخيل ومصاريف اليوم + صافي شهر عند الطلب
# ---------------------------------------------------------------------------
# مهام اليوم (لوحة الصفحة الرئيسية)
# ---------------------------------------------------------------------------
@bp.route("/tasks", methods=["POST"])
@login_required
def tasks_add():
    ok, msg = service.add_task(session["user_id"], request.form.get("text", ""))
    flash(msg, "success" if ok else "error")
    return redirect(url_for("root.dashboard"))


@bp.route("/tasks/<int:task_id>/toggle", methods=["POST"])
@login_required
def tasks_toggle(task_id):
    service.toggle_task(session["user_id"], task_id)
    return redirect(url_for("root.dashboard"))


@bp.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
def tasks_delete(task_id):
    ok, msg = service.delete_task(session["user_id"], task_id)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("root.dashboard"))


@bp.route("/tasks/clear-all", methods=["POST"])
@login_required
def tasks_clear_all():
    ok, msg = service.clear_all_tasks(session["user_id"])
    flash(msg, "success" if ok else "error")
    return redirect(url_for("root.dashboard"))


@bp.route("/tasks/clear-stale", methods=["POST"])
@login_required
def tasks_clear_stale():
    ok, msg = service.clear_stale_tasks(session["user_id"])
    flash(msg, "success" if ok else "error")
    return redirect(url_for("root.dashboard"))


# ---------------------------------------------------------------------------
@bp.route("/finances")
@login_required
def finances():
    legacy = _legacy_edit_redirect("tx_id", request.args.get("edit", type=int),
                                   "services.finance_edit")
    if legacy:
        return legacy
    rows, summary, _editing = service.list_finances(
        session["user_id"],
        type_filter=request.args.get("type", "all"),
        q=request.args.get("q", "").strip(),
    )
    month_param = request.args.get("month", "").strip()
    month_data = None
    if month_param:
        parts = month_param.split("-")
        if len(parts) == 2:
            month_data = service.month_summary(session["user_id"], parts[0], parts[1])
    return render_template("finances.html", transactions=rows, editing=None,
                           summary=summary, month_data=month_data,
                           month_param=month_param,
                           q=request.args.get("q", "").strip(),
                           type_filter=request.args.get("type", "all"),
                           today=date.today().isoformat())


@bp.route("/finances/new")
@login_required
def finance_new():
    return render_template("finance_form.html", editing=None,
                           today=date.today().isoformat())


@bp.route("/finances/<int:tx_id>/edit")
@login_required
def finance_edit(tx_id):
    tx = service.get_transaction(session["user_id"], tx_id)
    if not tx:
        flash("الحركة المالية غير موجودة.", "error")
        return redirect(url_for("services.finances"))
    return render_template("finance_form.html", editing=tx,
                           today=date.today().isoformat())


@bp.route("/finances/save", methods=["POST"])
@login_required
def finances_save():
    ok, msg = service.save_transaction(
        session["user_id"],
        request.form.get("id", type=int),
        request.form.get("type", "expense"),
        request.form.get("title", "").strip(),
        request.form.get("amount", "").strip(),
        request.form.get("category", "عام").strip() or "عام",
        request.form.get("date", "").strip(),
        request.form.get("note", "").strip(),
    )
    flash(msg, "success" if ok else "error")
    return redirect(url_for("services.finances"))


@bp.route("/finances/delete/<int:tx_id>", methods=["POST"])
@login_required
def finances_delete(tx_id):
    ok, msg = service.delete_transaction(session["user_id"], tx_id)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("services.finances"))


# ---------------------------------------------------------------------------
# الأحداث والمواعيد
# ---------------------------------------------------------------------------
@bp.route("/events")
@login_required
def events():
    legacy = _legacy_edit_redirect("event_id", request.args.get("edit", type=int),
                                   "services.event_edit")
    if legacy:
        return legacy
    rows, _editing = service.list_events(
        session["user_id"], q=request.args.get("q", "").strip())
    return render_template("events.html", events=rows, editing=None,
                           q=request.args.get("q", "").strip(),
                           today=date.today())


@bp.route("/events/new")
@login_required
def event_new():
    return render_template("event_form.html", editing=None)


@bp.route("/events/<int:event_id>/edit")
@login_required
def event_edit(event_id):
    ev = service.get_event(session["user_id"], event_id)
    if not ev:
        flash("الحدث غير موجود.", "error")
        return redirect(url_for("services.events"))
    return render_template("event_form.html", editing=ev)


@bp.route("/events/save", methods=["POST"])
@login_required
def events_save():
    try:
        remind_before = int(request.form.get("remind_before", 0) or 0)
    except ValueError:
        remind_before = 0
    ok, msg = service.save_event(
        session["user_id"],
        request.form.get("id", type=int),
        request.form.get("title", "").strip(),
        request.form.get("description", "").strip(),
        request.form.get("event_date", "").strip(),
        request.form.get("category", "عام").strip() or "عام",
        remind_before,
    )
    flash(msg, "success" if ok else "error")
    return redirect(url_for("services.events"))


@bp.route("/events/delete/<int:event_id>", methods=["POST"])
@login_required
def events_delete(event_id):
    ok, msg = service.delete_event(session["user_id"], event_id)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("services.events"))


# ---------------------------------------------------------------------------
# الأعضاء (صالة كمال الأجسام): قائمة وبحث، ملف شخصي، تجديد، حضور
# ---------------------------------------------------------------------------
@bp.route("/members")
@login_required
def members():
    rows = service.list_members(session["user_id"],
                                q=request.args.get("q", "").strip())
    return render_template("members.html", members_list=rows,
                           q=request.args.get("q", "").strip())


@bp.route("/members/new")
@login_required
def member_new():
    from datetime import timedelta
    return render_template("member_form.html", editing=None,
                           today=date.today().isoformat(),
                           default_until=(date.today() + timedelta(days=30)).isoformat())


@bp.route("/members/save", methods=["POST"])
@login_required
def members_save():
    ok, msg = service.save_member(
        session["user_id"],
        request.form.get("id", type=int),
        request.form.get("full_name", ""),
        request.form.get("email", ""),
        request.form.get("phone", ""),
        request.form.get("gender", ""),
        request.form.get("birth_date", ""),
        request.form.get("subscription_start", ""),
        request.form.get("paid_until", ""),
        request.form.get("notes", ""),
    )
    flash(msg, "success" if ok else "error")
    member_id = request.form.get("id", type=int)
    if ok and member_id:
        return redirect(url_for("services.member_profile", member_id=member_id))
    if ok:
        return redirect(url_for("services.members"))
    return redirect(url_for("services.member_edit", member_id=member_id)
                    if member_id else url_for("services.member_new"))


@bp.route("/members/<int:member_id>")
@login_required
def member_profile(member_id):
    member = service.get_member(session["user_id"], member_id)
    if not member:
        flash("العضو غير موجود.", "error")
        return redirect(url_for("services.members"))
    return render_template("member_profile.html", member=member)


@bp.route("/members/<int:member_id>/edit")
@login_required
def member_edit(member_id):
    member = service.get_member(session["user_id"], member_id, with_visits=False)
    if not member:
        flash("العضو غير موجود.", "error")
        return redirect(url_for("services.members"))
    return render_template("member_form.html", editing=member,
                           today=date.today().isoformat(), default_until="")


@bp.route("/members/<int:member_id>/delete", methods=["POST"])
@login_required
def member_delete(member_id):
    ok, msg = service.delete_member(session["user_id"], member_id)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("services.members"))


@bp.route("/members/<int:member_id>/renew", methods=["POST"])
@login_required
def member_renew(member_id):
    ok, msg = service.renew_subscription(session["user_id"], member_id)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("services.member_profile", member_id=member_id))


@bp.route("/members/<int:member_id>/checkin", methods=["POST"])
@login_required
def member_checkin(member_id):
    ok, msg = service.record_visit(session["user_id"], member_id)
    flash(msg, "success" if ok else "error")
    return redirect(request.args.get("next") or url_for("services.members"))
