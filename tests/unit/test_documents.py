import struct
import zlib
from io import BytesIO
from binascii import crc32

import pytest
from docx import Document as WordDocument
import pymupdf

from document_processing.chunker import split_text
from document_processing.extractors import extract_docx, extract_pdf
from document_processing.validators import InvalidDocumentError, validate_document


def _one_pixel_png() -> bytes:
    def png_chunk(name: bytes, data: bytes) -> bytes:
        body = name + data
        return (
            struct.pack(">I", len(data))
            + body
            + struct.pack(">I", crc32(body) & 0xFFFFFFFF)
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
        + png_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00\x00"))
        + png_chunk(b"IEND", b"")
    )


def test_pdf_extraction_preserves_page_reference(pdf_bytes: bytes) -> None:
    result = extract_pdf(pdf_bytes)

    assert result.page_count == 1
    assert result.sections[0].page_start == 1
    assert "normes applicables" in result.sections[0].text
    assert not result.scanned


def test_image_only_pdf_is_marked_as_needing_ocr() -> None:
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_image(page.rect, stream=_one_pixel_png())
    content = pdf.tobytes()
    pdf.close()

    result = extract_pdf(content)

    assert result.scanned
    assert not result.sections


def test_docx_extraction_preserves_heading_without_inventing_page() -> None:
    source = WordDocument()
    source.add_heading("Prescriptions techniques", level=1)
    source.add_paragraph("Le titulaire assure la maintenance.")
    table = source.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Délai"
    table.cell(0, 1).text = "30 jours"
    source.add_heading("Réception", level=1)
    source.add_paragraph("La réception suit les essais.")
    output = BytesIO()
    source.save(output)
    content = output.getvalue()

    assert validate_document("specification.docx", content, 1_000_000) == "docx"
    result = extract_docx(content)

    assert result.page_count is None
    assert result.sections[0].title == "Prescriptions techniques"
    assert result.sections[0].page_start is None
    assert "assure la maintenance" in result.text
    assert result.text.index("30 jours") < result.text.index("La réception")


def test_file_validation_checks_extension_signature_and_size(pdf_bytes: bytes) -> None:
    assert validate_document("document.pdf", pdf_bytes, len(pdf_bytes)) == "pdf"
    with pytest.raises(InvalidDocumentError):
        validate_document("document.pdf", b"not a pdf", 100)
    with pytest.raises(InvalidDocumentError):
        validate_document("document.pdf", pdf_bytes, 1)
    with pytest.raises(InvalidDocumentError):
        validate_document("document.exe", b"MZ", 100)


def test_chunker_enforces_limits_and_rejects_invalid_overlap() -> None:
    chunks = list(split_text("mot " * 1200, max_chars=500, overlap=50))

    assert len(chunks) > 1
    assert all(len(chunk) <= 500 for chunk in chunks)
    with pytest.raises(ValueError):
        list(split_text("text", max_chars=10, overlap=10))
