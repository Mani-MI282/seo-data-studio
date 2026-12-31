from io import BytesIO

import pandas as pd
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


def excel(tables):
    w = Workbook()
    w.remove(w.active)
    for i, (name, df) in enumerate(tables.items()):
        s = w.create_sheet((str(i + 1) + " " + name)[:31].replace("/", "-").replace(":", "-"))
        s.sheet_view.rightToLeft = True
        for j, row in enumerate([list(df.columns)] + df.fillna("").astype(str).values.tolist(), 1):
            for k, v in enumerate(row, 1):
                cell = s.cell(j, k, str(v))
                cell.data_type = "s"
                cell.font = Font(name="Arial", size=11, bold=j == 1, color="FFFFFF" if j == 1 else "222222")
                cell.alignment = Alignment(horizontal="right", vertical="center", wrap_text=True)
                if j == 1:
                    cell.fill = PatternFill("solid", fgColor="B31B1B")
                if (
                    j > 1
                    and str(df.columns[k - 1]).lower()
                    in [
                        "url",
                        "source",
                        "target",
                        "broken",
                        "broken link",
                        "page where found",
                        "source url",
                        "destination url",
                    ]
                    and str(v).startswith(("http://", "https://"))
                ):
                    cell.hyperlink = str(v)
                    cell.font = Font(name="Arial", color="0563C1", underline="single")
        s.freeze_panes = "A2"
        s.auto_filter.ref = s.dimensions
        for col in s.columns:
            from openpyxl.utils import get_column_letter

            s.column_dimensions[get_column_letter(col[0].column)].width = min(
                65, max(15, max(len(str(c.value or "")) for c in col) + 2)
            )
    if not w.sheetnames:
        w.create_sheet("Report")
    b = BytesIO()
    w.save(b)
    return b.getvalue()


def word(tables):
    d = Document()
    style = d.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(11)

    def rtl(p):
        p.alignment = 2
        pp = p._p.get_or_add_pPr()
        e = OxmlElement("w:bidi")
        pp.append(e)

    for name, df in tables.items():
        rtl(d.add_heading(name, 1))
        t = d.add_table(rows=0, cols=len(df.columns))
        t.style = "Table Grid"
        pr = t._tbl.tblPr
        e = OxmlElement("w:bidiVisual")
        pr.append(e)
        for row in [list(df.columns)] + df.fillna("").astype(str).values.tolist():
            cells = t.add_row().cells
            for cell, v in zip(cells, row):
                cell.text = str(v)
                rtl(cell.paragraphs[0])
    b = BytesIO()
    d.save(b)
    return b.getvalue()


def managerial_word(project_name: str, domain: str, health: dict, pages_df, issues_df=None, stats=None):
    """Persian RTL management summary for latest crawl."""
    d = Document()
    style = d.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(11)

    def rtl(p):
        p.alignment = 2
        pp = p._p.get_or_add_pPr()
        e = OxmlElement("w:bidi")
        pp.append(e)

    h = d.add_heading("گزارش مدیریتی سئو — SEO Data Studio", 0)
    rtl(h)
    p = d.add_paragraph(f"پروژه: {project_name}")
    rtl(p)
    p = d.add_paragraph(f'دامنه: {domain or "—"}')
    rtl(p)
    from datetime import datetime

    p = d.add_paragraph(f'تاریخ گزارش: {datetime.now().strftime("%Y-%m-%d %H:%M")}')
    rtl(p)

    rtl(d.add_heading("خلاصه وضعیت", 1))
    score = health.get("score")
    label = health.get("label", "—")
    p = d.add_paragraph(f'امتیاز سلامت: {score if score is not None else "قابل ارزیابی نیست"} / 100 — {label}')
    rtl(p)
    p = d.add_paragraph(f'فرمول: {health.get("formula", "")}')
    rtl(p)
    p = d.add_paragraph(f'تعداد صفحات بررسی‌شده: {health.get("pages", len(pages_df) if pages_df is not None else 0)}')
    rtl(p)
    if stats:
        p = d.add_paragraph(f"آمار خزش: {stats}")
        rtl(p)

    rtl(d.add_heading("امتیاز بخش‌ها", 1))
    for name, sec in (health.get("sections") or {}).items():
        val = sec.get("score")
        ev = "قابل ارزیابی" if sec.get("evaluable") else "داده ناکافی"
        p = d.add_paragraph(f'{name}: {val if val is not None else "—"} (وزن {sec.get("weight")}) — {ev}')
        rtl(p)

    rtl(d.add_heading("کسری‌های امتیاز", 1))
    ded = health.get("deductions") or []
    if not ded:
        p = d.add_paragraph("کسر معناداری ثبت نشد.")
        rtl(p)
    else:
        for item in ded[:30]:
            p = d.add_paragraph(f'- [{item.get("section")}] {item.get("reason")} (−{item.get("penalty")})')
            rtl(p)

    if issues_df is not None and len(issues_df):
        rtl(d.add_heading("اولویت اقدامات (نمونه)", 1))
        cols = [c for c in issues_df.columns if c in ("url", "type", "evidence", "priority")] or list(
            issues_df.columns
        )[:4]
        t = d.add_table(rows=0, cols=len(cols))
        t.style = "Table Grid"
        pr = t._tbl.tblPr
        e = OxmlElement("w:bidiVisual")
        pr.append(e)
        cells = t.add_row().cells
        for cell, v in zip(cells, cols):
            cell.text = str(v)
            rtl(cell.paragraphs[0])
        for _, row in issues_df[cols].head(40).iterrows():
            cells = t.add_row().cells
            for cell, c in zip(cells, cols):
                cell.text = str(row.get(c, ""))[:200]
                rtl(cell.paragraphs[0])

    rtl(d.add_heading("پیشنهاد اجرایی", 1))
    for line in [
        "ابتدا خطاهای HTTP و لینک‌های شکسته را رفع کنید.",
        "عنوان، متا و H1های خالی یا تکراری را اولویت‌بندی کنید.",
        "صفحات عمیق و بدون لینک داخلی را در معماری لینک بررسی کنید.",
        "پس از اصلاحات، خزش مجدد و مقایسه دوره‌ای انجام دهید.",
    ]:
        p = d.add_paragraph("• " + line)
        rtl(p)

    b = BytesIO()
    d.save(b)
    return b.getvalue()
