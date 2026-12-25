# -*- coding: utf-8 -*-
"""معالجات أخطاء مركزية: صفحات خطأ عربية/مترجمة بدل آثار الأخطاء الخام، وتسجيل في السجل."""

from flask import jsonify, render_template, request


def _error_response(code, title_key):
    if request.path.startswith("/api/"):
        return jsonify({"error": title_key, "code": code}), code
    return render_template("error.html", code=code, title_key=title_key), code


def register_error_handlers(app):
    @app.errorhandler(403)
    def handle_403(_exc):
        return _error_response(403, "error_403_title")

    @app.errorhandler(404)
    def handle_404(_exc):
        return _error_response(404, "error_404_title")

    @app.errorhandler(500)
    def handle_500(exc):
        app.logger.exception("خطأ خادم داخلي: %s", exc)
        return _error_response(500, "error_500_title")
