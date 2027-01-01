# -*- coding: utf-8 -*-
"""نقطة دخول التطبيق فقط: يستورد مصنع التطبيق، يبني التطبيق، ويشغّله محلياً.
لا يحتوي أي منطق صفحات أو قاعدة بيانات أو ترجمة — كل ذلك في وحداته الخاصة:
  factory.py   تجميع التطبيق وتسجيل الوحدات
  config.py    الإعدادات من البيئة
  database.py  التخزين (SQLite محلياً أو PostgreSQL على Supabase) والترحيل
  auth.py      تسجيل الدخول والحساب والجلسة
  root.py      الصفحة الرئيسية والخدمات ومن نحن
  services.py  متحكمات الملاحظات والمداخيل والمواعيد
  service.py   المنطق التجاري لتلك الخدمات
  sync.py      تنزيل بيانات المستخدم الحالي (JSON/SQL) فقط
  sync_service.py جمع بيانات المستخدم وتصديرها (JSON/SQL)
  api.py       واجهة REST الخاصة بالتطبيق
  i18n.py      الترجمة (locales/*.json) وتغيير اللغة
  security.py  CSRF وترويسات الأمان
  errors.py    صفحات الأخطاء
  utils.py     دوال صغيرة (هاتف، أيام)
الاستضافة: gunicorn app:app  |  PythonAnywhere: wsgi.py يستورد application من هنا.
"""

import os

from factory import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "").strip().lower() in ("1", "true", "yes")
    app.run(host="0.0.0.0", port=port, debug=debug)
