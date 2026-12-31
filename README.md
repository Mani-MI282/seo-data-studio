# SEO Data Studio

ابزار تحلیل سئو برای تیم‌های کوچک و کارشناسان: خزش سایت، بررسی on-page، تحلیل لینک‌ها، ثبت تصمیم‌ها و تسک‌ها، و خروجی Excel/Word/CSV. رابط کاربری با Streamlit ساخته شده و داده‌ها در SQLite محلی ذخیره می‌شوند.

## قابلیت‌ها

- **خزش سایت** با robots.txt، sitemap، محدودیت عمق و تعداد صفحه، و اجرای پس‌زمینه با نمایش وضعیت زنده.
- **بررسی on-page**: طول title و meta، H1، canonical، hreflang (از جمله بازگشت لینک)، صفحات یتیم، تصاویر بدون alt، Open Graph، هدرهای امنیتی و زنجیره ریدایرکت.
- **ورود داده**: خروجی Screaming Frog و فایل‌های Excel/CSV، با تشخیص کدگذاری فارسی (cp1256 و UTF-8).
- **تصمیم و تسک**: ثبت تسک، یادداشت، تست و قانون، و جست‌وجوی سراسری در پروژه.
- **مقایسه خزش‌ها** و نقشه پول (money map) برای صفحات کلیدی.
- **خروجی**: Excel، Word و CSV، و بسته RAG برای استفاده در ابزارهای هوش مصنوعی.
- **زمان‌بندی خزش** و اعلان‌های داخلی.
- **CLI**: `health`، `projects`، `backup` و `tickets`.

هسته برنامه بدون کلید AI کار می‌کند. کلید OpenAI اختیاری است، فقط در session مرورگر نگه داشته می‌شود و هیچ‌وقت در Git ذخیره نمی‌شود.

## اجرای سریع

### با Docker (پیشنهادی)

```bash
docker compose up --build
```

برنامه روی <http://127.0.0.1:8502> در دسترس است. پورت فقط روی loopback منتشر می‌شود. داده‌ها در volume با نام `studio_data` (مسیر `/app/data` داخل کانتینر) ذخیره می‌شوند.

برای Redis (اختیاری):

```bash
docker compose --profile with-redis up --build
```

### به‌صورت محلی

نیاز به Python 3.12 دارد.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
make studio          # streamlit run app.py
```

## ساختار پروژه

| مسیر | محتوا |
|---|---|
| `app.py` | ورودی Streamlit |
| `domain/` | منطق دامنه سئو، بدون UI و بدون I/O |
| `services/` | دیتابیس، ورود داده، خروجی، زمان‌بندی، اعلان، RAG و ابزارهای عملیاتی |
| `crawler/` | موتور خزش و worker پس‌زمینه |
| `ui/` | تم، ناوبری و layout |
| `tests/` | تست‌های واحد، یکپارچه و end-to-end محلی |
| `docs/` | معماری، ADRها، نقشه راه و ابزارها |

جزئیات بیشتر در [`docs/architecture/STRUCTURE.md`](docs/architecture/STRUCTURE.md) و [`docs/ROADMAP.md`](docs/ROADMAP.md).

## تنظیمات

| متغیر | پیش‌فرض | توضیح |
|---|---|---|
| `SEO_STUDIO_DATA_DIR` | `<repo>/data` | مسیر داده‌ها: دیتابیس `studio.sqlite3`، jobها و خروجی‌ها |
| `REDIS_URL` | خالی | آدرس Redis در صورت استفاده از profile `with-redis` |

## توسعه و تست

```bash
make install-dev     # ابزارهای توسعه
make test            # pytest tests/
ruff check .         # lint
black --check .      # قالب‌بندی
```

تست‌های end-to-end یک سایت محلی را می‌خزند و برای این کار فقط در تست، آدرس‌های loopback مجاز می‌شوند. در اجرای عادی برنامه، آدرس‌های داخلی و غیرعمومی رد می‌شوند (محافظت SSRF در `services/url_guard.py`).

## امنیت

- Streamlit احراز هویت ندارد. برنامه را فقط روی شبکه مطمئن یا پشت یک reverse proxy با احراز هویت منتشر کنید.
- کانتینر با کاربر غیر root اجرا می‌شود.
- اسکن امنیتی در CI (bandit، pip-audit، Trivy، Gitleaks) اجرا می‌شود.

## مشارکت

تغییرات را روی شاخه جداگانه انجام دهید و قبل از PR، `pytest`، `ruff` و `black --check` را اجرا کنید. تصمیم‌های معماری در `docs/adr/` ثبت می‌شوند.
