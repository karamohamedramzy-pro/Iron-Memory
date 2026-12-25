# -*- coding: utf-8 -*-
"""الترجمة الدولية (i18n): تحميل قواميس locales/*.json، لغة الواجهة الحالية،
ومسار تغيير اللغة. القوالب تستعمل الدالتين t() و translate_message()."""

import json
import os

from flask import Blueprint, g, redirect, request, session, url_for

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOCALES_DIR = os.path.join(BASE_DIR, "locales")
SUPPORTED_LANGS = ("ar", "en", "fr")
DEFAULT_LANG = "ar"


def _load_translations():
    translations = {}
    for lang in SUPPORTED_LANGS:
        path = os.path.join(LOCALES_DIR, lang + ".json")
        with open(path, encoding="utf-8") as fh:
            translations[lang] = json.load(fh)
    return translations


TRANSLATIONS = _load_translations()

# عكس القاموس العربي لمطابقة رسائل flash الثابتة وترجمتها تلقائياً
_REVERSE_AR = {}
for _key, _ar_text in TRANSLATIONS[DEFAULT_LANG].items():
    _REVERSE_AR.setdefault(_ar_text, _key)

bp = Blueprint("i18n", __name__)


def current_lang():
    return getattr(g, "lang", DEFAULT_LANG) or DEFAULT_LANG


def t(key):
    """ترجمة مفتاح إلى لغة الواجهة الحالية (والاحتياط بالعربية ثم بالمفتاح نفسه)."""
    lang = current_lang()
    return TRANSLATIONS.get(lang, {}).get(
        key, TRANSLATIONS[DEFAULT_LANG].get(key, key)
    )


def translate_message(message):
    """ترجمة رسالة flash ثابتة عبر عكس القاموس العربي؛ الديناميكية تبقى كما هي."""
    lang = current_lang()
    if lang == DEFAULT_LANG:
        return message
    key = _REVERSE_AR.get(message)
    if key:
        return TRANSLATIONS.get(lang, {}).get(key, message)
    return message


@bp.route("/set-language/<lang>")
def set_language(lang):
    if lang not in SUPPORTED_LANGS:
        lang = DEFAULT_LANG
    next_url = request.args.get("next", "") or url_for("root.dashboard")
    if not next_url.startswith("/") or next_url.startswith("//"):
        next_url = url_for("root.dashboard")
    resp = redirect(next_url)
    resp.set_cookie("lang", lang, max_age=60 * 60 * 24 * 365,
                    samesite="Lax", httponly=False)
    return resp


def register_i18n(app):
    """تسجيل بلوبرنت اللغة ومعالجات before_request وسياق القوالب."""
    app.register_blueprint(bp)

    @app.before_request
    def _set_language():
        lang = request.cookies.get("lang") or session.get("lang") or DEFAULT_LANG
        if lang not in SUPPORTED_LANGS:
            lang = DEFAULT_LANG
        g.lang = lang
        g.dir = "rtl" if lang == "ar" else "ltr"
        if session.get("user_id"):
            session.permanent = True

    @app.context_processor
    def _inject_i18n():
        lang = current_lang()
        return {
            "t": t,
            "translate_message": translate_message,
            "current_lang": lang,
            "current_dir": "rtl" if lang == "ar" else "ltr",
        }
