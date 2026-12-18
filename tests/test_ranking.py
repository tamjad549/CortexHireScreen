import numpy as np

from app.services import ranking


class FakeEmbeddingModel:
    def embed(self, texts, batch_size=16):
        return [np.array([1.0, 0.0]) for _ in texts]


def test_rank_candidates_uses_mock_embeddings_and_reports_experience(monkeypatch):
    monkeypatch.setattr(ranking, "_model", lambda: FakeEmbeddingModel())

    results = ranking.rank_candidates(
        "Python SQL engineer with machine learning experience",
        {"candidate.docx": "Python and SQL developer with 5 years of experience"},
    )

    assert len(results) == 1
    assert results[0]["score"] == 86.7
    assert results[0]["semantic"] == 100.0
    assert results[0]["experience_years"] == 5
    assert results[0]["skills_match_percentage"] == 66.7
    assert results[0]["candidate_id"]
