from __future__ import annotations

from html import escape
from io import BytesIO

from docx import Document as WordDocument
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from models.analysis import Analysis
from utils.labels import (
    compliance_status_label,
    requirement_category_label,
    responsible_party_label,
    risk_category_label,
    severity_label,
)


def _safe_excel_value(value: object) -> object:
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


def _safe_excel_row(values: list[object]) -> list[object]:
    return [_safe_excel_value(value) for value in values]


def export_requirements_xlsx(analysis: Analysis) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Exigences"
    sheet.append(
        [
            "Catégorie",
            "Partie responsable",
            "Exigence",
            "Page",
            "Section",
            "Extrait source",
            "Incertitude",
        ]
    )
    for requirement in analysis.requirements:
        sheet.append(
            _safe_excel_row(
                [
                    requirement_category_label(requirement.category),
                    responsible_party_label(requirement.responsible_party),
                    requirement.text,
                    requirement.page,
                    requirement.section,
                    requirement.excerpt,
                    requirement.uncertainty,
                ]
            )
        )
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column, width in {
        "A": 20,
        "B": 20,
        "C": 60,
        "D": 10,
        "E": 30,
        "F": 60,
        "G": 40,
    }.items():
        sheet.column_dimensions[column].width = width
    if analysis.compliance_items:
        matrix = workbook.create_sheet("Conformité")
        matrix.append(
            [
                "Statut",
                "Commentaire",
                "Extrait CCTP",
                "Page CCTP",
                "Section CCTP",
                "Extrait comparatif",
                "Page comparaison",
                "Section comparaison",
            ]
        )
        for item in analysis.compliance_items:
            matrix.append(
                _safe_excel_row(
                    [
                        compliance_status_label(item.status),
                        item.comment,
                        item.cctp_excerpt,
                        item.page,
                        item.section,
                        item.comparison_excerpt,
                        item.comparison_page,
                        item.comparison_section,
                    ]
                )
            )
        matrix.freeze_panes = "A2"
        matrix.auto_filter.ref = matrix.dimensions
    if analysis.risks:
        risks = workbook.create_sheet("Risques")
        risks.append(
            [
                "Gravité",
                "Catégorie",
                "Risque / ambiguïté",
                "Page",
                "Section",
                "Extrait source",
                "Incertitude",
            ]
        )
        for risk in analysis.risks:
            risks.append(
                _safe_excel_row(
                    [
                        severity_label(risk.severity),
                        risk_category_label(risk.category),
                        risk.description,
                        risk.page,
                        risk.section,
                        risk.excerpt,
                        risk.uncertainty,
                    ]
                )
            )
        risks.freeze_panes = "A2"
        risks.auto_filter.ref = risks.dimensions
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def export_summary_docx(analysis: Analysis) -> bytes:
    report = WordDocument()
    report.add_heading("Synthèse d’analyse CCTP", level=0)
    report.add_paragraph(f"Analyse n° {analysis.id} — Statut : {analysis.status}")
    report.add_heading("Résumé exécutif", level=1)
    report.add_paragraph(analysis.summary or "Aucune synthèse disponible.")
    report.add_heading("Exigences identifiées", level=1)
    for requirement in analysis.requirements:
        paragraph = report.add_paragraph(style="List Bullet")
        responsible = (
            f" — responsable : {responsible_party_label(requirement.responsible_party)}"
            if requirement.responsible_party
            else ""
        )
        paragraph.add_run(
            f"[{requirement_category_label(requirement.category)}] "
            f"{requirement.text}{responsible}"
        )
        source = f"Source : {requirement.excerpt}"
        if requirement.page is not None:
            source += f" (page {requirement.page})"
        if requirement.section:
            source += f" — {requirement.section}"
        paragraph.add_run(f"\n{source}").italic = True
        if requirement.uncertainty:
            paragraph.add_run(f"\nÀ vérifier : {requirement.uncertainty}")
    report.add_heading("Risques et ambiguïtés", level=1)
    for risk in analysis.risks:
        paragraph = report.add_paragraph(style="List Bullet")
        paragraph.add_run(
            f"[{severity_label(risk.severity)} — "
            f"{risk_category_label(risk.category)}] {risk.description}"
        )
        paragraph.add_run(f"\nSource : {risk.excerpt}").italic = True
    if analysis.compliance_items:
        report.add_heading("Matrice de conformité (à vérifier)", level=1)
        for item in analysis.compliance_items:
            paragraph = report.add_paragraph(style="List Bullet")
            paragraph.add_run(f"[{item.status}] {item.comment}")
            paragraph.add_run(f"\nExigence CCTP : {item.cctp_excerpt}").italic = True
            if item.comparison_excerpt:
                paragraph.add_run(
                    f"\nExtrait comparatif : {item.comparison_excerpt}"
                ).italic = True
    output = BytesIO()
    report.save(output)
    return output.getvalue()


