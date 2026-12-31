import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

import services.db as db
from api.main import app

client = TestClient(app)


def test_root_and_health():
    r = client.get("/")
    assert r.status_code == 200
    assert "docs" in r.json()
    h = client.get("/health")
    assert h.status_code == 200
    assert "status" in h.json()


def test_create_and_list_project():
    db.init()
    r = client.post("/projects", json={"name": "API Test", "domain": "example.com", "client": ""})
    assert r.status_code == 200
    pid = r.json()["id"]
    lst = client.get("/projects")
    assert lst.status_code == 200
    assert any(p["id"] == pid for p in lst.json())
    one = client.get(f"/projects/{pid}")
    assert one.status_code == 200
    snaps = client.get(f"/projects/{pid}/snapshots")
    assert snaps.status_code == 200
