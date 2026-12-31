# نقشه راه SEO Data Studio

این سند قابلیت‌های کامل محصول را فازبندی می‌کند. هر فاز باید قابل اجرا با Docker، دارای تست، و بدون شکستن امکانات قبلی باشد.

> فهرست کامل پیشنهادها (SEO، طراحی، ML و جنگو) با وضعیت هر مورد در [roadmap/ITEMS.md](roadmap/ITEMS.md) است.

## وضعیت فعلی (پس از فاز ۱)

| مورد | وضعیت |
|------|--------|
| رابط حرفه‌ای RTL + تم روشن/تاریک | ✅ |
| منوی گروه‌بندی‌شده + هدر | ✅ |
| داشبورد با کارت و داده واقعی | ✅ |
| مدیریت پروژه (ایجاد، ویرایش، آرشیو، حذف با تأیید) | ✅ (`services/projects.py`, `tests/test_projects.py`) |
| مرکز ورود داده | ✅ (هسته قبلی حفظ شد) |
| تحلیل / مقایسه / قوانین / پرونده URL | ✅ |
| وظایف / بریف / آزمایش / دانش | ✅ |
| گزارش Excel/Word/CSV + بکاپ SQLite | ✅ |
| اسکلت UI خزشگر | ✅ (موتور فاز ۴) |
| تنظیمات پایه | ✅ |

---

## فاز ۱ — رابط بصری و اسکلت محصول ✅
- بررسی کد فعلی
- سیستم طراحی (رنگ، فونت Vazirmatn، کارت، badge)
- منوی کناری گروه‌بندی‌شده
- هدر صفحه
- داشبورد با متریک‌های واقعی از DB
- اسکلت صفحات پروژه‌ها، خزشگر، تنظیمات
- حفظ تمام منطق قبلی
- README و Roadmap

## فاز ۲ — مدیریت پروژه‌ها و مرکز ورود داده
- ❌ فیلدهای کامل پروژه: نوع سایت، زبان و exclude ✅ (`services/projects.py`)؛ لوگو و آستانه‌ها ❌ هنوز نیست
- ✅ ویرایش / آرشیو / حذف با تأیید (نام دقیق پروژه) — `services/projects.py`, `tests/test_projects.py`
- ✅ تشخیص Encoding (UTF-8 و cp1256) و جداکننده — `services/ingest.py` (`_decode_text`, `read_file`)، `tests/test_hardening.py`
- ✅ Hash فایل تکراری و «ثبت دوباره» — `services/ingest.py` (`find_duplicate_snapshot`)، `tests/test_hardening.py`
- ✅ ذخیره الگوی نگاشت ستون به‌ازای پروژه — `services/projects.py` (`save_mapping`)، `tests/test_projects.py`
- ✅ تاریخچه ورود و حذف یک نوبت — `services/projects.py` (`list_imports`, `delete_snapshot`)
- ✅ پیش‌نمایش اعتبارسنجی و دانلود ردیف‌های ردشده — `services/ingest.py` (`split_rejected`)، `tests/test_projects.py`
- ✅ جلوگیری از پردازش دوباره در rerun — `app.py` (`ingest_saved_hashes`)

## فاز ۳ — جدول‌های حرفه‌ای
- ✅ فیلتر چندستونه (تا ۳ شرط، AND) — `domain/table_view.py`، `tests/test_table_view.py`
- ✅ ذخیره فیلتر به‌ازای پروژه و حذف آن — `services/projects.py` (`save_view`)، `tests/test_table_tools_ui.py`
- ✅ فیلتر آماده (کارت‌های خطا/بدون title/…) — `domain/filters_tasks.py` (از قبل)
- ✅ انتخاب ستون نمایش — `ui/views/table_tools.py`
- ✅ Freeze URL با `st.column_config(pinned=True)` — `ui/views/table_tools.py` (Streamlit 1.69 این گزینه را دارد)
- ✅ خروجی CSV/Excel همان ردیف‌های فیلترشده و ستون‌های انتخاب‌شده — `app.py` (جدول صفحات خزش)
- ❌ رنگ‌بندی شرطی: هنوز پیاده نشده
- ✅ جست‌وجوی داخل جدول — `domain/table_view.py` (`filter_rows`)
- ⚠️ ابزار جدول فعلاً فقط روی «جدول صفحات استخراج‌شده» خزش است؛ جدول‌های صفحه «تحلیل داده» هنوز از ابزار جدید استفاده نمی‌کنند

