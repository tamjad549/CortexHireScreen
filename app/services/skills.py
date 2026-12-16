import re
from functools import lru_cache
from pathlib import Path

import spacy
from spacy.matcher import PhraseMatcher

SKILLS_FILE = Path(__file__).resolve().parents[2] / "data" / "skills.txt"


@lru_cache
def _load():
    nlp = spacy.blank("en")  # halka: sirf tokenizer
    skills = [
        s.strip()
        for s in SKILLS_FILE.read_text(encoding="utf-8").splitlines()
        if s.strip()
    ]
    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    matcher.add("SKILL", [nlp.make_doc(s) for s in skills])
    canon = {nlp.make_doc(s).text.lower(): s for s in skills}
    return nlp, matcher, canon


def extract_skills(text: str) -> list[str]:
    nlp, matcher, canon = _load()
    doc = nlp.make_doc(" ".join(text.split()))
    found = {canon[doc[s:e].text.lower()] for _, s, e in matcher(doc)}
    return sorted(found)


def extract_experience_years(text: str) -> int:
    """'3 years', '2+ years' jaise patterns se sabse bada number."""
    nums = re.findall(r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)", text, re.IGNORECASE)
    return max((int(n) for n in nums), default=0)