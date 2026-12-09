#!/usr/bin/env python3
"""Shams Horses — dependency-free Python/SQLite web server with admin CMS.
Run: python server.py  |  Requires Python 3.10+
"""
import base64
import datetime as dt
import hashlib
import hmac
import html
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import sqlite3
try:
    import psycopg
    PG_INTEGRITY_ERROR = psycopg.IntegrityError
except ImportError:
    PG_INTEGRITY_ERROR = sqlite3.IntegrityError
import sys
import time
import traceback
from email.parser import BytesParser
from email import policy
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlencode, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE = Path(__file__).resolve().parent
# On Render, mount a persistent disk at SHAMS_STORAGE_DIR (for both SQLite and media).
# Locally, continue using the original data/ and uploads/ folders unchanged.
STORAGE_DIR = os.getenv('SHAMS_STORAGE_DIR', '').strip()
DB_PATH = Path(os.getenv('SHAMS_DB') or (Path(STORAGE_DIR) / 'shams.sqlite' if STORAGE_DIR else BASE / 'data' / 'shams.sqlite'))
UPLOADS = Path(os.getenv('SHAMS_UPLOADS') or (Path(STORAGE_DIR) / 'uploads' if STORAGE_DIR else BASE / 'uploads'))
DATABASE_URL = os.getenv('DATABASE_URL', '').strip()
SUPABASE_URL = os.getenv('SUPABASE_URL', '').strip().rstrip('/')
SUPABASE_SECRET_KEY = os.getenv('SUPABASE_SECRET_KEY', '').strip()
SUPABASE_BUCKET = 'shams-horses-media'
SUPABASE_STORAGE_ENABLED = bool(SUPABASE_URL and SUPABASE_SECRET_KEY)
ASSETS = BASE / 'assets'
MAX_VIDEO_UPLOAD = 60 * 1024 * 1024
MAX_REQUEST = MAX_VIDEO_UPLOAD + 3 * 1024 * 1024
MAX_UPLOAD = 8 * 1024 * 1024
LANGS = ('en', 'ar', 'ru')
E = lambda s: html.escape(str(s if s is not None else ''), quote=True)
DEFAULT_HERO = 'https://images.unsplash.com/photo-1512073995635-c7001b907e21?auto=format&fit=crop&w=2000&q=85'
DEFAULT_BEACH = 'https://images.unsplash.com/photo-1633767979501-6225d151ba70?auto=format&fit=crop&w=1000&q=80'
DEFAULT_DESERT = 'https://images.unsplash.com/photo-1579037640797-f5ddded4f30d?auto=format&fit=crop&w=1000&q=80'
DEFAULT_SUNSET = 'https://images.unsplash.com/photo-1512073995635-c7001b907e21?auto=format&fit=crop&w=1000&q=80'
FAILED_LOGINS = {}  # small in-memory throttle; production: use reverse proxy throttling too
BOOKING_LOG = {}

PAGE_TEXTS = {
 'hero_eyebrow': ('DISCOVER SHARM EL SHEIKH ON HORSEBACK', 'اكتشف شرم الشيخ على ظهر الخيل', 'ОТКРОЙТЕ ШАРМ-ЭЛЬ-ШЕЙХ ВЕРХОМ'),
 'hero_title': ('Ride beyond ordinary.', 'مغامرة خيل مختلفة.', 'Больше, чем прогулка.'),
 'hero_sub': ('Unforgettable guided beach, desert and golden-hour experiences in Sharm El Sheikh.', 'رحلات خيل على الشاطئ وفي الصحراء وقت الغروب، وسط أجمل مناظر شرم الشيخ.', 'Незабываемые прогулки вдоль моря и по пустыне Шарм-эль-Шейха.'),
 'hero_cta': ('EXPLORE THE RIDES', 'اكتشف الرحلات', 'ВЫБРАТЬ ПРОГУЛКУ'),
 'feature_one': ('Hotel pickup & return', 'توصيل من وإلى الفندق', 'Трансфер из отеля'),
 'feature_two': ('Beginner friendly', 'مناسب للمبتدئين', 'Для новичков'),
 'feature_three': ('Memories that last', 'ذكريات لا تنسى', 'Незабываемые впечатления'),
 'experiences_eyebrow': ('CURATED EXPERIENCES', 'رحلاتنا المميزة', 'НАШИ ПРОГУЛКИ'),
 'experiences_title': ('Choose your adventure.', 'اختار مغامرتك.', 'Выберите приключение.'),
 'experiences_desc': ('From the tranquil sea to the open desert, every moment feels extraordinary.', 'من هدوء البحر لجمال الصحراء، كل لحظة لها حكاية.', 'От спокойного побережья до бескрайней пустыни.'),
 'about_eyebrow': ('THE SHAMS HORSES STORY', 'حكاية شمس هورسس', 'ИСТОРИЯ SHAMS HORSES'),
 'about_title': ('A different kind of freedom.', 'إحساس مختلف بالحرية.', 'Особое ощущение свободы.'),
 'about_text': ('Explore Sharm El Sheikh with guided horseback experiences crafted for wonderful views, comfortable riding and beautiful memories. We offer beach, desert and sunset routes, with pickup arranged from your hotel.', 'عيش تجربة ركوب خيل مميزة في شرم الشيخ وسط الشاطئ والصحراء والغروب. بنساعدك تختار الرحلة المناسبة لمستواك، وبننظم الانتقالات من الفندق.', 'Откройте Шарм-эль-Шейх верхом: море, пустыня, закат и дружелюбное сопровождение. Поможем выбрать маршрут и организуем трансфер из отеля.'),
 'about_quote': ('The best stories begin in the saddle.', 'أحلى الحكايات بتبدأ من على ظهر الخيل.', 'Лучшие истории начинаются в седле.'),
 'gallery_eyebrow': ('MOMENTS FROM THE SADDLE', 'لحظات من رحلاتنا', 'МОМЕНТЫ ИЗ ПУТЕШЕСТВИЙ'),
 'gallery_title': ('See the magic.', 'شوف جمال التجربة.', 'Почувствуйте атмосферу.'),
 'reels_eyebrow': ('REAL MOMENTS · REAL ADVENTURES', 'لحظات حقيقية من رحلاتنا', 'НАСТОЯЩИЕ МОМЕНТЫ'),
 'reels_title': ('Feel the ride.', 'عيش الرحلة قبل ما تحجز.', 'Почувствуйте поездку.'),
 'reels_desc': ('Watch the experience before you choose your ride.', 'اتفرج على فيديوهات الرحلات واختار المغامرة اللي تناسبك.', 'Посмотрите видео прогулок и выберите свою.'),
 'booking_eyebrow': ('LET’S PLAN YOUR RIDE', 'يلا نخطط لرحلتك', 'ЗАПЛАНИРУЕМ ПОЕЗДКУ'),
 'booking_title': ('Your next memory starts here.', 'ذكريتك الجاية تبدأ هنا.', 'Ваше приключение начинается здесь.'),
 'booking_desc': ('Tell us your date, hotel and riding experience. Our team will confirm availability and final details with you.', 'قولنا اليوم والفندق ومستوى ركوب الخيل، وفريقنا هيتواصل معاك لتأكيد التفاصيل والتوفر.', 'Укажите дату, отель и опыт верховой езды — мы свяжемся с вами для подтверждения.'),
 'booking_policy': ('Beach rides are walking pace only. Horses do not enter the water. Desert galloping is for experienced riders only and subject to guide approval.', 'رحلات الشاطئ مشي فقط، وممنوع دخول الخيل للمياه. الجري في الصحراء للمحترفين فقط وبعد موافقة المرافق.', 'На пляже только шаг; лошади не заходят в воду. Галоп в пустыне — только для опытных всадников с разрешения гида.'),
 'faq_eyebrow': ('GOOD TO KNOW', 'معلومات مهمة', 'ПОЛЕЗНО ЗНАТЬ'),
 'faq_title': ('Frequently asked questions.', 'أسئلة بنسمعها كتير.', 'Частые вопросы.'),
 'footer_line': ('UNFORGETTABLE RIDES · SHARM EL SHEIKH, EGYPT', 'أجمل رحلات خيل في شرم الشيخ، مصر', 'НЕЗАБЫВАЕМЫЕ ПРОГУЛКИ · ШАРМ-ЭЛЬ-ШЕЙХ'),
}
# Editable staff-to-customer messages. {details} is generated from the booking record,
# so booking facts never have to be retyped by the admin.
DEFAULT_CONFIRM_TEMPLATES = {
 'ar': """أهلاً {customer_name} 👋
معاك فريق Shams Horses في شرم الشيخ 🐎

استلمنا طلب الحجز رقم #{booking_id}، ودي التفاصيل اللي سجلتها:

{details}

هل كل البيانات دي صحيحة؟ وهل تحب نكمل إجراءات تأكيد الحجز؟
لو في أي تعديل ابعتلنا التفاصيل هنا على واتساب.

ملحوظة: ده طلب مبدئي، والحجز بيتأكد بس بعد ما نراجع التوفر ونرد عليك بالتأكيد النهائي.
Shams Horses""",
 'en': """Hello {customer_name}! 👋
This is the Shams Horses team in Sharm El Sheikh 🐎

We received your booking request #{booking_id}. Please review your details:

{details}

Are all these details correct? Would you like us to proceed with confirming your reservation?
Please reply here with your confirmation or any corrections.

Note: This is still an enquiry. Your booking is confirmed only after we check availability and send you a final confirmation.
Shams Horses""",
 'ru': """Здравствуйте, {customer_name}! 👋
Вас приветствует команда Shams Horses в Шарм-эль-Шейхе 🐎

Мы получили вашу заявку №{booking_id}. Пожалуйста, проверьте данные:

{details}

Всё ли указано правильно? Хотите, чтобы мы продолжили оформление бронирования?
Ответьте на это сообщение или сообщите об изменениях.

Обратите внимание: это предварительная заявка. Бронирование подтверждается только после проверки наличия мест и нашего окончательного ответа.
Shams Horses""",
}

DEFAULT_SETTINGS = {
 'company_name':'SHAMS HORSES', 'whatsapp':'', 'phone':'',
 'instagram':'https://www.instagram.com/shamshorses/',
 'maps':'https://maps.app.goo.gl/4PQAw6ALszYje6Jv7',
 'location':'Sharm El Sheikh, Egypt', 'contact_email':'',
 'site_title':'Shams Horses | Horse Riding in Sharm El Sheikh',
 'site_description':'Experience Shams Horses: guided beach, desert and sunset horse riding in Sharm El Sheikh, Egypt. Plan your ride today.',
 'hero_image':'', 'about_image':'', 'logo':'/assets/shams-logo.jpg',
 'booking_enabled':'1', 'gallery_enabled':'1', 'faqs_enabled':'1', 'experiences_enabled':'1', 'reels_enabled':'1',
 'currency_label':'per person', 'timezone':'Africa/Cairo',
 **{'booking_message_'+lang: body for lang,body in DEFAULT_CONFIRM_TEMPLATES.items()},
}


# Database adapter: preserves the existing CMS query interface while using PostgreSQL
# when DATABASE_URL is configured. SQLite remains available for local development.
class PgRow(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)

class PgResult:
    def __init__(self, cursor, returning_id=False):
        self.cursor = cursor
        self.lastrowid = None
        if returning_id:
            row = self.fetchone()
            self.lastrowid = row['id'] if row else None
    def fetchone(self):
        row = self.cursor.fetchone()
        return PgRow(row) if row is not None else None
    def fetchall(self):
        return [PgRow(r) for r in self.cursor.fetchall()]
    def __iter__(self):
        return (PgRow(r) for r in self.cursor)

