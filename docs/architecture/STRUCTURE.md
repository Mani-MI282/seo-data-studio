# ساختار پروژه SEO Data Studio

ماژول‌ها فقط با مسیر پکیج import می‌شوند (مثلاً `from services import db`). فایل‌های shim در ریشه وجود ندارند.

```
seo-data-studio/
  app.py                  # ورودی Streamlit (UI)
  cli.py                  # ابزار خط فرمان (Typer): health, projects, backup, tickets
  domain/                 # منطق دامنه سئو؛ بدون UI و بدون I/O
    onpage_checks.py      # بررسی‌های on-page (title/meta/H1/canonical/hreflang/...)
    scoring.py
    decisions.py
    frog_import.py
    filters_tasks.py
    compare_crawl.py
    money_map.py
    war_log.py
    link_graph.py
  services/               # سرویس‌ها و زیرساخت
    db.py                 # SQLite در data/studio.sqlite3
    paths.py              # DATA_DIR و مسیرهای پروژه
    url_guard.py          # رد کردن آدرس‌های غیرعمومی (SSRF)
    ingest.py
    analyze.py
    export.py
    post_crawl.py
    notifications.py
    notify_channels.py
    scheduler.py
    system_health.py
    ai_optional.py
    rag/                  # رکورد، بردار و بازیابی RAG
      rag_export.py
      rag_retrieve.py
      rag_vector.py
    ops/                  # ابزارهای عملیاتی
      tickets.py
      deploy_checklist.py
      url_migration.py
      report_brief.py
  crawler/                # موتور خزش و worker پس‌زمینه
    engine.py
    patterns.py
    worker.py
  ui/                     # تم، ناوبری و layout
    theme.py
    nav.py
    layout.py
    views/
  tests/
  data/                   # DB، job و export (در Git نیست)
  docs/
```
