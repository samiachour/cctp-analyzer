from __future__ import annotations

from io import BytesIO
from zipfile import BadZipFile, ZipFile

import pymupdf
from docx import Document as WordDocument
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml.etree import XMLSyntaxError

from document_processing.chunker import chunk_sections
from document_processing.types import ExtractedSection, ExtractionResult


class DocumentExtractionError(RuntimeError):
    """A supported document could not be converted into searchable text."""


def extract_pdf(content: bytes) -> ExtractionResult:
    try:
        pdf = pymupdf.open(stream=content, filetype="pdf")
        if pdf.page_count > 2000:
            pdf.close()
            raise DocumentExtractionError(
                "Le PDF dépasse la limite de 2 000 pages autorisée."
            )
        raw_sections: list[ExtractedSection] = []
        image_pages = 0
        nonempty_chars = 0
        all_text: list[str] = []
        for page_number, page in enumerate(pdf, start=1):
            page_text = page.get_text("text").strip()
            all_text.append(page_text)
            nonempty_chars += len(page_text)
            if page.get_images(full=True):
                image_pages += 1
            if page_text:
                first_line = next(
                    (line.strip() for line in page_text.splitlines() if line.strip()),
                    None,
                )
                raw_sections.append(
                    ExtractedSection(
                        ordinal=len(raw_sections) + 1,
                        title=first_line[:300] if first_line else None,
                        page_start=page_number,
                        page_end=page_number,
                        text=page_text,
                    )
                )
        page_count = pdf.page_count
        pdf.close()
    except DocumentExtractionError:
        raise
    except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
        raise DocumentExtractionError("Impossible d’extraire le texte du PDF.") from exc

    scanned = image_pages > 0 and nonempty_chars < max(100, page_count * 30)
    if not raw_sections and not scanned:
        raise DocumentExtractionError("Aucun texte exploitable n’a été trouvé dans le PDF.")
    sections = chunk_sections(tuple(raw_sections))
    return ExtractionResult(
        text="\n\n".join(all_text),
        sections=sections,
        page_count=page_count,
        scanned=scanned,
    )


def extract_docx(content: bytes) -> ExtractionResult:
    try:
        word_document = WordDocument(BytesIO(content))
        paragraph_lines: list[tuple[str | None, str]] = []
        current_heading: str | None = None
        for block in word_document.iter_inner_content():
            if isinstance(block, Paragraph):
                text = block.text.strip()
                if not text:
                    continue
                if block.style and block.style.name.lower().startswith("heading"):
                    current_heading = text[:300]
                paragraph_lines.append((current_heading, text))
            elif isinstance(block, Table):
                for row in block.rows:
                    values = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                    if any(values):
                        paragraph_lines.append((current_heading, " | ".join(values)))
        with ZipFile(BytesIO(content)) as archive:
            has_images = any(name.startswith("word/media/") for name in archive.namelist())
    except (
        BadZipFile,
        KeyError,
        OSError,
        PackageNotFoundError,
        ValueError,
        TypeError,
        XMLSyntaxError,
    ) as exc:
        raise DocumentExtractionError("Impossible d’extraire le texte du DOCX.") from exc

    text = "\n".join(line for _, line in paragraph_lines)
    if not text.strip():
        if has_images:
            return ExtractionResult(text="", sections=(), page_count=None, scanned=True)
        raise DocumentExtractionError(
            "Aucun texte exploitable n’a été trouvé dans le document DOCX."
        )

    grouped: list[tuple[str | None, list[str]]] = []
    for heading, line in paragraph_lines:
        if not grouped or grouped[-1][0] != heading:
            grouped.append((heading, []))
        grouped[-1][1].append(line)
    raw_sections = tuple(
        ExtractedSection(
            ordinal=index,
            title=heading,
            page_start=None,
            page_end=None,
            text="\n".join(lines),
        )
        for index, (heading, lines) in enumerate(grouped, start=1)
    )
    return ExtractionResult(
        text=text,
        sections=chunk_sections(raw_sections),
        page_count=None,
        scanned=has_images and len(text.strip()) < 100,
    )


def extract_document(content: bytes, file_type: str) -> ExtractionResult:
    if file_type == "pdf":
        return extract_pdf(content)
    if file_type == "docx":
        return extract_docx(content)
    raise ValueError(f"Unsupported document type: {file_type}")