class PostgresConnection:
    def __init__(self):
        import psycopg
        from psycopg.rows import dict_row
        # Secure connection to Supabase's IPv4-compatible Session pooler.
        self.conn = psycopg.connect(DATABASE_URL, sslmode='require', connect_timeout=12, row_factory=dict_row)
    def __enter__(self): return self
    def __exit__(self, typ, value, tb):
        try:
            if typ: self.conn.rollback()
            else: self.conn.commit()
        finally:
            self.conn.close()
    def execute(self, sql, args=()):
        sql=sql.replace('?', '%s')
        if sql.lstrip().upper().startswith('INSERT OR IGNORE INTO'):
            sql = sql.replace('INSERT OR IGNORE INTO','INSERT INTO',1).rstrip().rstrip(';')+' ON CONFLICT DO NOTHING'
        elif sql.lstrip().upper().startswith('INSERT OR REPLACE INTO SETTINGS'):
            sql = sql.replace('INSERT OR REPLACE INTO','INSERT INTO',1).rstrip().rstrip(';')+' ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value'
        returning_id = bool(re.match(r'^\s*INSERT\s+INTO\s+(?:bookings|tours)\s*\(',sql,re.I))
        if returning_id:
            sql += ' RETURNING id'
        cur=self.conn.execute(sql, args)
        return PgResult(cur, returning_id)

POSTGRES_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users (id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        username TEXT NOT NULL UNIQUE, salt TEXT NOT NULL, digest TEXT NOT NULL, created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, csrf TEXT NOT NULL, expires BIGINT NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS texts (key TEXT PRIMARY KEY, en TEXT NOT NULL DEFAULT '', ar TEXT NOT NULL DEFAULT '', ru TEXT NOT NULL DEFAULT '')",
    """CREATE TABLE IF NOT EXISTS tours (id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        slug TEXT NOT NULL UNIQUE, title_en TEXT NOT NULL DEFAULT '', title_ar TEXT NOT NULL DEFAULT '', title_ru TEXT NOT NULL DEFAULT '',
        desc_en TEXT NOT NULL DEFAULT '', desc_ar TEXT NOT NULL DEFAULT '', desc_ru TEXT NOT NULL DEFAULT '',
        details_en TEXT NOT NULL DEFAULT '', details_ar TEXT NOT NULL DEFAULT '', details_ru TEXT NOT NULL DEFAULT '',
        cover TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP::text))""",
    """CREATE TABLE IF NOT EXISTS packages (id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        tour_id INTEGER NOT NULL REFERENCES tours(id) ON DELETE CASCADE,
        label_en TEXT NOT NULL DEFAULT '', label_ar TEXT NOT NULL DEFAULT '', label_ru TEXT NOT NULL DEFAULT '',
        price TEXT NOT NULL DEFAULT '', currency TEXT NOT NULL DEFAULT 'GBP', active INTEGER NOT NULL DEFAULT 1,
        sort INTEGER NOT NULL DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS photos (id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, path TEXT NOT NULL,
        caption_en TEXT NOT NULL DEFAULT '', caption_ar TEXT NOT NULL DEFAULT '', caption_ru TEXT NOT NULL DEFAULT '',
        active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP::text))""",
    """CREATE TABLE IF NOT EXISTS reels (id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        tour_id INTEGER NOT NULL REFERENCES tours(id) ON DELETE CASCADE,
        source_type TEXT NOT NULL DEFAULT 'upload', source TEXT NOT NULL, poster TEXT NOT NULL DEFAULT '',
        title_en TEXT NOT NULL DEFAULT '', title_ar TEXT NOT NULL DEFAULT '', title_ru TEXT NOT NULL DEFAULT '',
        active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP::text))""",
    "CREATE INDEX IF NOT EXISTS idx_reels_tour ON reels(tour_id,active,sort)",
    """CREATE TABLE IF NOT EXISTS faqs (id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        question_en TEXT NOT NULL DEFAULT '', question_ar TEXT NOT NULL DEFAULT '', question_ru TEXT NOT NULL DEFAULT '',
        answer_en TEXT NOT NULL DEFAULT '', answer_ar TEXT NOT NULL DEFAULT '', answer_ru TEXT NOT NULL DEFAULT '',
        active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS bookings (id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        customer_name TEXT NOT NULL, contact TEXT NOT NULL, hotel TEXT NOT NULL DEFAULT '', date TEXT NOT NULL,
        time TEXT NOT NULL DEFAULT '', riders INTEGER NOT NULL, experience TEXT NOT NULL,
        tour_id INTEGER REFERENCES tours(id) ON DELETE SET NULL, package_id INTEGER REFERENCES packages(id) ON DELETE SET NULL,
        notes TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'new',
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP::text), lang TEXT NOT NULL DEFAULT 'en')""",
    "ALTER TABLE bookings ADD COLUMN IF NOT EXISTS lang TEXT NOT NULL DEFAULT 'en'",
]
# Server holds the Postgres password. Public Data API clients cannot read bookings/admin data.
for _table in ('users','sessions','settings','texts','tours','packages','photos','reels','faqs','bookings'):
    POSTGRES_SCHEMA.append(f'ALTER TABLE {_table} ENABLE ROW LEVEL SECURITY')
    POSTGRES_SCHEMA.append(f'REVOKE ALL ON {_table} FROM anon, authenticated')

def connect():
    if DATABASE_URL:
        return PostgresConnection()
    db = sqlite3.connect(str(DB_PATH), timeout=20)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA busy_timeout=20000')
    return db


def upload_remote(name, blob, mime):
    if not SUPABASE_STORAGE_ENABLED:
        (UPLOADS / name).write_bytes(blob)
        return
    if not SUPABASE_URL.startswith('https://'):
        raise ValueError('SUPABASE_URL must use HTTPS')
    endpoint=f'{SUPABASE_URL}/storage/v1/object/{SUPABASE_BUCKET}/{name}'
    # sb_secret keys must go in apikey (not Authorization: Bearer).
    headers={'apikey':SUPABASE_SECRET_KEY, 'Content-Type':mime,
             'Cache-Control':'3600', 'x-upsert':'false'}
    if SUPABASE_SECRET_KEY.startswith('eyJ'):
        headers['Authorization']='Bearer '+SUPABASE_SECRET_KEY  # legacy service_role JWT
    try:
        with urlopen(Request(endpoint, data=blob, headers=headers, method='POST'), timeout=100) as resp:
            if not 200 <= resp.status < 300:
                raise ValueError('Supabase storage returned HTTP '+str(resp.status))
    except HTTPError as exc:
        raise ValueError(f'Upload failed: Supabase Storage HTTP {exc.code}. Check bucket name, size limit and secret key.') from None
    except URLError:
        raise ValueError('Cannot reach Supabase Storage; try again.') from None


