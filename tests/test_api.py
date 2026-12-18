import io
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pytest
from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.main import app
from app.services import questions, ranking, store


class FakeEmbeddingModel:
    def embed(self, texts, batch_size=16):
        return [np.array([1.0, 0.0]) for _ in texts]


@pytest.fixture
def client(monkeypatch):
    runtime_dir = Path(__file__).resolve().parents[1] / ".pytest-runtime"
    runtime_dir.mkdir(exist_ok=True)
    data_file = runtime_dir / f"hire_screen-{uuid4().hex}.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{data_file.as_posix()}")
    monkeypatch.setenv("SESSION_SECRET_KEY", "test-session-secret-that-is-long-enough")
    from app.config import get_settings
    get_settings.cache_clear()
    monkeypatch.setattr(ranking, "_model", lambda: FakeEmbeddingModel())
    monkeypatch.setattr(
        questions,
        "get_settings",
        lambda: SimpleNamespace(llm_api_key="", llm_model="test"),
    )
    with TestClient(app) as test_client:
        registered = test_client.post("/api/auth/signup", json={"email": f"recruiter-{uuid4().hex}@example.com", "password": "long-test-password", "confirm_password": "long-test-password"})
        assert registered.status_code == 201
        yield test_client
    from app.services.database import dispose_engine
    dispose_engine(f"sqlite:///{data_file.as_posix()}")
    data_file.unlink(missing_ok=True)


def make_docx(text="Python SQL developer with 5 years of experience"):
    doc = Document()
    doc.add_paragraph(text)
    output = io.BytesIO()
    doc.save(output)
    return output.getvalue()


def make_pdf(text="Python SQL engineer with 5 years of experience"):
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref}),
    })
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 20 200 Td ({text}) Tj ET".encode("utf-8"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def create_job(client, description="Python SQL backend developer role"):
    response = client.post(
        "/api/jobs",
        json={"title": "Backend developer", "description": description},
    )
    assert response.status_code == 201
    return response.json()


