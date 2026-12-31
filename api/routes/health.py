from __future__ import annotations

from fastapi import APIRouter

import services.db as db
import system_health

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    db.init()
    rows = system_health.check(db.DATA)
    ok = all(r.get("ok") for r in rows)
    return {"status": "ok" if ok else "degraded", "checks": rows}