def initialize():
    if os.getenv('SHAMS_REQUIRE_POSTGRES') == '1' and not DATABASE_URL:
        raise RuntimeError('DATABASE_URL is required in Render Environment before deploying v6.')
    if os.getenv('SHAMS_REQUIRE_STORAGE') == '1' and not SUPABASE_STORAGE_ENABLED:
        raise RuntimeError('SUPABASE_URL and SUPABASE_SECRET_KEY are required for uploads on Render.')
    if not DATABASE_URL:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not SUPABASE_STORAGE_ENABLED:
        UPLOADS.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        if DATABASE_URL:
            for statement in POSTGRES_SCHEMA:
                db.execute(statement)
        else:
            db.executescript('''
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, salt TEXT NOT NULL, digest TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, csrf TEXT NOT NULL, expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS texts (key TEXT PRIMARY KEY, en TEXT NOT NULL DEFAULT '', ar TEXT NOT NULL DEFAULT '', ru TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS tours (id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT NOT NULL UNIQUE, title_en TEXT NOT NULL DEFAULT '', title_ar TEXT NOT NULL DEFAULT '', title_ru TEXT NOT NULL DEFAULT '', desc_en TEXT NOT NULL DEFAULT '', desc_ar TEXT NOT NULL DEFAULT '', desc_ru TEXT NOT NULL DEFAULT '', details_en TEXT NOT NULL DEFAULT '', details_ar TEXT NOT NULL DEFAULT '', details_ru TEXT NOT NULL DEFAULT '', cover TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS packages (id INTEGER PRIMARY KEY AUTOINCREMENT, tour_id INTEGER NOT NULL REFERENCES tours(id) ON DELETE CASCADE, label_en TEXT NOT NULL DEFAULT '', label_ar TEXT NOT NULL DEFAULT '', label_ru TEXT NOT NULL DEFAULT '', price TEXT NOT NULL DEFAULT '', currency TEXT NOT NULL DEFAULT 'GBP', active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS photos (id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT NOT NULL, caption_en TEXT NOT NULL DEFAULT '', caption_ar TEXT NOT NULL DEFAULT '', caption_ru TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS reels (id INTEGER PRIMARY KEY AUTOINCREMENT, tour_id INTEGER NOT NULL REFERENCES tours(id) ON DELETE CASCADE, source_type TEXT NOT NULL DEFAULT 'upload', source TEXT NOT NULL, poster TEXT NOT NULL DEFAULT '', title_en TEXT NOT NULL DEFAULT '', title_ar TEXT NOT NULL DEFAULT '', title_ru TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS idx_reels_tour ON reels(tour_id,active,sort);
        CREATE TABLE IF NOT EXISTS faqs (id INTEGER PRIMARY KEY AUTOINCREMENT, question_en TEXT NOT NULL DEFAULT '', question_ar TEXT NOT NULL DEFAULT '', question_ru TEXT NOT NULL DEFAULT '', answer_en TEXT NOT NULL DEFAULT '', answer_ar TEXT NOT NULL DEFAULT '', answer_ru TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS bookings (id INTEGER PRIMARY KEY AUTOINCREMENT, customer_name TEXT NOT NULL, contact TEXT NOT NULL, hotel TEXT NOT NULL DEFAULT '', date TEXT NOT NULL, time TEXT NOT NULL DEFAULT '', riders INTEGER NOT NULL, experience TEXT NOT NULL, tour_id INTEGER REFERENCES tours(id) ON DELETE SET NULL, package_id INTEGER REFERENCES packages(id) ON DELETE SET NULL, notes TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'new', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        ''')
        # Backwards-compatible migration: existing v3 booking requests remain intact.
        if not DATABASE_URL and 'lang' not in {c['name'] for c in db.execute('PRAGMA table_info(bookings)')}:
            db.execute("ALTER TABLE bookings ADD COLUMN lang TEXT NOT NULL DEFAULT 'en'")
        for k,v in DEFAULT_SETTINGS.items(): db.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',(k,v))
        for k,(en,ar,ru) in PAGE_TEXTS.items(): db.execute('INSERT OR IGNORE INTO texts(key,en,ar,ru) VALUES(?,?,?,?)',(k,en,ar,ru))
        if db.execute('SELECT count(*) FROM tours').fetchone()[0] == 0:
            seed_tours = [
               ('beach','Beach Riding','ركوب الخيل على الشاطئ','Прогулка по пляжу','Guided coastal ride with beautiful sea views and photo stops.','رحلة على الشاطئ مع مرشد ومناظر مميزة وفرص للتصوير.','Прогулка вдоль берега с сопровождающим и остановками для фото.', 'Walking pace only. Horses cannot enter the water.','المشي فقط، والخيل لا يدخل المياه.','Только шаг. Лошади не заходят в воду.', DEFAULT_BEACH,1),
               ('desert','Desert Riding','ركوب الخيل في الصحراء','Прогулка по пустыне','Discover the open desert, golden sand and a sense of freedom.','استمتع بجمال الصحراء والمساحات المفتوحة والرمال الذهبية.','Открытые просторы, золотой песок и свобода.', 'Gallop may be available for experienced riders when the guide approves.','الجري متاح للمحترفين فقط وبموافقة المرافق.','Галоп возможен для опытных всадников по решению гида.',DEFAULT_DESERT,2),
               ('sunset','Sunset Experience','رحلة الغروب','Прогулка на закате','A beautiful ride in the warm light of sunset.','تجربة ساحرة وسط ألوان الغروب.','Прогулка в лучах заходящего солнца.','Departure time depends on sunset and availability.','ميعاد الانطلاق حسب وقت الغروب والتوفر.','Время начала зависит от заката и доступности.',DEFAULT_SUNSET,3),
            ]
            for slug,en,ar,ru,de,da,dr,xe,xa,xr,cover,sort in seed_tours:
                db.execute('INSERT INTO tours(slug,title_en,title_ar,title_ru,desc_en,desc_ar,desc_ru,details_en,details_ar,details_ru,cover,sort) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(slug,en,ar,ru,de,da,dr,xe,xa,xr,cover,sort))
        if db.execute('SELECT count(*) FROM faqs').fetchone()[0] == 0:
            faqs=[
              ('Can beginners join?','هل الرحلات مناسبة للمبتدئين؟','Можно ли новичкам?','Yes. Tell us your riding level, and we will help arrange a suitable guided ride.','أيوه، قولنا مستواك وهنساعدك تختار الرحلة المناسبة.','Да, расскажите о своём опыте, мы подберём маршрут.'),
              ('Can horses go into the sea?','هل الخيل ممكن يدخل البحر؟','Можно ли заходить в море?','No, horses ride along the beach only and cannot enter the water.','لأ، الخيل بيمشي على الشاطئ وممنوع دخوله المياه.','Нет, лошади гуляют только вдоль берега.'),
              ('Is hotel transfer included?','هل فيه انتقالات من الفندق؟','Есть ли трансфер?','Hotel pickup and return are included with standard rides. Confirm your hotel when booking.','الانتقالات من وإلى الفندق مشمولة في الرحلات العادية، وأكد اسم الفندق عند الحجز.','Трансфер из отеля и обратно включён в стандартные поездки.'),
              ('Can we gallop?','ممكن نجري بالخيل؟','Можно ли скакать галопом?','Only experienced riders may gallop in the desert if the guide considers it safe. No galloping on the beach.','في الصحراء للمحترفين فقط حسب تقييم المرافق. ممنوع الجري على الشاطئ.','В пустыне — только опытным всадникам по решению гида. На пляже галоп запрещён.'),
            ]
            for i,(qe,qa,qr,ae,aa,ar) in enumerate(faqs,1):
                db.execute('INSERT INTO faqs(question_en,question_ar,question_ru,answer_en,answer_ar,answer_ru,sort) VALUES(?,?,?,?,?,?,?)',(qe,qa,qr,ae,aa,ar,i))


def one(db, sql, args=()): return db.execute(sql,args).fetchone()
def allrows(db, sql, args=()): return [dict(r) for r in db.execute(sql,args).fetchall()]
def settings(db): return {r['key']:r['value'] for r in db.execute('SELECT key,value FROM settings')}
def texts(db): return {r['key']:{lang:r[lang] for lang in LANGS} for r in db.execute('SELECT * FROM texts')}
def parse_form(content_type, raw):
    fields={}; files={}
    if content_type.startswith('application/x-www-form-urlencoded'):
        fields={k:v[-1] for k,v in parse_qs(raw.decode('utf-8','replace'),keep_blank_values=True).items()}
    elif content_type.startswith('multipart/form-data'):
        head = b'Content-Type: '+content_type.encode()+b'\r\nMIME-Version: 1.0\r\n\r\n'
        message = BytesParser(policy=policy.default).parsebytes(head+raw)
        if not message.is_multipart(): raise ValueError('Invalid upload form')
        for part in message.iter_parts():
            name=part.get_param('name',header='content-disposition')
            if not name: continue
            payload=part.get_payload(decode=True) or b''
            filename=part.get_filename()
            if filename: files[name]=(filename,payload)
            else: fields[name]=payload.decode(part.get_content_charset() or 'utf-8','replace')
    else: raise ValueError('Unsupported form type')
    return fields,files


def store_image(file):
    if not file: return ''
    _, blob=file
    if len(blob)>MAX_UPLOAD: raise ValueError('Image must be 8 MB or less')
    if blob.startswith(b'\xff\xd8\xff') and blob.endswith(b'\xff\xd9'): ext='.jpg'
    elif blob.startswith(b'\x89PNG\r\n\x1a\n'): ext='.png'
    elif blob[:4]==b'RIFF' and blob[8:12]==b'WEBP': ext='.webp'
    else: raise ValueError('Only valid JPG, PNG and WEBP images are allowed')
    name=secrets.token_hex(14)+ext
    upload_remote(name,blob,{'jpg':'image/jpeg','png':'image/png','webp':'image/webp'}[ext[1:]])
    return '/uploads/'+name


def store_video(file):
    """Store only recognized MP4/WebM video containers, with a file size limit."""
    if not file: raise ValueError('اختر ملف فيديو MP4 أو WebM')
    _, blob = file
    limit=(45*1024*1024) if SUPABASE_STORAGE_ENABLED else MAX_VIDEO_UPLOAD
    if not blob or len(blob)>limit: raise ValueError(f'الفيديو لازم يكون {45 if SUPABASE_STORAGE_ENABLED else 60} ميجابايت أو أقل')
    if len(blob)>12 and blob[4:8]==b'ftyp': ext='.mp4'
    elif blob.startswith(b'\x1a\x45\xdf\xa3'): ext='.webm'
    else: raise ValueError('الفيديو لازم يكون MP4 أو WebM صحيح (مش مجرد تغيير اسم الملف)')
    name=secrets.token_hex(14)+ext
    upload_remote(name,blob,'video/mp4' if ext=='.mp4' else 'video/webm')
    return '/uploads/'+name


def normalize_reel_link(source_type, url):
    """Reject unsafe URLs; accept only canonical Instagram Reel / YouTube video links."""
    from urllib.parse import urlsplit,parse_qs
    try: p=urlsplit(url.strip())
    except ValueError: raise ValueError('رابط الفيديو غير صحيح')
    try:
        allowed=(p.scheme=='https' and not p.username and not p.password and p.port in (None,443))
    except ValueError:
        allowed=False
    if not allowed:
        raise ValueError('استخدم رابط فيديو HTTPS صحيح')
    host=(p.hostname or '').lower()
    if source_type=='instagram':
        match=re.fullmatch(r'/reel/([A-Za-z0-9_-]{5,60})/?',p.path)
        if host not in ('instagram.com','www.instagram.com') or not match: raise ValueError('أدخل رابط Instagram Reel مثل https://www.instagram.com/reel/XXXXX/')
        return f'https://www.instagram.com/reel/{match.group(1)}/'
    if source_type=='youtube':
        video_id=None
        if host in ('youtube.com','www.youtube.com','m.youtube.com'):
            match=re.fullmatch(r'/(?:shorts|embed)/([A-Za-z0-9_-]{11})/?',p.path)
            if match: video_id=match.group(1)
            elif p.path=='/watch': video_id=parse_qs(p.query).get('v',[''])[0]
        elif host=='youtu.be': video_id=p.path.strip('/')
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}',video_id or ''): raise ValueError('أدخل رابط YouTube Shorts أو YouTube صحيح')
        return 'https://www.youtube.com/shorts/'+video_id
    raise ValueError('نوع الفيديو غير مدعوم')


def valid_img(img):
    return (img.startswith('/uploads/') and re.fullmatch(r'/uploads/[0-9a-f]{28}\.(?:jpg|png|webp)',img)) or img.startswith('/assets/')


def hash_password(password,salt):
    return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),500000).hex()

def boolval(form,key): return int(form.get(key,'')=='1')

def html_page(title, content, admin=False):
    return f'<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(title)} · Shams Horses</title><link rel="stylesheet" href="/assets/admin.css"><script defer src="/assets/admin.js"></script></head><body class="admin-body">{content}</body></html>'.encode()


def csrf_input(token): return f'<input type="hidden" name="csrf" value="{E(token)}">'
def field(name,title,value='',type='text',placeholder='',attrs=''):
    return f'<label class="field"><span>{E(title)}</span><input type="{type}" name="{E(name)}" value="{E(value)}" placeholder="{E(placeholder)}" {attrs}></label>'
def textarea(name,title,value='',rows=3):
    return f'<label class="field"><span>{E(title)}</span><textarea rows="{rows}" name="{E(name)}">{E(value)}</textarea></label>'
def select_field(name,title,options,selected='', attrs=''):
    opts=''.join(f'<option value="{E(v)}" {"selected" if str(v)==str(selected) else ""}>{E(label)}</option>' for v,label in options)
    return f'<label class="field"><span>{E(title)}</span><select name="{E(name)}" {attrs}>{opts}</select></label>'
def checkbox(name,label,checked):
    return f'<label class="checkfield"><input type="checkbox" name="{E(name)}" value="1" {"checked" if checked else ""}><span>{E(label)}</span></label>'
def multi_field(prefix,title,values,textarea_mode=False):
    fields = [textarea(prefix+'_'+lang,lang.upper(),values.get(prefix+'_'+lang,'') if values else '',4) if textarea_mode else field(prefix+'_'+lang,lang.upper(),values.get(prefix+'_'+lang,'') if values else '') for lang in LANGS]
    return f'<div class="multilingual"><strong>{E(title)}</strong><div class="three">{"".join(fields)}</div></div>'
def save_button(label='حفظ التعديلات'): return f'<button class="btn primary" type="submit">{E(label)} ↗</button>'
def note(txt): return f'<p class="muted">{E(txt)}</p>'


def admin_shell(title,body,token,active='dashboard',success=False):
    nav=[('dashboard','لوحة التحكم','/admin'),('settings','إعدادات الشركة','/admin/settings'),('texts','محتوى الصفحات','/admin/texts'),('tours','الرحلات والأسعار','/admin/tours'),('photos','مكتبة الصور','/admin/photos'),('reels','فيديوهات الريلز','/admin/reels'),('faqs','الأسئلة الشائعة','/admin/faqs'),('bookings','طلبات الحجز','/admin/bookings'),('messages','رسائل واتساب','/admin/messages'),('security','الحماية','/admin/security')]
    links=''.join(f'<a class="{ "active" if a==active else "" }" href="{url}">{E(label)}</a>' for a,label,url in nav)
    flash='<div class="notice good">تم حفظ التغييرات بنجاح.</div>' if success else ''
    shell=f'''<aside class="sidebar"><div class="brand"><img src="/assets/shams-logo.jpg" alt="logo"><div><b>SHAMS HORSES</b><small>لوحة تحكم الشركة</small></div></div><nav>{links}</nav><a class="visit" href="/" target="_blank">↗ مشاهدة الموقع</a><form method="post" action="/admin/logout">{csrf_input(token)}<button class="logout">تسجيل الخروج</button></form></aside><main class="workspace"><header class="worktop"><div><span class="kicker">CONTENT MANAGEMENT SYSTEM</span><h1>{E(title)}</h1></div><a href="/" class="visit-mobile" target="_blank">مشاهدة الموقع ↗</a></header>{flash}{body}<footer class="admin-footer">SHAMS HORSES • مساحة الإدارة الخاصة • التعديلات تظهر مباشرة على الموقع</footer></main>'''
    return html_page(title,shell)


