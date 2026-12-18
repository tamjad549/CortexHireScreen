from functools import lru_cache
from uuid import uuid4

import numpy as np
from fastembed import TextEmbedding

from app.config import get_settings
from app.services.skills import extract_experience_years, extract_skills

MAX_CHARS = 4000


@lru_cache
def _model() -> TextEmbedding:
    return TextEmbedding(model_name=get_settings().embedding_model)


def _embed(texts: list[str]) -> np.ndarray:
    vecs = np.array(list(_model().embed(texts, batch_size=16)))
    return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)


def rank_candidates(job_text: str, resumes: dict[str, str]) -> list[dict]:
    """resumes = {naam: resume_text}. Score ke hisaab se sorted list deta hai."""
    if not resumes:
        return []
    names = list(resumes)
    vecs = _embed([job_text[:MAX_CHARS]] + [resumes[n][:MAX_CHARS] for n in names])
    sims = vecs[1:] @ vecs[0]
    job_skills = set(extract_skills(job_text))

    results = []
    for name, sim in zip(names, sims):
        skills = set(extract_skills(resumes[name]))
        matched = sorted(job_skills & skills)
        missing = sorted(job_skills - skills)
        semantic = max(0.0, float(sim))
        if job_skills:
            score = 0.6 * semantic + 0.4 * (len(matched) / len(job_skills))
        else:
            score = semantic
        results.append(
            {
                "name": name,
                "candidate_id": str(uuid4()),
                "score": round(score * 100, 1),
                "semantic": round(semantic * 100, 1),
                "experience_years": extract_experience_years(resumes[name]),
                "skills_match_percentage": (
                    round(len(matched) / len(job_skills) * 100, 1) if job_skills else None
                ),
                "matched_skills": matched,
                "missing_skills": missing,
            }
        )
    return sorted(results, key=lambda r: r["score"], reverse=True)
