# -*- coding: utf-8 -*-
"""دوال مساعدة نقية صغيرة: توحيد أرقام الهاتف وحساب الأيام المتبقية."""

import re
from datetime import date, datetime


def normalize_phone(raw):
    """توحيد صيغة رقم الهاتف: إزالة المسافات والرموز،
    وتحويل البادئة الدولية الجزائرية +213 / 00213 إلى 0."""
    s = re.sub(r"[\s\-().]", "", str(raw or "").strip())
    if s.startswith("+213"):
        s = "0" + s[4:]
    elif s.startswith("00213"):
        s = "0" + s[5:]
    elif s.startswith("213") and len(s) == 12:
        s = "0" + s[3:]
    return s


def is_valid_phone(normalized):
    """رقم محلي من 10 أرقام يبدأ بـ 0، أو رقم دولي بصيغة + وأرقام."""
    if re.fullmatch(r"0\d{9}", normalized or ""):
        return True
    return bool(re.fullmatch(r"\+\d{9,14}", normalized or ""))


def days_remaining(event_date_str):
    """حساب عدد الأيام المتبقية حتى تاريخ الحدث، مع نص عربي احتياطي."""
    try:
        d = datetime.strptime(str(event_date_str)[:10], "%Y-%m-%d").date()
    except Exception:
        return None, ""
    diff = (d - date.today()).days
    if diff > 1:
        label = f"يتبقى {diff} يوم"
    elif diff == 1:
        label = "يتبقى يوم واحد (غداً)"
    elif diff == 0:
        label = "اليوم! الحدث اليوم"
    elif diff == -1:
        label = "فات منذ يوم واحد"
    else:
        label = f"فات منذ {-diff} يوم"
    return diff, label


# ---------------------------------------------------------------------------
# عرض نصوص ماركداون بأمان (HTML يُهرّب أولاً ثم تُطبق صيغ ماركداون الشائعة)
# ---------------------------------------------------------------------------

import html as _html


def _md_inline(text):
    """تحويلات داخل السطر: كود، روابط آمنة، غBold، مائل، شطب."""
    codes = []

    def stash_code(m):
        codes.append("<code>" + m.group(1) + "</code>")
        return "\x00%d\x00" % (len(codes) - 1)

    text = re.sub(r"`([^`]+)`", stash_code, text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+|mailto:[^\s)]+)\)",
                  r'<a href="\2" target="_blank" rel="noopener">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"__([^_]+)__", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"(?<!_)_(.+?)_(?!_)", r"<em>\1</em>", text)
    text = re.sub(r"~~([^~]+)~~", r"<del>\1</del>", text)
    for i, code in enumerate(codes):
        text = text.replace("\x00%d\x00" % i, code)
    return text


def render_markdown(text):
    """تحويل نص ماركداون إلى HTML آمن: عناوين، فقرات، قوائم (نقطية ومرقمة)،
    اقتباسات، فواصل، كتل كود مسيجة، وكل التحويلات داخل السطر."""
    if not text:
        return ""
    escaped = _html.escape(str(text))
    lines = escaped.split("\n")
    out = []
    para = []
    list_items = []
    list_ordered = False
    in_code = False
    code_buf = []

    def flush_para():
        if para:
            out.append("<p>" + _md_inline("<br>".join(para)) + "</p>")
            para.clear()

    def flush_list():
        if list_items:
            tag = "ol" if list_ordered else "ul"
            out.append("<%s>" % tag + "".join(
                "<li>" + _md_inline(i) + "</li>" for i in list_items) + "</%s>" % tag)
            list_items.clear()

    for line in lines:
        stripped = line.strip()
        if in_code:
            if stripped.startswith("```"):
                out.append("<pre><code>" + "\n".join(code_buf) + "</code></pre>")
                code_buf = []
                in_code = False
            else:
                code_buf.append(line)
            continue
        if stripped.startswith("```"):
            flush_para(); flush_list()
            in_code = True
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            flush_para(); flush_list()
            level = min(len(m.group(1)), 6)
            out.append("<h%d>%s</h%d>" % (level, _md_inline(m.group(2)), level))
            continue
        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
            flush_para(); flush_list()
            out.append("<hr>")
            continue
        if stripped.startswith("&gt;"):
            flush_para(); flush_list()
            out.append("<blockquote>" + _md_inline(stripped[4:].strip()) + "</blockquote>")
            continue
        m = re.match(r"^[-*+]\s+(.*)$", stripped)
        if m:
            flush_para()
            if list_ordered and list_items:
                flush_list()
            list_ordered = False
            list_items.append(m.group(1))
            continue
        m = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if m:
            flush_para()
            if list_items and not list_ordered:
                flush_list()
            list_ordered = True
            list_items.append(m.group(1))
            continue
        if not stripped:
            flush_para(); flush_list()
            continue
        flush_list()
        para.append(stripped)
    if in_code:
        out.append("<pre><code>" + "\n".join(code_buf) + "</code></pre>")
    flush_para(); flush_list()
    return "\n".join(out)


# ---------------------------------------------------------------------------
# معلومات اشتراك الأعضاء: الحالة، الأيام/الأسابيع المتبقية، الأسبوع الحالي
# ---------------------------------------------------------------------------

def _parse_date(value):
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except Exception:
        return None


def subscription_info(subscription_start, paid_until, today=None):
    """إرجاع dict: is_active, days_remaining, weeks_remaining, current_week."""
    today = today or date.today()
    start = _parse_date(subscription_start)
    until = _parse_date(paid_until)
    info = {"is_active": False, "days_remaining": None,
            "weeks_remaining": None, "current_week": None}
    if until is None:
        return info
    days = (until - today).days
    info["days_remaining"] = days
    info["is_active"] = days >= 0
    if info["is_active"]:
        info["weeks_remaining"] = days // 7
        if start is not None:
            elapsed = max((today - start).days, 0)
            info["current_week"] = (elapsed % 30) // 7 + 1
    return info


def age_from(birth_date_value, today=None):
    """حساب العمر بالسنوات من تاريخ الميلاد، أو None إن غاب/فسد التاريخ."""
    born = _parse_date(birth_date_value)
    if born is None:
        return None
    today = today or date.today()
    years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return max(years, 0)
