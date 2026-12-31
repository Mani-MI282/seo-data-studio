"""Single source of truth for the writable data directory.

Everything persistent (SQLite, job files, notifications, schedules, SMTP
settings) must live under DATA_DIR, because only that directory is mounted
as a Docker volume (`/app/data`). Override with SEO_STUDIO_DATA_DIR, e.g. in
tests.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("SEO_STUDIO_DATA_DIR") or ROOT / "data")
DATA_DIR.mkdir(parents=True, exist_ok=True)
