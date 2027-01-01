# -*- coding: utf-8 -*-
"""تنزيل بيانات المستخدم الحالي فقط (JSON / SQL / مخططات جاهزة).

حُذفت صفحة «المزامنة الخارجية» وواجهة الربط الخارجي من التطبيق؛
لم يبق في هذه الوحدة إلا روابط التحميل التي تقرأ بيانات صاحب الجلسة
حصرياً عبر sync_service (بلا وصول لبيانات أي مستخدم آخر).
"""

import io
import json
import os

from flask import Blueprint, abort, send_file, send_from_directory, session

import sync_service
from auth import login_required

bp = Blueprint("sync", __name__)


@bp.route("/sync/export")
@login_required
def sync_export():
    """تحميل كل بيانات المستخدم الحالي وحده بصيغة JSON."""
    data = sync_service.collect_user_data(session["user_id"])
    buf = io.BytesIO(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    return send_file(buf, mimetype="application/json", as_attachment=True,
                     download_name="iron_memory_export.json")


@bp.route("/sync/sql-dump")
@login_required
def sync_sql_dump():
    """تحميل نسخة .sql من القاعدة المحلية الخاصة بالمستخدم الحالي."""
    dump = sync_service.generate_sql_dump(session["user_id"])
    buf = io.BytesIO(dump.encode("utf-8"))
    return send_file(buf, mimetype="application/sql", as_attachment=True,
                     download_name="iron_memory_dump.sql")


@bp.route("/sync/schema/<name>")
@login_required
def sync_schema(name):
    """تحميل ملفات مخطط قاعدة البيانات الجاهزة (SQL / MongoDB) من جذر المشروع."""
    allowed = {"schema.supabase.sql", "schema.mongodb.js"}
    if name not in allowed:
        abort(404)
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return send_from_directory(base_dir, name, as_attachment=True)
