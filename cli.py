#!/usr/bin/env python3
"""SEO Data Studio CLI (Typer)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer

app = typer.Typer(help="SEO Data Studio command-line tools", no_args_is_help=True)


@app.command("health")
def health_cmd():
    """Print local system health checks."""
    import services.db as db
    import system_health

    db.init()
    rows = system_health.check(db.DATA)
    for r in rows:
        mark = "OK" if r.get("ok") else "!!"
        typer.echo(f"[{mark}] {r.get('item')}: {r.get('detail')}")


@app.command("projects")
def projects_cmd():
    """List projects."""
    import services.db as db

    db.init()
    for p in db.query("SELECT * FROM projects ORDER BY id DESC"):
        typer.echo(f"{p['id']}\t{p.get('name')}\t{p.get('domain') or ''}")


@app.command("backup")
def backup_cmd(
    project_id: int = typer.Argument(..., help="Project id"),
    out: Path = typer.Option(Path("backup-project.zip"), "--out", "-o"),
):
    """Zip snapshots metadata + records for one project (lightweight)."""
    import io
    import zipfile

    import services.db as db

    db.init()
    rows = db.query("SELECT * FROM projects WHERE id=?", (project_id,))
    if not rows:
        typer.echo("project not found", err=True)
        raise typer.Exit(1)
    project = rows[0]
    snaps = db.query(
        "SELECT id,name,kind,created,filename FROM snapshots WHERE project=? ORDER BY id",
        (project_id,),
    )
    payload = {
        "project": project,
        "snapshots": snaps,
        "tasks": db.records(project_id, "task"),
        "notes": db.records(project_id, "note"),
        "war_log": db.records(project_id, "war_log"),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("project.json", json.dumps(payload, ensure_ascii=False, indent=2))
    out.write_bytes(buf.getvalue())
    typer.echo(f"wrote {out} ({out.stat().st_size} bytes)")


@app.command("tickets")
def tickets_cmd(
    project_id: int = typer.Argument(...),
    out: Optional[Path] = typer.Option(None, "--out", "-o"),
):
    """Export open-style tasks as Markdown tickets."""
    import services.db as db
    import tickets as tix

    db.init()
    tasks = db.records(project_id, "task")
    items = [
        tix.ticket_from_row(t.get("url") or "", t.get("title") or "seo-task", t.get("priority") or "بالا")
        for t in tasks
    ]
    md = tix.to_markdown(items)
    if out:
        out.write_text(md, encoding="utf-8")
        typer.echo(f"wrote {out}")
    else:
        typer.echo(md)


@app.command("serve-api")
def serve_api(host: str = "0.0.0.0", port: int = 8000):
    """Run FastAPI with uvicorn."""
    import uvicorn

    uvicorn.run("api.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    app()