def admin_dashboard(db,token):
    n=lambda table: db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
    pending=db.execute("SELECT count(*) FROM bookings WHERE status='new'").fetchone()[0]
    metric=''.join(f'<div class="metric"><span>{label}</span><strong>{num}</strong></div>' for label,num in [('رحلات متاحة',db.execute('SELECT count(*) FROM tours WHERE active=1').fetchone()[0]),('صور مرفوعة',n('photos')),('فيديوهات ريلز',n('reels')),('طلبات جديدة',pending),('باقات أسعار',n('packages'))])
    s=settings(db)
    alerts='' if s.get('whatsapp') else '<div class="notice warn"><b>رقم واتساب غير مضاف.</b> أضفه من إعدادات الشركة لتفعيل تواصل واتساب المباشر.</div>'
    alerts += '<div class="notice info">الأسعار الحالية غير محددة حتى تضيف باقات حقيقية من صفحة «الرحلات والأسعار». لا توجد مدفوعات إلكترونية في النسخة الحالية.</div>' if not n('packages') else ''
    rows=allrows(db,'SELECT id,customer_name,contact,date,status,created_at FROM bookings ORDER BY id DESC LIMIT 6')
    table=''.join(f'<tr><td>#{r["id"]}</td><td>{E(r["customer_name"])}</td><td>{E(r["contact"])}</td><td>{E(r["date"])}</td><td><span class="badge">{E(r["status"])}</span></td></tr>' for r in rows) or '<tr><td colspan="5">لا توجد حجوزات حتى الآن.</td></tr>'
    return admin_shell('نظرة عامة',f'{alerts}<div class="metrics">{metric}</div><div class="panel"><div class="panel-head"><h2>آخر طلبات الحجز</h2><a href="/admin/bookings">عرض الكل ↗</a></div><div class="table-wrap"><table><thead><tr><th>رقم</th><th>العميل</th><th>التواصل</th><th>التاريخ المطلوب</th><th>الحالة</th></tr></thead><tbody>{table}</tbody></table></div></div><div class="panel"><h2>إدارة سريعة</h2><div class="quicklinks"><a href="/admin/tours">أضف رحلة أو سعر +</a><a href="/admin/photos">ارفع صور الرحلات +</a><a href="/admin/reels">أضف فيديو ريلز +</a><a href="/admin/settings">عدّل الواتساب والشعار +</a><a href="/admin/texts">عدّل النصوص والترجمات +</a></div></div>',token)


def admin_settings(db,token):
    s=settings(db)
    body=f'''<div class="panel"><h2>هوية الشركة ووسائل التواصل</h2>{note('أدخل رقم واتساب بصيغة دولية مثل 201xxxxxxxxx بدون +. لم يتم إدخال رقم تلقائياً لأن الرقم لم يظهر مع الصورة المرفوعة.')}
    <form action="/admin/settings" method="post" enctype="multipart/form-data">{csrf_input(token)}
    <div class="two">{field('company_name','اسم الشركة',s['company_name'])}{field('whatsapp','واتساب الحجوزات (دولي)',s['whatsapp'])}{field('phone','رقم الاتصال',s['phone'])}{field('contact_email','البريد الإلكتروني (اختياري)',s['contact_email'])}{field('instagram','إنستجرام',s['instagram'])}{field('maps','رابط Google Maps',s['maps'])}{field('location','الموقع الجغرافي الظاهر',s['location'])}{field('currency_label','عبارة أسفل السعر بالإنجليزي',s['currency_label'])}</div>
    <h3>هوية الموقع وSEO</h3><div class="two">{field('site_title','عنوان الموقع بمحركات البحث',s['site_title'])}{field('site_description','وصف الموقع بمحركات البحث',s['site_description'])}</div>
    <h3>الشعار</h3><div class="inline-preview"><img class="thumb logo-thumb" src="{E(s['logo'])}"><div><label class="field"><span>استبدال الشعار (JPG / PNG / WEBP)</span><input name="logo_file" type="file" accept="image/jpeg,image/png,image/webp"></label></div></div>
    <h3>الصور الرئيسية</h3>{image_picker('hero_image','صورة واجهة الموقع',s['hero_image'],db)}{image_picker('about_image','صورة قسم عن الشركة',s['about_image'],db)}
    <h3>إظهار وإخفاء أقسام الموقع</h3><div class="toggles">{''.join(checkbox(k,label,s[k]=='1') for k,label in [('experiences_enabled','عرض الرحلات'),('gallery_enabled','عرض المعرض'),('reels_enabled','عرض فيديوهات الريلز'),('faqs_enabled','عرض الأسئلة'),('booking_enabled','تفعيل طلبات الحجز')])}</div>
    {save_button()}</form></div>'''
    return admin_shell('إعدادات الشركة',body,token,active='settings')


def image_picker(name,label,value,db):
    imgs=allrows(db,'SELECT id,path,caption_en FROM photos ORDER BY sort,id DESC')
    options=[('','الصورة الافتراضية المؤقتة')]+[(r['path'], f'صورة #{r["id"]} • {r["caption_en"][:60]}') for r in imgs]
    return '<div class="picker">'+select_field(name,label,options,value)+(f'<img class="picker-preview" src="{E(value)}" alt="preview">' if value else '')+'</div>'


def admin_texts(db,token):
    cur=texts(db)
    blocks=''.join(f'<div class="multilingual"><strong>{E(k.replace("_"," "))}</strong><div class="three">{ "".join(textarea(k+"_"+lang,lang.upper(),v[lang],3) for lang in LANGS) }</div></div>' for k,v in cur.items())
    return admin_shell('نصوص الموقع والترجمات',f'<div class="panel">{note("تعديل كل فقرة بالعربي والإنجليزي والروسي. جميع التغييرات تظهر فوراً للزوار عند اختيار اللغة.")}<form method="post" action="/admin/texts">{csrf_input(token)}{blocks}{save_button()}</form></div>',token,active='texts')


def admin_tours(db,token):
    rows=allrows(db,'SELECT t.*, (SELECT count(*) FROM packages p WHERE p.tour_id=t.id) n FROM tours t ORDER BY sort,id')
    cards=''.join(f'<a class="entity-card" href="/admin/tour?id={r["id"]}"><img src="{E(r["cover"] or DEFAULT_DESERT)}" alt=""><div><span class="eyebrow">{E(r["slug"])} • {"ظاهر" if r["active"] else "مخفي"}</span><h3>{E(r["title_ar"] or r["title_en"])}</h3><p>{r["n"]} باقة سعرية • ترتيب {r["sort"]}</p><span class="link">تعديل الرحلة والأسعار ↗</span></div></a>' for r in rows)
    return admin_shell('الرحلات والأسعار',f'<div class="panel"><div class="panel-head"><h2>كل الرحلات</h2><a class="btn primary" href="/admin/tour">+ إضافة رحلة</a></div>{note("أضف التفاصيل والأسعار لكل رحلة. يمكن إضافة أكثر من مدة وعملة للسعر، أو ترك السعر فارغاً ليظهر «اطلب السعر».")}<div class="entities">{cards}</div></div>',token,active='tours')


def admin_tour(db,token,id):
    tour=dict(one(db,'SELECT * FROM tours WHERE id=?',(id,))) if id and one(db,'SELECT * FROM tours WHERE id=?',(id,)) else None
    if id and tour is None: return admin_shell('الرحلة غير موجودة','<div class="panel">الرحلة غير موجودة.</div>',token,active='tours')
    if not tour: tour={k:'' for k in ['slug','title_en','title_ar','title_ru','desc_en','desc_ar','desc_ru','details_en','details_ar','details_ru','cover']};tour.update(active=1,sort=0)
    body=f'''<div class="panel"><a class="back" href="/admin/tours">→ كل الرحلات</a><h2>{E(tour.get('title_ar') or 'رحلة جديدة')}</h2>
    <form method="post" action="/admin/tour/save" enctype="multipart/form-data">{csrf_input(token)}<input type="hidden" name="id" value="{E(id or '')}"><div class="two">{field('slug','اسم الرابط (حروف إنجليزية، اختياري)',tour['slug'],placeholder='beach-riding')}{field('sort','ترتيب العرض',tour['sort'],type='number')}</div>{checkbox('active','الرحلة ظاهرة للزوار',tour['active'])}
    {multi_field('title','اسم الرحلة',tour)}{multi_field('desc','وصف مختصر للبطاقة',tour,True)}{multi_field('details','تفاصيل وشروط الرحلة',tour,True)}
    <h3>صورة الرحلة</h3>{image_picker('cover','اختيار صورة من مكتبة الصور',tour['cover'],db)}{note('يمكنك بدلاً من ذلك رفع صورة مباشرة هنا أو من مكتبة الصور.')}
    <label class="field"><span>رفع صورة جديدة للرحلة</span><input type="file" name="cover_file" accept="image/jpeg,image/png,image/webp"></label>
    {save_button('حفظ الرحلة')}</form></div>'''
    if id:
        packages=allrows(db,'SELECT * FROM packages WHERE tour_id=? ORDER BY sort,id',(id,))
        pblocks=''.join(f'''<div class="mini-row"><div><strong>{E(p['label_ar'] or p['label_en'])}</strong><small>{E(p['price'] or 'حسب الطلب')} {E(p['currency'])}</small></div><a href="/admin/package?tour={id}&id={p['id']}">تعديل ↗</a></div>''' for p in packages)
        body+=f'<div class="panel"><div class="panel-head"><h2>باقات وأسعار هذه الرحلة</h2><a class="btn primary" href="/admin/package?tour={id}">+ باقة جديدة</a></div>{pblocks or note("لا يوجد أسعار للرحلة. أضف أول باقة!")}</div>'
        body+=f'<div class="panel"><div class="panel-head"><h2>فيديوهات الرحلة</h2><a class="btn primary" href="/admin/reels?tour={id}">+ إضافة / تعديل ريلز</a></div><p class="muted">اربط فيديوهات الريلز بالرحلة دي، وهتظهر في قسم الريلز وفي تفاصيل الرحلة تلقائيًا.</p></div>'
        body+=f'<div class="panel danger-zone"><h2>حذف الرحلة</h2><form method="post" action="/admin/tour/delete" onsubmit="return confirm(\'هل تريد حذف الرحلة وجميع باقاتها؟\')">{csrf_input(token)}<input type="hidden" name="id" value="{id}"><button class="btn danger">حذف الرحلة نهائياً</button></form></div>'
    return admin_shell('تعديل الرحلة' if id else 'إضافة رحلة',body,token,active='tours')


def admin_package(db,token,tid,pid):
    t=one(db,'SELECT id,title_ar,title_en FROM tours WHERE id=?',(tid,))
    if not t: return admin_shell('غير موجود','<div class="panel">الرحلة غير موجودة.</div>',token,active='tours')
    p=dict(one(db,'SELECT * FROM packages WHERE id=? AND tour_id=?',(pid,tid))) if pid and one(db,'SELECT * FROM packages WHERE id=? AND tour_id=?',(pid,tid)) else {}
    body=f'''<div class="panel"><a class="back" href="/admin/tour?id={tid}">→ العودة للرحلة</a><h2>{E(t['title_ar'] or t['title_en'])} — باقة سعر</h2><form action="/admin/package/save" method="post">{csrf_input(token)}<input type="hidden" name="id" value="{E(pid or '')}"><input type="hidden" name="tour_id" value="{tid}">
    {multi_field('label','اسم الباقة / المدة',p)}<div class="three">{field('price','السعر للفرد (اتركه فارغاً: حسب الطلب)',p.get('price',''),placeholder='35')}{select_field('currency','العملة',[(x,x) for x in ('GBP','USD','EUR','EGP')],p.get('currency','GBP'))}{field('sort','الترتيب',p.get('sort',0),type='number')}</div>{checkbox('active','الباقة ظاهرة للزوار',p.get('active',1))}{save_button('حفظ السعر')}</form></div>'''
    if pid: body+=f'<div class="panel danger-zone"><form method="post" action="/admin/package/delete" onsubmit="return confirm(\'حذف هذه الباقة؟\')">{csrf_input(token)}<input type="hidden" name="id" value="{pid}"><input type="hidden" name="tour_id" value="{tid}"><button class="btn danger">حذف الباقة</button></form></div>'
    return admin_shell('تعديل باقة سعر',body,token,active='tours')


