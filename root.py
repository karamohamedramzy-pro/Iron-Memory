# -*- coding: utf-8 -*-
"""الصفحات الجذرية: الصفحة الرئيسية (/)، صفحة الخدمات (/services)،
وصفحة من نحن (/about) مع دليل الاستعمال."""

from datetime import date
from pathlib import Path

from flask import Blueprint, render_template, send_file, session

import media_service
from i18n import current_lang
import service
import utils
from auth import login_required

bp = Blueprint("root", __name__)

# أدلة الاستعمال بثلاث لغات في مجلد guides/ (ملف نصي للقراءة في الصفحة
# وملف PDF جاهز للتحميل لكل لغة).
GUIDES_DIR = Path(__file__).resolve().parent / "guides"


def _guide_file(suffix):
    path = GUIDES_DIR / f"guide-{current_lang()}.{suffix}"
    return path if path.exists() else GUIDES_DIR / f"guide-ar.{suffix}"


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
    # صفحة عامة (دون دخول)
    return render_template("about.html")


@bp.route("/about/guide")
def about_guide():
    # قراءة دليل الاستعمال داخل المتصفح: نحوّل Markdown إلى HTML
    # آمن ونعرضه في صفحة مستقلة (المستخدمون لا يعرفون Markdown).
    guide_text = _guide_file("md").read_text(encoding="utf-8")
    return render_template("guide.html",
                           guide_html=utils.render_markdown(guide_text))


@bp.route("/about/guide/download")
def about_guide_download():
    # تحميل دليل الاستعمال بصيغة PDF بلغة الواجهة المختارة حالياً.
    lang = current_lang()
    return send_file(_guide_file("pdf"), as_attachment=True,
                     download_name=f"IronMemory-Guide-{lang.upper()}.pdf",
                     mimetype="application/pdf")
