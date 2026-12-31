"""Regression tests for the high-priority review fixes."""

from __future__ import annotations

import threading

import pandas as pd
import pytest
import requests
from fastapi.testclient import TestClient

from services.paths import DATA_DIR

# --- data location -----------------------------------------------------------


def test_db_and_jobs_live_under_data_dir():
    import services.db as db
    from crawler import worker

    assert db.DB_PATH.parent == DATA_DIR
    assert worker.JOBS_DIR == DATA_DIR / "jobs"


def test_persistent_modules_use_data_dir():
    import services.notifications as notifications
    import services.notify_channels as notify_channels
    import services.scheduler as scheduler

    for path in (notifications.FILE, scheduler.FILE, notify_channels.SETTINGS_PATH):
        assert path.parent == DATA_DIR


# --- database ----------------------------------------------------------------


def test_snapshot_round_trip_and_missing_snapshot_message():
    import services.db as db

    db.init()
    pid = db.execute("INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)", ("t", "", "", db.now()))
    df = pd.DataFrame({"url": ["https://a.test/"], "clicks": [3]})
    sid = db.save_snapshot(pid, "s", "gsc", df, "f.csv#sha256:abc")
    back = db.load_snapshot(sid)
    assert back["url"].tolist() == ["https://a.test/"]
    with pytest.raises(ValueError, match="پیدا نشد"):
        db.load_snapshot(999999)


# --- CORS --------------------------------------------------------------------


def test_cors_rejects_foreign_origin_and_never_allows_credentials():
    from api.main import app

    with TestClient(app) as client:
        evil = client.get("/health", headers={"Origin": "https://evil.example"})
        assert evil.headers.get("access-control-allow-origin") is None
        assert "access-control-allow-credentials" not in evil.headers

        ok = client.get("/health", headers={"Origin": "http://localhost:8502"})
        assert ok.headers.get("access-control-allow-origin") == "http://localhost:8502"


# --- SSRF guard --------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://localhost:8000/",
        "http://10.0.0.5/admin",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "file:///etc/passwd",
        "ftp://8.8.8.8/",
    ],
)
def test_url_guard_blocks_internal_addresses(url):
    from services.url_guard import UnsafeURLError, assert_public_url

    with pytest.raises(UnsafeURLError):
        assert_public_url(url)


def test_url_guard_allows_public_literal_ip():
    from services.url_guard import assert_public_url

    assert_public_url("https://8.8.8.8/")  # literal IP: no DNS lookup needed


class _FakeResp:
    def __init__(self, status=200, headers=None):
        self.status_code = status
        self.headers = headers or {}


def test_safe_get_checks_redirect_target_before_requesting_it(monkeypatch):
    import crawler.engine as engine

    requested = []

    def fake_hop(session, url, timeout, host, ip):
        requested.append(url)
        return _FakeResp(302, {"Location": "http://127.0.0.1:8000/projects"})

    monkeypatch.setattr(engine, "_hop_get", fake_hop)
    with pytest.raises(requests.exceptions.RequestException):
        engine._safe_get(requests.Session(), "https://8.8.8.8/start", timeout=5)
    # The internal redirect target must be rejected before any request is made to it.
    assert requested == ["https://8.8.8.8/start"]


# --- DNS-rebinding protection: connect to the validated IP ---------------------


def _serve(handler_cls, tls_cert=None):
    import http.server
    import ssl
    import threading

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    if tls_cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(*tls_cert)
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _echo_handler(seen):
    import http.server

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.headers.get("Host"))
            body = b"<html><title>Pinned</title></html>" * 4000  # > a few KB
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    return H


def test_pinned_http_connects_to_validated_ip_not_hostname(monkeypatch):
    import crawler.engine as engine

    seen = []
    server = _serve(_echo_handler(seen))
    try:
        port = server.server_address[1]
        # "pinned.example" does not resolve in this sandbox. Success therefore proves the
        # connection went to the validated IP, not to a fresh DNS lookup.
        monkeypatch.setattr(engine, "assert_public_url", lambda url: ("pinned.example", port, "127.0.0.1"))
        resp = engine._safe_get(requests.Session(), f"http://pinned.example:{port}/", timeout=5)
        assert resp.status_code == 200
        assert seen and seen[0].startswith("pinned.example")
    finally:
        server.shutdown()
        server.server_close()


