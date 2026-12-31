import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json

from services.rag.rag_vector import _cosine, _hash_embed, build_vectors, vector_search


def test_hash_cosine():
    a = _hash_embed("broken link 404")
    b = _hash_embed("404 broken page")
    assert _cosine(a, b) > 0.1


def test_build_and_search(tmp_path):
    (tmp_path / "chunks.jsonl").write_text(
        json.dumps({"type": "page", "text": "url /x status 404 title missing", "url": "/x"}, ensure_ascii=False)
        + "\n"
        + json.dumps({"type": "health", "text": "امتیاز سلامت 80"}, ensure_ascii=False),
        encoding="utf-8",
    )
    info = build_vectors(tmp_path, mode="local_hash")
    assert info["count"] == 2
    hits = vector_search(tmp_path, "404", top_k=2)
    assert hits
