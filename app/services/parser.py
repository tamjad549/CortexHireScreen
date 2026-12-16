import io

from docx import Document
from pypdf import PdfReader

SUPPORTED = {"pdf", "docx"}


def extract_text(filename: str, data: bytes) -> str:
    """PDF ya DOCX ke bytes se clean text nikalta hai."""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext == "pdf":
        return _clean(_read_pdf(data))
    if ext == "docx":
        return _clean(_read_docx(data))
    raise ValueError(f"Unsupported file type: .{ext}")


def _read_pdf(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _read_docx(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" ".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def _clean(text: str) -> str:
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)