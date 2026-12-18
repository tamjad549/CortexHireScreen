import re
import json
from functools import lru_cache
from pathlib import Path

import spacy
from spacy.matcher import PhraseMatcher

SKILLS_FILE = Path(__file__).resolve().parents[2] / "data" / "skills.txt"
ALIASES_FILE = Path(__file__).resolve().parents[2] / "data" / "skill_aliases.json"


@lru_cache
def _load():
    nlp = spacy.blank("en")  # halka: sirf tokenizer
    skills = [
        s.strip()
        for s in SKILLS_FILE.read_text(encoding="utf-8").splitlines()
        if s.strip()
    ]
    aliases = json.loads(ALIASES_FILE.read_text(encoding="utf-8")) if ALIASES_FILE.exists() else {}
    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    patterns = []
    canon = {}
    for skill in skills:
        for phrase in [skill, *aliases.get(skill, [])]:
            normalized = nlp.make_doc(phrase).text.lower()
            patterns.append(nlp.make_doc(phrase))
            canon[normalized] = skill
    matcher.add("SKILL", patterns)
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


def extract_required_experience_years(text: str) -> int | None:
    """Return an explicit minimum from job requirement wording, if present."""
    patterns = (
        r"(?:at least|minimum|min\.?)\s*(\d{1,2})\s*(?:years?|yrs?)\s*(?:of\s+)?(?:relevant\s+)?experience",
        r"(\d{1,2})\s*(?:-|–|to)\s*\d{1,2}\s*(?:years?|yrs?)\s*(?:of\s+)?(?:relevant\s+)?experience",
        r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:relevant\s+)?experience",
    )
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return int(match.group(1))
    return None
