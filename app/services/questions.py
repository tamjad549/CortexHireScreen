import json
import re
from functools import lru_cache

from app.config import get_settings


@lru_cache
def _client(api_key: str):
    from anthropic import Anthropic

    return Anthropic(api_key=api_key)


def _template(matched: list[str], missing: list[str], n: int) -> list[str]:
    qs = [f"Tell me about a project where you used {s}. What was your role and the outcome?" for s in matched[:3]]
    qs += [f"{s} is required but not on your CV. How would you learn and apply it quickly?" for s in missing[:3]]
    qs += [
        "Describe a time you explained a technical idea to a non-technical person.",
        "Walk me through the hardest problem you solved recently.",
        "How do you decide what to work on first when priorities compete?",
        "Tell me about a time you received difficult feedback and how you responded.",
        "Describe a project outcome you are especially proud of and how you measured it.",
        "How do you collaborate when a project depends on people with different expertise?",
        "What would you want to learn first in this role, and how would you approach it?",
        "Tell me about a mistake that changed how you approach your work.",
    ]
    return qs[:n]


def generate_questions(job_description: str, name: str, matched: list[str], missing: list[str], n: int = 6) -> dict:
    n = max(3, min(n, 10))
    s = get_settings()
    if not s.llm_api_key:
        return {"source": "template", "questions": _template(matched, missing, n)}

    prompt = (
        f"Job description:\n{job_description[:3000]}\n\n"
        f"Candidate: {name}\nMatched skills: {', '.join(matched) or 'none'}\n"
        f"Missing skills: {', '.join(missing) or 'none'}\n\n"
        f"Write {n} tailored interview questions: probe matched skills in depth "
        f"and test how the candidate would cover the missing ones. "
        f"Reply with ONLY a JSON array of strings."
    )
    try:
        msg = _client(s.llm_api_key).messages.create(
            model=s.llm_model, max_tokens=700,
            messages=[{"role": "user", "content": prompt}],
        )
        text = re.sub(r"^```(?:json)?|```$", "", msg.content[0].text.strip()).strip()
        qs = [str(q) for q in json.loads(text)][:n]
        return {"source": "llm", "questions": qs}
    except Exception:
        return {"source": "template", "questions": _template(matched, missing, n)}
