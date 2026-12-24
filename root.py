# -*- coding: utf-8 -*-
"""الصفحات الجذرية: الصفحة الرئيسية (/)، صفحة الخدمات (/services)، وصفحة من نحن (/about)."""

from datetime import date

from flask import Blueprint, render_template, session

import service
from auth import login_required

bp = Blueprint("root", __name__)


@bp.route("/")
@login_required
def dashboard():
    stats, upcoming, recent_tx = service.get_dashboard_stats(session["user_id"])
    return render_template("dashboard.html", stats=stats, upcoming=upcoming,
                           recent_tx=recent_tx, today=date.today())


@bp.route("/services")
@login_required
def services():
    return render_template("services.html")


@bp.route("/about")
def about():
    # صفحة عامة (دون دخول) — محتواها سيُحدَّد لاحقاً
    return render_template("about.html")
