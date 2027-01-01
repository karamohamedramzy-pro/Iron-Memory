# -*- coding: utf-8 -*-
"""خدمة وسائط الشاشة الثانية: رفع صور وفيديوهات من جهاز المدرب،
ترتيبها، حذفها، اختيار ما يُعرض (صور بالتناوب كل 10 ثوانٍ أو فيديو)
للعرض على النافذة الثانية (شاشة التلفاز/العرض في الصالة)."""

import os
import uuid

from flask import url_for
from werkzeug.utils import secure_filename

from database import BASE_DIR, get_db

UPLOAD_ROOT = os.path.join(BASE_DIR, "static", "uploads")
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "gif", "webp"}
VIDEO_EXTENSIONS = {"mp4", "webm", "mov"}
SLIDESHOW_SECONDS = 10


def _kind_of(file_storage):
    """تحديد نوع الملف وامتداده من الاسم و(MIME) إن وُجد."""
    name = (file_storage.filename or "").lower()
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    mime = (file_storage.mimetype or "")
    if ext in IMAGE_EXTENSIONS and (not mime or mime.startswith("image/")):
        return "image", ext
    if ext in VIDEO_EXTENSIONS and (not mime or mime.startswith("video/")):
        return "video", ext
    return None, ext


def _ensure_settings(conn, user_id):
    conn.execute(
        "INSERT OR IGNORE INTO display_settings (user_id, mode) VALUES (?, 'images')",
        (user_id,))
    conn.commit()


def get_display_settings(user_id):
    if user_id is not None and user_id < 0:
        # مستخدم تجريبي وهمي (demo): افتراضيات عرض دون أي كتابة في القاعدة
        return {"user_id": user_id, "mode": "images",
                "active_video_id": None, "updated_at": None}
    conn = get_db()
    try:
        _ensure_settings(conn, user_id)
        row = conn.execute(
            "SELECT * FROM display_settings WHERE user_id=?", (user_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


def list_media(user_id):
    """إرجاع (صور مرتبة، فيديوهات مرتبة) كما يريد المدرب ترتيب عرضها."""
    conn = get_db()
    try:
        images = [dict(r) for r in conn.execute(
            "SELECT * FROM display_media WHERE user_id=? AND kind='image' "
            "ORDER BY sort_order ASC, id ASC", (user_id,))]
        videos = [dict(r) for r in conn.execute(
            "SELECT * FROM display_media WHERE user_id=? AND kind='video' "
            "ORDER BY sort_order ASC, id ASC", (user_id,))]
        return images, videos
    finally:
        conn.close()


def save_uploads(user_id, files):
    """حفظ ملفات مرفوعة جديدة في static/uploads مع ترتيب يلي الموجود."""
    saved = 0
    rejected = 0
    conn = get_db()
    try:
        for fs in files:
            if not fs or not fs.filename:
                continue
            kind, ext = _kind_of(fs)
            if not kind:
                rejected += 1
                continue
            subdir = os.path.join(UPLOAD_ROOT, kind + "s")
            os.makedirs(subdir, exist_ok=True)
            stored_name = uuid.uuid4().hex + "." + ext
            fs.save(os.path.join(subdir, stored_name))
            next_order = conn.execute(
                "SELECT COALESCE(MAX(sort_order), 0) + 1 AS n FROM display_media "
                "WHERE user_id=? AND kind=?", (user_id, kind)).fetchone()["n"]
            conn.execute(
                "INSERT INTO display_media (user_id, kind, filename, original_name, sort_order) "
                "VALUES (?,?,?,?,?)",
                (user_id, kind, stored_name,
                 secure_filename(fs.filename)[:200], next_order))
            saved += 1
            # أول فيديو يُرفع يُفعَّل تلقائياً للعرض إذا لم يوجد مفعَّل
            if kind == "video":
                _ensure_settings(conn, user_id)
                cur = conn.execute(
                    "SELECT active_video_id FROM display_settings WHERE user_id=?",
                    (user_id,)).fetchone()
                if not cur["active_video_id"]:
                    vid = conn.execute(
                        "SELECT MAX(id) AS id FROM display_media WHERE user_id=? AND kind='video'",
                        (user_id,)).fetchone()["id"]
                    conn.execute(
                        "UPDATE display_settings SET active_video_id=? WHERE user_id=?",
                        (vid, user_id))
        conn.commit()
    finally:
        conn.close()
    if saved == 0:
        return False, ("لم يُحمَّل أي ملف. الصور المدعومة JPG/PNG/GIF/WebP "
                       "والفيديو MP4/WebM/MOV.")
    if rejected:
        return True, f"تم تحميل {saved} ملفاً بنجاح، ورُفض {rejected} بسبب نوعه."
    return True, "تم تحميل الملفات إلى معرض الشاشة بنجاح."


def set_display_mode(user_id, mode):
    if mode not in ("images", "video"):
        mode = "images"
    conn = get_db()
    try:
        _ensure_settings(conn, user_id)
        conn.execute(
            "UPDATE display_settings SET mode=?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?",
            (mode, user_id))
        conn.commit()
        return True, "تم حفظ وضع العرض."
    finally:
        conn.close()


def activate_video(user_id, media_id):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id FROM display_media WHERE id=? AND user_id=? AND kind='video'",
            (media_id, user_id)).fetchone()
        if not row:
            return False, "الفيديو غير موجود."
        _ensure_settings(conn, user_id)
        conn.execute(
            "UPDATE display_settings SET active_video_id=?, mode='video', "
            "updated_at=CURRENT_TIMESTAMP WHERE user_id=?",
            (media_id, user_id))
        conn.commit()
        return True, "تم اختيار الفيديو للعرض على الشاشة الثانية."
    finally:
        conn.close()


def delete_media(user_id, media_id):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM display_media WHERE id=? AND user_id=?",
            (media_id, user_id)).fetchone()
        if not row:
            return False, "الملف غير موجود."
        path = os.path.join(UPLOAD_ROOT, row["kind"] + "s", row["filename"])
        try:
            os.remove(path)
        except OSError:
            pass
        conn.execute("DELETE FROM display_media WHERE id=? AND user_id=?",
                     (media_id, user_id))
        if row["kind"] == "video":
            _ensure_settings(conn, user_id)
            settings = conn.execute(
                "SELECT active_video_id FROM display_settings WHERE user_id=?",
                (user_id,)).fetchone()
            if settings["active_video_id"] == media_id:
                nxt = conn.execute(
                    "SELECT MIN(id) AS id FROM display_media WHERE user_id=? AND kind='video'",
                    (user_id,)).fetchone()["id"]
                conn.execute(
                    "UPDATE display_settings SET active_video_id=? WHERE user_id=?",
                    (nxt, user_id))
        conn.commit()
        return True, "تم حذف الملف من المعرض."
    finally:
        conn.close()


