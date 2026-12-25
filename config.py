# -*- coding: utf-8 -*-
"""إعدادات التطبيق — تُقرأ من متغيرات البيئة حيثما أمكن (آمنة للنشر)."""

import os
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "iron-memory-dev-secret-change-in-production")
    DATABASE = os.environ.get(
        "IRON_MEMORY_DB", os.path.join(BASE_DIR, "data.db")
    )
    # الجلسة: كوكي HttpOnly، تُجدد عند النشاط، صالحة 7 أيام
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)
    SESSION_COOKIE_NAME = "iron_memory_session"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    # حد أعلى لحجم الطلبات: رفع ملفات الاستيراد + صور/فيديوهات الشاشة الثانية
    # (قابل للضبط بمتغير البيئة IRON_MEMORY_MAX_UPLOAD_MB)
    MAX_CONTENT_LENGTH = int(os.environ.get("IRON_MEMORY_MAX_UPLOAD_MB", "64")) * 1024 * 1024
    JSON_AS_ASCII = False
