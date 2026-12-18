from app.services.skills import extract_experience_years, extract_required_experience_years, extract_skills


def test_extract_skills_case_insensitive():
    found = extract_skills("Worked with PYTHON, machine learning and SQL.")
    assert {"Python", "Machine Learning", "SQL"} <= set(found)


def test_no_skills():
    assert extract_skills("Nothing relevant here") == []


def test_skill_aliases_return_canonical_names():
    found = extract_skills("Built ML and NLP tools with JS and sklearn.")
    assert {"Machine Learning", "Natural Language Processing", "JavaScript", "Scikit-learn"} <= set(found)


def test_experience_years():
    assert extract_experience_years("3 years of Python, 5+ years of SQL") == 5
    assert extract_experience_years("fresh graduate") == 0


def test_required_experience_years_only_when_explicit():
    assert extract_required_experience_years("Requires 3+ years of experience with Python") == 3
    assert extract_required_experience_years("At least 2 years of relevant experience") == 2
    assert extract_required_experience_years("Experience is helpful") is None
