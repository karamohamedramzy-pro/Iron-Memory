# -*- coding: utf-8 -*-
"""المصادقة والجلسة: تسجيل الدخول، إنشاء حساب، الخروج، وحارس الصفحات المحمية.
ملاحظة تسمية: auth (اختصار authentication) وهو الاسم الصحيح بدل aut."""

import json
import re
import secrets
import urllib.parse
import urllib.request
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
                "register.html", google_enabled=_google_enabled(),
                form={"username": username, "email": email, "phone": phone})

        if not username or not email or not phone or not password:
            return fail("يرجى ملء جميع الحقول بما فيها رقم الهاتف.")
        if not is_valid_phone(phone):
            return fail("رقم الهاتف غير صحيح. أدخل رقماً من 10 أرقام مثل 0551234567.")
        if password != confirm:
            return fail("كلمتا المرور غير متطابقتين.")
        if len(password) < 8:
            return fail("كلمة المرور يجب أن تكون 8 أحرف على الأقل.")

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
            conn.execute("INSERT INTO sync_settings (user_id) VALUES (?)", (uid,))
            conn.commit()
        finally:
            conn.close()

        _start_session(uid, username)
        flash("تم إنشاء حسابك بنجاح. مرحباً بك في الذاكرة الحديدية.", "success")
        return redirect(url_for("root.dashboard"))
    return render_template("register.html", google_enabled=_google_enabled())


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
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
        # الوضع التجريبي الوهمي: demo/123456 يدخل للاطلاع فقط دون أي صف في
        # القاعدة (user_id=-1)؛ وكل عمليات الكتابة محجوبة في login_required.
        if (current_app.config.get("DEMO_MODE", True)
                and username == current_app.config.get("DEMO_USERNAME", "demo")
                and password == current_app.config.get("DEMO_PASSWORD", "123456")):
            _start_session(-1, username, demo=True)
            flash("أنت الآن في وضع التجربة للاطلاع على التطبيق. لإضافة بياناتك وحفظها، أنشئ حسابك من صفحة التسجيل.", "warning")
            return redirect(url_for("root.dashboard"))
        flash("بيانات الدخول غير صحيحة. تحقق من اسم المستخدم وكلمة المرور.", "error")
        return redirect(url_for("auth.login"))
    return render_template("login.html", google_enabled=_google_enabled())


# ---------------------------------------------------------------------------
# تسجيل الدخول عبر Google (OAuth2 مباشر من التطبيق — Oracle خفيف دون مكتبات)
# يُفعَّل فقط عند ضبط GOOGLE_CLIENT_ID وGOOGLE_CLIENT_SECRET في البيئة.
# ---------------------------------------------------------------------------

def _google_enabled():
    return bool(current_app.config.get("GOOGLE_CLIENT_ID")
                and current_app.config.get("GOOGLE_CLIENT_SECRET"))


def _google_fail():
    flash("تعذّر تسجيل الدخول عبر Google. حاول مرة أخرى أو سجّل بالبريد وكلمة المرور.", "error")
    return redirect(url_for("auth.login"))


def _post_form(url, data):
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_json(url, access_token):
    req = urllib.request.Request(
        url, headers={"Authorization": "Bearer " + access_token})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _unique_username(conn, base):
    """اسم مستخدم فريد مشتق من بريد Google (يُضاف رقم عند التصادم)."""
    candidate = base
    for i in range(1, 50):
        if not conn.execute("SELECT id FROM users WHERE username=?",
                            (candidate,)).fetchone():
            return candidate
        candidate = f"{base}{i}"
    return base + secrets.token_hex(3)


@bp.route("/auth/google")
def google_login():
    if not _google_enabled():
        return _google_fail()
    state = secrets.token_urlsafe(16)
    session["oauth_state"] = state
    params = {
        "client_id": current_app.config["GOOGLE_CLIENT_ID"],
        "redirect_uri": url_for("auth.google_callback", _external=True),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "online",
        "prompt": "select_account",
    }
    return redirect("https://accounts.google.com/o/oauth2/v2/auth?"
                    + urllib.parse.urlencode(params))


@bp.route("/auth/google/callback")
def google_callback():
    if not _google_enabled():
        return _google_fail()
    code = request.args.get("code", "")
    state = request.args.get("state", "")
    if not code or state != session.pop("oauth_state", None):
        return _google_fail()
    try:
        tokens = _post_form("https://oauth2.googleapis.com/token", {
            "code": code,
            "client_id": current_app.config["GOOGLE_CLIENT_ID"],
            "client_secret": current_app.config["GOOGLE_CLIENT_SECRET"],
            "redirect_uri": url_for("auth.google_callback", _external=True),
            "grant_type": "authorization_code",
        })
        profile = _get_json("https://openidconnect.googleapis.com/v1/userinfo",
                            tokens.get("access_token", ""))
    except Exception:
        return _google_fail()
    email = (profile.get("email") or "").strip().lower()
    sub = str(profile.get("sub") or "")
    if not email or not sub:
        return _google_fail()

    conn = get_db()
    try:
        user = conn.execute(
            "SELECT * FROM users WHERE google_sub=? OR LOWER(email)=LOWER(?)",
            (sub, email)).fetchone()
        if user:
            uid, username = user["id"], user["username"]
            if not user.get("google_sub"):
                conn.execute("UPDATE users SET google_sub=? WHERE id=?",
                             (sub, uid))
                conn.commit()
        else:
            base = re.sub(r"[^a-z0-9_]+", "_",
                          email.split("@")[0].lower()).strip("_") or "user"
            username = _unique_username(conn, base)
            cur = conn.execute(
                "INSERT INTO users (username, email, phone, password_hash, "
                "api_token, google_sub) VALUES (?,?,?,?,?,?)",
                (username, email, "", "oauth-no-password",
                 secrets.token_hex(16), sub),
            )
            uid = cur.lastrowid
            conn.execute("INSERT INTO sync_settings (user_id) VALUES (?)", (uid,))
            conn.commit()
    finally:
        conn.close()
    _start_session(uid, username)
    flash("تم تسجيل الدخول عبر Google بنجاح.", "success")
    return redirect(url_for("root.dashboard"))


@bp.route("/logout")
def logout():
    """تدمير الجلسة كلياً عند الخروج."""
    session.clear()
    flash("تم تسجيل الخروج.", "success")
    return redirect(url_for("auth.login"))
