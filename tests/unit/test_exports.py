from io import BytesIO
from zipfile import ZipFile

from docx import Document as WordDocument
from openpyxl import load_workbook

from exports.reports import (
    export_analysis_pdf,
    export_requirements_xlsx,
    export_summary_docx,
)
from models.analysis import Analysis, ComplianceItem, Requirement, Risk


def build_analysis() -> Analysis:
    analysis = Analysis(
        id=7,
        project_id=1,
        document_id=2,
        status="completed",
        summary="Le marché concerne des travaux de réhabilitation.",
    )
    analysis.requirements = [
        Requirement(
            id=1,
            analysis_id=7,
            category="technical",
            text="Respecter les normes citées.",
            page=2,
            section="Prescriptions",
            excerpt="Le titulaire respecte les normes citées.",
        )
    ]
    analysis.risks = [
        Risk(
            id=1,
            analysis_id=7,
            category="ambiguity",
            description="Le délai n'est pas précisé.",
            severity="medium",
            page=3,
            excerpt="Le délai sera défini ultérieurement.",
        )
    ]
    analysis.compliance_items = [
        ComplianceItem(
            id=1,
            analysis_id=7,
            requirement_id=1,
            status="a_verifier",
            comment="L’offre ne permet pas de trancher.",
            cctp_excerpt="Le titulaire respecte les normes citées.",
            comparison_excerpt=None,
            page=2,
            section="Prescriptions",
        )
    ]
    return analysis


def test_exports_are_valid_and_include_compliance_sheet() -> None:
    analysis = build_analysis()
    analysis.requirements[0].text = '=HYPERLINK("https://example.invalid")'

    pdf = export_analysis_pdf(analysis)
    assert pdf.startswith(b"%PDF-")

    word = export_summary_docx(analysis)
    with ZipFile(BytesIO(word)) as archive:
        assert archive.testzip() is None
    reopened_word = WordDocument(BytesIO(word))
    assert any("Matrice de conformité" in paragraph.text for paragraph in reopened_word.paragraphs)

    workbook_bytes = export_requirements_xlsx(analysis)
    workbook = load_workbook(BytesIO(workbook_bytes), read_only=True)
    assert workbook.sheetnames == ["Exigences", "Conformité", "Risques"]
    assert workbook["Exigences"]["C2"].value.startswith("'=")
    assert workbook["Conformité"]["A2"].value == "À vérifier"
