# ساختار پروژه SEO Data Studio

```
seo-data-studio/
  app.py                 # ورودی Streamlit (UI)
  domain/                # منطق دامنه سئو (بدون UI)
    decisions.py
    scoring.py
    frog_import.py
    filters_tasks.py
    compare_crawl.py
    money_map.py
    war_log.py
    link_graph.py
  services/              # سرویس‌ها و زیرساخت
    db.py
    ingest.py
    analyze.py
    export.py
    post_crawl.py
    notifications.py
    notify_channels.py
    scheduler.py
    system_health.py
    ai_optional.py
    rag/
      rag_export.py
      rag_retrieve.py
      rag_vector.py
    ops/
      tickets.py
      deploy_checklist.py
      url_migration.py
      report_brief.py
  crawler/               # موتور خزش و worker
  ui/                    # تم، ناوبری، layout
  tests/
  data/                  # DB و job و export (حجم)
  docs/
```

فایل‌های ریشه مثل `db.py` فقط **shim** سازگاری هستند تا importهای قدیمی نشکنند.
