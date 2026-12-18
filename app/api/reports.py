import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Response

from app.schemas import RankResponse
from app.auth import require_user
from app.services import store

router = APIRouter()


@router.post("/report")
def report(data: RankResponse, user=Depends(require_user)):
    candidates = data.results
    if data.job_id:
        saved = store.get_shortlist(user["id"], data.job_id)
        if saved is None:
            raise HTTPException(404, "Job posting not found")
        by_id = {candidate["candidate_id"]: candidate for candidate in saved}
        candidates = [by_id[candidate.candidate_id] for candidate in data.results if candidate.candidate_id in by_id]

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Rank", "Candidate", "Score", "Semantic", "Experience years",
        "Matched skills", "Missing skills", "Decision", "Note",
    ])
    for rank_number, candidate in enumerate(candidates, 1):
        get = candidate.get if isinstance(candidate, dict) else lambda key, default=None: getattr(candidate, key, default)
        writer.writerow([
            rank_number,
            get("name", ""),
            get("score", ""),
            get("semantic", ""),
            get("experience_years", 0),
            ", ".join(get("matched_skills", [])),
            ", ".join(get("missing_skills", [])),
            get("decision", "pending"),
            get("note", ""),
        ])
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=shortlist.csv"},
    )
