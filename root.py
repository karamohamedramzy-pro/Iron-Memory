# -*- coding: utf-8 -*-
"""الصفحات الجذرية: الصفحة الرئيسية (/)، صفحة الخدمات (/services)،
وصفحة من نحن (/about) مع دليل الاستعمال ورمز QR لرابط التطبيق."""

from datetime import date
from pathlib import Path

from flask import (Blueprint, Response, render_template, send_file, session,
                   url_for)

import media_service
import qr_service
import service
import utils
from auth import login_required

bp = Blueprint("root", __name__)

# ملف دليل الاستعمال (Markdown) في جذر المشروع: يُقرأ ويُعرض في صفحة،
# ويُحمَّل كما هو عند طلب التحميل.
GUIDE_FILE = Path(__file__).resolve().parent / "GUIDE.md"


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
    # صفحة عامة (دون دخول): الرابط الحالي للتطبيق يُمرَّر لعرضه في
    # حقل النسخ تحت رمز QR (نفس الرابط المشفّر في الرمز تماماً).
    return render_template(
        "about.html",
        app_url=url_for("root.dashboard", _external=True))


@bp.route("/about/qr")
def about_qr():
    # رمز QR لرابط التطبيق الحالي (من عنوان الطلب): عند التشغيل
    # المحلي يشير للرابط المحلي، وبعد النشر يشير تلقائياً للرابط الدائم.
    svg = qr_service.make_qr_svg(url_for("root.dashboard", _external=True))
    if svg is None:
        return "QR unavailable: install requirements (segno).", 503
    return Response(svg, mimetype="image/svg+xml")


@bp.route("/about/guide")
def about_guide():
    # قراءة دليل الاستعمال داخل المتصفح: نحوّل Markdown إلى HTML
    # آمن ونعرضه في صفحة مستقلة (المستخدمون لا يعرفون Markdown).
    guide_text = GUIDE_FILE.read_text(encoding="utf-8")
    return render_template("guide.html",
                           guide_html=utils.render_markdown(guide_text))


@bp.route("/about/guide/download")
def about_guide_download():
    # تحميل ملف الدليل نفسه بصيغة .md.
    return send_file(GUIDE_FILE, as_attachment=True,
                     download_name="GUIDE.md",
                     mimetype="text/markdown; charset=utf-8")
