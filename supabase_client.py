# -*- coding: utf-8 -*-
"""عميل Supabase (REST عبر مكتبة supabase الرسمية) — تجهيز لمراحل لاحقة.

الرابط والمفتاح المنشور يُقرآن من config (متغيرات البيئة / ملف .env).
العميل لا يُستعمل حالياً في مسارات الطلبات: قاعدة التطبيق الأساسية تبقى
PostgreSQL مباشرة عبر DATABASE_URL، وهذا العميل جاهز عند الحاجة لخدمات
Supabase الإضافية (Storage أو Auth) دون أي تغيير في الإعدادات.
"""

from flask import current_app, has_app_context

from config import Config


def _settings():
    if has_app_context():
        return (current_app.config.get("SUPABASE_URL", ""),
                current_app.config.get("SUPABASE_PUBLISHABLE_KEY", ""))
    return Config.SUPABASE_URL, Config.SUPABASE_PUBLISHABLE_KEY


def supabase_enabled():
    """هل ضبط المستخدم رابط Supabase ومفتاحه المنشور؟"""
    url, key = _settings()
    return bool(url and key)


def get_client():
    """عميل Supabase جاهز أو None إن لم تُضبط الإعدادات."""
    if not supabase_enabled():
        return None
    from supabase import create_client
    url, key = _settings()
    return create_client(url, key)


def health_check():
    """فحص سريع: هل يستطيع العميل قراءة صف واحد من جدول users؟"""
    client = get_client()
    if client is None:
        return False
    try:
        client.table("users").select("id").limit(1).execute()
        return True
    except Exception:
        return False
