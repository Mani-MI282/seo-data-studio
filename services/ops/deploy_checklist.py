"""Pre-deploy SEO checklist — Pass/Fail items."""

from __future__ import annotations

DEFAULT_ITEMS = [
    {"id": "noindex_site", "label": "noindex سراسری روی پروداکشن نیست", "group": "index"},
    {"id": "robots", "label": "robots.txt مسدودکننده کل سایت نیست", "group": "index"},
    {"id": "home_200", "label": "صفحه اصلی ۲۰۰ می‌دهد", "group": "http"},
    {"id": "ssl", "label": "https و ریدایرکت http فعال است", "group": "http"},
    {"id": "canonical_domain", "label": "canonical به دامنه درست است نه staging", "group": "index"},
    {"id": "sitemap", "label": "sitemap در دسترس است", "group": "index"},
    {"id": "money_urls", "label": "۲–۳ URL پول‌ساز title و ۲۰۰ دارند", "group": "content"},
    {"id": "menu", "label": "منوی اصلی لینک شکسته ندارد", "group": "nav"},
    {"id": "auth", "label": "basic auth استیج روی پروداکشن نیست", "group": "ops"},
    {"id": "banner", "label": "بنر staging حذف شده", "group": "ops"},
]


def score(checks: dict[str, bool]) -> dict:
    total = len(DEFAULT_ITEMS)
    ok = sum(1 for i in DEFAULT_ITEMS if checks.get(i["id"]))
    pct = int(100 * ok / total) if total else 0
    return {"ok": ok, "total": total, "percent": pct, "pass": pct == 100}
