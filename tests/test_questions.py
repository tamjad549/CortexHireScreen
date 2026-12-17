from types import SimpleNamespace

from app.services import questions

def test_template_without_key(monkeypatch):
    monkeypatch.setattr(questions, "get_settings", lambda: SimpleNamespace(llm_api_key="", llm_model="x"))
    out = questions.generate_questions("AI job", "Taha", ["Python"], ["NLP"], 4)
    assert out["source"] == "template"
    assert len(out["questions"]) == 4


def test_llm_failure_uses_template_source(monkeypatch):
    monkeypatch.setattr(questions, "get_settings", lambda: SimpleNamespace(llm_api_key="key", llm_model="x"))

    def fail_request(**kwargs):
        raise RuntimeError("provider unavailable")

    fake_client = SimpleNamespace(messages=SimpleNamespace(create=fail_request))
    monkeypatch.setattr(questions, "_client", lambda key: fake_client)
    result = questions.generate_questions("AI job", "Taha", ["Python"], [], 3)
    assert result["source"] == "template"