## فاز ۴ — خزشگر HTML
- ❌ httpx: موتور همچنان از `requests` استفاده می‌کند (`crawler/engine.py`)؛ تصمیم فعلی: تغییر کتابخانه لازم نیست
- ✅ BeautifulSoup + Sitemap (defusedxml) + لینک داخلی — `crawler/engine.py`
- ✅ robots.txt و Rate limit (`delay_seconds`) — `crawler/engine.py`
- ✅ 429 و Retry-After: صبر طبق هدر (ثانیه یا HTTP-date، سقف ۱۲۰ ثانیه)، یک تلاش مجدد — `crawler/engine.py` (`parse_retry_after`)، `tests/test_crawl_backoff.py`
- ✅ صف پردازش جدا از UI (worker پس‌زمینه) و لغو job — `crawler/worker.py` (`cancel_job`)
- ✅ ذخیره پیشرفت در `data/jobs/` و نمایش زنده
- ✅ مراحل واقعی job در JSON: `queue` → `fetch` → `parse` → `save` → `done` (یا `failed`) — `crawler/engine.py` (`on_stage`)، `crawler/worker.py`، `tests/test_job_stages.py`
- ℹ️ موتور HTTP همچنان `requests` است؛ httpx در این فاز عوض نشده

## فاز ۵ — خزش آزمایشی و استخراج اختصاصی
- ✅ خزش آزمایشی ۵ / ۱۰ / ۲۰ صفحه؛ یک job جدا با `trial: true` که قبل از خزش کامل بررسی می‌شود — `crawler/trial.py`، `app.py`، `tests/test_trial_and_patterns.py`
- ✅ الگوهای CSS و JSON-LD به‌ازای هر پروژه (جدول `records` با نوع `extract_pattern`) — `crawler/patterns.py`
- ✅ اعمال الگوهای پروژه روی یک HTML نمونه، بدون شبکه — تب «الگوی استخراج» در `app.py`، `tests/test_trial_and_patterns.py`
- ℹ️ XPath: `crawler/patterns.py` روش `xpath` را با lxml دارد و حذف نشده است. فقط روی HTML داخلی اجرا می‌شود و هیچ درخواست شبکه‌ای نمی‌زند. برای الگوهای ساده CSS پیشنهاد می‌شود.

## فاز ۶ — تحلیل فنی، محتوا، لینک داخلی، پرونده URL
- ماژول مسائل فنی با شدت و پیشنهاد
- تحلیل محتوا و شباهت
- گراف لینک (محدود برای سایت بزرگ)
- تب‌های کامل پرونده URL

## فاز ۷ — بک‌لینک و کلمات کلیدی
- ورود Semrush/Ahrefs
- خوشه‌بندی کلمات (فارسی)
- امتیاز ریسک شفاف و قابل تنظیم

## فاز ۸ — موتور قوانین و امتیاز سلامت
- ❌ Rule Engine چندشرطی: موتور فعلی در صفحه قوانین تک‌شرطی است (`app.py`، بخش `rules`)
- ✅ قوانین آماده که تسک با اولویت می‌سازند: خطای HTTP (بالا)، عنوان خالی (بالا)، محتوای نازک (متوسط) — `domain/rules.py`، `tests/test_rules_tasks.py`
- ✅ تسک تکراری برای همان URL و همان قانون ساخته نمی‌شود، حتی اگر عنوان تغییر کند — `domain/rules.py` (`rule_key`)
- ✅ امتیاز ۰–۱۰۰ با وزن هر بخش که در UI نمایش داده می‌شود — `domain/scoring.py`، `app.py`
- ❌ وزن‌های امتیاز قابل تنظیم نیستند؛ اعداد ثابت‌اند
- ✅ «قابل ارزیابی نیست» وقتی داده کافی نیست — `domain/scoring.py`، `domain/rules.py`

