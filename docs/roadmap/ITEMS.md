# فهرست کامل پیشنهادها و وضعیت هرکدام

وضعیت‌ها:
- **انجام شد**: کد و تست در همین شاخه هست.
- **بخشی**: چیزی از قبل هست یا قسمتی انجام شده، ولی کامل نیست.
- **برنامه**: هنوز انجام نشده. فاز مربوط در `docs/ROADMAP.md` آمده است.
- **ابزار بیرونی**: نصب یا استفاده از ابزار خارجی است، نه کد پروژه. فقط در `docs/tools/` مستند می‌شود.

## الف) SEO فنی

| # | پیشنهاد | وضعیت | فاز / یادداشت |
|---|---------|-------|---------------|
| 1 | تولید `robots.txt` و `sitemap.xml` | برنامه | فاز ۱۱ |
| 2 | بررسی canonical (ناهماهنگی با URL) | **انجام شد** | `canonical_mismatch` |
| 3 | زنجیره redirect و گزارش 404/5xx | **انجام شد** | `redirect_chain` (۲ مرحله یا بیشتر)؛ 404/5xx از قبل در وضعیت‌ها |
| 4 | `hreflang` برای دوزبانه | **انجام شد** | `hreflang_return` (بازگشت متقابل و خودارجاع؛ فقط بین صفحات خزش‌شده) |
| 5 | Core Web Vitals از PageSpeed API | برنامه | فاز ۱۱ |
| 6 | تصاویر حجیم و پیشنهاد WebP/AVIF | برنامه | فاز ۶ |
| 7 | هدرهای امنیتی HSTS/CSP | **انجام شد** | `hsts_missing`، `csp_missing`، `xcto_missing` (فقط برای صفحاتی که هدر خوانده شده) |
| 8 | هشدار HTTP بدون redirect به HTTPS | برنامه | فاز ۶ |
| 9 | viewport و سازگاری موبایل | برنامه | فاز ۶ |
| 10 | اعتبارسنجی JSON-LD | بخشی | `schema_types` خوانده می‌شود؛ اعتبارسنجی فاز ۶ |

## ب) SEO روی صفحه

| # | پیشنهاد | وضعیت | فاز / یادداشت |
|---|---------|-------|---------------|
| 11 | طول title و meta (بازه ۵۰–۶۰ و ۱۲۰–۱۶۰) | **انجام شد** | `domain/onpage_checks.py` |
| 12 | بیش از یک H1 | **انجام شد** | `h1_count` در خزشگر و `h1_multiple` |
| 13 | تصویر بدون alt | **انجام شد** | `images_no_alt` در خزشگر؛ برای داده‌های قدیمی باید دوباره خزش شود |
| 14 | صفحات یتیم | **انجام شد** | `orphan_pages` (لینک داخلی از صفحه دیگر؛ لینک به خود صفحه حساب نمی‌شود) |
| 15 | تحلیل anchor text | برنامه | فاز ۶ |
| 16 | TF-IDF کلمات کلیدی | برنامه | فاز ۷ |
| 17 | محتوای نزدیک به تکراری (MinHash) | برنامه | فاز ۶ |
| 18 | امتیاز خوانایی فارسی | برنامه | فاز ۶ |
| 19 | Open Graph و Twitter Card | **انجام شد** | `og_missing`، `twitter_missing` |
| 20 | Breadcrumb schema | **انجام شد** | `breadcrumb_missing` (صفحات عمیق، نه صفحه اصلی) |

## ج) داده و کلمات کلیدی

| # | پیشنهاد | وضعیت | فاز / یادداشت |
|---|---------|-------|---------------|
| 21 | داده کلیک و impression از Search Console | برنامه | فاز ۷ |
| 22 | داده ترافیک از GA4 | برنامه | فاز ۷ |
| 23 | روند جستجو با Google Trends | برنامه | فاز ۷ (pytrends غیررسمی است) |
| 24 | خوشه‌بندی کلمات کلیدی | برنامه | فاز ۷ (TF-IDF و K-means؛ برای فارسی sentence-transformers) |
| 25 | تحلیل فاصله محتوا | برنامه | فاز ۷ |

