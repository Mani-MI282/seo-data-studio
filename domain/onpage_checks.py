"""On-page SEO checks over a crawl snapshot (no UI, no I/O).

Each check reports how many HTML pages fail it and a sample of URLs.
A check whose column is missing from the snapshot is marked
``not_evaluable`` instead of being reported as passing or failing.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

TITLE_MIN = 50
TITLE_MAX = 60
META_MIN = 120
META_MAX = 160
SAMPLE = 20

_EMPTY = ("", "nan", "None")


def _text(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip().where(lambda s: ~s.isin(_EMPTY), "")


def _norm_url(url: str) -> str:
    """Compare URLs without fragment and without a trailing slash on the path."""
    from urllib.parse import urlsplit, urlunsplit

    if not url:
        return ""
    parts = urlsplit(url.strip())
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, parts.query, ""))


def _path_segments(url: str) -> int:
    from urllib.parse import urlsplit

    if not url:
        return 0
    return len([p for p in urlsplit(url).path.split("/") if p])


def _html_pages(df: pd.DataFrame) -> pd.DataFrame:
    """Only 2xx pages are checked; redirects and errors have no usable title or meta."""
    if "status" not in df.columns:
        return df
    st = pd.to_numeric(df["status"], errors="coerce")
    return df[(st >= 200) & (st < 300)]


def _result(code: str, label: str, severity: str, urls: pd.Series, total: int) -> dict[str, Any]:
    urls = [str(u) for u in urls.tolist()]
    return {
        "code": code,
        "label": label,
        "severity": severity,
        "count": len(urls),
        "total": total,
        "urls": urls[:SAMPLE],
        "status": "ok" if not urls else "issue",
    }


def _not_evaluable(code: str, label: str, reason: str) -> dict[str, Any]:
    return {
        "code": code,
        "label": label,
        "severity": "info",
        "count": None,
        "total": None,
        "urls": [],
        "status": "not_evaluable",
        "reason": reason,
    }


def analyze_onpage(
    df: pd.DataFrame | None,
    links_df: pd.DataFrame | None = None,
    start_url: str | None = None,
) -> dict[str, Any]:
    """Run all on-page checks. Returns {"checks": [...], "pages": n}.

    links_df is the crawl's link rows (source, target, type). Without it the orphan
    check is not_evaluable. start_url is the crawl's start page; when absent, the first
    row of the snapshot is taken to be the start page (the crawler records it first).
    """
    if df is None or len(df) == 0:
        return {"checks": [], "pages": 0}

    pages = _html_pages(df)
    total = len(pages)
    url_col = "url" if "url" in pages.columns else None
    checks: list[dict[str, Any]] = []

    def urls_of(mask: pd.Series) -> pd.Series:
        base = pages.loc[mask]
        if url_col:
            return base[url_col]
        return pd.Series(base.index.astype(str), index=base.index)

    # --- Title ---
    if "title" in pages.columns:
        t = _text(pages["title"])
        ln = t.str.len()
        checks.append(
            _result(
                "title_short",
                f"Title کوتاه‌تر از {TITLE_MIN} کاراکتر",
                "medium",
                urls_of((ln > 0) & (ln < TITLE_MIN)),
                total,
            )
        )
        checks.append(
            _result("title_long", f"Title بلندتر از {TITLE_MAX} کاراکتر", "low", urls_of(ln > TITLE_MAX), total)
        )
        checks.append(
            _result(
                "title_duplicate", "Title تکراری بین صفحات", "high", urls_of((ln > 0) & t.duplicated(keep=False)), total
            )
        )
    else:
        checks.append(_not_evaluable("title_short", f"Title کوتاه‌تر از {TITLE_MIN} کاراکتر", "ستون title در داده نیست"))

    # --- Meta description ---
    if "meta" in pages.columns:
        m = _text(pages["meta"])
        ln = m.str.len()
        checks.append(_result("meta_missing", "بدون meta description", "high", urls_of(ln == 0), total))
        checks.append(
            _result(
                "meta_short", f"Meta کوتاه‌تر از {META_MIN} کاراکتر", "low", urls_of((ln > 0) & (ln < META_MIN)), total
            )
        )
        checks.append(_result("meta_long", f"Meta بلندتر از {META_MAX} کاراکتر", "low", urls_of(ln > META_MAX), total))
        checks.append(
            _result(
                "meta_duplicate", "Meta تکراری بین صفحات", "medium", urls_of((ln > 0) & m.duplicated(keep=False)), total
            )
        )
    else:
        checks.append(_not_evaluable("meta_missing", "بدون meta description", "ستون meta در داده نیست"))

    # --- H1 count (needs the crawler's h1_count column) ---
    if "h1_count" in pages.columns:
        c = pd.to_numeric(pages["h1_count"], errors="coerce").fillna(0)
        checks.append(_result("h1_multiple", "بیش از یک H1 در صفحه", "medium", urls_of(c > 1), total))
    else:
        checks.append(_not_evaluable("h1_multiple", "بیش از یک H1 در صفحه", "ستون h1_count در داده نیست"))

    # --- Images without alt text ---
    if "images_no_alt" in pages.columns:
        na = pd.to_numeric(pages["images_no_alt"], errors="coerce").fillna(0)
        checks.append(_result("images_no_alt", "صفحه با تصویر بدون alt", "medium", urls_of(na > 0), total))
    else:
        checks.append(
            _not_evaluable(
                "images_no_alt", "صفحه با تصویر بدون alt", "ستون images_no_alt در داده نیست (خزش بدون استخراج تصویر)"
            )
        )

    # --- Canonical pointing away from the page itself ---
    if "canonical" in pages.columns:
        can = _text(pages["canonical"])
        own = pages["final_url"] if "final_url" in pages.columns else pages.get("url", can)
        own = own.fillna("").astype(str)
        mismatch = (can != "") & (can.map(_norm_url) != own.map(_norm_url))
        checks.append(
            _result("canonical_mismatch", "Canonical به صفحه دیگری اشاره می‌کند", "medium", urls_of(mismatch), total)
        )
    else:
        checks.append(_not_evaluable("canonical_mismatch", "Canonical ناهماهنگ", "ستون canonical در داده نیست"))

    # --- Redirect chain: the page was reached through two or more redirects ---
    if "redirect_hops" in pages.columns:
        hops = pd.to_numeric(pages["redirect_hops"], errors="coerce").fillna(0)
        checks.append(_result("redirect_chain", "زنجیره redirect بیش از یک مرحله", "medium", urls_of(hops >= 2), total))
    else:
        checks.append(
            _not_evaluable("redirect_chain", "زنجیره redirect بیش از یک مرحله", "ستون redirect_hops در داده نیست")
        )

    # --- Open Graph and Twitter Card ---
    if "og_title" in pages.columns:
        og = pd.to_numeric(pages["og_title"], errors="coerce").fillna(0)
        checks.append(_result("og_missing", "بدون Open Graph (og:title)", "low", urls_of(og == 0), total))
    else:
        checks.append(_not_evaluable("og_missing", "بدون Open Graph (og:title)", "ستون og_title در داده نیست"))

    if "twitter_card" in pages.columns:
        tc = _text(pages["twitter_card"])
        checks.append(_result("twitter_missing", "بدون Twitter Card", "low", urls_of(tc == ""), total))
    else:
        checks.append(_not_evaluable("twitter_missing", "بدون Twitter Card", "ستون twitter_card در داده نیست"))

    # --- Breadcrumb schema on deeper pages (path has 2+ segments) ---
    if "schema_types" in pages.columns:
        has_bc = pages["schema_types"].fillna("").astype(str).str.contains("BreadcrumbList", regex=False)
        ref = pages["final_url"] if "final_url" in pages.columns else pages.get("url", pages["schema_types"])
        segs = ref.fillna("").astype(str).map(_path_segments)
        checks.append(
            _result("breadcrumb_missing", "صفحه عمیق بدون BreadcrumbList", "low", urls_of((segs >= 2) & ~has_bc), total)
        )
    else:
        checks.append(
            _not_evaluable("breadcrumb_missing", "صفحه عمیق بدون BreadcrumbList", "ستون schema_types در داده نیست")
        )

    # --- Security headers (only where the HTTP path captured response headers) ---
    if "headers_captured" in pages.columns:
        captured = pd.to_numeric(pages["headers_captured"], errors="coerce").fillna(0) == 1
        https = (
            (pages["final_url"] if "final_url" in pages.columns else pages.get("url", pages["status"]))
            .fillna("")
            .astype(str)
            .str.lower()
            .str.startswith("https://")
        )
        for code, col, label, needs_https in [
            ("hsts_missing", "hdr_hsts", "بدون HSTS (Strict-Transport-Security)", True),
            ("csp_missing", "hdr_csp", "بدون Content-Security-Policy", False),
            ("xcto_missing", "hdr_xcto", "بدون X-Content-Type-Options", False),
        ]:
            if col not in pages.columns:
                checks.append(_not_evaluable(code, label, f"ستون {col} در داده نیست"))
                continue
            empty = _text(pages[col]) == ""
            mask = captured & empty
            if needs_https:
                mask = mask & https
            checks.append(_result(code, label, "low", urls_of(mask), total))
    else:
        for code, label in [
            ("hsts_missing", "بدون HSTS (Strict-Transport-Security)"),
            ("csp_missing", "بدون Content-Security-Policy"),
            ("xcto_missing", "بدون X-Content-Type-Options"),
        ]:
            checks.append(_not_evaluable(code, label, "هدرهای امنیتی در داده نیست (خزش قدیمی یا مرورگر)"))

    # --- Orphan pages: crawled, reachable by the crawler, but no internal link points to them ---
    checks.append(_orphan_check(pages, links_df, total, start_url))

    # --- hreflang: every crawled alternate must link back, and the page must list itself ---
    checks.append(_hreflang_check(pages, total))

    return {"checks": checks, "pages": total}


def _orphan_check(
    pages: pd.DataFrame, links_df: pd.DataFrame | None, total: int, start_url: str | None = None
) -> dict[str, Any]:
    label = "صفحه یتیم (بدون لینک داخلی)"
    if links_df is None or len(links_df) == 0 or "target" not in links_df.columns:
        return _not_evaluable("orphan_pages", label, "داده لینک داخلی در این خزش نیست")
    if "url" not in pages.columns:
        return _not_evaluable("orphan_pages", label, "ستون url در داده نیست")

    links = links_df
    if "type" in links.columns:
        links = links[links["type"].astype(str).str.lower().eq("internal")]
    targets = {_norm_url(str(t)) for t in links["target"].fillna("").astype(str)}
    sources = links["source"].fillna("").astype(str).map(_norm_url) if "source" in links.columns else None

    # Inbound links from other pages only; self-links do not make a page reachable.
    inbound = set()
    if sources is not None:
        for src, tgt in zip(sources, links["target"].fillna("").astype(str).map(_norm_url), strict=False):
            if src != tgt:
                inbound.add(tgt)
    else:
        inbound = targets

    # depth is NOT used to find the start page: sitemap-discovered URLs also have depth 0.
    own = pages["url"].fillna("").astype(str).map(_norm_url)
    start = _norm_url(start_url) if start_url else (own.iloc[0] if len(own) else "")
    keep = own != start
    orphan = keep & ~own.isin(inbound)
    return _result("orphan_pages", label, "medium", urls_of_frame(pages, orphan), total)


def urls_of_frame(pages: pd.DataFrame, mask: pd.Series) -> pd.Series:
    base = pages.loc[mask]
    return base["url"] if "url" in base.columns else pd.Series(base.index.astype(str), index=base.index)


def _hreflang_check(pages: pd.DataFrame, total: int) -> dict[str, Any]:
    label = "hreflang بدون بازگشت متقابل یا خودارجاع"
    if "hreflang_map" not in pages.columns or "url" not in pages.columns:
        return _not_evaluable("hreflang_return", label, "ستون hreflang_map در داده نیست (خزش قدیمی)")

    import json

    def parse(raw: Any) -> list[tuple[str, str]]:
        if not isinstance(raw, str) or not raw.strip():
            return []
        try:
            return [(str(a), _norm_url(str(b))) for a, b in json.loads(raw)]
        except (ValueError, TypeError):
            return []

    page_alts: dict[str, list[tuple[str, str]]] = {}
    for u, raw in zip(pages["url"].fillna("").astype(str), pages["hreflang_map"], strict=False):
        page_alts[_norm_url(u)] = parse(raw)

    broken_urls = []
    for u_raw, raw in zip(pages["url"].fillna("").astype(str), pages["hreflang_map"], strict=False):
        me = _norm_url(u_raw)
        alts = page_alts.get(me, [])
        if not alts:
            continue
        self_listed = any(target == me for _, target in alts)
        returns_ok = True
        for _, target in alts:
            if target == me or target not in page_alts:
                continue  # self is handled above; uncrawled targets cannot be verified
            if me not in {t for _, t in page_alts[target]}:
                returns_ok = False
                break
        if not self_listed or not returns_ok:
            broken_urls.append(u_raw)

    mask = pages["url"].fillna("").astype(str).isin(broken_urls)
    return _result("hreflang_return", label, "medium", urls_of_frame(pages, mask), total)


_STATUS_FA = {"ok": "پاس", "issue": "نیاز به اصلاح", "not_evaluable": "قابل ارزیابی نیست"}
_SEVERITY_FA = {"high": "بالا", "medium": "متوسط", "low": "پایین", "info": "—"}


def checks_table(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Rows for display: Persian labels, count as text, sample URLs joined."""
    rows = []
    for c in result.get("checks", []):
        rows.append(
            {
                "بررسی": c["label"],
                "وضعیت": _STATUS_FA.get(c["status"], c["status"]),
                "شدت": _SEVERITY_FA.get(c["severity"], c["severity"]),
                "تعداد": "—" if c["count"] is None else f"{c['count']} از {c['total']}",
                "نمونه URL": "\n".join(c["urls"][:5]),
            }
        )
    return rows
