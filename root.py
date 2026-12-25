# -*- coding: utf-8 -*-
"""الصفحات الجذرية: الصفحة الرئيسية (/)، صفحة الخدمات (/services)، وصفحة من نحن (/about)."""

from datetime import date

from flask import Blueprint, render_template, session

import media_service
import service
from auth import login_required

bp = Blueprint("root", __name__)


@bp.route("/")
@login_required
def dashboard():
    uid = session["user_id"]
    stats, upcoming, recent_tx = service.get_dashboard_stats(uid)
    images, videos = media_service.list_media(uid)
    return render_template("dashboard.html", stats=stats, upcoming=upcoming,
                           recent_tx=recent_tx, today=date.today(),
                           media_images=images, media_videos=videos,
                           display_settings=media_service.get_display_settings(uid),
                           latest_notes=service.get_latest_notes(uid, limit=3),
                           note_categories=service.NOTE_CATEGORIES)


@bp.route("/services")
@login_required
def services():
    uid = session["user_id"]
    stats, upcoming, recent_tx = service.get_dashboard_stats(uid)
    return render_template("services.html", stats=stats, upcoming=upcoming,
                           recent_tx=recent_tx,
                           latest_notes=service.get_latest_notes(uid, limit=3),
                           note_categories=service.NOTE_CATEGORIES)


@bp.route("/about")
def about():
    # صفحة عامة (دون دخول) — محتواها سيُحدَّد لاحقاً
    return render_template("about.html")
