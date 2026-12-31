import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

import domain.scoring as scoring


def test_empty():
    h = scoring.score_from_crawl(pd.DataFrame())
    assert h["score"] is None


def test_mixed():
    df = pd.DataFrame(
        {
            "url": ["a", "b", "c"],
            "status": [200, 404, 200],
            "title": ["t1", "", "t1"],
            "meta": ["m", "m2", ""],
            "h1": ["h", "h2", "h3"],
            "word_count": [200, 10, 80],
            "depth": [1, 2, 6],
            "internal_links": [5, 0, 2],
            "canonical": ["c", "", "c2"],
        }
    )
    h = scoring.score_from_crawl(df)
    assert h["score"] is not None
    assert 0 <= h["score"] <= 100
