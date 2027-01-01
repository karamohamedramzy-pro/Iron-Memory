# الذاكرة الحديدية — الربط بقاعدة Supabase والمصادقة (فرع deploy)

هذا الفرع (`deploy`) هو نسخة فرع `main` العامة + ملفات Docker، ومُهيَّأ
للانتقال إلى **الجزء الثاني** من المشروع: قاعدة بيانات حقيقية على
**Supabase (PostgreSQL)** ونشر على **Render**. يبقى التطبيق يعمل محلياً
بـ SQLite كما هو عند غياب رابط القاعدة، ويتحول تلقائياً إلى PostgreSQL
عند ضبط `IRON_MEMORY_DATABASE_URL`.

---

## 1) إنشاء مشروع Supabase وتشغيل المخطط

1. ادخل [supabase.com](https://supabase.com) وسجّل بحساب GitHub أو Google.
2. **New project**: اختر الاسم والمنطقة (EU West مثلاً) وكلمة سر قاعدة
   البيانات — **احفظ كلمة السر في مكان آمن**، ستحتاجها في رابط الاتصال.
3. من القائمة اليسرى افتح **SQL Editor ← New query**، ثم افتح ملف
   **`schema.supabase.sql`** من هذا المستودع، انسخ محتواه كاملاً والصقه،
   واضغط **Run**.
4. تحقق من **Table Editor**: يجب أن تظهر 9 جداول (users وnotes ومهامّها
   وnote_shares وtransactions وevents وdisplay_media وdisplay_settings
   وtasks وsync_settings).
   - **لا يوجد أي مستخدم في القاعدة** — لا حساب demo ولا غيره. حسابات
     الزوار تُنشأ من صفحة **إنشاء حساب** في التطبيق نفسه، والحساب التجريبي
     (`demo`) وهمي داخل التطبيق للاطلاع فقط (انظر القسم 5).

## 2) الحصول على مفاتيح API ورابط الاتصال

كلها من داخل مشروع Supabase نفسه:

| العنصر | من أين | الاستعمال |
|---|---|---|
| **Project URL** | Settings ← API ← Project URL | `SUPABASE_URL` |
| **anon public key** | Settings ← API ← Project API keys | `SUPABASE_ANON_KEY` |
| **service_role key** | Settings ← API ← Project API keys | `SUPABASE_SERVICE_ROLE_KEY` (سرّي جداً) |
| **رابط الاتصال بالبوستغريس** | Settings ← Database ← Connection string (وضع **Pooling**، المنفذ 6543) | `IRON_MEMORY_DATABASE_URL` |

- **رابط الاتصال هو الأساسي الآن**: التطبيق يتصل مباشرة به من الخادم
  (عبر محوّل ترجمة SQL في `database.py` يحوّل `?` إلى صيغة PostgreSQL
  ويعالج `INSERT OR IGNORE` و`lastrowid` تلقائياً).
- مفاتيح `SUPABASE_URL/ANON/SERVICE_ROLE` محفوظة كإعدادات مستقبلاً لمرحلة
  نقل المصادقة كاملة إلى Supabase Auth؛ التطبيق الحالي لا يحتاجها للعمل.
- ⚠️ **service_role key = صلاحية كاملة على كل البيانات**: لا تضعه في
  الكود ولا في المتصفح أبداً، ولا تشاركه مع أحد.

## 3) إضافتها إلى الإعدادات دون أن تُنشر مع الكود

القاعدة الذهبية: **القيم السرية تعيش في متغيرات البيئة فقط، والكود
المنشور في GitHub لا يحتوي أي سر**. ثلاث طرق:

- **محلياً**: انسخ `.env.example` إلى ملف اسمه `.env` في جذر المشروع
  واملأ قيمك الحقيقية. ملف `.env` مستثنى أصلاً في `.gitignore` و`.dockerignore`
  فلا يمكن نشره سهواً، والتطبيق يقرأه تلقائياً عند البدء (`config.py`).
- **على Render**: من لوحة الخدمة ← **Environment** أضف المتغيرات بنفس
  الأسماء (القسم 7 يلخّصها). ملف `render.yaml` في المستودع يعرّفها كلها
  بقيم فارغة (`sync: false`) فلا يطلب منك إلا تعبئتها في اللوحة.
- **تحذير**: إن تسرب أي مفتاح يوماً (نُشر سهواً)، بدّل كلمة سر القاعدة
  من Supabase ← Settings ← Database فوراً ثم حدّث المتغير.

قائمة المتغيرات التي يقرأها `config.py`:

```text
SECRET_KEY                      مفتاح جلسات عشوائي طويل (ألزامي إنتاجياً)
IRON_MEMORY_DATABASE_URL        رابط Supabase/PostgreSQL (بدونه: SQLite محلي)
SUPABASE_URL / SUPABASE_ANON_KEY / SUPABASE_SERVICE_ROLE_KEY   (مرحلة Auth لاحقاً)
GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET  (اختياري، لتفعيل زر Google)
IRON_MEMORY_DEMO_MODE           true/false (افتراضي true)
IRON_MEMORY_DEMO_PASSWORD       كلمة سر حساب التجربة الوهمي (افتراضي 123456)
SESSION_COOKIE_SECURE           true على الاستضافة ذات HTTPS
```

## 4) كيف تُدار المصادقة (Authentication) حالياً؟

التطبيق يدير حساباته بنفسه داخل جدول `users` في قاعدة البيانات التي
يتصل بها (SQLite محلياً أو Supabase على الاستضافة):

- كلمات السر مشفّرة بـ **bcrypt** (Werkzeug) — لا نص صريح أبداً.
- تسجيل الدخول بالاسم أو البريد أو الهاتف؛ التسجيل يتحقق من تفرد كل حقل
  برسالة واضحة (الاسم/البريد/الهاتف) وكلمة سر ≥ 8 أحرف.
- الجلسة: كوكي HttpOnly صالح 7 أيام ويُجدَّد عند النشاط، يُدمَّر كلياً
  عند تسجيل الخروج، مع حماية CSRF على كل كتابة.
- إدارة المستخدمين: من Supabase ← **Table Editor ← users** (حذف صف
  مستخدم يحذف كل بياناته تلقائياً بفضل `ON DELETE CASCADE`).
- **المرحلة التالية المقترحة** (غير منفذة بعد): نقل الهوية إلى
  **Supabase Auth** (تفعيل Email/Google من لوحته) والتحقق من JWT في
  التطبيق بدل كلمات السر المحلية، مع بقاء جدول `users` المحلي مرجعاً
  لبيانات التطبيق مربوطاً بمعرّف مستخدم Supabase.

## 5) الحساب التجريبي demo — وهمي للاطلاع فقط

- `demo / 123456` **لا وجود له في أي قاعدة بيانات**: عند الدخول به تُنشأ
  جلسة محلية بمعرّف وهمي (-1) لا يُكتب به أي صف أبداً.
- الزائر يتصفح كل الصفحات (الرئيسية والخدمات والملاحظات والمالية
  والمواعيد والشاشة الثانية) ويرى شكل التطبيق وحجمه الحقيقي.
- **أي محاولة إضافة أو كتابة** (حفظ ملاحظة، إضافة مهمة، حذف، رفع ملفات،
  مزامنة...) تُحوَّل تلقائياً إلى **صفحة إنشاء الحساب** مع رسالة:
  «وضع التجربة للاطلاع فقط: أنشئ حسابك أولاً لإضافة بياناتك وحفظها».
- الإيقاف: `IRON_MEMORY_DEMO_MODE=false`، وكلمة السر قابلة للتغيير عبر
  `IRON_MEMORY_DEMO_PASSWORD`.
- ملاحظة: نسخة SQLite المحلية القديمة ما زالت تبذر مستخدم demo حقيقياً
  محلياً للتجربة السريعة على جهازك؛ على Supabase/PostgreSQL لا يُبذر شيء.

## 6) تسجيل الدخول عبر Google

مفعَّل في هذا الفرع مباشرة من التطبيق (OAuth2) عند ضبط القيمتين:

1. من [console.cloud.google.com](https://console.cloud.google.com)
   ← **APIs & Services ← Credentials ← Create Credentials ← OAuth client ID**
   (نوع Web application).
2. في **Authorized redirect URIs** أضف:
   `http://localhost:5000/auth/google/callback` للتجربة المحلية، و
   `https://<نطاق-تطبيقك>/auth/google/callback` للإنتاج.
3. انسخ **Client ID** و**Client Secret** إلى متغيري `GOOGLE_CLIENT_ID`
   و`GOOGLE_CLIENT_SECRET` (في `.env` محلياً أو بيئة Render).
4. إعادة تشغيل التطبيق: يظهر زر **«المتابعة عبر Google»** في صفحتي
   الدخول والتسجيل. أول دخول ينشئ حساباً تلقائياً من بريد Google
   (دون كلمة سر، ودون رقم هاتف) ويربطه بـ `google_sub`.

بديل مستقبلي: تفعيل Google أصلاً داخل Supabase ← Authentication ←
Providers ← Google بنفس القيمتين و`https://<project-ref>.supabase.co/auth/v1/callback`
كـ Redirect URI — يلزم عند الانتقال الكامل لـ Supabase Auth (القسم 4).

## 7) الرفع على Render — خطوات موجزة

1. في [render.com](https://render.com): **New ← Web Service** من مستودع
   GitHub، اختر branch **`deploy`**، البيئة **Docker** (يُستعمل
   `Dockerfile` المدرج: gunicorn على `$PORT`) أو Python مع أمر البدء من
   `render.yaml`.
2. **Environment**: أضف `SECRET_KEY` (أو دعه يُولَّد)،
   `IRON_MEMORY_DATABASE_URL` (رابط Supabase من القسم 2)،
   `SESSION_COOKIE_SECURE=true`، و`GOOGLE_CLIENT_ID/SECRET` إن أردت Google.
3. **Deploy** ثم افتح الرابط: أنشئ حسابك الحقيقي من صفحة التسجيل وجرّب
   إضافة ملاحظة ومهمة — يجب أن تظهر في Supabase ← Table Editor.
4. ⚠️ **تنبيه التخزين**: ملفات الشاشة الثانية المرفوعة
   (`static/uploads`) على Render تُفقد عند إعادة النشر (قرص مؤقت). تحويلها
   إلى **Supabase Storage** من خارطة الطريق التالية قبل الاعتماد الكلي.

## 8) خارطة الطريق المتبقية للجزء الثاني

- نقل المصادقة كاملة إلى Supabase Auth (JWT) وإلغاء كلمات سر التطبيق.
- تخزين وسائط الشاشة الثانية على Supabase Storage بدل قرص الخادم.
- فعيل RLS policies إن فُتح مفتاح anon للمتصفح يوماً (حالياً الاتصال
  مباشر من الخادم فقط، فلا حاجة له بعد).
