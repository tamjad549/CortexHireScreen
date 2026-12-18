"""Import a legacy JSON store into one explicitly selected account.

Usage: python scripts/import_legacy_json.py --owner recruiter@example.com --file data/hire_screen.json
The source file is read only and never removed.
"""
import argparse, hashlib, json
from datetime import datetime, timezone
from pathlib import Path
from app.services.database import initialize_database, session_factory
from app.services.models import User, Job, Candidate

def parse_date(value):
    if not value: return datetime.now(timezone.utc)
    if isinstance(value, datetime): return value
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner", required=True, help="Existing account email to own imported data")
    parser.add_argument("--file", required=True, type=Path, help="Path to the legacy JSON store")
    args = parser.parse_args()
    source = json.loads(args.file.read_text(encoding="utf-8"))
    initialize_database()
    with session_factory()() as db:
        owner = db.query(User).filter_by(email=args.owner.strip().casefold()).first()
        if owner is None:
            parser.error("Create the destination account first, then use its email.")
        imported_jobs = imported_candidates = 0
        for job_id, raw in source.get("jobs", {}).items():
            job = db.get(Job, job_id)
            if job and job.owner_id != owner.id:
                parser.error(f"Job {job_id} already belongs to another account; no data imported.")
            if job is None:
                job = Job(id=job_id, owner_id=owner.id, title=raw.get("title", "Imported job"), description=raw.get("description", ""),
                          created_at=parse_date(raw.get("created_at")), updated_at=parse_date(raw.get("updated_at")))
                db.add(job); imported_jobs += 1
            for cid, item in raw.get("candidates", {}).items():
                if db.get(Candidate, cid): continue
                digest = hashlib.sha256(f"legacy:{job_id}:{cid}".encode()).hexdigest()
                db.add(Candidate(id=cid, job_id=job_id, resume_hash=digest, name=item.get("name", "Unknown candidate"),
                    score=float(item.get("score", 0)), semantic=float(item.get("semantic", 0)), experience_years=int(item.get("experience_years", 0)),
                    skills_match_percentage=float(item.get("skills_match_percentage") or 0), matched_skills=json.dumps(item.get("matched_skills", [])),
                    missing_skills=json.dumps(item.get("missing_skills", [])), decision=item.get("decision", "pending"), note=item.get("note", "")))
                imported_candidates += 1
        db.commit()
    print(f"Imported {imported_jobs} job(s) and {imported_candidates} candidate(s) for {args.owner}.")

if __name__ == "__main__": main()
