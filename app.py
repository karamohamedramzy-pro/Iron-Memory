# -*- coding: utf-8 -*-
"""
الذاكرة الحديدية - Iron Memory
تطبيق Flask لإدارة: الملاحظات + المصاريف والمداخيل اليومية + تذكيرات الأحداث المهمة
التخزين المحلي: SQLite
ربط خارجي: مزامنة عبر REST API (صفحة المزامنة الخارجية)
قوالب العرض: XHTML 1.0 Strict
"""

import io
import json
import os
import re
import secrets
import sqlite3
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (
    Flask, flash, g, jsonify, redirect, render_template, request,
    send_file, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "data.db")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "iron-memory-secret-key-change-me-2026")
try:
    app.json.ensure_ascii = False
except Exception:
    pass

# --- إعدادات الجلسة (Session): كوكي آمن، دائم 7 أيام، يُدمَّر عند الخروج ---
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_NAME="iron_memory_session",
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
)

SUPPORTED_LANGS = ("ar", "en", "fr")

TRANSLATIONS = {
    "ar": {
        "app_name": "الذاكرة الحديدية", "home": "الصفحة الرئيسية",
        "services": "الخدمات", "notes": "الملاحظات",
        "finances": "المداخيل والمصاريف", "events": "المواعيد",
        "sync_api": "المزامنة الخارجية", "about": "من نحن",
        "logout": "تسجيل الخروج", "login_btn": "تسجيل الدخول",
        "register_btn": "إنشاء حساب", "welcome_back": "مرحباً بعودتك",
        "login_subtitle": "سجّل الدخول للوصول إلى ملاحظاتك ومصاريفك وتذكيراتك.",
        "username_or_contact": "اسم المستخدم أو البريد الإلكتروني أو رقم الهاتف",
        "username_ph": "مثال: demo أو 0551234567",
        "password_label": "كلمة المرور", "no_account": "ليس لديك حساب؟",
        "create_one": "أنشئ حساباً جديداً",
        "demo_account": "حساب تجريبي جاهز",
        "register_title": "إنشاء حساب جديد",
        "register_subtitle": "أنشئ حسابك وابدأ بتنظيم ملاحظاتك ومصاريفك وأحداثك المهمة.",
        "username_label": "اسم المستخدم", "email_label": "البريد الإلكتروني",
        "phone_label": "رقم الهاتف", "phone_hint": "يُستعمل رقم هاتفك للعثور على حسابك ولمشاركة الملاحظات معك برقم الهاتف.",
        "confirm_password": "تأكيد كلمة المرور",
        "password_ph_hint": "6 أحرف على الأقل",
        "confirm_ph": "أعد كتابة كلمة المرور",
        "have_account": "عندك حساب من قبل؟",
        "hero_subtitle": "ذاكرتك اليومية المنظمة — ملاحظاتك، أموالك، ومواعيدك المهمة في مكان واحد.",
        "change_background": "تغيير الصورة", "video_background": "فيديو الخلفية",
        "stop_video": "إيقاف الفيديو", "go_services": "تصفح الخدمات",
        "home_subtitle": "نظرة شاملة على ملاحظاتك ومالك وأحداثك القادمة.",
        "month_balance": "رصيد هذا الشهر", "income_word": "دخل",
        "expenses_word": "مصاريف", "today_movement": "حركة اليوم",
        "notes_count_card": "عدد الملاحظات",
        "view_notes": "عرض الملاحظات وتعديلها",
        "events_count_card": "الأحداث المسجلة",
        "view_countdown": "عرض العد التنازلي",
        "upcoming_events": "أقرب الأحداث القادمة",
        "latest_transactions": "آخر الحركات المالية",
        "no_upcoming": "لا توجد أحداث قادمة.", "no_transactions_yet": "لا توجد حركات بعد.",
        "currency": "دج", "remaining_prefix": "يتبقى", "day_word": "يوم",
        "days_left_word": "يوم متبقي", "today_is_event": "الحدث اليوم",
        "tomorrow_event": "غداً", "ago_prefix": "فات منذ",
        "services_subtitle": "اختر خدمة للبدء — ملاحظاتك ومالك ومواعيدك مرتبة هنا.",
        "open_service": "فتح الخدمة", "sidebar_menu": "قائمة الخدمات",
        "close_menu": "إغلاق", "my_services": "خدماتي",
        "notes_desc": "تدوين وتنظيم الملاحظات مع البحث والتثبيت والمشاركة برقم الهاتف.",
        "finances_desc": "تتبع مداخيلك ومصاريفك اليومية ومعرفة صافي اليوم والشهر.",
        "events_desc": "سجّل مواعيدك المهمة واعرف كم يوماً تبقّى حتى حلولها.",
        "about_placeholder": "سيتم تحديد محتوى هذه الصفحة لاحقاً. شكراً لزيارتك الذاكرة الحديدية.",
        "notes_page_subtitle": "إدارة وتدوين ملاحظاتك، مع المشاركة برقم الهاتف من قائمة النقاط الثلاث.",
        "search_ph": "ابحث في الملاحظات...", "search_btn": "بحث",
        "add_note": "إضافة ملاحظة جديدة", "edit_note": "تعديل الملاحظة",
        "note_title_label": "عنوان الملاحظة", "category_label": "التصنيف",
        "category_ph": "عام، عمل، دراسة...", "pin_top": "تثبيت في الأعلى",
        "content_label": "محتوى الملاحظة", "content_ph": "اكتب ملاحظتك هنا...",
        "save_changes": "حفظ التعديل", "add_btn_generic": "إضافة",
        "cancel_edit": "إلغاء التعديل",
        "my_notes": "ملاحظاتي والملاحظات المشتركة معي",
        "edit_btn": "تعديل", "delete_btn": "حذف", "pinned_badge": "مثبتة",
        "shared_with_me": "مشتركة معي", "shared_badge": "مشتركة",
        "from_word": "من", "shared_with_label": "مشتركة مع",
        "cancel_sharing": "إلغاء المشاركة",
        "share_phone_label": "رقم هاتف الشخص المراد مشاركته",
        "share_type_label": "نوع المشاركة",
        "share_read_only_opt": "قراءة فقط — يرى الملاحظة ولا يستطيع تعديلها أو حذفها",
        "share_read_write_opt": "قراءة وكتابة — يستطيع أيضاً تعديل الملاحظة",
        "share_note_btn": "مشاركة الملاحظة", "cancel_btn": "إلغاء",
        "share_must_register": "يجب أن يكون لدى الشخص حساب في الذاكرة الحديدية مسجل بنفس رقم الهاتف.",
        "menu_edit": "تعديل الملاحظة",
        "menu_share_read": "مشاركة — قراءة فقط",
        "menu_share_write": "مشاركة — قراءة وكتابة",
        "menu_delete_note": "حذف الملاحظة",
        "read_only_note": "مشتركة معك للقراءة فقط",
        "read_only_actions": "قراءة فقط — لا يمكنك التعديل أو الحذف أو إعادة المشاركة",
        "write_actions": "يمكنك التعديل — الحذف والمشاركة لصاحب الملاحظة فقط",
        "last_edit": "آخر تعديل", "no_notes_match": "لا توجد ملاحظات مطابقة.",
        "finances_title": "المداخيل والمصاريف اليومية",
        "finances_subtitle": "سجّل دخلك ومصاريفك يوماً بيوم، وعدّل أو احذف أي حركة.",
        "today_income_card": "دخل اليوم", "today_expenses_card": "مصاريف اليوم",
        "today_net_card": "صافي اليوم", "month_net_card": "صافي هذا الشهر",
        "add_transaction": "إضافة حركة مالية جديدة",
        "edit_transaction": "تعديل الحركة المالية",
        "type_label": "النوع", "expense_option": "مصروف",
        "income_option": "دخل (مدخول)", "title_label": "العنوان",
        "amount_label": "المبلغ (دج)", "date_label": "التاريخ",
        "note_label": "ملاحظة", "optional_note_ph": "ملاحظة اختيارية",
        "title_ph": "مثال: تسوق، راتب، فاتورة كهرباء...",
        "category_ph2": "طعام، نقل، راتب...",
        "add_movement_btn": "إضافة الحركة",
        "review_transactions": "مراجعة الحركات",
        "filter_all": "الكل", "filter_income": "المداخيل فقط",
        "filter_expenses": "المصاريف فقط", "col_actions": "إجراءات",
        "no_transactions_filter": "لا توجد حركات مطابقة لهذا الفلتر.",
        "events_title": "المواعيد والأحداث المهمة",
        "events_subtitle": "سجّل أحداثك المهمة واعرف تلقائياً كم يوماً تبقى حتى تصل.",
        "add_event": "إضافة حدث / تاريخ مهم جديد",
        "edit_event": "تعديل الحدث", "event_title_label": "عنوان الحدث",
        "event_title_ph": "مثال: موعد طبي، سفر، عيد ميلاد، امتحان...",
        "event_date_label": "تاريخ الحدث",
        "remind_before_label": "ذكّرني قبل (أيام)",
        "description_label": "وصف الحدث",
        "description_ph": "تفاصيل إضافية عن الحدث...",
        "add_event_btn": "إضافة الحدث", "my_events_title": "أحداثي مرتبة حسب التاريخ",
        "remind_before_text": "تذكير قبل الحدث بـ",
        "no_events_yet": "لا توجد أحداث بعد.",
        "sync_desc": "التخزين الأساسي محلي (SQLite). هذه الصفحة تسمح لك بربط التطبيق بخادم / قاعدة بيانات خارجية عبر REST API: إرسال بياناتك إليه، أو جلب البيانات منه، أو تصديرها كملف JSON.",
        "sync_settings_title": "إعدادات الـ API الخارجي",
        "api_base_label": "الرابط الأساسي (Base URL)",
        "api_endpoint_label": "المسار / الـ Endpoint",
        "api_key_label": "مفتاح API (يُرسل كـ Bearer و X-API-Key)",
        "enable_sync": "تفعيل المزامنة الخارجية",
        "save_settings_btn": "حفظ الإعدادات",
        "last_sync_label": "آخر حالة مزامنة",
        "sync_no_attempt": "لا توجد محاولة مزامنة بعد",
        "status_label": "الحالة", "sync_actions_title": "إجراءات المزامنة",
        "sync_test_btn": "اختبار الاتصال (GET)",
        "sync_push_btn": "إرسال بياناتي إلى الخادم الخارجي (POST)",
        "sync_push_desc": "يرسل JSON يحتوي كل ملاحظاتك وحركاتك المالية وأحداثك.",
        "sync_pull_btn": "جلب البيانات من الخادم الخارجي (GET + استيراد)",
        "sync_pull_desc": "يستورد ما يرجع من الخادم إلى قاعدتك المحلية. قد تتكرر السجلات عند التكرار.",
        "sync_export_btn": "تصدير كل بياناتي كملف JSON",
        "sync_import_file": "استيراد ملف JSON:",
        "sync_import_btn": "استيراد الملف",
        "sync_expected_title": "الصيغة المتوقعة للـ JSON",
        "sync_expected_desc": "الخادم الخارجي يجب أن يستقبل ويرسل البيانات بهذه الصيغة:",
        "sync_own_api_title": "الـ API الخاص بهذا التطبيق (للربط العكسي)",
        "sync_own_api_desc": "يمكن لقاعدة بيانات خارجية أو تطبيق آخر أن يجلب بياناتك من هذا التطبيق مباشرة:",
        "sync_health_desc": "فحص أن الخادم يعمل",
        "sync_data_desc": "كل بياناتك بصيغة JSON — يتطلب الترويسة",
        "sync_your_token": "رمز الـ API الخاص بك (احفظه سراً):",
        "footer_text": "الحفظ محلي في SQLite مع إمكانية المزامنة عبر API · قوالب XHTML 1.0 Strict",
        "fl_login_required": "يرجى تسجيل الدخول أولاً.",
        "fl_fill_all": "يرجى ملء جميع الحقول بما فيها رقم الهاتف.",
        "fl_phone_invalid": "رقم الهاتف غير صحيح. أدخل رقماً من 10 أرقام مثل 0551234567.",
        "fl_password_mismatch": "كلمتا المرور غير متطابقتين.",
        "fl_password_short": "كلمة المرور يجب أن تكون 6 أحرف على الأقل.",
        "fl_user_exists": "اسم المستخدم أو البريد الإلكتروني أو رقم الهاتف مستعمل من قبل.",
        "fl_account_created": "تم إنشاء حسابك بنجاح. مرحباً بك في الذاكرة الحديدية.",
        "fl_login_success": "تم تسجيل الدخول بنجاح.",
        "fl_login_failed": "بيانات الدخول غير صحيحة. تحقق من اسم المستخدم وكلمة المرور.",
        "fl_logout_success": "تم تسجيل الخروج.",
        "fl_note_readonly_edit": "هذه الملاحظة مشتركة معك للقراءة فقط، لا يمكنك تعديلها.",
        "fl_note_no_access": "لا يمكنك الوصول إلى هذه الملاحظة.",
        "fl_note_title_required": "عنوان الملاحظة مطلوب.",
        "fl_cannot_edit_note": "لا يمكنك تعديل هذه الملاحظة. التعديل مسموح فقط للمالك أو لمن شُركت معه بصلاحية القراءة والكتابة.",
        "fl_note_edited": "تم تعديل الملاحظة بنجاح.",
        "fl_note_added": "تمت إضافة الملاحظة بنجاح.",
        "fl_cannot_delete_note": "لا يمكنك حذف هذه الملاحظة، الحذف لصاحب الملاحظة فقط.",
        "fl_note_deleted": "تم حذف الملاحظة.",
        "fl_share_owner_only": "يمكن لصاحب الملاحظة فقط مشاركتها مع الآخرين.",
        "fl_phone_not_found": "لا يوجد أي مستخدم مسجل بهذا الرقم. تأكد من رقم الهاتف ومن أن الشخص أنشأ حسابه أولاً.",
        "fl_cannot_share_self": "هذه ملاحظتك أصلاً، لا يمكنك مشاركتها مع نفسك.",
        "fl_unshare_owner_only": "يمكن لصاحب الملاحظة فقط إلغاء المشاركة.",
        "fl_unshared": "تم إلغاء المشاركة مع هذا الشخص.",
        "fl_amount_invalid": "المبلغ غير صحيح. أدخل رقماً صحيحاً.",
        "fl_tx_title_required": "عنوان الحركة المالية مطلوب.",
        "fl_tx_edited": "تم تعديل الحركة المالية بنجاح.",
        "fl_tx_added": "تمت إضافة الحركة المالية بنجاح.",
        "fl_tx_deleted": "تم حذف الحركة المالية.",
        "fl_event_required": "عنوان الحدث وتاريخه مطلوبان.",
        "fl_event_edited": "تم تعديل الحدث بنجاح.",
        "fl_event_added": "تمت إضافة الحدث بنجاح.",
        "fl_event_deleted": "تم حذف الحدث.",
        "fl_sync_saved": "تم حفظ إعدادات المزامنة الخارجية.",
        "fl_sync_no_url_save_first": "لم يتم إدخال رابط الـ API بعد. احفظ الإعدادات أولاً.",
        "fl_sync_set_url_first": "حدد رابط الـ API في الإعدادات أولاً ثم احفظه.",
        "fl_sync_bad_json": "الخادم الخارجي لم يرجع JSON صالحاً بالصيغة المتوقعة.",
        "fl_choose_json": "اختر ملف JSON أولاً.",
    },
    "en": {
        "app_name": "Iron Memory", "home": "Home",
        "services": "Services", "notes": "Notes",
        "finances": "Income & Expenses", "events": "Appointments",
        "sync_api": "External Sync", "about": "About Us",
        "logout": "Logout", "login_btn": "Login",
        "register_btn": "Create Account", "welcome_back": "Welcome Back",
        "login_subtitle": "Sign in to access your notes, finances and reminders.",
        "username_or_contact": "Username, email or phone number",
        "username_ph": "e.g. demo or 0551234567",
        "password_label": "Password", "no_account": "Don't have an account?",
        "create_one": "Create a new account",
        "demo_account": "Ready demo account",
        "register_title": "Create New Account",
        "register_subtitle": "Create your account and start organizing your notes, finances and important events.",
        "username_label": "Username", "email_label": "Email",
        "phone_label": "Phone Number", "phone_hint": "Your phone number is used to find your account and to share notes with you.",
        "confirm_password": "Confirm Password",
        "password_ph_hint": "At least 6 characters",
        "confirm_ph": "Re-enter your password",
        "have_account": "Already have an account?",
        "hero_subtitle": "Your organized daily memory — your notes, money and important appointments in one place.",
        "change_background": "Change Image", "video_background": "Background Video",
        "stop_video": "Stop Video", "go_services": "Browse Services",
        "home_subtitle": "An overview of your notes, money and upcoming events.",
        "month_balance": "This Month's Balance", "income_word": "Income",
        "expenses_word": "Expenses", "today_movement": "Today's Activity",
        "notes_count_card": "Number of Notes",
        "view_notes": "View and edit notes",
        "events_count_card": "Registered Events",
        "view_countdown": "View countdown",
        "upcoming_events": "Upcoming Events",
        "latest_transactions": "Latest Transactions",
        "no_upcoming": "No upcoming events.", "no_transactions_yet": "No transactions yet.",
        "currency": "DZD", "remaining_prefix": "Left", "day_word": "day(s)",
        "days_left_word": "days left", "today_is_event": "Event Today",
        "tomorrow_event": "Tomorrow", "ago_prefix": "Passed",
        "services_subtitle": "Choose a service to get started — your notes, money and appointments are organized here.",
        "open_service": "Open Service", "sidebar_menu": "Services Menu",
        "close_menu": "Close", "my_services": "My Services",
        "notes_desc": "Write and organize notes with search, pinning and phone-number sharing.",
        "finances_desc": "Track your daily income and expenses and your daily/monthly balance.",
        "events_desc": "Record your important appointments and see how many days remain.",
        "about_placeholder": "The content of this page will be defined later. Thank you for visiting Iron Memory.",
        "notes_page_subtitle": "Manage and write your notes, with phone sharing from the three-dot menu.",
        "search_ph": "Search notes...", "search_btn": "Search",
        "add_note": "Add a New Note", "edit_note": "Edit Note",
        "note_title_label": "Note Title", "category_label": "Category",
        "category_ph": "General, work, study...", "pin_top": "Pin to Top",
        "content_label": "Note Content", "content_ph": "Write your note here...",
        "save_changes": "Save Changes", "add_btn_generic": "Add",
        "cancel_edit": "Cancel Edit",
        "my_notes": "My Notes and Shared Notes",
        "edit_btn": "Edit", "delete_btn": "Delete", "pinned_badge": "Pinned",
        "shared_with_me": "Shared with Me", "shared_badge": "Shared",
        "from_word": "from", "shared_with_label": "Shared with",
        "cancel_sharing": "Remove Sharing",
        "share_phone_label": "Phone number of the person to share with",
        "share_type_label": "Sharing Type",
        "share_read_only_opt": "Read only — can view but not edit or delete",
        "share_read_write_opt": "Read & write — can also edit the note",
        "share_note_btn": "Share Note", "cancel_btn": "Cancel",
        "share_must_register": "The person must have an Iron Memory account registered with the same phone number.",
        "menu_edit": "Edit Note",
        "menu_share_read": "Share — Read only",
        "menu_share_write": "Share — Read & Write",
        "menu_delete_note": "Delete Note",
        "read_only_note": "Shared with you as read-only",
        "read_only_actions": "Read only — you cannot edit, delete or re-share",
        "write_actions": "You can edit — deletion and sharing are for the owner only",
        "last_edit": "Last edited", "no_notes_match": "No matching notes.",
        "finances_title": "Daily Income & Expenses",
        "finances_subtitle": "Record your income and expenses day by day, and edit or delete any transaction.",
        "today_income_card": "Today's Income", "today_expenses_card": "Today's Expenses",
        "today_net_card": "Today's Net", "month_net_card": "This Month's Net",
        "add_transaction": "Add a New Transaction",
        "edit_transaction": "Edit Transaction",
        "type_label": "Type", "expense_option": "Expense",
        "income_option": "Income", "title_label": "Title",
        "amount_label": "Amount (DZD)", "date_label": "Date",
        "note_label": "Note", "optional_note_ph": "Optional note",
        "title_ph": "e.g. shopping, salary, electricity bill...",
        "category_ph2": "Food, transport, salary...",
        "add_movement_btn": "Add Transaction",
        "review_transactions": "Review Transactions",
        "filter_all": "All", "filter_income": "Income Only",
        "filter_expenses": "Expenses Only", "col_actions": "Actions",
        "no_transactions_filter": "No transactions match this filter.",
        "events_title": "Appointments & Important Events",
        "events_subtitle": "Record your important events and automatically see how many days remain.",
        "add_event": "Add a New Event / Date",
        "edit_event": "Edit Event", "event_title_label": "Event Title",
        "event_title_ph": "e.g. doctor appointment, trip, birthday, exam...",
        "event_date_label": "Event Date",
        "remind_before_label": "Remind me before (days)",
        "description_label": "Event Description",
        "description_ph": "Additional event details...",
        "add_event_btn": "Add Event", "my_events_title": "My Events Sorted by Date",
        "remind_before_text": "Reminder before event by",
        "no_events_yet": "No events yet.",
        "sync_desc": "Primary storage is local (SQLite). This page lets you link the app to an external server/database via REST API: send your data to it, fetch data from it, or export it as JSON.",
        "sync_settings_title": "External API Settings",
        "api_base_label": "Base URL", "api_endpoint_label": "Endpoint Path",
        "api_key_label": "API Key (sent as Bearer and X-API-Key)",
        "enable_sync": "Enable external sync",
        "save_settings_btn": "Save Settings",
        "last_sync_label": "Last sync status",
        "sync_no_attempt": "No sync attempt yet",
        "status_label": "Status", "sync_actions_title": "Sync Actions",
        "sync_test_btn": "Test Connection (GET)",
        "sync_push_btn": "Send my data to external server (POST)",
        "sync_push_desc": "Sends JSON containing all your notes, transactions and events.",
        "sync_pull_btn": "Fetch data from external server (GET + Import)",
        "sync_pull_desc": "Imports what the server returns into your local database. Records may duplicate if repeated.",
        "sync_export_btn": "Export all my data as JSON",
        "sync_import_file": "Import a JSON file:",
        "sync_import_btn": "Import File",
        "sync_expected_title": "Expected JSON Format",
        "sync_expected_desc": "The external server must receive and send data in this format:",
        "sync_own_api_title": "This App's Own API (Reverse Link)",
        "sync_own_api_desc": "An external database or app can fetch your data directly from this app:",
        "sync_health_desc": "Check that the server is running",
        "sync_data_desc": "All your data as JSON — requires header",
        "sync_your_token": "Your API token (keep it secret):",
        "footer_text": "Local SQLite storage with API sync · XHTML 1.0 Strict templates",
        "fl_login_required": "Please log in first.",
        "fl_fill_all": "Please fill in all fields including the phone number.",
        "fl_phone_invalid": "Invalid phone number. Enter 10 digits like 0551234567.",
        "fl_password_mismatch": "Passwords do not match.",
        "fl_password_short": "Password must be at least 6 characters.",
        "fl_user_exists": "Username, email or phone number already in use.",
        "fl_account_created": "Account created successfully. Welcome to Iron Memory.",
        "fl_login_success": "Logged in successfully.",
        "fl_login_failed": "Invalid credentials. Check your username and password.",
        "fl_logout_success": "Logged out.",
        "fl_note_readonly_edit": "This note is shared with you read-only; you cannot edit it.",
        "fl_note_no_access": "You cannot access this note.",
        "fl_note_title_required": "Note title is required.",
        "fl_cannot_edit_note": "You cannot edit this note. Editing is allowed only for the owner or read-write recipients.",
        "fl_note_edited": "Note updated successfully.",
        "fl_note_added": "Note added successfully.",
        "fl_cannot_delete_note": "You cannot delete this note; only the owner can.",
        "fl_note_deleted": "Note deleted.",
        "fl_share_owner_only": "Only the note owner can share it.",
        "fl_phone_not_found": "No user is registered with this number. Check the phone number and make sure the person created an account first.",
        "fl_cannot_share_self": "This is your own note; you cannot share it with yourself.",
        "fl_unshare_owner_only": "Only the note owner can remove sharing.",
        "fl_unshared": "Sharing removed for this person.",
        "fl_amount_invalid": "Invalid amount. Enter a valid number.",
        "fl_tx_title_required": "Transaction title is required.",
        "fl_tx_edited": "Transaction updated successfully.",
        "fl_tx_added": "Transaction added successfully.",
        "fl_tx_deleted": "Transaction deleted.",
        "fl_event_required": "Event title and date are required.",
        "fl_event_edited": "Event updated successfully.",
        "fl_event_added": "Event added successfully.",
        "fl_event_deleted": "Event deleted.",
        "fl_sync_saved": "External sync settings saved.",
        "fl_sync_no_url_save_first": "No API URL entered yet. Save the settings first.",
        "fl_sync_set_url_first": "Set the API URL in the settings and save it first.",
        "fl_sync_bad_json": "The external server did not return valid JSON in the expected format.",
        "fl_choose_json": "Choose a JSON file first.",
    },
    "fr": {
        "app_name": "Mémoire de Fer", "home": "Accueil",
        "services": "Services", "notes": "Notes",
        "finances": "Revenus et dépenses", "events": "Rendez-vous",
        "sync_api": "Synchronisation externe", "about": "À propos",
        "logout": "Se déconnecter", "login_btn": "Connexion",
        "register_btn": "Créer un compte", "welcome_back": "Bon retour",
        "login_subtitle": "Connectez-vous pour accéder à vos notes, finances et rappels.",
        "username_or_contact": "Nom d'utilisateur, e-mail ou numéro de téléphone",
        "username_ph": "ex. : demo ou 0551234567",
        "password_label": "Mot de passe", "no_account": "Pas encore de compte ?",
        "create_one": "Créez un compte",
        "demo_account": "Compte de démonstration prêt",
        "register_title": "Créer un nouveau compte",
        "register_subtitle": "Créez votre compte et commencez à organiser vos notes, finances et événements importants.",
        "username_label": "Nom d'utilisateur", "email_label": "E-mail",
        "phone_label": "Numéro de téléphone", "phone_hint": "Votre numéro sert à retrouver votre compte et à partager des notes avec vous.",
        "confirm_password": "Confirmer le mot de passe",
        "password_ph_hint": "Au moins 6 caractères",
        "confirm_ph": "Saisissez à nouveau le mot de passe",
        "have_account": "Vous avez déjà un compte ?",
        "hero_subtitle": "Votre mémoire quotidienne organisée — notes, finances et rendez-vous importants au même endroit.",
        "change_background": "Changer l'image", "video_background": "Vidéo d'arrière-plan",
        "stop_video": "Arrêter la vidéo", "go_services": "Voir les services",
        "home_subtitle": "Un aperçu de vos notes, de vos finances et de vos prochains événements.",
        "month_balance": "Solde de ce mois", "income_word": "Revenus",
        "expenses_word": "Dépenses", "today_movement": "Activité du jour",
        "notes_count_card": "Nombre de notes",
        "view_notes": "Voir et modifier les notes",
        "events_count_card": "Événements enregistrés",
        "view_countdown": "Voir le compte à rebours",
        "upcoming_events": "Prochains événements",
        "latest_transactions": "Dernières transactions",
        "no_upcoming": "Aucun événement à venir.", "no_transactions_yet": "Aucune transaction pour le moment.",
        "currency": "DA", "remaining_prefix": "Reste", "day_word": "jour(s)",
        "days_left_word": "jours restants", "today_is_event": "Événement aujourd'hui",
        "tomorrow_event": "Demain", "ago_prefix": "Il y a",
        "services_subtitle": "Choisissez un service pour commencer — vos notes, finances et rendez-vous sont organisés ici.",
        "open_service": "Ouvrir le service", "sidebar_menu": "Menu des services",
        "close_menu": "Fermer", "my_services": "Mes services",
        "notes_desc": "Rédigez et organisez vos notes avec recherche, épinglage et partage par téléphone.",
        "finances_desc": "Suivez vos revenus et dépenses quotidiens et votre solde du jour et du mois.",
        "events_desc": "Enregistrez vos rendez-vous importants et voyez combien de jours il reste.",
        "about_placeholder": "Le contenu de cette page sera défini ultérieurement. Merci de visiter Mémoire de Fer.",
        "notes_page_subtitle": "Gérez et rédigez vos notes, avec partage par téléphone via le menu trois points.",
        "search_ph": "Rechercher dans les notes...", "search_btn": "Rechercher",
        "add_note": "Ajouter une note", "edit_note": "Modifier la note",
        "note_title_label": "Titre de la note", "category_label": "Catégorie",
        "category_ph": "Général, travail, études...", "pin_top": "Épingler en haut",
        "content_label": "Contenu de la note", "content_ph": "Écrivez votre note ici...",
        "save_changes": "Enregistrer les modifications", "add_btn_generic": "Ajouter",
        "cancel_edit": "Annuler",
        "my_notes": "Mes notes et notes partagées",
        "edit_btn": "Modifier", "delete_btn": "Supprimer", "pinned_badge": "Épinglée",
        "shared_with_me": "Partagée avec moi", "shared_badge": "Partagée",
        "from_word": "de", "shared_with_label": "Partagée avec",
        "cancel_sharing": "Retirer le partage",
        "share_phone_label": "Numéro de téléphone de la personne",
        "share_type_label": "Type de partage",
        "share_read_only_opt": "Lecture seule — peut voir sans modifier ni supprimer",
        "share_read_write_opt": "Lecture et écriture — peut aussi modifier la note",
        "share_note_btn": "Partager la note", "cancel_btn": "Annuler",
        "share_must_register": "La personne doit avoir un compte Mémoire de Fer avec le même numéro de téléphone.",
        "menu_edit": "Modifier la note",
        "menu_share_read": "Partager — Lecture seule",
        "menu_share_write": "Partager — Lecture et écriture",
        "menu_delete_note": "Supprimer la note",
        "read_only_note": "Partagée avec vous en lecture seule",
        "read_only_actions": "Lecture seule — modification, suppression et nouveau partage interdits",
        "write_actions": "Vous pouvez modifier — suppression et partage réservés au propriétaire",
        "last_edit": "Dernière modification", "no_notes_match": "Aucune note correspondante.",
        "finances_title": "Revenus et dépenses quotidiens",
        "finances_subtitle": "Enregistrez vos revenus et dépenses au quotidien, et modifiez ou supprimez toute transaction.",
        "today_income_card": "Revenus du jour", "today_expenses_card": "Dépenses du jour",
        "today_net_card": "Solde du jour", "month_net_card": "Solde de ce mois",
        "add_transaction": "Ajouter une transaction",
        "edit_transaction": "Modifier la transaction",
        "type_label": "Type", "expense_option": "Dépense",
        "income_option": "Revenu", "title_label": "Titre",
        "amount_label": "Montant (DA)", "date_label": "Date",
        "note_label": "Note", "optional_note_ph": "Note facultative",
        "title_ph": "ex. : courses, salaire, facture d'électricité...",
        "category_ph2": "Alimentation, transport, salaire...",
        "add_movement_btn": "Ajouter la transaction",
        "review_transactions": "Révision des transactions",
        "filter_all": "Tout", "filter_income": "Revenus uniquement",
        "filter_expenses": "Dépenses uniquement", "col_actions": "Actions",
        "no_transactions_filter": "Aucune transaction ne correspond à ce filtre.",
        "events_title": "Rendez-vous et événements importants",
        "events_subtitle": "Enregistrez vos événements importants et voyez automatiquement combien de jours il reste.",
        "add_event": "Ajouter un événement / une date importante",
        "edit_event": "Modifier l'événement", "event_title_label": "Titre de l'événement",
        "event_title_ph": "ex. : rendez-vous médical, voyage, anniversaire, examen...",
        "event_date_label": "Date de l'événement",
        "remind_before_label": "Me rappeler avant (jours)",
        "description_label": "Description de l'événement",
        "description_ph": "Détails supplémentaires...",
        "add_event_btn": "Ajouter l'événement", "my_events_title": "Mes événements triés par date",
        "remind_before_text": "Rappel avant l'événement de",
        "no_events_yet": "Aucun événement pour le moment.",
        "sync_desc": "Le stockage principal est local (SQLite). Cette page permet de lier l'application à un serveur ou une base externe via REST API : y envoyer vos données, les récupérer, ou les exporter en JSON.",
        "sync_settings_title": "Paramètres de l'API externe",
        "api_base_label": "URL de base (Base URL)",
        "api_endpoint_label": "Chemin / Endpoint",
        "api_key_label": "Clé API (envoyée en Bearer et X-API-Key)",
        "enable_sync": "Activer la synchronisation externe",
        "save_settings_btn": "Enregistrer les paramètres",
        "last_sync_label": "Dernier état de synchronisation",
        "sync_no_attempt": "Aucune synchronisation pour le moment",
        "status_label": "État", "sync_actions_title": "Actions de synchronisation",
        "sync_test_btn": "Tester la connexion (GET)",
        "sync_push_btn": "Envoyer mes données au serveur externe (POST)",
        "sync_push_desc": "Envoie un JSON contenant toutes vos notes, transactions et événements.",
        "sync_pull_btn": "Récupérer les données du serveur externe (GET + Import)",
        "sync_pull_desc": "Importe les données renvoyées par le serveur dans votre base locale. Des doublons peuvent apparaître si vous répétez.",
        "sync_export_btn": "Exporter toutes mes données en JSON",
        "sync_import_file": "Importer un fichier JSON :",
        "sync_import_btn": "Importer le fichier",
        "sync_expected_title": "Format JSON attendu",
        "sync_expected_desc": "Le serveur externe doit recevoir et envoyer les données dans ce format :",
        "sync_own_api_title": "L'API propre de cette application (lien inverse)",
        "sync_own_api_desc": "Une base ou application externe peut récupérer vos données directement depuis cette application :",
        "sync_health_desc": "Vérifier que le serveur fonctionne",
        "sync_data_desc": "Toutes vos données en JSON — nécessite l'en-tête",
        "sync_your_token": "Votre token API (gardez-le secret) :",
        "footer_text": "Stockage local SQLite avec synchronisation API · Gabarits XHTML 1.0 Strict",
        "fl_login_required": "Veuillez d'abord vous connecter.",
        "fl_fill_all": "Veuillez remplir tous les champs, y compris le numéro de téléphone.",
        "fl_phone_invalid": "Numéro de téléphone invalide. Entrez 10 chiffres comme 0551234567.",
        "fl_password_mismatch": "Les mots de passe ne correspondent pas.",
        "fl_password_short": "Le mot de passe doit contenir au moins 6 caractères.",
        "fl_user_exists": "Nom d'utilisateur, e-mail ou numéro de téléphone déjà utilisé.",
        "fl_account_created": "Compte créé avec succès. Bienvenue dans Mémoire de Fer.",
        "fl_login_success": "Connexion réussie.",
        "fl_login_failed": "Identifiants incorrects. Vérifiez le nom d'utilisateur et le mot de passe.",
        "fl_logout_success": "Déconnecté.",
        "fl_note_readonly_edit": "Cette note est partagée avec vous en lecture seule ; vous ne pouvez pas la modifier.",
        "fl_note_no_access": "Vous ne pouvez pas accéder à cette note.",
        "fl_note_title_required": "Le titre de la note est requis.",
        "fl_cannot_edit_note": "Vous ne pouvez pas modifier cette note. Seul le propriétaire ou un destinataire en lecture-écriture le peut.",
        "fl_note_edited": "Note modifiée avec succès.",
        "fl_note_added": "Note ajoutée avec succès.",
        "fl_cannot_delete_note": "Vous ne pouvez pas supprimer cette note ; seul le propriétaire le peut.",
        "fl_note_deleted": "Note supprimée.",
        "fl_share_owner_only": "Seul le propriétaire peut partager cette note.",
        "fl_phone_not_found": "Aucun utilisateur enregistré avec ce numéro. Vérifiez le numéro et que la personne a créé son compte.",
        "fl_cannot_share_self": "C'est votre propre note ; vous ne pouvez pas la partager avec vous-même.",
        "fl_unshare_owner_only": "Seul le propriétaire peut retirer le partage.",
        "fl_unshared": "Partage retiré pour cette personne.",
        "fl_amount_invalid": "Montant invalide. Entrez un nombre valide.",
        "fl_tx_title_required": "Le titre de la transaction est requis.",
        "fl_tx_edited": "Transaction modifiée avec succès.",
        "fl_tx_added": "Transaction ajoutée avec succès.",
        "fl_tx_deleted": "Transaction supprimée.",
        "fl_event_required": "Le titre et la date de l'événement sont requis.",
        "fl_event_edited": "Événement modifié avec succès.",
        "fl_event_added": "Événement ajouté avec succès.",
        "fl_event_deleted": "Événement supprimé.",
        "fl_sync_saved": "Paramètres de synchronisation externe enregistrés.",
        "fl_sync_no_url_save_first": "Aucune URL API saisie. Enregistrez d'abord les paramètres.",
        "fl_sync_set_url_first": "Définissez d'abord l'URL de l'API dans les paramètres et enregistrez-les.",
        "fl_sync_bad_json": "Le serveur externe n'a pas renvoyé de JSON valide au format attendu.",
        "fl_choose_json": "Choisissez d'abord un fichier JSON.",
    },
}


