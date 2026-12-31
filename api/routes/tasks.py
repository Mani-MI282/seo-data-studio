from __future__ import annotations

from fastapi import APIRouter, HTTPException

import services.db as db

router = APIRouter(tags=["tasks"])


@router.get("/projects/{project_id}/tasks")
def list_tasks(project_id: int):
    db.init()
    if not db.query("SELECT id FROM projects WHERE id=?", (project_id,)):
        raise HTTPException(404, "project not found")
    return db.records(project_id, "task")
