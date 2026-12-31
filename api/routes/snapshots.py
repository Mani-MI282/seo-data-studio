from __future__ import annotations

from fastapi import APIRouter, HTTPException

import services.db as db

router = APIRouter(tags=["snapshots"])


@router.get("/projects/{project_id}/snapshots")
def list_snapshots(project_id: int):
    db.init()
    projs = db.query("SELECT id FROM projects WHERE id=?", (project_id,))
    if not projs:
        raise HTTPException(404, "project not found")
    return db.query(
        "SELECT id,name,kind,created,filename FROM snapshots WHERE project=? ORDER BY id DESC",
        (project_id,),
    )


@router.get("/snapshots/{snapshot_id}/meta")
def snapshot_meta(snapshot_id: int):
    db.init()
    rows = db.query(
        "SELECT id,project,name,kind,created,filename FROM snapshots WHERE id=?",
        (snapshot_id,),
    )
    if not rows:
        raise HTTPException(404, "snapshot not found")
    return rows[0]
