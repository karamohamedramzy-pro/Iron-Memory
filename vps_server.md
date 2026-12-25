# رفع الذاكرة الحديدية على خادم VPS يدوياً

هذا الدليل يشرح نشر التطبيق على **خادم VPS** خاص بك
(Ubuntu) باستعمال Docker وDocker Compose، مع خيار إضافة
نطاق وHTTPS عبر Nginx.

> **ملاحظة نسخة الكود:** الخطوات تفترض كوداً يقرأ `PORT`
> و`IRON_MEMORY_DB` من البيئة (كما في `app.py` الحالي).
> فرع النشر الحالي أقدم ومنفذه ثابت 5000 — و`Dockerfile`
> المقترح هنا يستعمل `gunicorn ... ${PORT:-5000}` فيعمل في
> الحالتين، لكن الأفضل دمج أحدث كود (`main` أو
> `arena-iron-memory`) في فرع النشر قبل النشر الفعلي.

---

## 1) المتطلبات

- خادم **VPS** بنظام Ubuntu ‏22.04 أو أحدث (ذاكرة 1GB
  كحد أدنى، 2GB موصى).
- اتصال SSH بمستخدم له صلاحيات `sudo`.
- (اختياري) نطاق يشير `A Record` إلى IP الخادم لتشغيل
  HTTPS لاحقاً.

## 2) تحديث الخادم وتثبيت Docker

```bash
sudo apt update && sudo apt upgrade -y

sudo apt install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
| sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

sudo usermod -aG docker $USER
```

سجّل خروجك من SSH ثم ادخل من جديد (لتلتقط مجموعة docker)،
ثم تحقق:

```bash
docker --version
docker compose version
```

## 3) جلب المشروع وإعداد ملفات التشغيل

```bash
git clone -b iron-memory-deploy https://github.com/karamohamedramzy-pro/Iron-Memory.git
cd Iron-Memory
```

أنشئ ملف `Dockerfile` إن لم يوجد (نفس محتوى دليل
`docker.md`):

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

وأنشئ مجلدي البيانات والصورة/الفيديوهات:

```bash
mkdir -p data uploads
```

## 4) التشغيل بـ Docker Compose (موصى)

أنشئ ملف `docker-compose.yml`:

```yaml
services:
  iron-memory:
    build: .
    container_name: iron-memory
    restart: unless-stopped
    ports:
      - "127.0.0.1:5000:5000"   # خلف Nginx؛ احذف 127.0.0.1 إن أردت فتحه مباشرة
    environment:
      SECRET_KEY: "غيّر-هذه-القيمة-إلى-سر-طويل-عشوائي"
      IRON_MEMORY_DB: /data/data.db
      IRON_MEMORY_MAX_UPLOAD_MB: "64"
      # SESSION_COOKIE_SECURE: "true"   # فعّله بعد تفعيل HTTPS في الخطوة 6
    volumes:
      - ./data:/data
      - ./uploads:/app/static/uploads
```

ثم ابنِ وشغّل:

```bash
docker compose up -d --build
docker compose logs -f
```

افتح `http://SERVER_IP:5000` إن فتحت المنفذ مباشرة، وسجّل
الدخول بـ `demo` / `123456` للتجربة.

> **بدون Compose** يمكنك استعمال `docker build/run` كما في
> دليل `docker.md` مع إضافة `--restart unless-stopped` ونفس
> المتغيرات والمجلدات.

## 5) جدار الحماية (UFW)

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80
sudo ufw allow 443
sudo ufw enable
```

لا تفتح المنفذ 5000 للعامة إن كنت ستستعمل Nginx (الخطوة
التالية) لأنه مربوط أصلاً بـ `127.0.0.1` فقط.

## 6) (اختياري) نطاق + HTTPS عبر Nginx وCertbot

```bash
sudo apt install -y nginx certbot python3-certbot-nginx
```

أضف ملف موقع في `/etc/nginx/sites-available/iron-memory`:

```nginx
server {
    listen 80;
    server_name app.example.com;   # ضع نطاقك هنا

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 64m;   # لرفع الصور/الفيديوهات
    }
}
```

فعّل الموقع ثم اطلب الشهادة:

```bash
sudo ln -s /etc/nginx/sites-available/iron-memory /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl restart nginx
sudo certbot --nginx -d app.example.com
```

بعد نجاح HTTPS أضف `SESSION_COOKIE_SECURE: "true"` إلى
بيئة Compose وأعد التشغيل: `docker compose up -d`.

## 7) التحديث لاحقاً

```bash
cd Iron-Memory
git pull
docker compose up -d --build
```

## 8) النسخ الاحتياطي

- قاعدة البيانات في مجلد `data/` على الخادم:

```bash
docker compose stop
cp data/data.db "data-backup-$(date +%F).db"
docker compose start
```

- أو من داخل التطبيق: صفحة «المزامنة الخارجية» تصدّر نسخة
  SQL من بياناتك في أي وقت دون إيقاف الخدمة.

## 9) أوامر مفيدة

```bash
docker compose ps                 # حالة الحاوية
docker compose logs -f            # السجلات
docker compose restart            # إعادة تشغيل
docker compose down               # إيقاف وحذف الحاوية (البيانات تبقى في data/)
```
