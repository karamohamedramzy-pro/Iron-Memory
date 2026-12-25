# -*- coding: utf-8 -*-
"""الأمان: رمز CSRF لكل نماذج POST، ترويسات حماية HTTP، ومنع تخزين صفحات الجلسة مؤقتاً."""

import secrets
from hmac import compare_digest

from flask import abort, request, session


def csrf_token():
    """إرجاع (أو توليد) رمز CSRF الخاص بجلسة المستخدم الحالي."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def _csrf_valid():
    expected = session.get("_csrf_token", "")
    provided = request.form.get("csrf_token", "")
    return bool(expected) and bool(provided) and compare_digest(expected, provided)


def register_security(app):
    @app.context_processor
    def _inject_csrf():
        return {"csrf_token": csrf_token}

    @app.before_request
    def _csrf_protect():
        # كل POST من النماذج يتطلب رمز CSRF صحيحاً؛ الـ API العام يستعمل مفتاحاً بدل ذلك
        if request.method != "POST":
            return None
        endpoint = request.endpoint or ""
        if endpoint.startswith("api."):
            return None
        if not _csrf_valid():
            abort(403)
        return None

    @app.after_request
    def _security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        # خصوصية: صفحات المستخدم المسجل لا تُخزَّن في كاش المتصفح
        if session.get("user_id") and response.content_type and \
                response.content_type.startswith("text/html"):
            response.headers["Cache-Control"] = "no-store"
        return response
