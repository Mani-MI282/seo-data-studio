import codecs
import csv
import hashlib
import re
from io import BytesIO, StringIO

import pandas as pd

ALIASES = {
    "url": ["url", "page", "pages", "address", "landing page", "landing page + query string", "صفحه", "آدرس"],
    "query": ["query", "queries", "keyword", "keywords", "top queries", "کلمه کلیدی"],
    "clicks": ["clicks", "click", "کلیک"],
    "impressions": ["impressions", "impression", "ایمپرشن"],
    "ctr": ["ctr", "click through rate"],
    "position": ["position", "average position", "avg position", "رتبه"],
    "country": ["country", "countries"],
    "device": ["device", "devices"],
    "date": ["date", "day"],
    "status": ["status code", "status", "http status", "server response", "status_code"],
    "broken": ["broken link", "broken url", "destination url", "destination"],
    "source": ["page where found", "source url", "source", "from"],
    "anchor": ["link text", "anchor text", "anchor"],
    "domain": ["referring domain", "referring domains", "domain"],
    "target": ["target url", "target", "target page"],
    "sessions": ["sessions", "session"],
    "engaged": ["engaged sessions"],
    "events": ["key events", "conversions"],
    "revenue": ["total revenue", "revenue"],
    "title": ["title", "page title", "title 1"],
    "meta": ["meta description", "meta"],
    "h1": ["h1", "h1-1"],
    "canonical": ["canonical", "canonical link element"],
    "indexability": ["indexability", "indexable"],
    "depth": ["crawl depth", "depth"],
    "inlinks": ["inlinks", "inbound links", "unique inlinks"],
    "outlinks": ["outlinks"],
    "redirect": ["redirect url", "redirect destination", "location"],
    "words": ["word count", "words"],
    "alt": ["alt text", "alt"],
    "rank": ["rank", "ranking"],
    "competitor": ["competitor", "rival"],
}


def norm(s):
    return str(s).strip().lower().replace("_", " ").replace("ي", "ی").replace("ك", "ک")


def guess(cols):
    return {k: next((str(c) for c in cols if norm(c) in [norm(a) for a in v]), "") for k, v in ALIASES.items()}


def _decode_text(b: bytes) -> str:
    """Decode CSV/TXT bytes. Order matters: UTF-16 is only tried when a BOM is present,
    because UTF-16 decodes almost any even-length byte string without error (this used
    to turn Windows cp1256 Persian CSVs into garbage)."""
    if b.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return b.decode("utf-16")
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    try:
        return b.decode("cp1256")
    except UnicodeDecodeError:
        return b.decode("latin1")


def read_file(f, sheet=0):
    b = f.getvalue()
    ext = f.name.rsplit(".", 1)[-1].lower()
    if ext in ("xlsx", "xls"):
        return pd.read_excel(BytesIO(b), sheet_name=sheet)
    if ext == "json":
        return pd.read_json(BytesIO(b))
    s = _decode_text(b)
    lines = s.splitlines()
    if not lines:
        raise ValueError("فایل خالی است")
    if ext == "txt" and len(lines) > 1 and not any(x in lines[0] for x in [",", ";", "\t"]):
        return pd.DataFrame({"url": lines})
    try:
        return pd.read_csv(StringIO(s), sep=None, engine="python")
    except (csv.Error, ValueError, pd.errors.ParserError) as e:
        raise ValueError("فرمت فایل قابل خواندن نیست") from e


def normalize(df, mapping):
    out = pd.DataFrame(index=df.index)
    for k, v in mapping.items():
        if v and v in df:
            out[k] = df[v]
    return out.fillna("")


def num(s):
    return pd.to_numeric(
        s.astype(str)
        .str.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
        .str.replace(",", "", regex=False)
        .str.replace("%", "", regex=False),
        errors="coerce",
    )


def clean(df):
    d = df.copy()
    for c in d.select_dtypes(include=["object", "string"]).columns:
        d[c] = d[c].astype(str).str.strip().str.replace("ي", "ی", regex=False).str.replace("ك", "ک", regex=False)
    return d


FROG_PROJECT_EXTENSIONS = {"dbseospider", "seospider", "spider"}
FROG_PROJECT_MESSAGE = (
    "این فایل پروژه Screaming Frog است و قابل خواندن نیست. "
    "در Screaming Frog از منوی Bulk Export یا File → Export خروجی CSV یا Excel بگیرید و همان را آپلود کنید."
)


def frog_project_error(filename: str) -> str | None:
    """Return the Persian rejection message for Screaming Frog project files (.dbseospider), else None."""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    return FROG_PROJECT_MESSAGE if ext in FROG_PROJECT_EXTENSIONS else None


URL_KINDS = {"screaming_frog", "crawl", "broken", "backlinks", "links"}
_URL_OK = re.compile(r"^(https?://|/)\S+$", re.IGNORECASE)


def split_rejected(d: pd.DataFrame, kind: str):
    """Split normalized rows into (valid, rejected) for URL-based sources.

    A row is rejected when its `url` is empty or is not an absolute http(s) URL or a
    root-relative path. Rejected rows get a Persian `دلیل رد` column so they can be
    downloaded and fixed in the source file. Non-URL sources (e.g. GSC queries) pass through.
    """
    if kind not in URL_KINDS or "url" not in d.columns:
        return d, d.iloc[0:0].assign(**{"دلیل رد": pd.Series(dtype=object)})
    urls = d["url"].astype(str).str.strip()
    reason = pd.Series("", index=d.index, dtype=object)
    reason[urls == ""] = "URL خالی است"
    bad = (urls != "") & ~urls.str.match(_URL_OK)
    reason[bad] = "URL معتبر نیست (باید با http:// یا https:// یا / شروع شود)"
    rejected_mask = reason != ""
    valid = d[~rejected_mask].copy()
    rejected = d[rejected_mask].copy()
    rejected["دلیل رد"] = reason[rejected_mask]
    return valid, rejected


def file_hash(data: bytes) -> str:
    """SHA-256 of file bytes for duplicate detection."""
    return hashlib.sha256(data).hexdigest()


def find_duplicate_snapshot(project_id: int, digest: str, query_fn) -> dict | None:
    """Return the newest snapshot of this project with the same content hash, if any.

    Uses the indexed `digest` column (backfilled from the legacy filename marker by
    services.db migrations), so it does not scan or substring-match filenames.
    """
    if not digest:
        return None
    rows = query_fn(
        "SELECT id,name,kind,created,filename FROM snapshots " "WHERE project=? AND digest=? ORDER BY id DESC LIMIT 1",
        (project_id, digest),
    )
    return rows[0] if rows else None
