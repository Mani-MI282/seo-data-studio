"""Short Persian Word report built from the latest crawl snapshot of one project."""

from __future__ import annotations

from io import BytesIO

from docx import Document
from docx.oxml import OxmlElement
from docx.shared import Pt

from domain import scoring
from services import db


def latest_crawl(project_id: int) -> dict | None:
    rows = db.query(
        "SELECT id,name,created FROM snapshots WHERE project=? AND kind='crawl' ORDER BY id DESC LIMIT 1",
        (project_id,),
    )
    return dict(rows[0]) if rows else None


def _rtl(p):
    p.alignment = 2
    pp = p._p.get_or_add_pPr()
    pp.append(OxmlElement("w:bidi"))


def build_latest_report(project_id: int) -> bytes:
    """Return .docx bytes. Raises ValueError when the project has no crawl yet."""
    crawl = latest_crawl(project_id)
    if crawl is None:
        raise ValueError("هنوز خزشی برای این پروژه ذخیره نشده است.")
    project = db.query("SELECT * FROM projects WHERE id=?", (project_id,))[0]
    df = db.load_snapshot(crawl["id"])
    health = scoring.score_from_crawl(df)
    n_404 = int((df["status"].astype(str).str.startswith("4")).sum()) if "status" in df.columns else None
    open_tasks = [t for t in db.records(project_id, "task") if str(t.get("status", "جدید")) != "بسته"]

    doc = Document()
    doc.styles["Normal"].font.name = "Arial"
    doc.styles["Normal"].font.size = Pt(11)
    _rtl(doc.add_heading("گزارش کوتاه سئو", 0))
    for line in (
        f"پروژه: {project['name']}",
        f"دامنه: {project.get('domain') or '—'}",
        f"آخرین خزش: {crawl['created']} ({crawl['name']})",
        f"تعداد URL: {len(df)}",
        f"خطاهای 4xx: {n_404 if n_404 is not None else 'قابل ارزیابی نیست'}",
        f"تسک باز: {len(open_tasks)}",
        f"امتیاز سلامت: {health.get('score') if health.get('score') is not None else 'قابل ارزیابی نیست'}",
    ):
        _rtl(doc.add_paragraph(line))
    _rtl(doc.add_heading("۵ اولویت اول", 1))
    if not open_tasks:
        _rtl(doc.add_paragraph("تسک بازی ثبت نشده است."))
    for t in open_tasks[:5]:
        _rtl(doc.add_paragraph(f"[{t.get('priority', '')}] {t.get('title', '')} — {t.get('url', '')}"))
    b = BytesIO()
    doc.save(b)
    return b.getvalue()
