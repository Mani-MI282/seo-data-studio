"""
Polite HTML site crawler for SEO Data Studio.

- Respects robots.txt (RobotFileParser with same User-Agent)
- Rate limit / delay between requests
- Max pages, max depth, same-host only
- Extracts: status, title, meta, h1-h3, canonical, robots meta,
  internal/external links, images+alt, word count, content-type, timing
- Optional sitemap seed URLs
- No IP rotation / no CAPTCHA bypass — responsible crawl only
"""

from __future__ import annotations

import email.utils
import json
import math
import re
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional
from urllib.parse import urldefrag, urljoin, urlparse, urlsplit, urlunparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from defusedxml import ElementTree as ET  # safe parsing of untrusted sitemaps
from requests.adapters import HTTPAdapter

from services.url_guard import assert_public_url

USER_AGENT = "SEODataStudioBot/1.0 (+https://github.com/Mani-MI282/seo-data-studio; responsible-crawl)"


@dataclass
class CrawlConfig:
    start_url: str
    max_pages: int = 50
    max_depth: int = 3
    delay_seconds: float = 1.0
    timeout: float = 15.0
    respect_robots: bool = True
    use_sitemap: bool = True
    same_host_only: bool = True
    strip_query: bool = False
    include_pattern: str = ""
    exclude_pattern: str = ""
    extract_title: bool = True
    extract_meta: bool = True
    extract_headings: bool = True
    extract_links: bool = True
    extract_images: bool = True
    extract_canonical: bool = True
    extract_schema: bool = True
    custom_patterns: list = None
    render_js: bool = False


@dataclass
class CrawlResult:
    pages: list[dict] = field(default_factory=list)
    links: list[dict] = field(default_factory=list)
    images: list[dict] = field(default_factory=list)
    events: list[str] = field(default_factory=list)
    stopped_reason: str = ""
    stats: dict = field(default_factory=dict)

    def pages_dataframe_rows(self) -> list[dict]:
        return list(self.pages)


MAX_RETRY_WAIT = 120.0  # never sleep longer than this for one 429, whatever the server asks
DEFAULT_429_WAIT = 3.0


