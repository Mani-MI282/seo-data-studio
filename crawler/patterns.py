"""Custom CSS / XPath / attribute extraction patterns (e-commerce friendly)."""

from __future__ import annotations

from bs4 import BeautifulSoup

# Built-in shop-oriented examples (user can clone/edit)
SHOP_TEMPLATE = [
    {
        "name": "نام محصول",
        "method": "css",
        "expr": "h1.product-title, h1.product_title, .product-name h1, h1",
        "attr": "",
    },
    {
        "name": "قیمت",
        "method": "css",
        "expr": ".price, .product-price, [itemprop=price], .price-box .price",
        "attr": "",
    },
    {"name": "موجودی", "method": "css", "expr": ".stock, .availability, [itemprop=availability]", "attr": ""},
    {"name": "SKU", "method": "css", "expr": "[itemprop=sku], .sku, .product-sku", "attr": ""},
    {"name": "دسته‌بندی breadcrumb", "method": "css", "expr": ".breadcrumb li, nav.breadcrumb a", "attr": ""},
]


def extract_with_patterns(html: str, patterns: list[dict], base_url: str = "") -> dict[str, str]:
    """
    Apply user patterns to HTML.
    method: css | xpath | attr | jsonld
    For attr: expr is CSS selector, attr is attribute name.
    """
    out: dict[str, str] = {}
    if not html or not patterns:
        return out
    soup = BeautifulSoup(html, "lxml")

    for p in patterns:
        name = (p.get("name") or "").strip()
        if not name:
            continue
        method = (p.get("method") or "css").lower()
        expr = (p.get("expr") or "").strip()
        attr = (p.get("attr") or "").strip()
        try:
            if method == "css":
                nodes = soup.select(expr) if expr else []
                if attr:
                    vals = [n.get(attr, "") for n in nodes if n.get(attr)]
                else:
                    vals = [n.get_text(" ", strip=True) for n in nodes if n.get_text(strip=True)]
                out[name] = " | ".join(vals[:5])
            elif method == "attr":
                node = soup.select_one(expr) if expr else None
                out[name] = (node.get(attr) or "") if node and attr else ""
            elif method == "jsonld":
                # expr = @type name to find, attr = field key
                import json

                found = ""
                for s in soup.find_all("script", attrs={"type": "application/ld+json"}):
                    raw = s.string or s.get_text() or ""
                    try:
                        data = json.loads(raw)
                    except Exception:
                        continue
                    items = data if isinstance(data, list) else [data]
                    for it in items:
                        if not isinstance(it, dict):
                            continue
                        t = it.get("@type", "")
                        if expr and expr.lower() not in str(t).lower():
                            continue
                        key = attr or "name"
                        if key in it:
                            found = str(it[key])
                            break
                    if found:
                        break
                out[name] = found
            elif method == "xpath":
                # lxml xpath via soup's underlying parser
                try:
                    from lxml import etree

                    root = etree.HTML(html)
                    if root is None:
                        out[name] = ""
                        continue
                    nodes = root.xpath(expr)
                    texts = []
                    for n in nodes[:5]:
                        if isinstance(n, str):
                            texts.append(n.strip())
                        else:
                            texts.append("".join(n.itertext()).strip())
                    out[name] = " | ".join(t for t in texts if t)
                except Exception as e:
                    out[name] = f"[xpath error: {e}]"
            else:
                out[name] = ""
        except Exception as e:
            out[name] = f"[error: {e}]"
    return out


def patterns_from_records(records: list[dict]) -> list[dict]:
    """Normalize DB records into pattern dicts."""
    out = []
    for r in records:
        out.append(
            {
                "name": r.get("name", ""),
                "method": r.get("method", "css"),
                "expr": r.get("expr", ""),
                "attr": r.get("attr", ""),
            }
        )
    return out
