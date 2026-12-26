<div align="center">

<img src="docs/assets/seo-data-studio.svg" alt="SEO Data Studio — SEO Intelligence Platform" width="100%">

# SEO Data Studio

**پلتفرم یکپارچه تحلیل داده، خزش و مدیریت عملیات سئو**

محیط فارسی و راست‌چین برای تبدیل داده‌های سئو به تحلیل، گزارش و اقدام اجرایی.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Deployment-Docker-2496ED?logo=docker&logoColor=white)
![Redis](https://img.shields.io/badge/Queue-Redis%20optional-DC382D?logo=redis&logoColor=white)
![RTL](https://img.shields.io/badge/Language-Persian%20%2F%20RTL-8B5CF6)

[شروع سریع](#شروع-سریع) · [امکانات](#امکانات-محصول) · [معماری](#معماری) · [نقشه راه](docs/ROADMAP.md)

</div>

---

## معرفی

SEO Data Studio یک ابزار محلی و پروژه‌محور برای مدیریت چرخه تحلیل سئو است؛ از ورود فایل و خزش سایت تا تحلیل، امتیاز سلامت، مدیریت وظایف و تهیه گزارش مدیریتی. رابط کاربری با Streamlit و طراحی فارسی RTL ساخته شده و تم روشن و تیره دارد.

## فناوری‌های استفاده‌شده

| فناوری | نقش در پروژه |
| --- | --- |
| Python 3.12 | هسته پردازش و منطق برنامه |
| Streamlit | رابط گرافیکی و داشبورد |
| pandas | پردازش و تحلیل داده‌های جدولی |
| SQLite | ذخیره پروژه‌ها و داده‌ها |
| BeautifulSoup / lxml | پردازش HTML و استخراج داده |
| requests | ارتباط HTTP |
| openpyxl / xlrd | خواندن و پردازش Excel |
| python-docx | خروجی Word |
| Redis | صف اختیاری خزش |
| Docker Compose | اجرای محیط یکپارچه |
| pytest | تست خودکار |
| Playwright | گزینه اختیاری برای رندر مرورگر |

## معماری

```mermaid
flowchart TD
    U["کاربر / داشبورد فارسی"] --> UI["Streamlit UI"]
    UI --> P["مدیریت پروژه"]
    P --> I["ورود داده و Snapshot"]
    P --> C["Crawler / Worker"]
    C --> Q["صف محلی یا Redis"]
    C --> I
    I --> DB[("SQLite")]
    DB --> A["تحلیل و امتیاز سلامت"]
    A --> W["قوانین، وظایف و مقایسه"]
    A --> R["گزارش و بسته RAG"]
    W --> R
    R --> E["Excel / Word / CSV"]
```

## امکانات محصول

### فضای کاری و رابط کاربری
- داشبورد پروژه‌محور با کارت‌های آماری مبتنی بر داده
- منوی گروه‌بندی‌شده، هدر، تم روشن و تیره و رابط فارسی راست‌چین
- انتخاب پروژه، جست‌وجوی سراسری و اعلان‌های درون برنامه
- نمایش وضعیت عملیات خزش و دسترسی به تاریخچه

### ورود و مدیریت داده
- ورود CSV، Excel، JSON و TXT با نگاشت ستون‌ها
- نگهداری Snapshot برای مقایسه دوره‌ای
- جداسازی داده‌ها بر اساس پروژه
- پشتیبان‌گیری از پایگاه داده

### خزش سایت
- خزش در پس‌زمینه با Worker
- صف محلی یا Redis اختیاری
- تنظیم محدودیت صفحات، عمق، تأخیر و دامنه
- پشتیبانی از Sitemap و robots.txt
- وضعیت و پیشرفت Job، زمان‌بندی و اعلان

### تحلیل سئو
- تحلیل داده‌های GSC، GA4، خزش، لینک شکسته و بک‌لینک
- خلاصه گراف لینک داخلی و شناسایی اهداف و منابع مهم
- امتیاز سلامت سئو با پوشش داده و وضعیت «قابل ارزیابی نیست»
- مقایسه Snapshotها و پرونده URL
- موتور قوانین و شبیه‌ساز CTR

### عملیات و گزارش
- وظایف، یادداشت‌ها، بریف‌ها، آزمایش‌ها و بانک دانش
- گزارش‌های Excel، Word و CSV
- بسته‌های RAG و بازیابی محلی مبتنی بر Hash؛ گزینه Embedding با کلید کاربر
- اعلان و زمان‌بندی عملیات

## شروع سریع

### Docker (پیشنهادی)

Docker Desktop را اجرا کنید. در پوشه پروژه:

```powershell
docker compose up --build -d
```

سپس [http://localhost:8502](http://localhost:8502) را باز کنید.

```powershell
docker compose logs -f studio
docker compose down
```

داده‌ها در Volume با نام `studio_data` نگهداری می‌شوند. دستور `down` معمولی داده را حذف نمی‌کند؛ از `down -v` بدون پشتیبان استفاده نکنید.

### Redis اختیاری

```powershell
docker compose --profile with-redis up --build -d
```

برای استفاده از صف Redis، متغیر `REDIS_URL` را در محیط اجرا مطابق تنظیمات پروژه مقداردهی کنید؛ فعال‌کردن پروفایل به‌تنهایی به معنی فعال شدن صف نیست.

### اجرا بدون Docker

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502
```

### به‌روزرسانی

```powershell
git pull
docker compose up --build -d
```

## ساختار پروژه

```text
seo-data-studio/
├── app.py                 # رابط و مسیریابی Streamlit
├── db.py                  # پایگاه داده و پروژه‌ها
├── ingest.py              # ورود داده
├── analyze.py             # تحلیل داده
├── scoring.py             # امتیاز سلامت
├── link_graph.py          # خلاصه گراف لینک
├── compare_crawl.py       # مقایسه خزش
├── filters_tasks.py       # فیلترها و وظایف
├── export.py              # خروجی گزارش
├── rag_export.py          # خروجی بسته RAG
├── rag_retrieve.py        # بازیابی دانش
├── rag_vector.py          # بردارها
├── notifications.py       # اعلان‌ها
├── notify_channels.py     # کانال‌های اعلان
├── scheduler.py           # زمان‌بندی
├── crawler/               # موتور خزش و Worker
├── ui/                    # تم، چیدمان و ناوبری
├── docs/                  # مستندات و تصاویر SVG
├── tests/                 # تست‌ها
├── Dockerfile
├── compose.yml
└── requirements.txt
```

## تست

```powershell
docker compose run --rm studio pytest -q
```

یا در محیط مجازی:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## داده و نگهداری

- مسیر داده در محیط محلی: `data/`؛ پایگاه داده اصلی `data/studio.sqlite3`.
- در Docker، داده‌ها در Volume پروژه ذخیره می‌شوند.
- پیش از تغییر نسخه از داده‌ها پشتیبان تهیه کنید.
- اجرای پیش‌فرض روی localhost است؛ برای انتشار عمومی به احراز هویت و بررسی تنظیمات استقرار نیاز است.

## نقشه راه

برای وضعیت تفصیلی و برنامه توسعه به [docs/ROADMAP.md](docs/ROADMAP.md) مراجعه کنید. قابلیت‌های پیشرفته مانند داشبورد قابل جابه‌جایی، گزارش PDF و توسعه بیشتر موتور قوانین در مسیر توسعه قرار دارند؛ وجود ماژول به معنی تکمیل همه قابلیت‌های آن نیست.

---

<div align="center">

**SEO Data Studio** · Python · Streamlit · Docker

</div>
