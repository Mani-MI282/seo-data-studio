# SEO Data Studio

**SEO Intelligence & Analytics Platform**

نرم‌افزار حرفه‌ای تحلیل داده سئو، مدیریت پروژه، ورود داده، قوانین و گزارش — با رابط فارسی راست‌چین.

## نسخه فعلی: فاز ۱ (رابط حرفه‌ای)

- تم روشن / تاریک، فونت Vazirmatn، کارت‌ها و هدر یکپارچه
- منوی گروه‌بندی‌شده (فضای کاری · تحلیل · عملیات)
- داشبورد با متریک‌های واقعی از دیتابیس پروژه
- حفظ کامل امکانات هسته قبلی: ورود داده، تحلیل، مقایسه، قوانین، پرونده URL، تسک، گزارش، بکاپ

جزئیات نقشه راه: [`docs/ROADMAP.md`](docs/ROADMAP.md)

---

## اجرا با Docker (پیشنهادی — ویندوز / Docker Desktop / Kiri)

1. Docker Desktop را روشن کنید.
2. در پوشه پروژه (جایی که `compose.yml` است):

```powershell
docker compose up --build -d
```

3. مرورگر: [http://localhost:8502](http://localhost:8502)

```powershell
docker compose logs -f studio
docker compose down
```

- `down` داده را نگه می‌دارد (Volume `studio_data`).
- از `down -v` فقط وقتی قصد حذف کامل داده را دارید استفاده کنید.
- پورت فقط روی `127.0.0.1:8502` منتشر می‌شود.

### به‌روزرسانی از Git

```powershell
git pull
docker compose up --build -d
```

## اجرا بدون Docker

Python 3.12:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502
```

## ساختار

```
seo-data-studio/
├── app.py              # رابط Streamlit (فاز ۱)
├── db.py               # SQLite و لایه داده
├── ingest.py           # خواندن فایل و نگاشت ستون
├── analyze.py          # تحلیل GSC / crawl / broken / ...
├── export.py           # Excel / Word / CSV
├── ui/                 # تم، منو، هدر، کارت (فاز ۱)
│   ├── theme.py
│   ├── nav.py
│   └── layout.py
├── docs/ROADMAP.md
├── tests/
├── Dockerfile
├── compose.yml
└── requirements.txt
```

داده در `data/studio.sqlite3` (داخل Volume در Docker) ذخیره می‌شود و وارد Git نمی‌شود.

## امکانات فعال

| بخش | توضیح |
|-----|--------|
| پروژه‌ها | ایجاد و انتخاب؛ داده‌ها جدا |
| ورود داده | CSV / Excel / JSON / TXT + نگاشت ستون |
| تحلیل | GSC، خزش، لینک شکسته، بک‌لینک، GA4، لینک |
| مقایسه Snapshot | کلید مشترک؛ بدون ادعای رفع خودکار |
| موتور قوانین | شرط تک‌ستونه ذخیره‌شده |
| پرونده URL | جست‌وجوی URL در Snapshotها + یادداشت |
| وظایف / بریف / آزمایش / دانش | فرم ثبت + تغییر وضعیت |
| شبیه‌ساز CTR | سناریوهای رشد |
| گزارش | Excel راست‌چین، Word، CSV |
| بکاپ | دانلود فایل SQLite |
| خزشگر | اسکلت UI (موتور در فاز ۴) |

## تست

```powershell
docker compose run --rm studio pytest -q
```

یا محلی:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## محدودیت‌های فاز ۱

- خزش زنده هنوز پیاده نشده (فقط اسکلت صفحه).
- ویرایش/حذف پروژه، Hash فایل، الگوی نگاشت پایدار، جدول پیشرفته — فازهای ۲–۳.
- امتیاز سلامت، Kanban، گزارش PDF مدیریتی، Playwright — فازهای بعدی طبق Roadmap.
- برای استفاده چندکاربره روی شبکه عمومی، احراز هویت لازم است؛ فعلاً فقط localhost.

## امنیت

- `.env`، دیتابیس، و secrets وارد Git نمی‌شوند (`.gitignore`).
- ریپازیتوری را Private نگه دارید.
- پشتیبان SQLite شامل همه پروژه‌هاست؛ با احتیاط جابه‌جا کنید.

## ریپازیتوری

https://github.com/Mani-MI282/seo-data-studio  
شاخه اصلی: `main`
