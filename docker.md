# تشغيل الذاكرة الحديدية على Docker Desktop

هذا الدليل يشرح تشغيل التطبيق محلياً على جهازك باستعمال
**Docker Desktop**، دون الحاجة إلى تثبيت Python على جهازك.

> **ملاحظة مهمة عن نسخة الكود:** الخطوات هنا تفترض كوداً يقرأ
> متغير البيئة `PORT` (كما في `app.py` الحالي) ويقبل متغير
> `IRON_MEMORY_DB` لمسار قاعدة البيانات. فرع النشر الحالي
> (`iron-memory-deploy`) أقدم ومنفذه ثابت 5000 في `app.py` —
> و`Dockerfile` المقترح أدناه يستعمل `gunicorn` مع
> `${PORT:-5000}` فيعمل في الحالتين، لكن الأفضل دمج أحدث كود
> (فرع `main` أو `arena-iron-memory`) في فرع النشر قبل النشر
> الفعلي على أي منصة.

---

## 1) المتطلبات

- **Docker Desktop** مثبت ويعمل على جهازك
  (افتحه وتأكد أن حالته **Running** — ستجد أيقونته في شريط
  المهام/الأعلى).
- نسخة من المشروع على جهازك:

```
git clone -b iron-memory-deploy https://github.com/karamohamedramzy-pro/Iron-Memory.git
cd Iron-Memory
```

## 2) إنشاء ملف Dockerfile

إن لم يوجد ملف `Dockerfile` في جذر المشروع، أنشئه بهذا المحتوى:

```dockerfile
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY . .

EXPOSE 5000

CMD ["sh", "-c", "gunicorn app:app --bind 0.0.0.0:${PORT:-5000} --workers 2 --timeout 120"]
```

وأضف أيضاً ملف `.dockerignore` لتسريع البناء وعدم نسخ ملفات
لا حاجة لها داخل الصورة:

```
.git
venv
__pycache__
*.pyc
data.db
*.log
```

## 3) بناء الصورة

من مجلد المشروع في الطرفية (PowerShell على Windows أو
Terminal على Mac/Linux):

```
docker build -t iron-memory .
```

## 4) إنشاء مجلدات البيانات على جهازك

التطبيق يحفظ بياناته في ملف قاعدة بيانات، وصور وفيديوهات
الشاشة الثانية في مجلد `static/uploads`. إن شغّلت الحاوية
دون ربط هذه الأماكن بجهازك ستضيع البيانات عند حذف الحاوية،
لذا جهّز مجلدين:

```
mkdir data uploads
```

## 5) تشغيل الحاوية

### على Windows (PowerShell)

```powershell
docker volume create iron_memory_data

docker run -d --name iron-memory --restart unless-stopped `
  -p 5000:5000 `
  -e SECRET_KEY="غيّر-هذه-القيمة-إلى-سر-طويل-عشوائي" `
  -e IRON_MEMORY_DB=/data/data.db `
  -v iron_memory_data:/data `
  -v "%CD%\uploads:/app/static/uploads" `
  iron-memory
```

### على Mac / Linux

```bash
docker volume create iron_memory_data

docker run -d --name iron-memory --restart unless-stopped \
  -p 5000:5000 \
  -e SECRET_KEY="غيّر-هذه-القيمة-إلى-سر-طويل-عشوائي" \
  -e IRON_MEMORY_DB=/data/data.db \
  -v iron_memory_data:/data \
  -v "$PWD/uploads:/app/static/uploads" \
  iron-memory
```

- قاعدة البيانات تُحفظ داخل **volume** باسم `iron_memory_data`
  يبقى حتى بعد حذف الحاوية وإعادة إنشائها.
- الصور والفيديوهات المرفوعة تُحفظ في مجلد `uploads` على جهازك.

## 6) فتح التطبيق

افتح المتصفح على:

```
http://localhost:5000
```

وسجّل الدخول بالحساب التجريبي: `demo` / `123456`
(ويمكنك إنشاء حسابك الخاص من صفحة إنشاء الحساب).

## 7) أوامر الإدارة اليومية

```
docker ps                          # الحاويات العاملة
docker logs -f iron-memory         # متابعة سجلات التطبيق
docker restart iron-memory         # إعادة تشغيل
docker stop iron-memory            # إيقاف
docker start iron-memory           # تشغيل بعد الإيقاف
docker rm iron-memory              # حذف الحاوية (البيانات تبقى في الـ volume)
```

## 8) تحديث التطبيق

عند وصول كود جديد:

```
git pull
docker build -t iron-memory .
docker stop iron-memory
docker rm iron-memory
# ثم أعد أمر التشغيل من الخطوة 5 كما هو
```

بياناتك لا تُمسّ لأنها في الـ volume ومجلد `uploads`.

## 9) نسخة احتياطية من البيانات

```
# إيقاف مؤقت قصير ثم نسخ ملف القاعدة من الـ volume
docker stop iron-memory
docker run --rm -v iron_memory_data:/data -v "%CD%:/backup" alpine cp /data/data.db /backup/data-backup.db
docker start iron-memory
```

(على Mac/Linux استبدل `%CD%` بـ `$PWD`.) ويمكنك أيضاً تحميل
نسخة SQL من بياناتك في أي وقت من صفحة «المزامنة الخارجية»
داخل التطبيق نفسه.

## 10) متغيرات بيئة مهمة

| المتغير | معناه | القيمة المقترحة |
|---|---|---|
| `PORT` | منفذ استماع التطبيق داخل الحاوية | اتركه افتراضياً (يُستعمل منفذ العرض `-p`) |
| `SECRET_KEY` | سر توقيع الجلسات — **غيّره دائماً** | نص طويل عشوائي |
| `IRON_MEMORY_DB` | مسار ملف قاعدة البيانات | `/data/data.db` |
| `IRON_MEMORY_MAX_UPLOAD_MB` | أقصى حجم لرفع الصور/الفيديوهات (MB) | `64` (افتراضي) |
| `SESSION_COOKIE_SECURE` | كوكي آمن لا يُرسل إلا عبر HTTPS | لا تحتاجه محلياً؛ فعّله عند النشر على الإنترنت |

## 11) استكشاف الأخطاء

- **التطبيق لا يفتح:** تأكد أن Docker Desktop يعمل، ثم
  `docker ps` هل الحاوية **Up**؟ واقرأ `docker logs iron-memory`.
- **المنفذ 5000 مشغول:** غيّر جهة جهازك فقط في `-p` مثلاً
  `-p 5001:5000` وافتح `http://localhost:5001`.
- **تغيّرت البيانات بعد إعادة بناء:** تأكد أنك تستعمل نفس
  الـ volume (`iron_memory_data`) ومجلد `uploads` في كل مرة.
