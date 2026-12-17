import csv
import io

from fastapi import APIRouter, Response

from app.schemas import RankResponse
from app.services import store

router = APIRouter()


@router.post("/report")
def report(data: RankResponse):
    candidates = data.results
    if data.job_id:
        saved = store.get_shortlist(data.job_id)
        if saved is not None:
            by_id = {candidate["candidate_id"]: candidate for candidate in saved}
            candidates = [by_id.get(candidate.candidate_id, candidate.model_dump()) for candidate in data.results]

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
