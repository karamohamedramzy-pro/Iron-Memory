# -*- coding: utf-8 -*-
"""متحكمات صفحات الخدمات الثلاث: الملاحظات، المداخيل والمصاريف، المواعيد.
كل دالة هنا رفيعة: تقرأ النموذج، تنادي طبقة service.py، ثم تعرض القالب أو تعيد التوجيه."""

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

import service
from auth import login_required

bp = Blueprint("services", __name__)


# ---------------------------------------------------------------------------
# الملاحظات
# ---------------------------------------------------------------------------
@bp.route("/notes")
@login_required
def notes():
    rows, editing, flash_msg = service.list_notes(
        session["user_id"],
        q=request.args.get("q", "").strip(),
        edit_id=request.args.get("edit", type=int),
    )
    if flash_msg:
        flash(flash_msg, "error")
    return render_template("notes.html", notes=rows, editing=editing,
                           q=request.args.get("q", "").strip())


@bp.route("/notes/save", methods=["POST"])
@login_required
def notes_save():
    ok, msg = service.save_note(
        session["user_id"],
        request.form.get("id", type=int),
        request.form.get("title", "").strip(),
        request.form.get("content", "").strip(),
        request.form.get("category", "عام").strip() or "عام",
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
# المداخيل والمصاريف
# ---------------------------------------------------------------------------
@bp.route("/finances")
@login_required
def finances():
    rows, summary, editing = service.list_finances(
        session["user_id"],
        type_filter=request.args.get("type", "all"),
        edit_id=request.args.get("edit", type=int),
    )
    return render_template("finances.html", transactions=rows, editing=editing,
                           summary=summary,
                           type_filter=request.args.get("type", "all"),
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
# المواعيد والأحداث
# ---------------------------------------------------------------------------
@bp.route("/events")
@login_required
def events():
    rows, editing = service.list_events(
        session["user_id"], edit_id=request.args.get("edit", type=int))
    return render_template("events.html", events=rows, editing=editing,
                           today=date.today())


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