@app.before_request
def _set_language():
    lang = request.cookies.get("lang") or session.get("lang") or "ar"
    if lang not in SUPPORTED_LANGS:
        lang = "ar"
    g.lang = lang
    g.dir = "rtl" if lang == "ar" else "ltr"
    if session.get("user_id"):
        session.permanent = True


@app.context_processor
def _inject_i18n():
    lang = getattr(g, "lang", "ar") or "ar"

    def t(key):
        return TRANSLATIONS.get(lang, {}).get(key, TRANSLATIONS["ar"].get(key, key))

    def translate_message(msg):
        if lang == "ar":
            return msg
        for k, ar_text in TRANSLATIONS["ar"].items():
            if ar_text == msg:
                return TRANSLATIONS.get(lang, {}).get(k, msg)
        return msg

    return {"t": t, "current_lang": lang,
            "current_dir": "rtl" if lang == "ar" else "ltr",
            "translate_message": translate_message}


@app.after_request
def _no_store_auth_pages(response):
    # منع التخزين المؤقت لصفحات المستخدم المسجل (خصوصية الجلسة)
    if session.get("user_id") and response.content_type and             response.content_type.startswith("text/html"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/set-language/<lang>")
def set_language(lang):
    if lang not in SUPPORTED_LANGS:
        lang = "ar"
    next_url = request.args.get("next", "") or url_for("dashboard")
    if not next_url.startswith("/") or next_url.startswith("//"):
        next_url = url_for("dashboard")
    resp = redirect(next_url)
    resp.set_cookie("lang", lang, max_age=60 * 60 * 24 * 365,
                    samesite="Lax", httponly=False)
    return resp



# ---------------------------------------------------------------------------
# قاعدة البيانات المحلية (SQLite)
# ---------------------------------------------------------------------------
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT UNIQUE NOT NULL,
            email         TEXT UNIQUE NOT NULL,
            phone         TEXT,
            password_hash TEXT NOT NULL,
            api_token     TEXT,
            created_at    TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS notes (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title      TEXT NOT NULL,
            content    TEXT,
            category   TEXT DEFAULT 'عام',
            pinned     INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            type        TEXT NOT NULL CHECK (type IN ('income', 'expense')),
            title       TEXT NOT NULL,
            amount      REAL NOT NULL,
            category    TEXT DEFAULT 'عام',
            date        TEXT NOT NULL,
            note        TEXT,
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS events (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title          TEXT NOT NULL,
            description    TEXT,
            event_date     TEXT NOT NULL,
            category       TEXT DEFAULT 'عام',
            remind_before  INTEGER DEFAULT 0,
            created_at     TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS note_shares (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            note_id           INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
            owner_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            shared_with_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            permission        TEXT NOT NULL DEFAULT 'read'
                              CHECK (permission IN ('read', 'write')),
            created_at        TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (note_id, shared_with_id)
        );

        CREATE TABLE IF NOT EXISTS sync_settings (
            user_id      INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            api_base_url TEXT DEFAULT '',
            api_endpoint TEXT DEFAULT '',
            api_key      TEXT DEFAULT '',
            enabled      INTEGER DEFAULT 0,
            last_sync_at TEXT,
            last_status  TEXT DEFAULT ''
        );
        """
    )
    conn.commit()

    # ترحيل (Migration) لقواعد البيانات القديمة: إضافة عمود الهاتف إن غاب
    cols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "phone" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN phone TEXT")
        conn.commit()
    try:
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_phone "
            "ON users(phone) WHERE phone IS NOT NULL"
        )
        conn.commit()
    except sqlite3.Error:
        pass
    # إعطاء الحساب التجريبي رقم هاتف افتراضي إن لم يكن له رقم بعد
    conn.execute(
        "UPDATE users SET phone='0550000000' "
        "WHERE username='demo' AND (phone IS NULL OR phone='')"
    )
    conn.commit()

    # إنشاء حساب تجريبي أول مرة (demo / 123456) مع بيانات توضيحية
    cur = conn.execute("SELECT COUNT(*) AS c FROM users")
    if cur.fetchone()["c"] == 0:
        token = secrets.token_hex(16)
        cur = conn.execute(
            "INSERT INTO users (username, email, phone, password_hash, api_token) "
            "VALUES (?, ?, ?, ?, ?)",
            ("demo", "demo@ironmemory.local", "0550000000",
             generate_password_hash("123456"), token),
        )
        uid = cur.lastrowid
        today = date.today().isoformat()
        conn.execute(
            "INSERT INTO notes (user_id, title, content, category, pinned) VALUES (?,?,?,?,?)",
            (uid, "مرحباً بك في الذاكرة الحديدية",
             "هنا يمكنك تدوين ملاحظاتك المهمة، تتبع مصاريفك ومداخيلك اليومية، "
             "ومعرفة كم يوماً تبقى حتى أحداثك المهمة.",
             "ترحيب", 1),
        )
        conn.execute(
            "INSERT INTO transactions (user_id, type, title, amount, category, date, note) VALUES (?,?,?,?,?,?,?)",
            (uid, "income", "راتب شهري", 80000, "راتب", today, "دخل هذا الشهر"),
        )
        conn.execute(
            "INSERT INTO transactions (user_id, type, title, amount, category, date, note) VALUES (?,?,?,?,?,?,?)",
            (uid, "expense", "مواد غذائية", 4500, "طعام", today, "تسوق أسبوعي"),
        )
        # حدث بعد 12 يوماً من اليوم لعرض العد التنازلي
        from datetime import timedelta
        soon = (date.today() + timedelta(days=12)).isoformat()
        conn.execute(
            "INSERT INTO events (user_id, title, description, event_date, category, remind_before) VALUES (?,?,?,?,?,?)",
            (uid, "موعد مهم - مثال", "غيّر هذا التاريخ من صفحة الأحداث وسترى العد التنازلي يتحدث تلقائياً.",
             soon, "شخصي", 2),
        )
        conn.execute(
            "INSERT INTO sync_settings (user_id) VALUES (?)", (uid,)
        )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# أدوات مساعدة
# ---------------------------------------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("يرجى تسجيل الدخول أولاً.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def current_user_id():
    return session.get("user_id")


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


def get_note_access(conn, note_id, user_id):
    """إرجاع (note_dict, access) حيث access = owner | write | read | None."""
    row = conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    if not row:
        return None, None
    note = dict(row)
    if note["user_id"] == user_id:
        return note, "owner"
    share = conn.execute(
        "SELECT permission FROM note_shares WHERE note_id=? AND shared_with_id=?",
        (note_id, user_id),
    ).fetchone()
    if share:
        return note, share["permission"]
    return note, None


def days_remaining(event_date_str):
    """حساب عدد الأيام المتبقية حتى تاريخ الحدث."""
    try:
        d = datetime.strptime(event_date_str[:10], "%Y-%m-%d").date()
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


def collect_user_data(user_id):
    """جمع كل بيانات المستخدم بصيغة JSON للمزامنة / التصدير."""
    conn = get_db()
    data = {
        "app": "iron-memory",
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "notes": [dict(r) for r in conn.execute(
            "SELECT title, content, category, pinned, created_at, updated_at "
            "FROM notes WHERE user_id=? ORDER BY pinned DESC, updated_at DESC", (user_id,))],
        "transactions": [dict(r) for r in conn.execute(
            "SELECT type, title, amount, category, date, note, created_at "
            "FROM transactions WHERE user_id=? ORDER BY date DESC, id DESC", (user_id,))],
        "events": [dict(r) for r in conn.execute(
            "SELECT title, description, event_date, category, remind_before, created_at "
            "FROM events WHERE user_id=? ORDER BY event_date ASC", (user_id,))],
    }
    conn.close()
    return data


def import_data(user_id, data):
    """استيراد بيانات JSON (من ملف أو من API خارجي) إلى القاعدة المحلية."""
    counts = {"notes": 0, "transactions": 0, "events": 0}
    if not isinstance(data, dict):
        return counts
    conn = get_db()
    for n in data.get("notes", []) or []:
        if isinstance(n, dict) and n.get("title"):
            conn.execute(
                "INSERT INTO notes (user_id, title, content, category, pinned) VALUES (?,?,?,?,?)",
                (user_id, str(n["title"])[:200], str(n.get("content", "")),
                 str(n.get("category", "عام")), 1 if n.get("pinned") else 0),
            )
            counts["notes"] += 1
    for t in data.get("transactions", []) or []:
        if isinstance(t, dict) and t.get("title") and t.get("amount") is not None:
            typ = "income" if t.get("type") == "income" else "expense"
            conn.execute(
                "INSERT INTO transactions (user_id, type, title, amount, category, date, note) "
                "VALUES (?,?,?,?,?,?,?)",
                (user_id, typ, str(t["title"])[:200], float(t["amount"]),
                 str(t.get("category", "عام")), str(t.get("date") or date.today().isoformat())[:10],
                 str(t.get("note", ""))),
            )
            counts["transactions"] += 1
    for e in data.get("events", []) or []:
        if isinstance(e, dict) and e.get("title") and e.get("event_date"):
            conn.execute(
                "INSERT INTO events (user_id, title, description, event_date, category, remind_before) "
                "VALUES (?,?,?,?,?,?)",
                (user_id, str(e["title"])[:200], str(e.get("description", "")),
                 str(e["event_date"])[:10], str(e.get("category", "عام")),
                 int(e.get("remind_before", 0) or 0)),
            )
            counts["events"] += 1
    conn.commit()
    conn.close()
    return counts


def external_headers(api_key):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        headers["X-API-Key"] = api_key
    return headers


def full_api_url(base, endpoint):
    base = (base or "").strip().rstrip("/")
    endpoint = (endpoint or "").strip()
    if endpoint.startswith("http"):
        return endpoint
    if endpoint:
        return base + (endpoint if endpoint.startswith("/") else "/" + endpoint)
    return base


def save_sync_status(user_id, status):
    conn = get_db()
    conn.execute(
        "UPDATE sync_settings SET last_sync_at=?, last_status=? WHERE user_id=?",
        (datetime.now().isoformat(timespec="seconds"), status, user_id),
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# صفحات المصادقة: تسجيل الدخول وإنشاء حساب
# ---------------------------------------------------------------------------
@app.route("/")
@login_required
def dashboard():
    uid = current_user_id()
    conn = get_db()
    today = date.today().isoformat()
    month_prefix = today[:7]  # YYYY-MM

    def total(sql, params):
        row = conn.execute(sql, params).fetchone()
        return row[0] if row and row[0] is not None else 0

    stats = {
        "notes_count": total("SELECT COUNT(*) FROM notes WHERE user_id=?", (uid,)),
        "today_income": total(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='income' AND date=?",
            (uid, today)),
        "today_expense": total(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='expense' AND date=?",
            (uid, today)),
        "month_income": total(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='income' AND substr(date,1,7)=?",
            (uid, month_prefix)),
        "month_expense": total(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='expense' AND substr(date,1,7)=?",
            (uid, month_prefix)),
        "events_count": total("SELECT COUNT(*) FROM events WHERE user_id=?", (uid,)),
    }
    stats["balance"] = stats["month_income"] - stats["month_expense"]
    stats["today_balance"] = stats["today_income"] - stats["today_expense"]

    upcoming = [dict(r) for r in conn.execute(
        "SELECT * FROM events WHERE user_id=? AND date(event_date) >= date('now') "
        "ORDER BY event_date ASC LIMIT 3", (uid,))]
    for ev in upcoming:
        ev["days"], ev["days_label"] = days_remaining(ev["event_date"])

    recent_tx = [dict(r) for r in conn.execute(
        "SELECT * FROM transactions WHERE user_id=? ORDER BY date DESC, id DESC LIMIT 5", (uid,))]
    conn.close()
    return render_template("dashboard.html", stats=stats, upcoming=upcoming,
                           recent_tx=recent_tx, today=date.today())


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = normalize_phone(request.form.get("phone", ""))
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not username or not email or not phone or not password:
            flash("يرجى ملء جميع الحقول بما فيها رقم الهاتف.", "error")
            return redirect(url_for("register"))
        if not is_valid_phone(phone):
            flash("رقم الهاتف غير صحيح. أدخل رقماً من 10 أرقام مثل 0551234567.", "error")
            return redirect(url_for("register"))
        if password != confirm:
            flash("كلمتا المرور غير متطابقتين.", "error")
            return redirect(url_for("register"))
        if len(password) < 6:
            flash("كلمة المرور يجب أن تكون 6 أحرف على الأقل.", "error")
            return redirect(url_for("register"))

        conn = get_db()
        exists = conn.execute(
            "SELECT id FROM users WHERE username=? OR email=? OR phone=?",
            (username, email, phone),
        ).fetchone()
        if exists:
            conn.close()
            flash("اسم المستخدم أو البريد الإلكتروني أو رقم الهاتف مستعمل من قبل.", "error")
            return redirect(url_for("register"))

        token = secrets.token_hex(16)
        cur = conn.execute(
            "INSERT INTO users (username, email, phone, password_hash, api_token) "
            "VALUES (?,?,?,?,?)",
            (username, email, phone, generate_password_hash(password), token),
        )
        uid = cur.lastrowid
        conn.execute("INSERT INTO sync_settings (user_id) VALUES (?)", (uid,))
        conn.commit()
        conn.close()

        session.clear()
        session.permanent = True
        session["user_id"] = uid
        session["username"] = username
        flash("تم إنشاء حسابك بنجاح. مرحباً بك في الذاكرة الحديدية.", "success")
        return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username=? OR email=? OR phone=?",
            (username, username.lower(), normalize_phone(username)),
        ).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()  # تدمير أي جلسة سابقة وإنشاء جلسة جديدة نظيفة
            session.permanent = True
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash("تم تسجيل الدخول بنجاح.", "success")
            return redirect(url_for("dashboard"))
        flash("بيانات الدخول غير صحيحة. تحقق من اسم المستخدم وكلمة المرور.", "error")
        return redirect(url_for("login"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("تم تسجيل الخروج.", "success")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# الجزء الأول: الملاحظات (إضافة / تعديل / حذف)
# ---------------------------------------------------------------------------
@app.route("/notes")
@login_required
def notes():
    uid = current_user_id()
    q = request.args.get("q", "").strip()
    edit_id = request.args.get("edit", type=int)
    conn = get_db()

    # ملاحظاتي + الملاحظات المشتركة معي (قراءة فقط أو قراءة وكتابة)
    if q:
        rows = [dict(r) for r in conn.execute(
            "SELECT n.*, s.permission AS shared_permission, u.username AS owner_username "
            "FROM notes n "
            "LEFT JOIN note_shares s ON s.note_id=n.id AND s.shared_with_id=? "
            "LEFT JOIN users u ON u.id=n.user_id "
            "WHERE (n.user_id=? OR s.id IS NOT NULL) "
            "AND (n.title LIKE ? OR n.content LIKE ?) "
            "ORDER BY n.pinned DESC, n.updated_at DESC",
            (uid, uid, f"%{q}%", f"%{q}%"))]
    else:
        rows = [dict(r) for r in conn.execute(
            "SELECT n.*, s.permission AS shared_permission, u.username AS owner_username "
            "FROM notes n "
            "LEFT JOIN note_shares s ON s.note_id=n.id AND s.shared_with_id=? "
            "LEFT JOIN users u ON u.id=n.user_id "
            "WHERE (n.user_id=? OR s.id IS NOT NULL) "
            "ORDER BY n.pinned DESC, n.updated_at DESC",
            (uid, uid))]

    for note in rows:
        if note["user_id"] == uid:
            note["access"] = "owner"
        else:
            note["access"] = note.get("shared_permission") or "read"
        note["shared_with_me"] = note["user_id"] != uid
        note["editable"] = note["access"] in ("owner", "write")
        # الأشخاص الذين شاركتُ معهم هذه الملاحظة (تظهر للمالك فقط)
        if note["access"] == "owner":
            note["shares"] = [dict(r) for r in conn.execute(
                "SELECT s.id AS share_id, s.permission, u.username AS shared_username, "
                "u.phone AS shared_phone "
                "FROM note_shares s JOIN users u ON u.id=s.shared_with_id "
                "WHERE s.note_id=? ORDER BY s.created_at ASC", (note["id"],))]
        else:
            note["shares"] = []

    editing = None
    if edit_id:
        note_obj, access = get_note_access(conn, edit_id, uid)
        if access in ("owner", "write"):
            editing = note_obj
        elif access == "read":
            flash("هذه الملاحظة مشتركة معك للقراءة فقط، لا يمكنك تعديلها.", "error")
        elif note_obj:
            flash("لا يمكنك الوصول إلى هذه الملاحظة.", "error")
    conn.close()
    return render_template("notes.html", notes=rows, editing=editing, q=q)


@app.route("/notes/save", methods=["POST"])
@login_required
def notes_save():
    uid = current_user_id()
    note_id = request.form.get("id", type=int)
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    category = request.form.get("category", "عام").strip() or "عام"
    pinned = 1 if request.form.get("pinned") else 0
    if not title:
        flash("عنوان الملاحظة مطلوب.", "error")
        return redirect(url_for("notes"))
    conn = get_db()
    if note_id:
        _note, access = get_note_access(conn, note_id, uid)
        if access not in ("owner", "write"):
            conn.close()
            flash("لا يمكنك تعديل هذه الملاحظة. "
                  "التعديل مسموح فقط للمالك أو لمن شُركت معه بصلاحية القراءة والكتابة.",
                  "error")
            return redirect(url_for("notes"))
        conn.execute(
            "UPDATE notes SET title=?, content=?, category=?, pinned=?, updated_at=CURRENT_TIMESTAMP "
            "WHERE id=?",
            (title, content, category, pinned, note_id),
        )
        flash("تم تعديل الملاحظة بنجاح.", "success")
    else:
        conn.execute(
            "INSERT INTO notes (user_id, title, content, category, pinned) VALUES (?,?,?,?,?)",
            (uid, title, content, category, pinned),
        )
        flash("تمت إضافة الملاحظة بنجاح.", "success")
    conn.commit()
    conn.close()
    return redirect(url_for("notes"))


@app.route("/notes/delete/<int:note_id>", methods=["POST"])
@login_required
def notes_delete(note_id):
    uid = current_user_id()
    conn = get_db()
    _note, access = get_note_access(conn, note_id, uid)
    if access != "owner":
        conn.close()
        flash("لا يمكنك حذف هذه الملاحظة، الحذف لصاحب الملاحظة فقط.", "error")
        return redirect(url_for("notes"))
    conn.execute("DELETE FROM notes WHERE id=? AND user_id=?", (note_id, uid))
    conn.commit()
    conn.close()
    flash("تم حذف الملاحظة.", "success")
    return redirect(url_for("notes"))


@app.route("/notes/<int:note_id>/share", methods=["POST"])
@login_required
def notes_share(note_id):
    """مشاركة ملاحظة مع مستخدم آخر عبر رقم هاتفه (قراءة فقط أو قراءة وكتابة)."""
    uid = current_user_id()
    phone = normalize_phone(request.form.get("phone", ""))
    permission = request.form.get("permission", "read")
    if permission not in ("read", "write"):
        permission = "read"
    if not is_valid_phone(phone):
        flash("رقم الهاتف غير صحيح. أدخل رقماً من 10 أرقام مثل 0551234567.", "error")
        return redirect(url_for("notes"))
    conn = get_db()
    _note, access = get_note_access(conn, note_id, uid)
    if access != "owner":
        conn.close()
        flash("يمكن لصاحب الملاحظة فقط مشاركتها مع الآخرين.", "error")
        return redirect(url_for("notes"))
    recipient = conn.execute(
        "SELECT id, username FROM users WHERE phone=?", (phone,)
    ).fetchone()
    if not recipient:
        conn.close()
        flash("لا يوجد أي مستخدم مسجل بهذا الرقم. "
              "تأكد من رقم الهاتف ومن أن الشخص أنشأ حسابه أولاً.", "error")
        return redirect(url_for("notes"))
    if recipient["id"] == uid:
        conn.close()
        flash("هذه ملاحظتك أصلاً، لا يمكنك مشاركتها مع نفسك.", "error")
        return redirect(url_for("notes"))
    conn.execute(
        "INSERT INTO note_shares (note_id, owner_id, shared_with_id, permission) "
        "VALUES (?,?,?,?) "
        "ON CONFLICT(note_id, shared_with_id) DO UPDATE SET permission=excluded.permission",
        (note_id, uid, recipient["id"], permission),
    )
    conn.commit()
    conn.close()
    perm_label = "قراءة وكتابة" if permission == "write" else "قراءة فقط"
    flash(f"تمت مشاركة الملاحظة مع {recipient['username']} "
          f"({phone}) بصلاحية: {perm_label}.", "success")
    return redirect(url_for("notes"))


@app.route("/notes/<int:note_id>/unshare/<int:share_id>", methods=["POST"])
@login_required
def notes_unshare(note_id, share_id):
    """إلغاء مشاركة ملاحظة مع شخص (لصاحب الملاحظة فقط)."""
    uid = current_user_id()
    conn = get_db()
    _note, access = get_note_access(conn, note_id, uid)
    if access != "owner":
        conn.close()
        flash("يمكن لصاحب الملاحظة فقط إلغاء المشاركة.", "error")
        return redirect(url_for("notes"))
    conn.execute(
        "DELETE FROM note_shares WHERE id=? AND note_id=? AND owner_id=?",
        (share_id, note_id, uid),
    )
    conn.commit()
    conn.close()
    flash("تم إلغاء المشاركة مع هذا الشخص.", "success")
    return redirect(url_for("notes"))


# ---------------------------------------------------------------------------
# الجزء الثاني: المصاريف والمداخيل اليومية (إضافة / تعديل / حذف)
# ---------------------------------------------------------------------------
@app.route("/finances")
@login_required
def finances():
    uid = current_user_id()
    type_filter = request.args.get("type", "all")
    edit_id = request.args.get("edit", type=int)
    conn = get_db()

    where = "user_id=?"
    params = [uid]
    if type_filter in ("income", "expense"):
        where += " AND type=?"
        params.append(type_filter)
    rows = [dict(r) for r in conn.execute(
        f"SELECT * FROM transactions WHERE {where} ORDER BY date DESC, id DESC", params)]

    today = date.today().isoformat()
    today_income = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='income' AND date=?",
        (uid, today)).fetchone()[0]
    today_expense = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='expense' AND date=?",
        (uid, today)).fetchone()[0]
    month_income = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='income' AND substr(date,1,7)=?",
        (uid, today[:7])).fetchone()[0]
    month_expense = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='expense' AND substr(date,1,7)=?",
        (uid, today[:7])).fetchone()[0]

    editing = None
    if edit_id:
        row = conn.execute(
            "SELECT * FROM transactions WHERE id=? AND user_id=?", (edit_id, uid)).fetchone()
        editing = dict(row) if row else None
    conn.close()
    summary = {
        "today_income": today_income, "today_expense": today_expense,
        "today_balance": today_income - today_expense,
        "month_income": month_income, "month_expense": month_expense,
        "month_balance": month_income - month_expense,
    }
    return render_template("finances.html", transactions=rows, editing=editing,
                           summary=summary, type_filter=type_filter, today=today)


@app.route("/finances/save", methods=["POST"])
@login_required
def finances_save():
    uid = current_user_id()
    tx_id = request.form.get("id", type=int)
    typ = request.form.get("type", "expense")
    if typ not in ("income", "expense"):
        typ = "expense"
    title = request.form.get("title", "").strip()
    amount_raw = request.form.get("amount", "").strip()
    category = request.form.get("category", "عام").strip() or "عام"
    tx_date = request.form.get("date", "").strip() or date.today().isoformat()
    note = request.form.get("note", "").strip()
    try:
        amount = float(amount_raw)
        if amount < 0:
            amount = abs(amount)
    except (TypeError, ValueError):
        flash("المبلغ غير صحيح. أدخل رقماً صحيحاً.", "error")
        return redirect(url_for("finances"))
    if not title:
        flash("عنوان الحركة المالية مطلوب.", "error")
        return redirect(url_for("finances"))
    conn = get_db()
    if tx_id:
        conn.execute(
            "UPDATE transactions SET type=?, title=?, amount=?, category=?, date=?, note=? "
            "WHERE id=? AND user_id=?",
            (typ, title, amount, category, tx_date, note, tx_id, uid),
        )
        flash("تم تعديل الحركة المالية بنجاح.", "success")
    else:
        conn.execute(
            "INSERT INTO transactions (user_id, type, title, amount, category, date, note) "
            "VALUES (?,?,?,?,?,?,?)",
            (uid, typ, title, amount, category, tx_date, note),
        )
        flash("تمت إضافة الحركة المالية بنجاح.", "success")
    conn.commit()
    conn.close()
    return redirect(url_for("finances"))


@app.route("/finances/delete/<int:tx_id>", methods=["POST"])
@login_required
def finances_delete(tx_id):
    conn = get_db()
    conn.execute("DELETE FROM transactions WHERE id=? AND user_id=?",
                 (tx_id, current_user_id()))
    conn.commit()
    conn.close()
    flash("تم حذف الحركة المالية.", "success")
    return redirect(url_for("finances"))


# ---------------------------------------------------------------------------
# الجزء الثالث: تواريخ وأحداث مهمة + العد التنازلي (إضافة / تعديل / حذف)
# ---------------------------------------------------------------------------
@app.route("/events")
@login_required
def events():
    uid = current_user_id()
    edit_id = request.args.get("edit", type=int)
    conn = get_db()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM events WHERE user_id=? ORDER BY event_date ASC", (uid,))]
    editing = None
    if edit_id:
        row = conn.execute(
            "SELECT * FROM events WHERE id=? AND user_id=?", (edit_id, uid)).fetchone()
        editing = dict(row) if row else None
    conn.close()
    for ev in rows:
        ev["days"], ev["days_label"] = days_remaining(ev["event_date"])
    return render_template("events.html", events=rows, editing=editing, today=date.today())


@app.route("/events/save", methods=["POST"])
@login_required
def events_save():
    uid = current_user_id()
    event_id = request.form.get("id", type=int)
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    event_date = request.form.get("event_date", "").strip()
    category = request.form.get("category", "عام").strip() or "عام"
    try:
        remind_before = int(request.form.get("remind_before", 0) or 0)
    except ValueError:
        remind_before = 0
    if not title or not event_date:
        flash("عنوان الحدث وتاريخه مطلوبان.", "error")
        return redirect(url_for("events"))
    conn = get_db()
    if event_id:
        conn.execute(
            "UPDATE events SET title=?, description=?, event_date=?, category=?, remind_before=? "
            "WHERE id=? AND user_id=?",
            (title, description, event_date, category, remind_before, event_id, uid),
        )
        flash("تم تعديل الحدث بنجاح.", "success")
    else:
        conn.execute(
            "INSERT INTO events (user_id, title, description, event_date, category, remind_before) "
            "VALUES (?,?,?,?,?,?)",
            (uid, title, description, event_date, category, remind_before),
        )
        flash("تمت إضافة الحدث بنجاح.", "success")
    conn.commit()
    conn.close()
    return redirect(url_for("events"))


@app.route("/events/delete/<int:event_id>", methods=["POST"])
@login_required
def events_delete(event_id):
    conn = get_db()
    conn.execute("DELETE FROM events WHERE id=? AND user_id=?",
                 (event_id, current_user_id()))
    conn.commit()
    conn.close()
    flash("تم حذف الحدث.", "success")
    return redirect(url_for("events"))


# ---------------------------------------------------------------------------
# صفحة الخدمات (تجمع الملاحظات والمداخيل والمواعيد) وصفحة من نحن
# ---------------------------------------------------------------------------
@app.route("/services")
@login_required
def services():
    return render_template("services.html")


@app.route("/about")
def about():
    return render_template("about.html")


# ---------------------------------------------------------------------------
# الصفحة الثانية: الربط مع قاعدة بيانات خارجية باستعمال API
# ---------------------------------------------------------------------------
@app.route("/sync")
@login_required
def sync_page():
    uid = current_user_id()
    conn = get_db()
    settings = conn.execute(
        "SELECT * FROM sync_settings WHERE user_id=?", (uid,)).fetchone()
    user = conn.execute("SELECT api_token FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    if not settings:
        settings = {"api_base_url": "", "api_endpoint": "", "api_key": "",
                    "enabled": 0, "last_sync_at": None, "last_status": ""}
    return render_template("sync.html", settings=dict(settings),
                           api_token=user["api_token"] if user else "")


@app.route("/sync/settings", methods=["POST"])
@login_required
def sync_settings_save():
    uid = current_user_id()
    base = request.form.get("api_base_url", "").strip()
    endpoint = request.form.get("api_endpoint", "").strip()
    api_key = request.form.get("api_key", "").strip()
    enabled = 1 if request.form.get("enabled") else 0
    conn = get_db()
    conn.execute(
        "INSERT INTO sync_settings (user_id, api_base_url, api_endpoint, api_key, enabled) "
        "VALUES (?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET "
        "api_base_url=excluded.api_base_url, api_endpoint=excluded.api_endpoint, "
        "api_key=excluded.api_key, enabled=excluded.enabled",
        (uid, base, endpoint, api_key, enabled),
    )
    conn.commit()
    conn.close()
    flash("تم حفظ إعدادات المزامنة الخارجية.", "success")
    return redirect(url_for("sync_page"))


@app.route("/sync/test", methods=["POST"])
@login_required
def sync_test():
    uid = current_user_id()
    conn = get_db()
    s = conn.execute("SELECT * FROM sync_settings WHERE user_id=?", (uid,)).fetchone()
    conn.close()
    url = full_api_url(s["api_base_url"], s["api_endpoint"]) if s else ""
    if not url:
        flash("لم يتم إدخال رابط الـ API بعد. احفظ الإعدادات أولاً.", "error")
        return redirect(url_for("sync_page"))
    try:
        req = urllib.request.Request(url, headers=external_headers(s["api_key"]), method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            status = f"الاتصال ناجح (HTTP {resp.status})"
            save_sync_status(uid, status)
            flash(status + " — الخادم الخارجي يستجيب.", "success")
    except Exception as exc:
        status = f"فشل الاتصال: {exc}"
        save_sync_status(uid, status)
        flash(status, "error")
    return redirect(url_for("sync_page"))


@app.route("/sync/push", methods=["POST"])
@login_required
def sync_push():
    """إرسال بياناتنا المحلية إلى قاعدة البيانات الخارجية عبر POST JSON."""
    uid = current_user_id()
    conn = get_db()
    s = conn.execute("SELECT * FROM sync_settings WHERE user_id=?", (uid,)).fetchone()
    conn.close()
    url = full_api_url(s["api_base_url"], s["api_endpoint"]) if s else ""
    if not url:
        flash("حدد رابط الـ API في الإعدادات أولاً ثم احفظه.", "error")
        return redirect(url_for("sync_page"))
    payload = json.dumps(collect_user_data(uid), ensure_ascii=False).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=payload,
                                     headers=external_headers(s["api_key"]), method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8", "ignore")[:200]
            status = f"تم الإرسال بنجاح (HTTP {resp.status})"
            save_sync_status(uid, status)
            flash(status + ". " + body, "success")
    except urllib.error.HTTPError as exc:
        save_sync_status(uid, f"خطأ HTTP {exc.code}")
        flash(f"رفض الخادم الخارجي البيانات (HTTP {exc.code}). تأكد من الرابط ومفتاح API.", "error")
    except Exception as exc:
        save_sync_status(uid, f"فشل الإرسال: {exc}")
        flash(f"تعذر الاتصال بالخادم الخارجي: {exc}", "error")
    return redirect(url_for("sync_page"))


@app.route("/sync/pull", methods=["POST"])
@login_required
def sync_pull():
    """جلب البيانات من الـ API الخارجي (GET) واستيرادها محلياً."""
    uid = current_user_id()
    conn = get_db()
    s = conn.execute("SELECT * FROM sync_settings WHERE user_id=?", (uid,)).fetchone()
    conn.close()
    url = full_api_url(s["api_base_url"], s["api_endpoint"]) if s else ""
    if not url:
        flash("حدد رابط الـ API في الإعدادات أولاً ثم احفظه.", "error")
        return redirect(url_for("sync_page"))
    try:
        req = urllib.request.Request(url, headers=external_headers(s["api_key"]), method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8", "ignore")
        data = json.loads(raw)
        # بعض الـ APIs تغلف البيانات داخل مفتاح مثل data
        if isinstance(data, dict) and "notes" not in data and isinstance(data.get("data"), dict):
            data = data["data"]
        counts = import_data(uid, data)
        status = (f"تم الجلب بنجاح: {counts['notes']} ملاحظة، "
                  f"{counts['transactions']} حركة مالية، {counts['events']} حدث")
        save_sync_status(uid, status)
        flash(status + ". تنبيه: قد تتكرر السجلات إذا جلبت نفس البيانات مرتين.", "success")
    except json.JSONDecodeError:
        flash("الخادم الخارجي لم يرجع JSON صالحاً بالصيغة المتوقعة.", "error")
        save_sync_status(uid, "استجابة غير صالحة JSON")
    except Exception as exc:
        flash(f"تعذر الجلب من الخادم الخارجي: {exc}", "error")
        save_sync_status(uid, f"فشل الجلب: {exc}")
    return redirect(url_for("sync_page"))


@app.route("/sync/export")
@login_required
def sync_export():
    data = collect_user_data(current_user_id())
    buf = io.BytesIO(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    return send_file(buf, mimetype="application/json", as_attachment=True,
                     download_name="iron_memory_export.json")


@app.route("/sync/import", methods=["POST"])
@login_required
def sync_import():
    file = request.files.get("file")
    if not file or not file.filename:
        flash("اختر ملف JSON أولاً.", "error")
        return redirect(url_for("sync_page"))
    try:
        data = json.loads(file.read().decode("utf-8"))
        counts = import_data(current_user_id(), data)
        flash(f"تم الاستيراد: {counts['notes']} ملاحظة، "
              f"{counts['transactions']} حركة مالية، {counts['events']} حدث.", "success")
    except Exception as exc:
        flash(f"تعذر استيراد الملف: {exc}", "error")
    return redirect(url_for("sync_page"))


# ---------------------------------------------------------------------------
# API خاص بنا: يسمح لقاعدة بيانات / تطبيق خارجي بالاتصال بنا
# حماية: ترويسة X-API-Key يجب أن تطابق رمز المستخدم الظاهر في صفحة المزامنة
# ---------------------------------------------------------------------------
def user_by_token():
    token = request.headers.get("X-API-Key", "") or request.args.get("api_key", "")
    if not token:
        return None
    conn = get_db()
    user = conn.execute("SELECT id FROM users WHERE api_token=?", (token,)).fetchone()
    conn.close()
    return user["id"] if user else None


@app.route("/api/v1/data")
def api_data():
    uid = user_by_token()
    if not uid:
        return jsonify({"error": "invalid or missing API key"}), 401
    return jsonify(collect_user_data(uid))


@app.route("/api/v1/health")
def api_health():
    return jsonify({"status": "ok", "app": "الذاكرة الحديدية"})


# ---------------------------------------------------------------------------
# تهيئة القاعدة عند الاستيراد أيضاً (عند التشغيل عبر Gunicorn أو WSGI
# على الاستضافة، وليس عبر python app.py فقط) - دالة init_db آمنة للتكرار
init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
