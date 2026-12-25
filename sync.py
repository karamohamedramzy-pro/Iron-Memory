# -*- coding: utf-8 -*-
"""متحكمات صفحة المزامنة الخارجية: تعرض الإعدادات وتنادي sync_service.py لتنفيذ الاتصال الفعلي."""

import io
import json

import os

from flask import (Blueprint, abort, flash, redirect, render_template,
                       request, send_file, send_from_directory, session, url_for)

import sync_service
from auth import login_required

bp = Blueprint("sync", __name__)


@bp.route("/sync")
@login_required
def sync_page():
    uid = session["user_id"]
    return render_template(
        "sync.html",
        settings=sync_service.get_sync_settings(uid),
        api_token=sync_service.get_api_token(uid),
    )


@bp.route("/sync/settings", methods=["POST"])
@login_required
def sync_settings_save():
    sync_service.save_sync_settings(
        session["user_id"],
        request.form.get("api_base_url", "").strip(),
        request.form.get("api_endpoint", "").strip(),
        request.form.get("api_key", "").strip(),
        1 if request.form.get("enabled") else 0,
    )
    flash("تم حفظ إعدادات المزامنة الخارجية.", "success")
    return redirect(url_for("sync.sync_page"))


@bp.route("/sync/test", methods=["POST"])
@login_required
def sync_test():
    ok, msg = sync_service.test_connection(session["user_id"])
    flash(msg, "success" if ok else "error")
    return redirect(url_for("sync.sync_page"))


@bp.route("/sync/push", methods=["POST"])
@login_required
def sync_push():
    ok, msg = sync_service.push_data(session["user_id"])
    flash(msg, "success" if ok else "error")
    return redirect(url_for("sync.sync_page"))


@bp.route("/sync/pull", methods=["POST"])
@login_required
def sync_pull():
    ok, msg = sync_service.pull_data(session["user_id"])
    flash(msg, "success" if ok else "error")
    return redirect(url_for("sync.sync_page"))


@bp.route("/sync/export")
@login_required
def sync_export():
    data = sync_service.collect_user_data(session["user_id"])
    buf = io.BytesIO(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    return send_file(buf, mimetype="application/json", as_attachment=True,
                     download_name="iron_memory_export.json")


@bp.route("/sync/import", methods=["POST"])
@login_required
def sync_import():
    file = request.files.get("file")
    if not file or not file.filename:
        flash("اختر ملف JSON أولاً.", "error")
        return redirect(url_for("sync.sync_page"))
    try:
        data = json.loads(file.read().decode("utf-8"))
        counts = sync_service.import_data(session["user_id"], data)
        flash(f"تم الاستيراد: {counts['notes']} ملاحظة، "
              f"{counts['transactions']} حركة مالية، {counts['events']} حدث، "
              f"{counts['members']} عضو.", "success")
    except Exception as exc:
        flash(f"تعذر استيراد الملف: {exc}", "error")
    return redirect(url_for("sync.sync_page"))


@bp.route("/sync/sql-dump")
@login_required
def sync_sql_dump():
    """تحميل نسخة .sql من القاعدة المحلية الخاصة بالمستخدم الحالي."""
    dump = sync_service.generate_sql_dump(session["user_id"])
    buf = io.BytesIO(dump.encode("utf-8"))
    return send_file(buf, mimetype="application/sql", as_attachment=True,
                     download_name="iron_memory_local.sql")


@bp.route("/sync/schema/<name>")
@login_required
def sync_schema(name):
    """تحميل ملفات مخطط قاعدة البيانات الجاهزة (SQL / MongoDB) من جذر المشروع."""
    allowed = {"schema.sql", "schema.mongodb.js"}
    if name not in allowed:
        abort(404)
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return send_from_directory(base_dir, name, as_attachment=True)
