"""SEO health score (0–100) from crawl / issue tables — transparent formula."""

from __future__ import annotations

from typing import Any

import pandas as pd

from services.ingest import num


def _pct(bad: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return 100.0 * bad / total


def score_from_crawl(df: pd.DataFrame) -> dict[str, Any]:
    """
    Compute health score from a crawl snapshot DataFrame.
    Missing data sections are marked not_evaluable — never forced to 0 or 100.
    """
    if df is None or len(df) == 0:
        return {
            "score": None,
            "label": "قابل ارزیابی نیست",
            "coverage": 0,
            "sections": {},
            "formula": "داده خزش موجود نیست",
            "deductions": [],
        }

    n = len(df)
    deductions: list[dict] = []
    sections: dict[str, Any] = {}

    # --- Technical (weight 40) ---
    tech_score = 100.0
    if "status" in df.columns:
        st = num(df["status"])
        err4 = int((st >= 400).sum())
        err5 = int((st >= 500).sum())
        rate = _pct(err4, n)
        tech_score -= min(40, rate * 1.2)
        if err4:
            deductions.append(
                {"section": "فنی", "reason": f"خطای HTTP ≥400: {err4}", "penalty": round(min(40, rate * 1.2), 1)}
            )
        if err5:
            tech_score -= min(15, _pct(err5, n))
            deductions.append(
                {"section": "فنی", "reason": f"خطای 5xx: {err5}", "penalty": round(min(15, _pct(err5, n)), 1)}
            )
        sections["فنی"] = {"score": round(max(0, tech_score), 1), "weight": 40, "evaluable": True}
    else:
        sections["فنی"] = {"score": None, "weight": 40, "evaluable": False}

    # --- Content (weight 35) ---
    content_score = 100.0
    content_ok = False
    for col, label, pen in [
        ("title", "عنوان خالی", 25),
        ("meta", "متای خالی", 15),
        ("h1", "H1 خالی", 20),
    ]:
        if col in df.columns:
            content_ok = True
            empty = int(df[col].astype(str).str.strip().isin(["", "nan", "None"]).sum())
            if empty:
                p = min(pen, _pct(empty, n) * (pen / 50))
                content_score -= p
                deductions.append({"section": "محتوا", "reason": f"{label}: {empty}", "penalty": round(p, 1)})
            # duplicates
            vals = df[col].astype(str).str.strip()
            mask = vals.ne("") & vals.ne("nan") & vals.duplicated(keep=False)
            dup = int(mask.sum())
            if dup:
                p = min(12, _pct(dup, n) * 0.3)
                content_score -= p
                deductions.append(
                    {"section": "محتوا", "reason": f"{label.replace('خالی','تکراری')}: {dup}", "penalty": round(p, 1)}
                )
    if "word_count" in df.columns:
        content_ok = True
        thin = int((num(df["word_count"]) < 50).sum())
        if thin:
            p = min(15, _pct(thin, n) * 0.4)
            content_score -= p
            deductions.append({"section": "محتوا", "reason": f"کم‌محتوا (<50 کلمه): {thin}", "penalty": round(p, 1)})
    sections["محتوا"] = {
        "score": round(max(0, content_score), 1) if content_ok else None,
        "weight": 35,
        "evaluable": content_ok,
    }

    # --- Links (weight 15) ---
    link_score = 100.0
    link_ok = False
    if "internal_links" in df.columns:
        link_ok = True
        zero_in = int((num(df["internal_links"]) == 0).sum()) if "internal_links" in df.columns else 0
        # pages with zero internal outlinks (except maybe home) — soft signal
        if zero_in and n > 1:
            p = min(20, _pct(zero_in, n) * 0.25)
            link_score -= p
            deductions.append(
                {
                    "section": "لینک",
                    "reason": f"صفحات بدون لینک خروجی داخلی مشاهده‌شده: {zero_in}",
                    "penalty": round(p, 1),
                }
            )
    if "depth" in df.columns:
        link_ok = True
        deep = int((num(df["depth"]) > 4).sum())
        if deep:
            p = min(15, _pct(deep, n) * 0.35)
            link_score -= p
            deductions.append({"section": "لینک", "reason": f"عمق > 4: {deep}", "penalty": round(p, 1)})
    sections["لینک"] = {
        "score": round(max(0, link_score), 1) if link_ok else None,
        "weight": 15,
        "evaluable": link_ok,
    }

    # --- Structure / schema (weight 10) ---
    struct_score = 100.0
    struct_ok = False
    if "canonical" in df.columns:
        struct_ok = True
        empty_c = int(df["canonical"].astype(str).str.strip().isin(["", "nan", "None"]).sum())
        if empty_c:
            p = min(30, _pct(empty_c, n) * 0.4)
            struct_score -= p
            deductions.append({"section": "ساختار", "reason": f"بدون Canonical: {empty_c}", "penalty": round(p, 1)})
    if "schema_types" in df.columns:
        struct_ok = True
        no_schema = int(df["schema_types"].astype(str).str.strip().isin(["", "nan", "None"]).sum())
        # soft: not all pages need schema
        if no_schema == n and n > 0:
            struct_score -= 10
            deductions.append({"section": "ساختار", "reason": "هیچ Schema مشاهده نشد", "penalty": 10})
    sections["ساختار"] = {
        "score": round(max(0, struct_score), 1) if struct_ok else None,
        "weight": 10,
        "evaluable": struct_ok,
    }

    # Weighted average of evaluable sections only
    total_w = 0.0
    weighted = 0.0
    for sec in sections.values():
        if sec["evaluable"] and sec["score"] is not None:
            total_w += sec["weight"]
            weighted += sec["score"] * sec["weight"]
    if total_w <= 0:
        overall = None
        label = "قابل ارزیابی نیست"
    else:
        overall = round(weighted / total_w, 1)
        if overall >= 85:
            label = "سالم"
        elif overall >= 70:
            label = "قابل قبول"
        elif overall >= 50:
            label = "نیازمند بهبود"
        else:
            label = "بحرانی"

    return {
        "score": overall,
        "label": label,
        "coverage": round(100 * total_w / 100, 1),  # max weight sum is 100
        "sections": sections,
        "deductions": deductions,
        "pages": n,
        "formula": "میانگین وزنی بخش‌های قابل ارزیابی: فنی40 · محتوا35 · لینک15 · ساختار10",
    }
