"""Trial crawls: a short run (5, 10 or 20 pages) that a user checks before the full crawl."""

from __future__ import annotations

TRIAL_SIZES = (5, 10, 20)
FULL_MAX_PAGES_LIMIT = 500


def trial_config(cfg_dict: dict, size: int) -> dict:
    """Return a copy of the crawl config limited to a trial size and marked as a trial."""
    if size not in TRIAL_SIZES:
        raise ValueError(f"اندازه آزمایش باید یکی از {TRIAL_SIZES} باشد.")
    out = dict(cfg_dict)
    out["max_pages"] = int(size)
    out["trial"] = True
    return out


def full_config(cfg_dict: dict, max_pages: int) -> dict:
    """Return a copy for a full crawl, with the page limit bounded to a safe range."""
    out = dict(cfg_dict)
    out["max_pages"] = max(1, min(int(max_pages), FULL_MAX_PAGES_LIMIT))
    out["trial"] = False
    return out
