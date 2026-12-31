import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from services.analyze import analyze, compare
from services.export import excel, word
from services.ingest import file_hash, num


def test_file_hash():
    assert len(file_hash(b"seo")) == 64
    assert file_hash(b"a") != file_hash(b"b")


def test_numeric():
    assert num(pd.Series(["۱۲", "2%"])).tolist() == [12, 2]


def test_compare():
    a = pd.DataFrame({"url": ["a", "b"]})
    b = pd.DataFrame({"url": ["b", "c"]})
    assert set(compare(a, b, "url").state) == {
        "جدید",
        "مشترک",
        "در فایل جدید مشاهده نشد",
    }


def test_gsc():
    d = pd.DataFrame(
        {
            "url": ["a", "b"],
            "query": ["x", "x"],
            "clicks": [10, 5],
            "impressions": [1000, 200],
            "position": [6, 8],
        }
    )
    out = analyze(d, "gsc")
    assert len(out["فرصت‌های سریع"]) == 2
    assert len(out["کوئری چندصفحه‌ای (نیازمند بررسی)"]) == 1
    assert excel({"test": d})[:2] == b"PK" and word({"test": d})[:2] == b"PK"


def test_redirect():
    d = pd.DataFrame({"url": ["a", "b"], "redirect": ["b", "a"]})
    assert len(analyze(d, "crawl")["زنجیره و حلقه"]) == 2
