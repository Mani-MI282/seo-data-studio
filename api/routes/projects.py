from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import services.db as db

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectIn(BaseModel):
    name: str = Field(min_length=1)
    domain: str = ""
    client: str = ""


class ProjectOut(BaseModel):
    id: int
    name: str
    domain: Optional[str] = None
    client: Optional[str] = None
    created: Optional[str] = None


@router.get("", response_model=list[ProjectOut])
def list_projects():
    db.init()
    return db.query("SELECT * FROM projects ORDER BY id DESC")


@router.post("", response_model=ProjectOut)
def create_project(body: ProjectIn):
    db.init()
    pid = db.execute(
        "INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)",
        (body.name.strip(), body.domain.strip(), body.client.strip(), db.now()),
    )
    rows = db.query("SELECT * FROM projects WHERE id=?", (pid,))
    if not rows:
        raise HTTPException(500, "create failed")
    return rows[0]


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int):
    db.init()
    rows = db.query("SELECT * FROM projects WHERE id=?", (project_id,))
    if not rows:
        raise HTTPException(404, "project not found")
    return rows[0]
