import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crawler.engine import CrawlConfig, run_crawl, _normalize_url

def test_normalize():
    assert _normalize_url("https://Ex.com/a/#x").startswith("https://ex.com")

def test_crawl_example():
    r = run_crawl(CrawlConfig(start_url="https://example.com", max_pages=1, delay_seconds=0.2, use_sitemap=False, max_depth=0))
    assert r.stats["pages"] >= 1
    assert r.pages[0].get("title")
