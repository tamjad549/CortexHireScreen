"""Tenant-scoped relational persistence. Uploaded resume text is never retained."""
import json
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import func
from app.services.database import initialize_database, session_factory
from app.services.models import Candidate, Feedback, Job, User

def _init():
    initialize_database()

def _job_dict(job):
    return {"job_id": job.id, "title": job.title, "description": job.description, "created_at": job.created_at, "updated_at": job.updated_at}

def create_user(email, password_hash):
    _init()
    with session_factory()() as db:
        user = User(id=str(uuid4()), email=email, password_hash=password_hash)
        db.add(user); db.commit()
        return user

def create_job(owner_id: str, title: str, description: str) -> dict:
    _init()
    with session_factory()() as db:
        job = Job(id=str(uuid4()), owner_id=owner_id, title=title, description=description)
        db.add(job); db.commit(); db.refresh(job)
        return _job_dict(job)

def list_jobs(owner_id: str) -> list[dict]:
    _init()
    with session_factory()() as db:
        return [_job_dict(x) for x in db.query(Job).filter_by(owner_id=owner_id).order_by(Job.created_at.desc()).all()]

def get_job(owner_id: str, job_id: str) -> dict | None:
    _init()
    with session_factory()() as db:
        job = db.query(Job).filter_by(id=job_id, owner_id=owner_id).first()
        return _job_dict(job) if job else None

def update_job(owner_id: str, job_id: str, **changes) -> dict | None:
    _init()
    with session_factory()() as db:
        job = db.query(Job).filter_by(id=job_id, owner_id=owner_id).first()
        if not job: return None
        for key, value in changes.items(): setattr(job, key, value)
        job.updated_at = datetime.now(timezone.utc); db.commit(); db.refresh(job)
        return _job_dict(job)

def delete_job(owner_id: str, job_id: str) -> bool:
    _init()
    with session_factory()() as db:
        job = db.query(Job).filter_by(id=job_id, owner_id=owner_id).first()
        if not job: return False
        db.delete(job); db.commit(); return True

def save_candidates(owner_id: str, job_id: str, candidates: list[dict], hashes: dict[str, str] | None = None) -> list[dict] | None:
    _init(); hashes = hashes or {}
    with session_factory()() as db:
        job = db.query(Job).filter_by(id=job_id, owner_id=owner_id).first()
        if not job: return None
        saved = []
        for item in candidates:
            digest = hashes.get(item["name"], "")
            candidate = db.query(Candidate).filter_by(job_id=job_id, resume_hash=digest).first() if digest else None
            if candidate:
                candidate.name = item["name"]
                candidate.score = float(item["score"])
                candidate.semantic = float(item["semantic"])
                candidate.experience_years = int(item.get("experience_years", 0))
                candidate.skills_match_percentage = float(item.get("skills_match_percentage") or 0)
                candidate.matched_skills = json.dumps(item.get("matched_skills", []))
                candidate.missing_skills = json.dumps(item.get("missing_skills", []))
                candidate.updated_at = datetime.now(timezone.utc)
            else:
                candidate = Candidate(id=item["candidate_id"] or str(uuid4()), job_id=job_id, resume_hash=digest or str(uuid4()),
                name=item["name"], score=float(item["score"]), semantic=float(item["semantic"]),
                experience_years=int(item.get("experience_years", 0)), skills_match_percentage=float(item.get("skills_match_percentage") or 0),
                matched_skills=json.dumps(item.get("matched_skills", [])), missing_skills=json.dumps(item.get("missing_skills", [])),
                decision=item.get("decision", "pending"), note=item.get("note", ""))
                db.add(candidate)
            db.flush()
            saved.append(_candidate_dict(candidate))
        job.updated_at = datetime.now(timezone.utc); db.commit(); return saved

def _candidate_dict(c):
    return {"name": c.name, "candidate_id": c.id, "score": c.score, "semantic": c.semantic,
        "experience_years": c.experience_years, "skills_match_percentage": c.skills_match_percentage,
        "decision": c.decision, "note": c.note, "matched_skills": json.loads(c.matched_skills), "missing_skills": json.loads(c.missing_skills)}

def save_feedback(owner_id: str, job_id: str, candidate_id: str, decision: str, note: str) -> dict | None:
    _init()
    with session_factory()() as db:
        candidate = db.query(Candidate).join(Job).filter(Job.owner_id == owner_id, Job.id == job_id, Candidate.id == candidate_id).first()
        if not candidate: return None
        candidate.decision, candidate.note = decision, note
        candidate.updated_at = datetime.now(timezone.utc)
        feedback = db.get(Feedback, candidate_id)
        if feedback is None:
            feedback = Feedback(candidate_id=candidate_id, decision=decision, note=note)
            db.add(feedback)
        else:
            feedback.decision, feedback.note, feedback.updated_at = decision, note, datetime.now(timezone.utc)
        db.commit()
        return {"job_id": job_id, "candidate_id": candidate.id, "candidate_name": candidate.name, "decision": decision, "note": note, "updated_at": feedback.updated_at}

def list_feedback(owner_id: str, job_id: str) -> list[dict] | None:
    _init()
    with session_factory()() as db:
        job = db.query(Job).filter_by(id=job_id, owner_id=owner_id).first()
        if not job: return None
        return [{"job_id": job_id, "candidate_id": c.id, "candidate_name": c.name, "decision": c.decision, "note": c.note, "updated_at": c.updated_at} for c in db.query(Candidate).filter_by(job_id=job_id).filter(Candidate.decision != "pending").all()]

def get_shortlist(owner_id: str, job_id: str) -> list[dict] | None:
    _init()
    with session_factory()() as db:
        job = db.query(Job).filter_by(id=job_id, owner_id=owner_id).first()
        if not job: return None
        return [_candidate_dict(c) for c in db.query(Candidate).filter_by(job_id=job_id).order_by(Candidate.score.desc()).all()]

def get_dashboard_summary(owner_id: str) -> dict:
    _init()
    with session_factory()() as db:
        rows = db.query(Candidate).join(Job).filter(Job.owner_id == owner_id).all()
        scores = [float(c.score) for c in rows if c.score is not None]
        return {"total_resumes_processed": len(rows), "shortlisted_candidates": sum(c.decision == "shortlisted" for c in rows),
            "average_match_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
            "candidates_requiring_review": sum(c.decision == "pending" for c in rows)}
