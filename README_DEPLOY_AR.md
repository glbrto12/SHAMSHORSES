# SHAMS HORSES — دليل نشر الموقع على GitHub + Render

## هذا الملف جاهز للنشر، لكنه ليس منشورًا تلقائيًا

المشروع الحالي مبني على **Python (مكتبة HTTP القياسية) + SQLite**، وليس Flask أو Next.js. لذلك الخيار المباشر للنشر هو **Render Web Service** مع **Persistent Disk** للبيانات والصور والفيديوهات. لا تحتاج إلى PostgreSQL في هذه النسخة.

> **تكلفة مهمة:** إعداد `render.yaml` يُنشئ خدمة **Starter مدفوعة** مع قرص تخزين دائم 2GB. لا توافق على أي تكلفة قبل مراجعتها داخل Render. Render Free غير مناسب لحجوزات حقيقية أو رفع صور وفيديوهات محلية لأن البيانات ستختفي بعد إعادة تشغيل الخدمة أو إعادة النشر.

## 1) تحديث نسخة الكمبيوتر بدون فقد ملفاتك

1. اعمل نسخة احتياطية أولًا من المجلد `D:\WPS_SHAMSHORSES\Shams_Horses_Fullstack` كاملًا.
2. فك ملفات هذه الحزمة وانسخ ملفات الكود الجديدة إلى نفس مجلد المشروع. انسخ `server.py`, `site_render.py`, `assets`, `render.yaml`, `.gitignore`, `README_DEPLOY_AR.md`, `DEPLOY_TO_GITHUB.ps1`.
3. **لا تستبدل** محتوى مجلدي `data` و `uploads` الموجودين على الكمبيوتر، لأن فيهما قاعدة بيانات الحجوزات والصور والريلز.
4. لو عندك تعديلات خاصة في الكود بعد النسخة الرابعة، راجع الفرق قبل الاستبدال.

## 2) رفع الكود إلى GitHub

المستودع المستهدف: `https://github.com/glbrto12/SHAMSHORSES.git`

افتح PowerShell في مجلد المشروع المحلي:

```powershell
cd D:\WPS_SHAMSHORSES\Shams_Horses_Fullstack
powershell -ExecutionPolicy Bypass -File .\DEPLOY_TO_GITHUB.ps1
```

السكريبت يجهز Git ويضيف ملفات المشروع فقط ويعمل commit وpush لفرع `main`. قد يطلب GitHub تسجيل الدخول. لو رفض GitHub الدفع لأن المستودع يحتوي على commits بالفعل، **لا تستخدم force push**؛ اعمل clone للمستودع وانسخ ملفات المشروع إلى النسخة المستنسخة ثم commit/push.

**تنبيه الخصوصية:** لا ترفع `data/shams.sqlite` ولا صور أو فيديوهات العملاء ولا `.env` إلى GitHub، حتى لو المستودع private؛ ملف `.gitignore` يمنع إضافتها افتراضيًا. افحص `git status` قبل النشر.

## 3) نشر نسخة شغالة على Render

### الطريقة الموصى بها: Blueprint

1. افتح https://dashboard.render.com/ وسجل الدخول.
2. اختر **New > Blueprint**، واربط GitHub واختر `glbrto12/SHAMSHORSES`.
3. Render يقرأ ملف `render.yaml` الموجود في جذر المشروع ويعرض لك خدمة `shams-horses`.
4. راجع **Starter plan** + **Disk 2GB** وتكلفتهما قبل الموافقة؛ هذه خدمة مدفوعة، لا تتابع لو لا تريد الدفع.
5. في متغير `SHAMS_SETUP_TOKEN` اكتب **سرًّا طويلًا من 16 حرفًا على الأقل**، واحفظه عندك خارج GitHub. لإنشاء سر عشوائي في PowerShell:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

6. أنشئ الخدمة ثم افتح الـ URL الذي يظهر في Render؛ غالبًا على شكل `https://shams-horses.onrender.com`، **لكن الاسم الفعلي يحدده Render**.
7. افتح `<رابطك>/setup` وأدخل **نفس SHAMS_SETUP_TOKEN** ثم أنشئ اسم المسؤول وكلمة مرور قوية (12 حرفًا فأكثر).
8. بعدها ادخل لوحة التحكم من `<رابطك>/admin`.

### بديل: إنشاء Web Service يدويًا بدل Blueprint

