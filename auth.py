# -*- coding: utf-8 -*-
"""المصادقة والجلسة: تسجيل الدخول، إنشاء حساب، الخروج، وحارس الصفحات المحمية.
ملاحظة تسمية: auth (اختصار authentication) وهو الاسم الصحيح بدل aut."""

import secrets
from functools import wraps

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db
from utils import is_valid_phone, normalize_phone

bp = Blueprint("auth", __name__)


def login_required(view):
    """حارس الجلسة: لا دخول لأي صفحة محمية دون جلسة تسجيل دخول صحيحة.
    جلسة الوضع التجريبي (demo) للاطلاع فقط: أي محاولة كتابة (POST) تُحوَّل
    إلى صفحة التسجيل لينشئ الزائر حسابه أولاً."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("user_id") is None:
            flash("يرجى تسجيل الدخول أولاً.", "warning")
            return redirect(url_for("auth.login"))
        if session.get("demo") and request.method == "POST":
            flash("وضع التجربة للاطلاع فقط: أنشئ حسابك أولاً لإضافة بياناتك وحفظها.", "warning")
            return redirect(url_for("auth.register"))
        return view(*args, **kwargs)
    return wrapped


def _start_session(user_id, username, demo=False):
    """إنشاء جلسة نظيفة جديدة (تدمير أي جلسة سابقة لمنع Session Fixation)."""
    session.clear()
    session.permanent = True
    session["user_id"] = user_id
    session["username"] = username
    if demo:
        session["demo"] = 1


def _is_demo_login(username, password):
    """هل بيانات الدخول هي بيانات الوضع التجريبي الوهمي (demo/123456)؟
    تُفحص قبل أي بحث في القاعدة، ويُحجز الاسم نفسه عند التسجيل."""
    return (current_app.config.get("DEMO_MODE", True)
            and username == current_app.config.get("DEMO_USERNAME", "demo")
            and password == current_app.config.get("DEMO_PASSWORD", "123456"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = normalize_phone(request.form.get("phone", ""))
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        def fail(message):
            # إعادة عرض النموذج بنفس القيم المدخلة ورسالة الخطأ واضحة للمستخدم
            flash(message, "error")
            return render_template(
                "register.html",
                form={"username": username, "email": email, "phone": phone})

        if not username or not email or not phone or not password:
            return fail("يرجى ملء جميع الحقول بما فيها رقم الهاتف.")
        if not is_valid_phone(phone):
            return fail("رقم الهاتف غير صحيح. أدخل رقماً من 10 أرقام مثل 0551234567.")
        if password != confirm:
            return fail("كلمتا المرور غير متطابقتين.")
        if len(password) < 8:
            return fail("كلمة المرور يجب أن تكون 8 أحرف على الأقل.")
        if username == current_app.config.get("DEMO_USERNAME", "demo"):
            # الاسم محجوز للوضع التجريبي الوهمي: حساب حقيقي بهذا الاسم
            # لن يستعمله الدخول أبداً لأن فحص التجربة يسبق القاعدة.
            return fail("اسم المستخدم هذا مخصص للوضع التجريبي. اختر اسماً آخر.")

        conn = get_db()
        try:
            # فحص كل حقل على حدة ليعرف المستخدم بالضبط ما المستعمل من قبل
            if conn.execute("SELECT id FROM users WHERE username=?",
                            (username,)).fetchone():
                return fail("اسم المستخدم هذا مستخدم من قبل. اختر اسماً آخر.")
            if conn.execute("SELECT id FROM users WHERE LOWER(email)=LOWER(?)",
                            (email,)).fetchone():
                return fail("هذا البريد الإلكتروني مستخدم من قبل في حساب آخر. "
                            "جرّب بريداً آخر أو سجّل الدخول بحسابك الحالي.")
            if conn.execute("SELECT id FROM users WHERE phone=?",
                            (phone,)).fetchone():
                return fail("رقم الهاتف هذا مستخدم من قبل في حساب آخر. "
                            "جرّب رقماً آخر أو سجّل الدخول بحسابك الحالي.")
            token = secrets.token_hex(16)
            cur = conn.execute(
                "INSERT INTO users (username, email, phone, password_hash, api_token) "
                "VALUES (?,?,?,?,?)",
                (username, email, phone, generate_password_hash(password), token),
            )
            uid = cur.lastrowid
            conn.commit()
        finally:
            conn.close()

        _start_session(uid, username)
        flash("تم إنشاء حسابك بنجاح. مرحباً بك في الذاكرة الحديدية.", "success")
        return redirect(url_for("root.dashboard"))
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        # الوضع التجريبي أولاً وقبل أي استعلام في القاعدة: demo/123456
        # جلسة وهمية للاطلاع فقط (user_id=-1، بلا أي صف) في كل البيئات —
        # حتى لو وُجد صف حقيقي قديم بهذا الاسم في قاعدة محلية سابقة
        # (كان بذرُه يجعل الدخول التجريبي حساباً عادياً قابلاً للكتابة).
        if _is_demo_login(username, password):
            _start_session(-1, username, demo=True)
            flash("أنت الآن في وضع التجربة للاطلاع على التطبيق. لإضافة بياناتك وحفظها، أنشئ حسابك من صفحة التسجيل.", "warning")
            return redirect(url_for("root.dashboard"))
        conn = get_db()
        try:
            user = conn.execute(
                "SELECT * FROM users WHERE username=? OR email=? OR phone=?",
                (username, username.lower(), normalize_phone(username)),
            ).fetchone()
        finally:
            conn.close()
        if user and user["password_hash"] and check_password_hash(user["password_hash"], password):
            _start_session(user["id"], user["username"])
            flash("تم تسجيل الدخول بنجاح.", "success")
            return redirect(url_for("root.dashboard"))
        flash("بيانات الدخول غير صحيحة. تحقق من اسم المستخدم وكلمة المرور.", "error")
        return redirect(url_for("auth.login"))
    return render_template("login.html")


@bp.route("/logout")
def logout():
    """تدمير الجلسة كلياً عند الخروج."""
    session.clear()
    flash("تم تسجيل الخروج.", "success")
    return redirect(url_for("auth.login"))
