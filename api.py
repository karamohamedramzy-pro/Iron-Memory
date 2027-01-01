# -*- coding: utf-8 -*-
"""واجهة REST الخاصة بالتطبيق للربط العكسي من أنظمة خارجية:
GET /api/v1/health و GET /api/v1/data (محمية بترويسة X-API-Key)."""

from flask import Blueprint, current_app, jsonify, request

import sync_service
from database import get_db, storage_backend

bp = Blueprint("api", __name__, url_prefix="/api/v1")


def _user_by_token():
    token = request.headers.get("X-API-Key", "") or request.args.get("api_key", "")
    if not token:
        return None
    conn = get_db()
    try:
        user = conn.execute(
            "SELECT id FROM users WHERE api_token=?", (token,)
        ).fetchone()
        return user["id"] if user else None
    finally:
        conn.close()


@bp.route("/health")
def api_health():
    # «storage» يعلن مكان التخزين الفعلي دائماً: supabase-postgresql
    # أو sqlite-local — لا ادعاءات خفية: ما لم تره هنا ليس مكان بياناتك.
    return jsonify({
        "status": "ok",
        "app": "الذاكرة الحديدية",
        "storage": storage_backend(),
        "demo_mode": bool(current_app.config.get("DEMO_MODE", True)),
    })


@bp.route("/data")
def api_data():
    uid = _user_by_token()
    if not uid:
        return jsonify({"error": "invalid or missing API key"}), 401
    return jsonify(sync_service.collect_user_data(uid))
