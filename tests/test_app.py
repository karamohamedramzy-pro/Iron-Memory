# -*- coding: utf-8 -*-
"""اختبارات تلقائية للذاكرة الحديدية — تشغيل: python -m unittest discover -s tests -v
تعتمد قاعدة بيانات SQLite مؤقتة معزولة لكل اختبار (لا تمس data.db الحقيقية)."""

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
        self.assertIn("ملاحظة مشتركة", client_b.get("/notes").get_data(as_text=True))
        token_b = self.csrf(client_b, "/notes")
        client_b.post("/notes/save", data={
            "id": str(note_id), "title": "مخترقة", "content": "x",
            "category": "عام", "csrf_token": token_b,
        }, follow_redirects=True)
        self.assertEqual(self.db("SELECT title FROM notes WHERE id=?", (note_id,))[0][0],
                         "ملاحظة مشتركة")
        token_b = self.csrf(client_b, "/notes")
        client_b.post(f"/notes/{note_id}/delete", data={"csrf_token": token_b},
                      follow_redirects=True)
        self.assertEqual(self.db("SELECT COUNT(*) FROM notes WHERE id=?", (note_id,))[0][0], 1)

        # الترقية إلى قراءة وكتابة تسمح بالتعديل (لا بالحذف)
        token = self.csrf(self.client, "/notes")
        self.client.post(f"/notes/{note_id}/share", data={
            "phone": "0662222222", "permission": "write", "csrf_token": token,
        }, follow_redirects=True)
        token_b = self.csrf(client_b, "/notes")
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


if __name__ == "__main__":
    unittest.main()
