import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from domain.compare_crawl import compare_crawls
from domain.filters_tasks import apply_filter


def test_compare():
    a = pd.DataFrame({"url": ["https://a"], "title": ["x"], "status": [200]})
    b = pd.DataFrame({"url": ["https://a"], "title": ["y"], "status": [200]})
    r = compare_crawls(a, b)
    assert len(r["تغییرات محتوا/وضعیت"]) == 1


def test_filter_404():
    d = pd.DataFrame({"url": ["u"], "status": [404], "title": ["t"]})
    assert len(apply_filter(d, "http_4xx")) == 1
