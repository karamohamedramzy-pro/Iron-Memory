# -*- coding: utf-8 -*-
"""اختبارات تلقائية للذاكرة الحديدية — تشغيل: python -m unittest discover -s tests -v
تعتمد قاعدة بيانات SQLite مؤقتة معزولة لكل اختبار (لا تمس data.db الحقيقية)."""

import io
import re
import sqlite3
import tempfile
import unittest

from werkzeug.security import generate_password_hash

from factory import create_app


class IronMemoryTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        db_path = self._tmp.name + "/test.db"
        self.db_path = db_path
        self.app = create_app({
            "TESTING": True,
            "DATABASE": db_path,
            "SECRET_KEY": "test-secret-key",
        })
        self.client = self.app.test_client()

    def tearDown(self):
        self._tmp.cleanup()

    # --- أدوات مساعدة ---
    def csrf(self, client, path):
        resp = client.get(path)
        m = re.search(r'name="csrf_token" value="([^"]+)"', resp.get_data(as_text=True))
        self.assertIsNotNone(m, f"لم يتم العثور على رمز CSRF في {path}")
        return m.group(1)

    def login(self, client, username, password):
        token = self.csrf(client, "/login")
        return client.post("/login", data={
            "username": username, "password": password, "csrf_token": token,
        }, follow_redirects=True)

    def db(self, query, params=()):
        conn = sqlite3.connect(self.db_path)
        try:
            return conn.execute(query, params).fetchall()
        finally:
            conn.close()

    def insert_user(self, username, phone, password="secret123"):
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT INTO users (username, email, phone, password_hash, api_token) "
                "VALUES (?,?,?,?,?)",
                (username, username + "@test.local", phone,
                 generate_password_hash(password), "tok-" + username),
            )
            conn.commit()
        finally:
            conn.close()

    # --- الجلسة والحماية ---
    def test_protected_pages_redirect_to_login(self):
        for path in ("/", "/services", "/notes", "/finances", "/events", "/sync"):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 302, path)
            self.assertTrue(resp.headers["Location"].endswith("/login"), path)

    def test_about_is_public(self):
        resp = self.client.get("/about")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("من نحن", resp.get_data(as_text=True))

    # --- صفحة من نحن: عناوين وسط + QR قابل للتعديل + دليل PDF (مع الأعضاء) ---
    def test_about_qr_and_guide(self):
        page = self.client.get("/about")
        self.assertEqual(page.status_code, 200)
        body = page.get_data(as_text=True)
        # صورة التطبيق + العناوين دون بادئة «الجزء» + بند الأعضاء في الأول
        self.assertIn("about-app.jpg", body)
        self.assertIn("ما هو التطبيق وما مهمته؟", body)
        self.assertIn("افتح التطبيق من هاتفك", body)
        self.assertIn("المبرمج والتواصل", body)
        self.assertNotIn("الجزء الأول", body)
        self.assertNotIn("Running on", body)
        self.assertIn("الأعضاء: سجل المشتركين", body)
        self.assertIn("Ramzy Kara", body)
        self.assertIn("https://link.me/ramzy_kara", body)
        self.assertIn("https://discord.gg/tGUN4NjsU", body)
        # أيقونتا التواصل بجانب بعضهما
        self.assertIn('class="dev-icon-btn"', body)
        self.assertIn('class="dev-icon-btn discord"', body)
        # زرّا قراءة الدليل وتحميله + خانة رابط قابلة للتعديل + صورة QR
        self.assertIn('href="/about/guide"', body)
        self.assertIn('href="/about/guide/download"', body)
        self.assertIn('id="appLinkInput"', body)
        self.assertNotIn('id="appLinkInput" readonly', body)
        self.assertIn('id="copyAppLinkBtn"', body)
        self.assertIn('id="qrImg"', body)
        # رمز QR يُولَّد كـ SVG (من الرابط الافتراضي ومن رابط معدّل)
        qr = self.client.get("/about/qr")
        self.assertEqual(qr.status_code, 200)
        self.assertIn("image/svg+xml", qr.content_type)
        self.assertIn("<svg", qr.get_data(as_text=True))
        qr2 = self.client.get("/about/qr?url=https%3A%2F%2Fexample.com%2Fapp")
        self.assertEqual(qr2.status_code, 200)
        self.assertIn("<svg", qr2.get_data(as_text=True))
        # صفحة قراءة الدليل بلغة الواجهة وتشمل قسم الأعضاء ودون خطوات تشغيل
        guide = self.client.get("/about/guide")
        self.assertEqual(guide.status_code, 200)
        guide_body = guide.get_data(as_text=True)
        self.assertIn("دليل استعمال", guide_body)
        self.assertIn("الأعضاء والاشتراكات", guide_body)
        self.assertIn("guide-content", guide_body)
        self.assertNotIn("خطوات التشغيل", guide_body)
        # تحميل الدليل بصيغة PDF كمرفق ويشمل الأعضاء أيضاً
        dl = self.client.get("/about/guide/download")
        self.assertEqual(dl.status_code, 200)
        self.assertTrue(dl.content_type.startswith("application/pdf"))
        self.assertIn("attachment", dl.headers.get("Content-Disposition", ""))
        self.assertIn("IronMemory-Guide-AR.pdf",
                      dl.headers.get("Content-Disposition", ""))
        self.assertEqual(dl.get_data()[:4], b"%PDF")

    def test_login_by_phone_and_logout_destroys_session(self):
        resp = self.login(self.client, "0550000000", "123456")  # هاتف demo
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.client.get("/notes").status_code, 200)
        self.client.get("/logout", follow_redirects=True)
        self.assertEqual(self.client.get("/notes").status_code, 302)

    def test_register_requires_phone(self):
        token = self.csrf(self.client, "/register")
        self.client.post("/register", data={
            "username": "nophone", "email": "x@test.local",
            "password": "secret123", "confirm_password": "secret123",
            "csrf_token": token,
        }, follow_redirects=True)
        self.assertEqual(
            self.db("SELECT COUNT(*) FROM users WHERE username='nophone'")[0][0], 0)

    def test_csrf_protects_posts(self):
        self.login(self.client, "demo", "123456")
        resp = self.client.post("/notes/save", data={"title": "بدون رمز"})
        self.assertEqual(resp.status_code, 403)

    # --- الصفحة الرئيسية والخدمات ---
    def test_home_hero_and_services_sidebar(self):
        self.login(self.client, "demo", "123456")
        home = self.client.get("/").get_data(as_text=True)
        self.assertIn("الصفحة الرئيسية", home)
        self.assertIn('id="heroClock"', home)
        self.assertIn('id="heroMediaFile"', home)      # زر تغيير الصورة = تحميل من الجهاز
        self.assertNotIn("home-head", home)             # العنوان القديم أُزيل نهائياً
        self.assertIn("تغيير الصورة", home)
        self.assertIn("hero.mp4", home)
        services = self.client.get("/services").get_data(as_text=True)
        self.assertIn("services-sidebar", services)
        notes = self.client.get("/notes").get_data(as_text=True)
        self.assertIn("services-sidebar", notes)
        self.assertIn("&#8942;", notes)  # النقاط الثلاث

    # --- مشاركة الملاحظات والصلاحيات ---
    def test_notes_sharing_permissions(self):
        self.insert_user("userb", "0662222222")
        # A = demo ينشئ ملاحظة ويشاركها قراءة فقط
        self.login(self.client, "demo", "123456")
        token = self.csrf(self.client, "/notes")
        self.client.post("/notes/save", data={
            "title": "ملاحظة مشتركة", "content": "محتوى", "category": "عام",
            "csrf_token": token,
        }, follow_redirects=True)
        note_id = self.db("SELECT id FROM notes WHERE title='ملاحظة مشتركة'")[0][0]

        token = self.csrf(self.client, "/notes")
        self.client.post(f"/notes/{note_id}/share", data={
            "phone": "0662222222", "permission": "read", "csrf_token": token,
        }, follow_redirects=True)

        # B يراها لكن لا يستطيع تعديلها ولا حذفها
        client_b = self.app.test_client()
        self.login(client_b, "userb", "secret123")
        self.assertNotIn("ملاحظة مشتركة", client_b.get("/notes").get_data(as_text=True))
        self.assertIn("ملاحظة مشتركة",
                      client_b.get("/notes?view=shared").get_data(as_text=True))
        token_b = self.csrf(client_b, "/finances/new")
        client_b.post("/notes/save", data={
            "id": str(note_id), "title": "مخترقة", "content": "x",
            "category": "عام", "csrf_token": token_b,
        }, follow_redirects=True)
        self.assertEqual(self.db("SELECT title FROM notes WHERE id=?", (note_id,))[0][0],
                         "ملاحظة مشتركة")
        token_b = self.csrf(client_b, "/finances/new")
        client_b.post(f"/notes/{note_id}/delete", data={"csrf_token": token_b},
                      follow_redirects=True)
        self.assertEqual(self.db("SELECT COUNT(*) FROM notes WHERE id=?", (note_id,))[0][0], 1)

        # الترقية إلى قراءة وكتابة تسمح بالتعديل (لا بالحذف)
        token = self.csrf(self.client, "/notes")
        self.client.post(f"/notes/{note_id}/share", data={
            "phone": "0662222222", "permission": "write", "csrf_token": token,
        }, follow_redirects=True)
        token_b = self.csrf(client_b, "/finances/new")
        client_b.post("/notes/save", data={
            "id": str(note_id), "title": "معدلة من B", "content": "جديد",
            "category": "عام", "csrf_token": token_b,
        }, follow_redirects=True)
        self.assertEqual(self.db("SELECT title FROM notes WHERE id=?", (note_id,))[0][0],
                         "معدلة من B")

    # --- اللغات ---
    def test_language_switch_en_fr(self):
        resp = self.client.get("/set-language/en?next=/login", follow_redirects=True)
        body = resp.get_data(as_text=True)
        self.assertIn('dir="ltr"', body)
        self.assertIn("Welcome Back", body)
        resp = self.client.get("/set-language/fr?next=/login", follow_redirects=True)
        body = resp.get_data(as_text=True)
        self.assertIn('lang="fr"', body)
        self.assertIn("Bon retour", body)

    # --- API والأخطاء ---
    def test_api_health_and_data_requires_token(self):
        resp = self.client.get("/api/v1/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "ok")
        self.assertEqual(self.client.get("/api/v1/data").status_code, 401)

    def test_404_page(self):
        resp = self.client.get("/صفحة-غير-موجودة")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("الصفحة غير موجودة", resp.get_data(as_text=True))

    # --- الأعضاء: إنشاء، حضور، تجديد، بحث، حذف ---
    def test_members_flow(self):
        self.login(self.client, "demo", "123456")
        token = self.csrf(self.client, "/members/new")
        resp = self.client.post("/members/save", data={
            "full_name": "يوسف بلقاسم", "email": "youssef@test.local",
            "phone": "0669988776", "gender": "male", "birth_date": "1999-06-15",
            "subscription_start": "2026-12-20", "paid_until": "2027-01-19",
            "notes": "هدف تضخيم", "csrf_token": token,
        }, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        rows = self.db("SELECT id, paid_until FROM members WHERE full_name='يوسف بلقاسم'")
        self.assertEqual(len(rows), 1)
        member_id, paid_until = rows[0]
        self.assertEqual(paid_until, "2027-01-19")

        # تسجيل حضور ثم عرضه في الملف الشخصي
        token = self.csrf(self.client, "/finances/new")
        self.client.post(f"/members/{member_id}/checkin",
                         data={"csrf_token": token}, follow_redirects=True)
        self.assertEqual(self.db(
            "SELECT COUNT(*) FROM member_visits WHERE member_id=?", (member_id,))[0][0], 1)
        profile = self.client.get(f"/members/{member_id}").get_data(as_text=True)
        self.assertIn("الأسبوع", profile)
        self.assertIn("يوسف بلقاسم", profile)

        # التجديد يضيف 30 يوماً على تاريخ الانتهاء الساري
        token = self.csrf(self.client, "/finances/new")
        self.client.post(f"/members/{member_id}/renew",
                         data={"csrf_token": token}, follow_redirects=True)
        self.assertEqual(self.db(
            "SELECT paid_until FROM members WHERE id=?", (member_id,))[0][0], "2027-02-18")

        # البحث بالهاتف، ثم الحذف
        listing = self.client.get("/members?q=0669988776").get_data(as_text=True)
        self.assertIn("يوسف بلقاسم", listing)
        token = self.csrf(self.client, "/finances/new")
        self.client.post(f"/members/{member_id}/delete",
                         data={"csrf_token": token}, follow_redirects=True)
        self.assertEqual(self.db(
            "SELECT COUNT(*) FROM members WHERE id=?", (member_id,))[0][0], 0)

    # --- الملاحظات: تصنيف ثابت + عرض ماركداون + فلترة ---
    def test_note_markdown_and_category(self):
        self.login(self.client, "demo", "123456")
        token = self.csrf(self.client, "/notes/new")
        self.client.post("/notes/save", data={
            "title": "بروتين اليوم", "content": "اشتريت **واي بروتين** اليوم",
            "category": "supplements", "csrf_token": token,
        }, follow_redirects=True)
        self.assertEqual(self.db(
            "SELECT category FROM notes WHERE title='بروتين اليوم'")[0][0], "supplements")
        body = self.client.get("/notes").get_data(as_text=True)
        self.assertIn("<strong>واي بروتين</strong>", body)          # ماركداون معروض
        self.assertIn("متجر المكملات والبروتين", body)               # شارة التصنيف مترجمة
        filtered = self.client.get("/notes?category=gym").get_data(as_text=True)
        self.assertNotIn("بروتين اليوم", filtered)                   # الفلتر يعمل

    # --- المالية: صافي الشهر مخفي ثم يظهر عند اختيار شهر ---
    def test_finances_month_panel(self):
        self.login(self.client, "demo", "123456")
        token = self.csrf(self.client, "/finances/new")
        self.client.post("/finances/save", data={
            "type": "income", "title": "اشتراكات نوفمبر", "amount": "15000",
            "category": "اشتراكات", "date": "2026-11-15", "note": "",
            "csrf_token": token,
        }, follow_redirects=True)
        plain = self.client.get("/finances").get_data(as_text=True)
        self.assertNotIn("صافي شهر 2026-11", plain)                  # مخفي افتراضياً
        shown = self.client.get("/finances?month=2026-11").get_data(as_text=True)
        self.assertIn("صافي شهر 2026-11", shown)
        self.assertIn("15000", shown)

    # --- تحميل نسخة SQL والمخططات الجاهزة ---
    def test_sql_dump_and_schema_downloads(self):
        self.login(self.client, "demo", "123456")
        dump = self.client.get("/sync/sql-dump").get_data(as_text=True)
        self.assertIn("CREATE TABLE members (", dump)
        self.assertIn("INSERT INTO members", dump)
        self.assertNotIn("$scrypt$", dump)                            # لا تسريب لكلمات المرور
        sql_schema = self.client.get("/sync/schema/schema.sql").get_data(as_text=True)
        self.assertIn("CREATE TABLE IF NOT EXISTS member_visits", sql_schema)
        mongo = self.client.get("/sync/schema/schema.mongodb.js").get_data(as_text=True)
        self.assertIn('db.createCollection("members"', mongo)
        self.assertEqual(self.client.get("/sync/schema/evil.txt").status_code, 404)

    # --- الشاشة الثانية: رفع صور/فيديو، ترتيب، تفعيل، حذف ---
    def test_display_second_screen_flow(self):
        import io as _io
        self.login(self.client, "demo", "123456")
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
        mp4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 128

        def upload(name, data, mime):
            token = self.csrf(self.client, "/")
            return self.client.post("/display/upload", data={
                "csrf_token": token,
                "file": (_io.BytesIO(data), name, mime),
            }, content_type="multipart/form-data", follow_redirects=True)

        try:
            upload("تمرين1.png", png, "image/png")
            payload = self.client.get("/display/data").get_json()
            self.assertEqual(payload["mode"], "images")
            self.assertEqual(payload["seconds"], 10)
            self.assertEqual(len(payload["images"]), 1)
            self.assertTrue(payload["images"][0]["url"].endswith(".png"))
            first_image_id = payload["images"][0]["id"]

            upload("صورة2.png", png, "image/png")
            payload = self.client.get("/display/data").get_json()
            self.assertEqual(len(payload["images"]), 2)
            second_image_id = payload["images"][1]["id"]

            # تقديم الصورة الثانية في الترتيب
            token = self.csrf(self.client, "/")
            self.client.post(f"/display/media/{second_image_id}/move",
                             data={"direction": "up", "csrf_token": token},
                             follow_redirects=True)
            payload = self.client.get("/display/data").get_json()
            self.assertEqual(payload["images"][0]["id"], second_image_id)

            # رفع فيديو وتفعيله ووضع العرض = فيديو
            upload("تدريب.mp4", mp4, "video/mp4")
            payload = self.client.get("/display/data").get_json()
            self.assertIsNotNone(payload["video"])
            self.assertTrue(payload["video"]["url"].endswith(".mp4"))
            self.assertEqual(len(payload["videos"]), 1)  # قائمة تشغيل مرتبة للعرض المتسلسل
            token = self.csrf(self.client, "/")
            self.client.post(f"/display/video/{payload['video']['id']}/activate",
                             data={"csrf_token": token}, follow_redirects=True)
            payload = self.client.get("/display/data").get_json()
            self.assertEqual(payload["mode"], "video")

            # حذف الصورة الأولى (الآن الثانية في الترتيب)
            token = self.csrf(self.client, "/")
            self.client.post(f"/display/media/{first_image_id}/delete",
                             data={"csrf_token": token}, follow_redirects=True)
            payload = self.client.get("/display/data").get_json()
            self.assertEqual(len(payload["images"]), 1)
        finally:
            # تنظيف: حذف كل الوسائط المرفوعة في الاختبار (ملفات وقاعدة) من الخادم الحقيقي
            payload = self.client.get("/display/data").get_json()
            ids = [i["id"] for i in payload.get("images", [])]
            if payload.get("video"):
                ids.append(payload["video"]["id"])
            for mid in ids:
                token = self.csrf(self.client, "/")
                self.client.post(f"/display/media/{mid}/delete",
                                 data={"csrf_token": token}, follow_redirects=True)

    # --- قراءة الملاحظة كاملة + ملخص صفحة الخدمات ---
    def test_note_view_and_services_summary(self):
        self.login(self.client, "demo", "123456")
        token = self.csrf(self.client, "/notes/new")
        self.client.post("/notes/save", data={
            "title": "ملاحظة للقراءة الكاملة", "content": "هذا هو المحتوى **الكامل** هنا",
            "category": "gym", "csrf_token": token,
        }, follow_redirects=True)
        note_id = self.db(
            "SELECT id FROM notes WHERE title='ملاحظة للقراءة الكاملة'")[0][0]

        view = self.client.get(f"/notes/{note_id}").get_data(as_text=True)
        self.assertIn("هذا هو المحتوى", view)
        self.assertIn("<strong>الكامل</strong>", view)

        listing = self.client.get("/notes").get_data(as_text=True)
        self.assertIn("قراءة الملاحظة كاملة", listing)
        self.assertIn("note-clamp", listing)

        services = self.client.get("/services").get_data(as_text=True)
        self.assertIn("أحدث الملاحظات", services)
        self.assertIn("ملاحظة للقراءة الكاملة", services)
        self.assertIn("الأعضاء", services)

    # --- عرضا الملاحظات: الرئيسية للمالك فقط، والمشتركة للطرفين، والتثبيت للمالك فقط ---
    def test_shared_views_and_pin_owner_only(self):
        self.insert_user("userb", "0662222222")
        self.login(self.client, "demo", "123456")
        token = self.csrf(self.client, "/notes/new")
        self.client.post("/notes/save", data={
            "title": "ملاحظة العرضين", "content": "محتوى", "category": "gym",
            "csrf_token": token,
        }, follow_redirects=True)
        note_id = self.db("SELECT id FROM notes WHERE title='ملاحظة العرضين'")[0][0]
        token = self.csrf(self.client, "/notes")
        self.client.post(f"/notes/{note_id}/share", data={
            "phone": "0662222222", "permission": "write", "csrf_token": token,
        }, follow_redirects=True)

        # المالك (الشخص الأول): يراها في القائمتين
        self.assertIn("ملاحظة العرضين", self.client.get("/notes").get_data(as_text=True))
        self.assertIn("ملاحظة العرضين",
                      self.client.get("/notes?view=shared").get_data(as_text=True))

        # المستلِم (الشخص الثاني): في المشتركة فقط، لا في الرئيسية
        client_b = self.app.test_client()
        self.login(client_b, "userb", "secret123")
        self.assertNotIn("ملاحظة العرضين", client_b.get("/notes").get_data(as_text=True))
        self.assertIn("ملاحظة العرضين",
                      client_b.get("/notes?view=shared").get_data(as_text=True))

        # المستلِم لا تظهر له خانة التثبيت في صفحة التعديل
        edit_page = client_b.get(f"/notes/{note_id}/edit").get_data(as_text=True)
        self.assertNotIn('name="pinned"', edit_page)

        # حتى لو أرسل pinned=1 يدوياً: التعديل يمر لكن التثبيت يبقى كما قرر المالك (0)
        token_b = self.csrf(client_b, "/finances/new")
        client_b.post("/notes/save", data={
            "id": str(note_id), "title": "عدّلها المستلم", "content": "جديد",
            "category": "gym", "pinned": "1", "csrf_token": token_b,
        }, follow_redirects=True)
        row = self.db("SELECT title, pinned FROM notes WHERE id=?", (note_id,))[0]
        self.assertEqual(row[0], "عدّلها المستلم")
        self.assertEqual(row[1], 0)

        # المالك وحده يثبّت
        token = self.csrf(self.client, "/notes")
        self.client.post("/notes/save", data={
            "id": str(note_id), "title": "عدّلها المستلم", "content": "جديد",
            "category": "gym", "pinned": "1", "csrf_token": token,
        }, follow_redirects=True)
        self.assertEqual(self.db(
            "SELECT pinned FROM notes WHERE id=?", (note_id,))[0][0], 1)

    # --- رسائل التسجيل المحدّدة: إيميل/هاتف/اسم مستخدم مستعمل ---
    def test_register_specific_duplicate_messages(self):
        base = {"password": "secret123", "confirm_password": "secret123"}

        def attempt(**overrides):
            data = {"username": "newuser1", "email": "new1@test.local",
                    "phone": "0665554443", **base, **overrides}
            token = self.csrf(self.client, "/register")
            return self.client.post("/register",
                                    data={**data, "csrf_token": token}).get_data(as_text=True)

        # إيميل demo مستعمل مسبقاً
        body = attempt(email="demo@ironmemory.local")
        self.assertIn("البريد الإلكتروني مستخدم من قبل", body)
        self.assertNotIn("رقم الهاتف هذا مستخدم", body)

        # هاتف demo (بصيغة دولية +213 ستُطبَّع) مستعمل مسبقاً
        body = attempt(phone="+213550000000")
        self.assertIn("رقم الهاتف هذا مستخدم من قبل", body)

        # اسم مستخدم demo مستعمل مسبقاً
        body = attempt(username="demo")
        self.assertIn("اسم المستخدم هذا مستخدم من قبل", body)

        # رسالة عدم تطابق كلمة السر باقية كما هي
        body = attempt(confirm_password="different123")
        self.assertIn("كلمتا المرور غير متطابقتين", body)

        # لم يُنشأ أي مستخدم في المحاولات الفاشلة
        self.assertEqual(self.db(
            "SELECT COUNT(*) FROM users WHERE username='newuser1'")[0][0], 0)


if __name__ == "__main__":
    unittest.main()
