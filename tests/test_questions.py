from types import SimpleNamespace

from app.services import questions

def test_template_without_key(monkeypatch):
    monkeypatch.setattr(questions, "get_settings", lambda: SimpleNamespace(llm_api_key="", llm_model="x"))
    out = questions.generate_questions("AI job", "Taha", ["Python"], ["NLP"], 4)
    assert out["source"] == "template"
    assert len(out["questions"]) == 4