def parse_retry_after(value, now: float | None = None) -> float | None:
    """Seconds to wait for a Retry-After header (delta-seconds or HTTP-date).

    Returns None when the header is missing or invalid, and clamps the result to
    0..MAX_RETRY_WAIT. A date in the past means "retry now" (0).
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        seconds = float(text)
    except ValueError:
        try:
            when = email.utils.parsedate_to_datetime(text)
        except (TypeError, ValueError, IndexError):
            return None
        if when is None:
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        current = datetime.fromtimestamp(time.time() if now is None else now, timezone.utc)
        seconds = (when - current).total_seconds()
    if not math.isfinite(seconds):
        return None
    return min(max(seconds, 0.0), MAX_RETRY_WAIT)


def _wait(seconds: float) -> None:
    """Single place where the crawler sleeps for politeness/backoff (monkeypatched in tests)."""
    time.sleep(seconds)


def _backoff_seconds(retry_after_header, delay_seconds: float) -> float:
    wait = parse_retry_after(retry_after_header)
    if wait is None:
        wait = max(delay_seconds * 3, DEFAULT_429_WAIT)
    return min(max(wait, delay_seconds), MAX_RETRY_WAIT)


def _normalize_url(url: str, strip_query: bool = False) -> str:
    url, _ = urldefrag(url)
    p = urlparse(url)
    scheme = p.scheme.lower() or "https"
    netloc = p.netloc.lower()
    path = p.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    query = "" if strip_query else p.query
    return urlunparse((scheme, netloc, path, "", query, ""))


def _host(url: str) -> str:
    return urlparse(url).netloc.lower()


MAX_BODY_BYTES = 5 * 1024 * 1024
_REDIRECT_CODES = (301, 302, 303, 307, 308)


class _PinnedAdapter(HTTPAdapter):
    """Connect to a pre-validated IP while keeping the original hostname.

    The hostname is still used for SNI and certificate verification (server_hostname /
    assert_hostname) and for the Host header, so HTTPS certificates are checked as usual.
    Only the TCP destination is replaced, which closes the DNS-rebinding gap between the
    SSRF check and the connection.
    """

    def __init__(self, host: str, ip: str, **kwargs):
        self._pin_host = host.lower()
        self._pin_ip = ip
        super().__init__(**kwargs)

    def get_connection_with_tls_context(self, request, verify, proxies=None, cert=None):
        host_params, pool_kwargs = self.build_connection_pool_key_attributes(request, verify, cert)
        if str(host_params.get("host", "")).lower() == self._pin_host:
            host_params["host"] = self._pin_ip
            pool_kwargs["server_hostname"] = self._pin_host
            pool_kwargs["assert_hostname"] = self._pin_host
        return self.poolmanager.connection_from_host(**host_params, pool_kwargs=pool_kwargs)


def _hop_get(session: requests.Session, url: str, timeout: float, host: str, ip: str) -> requests.Response:
    """One HTTP GET to a validated address. Reads the body with a size cap."""
    hop = requests.Session()
    try:
        # No environment proxies: a proxy would route around the pinned address.
        hop.trust_env = False
        hop.verify = session.verify
        hop.headers.update(session.headers)
        hop.headers["Host"] = urlsplit(url).netloc
        adapter = _PinnedAdapter(host, ip)
        hop.mount("http://", adapter)
        hop.mount("https://", adapter)
        resp = hop.get(url, timeout=timeout, allow_redirects=False, stream=True)
        try:
            body = bytearray()
            for chunk in resp.iter_content(chunk_size=65536):
                body.extend(chunk)
                if len(body) > MAX_BODY_BYTES:
                    raise requests.exceptions.RequestException(
                        f"پاسخ بزرگ‌تر از {MAX_BODY_BYTES // (1024 * 1024)} MB است: {url}"
                    )
        finally:
            resp.close()
        resp._content = bytes(body)
        resp._content_consumed = True
        return resp
    finally:
        hop.close()


def _safe_get(session: requests.Session, url: str, timeout: float, max_redirects: int = 5) -> requests.Response:
    """GET that validates and pins every hop (SSRF guard) and caps the body size.

    Redirects are followed manually so that each Location target is checked and pinned
    before it is requested, not only the first URL.
    """
    current = url
    hops: list[requests.Response] = []
    for _ in range(max_redirects + 1):
        host, _port, ip = assert_public_url(current)
        resp = _hop_get(session, current, timeout, host, ip)
        if resp.status_code in _REDIRECT_CODES and resp.headers.get("Location"):
            hops.append(resp)
            current = urljoin(current, resp.headers["Location"])
            continue
        # Same meaning as requests' own history: the redirect responses that led here.
        resp.history = hops
        return resp
    raise requests.exceptions.TooManyRedirects(f"بیش از {max_redirects} ریدایرکت: {url}")


def _load_robots(session: requests.Session, base: str, ua: str) -> Optional[RobotFileParser]:
    robots_url = urljoin(base, "/robots.txt")
    rp = RobotFileParser()
    try:
        r = _safe_get(session, robots_url, 10)
        if r.status_code == 200:
            rp.parse(r.text.splitlines())
            return rp
    except requests.RequestException:
        pass
    # If robots unavailable, allow crawl (common polite default when file missing)
    return None


def _sitemap_urls(session: requests.Session, base: str, limit: int = 200) -> list[str]:
    found: list[str] = []
    candidates = [
        urljoin(base, "/sitemap.xml"),
        urljoin(base, "/sitemap_index.xml"),
    ]
    # try robots Sitemap: lines
    try:
        rr = _safe_get(session, urljoin(base, "/robots.txt"), 10)
        if rr.status_code == 200:
            for line in rr.text.splitlines():
                if line.lower().startswith("sitemap:"):
                    candidates.append(line.split(":", 1)[1].strip())
    except requests.RequestException:
        pass

    seen_sm = set()
    for sm_url in candidates:
        if sm_url in seen_sm or len(found) >= limit:
            continue
        seen_sm.add(sm_url)
        try:
            r = _safe_get(session, sm_url, 15)
            if r.status_code != 200 or not r.content:
                continue
            root = ET.fromstring(r.content)
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            # urlset
            for loc in root.findall(".//sm:url/sm:loc", ns):
                if loc.text:
                    found.append(loc.text.strip())
                if len(found) >= limit:
                    break
            # sitemap index
            for loc in root.findall(".//sm:sitemap/sm:loc", ns):
                if loc.text and loc.text.strip() not in seen_sm:
                    candidates.append(loc.text.strip())
        except Exception:
            continue
    return found[:limit]


def _match_patterns(url: str, include: str, exclude: str) -> bool:
    if exclude and re.search(exclude, url, re.I):
        return False
    if include and not re.search(include, url, re.I):
        return False
    return True


def _extract_page(
    url: str,
    final_url: str,
    status: int,
    elapsed_ms: float,
    html: str,
    content_type: str,
    cfg: CrawlConfig,
    base_host: str,
) -> tuple[dict, list[dict], list[dict], list[str]]:
    page: dict = {
        "url": url,
        "final_url": final_url,
        "status": status,
        "response_ms": round(elapsed_ms, 1),
        "content_type": content_type,
        "title": "",
        "meta": "",
        "h1": "",
        "h1_count": 0,
        "h2": "",
        "h3": "",
        "canonical": "",
        "robots_meta": "",
        "word_count": 0,
        "internal_links": 0,
        "external_links": 0,
        "images": 0,
        "images_no_alt": 0,
        "og_title": 0,
        "twitter_card": "",
        "hreflang_count": 0,
        "hreflang_map": "",
        "redirect_hops": 0,
        "headers_captured": 0,
        "hdr_hsts": "",
        "hdr_csp": "",
        "hdr_xcto": "",
        "schema_types": "",
        "depth": 0,
    }
    link_rows: list[dict] = []
    image_rows: list[dict] = []
    discovered: list[str] = []

    if not html or status >= 400:
        return page, link_rows, image_rows, discovered

    soup = BeautifulSoup(html, "lxml")

    if cfg.extract_title:
        t = soup.find("title")
        page["title"] = t.get_text(strip=True) if t else ""

    if cfg.extract_meta:
        md = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        if md and md.get("content"):
            page["meta"] = md["content"].strip()
        rm = soup.find("meta", attrs={"name": re.compile("^robots$", re.I)})
        if rm and rm.get("content"):
            page["robots_meta"] = rm["content"].strip()
        og = soup.find("meta", attrs={"property": re.compile("^og:title$", re.I)})
        page["og_title"] = 1 if (og and (og.get("content") or "").strip()) else 0
        tw = soup.find("meta", attrs={"name": re.compile("^twitter:card$", re.I)})
        if tw and (tw.get("content") or "").strip():
            page["twitter_card"] = tw["content"].strip()

    if cfg.extract_headings:
        for tag, key in [("h1", "h1"), ("h2", "h2"), ("h3", "h3")]:
            nodes = soup.find_all(tag)
            page[key] = " | ".join(n.get_text(strip=True) for n in nodes[:5] if n.get_text(strip=True))
            if tag == "h1":
                page["h1_count"] = len(nodes)

    if cfg.extract_canonical:
        can = soup.find("link", attrs={"rel": re.compile("canonical", re.I)})
        if can and can.get("href"):
            page["canonical"] = urljoin(final_url, can["href"])
        alts = []
        for link in soup.find_all("link", attrs={"rel": re.compile("alternate", re.I), "hreflang": True}):
            href = (link.get("href") or "").strip()
            if href:
                alts.append([str(link["hreflang"]).strip(), urljoin(final_url, href)])
        page["hreflang_count"] = len(alts)
        page["hreflang_map"] = json.dumps(alts, ensure_ascii=False) if alts else ""

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text_vis = soup.get_text(" ", strip=True)
    page["word_count"] = len(re.findall(r"\w+", text_vis, re.UNICODE))

    # re-parse for links/images/schema (soup was mutated)
    soup = BeautifulSoup(html, "lxml")

    if cfg.extract_schema:
        types = []
        for s in soup.find_all("script", attrs={"type": "application/ld+json"}):
            raw = s.string or s.get_text() or ""
            for m in re.findall(r'"@type"\s*:\s*"([^"]+)"', raw):
                types.append(m)
        page["schema_types"] = ", ".join(sorted(set(types))[:10])

    if cfg.extract_links:
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if href.startswith(("mailto:", "tel:", "javascript:", "#")):
                continue
            abs_url = _normalize_url(urljoin(final_url, href), cfg.strip_query)
            if not abs_url.startswith("http"):
                continue
            is_internal = _host(abs_url) == base_host or _host(abs_url).endswith("." + base_host)
            if is_internal:
                page["internal_links"] += 1
                discovered.append(abs_url)
            else:
                page["external_links"] += 1
            link_rows.append(
                {
                    "source": final_url,
                    "target": abs_url,
                    "anchor": a.get_text(" ", strip=True)[:200],
                    "type": "internal" if is_internal else "external",
                    "rel": " ".join(a.get("rel") or []),
                }
            )

    if cfg.extract_images:
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src") or ""
            if not src:
                continue
            abs_src = urljoin(final_url, src)
            page["images"] += 1
            if not (img.get("alt") or "").strip():
                page["images_no_alt"] += 1
            image_rows.append(
                {
                    "page": final_url,
                    "src": abs_src,
                    "alt": (img.get("alt") or "").strip(),
                    "title": (img.get("title") or "").strip(),
                    "width": img.get("width") or "",
                    "height": img.get("height") or "",
                    "loading": img.get("loading") or "",
                }
            )

    if getattr(cfg, "custom_patterns", None):
        try:
            from crawler.patterns import extract_with_patterns

            extra = extract_with_patterns(html, cfg.custom_patterns or [], final_url)
            for k, v in extra.items():
                page[f"custom:{k}"] = v
        except Exception:
            pass

    return page, link_rows, image_rows, discovered


def _fetch_html(
    session: requests.Session, url: str, timeout: float, render_js: bool
) -> tuple[int, str, str, str, float, dict]:
    """Returns status, final_url, html, content_type, elapsed_ms, meta.

    meta: redirect_hops, headers_captured (0 when the browser path is used,
    because response headers are not available there), and the three
    security headers as strings ("" when absent).
    """
    assert_public_url(url)
    if render_js:
        try:
            import time as _t

            from playwright.sync_api import sync_playwright

            t0 = _t.time()
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page(user_agent=USER_AGENT)
                resp = page.goto(url, wait_until="domcontentloaded", timeout=int(timeout * 1000))
                status = resp.status if resp else 0
                final_url = page.url
                html = page.content()
                browser.close()
            meta = {
                "redirect_hops": 0,
                "headers_captured": 0,
                "hdr_hsts": "",
                "hdr_csp": "",
                "hdr_xcto": "",
                "retry_after": "",
            }
            return status, final_url, html, "text/html", (_t.time() - t0) * 1000, meta
        except Exception:
            # fallback to HTTP
            pass
    t0 = time.time()
    resp = _safe_get(session, url, timeout)
    elapsed = (time.time() - t0) * 1000
    final_url = str(resp.url)
    ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip()
    html = resp.text if "html" in ctype or ctype == "" else ""
    meta = {
        "redirect_hops": len(resp.history),
        "headers_captured": 1,
        "hdr_hsts": resp.headers.get("Strict-Transport-Security", ""),
        "hdr_csp": resp.headers.get("Content-Security-Policy", ""),
        "hdr_xcto": resp.headers.get("X-Content-Type-Options", ""),
        "retry_after": resp.headers.get("Retry-After", ""),
    }
    return resp.status_code, final_url, html, ctype, elapsed, meta


def run_crawl(
    cfg: CrawlConfig,
    on_progress: Optional[Callable[[dict], None]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
    on_stage: Optional[Callable[[str], None]] = None,
) -> CrawlResult:
    """Crawl and report progress. `on_stage` receives "fetch" before each HTTP request and
    "parse" before each page is parsed, so a job can show where it is right now."""

    def stage(name: str) -> None:
        if on_stage:
            on_stage(name)

    result = CrawlResult()
    start = _normalize_url(cfg.start_url, cfg.strip_query)
    if not start.startswith("http"):
        start = "https://" + start
        start = _normalize_url(start, cfg.strip_query)

    assert_public_url(start)
    base_host = _host(start)
    base = f"{urlparse(start).scheme}://{base_host}"

    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "fa,en;q=0.8",
        }
    )

    robots = _load_robots(session, base, USER_AGENT) if cfg.respect_robots else None
    result.events.append(f"شروع خزش: {start}")
    if robots:
        result.events.append("robots.txt خوانده شد")
    else:
        result.events.append("robots.txt در دسترس نبود یا غیرفعال — ادامه با احتیاط")

    queue: deque[tuple[str, int]] = deque()
    seen: set[str] = set()

    def enqueue(u: str, depth: int) -> None:
        u = _normalize_url(u, cfg.strip_query)
        if u in seen:
            return
        if cfg.same_host_only and _host(u) != base_host:
            return
        if not _match_patterns(u, cfg.include_pattern, cfg.exclude_pattern):
            return
        if robots and not robots.can_fetch(USER_AGENT, u):
            result.events.append(f"مسدود robots.txt: {u}")
            return
        seen.add(u)
        queue.append((u, depth))

    enqueue(start, 0)

    if cfg.use_sitemap:
        for su in _sitemap_urls(session, base, limit=min(500, cfg.max_pages * 3)):
            enqueue(su, 0)
        result.events.append(f"Sitemap: {len(seen)} URL در صف اولیه")

    errors = 0
    retried_429: set[str] = set()
    t0 = time.time()

    while queue and len(result.pages) < cfg.max_pages:
        if should_stop and should_stop():
            result.stopped_reason = "توقف توسط کاربر"
            break

        url, depth = queue.popleft()
        if depth > cfg.max_depth:
            continue

        if robots and not robots.can_fetch(USER_AGENT, url):
            continue

        try:
            stage("fetch")
            status_code, final_raw, html, ctype, elapsed, fetch_meta = _fetch_html(
                session, url, cfg.timeout, bool(getattr(cfg, "render_js", False))
            )
            if status_code == 429 and url not in retried_429:
                # First 429 for this URL: wait as the server asked, then retry the same URL once.
                retried_429.add(url)
                wait = _backoff_seconds(fetch_meta.get("retry_after"), cfg.delay_seconds)
                result.events.append(f"429 در {url}: انتظار {wait:.0f} ثانیه و تلاش مجدد")
                _wait(wait)
                queue.appendleft((url, depth))
                continue
            final_url = _normalize_url(final_raw, cfg.strip_query)

            stage("parse")
            page, link_rows, image_rows, discovered = _extract_page(
                url, final_url, status_code, elapsed, html, ctype, cfg, base_host
            )
            page["depth"] = depth
            page.update(fetch_meta)
            result.pages.append(page)
            result.links.extend(link_rows)
            result.images.extend(image_rows)

            if status_code == 429:
                wait = _backoff_seconds(fetch_meta.get("retry_after"), cfg.delay_seconds)
                result.events.append(f"پاسخ 429 دوباره — انتظار {wait:.0f} ثانیه")
                _wait(wait)
            elif status_code == 403:
                errors += 1
                result.events.append(f"403: {url}")
                if errors >= 8:
                    result.stopped_reason = "توقف به‌خاطر 403 مکرر"
                    break

            if depth < cfg.max_depth:
                for d_url in discovered:
                    enqueue(d_url, depth + 1)

            if on_progress:
                on_progress(
                    {
                        "done": len(result.pages),
                        "queued": len(queue),
                        "url": final_url,
                        "status": status_code,
                        "errors": errors,
                    }
                )

        except requests.RequestException as e:
            errors += 1
            result.pages.append(
                {
                    "url": url,
                    "final_url": url,
                    "status": 0,
                    "response_ms": 0,
                    "content_type": "",
                    "title": "",
                    "meta": "",
                    "h1": "",
                    "h2": "",
                    "h3": "",
                    "canonical": "",
                    "robots_meta": "",
                    "word_count": 0,
                    "internal_links": 0,
                    "external_links": 0,
                    "images": 0,
                    "schema_types": "",
                    "depth": depth,
                    "error": str(e)[:200],
                }
            )
            result.events.append(f"خطا: {url} — {e}")
            if on_progress:
                on_progress(
                    {
                        "done": len(result.pages),
                        "queued": len(queue),
                        "url": url,
                        "status": 0,
                        "errors": errors,
                    }
                )

        time.sleep(max(0.1, cfg.delay_seconds))

    if not result.stopped_reason:
        if len(result.pages) >= cfg.max_pages:
            result.stopped_reason = "سقف تعداد صفحات"
        elif not queue:
            result.stopped_reason = "صف خالی — خزش کامل در محدوده"
        else:
            result.stopped_reason = "پایان"

    result.stats = {
        "pages": len(result.pages),
        "links": len(result.links),
        "images": len(result.images),
        "errors": errors,
        "seconds": round(time.time() - t0, 1),
        "host": base_host,
        "stopped": result.stopped_reason,
    }
    result.events.append(f"پایان: {result.stopped_reason} | {result.stats}")
    return result