def admin_photos(db,token):
    photos=allrows(db,'SELECT * FROM photos ORDER BY sort,id DESC')
    items=''.join(f'''<article class="media-card"><img src="{E(p['path'])}" alt=""><form method="post" action="/admin/photo/save">{csrf_input(token)}<input type="hidden" name="id" value="{p['id']}">{field('caption_en','Caption EN',p['caption_en'])}{field('caption_ar','وصف عربي',p['caption_ar'])}{field('caption_ru','Описание RU',p['caption_ru'])}<div class="two">{field('sort','الترتيب',p['sort'],'number')}{checkbox('active','عرض في المعرض',p['active'])}</div>{save_button('حفظ')}</form><form method="post" action="/admin/photo/delete" onsubmit="return confirm(\'حذف الصورة من المكتبة؟\')">{csrf_input(token)}<input type="hidden" name="id" value="{p['id']}"><button class="btn danger small">حذف من المكتبة</button></form></article>''' for p in photos)
    body=f'''<div class="panel"><h2>رفع صور جديدة</h2>{note('ارفع صور JPG / PNG / WEBP حتى 8 ميجا لكل صورة. الصور ستظهر بالمعرض، ويمكن اختيارها كصورة غلاف أو واجهة.')}
    <form action="/admin/photo/add" method="post" enctype="multipart/form-data">{csrf_input(token)}<label class="field"><span>اختر صورة</span><input type="file" name="photo_file" required accept="image/jpeg,image/png,image/webp"></label><div class="three">{field('caption_en','وصف إنجليزي')}{field('caption_ar','وصف عربي')}{field('caption_ru','وصف روسي')}</div>{save_button('إضافة الصورة')}</form></div><div class="panel"><h2>مكتبة الصور ({len(photos)})</h2><div class="media-grid">{items or note('لسه مفيش صور من شمس هورسس — ارفع أول صورة فوق.')}</div></div>'''
    return admin_shell('مكتبة الصور',body,token,active='photos')


def admin_reels(db,token,tour_filter=0):
    tours=allrows(db,'SELECT id,title_ar,title_en FROM tours ORDER BY sort,id')
    if not tours:
        return admin_shell('فيديوهات الريلز', '<div class="panel"><h2>أضف رحلة أولاً</h2><p>لازم تضيف رحلة قبل ما تربط بيها فيديو.</p><a class="btn primary" href="/admin/tour">إضافة رحلة</a></div>',token,active='reels')
    touropts=[(str(t['id']),t['title_ar'] or t['title_en']) for t in tours]
    selected_tour=tour_filter if any(t['id']==tour_filter for t in tours) else tours[0]['id']
    clips=allrows(db, 'SELECT r.*,t.title_ar tour_title FROM reels r JOIN tours t ON t.id=r.tour_id ORDER BY r.sort,r.id DESC')
    def editor(r):
        rid=r.get('id') or 0
        typ=r.get('source_type','upload')
        photo_choices=[('', 'استخدم صورة الرحلة تلقائياً')]+[(p['path'],p['caption_ar'] or p['caption_en'] or f'صورة #{p["id"]}') for p in allrows(db,'SELECT * FROM photos ORDER BY sort,id DESC')]
        source_link=(f'<a class="reel-source-link" href="{E(r["source"])}" target="_blank" rel="noopener noreferrer">مشاهدة الرابط الحالي ↗</a>' if typ!='upload' and r.get('source') else '')
        clip_preview=(f'<video class="reel-admin-preview" src="{E(r["source"])}" controls playsinline preload="metadata"></video>' if typ=='upload' and r.get('source') else '')
        return f'''<form method="post" action="/admin/reel/save" enctype="multipart/form-data" class="reel-admin-form">{csrf_input(token)}<input type="hidden" name="id" value="{rid}">
        <div class="two">{select_field('tour_id','الرحلة المرتبطة',touropts,r.get('tour_id',selected_tour))}{select_field('source_type','نوع الريل',[('upload','فيديو مرفوع MP4/WebM'),('instagram','رابط Instagram Reel'),('youtube','YouTube Shorts')],typ)}</div>
        <div class="two"><label class="field"><span>رفع فيديو جديد (MP4 أو WebM — حتى 45MB على التخزين المجاني)</span><input type="file" name="video_file" accept="video/mp4,video/webm"></label>{field('source_url','رابط إنستجرام / يوتيوب (عند اختيار رابط)',r.get('source','') if typ!='upload' else '',placeholder='https://www.instagram.com/reel/...')}</div>
        {source_link}{clip_preview}
        {multi_field('title','عنوان الريل (اختياري)',r)}
        <div class="two">{select_field('poster','غلاف الفيديو من المكتبة',photo_choices,r.get('poster',''))}<label class="field"><span>أو رفع صورة غلاف جديدة (8MB)</span><input type="file" name="poster_file" accept="image/jpeg,image/png,image/webp"></label></div>
        <div class="two">{field('sort','ترتيب العرض',r.get('sort',0),type='number')}{checkbox('active','ظاهر للزوار',r.get('active',1))}</div>
        {save_button('حفظ الفيديو')}</form>'''
    edit_cards=[]
    for r in clips:
        edit_cards.append(f'''<details class="reel-editor"><summary><span>▶ {E(r['title_ar'] or r['title_en'] or ('ريلز #'+str(r['id'])))}</span><small>{E(r['tour_title'])} · {E(r['source_type'])} · {'ظاهر' if r['active'] else 'مخفي'}</small></summary>{editor(r)}<form method="post" action="/admin/reel/delete" onsubmit="return confirm('حذف الريل نهائياً؟')">{csrf_input(token)}<input type="hidden" name="id" value="{r['id']}"><button class="btn danger small">حذف الريل</button></form></details>''')
    body=f'''<div class="panel"><h2>إضافة ريلز لرحلة</h2>{note('كل فيديو مربوط برحلة محددة. تقدر ترفع MP4/WebM مباشر أو تضيف رابط إنستجرام أو يوتيوب. فيديوهات إنستجرام تفتح في إنستجرام؛ الفيديو المرفوع ويوتيوب يشتغلوا داخل الموقع.')}<div class="notice info">لو الفيديو كبير، الأفضل تضغطه قبل الرفع. مش لازم تحط غلاف: ساعتها الموقع يستخدم صورة الرحلة.</div>{editor({'tour_id':selected_tour, 'active':1,'source_type':'upload','sort':len(clips)+1})}</div>
    <div class="panel"><h2>الفيديوهات الحالية ({len(clips)})</h2>{''.join(edit_cards) or note('لسه مفيش ريلز. أضف أول فيديو من فوق.')}</div>'''
    return admin_shell('فيديوهات الريلز',body,token,active='reels')


def admin_faqs(db,token):
    faqs=allrows(db,'SELECT * FROM faqs ORDER BY sort,id')
    items=''.join(f'''<div class="faq-edit"><form method="post" action="/admin/faq/save">{csrf_input(token)}<input type="hidden" name="id" value="{p['id']}"><div class="three">{multi_simple('question',p)}{multi_simple('answer',p,True)}</div><div class="two">{field('sort','الترتيب',p['sort'],'number')}{checkbox('active','ظاهر للزوار',p['active'])}</div>{save_button()}</form><form method="post" action="/admin/faq/delete" onsubmit="return confirm(\'حذف السؤال؟\')">{csrf_input(token)}<input type="hidden" name="id" value="{p['id']}"><button class="btn danger small">حذف السؤال</button></form></div>''' for p in faqs)
    blank={}
    create=f'''<details class="add-details"><summary>+ إضافة سؤال جديد</summary><form method="post" action="/admin/faq/save">{csrf_input(token)}{multi_simple('question',blank)}{multi_simple('answer',blank,True)}{field('sort','الترتيب',len(faqs)+1,'number')}{checkbox('active','ظاهر للزوار',True)}{save_button('إضافة السؤال')}</form></details>'''
    return admin_shell('الأسئلة الشائعة',f'<div class="panel">{create}{items}</div>',token,active='faqs')


def multi_simple(prefix,v,multi=False):
    parts=[(textarea if multi else field)(f'{prefix}_{lang}',f'{prefix} {lang.upper()}',v.get(f'{prefix}_{lang}','')) for lang in LANGS]
    return f'<div class="multi-stack">{"".join(parts)}</div>'


def whatsapp_customer_number(value):
    """Return wa.me number only when the client supplied a usable international number.

    Egypt's commonly-used local mobile format 01xxxxxxxxx is normalized to 20...
    A non-Egyptian number with a leading zero but no country code is ambiguous;
    do NOT guess its country code or risk contacting the wrong person.
    """
    value = (value or '').strip()
    if not re.fullmatch(r'\+?[0-9 ()\-.]{8,45}', value):
        return ''
    number = re.sub(r'\D', '', value)
    if number.startswith('00'):
        number = number[2:]
    elif re.fullmatch(r'01[0125][0-9]{8}', number):
        number = '20' + number[1:]
    elif number.startswith('0'):
        return ''
    if not re.fullmatch(r'[1-9][0-9]{7,14}', number):
        return ''
    return number


def booking_message(db, booking, lang):
    """Build a localized review request based on database values, never manual admin retyping."""
    lang = lang if lang in LANGS else 'en'
    aliases = {
        'ar': {'ride':'الرحلة','package':'المدة / الباقة','price':'السعر المُعلن للفرد (قابل للتأكيد)',
               'date':'تاريخ الرحلة','time':'الوقت المطلوب','riders':'عدد الركاب','level':'مستوى الركوب',
               'hotel':'الفندق / الاستلام','contact':'رقم التواصل','notes':'ملاحظات العميل',
               'beginner':'مبتدئ','experienced':'محترف','mixed':'مستويات مختلفة',
               'none':'لم يتم التحديد'},
        'en': {'ride':'Ride','package':'Duration / package','price':'Listed price per person (subject to confirmation)',
               'date':'Requested date','time':'Requested time','riders':'Riders','level':'Riding level',
               'hotel':'Hotel / pickup','contact':'Contact number','notes':'Guest notes',
               'beginner':'Beginner','experienced':'Experienced','mixed':'Mixed levels',
               'none':'Not specified'},
        'ru': {'ride':'Прогулка','package':'Продолжительность / пакет',
               'price':'Цена за человека (уточняется при подтверждении)','date':'Дата',
               'time':'Желаемое время','riders':'Количество участников','level':'Уровень катания',
               'hotel':'Отель / трансфер','contact':'Номер для связи','notes':'Пожелания',
               'beginner':'Новичок','experienced':'Опытный','mixed':'Разный уровень',
               'none':'Не указано'}
    }
    labels = aliases[lang]
    ride = booking.get('tour_'+lang) or booking.get('tour_en') or labels['none']
    package = booking.get('package_'+lang) or booking.get('package_en') or labels['none']
    items = [
        (labels['ride'],ride),
        (labels['package'],package),
        (labels['date'],booking['date']),
        (labels['time'],booking['time'] or labels['none']),
        (labels['riders'],booking['riders']),
        (labels['level'],labels.get(booking['experience'],booking['experience'])),
    ]
    if booking.get('package_price'):
        items.insert(2,(labels['price'], f"{booking['package_price']} {booking.get('package_currency') or ''}".strip()))
    if booking.get('hotel'):
        items.append((labels['hotel'],booking['hotel']))
    items.append((labels['contact'],booking['contact']))
    if booking.get('notes'):
        items.append((labels['notes'],booking['notes']))
    details='\n'.join(f'• {title}: {value}' for title,value in items)
    template=settings(db).get('booking_message_'+lang, DEFAULT_CONFIRM_TEMPLATES[lang])
    placeholders={'customer_name':booking['customer_name'], 'booking_id':str(booking['id']),
                  'details':details, 'tour':ride, 'date':booking['date']}
    return re.sub(r'\{([a-z_]+)\}',lambda m: str(placeholders.get(m.group(1),m.group(0))),template)


