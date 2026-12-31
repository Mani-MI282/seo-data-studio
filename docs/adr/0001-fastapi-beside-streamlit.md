# ADR-0001: FastAPI کنار Streamlit

- وضعیت: superseded by ADR-0002 (API حذف شد)
- تاریخ: 2026-12-29

## زمینه
نیاز به API برای اتوماسیون و CLI، در حالی که UI فعلی Streamlit است.

## تصمیم
هسته داده در `services/` و `domain/`؛ UI با Streamlit؛ API با FastAPI روی همان SQLite تا اطلاع بعدی.

## پیامدها
- یک volume داده مشترک در Docker
- امکان مهاجرت تدریجی UI بدون از دست رفتن داده
