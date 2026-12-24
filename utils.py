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