def admin_messages(db,token):
    s=settings(db)
    helptext=('الرسائل دي بتظهر جاهزة للإرسال على واتساب من داخل تفاصيل كل حجز. '
              'المتغيرات المتاحة: {customer_name} اسم العميل، {booking_id} رقم الطلب، '
              '{details} جميع بيانات الحجز، {tour} اسم الرحلة، {date} التاريخ. '
              'لازم تسيب {details} في القالب عشان كل معلومات الحجز تظهر تلقائيًا. '
              'الرسالة لا تُرسل بدون ضغطك على إرسال داخل واتساب.')
    parts=''.join(textarea('booking_message_'+lang,label,s['booking_message_'+lang],11)
                  for lang,label in (('ar','نص الرسالة بالعربي'),('en','Message in English'),('ru','Сообщение на русском')))
    body=f'<div class="panel"><h2>قوالب رسائل مراجعة الحجز</h2>{note(helptext)}<form method="post" action="/admin/messages">{csrf_input(token)}{parts}{save_button("حفظ الرسائل")}</form></div>'
    return admin_shell('رسائل واتساب للعملاء',body,token,active='messages')


def admin_bookings(db,token):
    rows=allrows(db,'''SELECT b.*, t.title_en tour_en,t.title_ar tour_ar,t.title_ru tour_ru,
                      p.label_en package_en,p.label_ar package_ar,p.label_ru package_ru,
                      p.price package_price,p.currency package_currency
                      FROM bookings b LEFT JOIN tours t ON b.tour_id=t.id
                      LEFT JOIN packages p ON b.package_id=p.id
                      ORDER BY b.id DESC LIMIT 300''')
    cards=[]
    for r in rows:
        lang=r.get('lang','en') if r.get('lang','en') in LANGS else 'en'
        target=whatsapp_customer_number(r['contact'])
        msg=booking_message(db,r,lang)
        wa_url=f'https://wa.me/{target}?text={quote(msg,safe="")}' if target else ''
        preview_id=f'booking-msg-{r["id"]}'
        action=(f'<a class="btn whatsapp-confirm-btn" target="_blank" rel="noopener noreferrer" '
                f'href="{E(wa_url)}">◉ مراجعة وتأكيد الحجز على واتساب ↗</a>'
                if target else
                '<div class="notice warn booking-contact-warning">رقم العميل غير مناسب لفتح واتساب مباشرة. اطلب رقم واتساب بصيغة دولية (+20 / +44 ...)، أو انسخ الرسالة وأرسلها يدويًا. لم يتم تخمين كود الدولة.</div>')
        language_names={'ar':'العربية','en':'English','ru':'Русский'}
        other_languages=''.join(
            f'<a href="https://wa.me/{target}?text={quote(booking_message(db,r,other),safe="")}" '
            f'target="_blank" rel="noopener noreferrer" class="language-wa-link">{E(language_names[other])}</a>'
            for other in LANGS if other!=lang
        ) if target else ''
        actions=f'''<div class="booking-wa-actions"><strong>رسالة جاهزة للعميل ({E(language_names[lang])})</strong><p class="muted">الزر هيفتح محادثة العميل ببيانات الحجز الجاهزة؛ راجعها واضغط إرسال من واتساب. لن يتغير وضع الحجز تلقائيًا.</p>{action}{f'<div class="booking-language-links">لغة أخرى: {other_languages}</div>' if other_languages else ''}<details class="booking-message-preview"><summary>معاينة الرسالة ونسخها</summary><textarea id="{preview_id}" readonly dir="auto" aria-label="رسالة العميل">{E(msg)}</textarea><button class="btn small" type="button" data-copy-target="{preview_id}">نسخ الرسالة</button><span class="copy-status" aria-live="polite"></span></details></div>'''
        cards.append(f'''<details class="booking-item"><summary><span><b>#{r['id']} {E(r['customer_name'])}</b><small>{E(r['date'])} • {E(r['tour_ar'] or r['tour_en'] or 'بدون رحلة')} • {E(r['status'])}</small></span><span class="badge">{E(r['created_at'][:16])}</span></summary><div class="booking-details"><p><b>التواصل:</b> <bdi>{E(r['contact'])}</bdi> • <b>الفندق:</b> {E(r['hotel'] or 'غير محدد')}</p><p><b>الوقت:</b> {E(r['time'] or 'غير محدد')} • <b>عدد الأشخاص:</b> {r['riders']} • <b>المستوى:</b> {E(r['experience'])}</p><p><b>الباقة:</b> {E(r['package_ar'] or r['package_en'] or 'غير محددة')} {E((str(r['package_price'])+' '+str(r['package_currency'])) if r['package_price'] else '')}</p><p><b>ملاحظات:</b> {E(r['notes'] or 'لا توجد')}</p>{actions}<form action="/admin/booking/status" method="post">{csrf_input(token)}<input type="hidden" name="id" value="{r['id']}">{select_field('status','حالة الطلب',[(v,t) for v,t in [('new','جديد'),('contacted','تم التواصل'),('confirmed','مؤكد'),('cancelled','ملغي')]],r['status'])}{save_button('تحديث الحالة')}</form></div></details>''')
    return admin_shell('طلبات الحجز',f'<div class="panel">{note("كل الطلبات مبدئية. افتح تفاصيل أي عميل واضغط زر واتساب؛ راجع الرسالة واضغط إرسال من واتساب، وبعد رد العميل غيّر حالة الحجز يدويًا.")}{"".join(cards) or note("لا يوجد طلبات حتى الآن.")}</div>',token,active='bookings')


def admin_security(db,token):
    body=f'''<div class="panel"><h2>تغيير كلمة المرور</h2><form method="post" action="/admin/security">{csrf_input(token)}<div class="two">{field('old','كلمة المرور الحالية',type='password',attrs='required autocomplete="current-password"')}{field('new','كلمة المرور الجديدة (12 حرف على الأقل)',type='password',attrs='required minlength="12" autocomplete="new-password"')}</div>{save_button('تحديث كلمة المرور')}</form></div><div class="panel">{note('على Render: تأكد من ربط Supabase PostgreSQL وStorage من Environment، وراجع حماية الحساب والنسخ الاحتياطي.')}</div>'''
    return admin_shell('الأمان والحماية',body,token,active='security')


