"""Shared API dependencies."""

from __future__ import annotations

import services.db as db


def get_db():
    db.init()
    return db