def test_job_crud_and_rank_against_selected_job(client):
    job = create_job(client, "Python SQL backend developer role requiring 3+ years of experience")
    response = client.post(
        "/api/rank",
        data={"job_id": job["job_id"]},
        files=[
            ("files", ("candidate.docx", make_docx("Python SQL candidate with 5 years of experience"), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("candidate.docx", make_docx(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("candidate.pdf", make_pdf(), "application/pdf")),
        ],
    )
    assert response.status_code == 200
    result = response.json()
    assert result["job_id"] == job["job_id"]
    assert len(result["results"]) == 3
    assert {item["experience_years"] for item in result["results"]} == {5}
    assert result["required_experience_years"] == 3
    assert {item["skills_match_percentage"] for item in result["results"]} == {100.0}
    assert all(item["candidate_id"] for item in result["results"])

    updated = client.put(f"/api/jobs/{job['job_id']}", json={"title": "Senior backend developer"})
    assert updated.status_code == 200
    assert updated.json()["title"] == "Senior backend developer"
    assert client.get("/api/jobs").json()[0]["job_id"] == job["job_id"]


def test_upload_limits_and_invalid_files(client, monkeypatch):
    job = create_job(client)
    monkeypatch.setattr("app.api.rank.get_settings", lambda: SimpleNamespace(max_upload_mb=1))

    over_limit = client.post(
        "/api/rank",
        data={"job_id": job["job_id"]},
        files=[("files", ("large.docx", b"x" * (1024 * 1024 + 1), "application/octet-stream"))],
    )
    assert over_limit.status_code == 413
    assert "exceeds" in str(over_limit.json()["detail"])

    unsupported = client.post(
        "/api/rank",
        data={"job_id": job["job_id"]},
        files=[("files", ("resume.txt", b"plain text", "text/plain"))],
    )
    assert unsupported.status_code == 422
    assert "Unsupported file type" in str(unsupported.json()["detail"])

    too_many = client.post(
        "/api/rank",
        data={"job_id": job["job_id"]},
        files=[("files", (f"{index}.txt", b"x", "text/plain")) for index in range(21)],
    )
    assert too_many.status_code == 400


def test_feedback_is_linked_to_candidate_and_persists(client):
    job = create_job(client)
    ranked = client.post(
        "/api/rank",
        data={"job_id": job["job_id"]},
        files=[("files", ("candidate.docx", make_docx(), "application/octet-stream"))],
    ).json()
    candidate = ranked["results"][0]

    feedback = client.post(
        f"/api/jobs/{job['job_id']}/feedback",
        json={"candidate_id": candidate["candidate_id"], "decision": "shortlisted", "note": "Invite for interview"},
    )
    assert feedback.status_code == 200
    assert feedback.json()["candidate_name"] == "candidate.docx"
    assert feedback.json()["decision"] == "shortlisted"
    assert client.get(f"/api/jobs/{job['job_id']}/feedback").json()[0]["note"] == "Invite for interview"

    # Feedback is written to the relational store and associated with the candidate.
    assert store.get_job(client.get("/api/auth/me").json()["id"], job["job_id"])["job_id"] == job["job_id"]
    rejected = client.post(
        f"/api/jobs/{job['job_id']}/feedback",
        json={"job_id": job["job_id"], "candidate_id": candidate["candidate_id"], "decision": "rejected", "note": "Changed after review"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["decision"] == "rejected"
    shortlist = client.get(f"/api/jobs/{job['job_id']}/shortlist")
    assert shortlist.status_code == 200
    assert shortlist.json()["candidates"][0]["decision"] == "rejected"


def test_global_feedback_endpoint_supports_pending(client):
    job = create_job(client)
    ranked = client.post(
        "/api/rank",
        data={"job_id": job["job_id"]},
        files=[("files", ("candidate.docx", make_docx(), "application/octet-stream"))],
    ).json()
    response = client.post(
        "/api/feedback",
        json={"job_id": job["job_id"], "candidate_id": ranked["results"][0]["candidate_id"], "decision": "pending"},
    )
    assert response.status_code == 200
    assert response.json()["decision"] == "pending"


def test_feedback_requires_candidate_ranked_for_that_job(client):
    job = create_job(client)
    response = client.post(
        f"/api/jobs/{job['job_id']}/feedback",
        json={"candidate_id": "unknown", "decision": "rejected", "note": ""},
    )
    assert response.status_code == 404


def test_job_title_and_description_are_required_and_nonblank(client):
    missing_title = client.post(
        "/api/jobs",
        json={"title": "   ", "description": "This description is long enough to pass."},
    )
    assert missing_title.status_code == 422
    assert "Job title is required" in str(missing_title.json()["detail"])

    missing_description = client.post(
        "/api/jobs",
        json={"title": "Engineer", "description": "   "},
    )
    assert missing_description.status_code == 422
    assert "Job description is required" in str(missing_description.json()["detail"])


def test_dashboard_summary_uses_persisted_candidate_data(client):
    empty = client.get("/api/dashboard").json()
    assert empty["total_resumes_processed"] == 0
    assert empty["average_match_score"] == 0

    job = create_job(client, "Python SQL Machine Learning developer")
    ranked_response = client.post(
        "/api/rank",
        data={"job_id": job["job_id"]},
        files=[
            ("files", ("experienced.docx", make_docx("Python SQL developer with 5 years of experience"), "application/octet-stream")),
            ("files", ("junior.docx", make_docx("Python developer"), "application/octet-stream")),
        ],
    )
    assert ranked_response.status_code == 200
    ranked = ranked_response.json()
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    summary = response.json()
    expected_average = round(sum(candidate["score"] for candidate in ranked["results"]) / 2, 1)
    assert summary == {
        "total_resumes_processed": 2,
        "shortlisted_candidates": 0,
        "average_match_score": expected_average,
        "candidates_requiring_review": 2,
    }

    first = ranked["results"][0]
    feedback = client.post(
        "/api/feedback",
        json={"job_id": job["job_id"], "candidate_id": first["candidate_id"], "decision": "shortlisted"},
    )
    assert feedback.status_code == 200
    updated = client.get("/api/dashboard").json()
    assert updated["shortlisted_candidates"] == 1
    assert updated["candidates_requiring_review"] == 1


def test_questions_endpoint_and_csv_export(client):
    questions_response = client.post(
        "/api/questions",
        json={"job_description": "Python developer", "name": "Candidate", "matched_skills": ["Python"], "count": 4},
    )
    assert questions_response.status_code == 200
    assert questions_response.json()["source"] == "template"
    assert len(questions_response.json()["questions"]) == 4

    job = create_job(client)
    ranked = client.post(
        "/api/rank",
        data={"job_id": job["job_id"]},
        files=[("files", ("candidate.docx", make_docx(), "application/octet-stream"))],
    ).json()
    report = client.post("/api/report", json=ranked)
    assert report.status_code == 200
    assert report.headers["content-type"].startswith("text/csv")
    assert "Experience years" in report.text
    assert "candidate.docx" in report.text
    assert ",5," in report.text
    candidate = ranked["results"][0]
    client.post(
        "/api/feedback",
        json={"job_id": job["job_id"], "candidate_id": candidate["candidate_id"], "decision": "shortlisted", "note": "Good fit"},
    )
    updated_report = client.post("/api/report", json=ranked)
    assert "Decision" in updated_report.text
    assert "shortlisted" in updated_report.text
    assert "Good fit" in updated_report.text


def test_inline_job_description_remains_supported(client):
    response = client.post(
        "/api/rank",
        data={"job_description": "Python developer role with SQL experience"},
        files=[("files", ("candidate.docx", make_docx(), "application/octet-stream"))],
    )
    assert response.status_code == 200
    assert client.get(f"/api/jobs/{response.json()['job_id']}").status_code == 200


def test_delete_job(client):
    job = create_job(client)
    assert client.delete(f"/api/jobs/{job['job_id']}").status_code == 204
    assert client.get(f"/api/jobs/{job['job_id']}").status_code == 404


def test_authentication_and_tenant_isolation(client):
    owner = client.get("/api/auth/me").json()
    own_job = create_job(client)
    own_candidate = client.post("/api/rank", data={"job_id": own_job["job_id"]}, files=[
        ("files", ("private.docx", make_docx(), "application/octet-stream")),
    ]).json()["results"][0]
    assert client.get("/api/jobs").status_code == 200
    client.post("/api/auth/signout")
    assert client.get("/api/jobs").status_code == 401
    second = client.post("/api/auth/signup", json={"email": "second@example.com", "password": "another-long-password", "confirm_password": "another-long-password"})
    assert second.status_code == 201
    assert client.get("/api/jobs").json() == []
    assert client.get(f"/api/jobs/{own_job['job_id']}").status_code == 404
    assert client.get(f"/api/jobs/{own_job['job_id']}/shortlist").status_code == 404
    assert client.post("/api/feedback", json={"job_id": own_job["job_id"], "candidate_id": own_candidate["candidate_id"], "decision": "shortlisted"}).status_code == 404
    assert client.post("/api/report", json={"job_id": own_job["job_id"], "job_skills": [], "results": [own_candidate], "skipped": {}}).status_code == 404
    assert client.get("/api/dashboard").json()["total_resumes_processed"] == 0
    assert client.post("/api/auth/signout").status_code == 204
    signed_in = client.post("/api/auth/signin", json={"email": owner["email"], "password": "long-test-password"})
    assert signed_in.status_code == 200
    assert client.get("/api/jobs").json()[0]["job_id"] == own_job["job_id"]


def test_auth_validation_and_bad_credentials(client):
    bad_email = client.post("/api/auth/signup", json={"email": "nope", "password": "long-test-password", "confirm_password": "long-test-password"})
    assert bad_email.status_code == 422
    mismatch = client.post("/api/auth/signup", json={"email": "mismatch@example.com", "password": "long-test-password", "confirm_password": "different-long-password"})
    assert mismatch.status_code == 422
    assert client.post("/api/auth/signin", json={"email": "nobody@example.com", "password": "long-test-password"}).status_code == 401


def test_reviewed_decision_is_persisted(client):
    job = create_job(client)
    ranked = client.post("/api/rank", data={"job_id": job["job_id"]}, files=[
        ("files", ("candidate.docx", make_docx(), "application/octet-stream")),
    ]).json()
    candidate = ranked["results"][0]
    response = client.post("/api/feedback", json={"job_id": job["job_id"], "candidate_id": candidate["candidate_id"], "decision": "reviewed", "note": "Reviewed, pending team sync"})
    assert response.status_code == 200
    assert response.json()["decision"] == "reviewed"
    assert client.get("/api/dashboard").json()["candidates_requiring_review"] == 0
    assert client.get(f"/api/jobs/{job['job_id']}/shortlist").json()["candidates"][0]["note"] == "Reviewed, pending team sync"


def test_duplicate_resume_content_does_not_inflate_dashboard(client):
    job = create_job(client)
    content = make_docx("Python engineer with 5 years experience")
    result = client.post("/api/rank", data={"job_id": job["job_id"]}, files=[
        ("files", ("first.docx", content, "application/octet-stream")),
        ("files", ("copy.docx", content, "application/octet-stream")),
    ])
    assert result.status_code == 200
    assert len(result.json()["results"]) == 1
    assert "Duplicate" in result.json()["skipped"]["copy.docx"]
    assert client.get("/api/dashboard").json()["total_resumes_processed"] == 1
    rerun = client.post("/api/rank", data={"job_id": job["job_id"]}, files=[
        ("files", ("renamed-copy.docx", content, "application/octet-stream")),
    ])
    assert rerun.status_code == 200
    assert rerun.json()["results"][0]["candidate_id"] == result.json()["results"][0]["candidate_id"]
    assert client.get("/api/dashboard").json()["total_resumes_processed"] == 1


def test_root_serves_frontend(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Cortex HireScreen" in response.text
    assert client.get("/static/js/app.js").status_code == 200
    assert client.get("/docs").status_code == 200
    assert 'id="job-title"' in response.text
    assert 'id="job-title" type="text" minlength="2" maxlength="200"' in response.text
    assert 'id="stat-average-score"' in response.text
