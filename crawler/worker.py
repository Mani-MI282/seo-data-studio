"""Background crawl worker — thread local OR Redis queue."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from crawler.engine import CrawlConfig, run_crawl
from services.paths import DATA_DIR

JOBS_DIR = DATA_DIR / "jobs"
JOBS_DIR.mkdir(parents=True, exist_ok=True)

_lock = threading.Lock()
_threads: dict[str, threading.Thread] = {}
_redis_listener_started = False
REDIS_QUEUE = os.environ.get("REDIS_QUEUE", "seo:crawl:jobs")


def _path(job_id: str) -> Path:
    return JOBS_DIR / f"{job_id}.json"


# Serialises job-file writes. Several threads (progress, UI cancel, Redis listener)
# touch the same job file; a shared temp name plus unlocked read-modify-write lost
# updates and could corrupt the JSON.
_io_lock = threading.RLock()


def _write(job_id: str, payload: dict) -> None:
    p = _path(job_id)
    with _io_lock:
        fd, tmp = tempfile.mkstemp(dir=JOBS_DIR, prefix=f".{job_id}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, p)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise


def _update(job_id: str, mutate) -> Optional[dict]:
    """Atomic read-modify-write of a job file."""
    with _io_lock:
        job = _read(job_id)
        if job is None:
            return None
        mutate(job)
        _write(job_id, job)
        return job


def _read(job_id: str) -> Optional[dict]:
    p = _path(job_id)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _redis_client():
    url = os.environ.get("REDIS_URL", "").strip()
    if not url:
        return None
    try:
        import redis

        r = redis.Redis.from_url(url, decode_responses=True)
        r.ping()
        return r
    except Exception:
        return None


def redis_status() -> dict:
    r = _redis_client()
    if not r:
        return {"enabled": False, "detail": "REDIS_URL نیست یا redis در دسترس نیست — حالت thread"}
    try:
        return {
            "enabled": True,
            "detail": f"connected · queue={REDIS_QUEUE} · llen={r.llen(REDIS_QUEUE)}",
        }
    except Exception as e:
        return {"enabled": False, "detail": str(e)}


def list_jobs(project_id: Optional[int] = None, limit: int = 20) -> list[dict]:
    rows = []
    for f in sorted(JOBS_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if project_id is not None and d.get("project_id") != project_id:
                continue
            rows.append(
                {
                    "id": d.get("id"),
                    "project_id": d.get("project_id"),
                    "status": d.get("status"),
                    "start_url": d.get("start_url"),
                    "done": d.get("progress", {}).get("done", 0),
                    "created": d.get("created"),
                    "finished": d.get("finished"),
                    "stopped_reason": d.get("stopped_reason", ""),
                    "backend": d.get("backend", "thread"),
                }
            )
        except Exception:
            continue
        if len(rows) >= limit:
            break
    return rows


def get_job(job_id: str) -> Optional[dict]:
    return _read(job_id)


def cancel_job(job_id: str) -> bool:
    def mark(job: dict) -> None:
        job["cancel"] = True
        if job.get("status") == "running":
            job["status"] = "cancelling"

    return _update(job_id, mark) is not None


def _ensure_redis_listener() -> None:
    global _redis_listener_started
    if _redis_listener_started:
        return
    if not _redis_client():
        return

    def loop():
        while True:
            client = _redis_client()
            if not client:
                time.sleep(3)
                continue
            try:
                item = client.brpop(REDIS_QUEUE, timeout=5)
                if not item:
                    continue
                _, job_id = item
                _run(job_id)
            except Exception:
                time.sleep(2)

    t = threading.Thread(target=loop, daemon=True, name="redis-crawl-listener")
    t.start()
    _redis_listener_started = True


def start_job(project_id: int, cfg_dict: dict, patterns: Optional[list] = None) -> str:
    job_id = uuid.uuid4().hex[:12]
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    job = {
        "id": job_id,
        "project_id": project_id,
        "status": "queued",
        "stage": "queue",
        "start_url": cfg_dict.get("start_url"),
        "config": cfg_dict,
        "patterns": patterns or [],
        "created": now,
        "finished": None,
        "cancel": False,
        "progress": {"done": 0, "queued": 0, "url": "", "status": None, "errors": 0},
        "events": [],
        "result_pages": [],
        "result_links": [],
        "result_images": [],
        "stats": {},
        "stopped_reason": "",
        "error": None,
        "backend": "thread",
    }
    _write(job_id, job)

    r = _redis_client()
    if r:
        job["backend"] = "redis"
        _write(job_id, job)
        _ensure_redis_listener()
        r.lpush(REDIS_QUEUE, job_id)
        return job_id

    t = threading.Thread(target=_run, args=(job_id,), daemon=True, name=f"crawl-{job_id}")
    with _lock:
        _threads[job_id] = t
    t.start()
    return job_id


def _run(job_id: str) -> None:
    job = _read(job_id)
    if not job:
        return
    job["status"] = "running"
    job["stage"] = "fetch"
    _write(job_id, job)

    try:
        raw_cfg = job["config"] or {}
        allowed = set(CrawlConfig.__dataclass_fields__.keys())
        cfg = CrawlConfig(**{k: v for k, v in raw_cfg.items() if k in allowed})
        if job.get("patterns") and not getattr(cfg, "custom_patterns", None):
            cfg.custom_patterns = job.get("patterns")

        def on_progress(info: dict) -> None:
            def apply(j: dict) -> None:
                j["progress"] = info
                # Do not overwrite a pending cancel with "running".
                if not j.get("cancel"):
                    j["status"] = "running"
                if len(j.get("events", [])) < 200:
                    j.setdefault("events", []).append(
                        f"{info.get('done')}: {info.get('status')} {info.get('url', '')[:100]}"
                    )

            _update(job_id, apply)

        def should_stop() -> bool:
            j = _read(job_id)
            return bool(j and j.get("cancel"))

        def on_stage(name: str) -> None:
            _update(job_id, lambda j: j.__setitem__("stage", name))

        result = run_crawl(cfg, on_progress=on_progress, should_stop=should_stop, on_stage=on_stage)

        _update(job_id, lambda j: j.__setitem__("stage", "save"))
        j = _read(job_id) or job
        j["status"] = "cancelled" if j.get("cancel") else "completed"
        j["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        j["result_pages"] = result.pages
        j["result_links"] = result.links[:5000]
        j["result_images"] = result.images[:3000]
        j["stats"] = result.stats
        j["stopped_reason"] = result.stopped_reason
        j["events"] = (j.get("events") or []) + result.events[-30:]
        j["stage"] = "done"
        _write(job_id, j)
        try:
            import services.notifications as notifications

            notifications.add(
                j.get("project_id"),
                "خزش تمام شد" if j["status"] == "completed" else f"خزش {j['status']}",
                f"Job {job_id} · {j.get('start_url')} · {j.get('stats')}",
                "success" if j["status"] == "completed" else "warning",
            )
        except Exception:
            pass
        if j.get("status") == "completed" and j.get("result_pages"):
            try:
                import services.post_crawl as post_crawl

                auto = post_crawl.run_post_crawl(
                    int(j.get("project_id")),
                    j.get("result_pages") or [],
                    stats=j.get("stats") or {},
                    job_id=job_id,
                )
                j["post_crawl"] = {
                    "tasks_created": auto.get("tasks_created"),
                    "health": auto.get("health"),
                    "report_path": auto.get("report_path"),
                    "telegram": auto.get("telegram"),
                    "email": auto.get("email"),
                    "rag_chunks": (auto.get("rag") or {}).get("chunks"),
                }
                _write(job_id, j)
            except Exception as e:
                j["post_crawl_error"] = str(e)
                _write(job_id, j)
    except Exception as e:
        j = _read(job_id) or job
        j["status"] = "failed"
        j["stage"] = "failed"
        j["error"] = str(e)
        j["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write(job_id, j)
        try:
            import services.notifications as notifications

            notifications.add(j.get("project_id"), "خزش ناموفق", str(e), "danger")
        except Exception:
            pass
    finally:
        with _lock:
            _threads.pop(job_id, None)
