# -*- coding: utf-8 -*-
"""متحكمات الشاشة الثانية (نافذة العرض): صفحة العرض الكبيرة،
بياناتها الحية JSON، وعمليات إدارة معرض الوسائط الذي يرفعه المدرب من جهازه."""

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for

import media_service
from auth import login_required

bp = Blueprint("display", __name__)


@bp.route("/display")
@login_required
def display_page():
    """صفحة النافذة الثانية: تعرض الصور بالتناوب أو الفيديو على كامل الشاشة."""
    return render_template("display.html")


@bp.route("/display/data")
@login_required
def display_data():
    """بيانات حية تقرأها صفحة العرض كل ثوانٍ (وضع/ترتيب/ملفات جديدة)."""
    return jsonify(media_service.get_display_payload(session["user_id"]))


@bp.route("/display/upload", methods=["POST"])
@login_required
def display_upload():
    files = request.files.getlist("file")
    ok, msg = media_service.save_uploads(session["user_id"], files)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("root.dashboard") + "#second-screen")


@bp.route("/display/media/<int:media_id>/delete", methods=["POST"])
@login_required
def display_media_delete(media_id):
    ok, msg = media_service.delete_media(session["user_id"], media_id)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("root.dashboard") + "#second-screen")


@bp.route("/display/media/<int:media_id>/move", methods=["POST"])
@login_required
def display_media_move(media_id):
    ok, msg = media_service.move_media(
        session["user_id"], media_id, request.form.get("direction", ""))
    flash(msg, "success" if ok else "error")
    return redirect(url_for("root.dashboard") + "#second-screen")


@bp.route("/display/mode", methods=["POST"])
@login_required
def display_mode():
    ok, msg = media_service.set_display_mode(
        session["user_id"], request.form.get("mode", "images"))
    flash(msg, "success" if ok else "error")
    return redirect(url_for("root.dashboard") + "#second-screen")


@bp.route("/display/video/<int:media_id>/activate", methods=["POST"])
@login_required
def display_activate_video(media_id):
    ok, msg = media_service.activate_video(session["user_id"], media_id)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("root.dashboard") + "#second-screen")