def test_response_size_cap_on_real_connection(monkeypatch):
    import http.server

    import crawler.engine as engine

    max_bytes = engine.MAX_BODY_BYTES

    class BigH(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            chunk = b"x" * 65536
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            try:
                for _ in range(max_bytes // 65536 + 2):
                    self.wfile.write(chunk)
            except OSError:
                pass

        def log_message(self, *a):
            pass

    server = _serve(BigH)
    try:
        port = server.server_address[1]
        monkeypatch.setattr(engine, "assert_public_url", lambda url: ("big.example", port, "127.0.0.1"))
        with pytest.raises(requests.exceptions.RequestException, match="بزرگ‌تر"):
            engine._safe_get(requests.Session(), f"http://big.example:{port}/", timeout=5)
    finally:
        server.shutdown()
        server.server_close()


def _make_cert(tmp_path, cn):
    import shutil

    if not shutil.which("openssl"):
        pytest.skip("openssl not available")
    key, cert = tmp_path / "k.pem", tmp_path / "c.pem"
    import subprocess

    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-keyout",
            str(key),
            "-out",
            str(cert),
            "-subj",
            f"/CN={cn}",
            "-addext",
            f"subjectAltName=DNS:{cn}",
        ],
        check=True,
        capture_output=True,
    )
    return cert, key


def test_pinned_https_verifies_the_original_hostname(monkeypatch, tmp_path):
    import crawler.engine as engine

    cert, key = _make_cert(tmp_path, "pinned.example")
    seen = []
    server = _serve(_echo_handler(seen), tls_cert=(str(cert), str(key)))
    try:
        port = server.server_address[1]
        session = requests.Session()
        session.verify = str(cert)  # trust our test CA
        monkeypatch.setattr(engine, "assert_public_url", lambda url: ("pinned.example", port, "127.0.0.1"))
        resp = engine._safe_get(session, f"https://pinned.example:{port}/", timeout=5)
        assert resp.status_code == 200
    finally:
        server.shutdown()
        server.server_close()


def test_pinned_https_rejects_certificate_for_another_name(monkeypatch, tmp_path):
    import crawler.engine as engine

    cert, key = _make_cert(tmp_path, "pinned.example")
    server = _serve(_echo_handler([]), tls_cert=(str(cert), str(key)))
    try:
        port = server.server_address[1]
        session = requests.Session()
        session.verify = str(cert)
        # The IP is right, but the certificate is not for the name we asked for.
        monkeypatch.setattr(engine, "assert_public_url", lambda url: ("other.example", port, "127.0.0.1"))
        with pytest.raises(requests.exceptions.RequestException):
            engine._safe_get(session, f"https://other.example:{port}/", timeout=5)
    finally:
        server.shutdown()
        server.server_close()


# --- ingest encodings --------------------------------------------------------


class _Upload:
    def __init__(self, data: bytes, name: str):
        self._data = data
        self.name = name

    def getvalue(self):
        return self._data


def test_cp1256_persian_csv_with_even_length_is_read_correctly():
    from services import ingest

    text = "url,query,clicks\nhttps://ex.test/a,سنگ قبر,40\nhttps://ex.test/bb,سنگ مرمر,12\n"
    raw = text.encode("cp1256")
    if len(raw) % 2:
        raw += b" "  # force the even length that used to be mis-decoded as UTF-16
    df = ingest.read_file(_Upload(raw, "gsc.csv"))
    assert df.iloc[0]["query"] == "سنگ قبر"


def test_utf16_with_bom_is_read():
    from services import ingest

    raw = "url,clicks\nhttps://ex.test/a,1\n".encode("utf-16")  # includes BOM
    df = ingest.read_file(_Upload(raw, "x.csv"))
    assert df["url"].tolist() == ["https://ex.test/a"]


def test_empty_file_gives_persian_error():
    from services import ingest

    with pytest.raises(ValueError, match="خالی"):
        ingest.read_file(_Upload(b"", "empty.csv"))


# --- Frog column mapping -----------------------------------------------------


def test_frog_rename_map_keeps_user_choice_translatable():
    from domain import frog_import

    cols = ["Address", "Status Code", "Title 1", "My Col"]
    renames = frog_import.frog_rename_map(cols)
    assert renames["Address"] == "url"
    assert renames["Title 1"] == "title"
    assert "My Col" not in renames  # untouched columns are not renamed


# --- notifications -----------------------------------------------------------


def test_email_html_escapes_crawled_values():
    from services import notify_channels

    html = notify_channels._html_email("T", "I", [("عنوان صفحه", "<img src=x onerror=alert(1)>")])
    assert "<img src=x" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html


def test_blank_password_keeps_stored_password():
    from services import notify_channels

    notify_channels.save_settings({"smtp_host": "smtp.test", "smtp_password": "secret-1"})
    notify_channels.save_settings({"smtp_host": "smtp.test", "smtp_password": "  "})
    assert notify_channels.load_settings()["smtp_password"] == "secret-1"


