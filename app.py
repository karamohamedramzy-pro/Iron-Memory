import json
import secrets
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import wraps
from typing import Any, Callable

from flask import (
    Flask,
    Response,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from jinja2 import select_autoescape

import database as db
from api_client import ExternalAPIClient, ExternalAPIError
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

# Enable strict XML/HTML autoescaping for .xhtml templates so user input can never break XML well-formedness
app.jinja_options = {
    **app.jinja_options,
    "autoescape": select_autoescape(["html", "htm", "xml", "xhtml"]),
}

# Initialize database & starter demo account on first run
db.init_db()
db.seed_demo_user_if_empty()

NOTE_CATEGORIES = ["عام", "العمل", "شخصي", "تعليم", "أفكار", "مالية", "صحة"]
EXPENSE_CATEGORIES = ["طعام", "نقل", "فواتير", "سكن", "صحة", "تسوق", "ترفيه", "تعليم", "أخرى"]
INCOME_CATEGORIES = ["راتب", "عمل حر", "تجارة", "استثمار", "مكافأة", "أخرى"]
EVENT_CATEGORIES = ["شخصي", "عمل", "فواتير", "عائلة", "دراسة", "صحة", "مناسبة", "سفر"]


# ---- Helpers ----

def get_csrf_token() -> str:
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


def verify_csrf() -> bool:
    token = request.form.get("csrf_token", "")
    expected = session.get("_csrf_token", "")
    return bool(token and expected and secrets.compare_digest(token, expected))


def format_amount(value: Any) -> str:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "0"
    if num.is_integer():
        return f"{int(num):,}"
    return f"{num:,.2f}"


def compute_event_countdown(ev: dict[str, Any], today: date | None = None) -> dict[str, Any]:
    """Enrich an event dictionary with exact days remaining and Arabic labels."""
    today = today or date.today()
    raw_date = str(ev.get("event_date", "")).strip()
    is_recurring = bool(ev.get("is_recurring"))
    enriched = dict(ev)

    try:
        original_date = date.fromisoformat(raw_date)
    except ValueError:
        enriched.update(
            {
                "days_left": 99999,
                "abs_days": 0,
                "status_kind": "invalid",
                "countdown_text": "تاريخ غير صالح",
                "target_date_str": raw_date,
                "priority_label": _priority_label(ev.get("priority", "medium")),
            }
        )
        return enriched

    target = original_date
    if is_recurring and target < today:
        try:
            target = date(today.year, original_date.month, original_date.day)
        except ValueError:
            # Handle Feb 29 on non-leap years
            target = date(today.year, original_date.month, 28)
        if target < today:
            try:
                target = date(today.year + 1, original_date.month, original_date.day)
            except ValueError:
                target = date(today.year + 1, original_date.month, 28)

    delta = (target - today).days
    abs_days = abs(delta)

    if delta == 0:
        status_kind = "today"
        countdown_text = "اليوم!"
    elif delta == 1:
        status_kind = "soon"
        countdown_text = "غداً (يوم واحد)"
    elif delta == 2:
        status_kind = "soon"
        countdown_text = "بعد يومين"
    elif 3 <= delta <= 7:
        status_kind = "soon"
        countdown_text = f"متبقي {delta} أيام"
    elif 8 <= delta <= 10:
        status_kind = "upcoming"
        countdown_text = f"متبقي {delta} أيام"
    elif delta > 10:
        status_kind = "upcoming"
        countdown_text = f"متبقي {delta} يوماً"
    elif delta == -1:
        status_kind = "past"
        countdown_text = "مضى يوم واحد"
    elif delta == -2:
        status_kind = "past"
        countdown_text = "مضى منذ يومين"
    elif -10 <= delta <= -3:
        status_kind = "past"
        countdown_text = f"مضى منذ {abs_days} أيام"
    else:
        status_kind = "past"
        countdown_text = f"مضى منذ {abs_days} يوماً"

    enriched.update(
        {
            "days_left": delta,
            "abs_days": abs_days,
            "status_kind": status_kind,
            "countdown_text": countdown_text,
            "target_date_str": target.isoformat(),
            "priority_label": _priority_label(ev.get("priority", "medium")),
        }
    )
    return enriched


def _priority_label(priority: str) -> str:
    return {
        "high": "عالية",
        "medium": "متوسطة",
        "low": "منخفضة",
    }.get(priority, "متوسطة")


def build_finance_chart(transactions: list[dict[str, Any]], days: int = 7) -> dict[str, Any]:
    """Compute an inline SVG bar chart payload for the last N days of income vs expenses."""
    today = date.today()
    day_keys = [(today - timedelta(days=offset)).isoformat() for offset in range(days - 1, -1, -1)]
    totals = {k: {"income": 0.0, "expense": 0.0} for k in day_keys}

    for tx in transactions:
        tx_date = str(tx.get("tx_date", ""))
        if tx_date in totals:
            amt = float(tx.get("amount", 0) or 0)
            if tx.get("tx_type") == "income":
                totals[tx_date]["income"] += amt
            else:
                totals[tx_date]["expense"] += amt

    max_val = max(
        [max(v["income"], v["expense"]) for v in totals.values()] + [1.0]
    )
    chart_height = 130
    bars = []
    for idx, dkey in enumerate(day_keys):
        inc = totals[dkey]["income"]
        exp = totals[dkey]["expense"]
        inc_h = int((inc / max_val) * chart_height) if inc > 0 else 0
        exp_h = int((exp / max_val) * chart_height) if exp > 0 else 0
        if inc > 0 and inc_h < 4:
            inc_h = 4
        if exp > 0 and exp_h < 4:
            exp_h = 4
        x_base = 24 + idx * 88
        short_label = dkey[5:]  # MM-DD
        bars.append(
            {
                "date": dkey,
                "label": short_label,
                "income": inc,
                "expense": exp,
                "inc_x": x_base + 12,
                "inc_y": 145 - inc_h,
                "inc_h": inc_h,
                "exp_x": x_base + 38,
                "exp_y": 145 - exp_h,
                "exp_h": exp_h,
                "label_x": x_base + 34,
            }
        )
    has_data = any(b["income"] > 0 or b["expense"] > 0 for b in bars)
    return {
        "bars": bars,
        "max_val": max_val,
        "has_data": has_data,
        "width": 24 + days * 88,
    }


def _active_mode(user_id: int) -> tuple[str, dict[str, Any]]:
    settings = db.get_api_settings(user_id)
    return settings["storage_mode"], settings


def _load_notes(user_id: int, search: str = "", category: str = "") -> tuple[list[dict[str, Any]], str | None]:
    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            client = ExternalAPIClient(settings)
            items = client.list_notes()
            if search.strip():
                q = search.strip().lower()
                items = [
                    n for n in items
                    if q in str(n.get("title", "")).lower() or q in str(n.get("content", "")).lower()
                ]
            if category.strip():
                items = [n for n in items if str(n.get("category", "")) == category.strip()]
            items.sort(key=lambda x: (not bool(x.get("is_pinned")), str(x.get("updated_at", ""))), reverse=False)
            return items, None
        except ExternalAPIError as exc:
            return db.list_notes(user_id, search, category), f"تعذر الاتصال بالـ API الخارجي (تم عرض النسخة المحلية مؤقتاً): {exc}"
    return db.list_notes(user_id, search, category), None


def _load_transactions(
    user_id: int,
    tx_type: str = "",
    category: str = "",
    date_filter: str = "",
    month_filter: str = "",
    search: str = "",
) -> tuple[list[dict[str, Any]], str | None]:
    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            client = ExternalAPIClient(settings)
            items = client.list_transactions()
            if tx_type in ("income", "expense"):
                items = [t for t in items if t.get("tx_type") == tx_type]
            if category.strip():
                items = [t for t in items if str(t.get("category", "")) == category.strip()]
            if date_filter.strip():
                items = [t for t in items if str(t.get("tx_date", "")) == date_filter.strip()]
            elif month_filter.strip():
                items = [t for t in items if str(t.get("tx_date", "")).startswith(month_filter.strip())]
            if search.strip():
                q = search.strip().lower()
                items = [
                    t for t in items
                    if q in str(t.get("title", "")).lower() or q in str(t.get("description", "")).lower()
                ]
            items.sort(key=lambda x: str(x.get("tx_date", "")), reverse=True)
            return items, None
        except ExternalAPIError as exc:
            return (
                db.list_transactions(user_id, tx_type, category, date_filter, month_filter, search),
                f"تعذر الاتصال بالـ API الخارجي (تم عرض النسخة المحلية مؤقتاً): {exc}",
            )
    return db.list_transactions(user_id, tx_type, category, date_filter, month_filter, search), None


def _load_events(user_id: int) -> tuple[list[dict[str, Any]], str | None]:
    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            client = ExternalAPIClient(settings)
            return client.list_events(), None
        except ExternalAPIError as exc:
            return db.list_events(user_id), f"تعذر الاتصال بالـ API الخارجي (تم عرض النسخة المحلية مؤقتاً): {exc}"
    return db.list_events(user_id), None


# ---- Hooks & Decorators ----

@app.before_request
def load_current_user() -> None:
    g.user = None
    g.api_settings = None
    user_id = session.get("user_id")
    if user_id:
        user = db.get_user_by_id(user_id)
        if user:
            g.user = user
            g.api_settings = db.get_api_settings(user_id)
        else:
            session.clear()

    # Enforce CSRF verification for all state-changing form posts
    if request.method == "POST":
        if not verify_csrf():
            flash("انتهت صلاحية رمز الحماية (CSRF)، يرجى إعادة المحاولة.", "error")
            return redirect(request.referrer or url_for("login"))


@app.after_request
def enforce_xhtml_header(response: Response) -> Response:
    # Serve rendered XHTML templates strictly with application/xhtml+xml content type
    if response.mimetype == "text/html" and response.get_data(as_text=True).lstrip().startswith("<?xml"):
        response.headers["Content-Type"] = "application/xhtml+xml; charset=utf-8"
    return response


@app.context_processor
def inject_globals() -> dict[str, Any]:
    return {
        "app_name": Config.APP_NAME,
        "current_user": g.user,
        "api_settings": g.api_settings,
        "csrf_token": get_csrf_token,
        "format_amount": format_amount,
        "today_iso": date.today().isoformat(),
        "current_month_iso": date.today().strftime("%Y-%m"),
        "currencies": Config.CURRENCIES,
    }


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if g.user is None:
            flash("يرجى تسجيل الدخول للوصول إلى حسابك.", "info")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


# ---- Auth Routes ----

@app.route("/")
def index() -> Response:
    if g.user:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login() -> Response | str:
    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        if not identifier or not password:
            flash("يرجى إدخال اسم المستخدم (أو البريد الإلكتروني) وكلمة المرور.", "error")
            return render_template("login.xhtml", identifier=identifier)

        user = db.authenticate_user(identifier, password)
        if not user:
            flash("بيانات الدخول غير صحيحة. يرجى التأكد وإعادة المحاولة.", "error")
            return render_template("login.xhtml", identifier=identifier)

        session.clear()
        session["user_id"] = user["id"]
        session.permanent = remember
        flash(f"أهلاً بك مجدداً، {user['full_name']}!", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.xhtml", identifier="")


@app.route("/register", methods=["GET", "POST"])
def register() -> Response | str:
    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        form_data = {"full_name": full_name, "username": username, "email": email}

        if not full_name or not username or not email or not password:
            flash("يرجى ملء جميع الحقول المطلوبة.", "error")
            return render_template("register.xhtml", form_data=form_data)
        if len(username) < 3 or " " in username:
            flash("اسم المستخدم يجب أن يكون 3 أحرف على الأقل وبدون مسافات.", "error")
            return render_template("register.xhtml", form_data=form_data)
        if len(password) < 6:
            flash("كلمة المرور يجب أن لا تقل عن 6 أحرف.", "error")
            return render_template("register.xhtml", form_data=form_data)
        if password != confirm:
            flash("كلمتا المرور غير متطابقتين.", "error")
            return render_template("register.xhtml", form_data=form_data)

        user_id = db.create_user(full_name, username, email, password)
        if user_id is None:
            flash("اسم المستخدم أو البريد الإلكتروني مسجل مسبقاً.", "error")
            return render_template("register.xhtml", form_data=form_data)

        session.clear()
        session["user_id"] = user_id
        session.permanent = True
        flash("تم إنشاء حسابك في الذاكرة الحديدية بنجاح!", "success")
        return redirect(url_for("dashboard"))

    return render_template("register.xhtml", form_data={})


@app.route("/logout", methods=["POST"])
def logout() -> Response:
    session.clear()
    flash("تم تسجيل الخروج بنجاح.", "info")
    return redirect(url_for("login"))


# ---- Dashboard ----

@app.route("/dashboard")
@login_required
def dashboard() -> str:
    user_id = g.user["id"]
    notes, notes_err = _load_notes(user_id)
    transactions, tx_err = _load_transactions(user_id)
    raw_events, ev_err = _load_events(user_id)

    events = [compute_event_countdown(ev) for ev in raw_events]
    upcoming_events = sorted(
        [e for e in events if e["days_left"] >= 0],
        key=lambda x: x["days_left"],
    )

    total_income = sum(float(t.get("amount", 0) or 0) for t in transactions if t.get("tx_type") == "income")
    total_expense = sum(float(t.get("amount", 0) or 0) for t in transactions if t.get("tx_type") == "expense")
    today_iso = date.today().isoformat()
    today_expense = sum(
        float(t.get("amount", 0) or 0)
        for t in transactions
        if t.get("tx_type") == "expense" and str(t.get("tx_date", "")) == today_iso
    )

    api_warning = notes_err or tx_err or ev_err
    return render_template(
        "dashboard.xhtml",
        active_page="dashboard",
        notes_count=len(notes),
        pinned_count=sum(1 for n in notes if n.get("is_pinned")),
        recent_notes=notes[:3],
        total_income=total_income,
        total_expense=total_expense,
        net_balance=total_income - total_expense,
        today_expense=today_expense,
        recent_transactions=transactions[:4],
        upcoming_events=upcoming_events[:4],
        nearest_event=upcoming_events[0] if upcoming_events else None,
        api_warning=api_warning,
    )


# ---- Notes CRUD ----

@app.route("/notes")
@login_required
def notes_page() -> str:
    user_id = g.user["id"]
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()

    notes, api_warning = _load_notes(user_id, search=search, category=category)
    all_categories = sorted(set(NOTE_CATEGORIES + [str(n.get("category", "عام")) for n in notes if n.get("category")]))

    return render_template(
        "notes.xhtml",
        active_page="notes",
        notes=notes,
        search=search,
        selected_category=category,
        categories=all_categories,
        api_warning=api_warning,
    )


@app.route("/notes/add", methods=["POST"])
@login_required
def notes_add() -> Response:
    user_id = g.user["id"]
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    category = request.form.get("category", "عام").strip() or "عام"
    is_pinned = 1 if request.form.get("is_pinned") else 0

    if not title or not content:
        flash("يرجى إدخال عنوان الملاحظة ومحتواها.", "error")
        return redirect(url_for("notes_page"))

    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ExternalAPIClient(settings).create_note(
                {
                    "title": title,
                    "content": content,
                    "category": category,
                    "is_pinned": bool(is_pinned),
                    "created_at": now,
                    "updated_at": now,
                }
            )
            flash("تمت إضافة الملاحظة إلى قاعدة البيانات الخارجية بنجاح.", "success")
        except ExternalAPIError as exc:
            flash(f"فشل الحفظ في الـ API الخارجي: {exc}", "error")
    else:
        db.create_note(user_id, title, content, category, is_pinned)
        flash("تمت إضافة الملاحظة وحفظها محلياً بنجاح.", "success")
    return redirect(url_for("notes_page"))


@app.route("/notes/<int:note_id>/edit", methods=["POST"])
@login_required
def notes_edit(note_id: int) -> Response:
    user_id = g.user["id"]
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    category = request.form.get("category", "عام").strip() or "عام"
    is_pinned = 1 if request.form.get("is_pinned") else 0

    if not title or not content:
        flash("عنوان الملاحظة ومحتواها لا يمكن أن يكونا فارغين.", "error")
        return redirect(url_for("notes_page"))

    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            ExternalAPIClient(settings).update_note(
                note_id,
                {
                    "title": title,
                    "content": content,
                    "category": category,
                    "is_pinned": bool(is_pinned),
                    "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                },
            )
            flash("تم تحديث الملاحظة في الـ API الخارجي بنجاح.", "success")
        except ExternalAPIError as exc:
            flash(f"فشل التعديل في الـ API الخارجي: {exc}", "error")
    else:
        if db.update_note(user_id, note_id, title, content, category, is_pinned):
            flash("تم تعديل الملاحظة بنجاح.", "success")
        else:
            flash("تعذر العثور على الملاحظة.", "error")
    return redirect(url_for("notes_page"))


@app.route("/notes/<int:note_id>/pin", methods=["POST"])
@login_required
def notes_pin(note_id: int) -> Response:
    user_id = g.user["id"]
    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            client = ExternalAPIClient(settings)
            items = client.list_notes()
            target = next((n for n in items if int(n.get("id", -1)) == note_id), None)
            if target:
                target["is_pinned"] = not bool(target.get("is_pinned"))
                target["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                client.update_note(note_id, target)
                flash("تم تحديث حالة تثبيت الملاحظة عبر الـ API.", "success")
        except ExternalAPIError as exc:
            flash(f"فشل تحديث التثبيت عبر الـ API: {exc}", "error")
    else:
        db.toggle_note_pin(user_id, note_id)
        flash("تم تحديث حالة تثبيت الملاحظة.", "success")
    return redirect(url_for("notes_page"))


@app.route("/notes/<int:note_id>/delete", methods=["POST"])
@login_required
def notes_delete(note_id: int) -> Response:
    user_id = g.user["id"]
    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            ExternalAPIClient(settings).delete_note(note_id)
            flash("تم حذف الملاحظة من الـ API الخارجي.", "success")
        except ExternalAPIError as exc:
            flash(f"فشل الحذف من الـ API الخارجي: {exc}", "error")
    else:
        if db.delete_note(user_id, note_id):
            flash("تم حذف الملاحظة بنجاح.", "success")
        else:
            flash("تعذر العثور على الملاحظة.", "error")
    return redirect(url_for("notes_page"))


# ---- Finance (Expenses & Income) CRUD ----

@app.route("/finance")
@login_required
def finance_page() -> str:
    user_id = g.user["id"]
    tx_type = request.args.get("type", "").strip()
    category = request.args.get("category", "").strip()
    date_filter = request.args.get("date", "").strip()
    month_filter = request.args.get("month", "").strip()
    search = request.args.get("q", "").strip()

    all_tx, api_warning = _load_transactions(user_id)
    transactions, _ = _load_transactions(
        user_id,
        tx_type=tx_type,
        category=category,
        date_filter=date_filter,
        month_filter=month_filter,
        search=search,
    )

    total_income = sum(float(t.get("amount", 0) or 0) for t in transactions if t.get("tx_type") == "income")
    total_expense = sum(float(t.get("amount", 0) or 0) for t in transactions if t.get("tx_type") == "expense")
    today_iso = date.today().isoformat()
    today_expense = sum(
        float(t.get("amount", 0) or 0)
        for t in all_tx
        if t.get("tx_type") == "expense" and str(t.get("tx_date", "")) == today_iso
    )
    today_income = sum(
        float(t.get("amount", 0) or 0)
        for t in all_tx
        if t.get("tx_type") == "income" and str(t.get("tx_date", "")) == today_iso
    )

    # Breakdown of expenses by category
    exp_by_cat: dict[str, float] = defaultdict(float)
    for t in transactions:
        if t.get("tx_type") == "expense":
            exp_by_cat[str(t.get("category", "أخرى"))] += float(t.get("amount", 0) or 0)
    category_breakdown = []
    if total_expense > 0:
        for cat_name, cat_sum in sorted(exp_by_cat.items(), key=lambda item: item[1], reverse=True):
            pct = int(round((cat_sum / total_expense) * 100))
            category_breakdown.append({"category": cat_name, "amount": cat_sum, "percent": pct})

    chart_data = build_finance_chart(all_tx, days=7)
    all_categories = sorted(set(EXPENSE_CATEGORIES + INCOME_CATEGORIES + [str(t.get("category", "عام")) for t in all_tx if t.get("category")]))

    return render_template(
        "finance.xhtml",
        active_page="finance",
        transactions=transactions,
        total_income=total_income,
        total_expense=total_expense,
        net_balance=total_income - total_expense,
        today_expense=today_expense,
        today_income=today_income,
        category_breakdown=category_breakdown,
        chart_data=chart_data,
        all_categories=all_categories,
        expense_categories=EXPENSE_CATEGORIES,
        income_categories=INCOME_CATEGORIES,
        selected_type=tx_type,
        selected_category=category,
        date_filter=date_filter,
        month_filter=month_filter,
        search=search,
        api_warning=api_warning,
    )


@app.route("/finance/add", methods=["POST"])
@login_required
def finance_add() -> Response:
    user_id = g.user["id"]
    tx_type = request.form.get("tx_type", "expense").strip()
    title = request.form.get("title", "").strip()
    raw_amount = request.form.get("amount", "").strip()
    category = request.form.get("category", "عام").strip() or "عام"
    tx_date = request.form.get("tx_date", date.today().isoformat()).strip()
    description = request.form.get("description", "").strip()

    if tx_type not in ("income", "expense"):
        tx_type = "expense"
    try:
        amount = float(raw_amount)
    except ValueError:
        amount = -1

    if not title or amount <= 0 or not tx_date:
        flash("يرجى إدخال العنوان، ومبلغ صحيح أكبر من صفر، والتاريخ.", "error")
        return redirect(url_for("finance_page"))

    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ExternalAPIClient(settings).create_transaction(
                {
                    "tx_type": tx_type,
                    "title": title,
                    "amount": round(amount, 2),
                    "category": category,
                    "tx_date": tx_date,
                    "description": description,
                    "created_at": now,
                    "updated_at": now,
                }
            )
            flash("تم تسجيل العملية المالية في الـ API الخارجي.", "success")
        except ExternalAPIError as exc:
            flash(f"فشل الحفظ في الـ API الخارجي: {exc}", "error")
    else:
        db.create_transaction(user_id, tx_type, title, amount, category, tx_date, description)
        label = "المدخول" if tx_type == "income" else "المصروف"
        flash(f"تمت إضافة {label} بنجاح.", "success")
    return redirect(url_for("finance_page"))


@app.route("/finance/<int:tx_id>/edit", methods=["POST"])
@login_required
def finance_edit(tx_id: int) -> Response:
    user_id = g.user["id"]
    tx_type = request.form.get("tx_type", "expense").strip()
    title = request.form.get("title", "").strip()
    raw_amount = request.form.get("amount", "").strip()
    category = request.form.get("category", "عام").strip() or "عام"
    tx_date = request.form.get("tx_date", date.today().isoformat()).strip()
    description = request.form.get("description", "").strip()

    if tx_type not in ("income", "expense"):
        tx_type = "expense"
    try:
        amount = float(raw_amount)
    except ValueError:
        amount = -1

    if not title or amount <= 0 or not tx_date:
        flash("يرجى إدخال بيانات صالحة لتعديل العملية المالية.", "error")
        return redirect(url_for("finance_page"))

    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            ExternalAPIClient(settings).update_transaction(
                tx_id,
                {
                    "tx_type": tx_type,
                    "title": title,
                    "amount": round(amount, 2),
                    "category": category,
                    "tx_date": tx_date,
                    "description": description,
                    "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                },
            )
            flash("تم تعديل العملية في الـ API الخارجي بنجاح.", "success")
        except ExternalAPIError as exc:
            flash(f"فشل التعديل في الـ API الخارجي: {exc}", "error")
    else:
        if db.update_transaction(user_id, tx_id, tx_type, title, amount, category, tx_date, description):
            flash("تم تعديل العملية المالية بنجاح.", "success")
        else:
            flash("تعذر العثور على العملية.", "error")
    return redirect(url_for("finance_page"))


@app.route("/finance/<int:tx_id>/delete", methods=["POST"])
@login_required
def finance_delete(tx_id: int) -> Response:
    user_id = g.user["id"]
    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            ExternalAPIClient(settings).delete_transaction(tx_id)
            flash("تم حذف العملية من الـ API الخارجي.", "success")
        except ExternalAPIError as exc:
            flash(f"فشل الحذف من الـ API الخارجي: {exc}", "error")
    else:
        if db.delete_transaction(user_id, tx_id):
            flash("تم حذف العملية المالية بنجاح.", "success")
        else:
            flash("تعذر العثور على العملية.", "error")
    return redirect(url_for("finance_page"))


# ---- Events & Countdown Reminders CRUD ----

@app.route("/events")
@login_required
def events_page() -> str:
    user_id = g.user["id"]
    status_filter = request.args.get("status", "all").strip()
    priority_filter = request.args.get("priority", "").strip()
    search = request.args.get("q", "").strip()

    raw_events, api_warning = _load_events(user_id)
    enriched = [compute_event_countdown(ev) for ev in raw_events]

    # Counters before filters
    count_total = len(enriched)
    count_today = sum(1 for e in enriched if e["days_left"] == 0)
    count_week = sum(1 for e in enriched if 0 <= e["days_left"] <= 7)
    count_month = sum(1 for e in enriched if 0 <= e["days_left"] <= 30)

    filtered = enriched
    if status_filter == "upcoming":
        filtered = [e for e in filtered if e["days_left"] >= 0]
    elif status_filter == "soon":
        filtered = [e for e in filtered if 0 <= e["days_left"] <= 7]
    elif status_filter == "past":
        filtered = [e for e in filtered if e["days_left"] < 0]

    if priority_filter in ("high", "medium", "low"):
        filtered = [e for e in filtered if e.get("priority") == priority_filter]

    if search:
        q = search.lower()
        filtered = [
            e for e in filtered
            if q in str(e.get("title", "")).lower() or q in str(e.get("notes", "")).lower()
        ]

    # Show upcoming events sorted nearest first, then past events sorted most recent first
    upcoming_sorted = sorted([e for e in filtered if e["days_left"] >= 0], key=lambda x: x["days_left"])
    past_sorted = sorted([e for e in filtered if e["days_left"] < 0], key=lambda x: x["days_left"], reverse=True)
    ordered_events = upcoming_sorted + past_sorted

    return render_template(
        "events.xhtml",
        active_page="events",
        events=ordered_events,
        categories=EVENT_CATEGORIES,
        status_filter=status_filter,
        priority_filter=priority_filter,
        search=search,
        count_total=count_total,
        count_today=count_today,
        count_week=count_week,
        count_month=count_month,
        api_warning=api_warning,
    )


@app.route("/events/add", methods=["POST"])
@login_required
def events_add() -> Response:
    user_id = g.user["id"]
    title = request.form.get("title", "").strip()
    event_date = request.form.get("event_date", "").strip()
    category = request.form.get("category", "شخصي").strip() or "شخصي"
    priority = request.form.get("priority", "medium").strip()
    is_recurring = 1 if request.form.get("is_recurring") else 0
    notes = request.form.get("notes", "").strip()

    if not title or not event_date:
        flash("يرجى إدخال عنوان الحدث وتاريخه.", "error")
        return redirect(url_for("events_page"))

    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ExternalAPIClient(settings).create_event(
                {
                    "title": title,
                    "event_date": event_date,
                    "category": category,
                    "priority": priority,
                    "is_recurring": bool(is_recurring),
                    "notes": notes,
                    "created_at": now,
                    "updated_at": now,
                }
            )
            flash("تمت إضافة التذكير إلى الـ API الخارجي بنجاح.", "success")
        except ExternalAPIError as exc:
            flash(f"فشل الحفظ في الـ API الخارجي: {exc}", "error")
    else:
        db.create_event(user_id, title, event_date, category, priority, is_recurring, notes)
        flash("تمت إضافة الحدث والتذكير بنجاح.", "success")
    return redirect(url_for("events_page"))


@app.route("/events/<int:event_id>/edit", methods=["POST"])
@login_required
def events_edit(event_id: int) -> Response:
    user_id = g.user["id"]
    title = request.form.get("title", "").strip()
    event_date = request.form.get("event_date", "").strip()
    category = request.form.get("category", "شخصي").strip() or "شخصي"
    priority = request.form.get("priority", "medium").strip()
    is_recurring = 1 if request.form.get("is_recurring") else 0
    notes = request.form.get("notes", "").strip()

    if not title or not event_date:
        flash("يرجى إدخال عنوان الحدث وتاريخه بشكل صحيح.", "error")
        return redirect(url_for("events_page"))

    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            ExternalAPIClient(settings).update_event(
                event_id,
                {
                    "title": title,
                    "event_date": event_date,
                    "category": category,
                    "priority": priority,
                    "is_recurring": bool(is_recurring),
                    "notes": notes,
                    "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                },
            )
            flash("تم تعديل الحدث في الـ API الخارجي بنجاح.", "success")
        except ExternalAPIError as exc:
            flash(f"فشل التعديل في الـ API الخارجي: {exc}", "error")
    else:
        if db.update_event(user_id, event_id, title, event_date, category, priority, is_recurring, notes):
            flash("تم تعديل الحدث بنجاح.", "success")
        else:
            flash("تعذر العثور على الحدث.", "error")
    return redirect(url_for("events_page"))


@app.route("/events/<int:event_id>/delete", methods=["POST"])
@login_required
def events_delete(event_id: int) -> Response:
    user_id = g.user["id"]
    mode, settings = _active_mode(user_id)
    if mode == "api":
        try:
            ExternalAPIClient(settings).delete_event(event_id)
            flash("تم حذف الحدث من الـ API الخارجي.", "success")
        except ExternalAPIError as exc:
            flash(f"فشل الحذف من الـ API الخارجي: {exc}", "error")
    else:
        if db.delete_event(user_id, event_id):
            flash("تم حذف الحدث بنجاح.", "success")
        else:
            flash("تعذر العثور على الحدث.", "error")
    return redirect(url_for("events_page"))


# ---- External Database API & Storage Settings ----

@app.route("/api-settings", methods=["GET", "POST"])
@login_required
def api_settings_page() -> Response | str:
    user_id = g.user["id"]
    if request.method == "POST":
        action = request.form.get("action", "save")

        if action == "save_currency":
            currency = request.form.get("currency", Config.DEFAULT_CURRENCY).strip() or Config.DEFAULT_CURRENCY
            db.update_user_currency(user_id, currency)
            flash(f"تم تحديث العملة الافتراضية إلى ({currency}).", "success")
            return redirect(url_for("api_settings_page"))

        if action == "save":
            storage_mode = request.form.get("storage_mode", "local")
            api_base_url = request.form.get("api_base_url", "").strip()
            if storage_mode == "api" and not api_base_url:
                flash("لتفعيل وضع قاعدة البيانات الخارجية، يرجى إدخال رابط الـ API الأساسي أولاً.", "error")
                return redirect(url_for("api_settings_page"))

            db.save_api_settings(
                user_id,
                {
                    "storage_mode": storage_mode,
                    "api_base_url": api_base_url,
                    "api_key": request.form.get("api_key", ""),
                    "clear_api_key": bool(request.form.get("clear_api_key")),
                    "auth_header_name": request.form.get("auth_header_name", "Authorization"),
                    "auth_prefix": request.form.get("auth_prefix", "Bearer"),
                    "health_endpoint": request.form.get("health_endpoint", "/health"),
                    "notes_endpoint": request.form.get("notes_endpoint", "/notes"),
                    "transactions_endpoint": request.form.get("transactions_endpoint", "/transactions"),
                    "events_endpoint": request.form.get("events_endpoint", "/events"),
                },
            )
            mode_label = "التخزين المحلي (SQLite)" if storage_mode == "local" else "قاعدة البيانات الخارجية (API)"
            flash(f"تم حفظ الإعدادات بنجاح. الوضع النشط الآن: {mode_label}", "success")
            return redirect(url_for("api_settings_page"))

        if action == "test":
            settings = db.get_api_settings(user_id)
            try:
                result = ExternalAPIClient(settings).test_connection()
                if result["ok"]:
                    msg = f"الاتصال ناجح! HTTP {result['status_code']} ({result['latency_ms']} مللي ثانية) — {result['url']}"
                    db.update_sync_status(user_id, f"اختبار ناجح (HTTP {result['status_code']})")
                    flash(msg, "success")
                else:
                    msg = f"استجاب الخادم برمز HTTP {result['status_code']} ({result['latency_ms']} مللي ثانية)."
                    db.update_sync_status(user_id, f"استجابة غير متوقعة ({result['status_code']})")
                    flash(msg, "error")
            except ExternalAPIError as exc:
                db.update_sync_status(user_id, "فشل الاتصال بالـ API")
                flash(str(exc), "error")
            return redirect(url_for("api_settings_page"))

        if action == "push":
            settings = db.get_api_settings(user_id)
            try:
                pushed = ExternalAPIClient(settings).push_all(
                    db.list_notes(user_id),
                    db.list_transactions(user_id),
                    db.list_events(user_id),
                )
                status = (
                    f"تم رفع {pushed['notes']} ملاحظة، {pushed['transactions']} عملية، {pushed['events']} حدث"
                )
                db.update_sync_status(user_id, status)
                flash(f"تمت مزامنة ورفع البيانات المحلية بنجاح: {status}.", "success")
            except ExternalAPIError as exc:
                db.update_sync_status(user_id, "فشل الرفع إلى الـ API")
                flash(f"فشل رفع البيانات إلى الـ API: {exc}", "error")
            return redirect(url_for("api_settings_page"))

        if action == "pull":
            settings = db.get_api_settings(user_id)
            replace_local = bool(request.form.get("replace_local"))
            try:
                remote_data = ExternalAPIClient(settings).pull_all()
                imported = db.clear_and_import_user_data(user_id, remote_data, replace=replace_local)
                status = (
                    f"تم جلب {imported['notes']} ملاحظة، {imported['transactions']} عملية، {imported['events']} حدث"
                )
                db.update_sync_status(user_id, status)
                flash(f"تم جلب البيانات من الـ API الخارجي إلى SQLite المحلي: {status}.", "success")
            except ExternalAPIError as exc:
                db.update_sync_status(user_id, "فشل الجلب من الـ API")
                flash(f"فشل جلب البيانات من الـ API: {exc}", "error")
            return redirect(url_for("api_settings_page"))

    settings = db.get_api_settings(user_id)
    local_counts = {
        "notes": len(db.list_notes(user_id)),
        "transactions": len(db.list_transactions(user_id)),
        "events": len(db.list_events(user_id)),
    }
    return render_template(
        "api_settings.xhtml",
        active_page="api_settings",
        settings=settings,
        local_counts=local_counts,
        db_path=Config.DATABASE_PATH,
        has_api_key=bool(settings.get("api_key")),
    )


@app.route("/api-settings/export")
@login_required
def export_backup() -> Response:
    payload = db.export_user_data(g.user["id"])
    filename = f"iron_memory_backup_{date.today().isoformat()}.json"
    return Response(
        json.dumps(payload, ensure_ascii=False, indent=2),
        mimetype="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
