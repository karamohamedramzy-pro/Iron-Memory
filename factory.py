# -*- coding: utf-8 -*-
"""مصنع التطبيق (Application Factory): يبني تطبيق Flask ويسجل كل الوحدات المنفصلة.
لا يحتوي منطق صفحات: مهمته التجميع فقط (Config + DB + i18n + Security + Blueprints)."""

from flask import Flask

from api import bp as api_bp
from auth import bp as auth_bp
from config import Config
from database import init_db, storage_backend, validate_storage_settings
from display import bp as display_bp
from errors import register_error_handlers
from i18n import register_i18n
from root import bp as root_bp
from security import register_security
from services import bp as services_bp
from sync import bp as sync_bp


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    try:
        app.json.ensure_ascii = False
    except AttributeError:
        pass

    # التخزين: نرفض أي إعداد ناقص يوحي بـ Supabase دون رابط قاعدة
    # حقيقي (بدل التخزين المحلي الصامت)، ثم ننشئ الجداول ونرحّل.
    validate_storage_settings(
        app.config.get("DATABASE_URL", ""),
        app.config.get("SUPABASE_URL", ""),
        app.config.get("SUPABASE_PUBLISHABLE_KEY", ""),
    )
    init_db(app.config.get("DATABASE"), app.config.get("DATABASE_URL"))
    app.logger.info("التخزين الحالي: %s",
                    storage_backend(app.config.get("DATABASE_URL", "")))

    # الترجمة واللغة
    register_i18n(app)

    # الأمان: CSRF وترويسات الحماية
    register_security(app)

    # معالجات الأخطاء المركزية
    register_error_handlers(app)

    # الصفحات مقسمة حسب المهمة
    app.register_blueprint(auth_bp)
    app.register_blueprint(root_bp)
    app.register_blueprint(services_bp)
    app.register_blueprint(sync_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(display_bp)

    return app