def test_settings_file_is_owner_only():
    import os
    import stat

    from services import notify_channels

    notify_channels.save_settings({"smtp_host": "smtp.test"})
    mode = stat.S_IMODE(os.stat(notify_channels.SETTINGS_PATH).st_mode)
    assert mode & 0o077 == 0


def test_telegram_token_is_redacted_from_errors():
    from services.notify_channels import _redact_token

    msg = "connection failed for https://api.telegram.org/bot123456:ABC-def_x/sendMessage"
    out = _redact_token(msg, "123456:ABC-def_x")
    assert "ABC-def_x" not in out
    assert "123456:" not in out


# --- job file concurrency ----------------------------------------------------


def test_concurrent_job_updates_keep_file_valid_and_cancel_flag():
    from crawler import worker

    job_id = "concur000001"
    worker._write(job_id, {"id": job_id, "status": "running", "cancel": False, "events": []})

    def progress(n):
        for i in range(40):
            done = n * 100 + i
            worker._update(job_id, lambda j, d=done: j.update(progress={"done": d}))

    threads = [threading.Thread(target=progress, args=(n,)) for n in range(4)]
    cancel = threading.Thread(target=worker.cancel_job, args=(job_id,))
    for t in threads:
        t.start()
    cancel.start()
    for t in threads + [cancel]:
        t.join()

    job = worker._read(job_id)
    assert job is not None, "job file must stay valid JSON"
    assert job["cancel"] is True
    assert job["status"] == "cancelling"
    assert not list(worker.JOBS_DIR.glob(".*.tmp")), "no temp files left behind"


# --- snapshot digest + demo project -------------------------------------------


def test_migration_backfills_digest_from_legacy_filename(tmp_path, monkeypatch):
    import sqlite3

    import services.db as db

    legacy = tmp_path / "legacy.sqlite3"
    raw = sqlite3.connect(legacy)
    raw.executescript(
        """CREATE TABLE projects(id INTEGER PRIMARY KEY,name TEXT NOT NULL,domain TEXT,client TEXT,created TEXT);
        CREATE TABLE snapshots(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),name TEXT,kind TEXT,created TEXT,rows TEXT,filename TEXT);
        CREATE TABLE records(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),kind TEXT,payload TEXT,created TEXT);
        CREATE TABLE mappings(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),name TEXT,payload TEXT);
        INSERT INTO projects(id,name) VALUES (1,'old');
        INSERT INTO snapshots(project,name,kind,created,rows,filename) VALUES (1,'a.csv','gsc','2026-01-01','{}','a.csv#sha256:deadbeef');"""
    )
    raw.commit()
    raw.close()

    monkeypatch.setattr(db, "DB_PATH", legacy)
    db.init()
    rows = db.query("SELECT digest FROM snapshots WHERE project=1")
    assert rows[0]["digest"] == "deadbeef"


def test_duplicate_lookup_is_scoped_to_project_and_digest():
    import pandas as pd

    import services.db as db
    from services import ingest

    db.init()
    p1 = db.execute("INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)", ("dup-a", "", "", db.now()))
    p2 = db.execute("INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)", ("dup-b", "", "", db.now()))
    df = pd.DataFrame({"url": ["https://a.test/"]})
    sid = db.save_snapshot(p1, "f.csv", "gsc", df, "f.csv#sha256:cafe01", digest="cafe01")

    hit = ingest.find_duplicate_snapshot(p1, "cafe01", db.query)
    assert hit is not None and hit["id"] == sid
    assert ingest.find_duplicate_snapshot(p2, "cafe01", db.query) is None
    assert ingest.find_duplicate_snapshot(p1, "nothere", db.query) is None


def test_demo_data_never_lands_in_a_real_project():
    import pandas as pd

    import services.db as db

    db.init()
    real = db.execute(
        "INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)", ("real-proj", "", "", db.now())
    )
    demo_pid = db.get_or_create_demo_project()
    assert demo_pid != real
    assert db.get_or_create_demo_project() == demo_pid  # idempotent
    db.save_snapshot(demo_pid, "[DEMO] x", "gsc", pd.DataFrame({"url": ["u"]}), "demo")
    real_rows = db.query("SELECT id FROM snapshots WHERE project=?", (real,))
    assert real_rows == []


def test_aliases_have_no_duplicate_keys():
    """A repeated key in the ALIASES literal silently drops the earlier entry."""
    import ast
    from collections import Counter
    from pathlib import Path

    tree = ast.parse((Path(__file__).resolve().parents[1] / "services" / "ingest.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "ALIASES" for t in node.targets):
            keys = [k.value for k in node.value.keys if isinstance(k, ast.Constant)]
            dupes = [k for k, n in Counter(keys).items() if n > 1]
            assert not dupes, f"duplicate ALIASES keys: {dupes}"
            return
    raise AssertionError("ALIASES literal not found")