| الحقل | القيمة |
|---|---|
| Repository | `glbrto12/SHAMSHORSES` |
| Root Directory | فارغ، لأن `server.py` في جذر المشروع |
| Runtime | `Python 3` |
| Build Command | `python -m compileall -q server.py site_render.py` |
| Start Command | `python server.py` |
| Health Check | `/healthz` |
| Instance | Paid Starter (وليس Free للبيانات المهمة) |
| Persistent disk mount | `/var/data`, size 2GB على الأقل |

متغيرات Environment المطلوبة:

```text
SHAMS_HOST=0.0.0.0
SHAMS_STORAGE_DIR=/var/data
SHAMS_SECURE_COOKIES=1
SHAMS_SETUP_TOKEN=<secret-chosen-by-you>
```

متغير `PORT` يتم توفيره بواسطة Render عادة ولا تحتاج إلى ضبطه يدويًا. يمنع كود الموقع إنشاء مدير أول عند النشر العام بدون `SHAMS_SETUP_TOKEN` صالح.

## 4) ربط دومين خاص

Render يعطيك عنوان `onrender.com` شغالًا دون شراء دومين مخصص. لو تريد اسمًا خاصًا، اشتر دومين مثل `example.com` (مجرد مثال، لا يعني أنه متاح للبيع) من أي شركة تسجيل دومينات.

في Render: افتح خدمتك > Settings > Custom Domains > Add Custom Domain > اكتب اسم الدومين، ثم انسخ سجلات DNS **التي يحددها Render** إلى إعدادات الدومين في شركة تسجيله واضغط Verify. Render يوفر شهادة HTTPS تلقائيًا. **لا تخترع عناوين IP أو سجلات DNS مسبقًا**.

## 5) الداتا الحالية على جهازك: مهم جدًا

هذا الملف لا يحتوي حجوزاتك أو صورك الحقيقية الموجودة على الكمبيوتر؛ تطبيقك المحلي يحتفظ بها في `data/shams.sqlite` و`uploads/`. قاعدة Render الجديدة تبدأ فارغة، إلا إذا نقلت بياناتك الحالية إليها.

لنقل بيانات حقيقية بأمان إلى Render، استخدم طريقة نقل الملفات عبر SSH/SCP إلى **خدمة Render المدفوعة** بعد التهيئة (Render يقدم shell/SSH للخطط المدفوعة). قبل النقل، أغلق الموقع أو نفّذ نسخة SQLite احتياطية متسقة؛ نسخ ملف SQLite أثناء الكتابة قد يعطي نسخة غير صحيحة. بعدها انقل ملف النسخة الاحتياطية إلى `/var/data/shams.sqlite`، وانقل محتويات `uploads/` إلى `/var/data/uploads/`، ثم أعد تشغيل الخدمة. الطريقة الأخرى: أعد إدخال المحتوى من لوحة الإدارة بعد النشر.

لا ترفع بيانات العملاء إلى GitHub بهدف ترحيلها، ولا ترسل كلمات مرورك أو توكن GitHub إلى أي شخص.

## 6) إدارة الموقع بعد النشر

كل تحديث للكود ترفعه إلى الفرع `main` يعيد نشره Render تلقائيًا افتراضيًا. قاعدة البيانات والصور والريلز في `/var/data` تبقى بعد إعادة النشر لأنها على Persistent Disk. تقدر تغير الرحلات، الأسعار، الريلز، رسائل واتساب والحجوزات من `https://<اسم-الخدمة>/admin` دون GitHub.

**نصائح أمان وتشغيل:**
- غيّر كلمة مرور المدير بعد الإنشاء إذا كانت مستخدمة في موقع آخر؛ لا تنشر أي أسرار في المستودع.
- راجع أرصدة التخزين؛ رفع عشرات فيديوهات 60MB قد يملأ 2GB سريعًا. يفضّل ضغط الفيديوهات أو نقلها لاحقًا إلى object storage مثل S3/Cloudinary.
- اعمل نسخًا احتياطية دورية من قاعدة SQLite ومجلد الصور خارج Render. قرص Render الدائم وحده ليس استراتيجية نسخ احتياطي كاملة.
- عند تغيير كود `server.py` قد يتطلب اختبار إضافي قبل استقبال حجوزات فعلية؛ هذا مشروع Python مخصص بخادم HTTP بسيط، ويستحسن إجراء مراجعة أمنية واختبار تحميل قبل حملة إعلانات كبيرة.

المراجع الرسمية:
- https://render.com/docs/web-services
- https://render.com/docs/disks
- https://render.com/docs/blueprint-spec
- https://render.com/docs/custom-domains
- https://render.com/docs/ssh