def export_analysis_pdf(analysis: Analysis) -> bytes:
    output = BytesIO()
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="Source",
            parent=styles["BodyText"],
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#475569"),
        )
    )
    story = [
        Paragraph("Rapport d’analyse CCTP", styles["Title"]),
        Paragraph(f"Analyse n° {analysis.id} — Statut : {escape(analysis.status)}", styles["BodyText"]),
        Spacer(1, 5 * mm),
        Paragraph("Synthèse générale", styles["Heading1"]),
        Paragraph(escape(analysis.summary or "Aucune synthèse disponible.").replace("\n", "<br/>"), styles["BodyText"]),
        Spacer(1, 3 * mm),
        Paragraph("Exigences", styles["Heading1"]),
    ]
    for requirement in analysis.requirements:
        responsible = (
            f" — partie responsable : "
            f"{escape(responsible_party_label(requirement.responsible_party))}"
            if requirement.responsible_party
            else ""
        )
        location = f"Page {requirement.page}" if requirement.page is not None else "Page non disponible"
        if requirement.section:
            location += f" — {escape(requirement.section)}"
        story.extend(
            [
                Paragraph(
                    f"<b>[{escape(requirement_category_label(requirement.category))}]</b> "
                    f"{escape(requirement.text)}{responsible}",
                    styles["BodyText"],
                ),
                Paragraph(
                    f"Source ({location}) : {escape(requirement.excerpt)}",
                    styles["Source"],
                ),
                Spacer(1, 2 * mm),
            ]
        )
    story.append(Paragraph("Risques et ambiguïtés", styles["Heading1"]))
    if analysis.risks:
        risk_rows = [
            ["Gravité", "Catégorie", "Risque", "Page / section", "Extrait source"]
        ]
        risk_rows.extend(
            [
                severity_label(risk.severity),
                risk_category_label(risk.category),
                Paragraph(escape(risk.description), styles["BodyText"]),
                Paragraph(
                    escape(
                        f"Page {risk.page}" if risk.page is not None else "Page inconnue"
                    )
                    + (f"<br/>{escape(risk.section)}" if risk.section else ""),
                    styles["Source"],
                ),
                Paragraph(escape(risk.excerpt), styles["Source"]),
            ]
            for risk in analysis.risks
        )
        table = Table(
            risk_rows,
            colWidths=[18 * mm, 22 * mm, 52 * mm, 34 * mm, 48 * mm],
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(table)
    else:
        story.append(Paragraph("Aucun risque identifié.", styles["BodyText"]))
    if analysis.compliance_items:
        story.append(
            Paragraph("Matrice de conformité (à vérifier)", styles["Heading1"])
        )
        matrix_rows = [
            ["Statut", "Exigence CCTP", "Justification de comparaison"]
        ]
        matrix_rows.extend(
            [
                compliance_status_label(item.status),
                Paragraph(escape(item.cctp_excerpt), styles["BodyText"]),
                Paragraph(
                    escape(item.comparison_excerpt or item.comment),
                    styles["BodyText"],
                ),
            ]
            for item in analysis.compliance_items
        )
        matrix = Table(matrix_rows, colWidths=[25 * mm, 75 * mm, 75 * mm])
        matrix.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(matrix)
    SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Analyse CCTP {analysis.id}",
        author="CCTP Analyzer",
    ).build(story)
    return output.getvalue()
