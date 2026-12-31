import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

import domain.decisions as decisions
import domain.frog_import as frog_import


def test_frog_detect_and_normalize():
    df = pd.DataFrame(
        {
            "Address": ["https://ex.com/a"],
            "Status Code": [404],
            "Title 1": [""],
            "H1-1": ["x"],
        }
    )
    assert frog_import.is_frog_headers(df.columns)
    out = frog_import.normalize_frog(df)
    assert "url" in out.columns and "status" in out.columns
    assert int(out.iloc[0]["status"]) == 404


def test_decisions_must_have_items():
    df = pd.DataFrame({"url": ["https://a"], "status": [404], "title": [""]})
    plan = decisions.build_weekly_plan(df, open_tasks=2)
    assert plan["must"]
    assert len(plan["must"]) <= 3