class App(BaseHTTPRequestHandler):
    server_version='ShamsHorses/1.0'
    def log_message(self,fmt,*args):
        sys.stderr.write('[%s] %s\n'%(self.log_date_time_string(),fmt%args))
    def send_headers(self,status=200,ctype='text/html; charset=utf-8',length=0,extras=None):
        self.send_response(status);self.send_header('Content-Type',ctype)
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','strict-origin-when-cross-origin')
        self.send_header('X-Permitted-Cross-Domain-Policies','none')
        self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()')
        self.send_header('Cache-Control','no-store' if self.path.startswith(('/admin','/setup','/booking')) else 'no-cache')
        if length: self.send_header('Content-Length',str(length))
        for k,v in (extras or {}).items(): self.send_header(k,v)
        self.end_headers()
    def send_body(self,body,status=200,ctype='text/html; charset=utf-8',extras=None):
        if isinstance(body,str): body=body.encode('utf-8')
        self.send_headers(status,ctype,len(body),extras);self.wfile.write(body)
    def redirect(self,to,extras=None):
        self.send_headers(303,extras={'Location':to,**(extras or {})})
    def user(self,db):
        rawcookie=self.headers.get('Cookie','')
        try: tok=SimpleCookie(rawcookie).get('shams_session').value
        except (AttributeError,ValueError): return None,None
        if not tok or len(tok)>200: return None,None
        dig=hashlib.sha256(tok.encode()).hexdigest()
        row=one(db,'''SELECT u.id,u.username,s.csrf,s.expires FROM sessions s JOIN users u ON s.user_id=u.id WHERE s.hash=?''',(dig,))
        if not row or row['expires']<time.time(): return None,None
        return dict(row),tok
    def session_cookie(self,token,expire=False):
        secure=(os.getenv('SHAMS_SECURE_COOKIES','').lower() in ('true','1','yes'))
        attrs=f'shams_session={token}; Path=/; HttpOnly; SameSite=Lax'+('; Secure' if secure else '')
        return attrs+('; Max-Age=0' if expire else '; Max-Age=604800')
    def read_form(self):
        try: length=int(self.headers.get('Content-Length','0'))
        except ValueError: raise ValueError('Invalid request size')
        if length<1 or length>MAX_REQUEST: raise ValueError('Request too large')
        return parse_form(self.headers.get('Content-Type',''),self.rfile.read(length))
    def fail(self,msg,status=400):
        self.send_body(html_page('خطأ',f'<div class="error-page"><h1>تعذّر إتمام الطلب</h1><p>{E(msg)}</p><a class="btn primary" href="javascript:history.back()">رجوع</a><a class="btn" href="/admin">لوحة التحكم</a></div>'),status)
    def static(self):
        parsed=urlparse(self.path); path=parsed.path
        if path.startswith('/assets/'):
            section=ASSETS; name=path[len('/assets/'):]
        else:
            section=UPLOADS; name=path[len('/uploads/'):]
        if '/' in name or '\\' in name or not name or name.startswith('.'):
            self.fail('File not found',404);return
        if section == UPLOADS and SUPABASE_STORAGE_ENABLED:
            # Object name is fixed to a generated filename: no open redirect possible.
            if not re.fullmatch(r'[0-9a-f]{28}\.(?:jpg|png|webp|mp4|webm)',name):
                self.fail('File not found',404); return
            self.send_headers(302, extras={'Location':f'{SUPABASE_URL}/storage/v1/object/public/{SUPABASE_BUCKET}/{name}',
                                           'Cache-Control':'public, max-age=600'})
            return
        file=section/name
        if not file.is_file(): self.fail('File not found',404);return
        mime=mimetypes.guess_type(name)[0] or 'application/octet-stream'
        if file.suffix.lower() in ('.mp4','.webm'):
            size=file.stat().st_size
            range_header=self.headers.get('Range','')
            if range_header:
                m=re.fullmatch(r'bytes=(\d*)-(\d*)',range_header.strip())
                if not m or (not m.group(1) and not m.group(2)):
                    return self.send_body(b'',416,mime,{'Content-Range':f'bytes */{size}','Accept-Ranges':'bytes'})
                start=int(m.group(1)) if m.group(1) else max(0,size-int(m.group(2)))
                end=int(m.group(2)) if m.group(2) else size-1
                end=min(end,size-1)
                if start>=size or end<start:
                    return self.send_body(b'',416,mime,{'Content-Range':f'bytes */{size}','Accept-Ranges':'bytes'})
                status=206
            else:
                start=0;end=size-1;status=200
            length=end-start+1
            extras={'Cache-Control':'public, max-age=86400','Accept-Ranges':'bytes'}
            if status==206:extras['Content-Range']=f'bytes {start}-{end}/{size}'
            self.send_headers(status,mime,length,extras)
            with file.open('rb') as stream:
                stream.seek(start)
                remaining=length
                while remaining:
                    block=stream.read(min(256*1024,remaining))
                    if not block:break
                    try:self.wfile.write(block)
                    except (BrokenPipeError,ConnectionResetError):break
                    remaining-=len(block)
            return
        data=file.read_bytes(); self.send_body(data,200,mime,{'Cache-Control':'public, max-age=86400'})
    def do_GET(self):
        try: self._get()
        except Exception as exc:
            traceback.print_exc();self.fail(str(exc) if os.getenv('SHAMS_DEBUG')=='1' else 'Something went wrong',500)
    def _get(self):
        parsed=urlparse(self.path); path=parsed.path; q={k:v[-1] for k,v in parse_qs(parsed.query).items()}
        if path.startswith('/assets/') or path.startswith('/uploads/'): return self.static()
        if path=='/healthz': return self.send_body('ok',200,'text/plain; charset=utf-8')
        # SEO: only real, public, canonical pages are included in the sitemap.
        if path=='/sitemap.xml':
            return self.send_body('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                '  <url><loc>https://shamshorses.com/</loc></url>\n'
                '</urlset>\n',200,'application/xml; charset=utf-8')
        if path=='/robots.txt':
            return self.send_body('User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /setup\nDisallow: /booking/success\nSitemap: https://shamshorses.com/sitemap.xml\n',200,'text/plain; charset=utf-8')
        with connect() as db:
            if path=='/':
                from site_render import make_site
                s=settings(db)
                page=make_site(db,s,texts(db))
                # Keep the CMS editable and expose the preferred public URL to crawlers.
                business_name=s.get('company_name') or 'Shams Horses'
                structured={'@context':'https://schema.org','@graph':[
                    {'@type':'WebSite','@id':'https://shamshorses.com/#website',
                     'url':'https://shamshorses.com/','name':business_name,
                     'publisher':{'@id':'https://shamshorses.com/#organization'}},
                    {'@type':'Organization','@id':'https://shamshorses.com/#organization',
                     'name':business_name,'url':'https://shamshorses.com/'}]}
                schema=json.dumps(structured,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
                seo='<link rel="canonical" href="https://shamshorses.com/"><meta property="og:url" content="https://shamshorses.com/">'+ '<script type="application/ld+json">'+schema+'</script>'
                return self.send_body(page.replace('</head>',seo+'</head>',1))
            if path=='/admin/login' or path=='/admin' and not self.user(db)[0] or path=='/setup':
                if not one(db,'SELECT id FROM users LIMIT 1'):
                    if path=='/admin/login': return self.redirect('/setup')
                    # Prevent a stranger from claiming the first admin account on a public deployment.
                    token=os.getenv('SHAMS_SETUP_TOKEN','').strip()
                    if os.getenv('SHAMS_HOST','127.0.0.1') not in ('127.0.0.1','localhost') and len(token)<16:
                        return self.fail('Setup is disabled until SHAMS_SETUP_TOKEN is configured (16+ characters).',503)
                    secret_field=field('setup_token','كود تفعيل المدير من Render',type='password',attrs='required autocomplete="off"') if token else ''
                    return self.send_body(html_page('الإعداد الأول',f'''<div class="auth-wrapper"><img class="auth-logo" src="/assets/shams-logo.jpg"><h1>تجهيز لوحة تحكم Shams Horses</h1><p>أول مرة؟ أنشئ حساب المسؤول. هذه الصفحة تغلق تلقائياً بعد إنشاء الحساب.</p><form method="post" action="/setup">{secret_field}{field('username','اسم المستخدم','admin',attrs='required minlength="3"')}{field('password','كلمة مرور قوية (12 حرف على الأقل)',type='password',attrs='required minlength="12"')}{field('repeat','تأكيد كلمة المرور',type='password',attrs='required minlength="12"')}{save_button('إنشاء الحساب')}</form></div>'''))
                return self.send_body(html_page('دخول الإدارة',f'''<div class="auth-wrapper"><img class="auth-logo" src="/assets/shams-logo.jpg"><h1>تسجيل الدخول</h1><p>لوحة تحكم Shams Horses</p><form action="/admin/login" method="post">{field('username','اسم المستخدم',attrs='required autocomplete="username"')}{field('password','كلمة المرور',type='password',attrs='required autocomplete="current-password"')}{save_button('دخول لوحة التحكم')}</form><a href="/">العودة للموقع</a></div>'''))
            user,token=self.user(db)
            if path.startswith('/admin'):
                if not user: return self.redirect('/admin/login')
                csrf=user['csrf']; success=q.get('ok')=='1'
                if path=='/admin': return self.send_body(admin_dashboard(db,csrf))
                if path=='/admin/settings': return self.send_body(admin_settings(db,csrf))
                if path=='/admin/texts': return self.send_body(admin_texts(db,csrf))
                if path=='/admin/tours': return self.send_body(admin_tours(db,csrf))
                if path=='/admin/tour': return self.send_body(admin_tour(db,csrf,int(q.get('id','0') or 0)))
                if path=='/admin/package': return self.send_body(admin_package(db,csrf,int(q.get('tour','0') or 0),int(q.get('id','0') or 0)))
                if path=='/admin/photos': return self.send_body(admin_photos(db,csrf))
                if path=='/admin/reels': return self.send_body(admin_reels(db,csrf,int(q.get('tour','0') or 0)))
                if path=='/admin/faqs': return self.send_body(admin_faqs(db,csrf))
                if path=='/admin/bookings': return self.send_body(admin_bookings(db,csrf))
                if path=='/admin/messages': return self.send_body(admin_messages(db,csrf))
                if path=='/admin/security': return self.send_body(admin_security(db,csrf))
            if path=='/booking/success':
                return self.booking_success(db,q)
            self.fail('Page not found',404)
    def do_POST(self):
        try: self._post()
        except (ValueError,sqlite3.IntegrityError) as exc: self.fail(str(exc),400)
        except PG_INTEGRITY_ERROR as exc: self.fail('Database integrity constraint error',400)
        except Exception as exc:
            traceback.print_exc();self.fail(str(exc) if os.getenv('SHAMS_DEBUG')=='1' else 'Something went wrong',500)
    def _post(self):
        path=urlparse(self.path).path
        form,files=self.read_form()
        with connect() as db:
            if path=='/setup':
                if one(db,'SELECT id FROM users LIMIT 1'): return self.fail('Admin account already exists',403)
                setup_token=os.getenv('SHAMS_SETUP_TOKEN','').strip()
                if os.getenv('SHAMS_HOST','127.0.0.1') not in ('127.0.0.1','localhost') and len(setup_token)<16:
                    return self.fail('Setup disabled without SHAMS_SETUP_TOKEN',503)
                if setup_token and not hmac.compare_digest(form.get('setup_token',''), setup_token):
                    return self.fail('Invalid setup token',403)
                user=form.get('username','').strip(); pw=form.get('password','')
                if len(user)<3 or len(pw)<12 or pw!=form.get('repeat'): raise ValueError('Username must be at least 3 chars and passwords must match and contain at least 12 chars')
                salt=secrets.token_hex(16)
                db.execute('INSERT INTO users(username,salt,digest,created_at) VALUES(?,?,?,?)',(user,salt,hash_password(pw,salt),dt.datetime.now(dt.timezone.utc).isoformat()))
                return self.redirect('/admin/login')
            if path=='/admin/login':
                ip=self.client_address[0];bad=FAILED_LOGINS.get(ip,(0,0))
                if bad[0]>=8 and time.time()-bad[1]<900: return self.fail('Too many attempts; retry later',429)
                user=one(db,'SELECT * FROM users WHERE username=?',(form.get('username',''),))
                pw=form.get('password','')
                if not user or not hmac.compare_digest(hash_password(pw,user['salt']),user['digest']):
                    FAILED_LOGINS[ip]=(bad[0]+1,time.time()); return self.fail('Invalid username or password',401)
                FAILED_LOGINS.pop(ip,None)
                tok=secrets.token_urlsafe(32)
                db.execute('DELETE FROM sessions WHERE expires<?',(int(time.time()),))
                db.execute('INSERT INTO sessions(hash,user_id,csrf,expires) VALUES(?,?,?,?)',(hashlib.sha256(tok.encode()).hexdigest(),user['id'],secrets.token_urlsafe(32),int(time.time())+604800))
                return self.redirect('/admin',{'Set-Cookie':self.session_cookie(tok)})
            if path=='/booking': return self.new_booking(db,form)
            if not path.startswith('/admin/'): return self.fail('Page not found',404)
            user,tok=self.user(db)
            if not user: return self.fail('Please log in again',401)
            if not hmac.compare_digest(str(form.get('csrf','')),user['csrf']): return self.fail('Invalid CSRF token',403)
            if path=='/admin/logout':
                db.execute('DELETE FROM sessions WHERE hash=?',(hashlib.sha256(tok.encode()).hexdigest(),))
                return self.redirect('/admin/login',{'Set-Cookie':self.session_cookie('',True)})
            if path=='/admin/settings':
                allow=['company_name','whatsapp','phone','contact_email','instagram','maps','location','currency_label','site_title','site_description','hero_image','about_image']
                for k in allow:
                    v=form.get(k,'').strip()[:600]
                    if k in ('hero_image','about_image') and v and not valid_img(v): raise ValueError('Invalid image path')
                    if k=='whatsapp':
                        v=re.sub(r'\D','',v)
                        if v and not 8<=len(v)<=16: raise ValueError('WhatsApp number must include country code')
                    if k in ('instagram','maps') and v and not v.startswith('https://'): raise ValueError('Links must start with https://')
                    db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',(k,v))
                for k in ('experiences_enabled','gallery_enabled','reels_enabled','faqs_enabled','booking_enabled'):
                    db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',(k,str(boolval(form,k))))
                if 'logo_file' in files:
                    img=store_image(files['logo_file'])
                    db.execute("UPDATE settings SET value=? WHERE key='logo'",(img,))
                return self.redirect('/admin/settings?ok=1')
            if path=='/admin/texts':
                for key in PAGE_TEXTS:
                    if not any(key+'_'+lang in form for lang in LANGS): continue
                    old=one(db,'SELECT en,ar,ru FROM texts WHERE key=?',(key,))
                    vals=[form.get(key+'_'+lang,old[lang])[:3000] for lang in LANGS]
                    db.execute('UPDATE texts SET en=?,ar=?,ru=? WHERE key=?',(*vals,key))
                return self.redirect('/admin/texts?ok=1')
            if path=='/admin/tour/save':
                id=int(form.get('id','0') or 0)
                slug=re.sub(r'[^a-z0-9-]','-',form.get('slug','').lower()).strip('-') or 'ride-'+secrets.token_hex(4)
                vals=[form.get(f'{k}_{l}','').strip()[:4000] for k in ('title','desc','details') for l in LANGS]
                cover=form.get('cover','')
                if cover and not valid_img(cover) and not cover.startswith('https://images.unsplash.com/'): raise ValueError('Invalid photo')
                if 'cover_file' in files: cover=store_image(files['cover_file'])
                args=(slug,*vals,cover,boolval(form,'active'),int(form.get('sort','0') or 0))
                if id:
                    db.execute('''UPDATE tours SET slug=?,title_en=?,title_ar=?,title_ru=?,desc_en=?,desc_ar=?,desc_ru=?,details_en=?,details_ar=?,details_ru=?,cover=?,active=?,sort=? WHERE id=?''',(*args,id))
                else:
                    c=db.execute('''INSERT INTO tours(slug,title_en,title_ar,title_ru,desc_en,desc_ar,desc_ru,details_en,details_ar,details_ru,cover,active,sort) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',args);id=c.lastrowid
                return self.redirect('/admin/tour?id='+str(id))
            if path=='/admin/tour/delete':
                db.execute('DELETE FROM tours WHERE id=?',(int(form.get('id','0')),));return self.redirect('/admin/tours?ok=1')
            if path=='/admin/package/save':
                id=int(form.get('id','0') or 0);tid=int(form.get('tour_id','0') or 0)
                price=form.get('price','').strip().replace(',','.')
                if price and not re.fullmatch(r'\d{1,7}(?:\.\d{1,2})?',price): raise ValueError('Price must be a positive number')
                currency=form.get('currency','GBP')
                if currency not in ('GBP','USD','EUR','EGP'): raise ValueError('Invalid currency')
                vals=(*[form.get('label_'+l,'').strip()[:130] for l in LANGS],price,currency,boolval(form,'active'),int(form.get('sort','0') or 0))
                if id: db.execute('UPDATE packages SET label_en=?,label_ar=?,label_ru=?,price=?,currency=?,active=?,sort=? WHERE id=? AND tour_id=?',(*vals,id,tid))
                else: db.execute('INSERT INTO packages(tour_id,label_en,label_ar,label_ru,price,currency,active,sort) VALUES(?,?,?,?,?,?,?,?)',(tid,*vals))
                return self.redirect('/admin/tour?id='+str(tid))
            if path=='/admin/package/delete':
                tid=int(form.get('tour_id','0'));db.execute('DELETE FROM packages WHERE id=? AND tour_id=?',(int(form.get('id','0')),tid));return self.redirect('/admin/tour?id='+str(tid))
            if path=='/admin/photo/add':
                if 'photo_file' not in files: raise ValueError('Choose an image first')
                img=store_image(files['photo_file'])
                vals=[form.get('caption_'+l,'').strip()[:250] for l in LANGS]
                db.execute('INSERT INTO photos(path,caption_en,caption_ar,caption_ru) VALUES(?,?,?,?)',(img,*vals))
                return self.redirect('/admin/photos?ok=1')
            if path=='/admin/photo/save':
                vals=[form.get('caption_'+l,'').strip()[:250] for l in LANGS]
                db.execute('UPDATE photos SET caption_en=?,caption_ar=?,caption_ru=?,sort=?,active=? WHERE id=?',(*vals,int(form.get('sort','0') or 0),boolval(form,'active'),int(form.get('id','0'))))
                return self.redirect('/admin/photos?ok=1')
            if path=='/admin/photo/delete':
                db.execute('DELETE FROM photos WHERE id=?',(int(form.get('id','0')),));return self.redirect('/admin/photos?ok=1')
            if path=='/admin/reel/save':
                rid=int(form.get('id','0') or 0)
                tid=int(form.get('tour_id','0') or 0)
                if not one(db,'SELECT id FROM tours WHERE id=?',(tid,)): raise ValueError('اختر رحلة صحيحة')
                typ=form.get('source_type','upload')
                if typ not in ('upload','instagram','youtube'): raise ValueError('نوع فيديو غير مدعوم')
                old=one(db,'SELECT * FROM reels WHERE id=?',(rid,)) if rid else None
                if rid and not old: raise ValueError('الريل مش موجود')
                if typ=='upload':
                    source=store_video(files['video_file']) if 'video_file' in files else (old['source'] if old and old['source_type']=='upload' else '')
                    if not source: raise ValueError('ارفع فيديو MP4 أو WebM الأول')
                else:
                    source=normalize_reel_link(typ,form.get('source_url','') or (old['source'] if old and old['source_type']==typ else ''))
                poster=form.get('poster','').strip()
                if poster and not valid_img(poster): raise ValueError('صورة غلاف غير صحيحة')
                if 'poster_file' in files: poster=store_image(files['poster_file'])
                titles=[form.get('title_'+l,'').strip()[:150] for l in LANGS]
                sort=int(form.get('sort','0') or 0)
                active=boolval(form,'active')
                if rid:
                    db.execute('UPDATE reels SET tour_id=?,source_type=?,source=?,poster=?,title_en=?,title_ar=?,title_ru=?,sort=?,active=? WHERE id=?',
                               (tid,typ,source,poster,*titles,sort,active,rid))
                else:
                    db.execute('INSERT INTO reels(tour_id,source_type,source,poster,title_en,title_ar,title_ru,sort,active) VALUES(?,?,?,?,?,?,?,?,?)',
                               (tid,typ,source,poster,*titles,sort,active))
                return self.redirect('/admin/reels?tour='+str(tid)+'&ok=1')
            if path=='/admin/reel/delete':
                rid=int(form.get('id','0') or 0)
                db.execute('DELETE FROM reels WHERE id=?',(rid,))
                # Keep uploads on disk when deleting to avoid invalidating cached URLs or other references.
                return self.redirect('/admin/reels?ok=1')
            if path=='/admin/faq/save':
                id=int(form.get('id','0') or 0);vals=[form.get(k+'_'+l,'').strip()[:1000] for k in ('question','answer') for l in LANGS]
                vals.extend((boolval(form,'active'),int(form.get('sort','0') or 0)))
                if id: db.execute('UPDATE faqs SET question_en=?,question_ar=?,question_ru=?,answer_en=?,answer_ar=?,answer_ru=?,active=?,sort=? WHERE id=?',(*vals,id))
                else: db.execute('INSERT INTO faqs(question_en,question_ar,question_ru,answer_en,answer_ar,answer_ru,active,sort) VALUES(?,?,?,?,?,?,?,?)',vals)
                return self.redirect('/admin/faqs?ok=1')
            if path=='/admin/faq/delete':
                db.execute('DELETE FROM faqs WHERE id=?',(int(form.get('id','0')),));return self.redirect('/admin/faqs?ok=1')
            if path=='/admin/messages':
                for lang in LANGS:
                    v=form.get('booking_message_'+lang,'').strip()
                    if not v or '{details}' not in v or len(v)>3500:
                        raise ValueError('اكتب رسالة لكل لغة لا تزيد عن 3500 حرف وتحتوي على {details}')
                    db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',('booking_message_'+lang,v))
                return self.redirect('/admin/messages?ok=1')
            if path=='/admin/booking/status':
                status=form.get('status','')
                if status not in ('new','contacted','confirmed','cancelled'): raise ValueError('Invalid booking status')
                db.execute('UPDATE bookings SET status=? WHERE id=?',(status,int(form.get('id','0'))));return self.redirect('/admin/bookings?ok=1')
            if path=='/admin/security':
                old=form.get('old','');new=form.get('new','')
                u=one(db,'SELECT * FROM users WHERE id=?',(user['id'],))
                if not hmac.compare_digest(hash_password(old,u['salt']),u['digest']): raise ValueError('Current password is incorrect')
                if len(new)<12: raise ValueError('Use at least 12 characters')
                salt=secrets.token_hex(16)
                db.execute('UPDATE users SET salt=?,digest=? WHERE id=?',(salt,hash_password(new,salt),user['id']))
                db.execute('DELETE FROM sessions WHERE user_id=? AND hash!=?',(user['id'],hashlib.sha256(tok.encode()).hexdigest()))
                return self.redirect('/admin/security?ok=1')
            return self.fail('Unknown action',404)
    def new_booking(self,db,f):
        s=settings(db)
        if s['booking_enabled']!='1': return self.fail('Booking is currently unavailable',403)
        ip=self.client_address[0]
        entries=[t for t in BOOKING_LOG.get(ip,[]) if t>time.time()-3600]
        if len(entries)>=12: return self.fail('Too many booking attempts. Contact our team instead.',429)
        if f.get('website','').strip(): return self.redirect('/#booking')
        name=f.get('customer_name','').strip()[:100]
        contact=f.get('contact','').strip()[:70]
        hotel=f.get('hotel','').strip()[:160]
        date=f.get('date','')[:10]
        clock=f.get('time','')[:5]
        experience=f.get('experience','beginner')
        riders=int(f.get('riders','1') or 1)
        tid=int(f.get('tour_id','0') or 0);pid=int(f.get('package_id','0') or 0)
        notes=f.get('notes','').strip()[:1000]
        if not (2<=len(name)<=100 and 5<=len(contact)<=70 and 1<=riders<=30 and experience in ('beginner','experienced','mixed')): raise ValueError('Please fill all required booking fields')
        try: d=dt.date.fromisoformat(date)
        except (TypeError,ValueError): raise ValueError('Choose a valid date')
        if d<dt.date.today() or d>dt.date.today()+dt.timedelta(days=550): raise ValueError('Booking date is outside accepted range')
        if clock and not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',clock): raise ValueError('Invalid time')
        if not one(db,'SELECT id FROM tours WHERE id=? AND active=1',(tid,)): raise ValueError('Please choose a valid ride')
        if pid and not one(db,'SELECT id FROM packages WHERE id=? AND tour_id=? AND active=1',(pid,tid)): raise ValueError('Invalid price option')
        lang=f.get('lang','en') if f.get('lang','en') in LANGS else 'en'
        cursor=db.execute('INSERT INTO bookings(customer_name,contact,hotel,date,time,riders,experience,tour_id,package_id,notes,lang) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(name,contact,hotel,date,clock,riders,experience,tid,pid or None,notes,lang))
        BOOKING_LOG[ip]=entries+[time.time()]
        # Redirection key is random and only used for a one-time success view; it is not a booking access token.
        return self.redirect('/booking/success?ref='+str(cursor.lastrowid)+'&lang='+quote(f.get('lang','en')))
    def booking_success(self,db,q):
        s=settings(db)
        language=q.get('lang','en');language=language if language in LANGS else 'en'
        ref=int(q.get('ref','0') or 0)
        # Do not display customer data on a predictable confirmation URL.
        translations={
          'en':('Request received','Thank you! Your booking enquiry is recorded. Our team will contact you to confirm availability and the final price.','Chat with us on WhatsApp','Back to website'),
          'ar':('استلمنا طلبك','شكراً ليك! طلب الحجز اتسجّل، والفريق هيتواصل معاك لتأكيد التوفر والسعر النهائي.','كلمنا على واتساب','العودة للموقع'),
          'ru':('Заявка получена','Спасибо! Ваша заявка получена. Мы свяжемся с вами и подтвердим детали и цену.','Напишите нам в WhatsApp','Вернуться на сайт')}
        title,body,wt,back=translations[language]
        num=re.sub(r'\D','',s.get('whatsapp',''))
        wa=f'<a class="btn primary" rel="noopener" target="_blank" href="https://wa.me/{num}?text={quote("Hello Shams Horses! I have just submitted booking enquiry #"+str(ref))}">{E(wt)} ↗</a>' if num else ''
        htmlval=f'''<!DOCTYPE html><html lang="{language}" dir="{'rtl' if language=='ar' else 'ltr'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(title)} — Shams Horses</title><link rel="stylesheet" href="/assets/admin.css"></head><body class="admin-body"><div class="auth-wrapper success"><img class="auth-logo" src="{E(s['logo'])}"><span class="okmark">✓</span><h1>{E(title)}</h1><p>{E(body)}</p><p><b>#{ref}</b></p>{wa}<a class="return-link" href="/">{E(back)} ↗</a></div></body></html>'''
        return self.send_body(htmlval)


def run():
    initialize()
    host=os.getenv('SHAMS_HOST','127.0.0.1')
    port=int(os.getenv('PORT',os.getenv('SHAMS_PORT','8000')))
    print('SHAMS HORSES  •  Public: http://%s:%s  •  Admin: http://%s:%s/admin'%(host,port,host,port),flush=True)
    ThreadingHTTPServer((host,port),App).serve_forever()
if __name__=='__main__': run()
