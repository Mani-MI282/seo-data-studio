import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json

from services.rag.rag_retrieve import retrieve


def test_retrieve_basic(tmp_path):
    p = tmp_path / "chunks.jsonl"
    rows = [
        {"project_id": 1, "type": "page", "text": "URL: https://a.com status 404 title empty", "url": "https://a.com"},
        {"project_id": 1, "type": "health", "text": "امتیاز سلامت: 70 برچسب: قابل قبول"},
    ]
    p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    hits = retrieve(tmp_path, "404", top_k=5)
    assert hits and "404" in hits[0]["chunk"]["text"]
    hits2 = retrieve(tmp_path, "سلامت", top_k=5)
    assert any(h["chunk"]["type"] == "health" for h in hits2)
