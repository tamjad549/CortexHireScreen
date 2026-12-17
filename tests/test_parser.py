import io

import pytest
from docx import Document

from app.services.parser import extract_text


def test_docx_text():
    doc = Document()
    doc.add_paragraph("Taha   Ali")
    doc.add_paragraph("Python developer")
    buf = io.BytesIO()
    doc.save(buf)
    text = extract_text("cv.docx", buf.getvalue())
    assert "Taha Ali" in text
    assert "Python developer" in text


def test_unsupported_type():
    with pytest.raises(ValueError):
        extract_text("cv.txt", b"hello")