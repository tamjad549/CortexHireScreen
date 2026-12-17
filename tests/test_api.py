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
    data_file = runtime_dir / f"hire_screen-{uuid4().hex}.json"
    monkeypatch.setattr(store, "DATA_FILE", data_file)
    monkeypatch.setattr(ranking, "_model", lambda: FakeEmbeddingModel())
    monkeypatch.setattr(
        questions,
        "get_settings",
        lambda: SimpleNamespace(llm_api_key="", llm_model="test"),
    )
    with TestClient(app) as test_client:
        yield test_client
    data_file.unlink(missing_ok=True)
    data_file.with_name(f"{data_file.name}.tmp").unlink(missing_ok=True)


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


def create_job(client):
    response = client.post(
        "/api/jobs",
        json={"title": "Backend developer", "description": "Python SQL backend developer role"},
    )
    assert response.status_code == 201
    return response.json()


def test_job_crud_and_rank_against_selected_job(client):
    job = create_job(client)
    response = client.post(
        "/api/rank",
        data={"job_id": job["job_id"]},
        files=[
            ("files", ("candidate.docx", make_docx(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("candidate.docx", make_docx(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("candidate.pdf", make_pdf(), "application/pdf")),
        ],
    )
    assert response.status_code == 200
    result = response.json()
    assert result["job_id"] == job["job_id"]
    assert len(result["results"]) == 3
    assert {item["experience_years"] for item in result["results"]} == {5}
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

    # The record is written to the JSON file, not kept only in request memory.
    persisted = store.get_job(job["job_id"])
    assert persisted["feedback"][candidate["candidate_id"]]["decision"] == "shortlisted"
    stored_text = store.DATA_FILE.read_text(encoding="utf-8")
    assert "5 years of experience" not in stored_text
    assert "candidate.docx" in stored_text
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


def test_root_serves_frontend(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Cortex HireScreen" in response.text
    assert client.get("/static/js/app.js").status_code == 200
    assert client.get("/docs").status_code == 200