## د) برنامه‌نویسی و کیفیت

| # | پیشنهاد | وضعیت | فاز / یادداشت |
|---|---------|-------|---------------|
| 26 | Playwright برای JS و بستن درست مرورگر | بخشی | `render_js` هست؛ بستن در خطا فاز ۱۱ |
| 27 | کش خزش با ETag و If-Modified-Since | برنامه | فاز ۱۱ |
| 28 | رعایت robots.txt و نرخ درخواست | بخشی | رعایت robots و تأخیر از قبل هست؛ نرخ سراسری در BACKLOG |
| 29 | تنظیمات با pydantic-settings | برنامه | فاز ۱۰ |
| 30 | Migration با Alembic | برنامه | فاز ۱۰ |
| 31 | لاگ ساختاریافته با structlog | برنامه | فاز ۱۰ (در requirements-optional است) |
| 32 | نسخه‌بندی API (`/api/v1`) | حذف‌شده | API حذف شد (ADR-0002) |
| 33 | صف کار با RQ یا APScheduler | برنامه | فاز ۱۱ (Redis در BACKLOG) |
| 34 | تست property-based با Hypothesis | برنامه | برای parser ها؛ hypothesis در requirements-dev است |
| 35 | تست بار با Locust | برنامه | فاز ۱۰ (روی Streamlit؛ API حذف شد) |

## ه) عملیات و تجربه توسعه

| # | پیشنهاد | وضعیت | فاز / یادداشت |
|---|---------|-------|---------------|
| 36 | تست دود Streamlit در CI | بخشی | `tests/test_ui_nav.py` و AppTest هست؛ اجرای سرتاسری فاز ۱۰ |
| 37 | گزارش خطا با Sentry | برنامه | فاز ۱۰ |
| 38 | مانیتور آپتایم با Uptime Kuma | ابزار بیرونی | روی سرور خودت |
| 39 | خروجی Excel/CSV | **انجام شد** | از قبل در export؛ Google Sheets فاز ۱۰ |
| 40 | داشبورد Plotly | برنامه | فاز ۱۲ |

## طراحی سایت (ابزار بیرونی، فقط مستند)

Figma، Penpot، Coolors، Google Fonts، WebAIM Contrast Checker، axe DevTools، Pa11y، Tailwind، shadcn/ui، Storybook، Iconify، Lucide، Stylelint، Squoosh، Chrome DevTools، Playwright (برای visual regression) و Can I use.
فهرست کامل با توضیح در `docs/tools/design-tools.md` است.

## ماشین لرنینگ و جنگو (یادگیری، فقط مستند)

Python tooling (uv، Ruff، pytest، mypy)، Jupyter و Colab و Kaggle، NumPy/pandas/Polars، Matplotlib/Seaborn/Plotly، scikit-learn، PyTorch، Hugging Face، Optuna، SHAP، MLflow، DVC؛ و Django، DRF، django-debug-toolbar، django-extensions، pytest-django، django-environ، Celery.
منابع یادگیری: Django Girls، مستندات رسمی جنگو، Kaggle Learn، fast.ai، Hugging Face Course و Kaggle Competitions.
این موارد برای یادگیری خودت هستند و پروژه را تغییر نمی‌دهند. تنها استثنا: موارد ۲۴ و ۲۶ از ماشین لرنینگ که ممکن است در پروژه استفاده شوند (فاز ۷).

## یادداشت
- جدول‌های بالا از درخواست کاربر در این گفتگو گرفته شده‌اند. اگر موردی تغییر کرد، همین فایل به‌روز شود.
- هیچ مورد «انجام شد» بدون تست نیست. تست‌ها در `tests/test_onpage_checks.py` هستند.
