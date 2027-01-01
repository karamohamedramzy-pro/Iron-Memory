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


def _load_dotenv():
    """قراءة ملف .env الاختياري محلياً (مُستثنى من Git) دون أي مكتبة خارجية.
    على الاستضافة تُضبط المتغيرات من لوحة التحكم مباشرة فلا حاجة لهذا الملف."""
    path = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(path):
        return
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(),
                                      value.strip().strip('"').strip("'"))
    except OSError:
        pass


_load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "iron-memory-dev-secret-change-in-production")
    DATABASE = os.environ.get(
        "IRON_MEMORY_DB", os.path.join(BASE_DIR, "data.db")
    )
    # قاعدة حقيقية على Supabase/PostgreSQL (المرحلة الثانية — فرع deploy).
    # تُضبط من متغيرات البيئة فقط ولا تُوضع قيمها أبداً داخل الكود.
    DATABASE_URL = (os.environ.get("IRON_MEMORY_DATABASE_URL")
                    or os.environ.get("DATABASE_URL", ""))
    # رابط مشروع Supabase والمفتاح المنشور: تُقرآن لغاية واحدة — كشف
    # «نية» استعمال Supabase. التطبيق لا يخزّن بهما أبداً (المفتاح المنشور
    # لتطبيقات المتصفح عبر REST)؛ فإن وُجدا دون DATABASE_URL أوقف
    # database.validate_storage_settings التشغيلَ بخطأ واضح بدل التخزين
    # المحلي الصامت الذي يوحي كذباً أن البيانات على Supabase.
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
    SUPABASE_PUBLISHABLE_KEY = (os.environ.get("SUPABASE_PUBLISHABLE_KEY")
                                or os.environ.get("SUPABASE_ANON_KEY", ""))
    # الوضع التجريبي الوهمي: دخول demo للاطلاع فقط (لا صف في القاعدة، ولا كتابة)
    DEMO_MODE = _env_bool("IRON_MEMORY_DEMO_MODE", True)
    DEMO_USERNAME = os.environ.get("IRON_MEMORY_DEMO_USERNAME", "demo")
    DEMO_PASSWORD = os.environ.get("IRON_MEMORY_DEMO_PASSWORD", "123456")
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
