"""Small JSON-backed store for jobs, ranked candidates, and hiring feedback."""

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.config import get_settings

DATA_FILE = Path(get_settings().hirescreen_data_file)
_LOCK = threading.RLock()


def _read() -> dict:
    if not DATA_FILE.exists():
        return {"jobs": {}}
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def _write(data: dict) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = DATA_FILE.with_name(f"{DATA_FILE.name}.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, DATA_FILE)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_job(title: str, description: str) -> dict:
    with _LOCK:
        data = _read()
        now = _now()
        job = {
            "job_id": str(uuid4()), "title": title, "description": description,
            "created_at": now, "updated_at": now, "candidates": {}, "feedback": {},
        }
        data["jobs"][job["job_id"]] = job
        _write(data)
        return job


def list_jobs() -> list[dict]:
    with _LOCK:
        return [
            {k: v for k, v in job.items() if k not in {"candidates", "feedback"}}
            for job in _read()["jobs"].values()
        ]


def get_job(job_id: str) -> dict | None:
    with _LOCK:
        return _read()["jobs"].get(job_id)


def update_job(job_id: str, **changes) -> dict | None:
    with _LOCK:
        data = _read()
        job = data["jobs"].get(job_id)
        if job is None:
            return None
        job.update(changes)
        job["updated_at"] = _now()
        _write(data)
        return job


def delete_job(job_id: str) -> bool:
    with _LOCK:
        data = _read()
        if data["jobs"].pop(job_id, None) is None:
            return False
        _write(data)
        return True


def save_candidates(job_id: str, candidates: list[dict]) -> bool:
    with _LOCK:
        data = _read()
        job = data["jobs"].get(job_id)
        if job is None:
            return False
        for candidate in candidates:
            candidate.setdefault("decision", "pending")
            candidate.setdefault("note", "")
        job["candidates"].update(
            {candidate["candidate_id"]: candidate for candidate in candidates}
        )
        job["updated_at"] = _now()
        _write(data)
        return True


def save_feedback(job_id: str, candidate_id: str, decision: str, note: str) -> dict | None:
    with _LOCK:
        data = _read()
        job = data["jobs"].get(job_id)
        if job is None or candidate_id not in job["candidates"]:
            return None
        feedback = {
            "job_id": job_id,
            "candidate_id": candidate_id,
            "candidate_name": job["candidates"][candidate_id]["name"],
            "decision": decision,
            "note": note,
            "updated_at": _now(),
        }
        job["feedback"][candidate_id] = feedback
        job["candidates"][candidate_id]["decision"] = decision
        job["candidates"][candidate_id]["note"] = note
        job["updated_at"] = feedback["updated_at"]
        _write(data)
        return feedback


def list_feedback(job_id: str) -> list[dict] | None:
    with _LOCK:
        job = _read()["jobs"].get(job_id)
        if job is None:
            return None
        return list(job["feedback"].values())


def get_shortlist(job_id: str) -> list[dict] | None:
    with _LOCK:
        job = _read()["jobs"].get(job_id)
        if job is None:
            return None
        return sorted(job["candidates"].values(), key=lambda candidate: candidate["score"], reverse=True)
