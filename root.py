# -*- coding: utf-8 -*-
"""الصفحات الجذرية: الصفحة الرئيسية (/)، صفحة الخدمات (/services)،
وصفحة من نحن (/about) مع دليل الاستعمال."""

from datetime import date
from pathlib import Path

from flask import (Blueprint, flash, redirect, render_template, send_file,
                   session, url_for)

from database import get_db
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
    images, videos = media_service.list_media(uid)
    latest_notes = service.get_latest_notes(uid, limit=1, pinned_first=False)
    return render_template(
        "dashboard.html",
        today=date.today(),
        tasks_panel=service.get_tasks_panel(uid),
        latest_note=latest_notes[0] if latest_notes else None,
        nearest_event=service.get_nearest_event(uid),
        media_images=images,
        media_videos=videos,
        display_settings=media_service.get_display_settings(uid),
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


@bp.route("/custom-version")
@login_required
def custom_version():
    """صفحة «النسخة الخاصة»: طلب خدمات إضافية عبر واتساب + تحميل بياناتي.
    البريد ورقم الهاتف يُملآن تلقائياً من حساب المستخدم الحالي."""
    conn = get_db()
    try:
        row = conn.execute("SELECT email, phone FROM users WHERE id=?",
                           (session["user_id"],)).fetchone()
    finally:
        conn.close()
    return render_template(
        "custom_version.html",
        user_email=row["email"] if row else "",
        user_phone=(row["phone"] or "") if row else "")


@bp.route("/about/support", methods=["POST"])
def about_support():
    """زر دعم المشروع: صفحة إتمام الدفع قادمة في تحديث لاحق — نعيده لمن نحن.
    هذا الجزء لم يكتمل بعد: نخبره بالحقيقة ونعيده لصفحة «من نحن»."""
    flash("هذا الجزء ما زال قيد العمل عليه ولم يكتمل بعد. شكراً لك على دعمك للمشروع!", "warning")
    return redirect(url_for("root.about"))


@bp.route("/about/guide/download")
def about_guide_download():
    # تحميل دليل الاستعمال بصيغة PDF بلغة الواجهة المختارة حالياً.
    lang = current_lang()
    return send_file(_guide_file("pdf"), as_attachment=True,
                     download_name=f"IronMemory-Guide-{lang.upper()}.pdf",
                     mimetype="application/pdf")
