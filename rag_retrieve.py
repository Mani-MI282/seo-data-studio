"""Simple project-scoped retrieval over chunks.jsonl — no embedding required."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def _tokens(text: str) -> set[str]:
    text = (text or "").lower()
    # Persian/English-ish tokens
    parts = re.findall(r"[\w\u0600-\u06FF]+", text, flags=re.UNICODE)
    return {p for p in parts if len(p) > 1}


def load_chunks(export_dir: Path) -> list[dict[str, Any]]:
    path = export_dir / "chunks.jsonl"
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def retrieve(
    export_dir: Path,
    query: str,
    top_k: int = 8,
    type_filter: str | None = None,
) -> list[dict[str, Any]]:
    """
    Rank chunks by token overlap + light boosts for url/type match.
    Returns list of {score, chunk}.
    """
    q = (query or "").strip()
    if not q:
        return []
    q_toks = _tokens(q)
    if not q_toks:
        return []

    chunks = load_chunks(export_dir)
    scored: list[tuple[float, dict]] = []
    for ch in chunks:
        if type_filter and ch.get("type") != type_filter:
            continue
        text = str(ch.get("text") or "")
        t_toks = _tokens(text)
        if not t_toks:
            continue
        overlap = len(q_toks & t_toks)
        if overlap == 0:
            # substring fallback
            if q.lower() not in text.lower() and not any(
                tok in text.lower() for tok in q_toks if len(tok) > 3
            ):
                continue
            overlap = 0.5
        score = overlap / max(len(q_toks), 1)
        # boosts
        url = str(ch.get("url") or "")
        if url and any(tok in url.lower() for tok in q_toks):
            score += 0.35
        if ch.get("type") in ("issue_summary", "health", "task") and overlap:
            score += 0.15
        if q.lower() in text.lower():
            score += 0.25
        scored.append((score, ch))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [{"score": round(s, 3), "chunk": c} for s, c in scored[:top_k]]


def format_context(hits: list[dict[str, Any]], max_chars: int = 6000) -> str:
    parts = []
    total = 0
    for i, h in enumerate(hits, 1):
        c = h["chunk"]
        block = (
            f"[{i}] type={c.get('type')} score={h['score']} url={c.get('url') or '-'}\n"
            f"{c.get('text')}\n"
        )
        if total + len(block) > max_chars:
            break
        parts.append(block)
        total += len(block)
    return "\n".join(parts)


def answer_extractive(query: str, hits: list[dict[str, Any]]) -> str:
    """Offline answer: show ranked evidence without LLM."""
    if not hits:
        return "چیزی مرتبط در بسته RAG این پروژه پیدا نشد. اول «ساخت بسته RAG» را بزنید یا کوئری را عوض کنید."
    lines = [f"نتایج بازیابی برای: **{query}**", ""]
    for i, h in enumerate(hits, 1):
        c = h["chunk"]
        lines.append(
            f"**{i}. [{c.get('type')}]** امتیاز `{h['score']}`"
            + (f" · `{c.get('url')}`" if c.get("url") else "")
        )
        text = str(c.get("text") or "")
        lines.append(text[:500] + ("…" if len(text) > 500 else ""))
        lines.append("")
    return "\n".join(lines)