## فاز ۹ — وظایف، یادداشت، تگ، مقایسه دوره‌ای
- ❌ Kanban: عمداً ساخته نشده (طبق دستور؛ فقط جدول با فیلتر وضعیت)
- ✅ جلوگیری از وظیفه تکراری (URL + قانون) — فاز ۸، `domain/rules.py`
- ✅ یادداشت و تگ روی پروژه — `services/project_notes.py`، صفحه پروژه‌ها، `tests/test_project_notes.py`
- ✅ مقایسه خزش: URL جدید، URL حذف‌شده، تغییر title و status؛ فیلتر وضعیت روی جدول — `domain/compare_crawl.py`، `tests/test_crawl_compare_full.py`
- ✅ مقایسه پوشش‌آگاه (ستون url تکراری در خروجی رفع شد)

## فاز ۱۰ — گزارش‌ساز، بکاپ، تنظیمات پیشرفته
- ✅ گزارش کوتاه Word فارسی از آخرین خزش (URL، 4xx، تسک باز، امتیاز، ۵ اولویت) — `services/latest_report.py`، `tests/test_latest_report.py`
- ❌ PDF: ساخته نشده
- ✅ بکاپ ZIP پروژه شامل snapshotها به‌صورت JSON و CSV، رکوردها، نگاشت‌ها — `services/backup.py`
- ✅ بازیابی با تست در پایگاه موقت؛ ZIP نامعتبر یا فرمت ناشناخته قبل از هر نوشتنی رد می‌شود؛ پروژه موجود بازنویسی نمی‌شود — `tests/test_backup_restore.py` (7)
- ℹ️ Excel/CSV: خروجی‌های موجود در صفحه تحلیل‌ها هستند و در این مرحله دوباره بررسی نشده‌اند
- ❌ بکاپ کامل همه پروژه‌ها: هنوز بازیابی ندارد

## فاز ۱۱ — JS render، خزش افزایشی، زمان‌بندی
- Playwright اختیاری
- تشخیص تغییر با Hash / conditional request

## فاز ۱۲ — داشبورد شخصی‌سازی و AI اختیاری
- ❌ ویجت‌های قابل جابه‌جایی: ساخته نشده
- ✅ داشبورد فقط شاخص: تعداد URL، خطاهای 4xx، تسک باز، زمان آخرین خزش؛ بدون داده ساختگی (نبود خزش = «قابل ارزیابی نیست») — `domain/dashboard.py`، `app.py`، `tests/test_rag_and_dashboard.py`
- ✅ RAG بعد از هر خزش در `data/rag/<project_id>/chunks.jsonl` نوشته می‌شود؛ بدون کلید OpenAI با embedding محلی (`local_hash`) و بدون کرش — `services/rag/rag_export.py` (`rag_dir`)، `services/post_crawl.py`
- ❌ AI با کلید کاربر و تأیید صریح: این مرحله کامل بررسی نشده؛ کلید OpenAI فقط در session است و جریان تأیید صریح در UI هنوز به‌طور جداگانه تست نشده

---

## تصمیم معماری (فاز ۱)

**حفظ Streamlit** برای فازهای ۱ تا حدود ۷ به دلایل:
- هسته تحلیل و DB از قبل Python است
- زمان تحویل سریع‌تر برای UI حرفه‌ای
- Docker و Volume فعلی بدون تغییر اساسی

**محدودیت‌های شناخته‌شده Streamlit:**
- جدول پیشرفته (Ag-Grid مانند) محدود است → فاز ۳ ممکن است نیاز به `streamlit-aggrid` یا component سفارشی داشته باشد
- داشبورد drag-and-drop واقعی سخت است → فاز ۱۲
- خزش طولانی باید خارج از request UI اجرا شود → worker/queue از فاز ۴

**مسیر مهاجرت تدریجی (در صورت نیاز بعد از فاز ۷):**
- جدا کردن `core/` و `services/` از `app.py`
- (API حذف شد؛ اگر لازم شد، ADR جدید بنویس — ADR-0002)
- Frontend React در صورت نیاز به تعامل سنگین
- منطق Python و SQLite حفظ می‌شود؛ بازنویسی کامل انجام نمی‌شود

## معیار تحویل هر فاز
1. کار می‌کند و داده در DB می‌ماند (بعد از Refresh و Restart کانتینر)
2. Docker Compose بدون تغییر پورت/Volume اصلی
3. تست‌های قبلی + تست‌های جدید پاس می‌شوند
4. بدون دکمه نمایشی متصل به داده ساختگی در حالت عادی (Demo صریح جدا است)
5. README به‌روز