def move_media(user_id, media_id, direction):
    """تقديم/تأخير ملف في ترتيب العرض (تبديل مع الجار من نفس النوع)."""
    if direction not in ("up", "down"):
        return False, "اتجاه غير صالح."
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM display_media WHERE id=? AND user_id=?",
            (media_id, user_id)).fetchone()
        if not row:
            return False, "الملف غير موجود."
        siblings = [dict(r) for r in conn.execute(
            "SELECT * FROM display_media WHERE user_id=? AND kind=? "
            "ORDER BY sort_order ASC, id ASC", (user_id, row["kind"]))]
        index = next((i for i, m in enumerate(siblings) if m["id"] == media_id), None)
        if index is None:
            return False, "الملف غير موجود."
        swap_with = index - 1 if direction == "up" else index + 1
        if swap_with < 0 or swap_with >= len(siblings):
            return True, "تم تحديث الترتيب."
        a, b = siblings[index], siblings[swap_with]
        conn.execute("UPDATE display_media SET sort_order=? WHERE id=?",
                     (b["sort_order"], a["id"]))
        conn.execute("UPDATE display_media SET sort_order=? WHERE id=?",
                     (a["sort_order"], b["id"]))
        conn.commit()
        return True, "تم تحديث الترتيب."
    finally:
        conn.close()


def get_display_payload(user_id):
    """حمولة صفحة الشاشة الثانية: الوضع + الصور مرتبة + الفيديو المفعَّل."""
    images, videos = list_media(user_id)
    settings = get_display_settings(user_id)
    active_video = next((v for v in videos if v["id"] == settings["active_video_id"]), None)
    if active_video is None and videos:
        active_video = videos[0]
    return {
        "mode": settings["mode"],
        "seconds": SLIDESHOW_SECONDS,
        "images": [{
            "id": m["id"], "name": m["original_name"],
            "url": url_for("static", filename="uploads/images/" + m["filename"]),
        } for m in images],
        "videos": [{
            "id": m["id"], "name": m["original_name"],
            "url": url_for("static", filename="uploads/videos/" + m["filename"]),
        } for m in videos],
        "video": ({
            "id": active_video["id"], "name": active_video["original_name"],
            "url": url_for("static", filename="uploads/videos/" + active_video["filename"]),
        } if active_video else None),
    }
