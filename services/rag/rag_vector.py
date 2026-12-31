"""
Vector retrieval for project RAG packages.

Modes:
1) local_hash — always available, no API, fixed-dim hashed bag-of-words vectors
2) openai — real embedding API when user provides key (text-embedding-3-small)

Vectors stored beside chunks: data/exports/project_N/vectors.json
"""

from __future__ import annotations

import json
import math
import re
import urllib.request
from pathlib import Path
from typing import Any, Optional

from services.rag.rag_retrieve import _tokens, load_chunks


def _hash_embed(text: str, dim: int = 384) -> list[float]:
    vec = [0.0] * dim
    for tok in _tokens(text):
        h = hash(tok) % dim
        vec[h] += 1.0
        # bigram-ish second slot
        h2 = hash(tok[::-1]) % dim
        vec[h2] += 0.5
    # L2 norm
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def _cosine(a: list[float], b: list[float]) -> float:
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    return sum(a[i] * b[i] for i in range(n))


def openai_embed(texts: list[str], api_key: str, model: str = "text-embedding-3-small") -> list[list[float]]:
    body = json.dumps({"model": model, "input": texts}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/embeddings",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key.strip()}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    ordered = sorted(data["data"], key=lambda x: x["index"])
    return [row["embedding"] for row in ordered]


def build_vectors(
    export_dir: Path,
    mode: str = "local_hash",
    api_key: str = "",
    batch_size: int = 32,
) -> dict[str, Any]:
    chunks = load_chunks(export_dir)
    vectors: list[dict[str, Any]] = []
    if mode == "openai" and api_key.strip():
        texts = [str(c.get("text") or "")[:8000] for c in chunks]
        embeds: list[list[float]] = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            embeds.extend(openai_embed(batch, api_key))
        for c, e in zip(chunks, embeds):
            vectors.append(
                {
                    "id": c.get("url") or c.get("type"),
                    "type": c.get("type"),
                    "vector": e,
                    "text": c.get("text"),
                    "url": c.get("url"),
                    "meta": {k: c.get(k) for k in ("snapshot_id", "record_id", "project_id")},
                }
            )
        backend = "openai"
    else:
        for c in chunks:
            e = _hash_embed(str(c.get("text") or ""))
            vectors.append(
                {
                    "id": c.get("url") or c.get("type"),
                    "type": c.get("type"),
                    "vector": e,
                    "text": c.get("text"),
                    "url": c.get("url"),
                    "meta": {k: c.get(k) for k in ("snapshot_id", "record_id", "project_id")},
                }
            )
        backend = "local_hash"

    out = {
        "backend": backend,
        "dim": len(vectors[0]["vector"]) if vectors else 0,
        "count": len(vectors),
        "items": vectors,
    }
    path = export_dir / "vectors.json"
    path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return {"backend": backend, "count": len(vectors), "dim": out["dim"], "path": str(path)}


def load_vectors(export_dir: Path) -> Optional[dict]:
    path = export_dir / "vectors.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def vector_search(
    export_dir: Path,
    query: str,
    top_k: int = 8,
    api_key: str = "",
) -> list[dict[str, Any]]:
    store = load_vectors(export_dir)
    if not store or not store.get("items"):
        return []
    backend = store.get("backend") or "local_hash"
    if backend == "openai" and api_key.strip():
        qv = openai_embed([query], api_key)[0]
    else:
        qv = _hash_embed(query)

    scored = []
    for item in store["items"]:
        s = _cosine(qv, item.get("vector") or [])
        if s <= 0:
            continue
        scored.append(
            {
                "score": round(float(s), 4),
                "chunk": {
                    "type": item.get("type"),
                    "text": item.get("text"),
                    "url": item.get("url"),
                    **(item.get("meta") or {}),
                },
            }
        )
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]
