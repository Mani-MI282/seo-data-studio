# SEO Data Studio

نرم‌افزار تحلیل سئو، خزش، ورود داده (از جمله Screaming Frog CSV)، تسک، گزارش و اتوماسیون ایمیلی.

## ساختار

- `domain/` — منطق سئو (امتیاز، قوانین، Frog، تصمیم هفته، …)
- `services/` — دیتابیس، ingest، export، post-crawl، ایمیل، RAG، ops
- `crawler/` — موتور خزش و worker
- `ui/` — تم و شِل
- `app.py` — رابط Streamlit
- shimهای ریشه فقط برای سازگاری import

جزئیات: `docs/architecture/STRUCTURE.md`

## اجرا

```bash
docker compose up -d --build
```

آدرس: http://localhost:8502

## نکات

- خروجی Frog باید **CSV/Excel** باشد نه `.dbseospider`
- اعلان: فقط ایمیل (تنظیمات → ایمیل ساده)

## API & CLI

```bash
# API (docs)
uvicorn api.main:app --reload --port 8000
# open http://127.0.0.1:8000/docs

# CLI
python cli.py health
python cli.py projects
python cli.py backup 1 -o backup.zip
python cli.py tickets 1 -o tickets.md
```

Bruno collection: `bruno/SEO-Data-Studio`
