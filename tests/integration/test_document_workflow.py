import pytest

from models.user import User
from repositories.projects import ProjectRepository
from services.analysis_service import analyze_document
from services.document_service import ProjectAccessError, upload_document
from services.project_service import create_project, delete_project


class StaticProvider:
    name = "test"
    model = "fixture"

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, object]:
        if user_prompt.startswith("Compare l’exigence"):
            return {
                "status": "conforme",
                "comment": "L’offre contient un engagement correspondant.",
                "comparison_quote": "L'offre respecte les normes applicables.",
            }
        return {
            "summary": [
                {
                    "text": "Une obligation est définie.",
                    "quote": "Le titulaire doit respecter les normes applicables.",
                }
            ],
            "requirements": [
                {
                    "category": "technical",
                    "text": "Respecter les normes applicables.",
                    "quote": "Le titulaire doit respecter les normes applicables.",
                    "uncertainty": None,
                },
                {
                    "category": "technical",
                    "text": "Exigence non justifiée.",
                    "quote": "Cette phrase ne figure pas dans le document.",
                    "uncertainty": None,
                },
            ],
            "risks": [],
        }


class ForgedCitationProvider(StaticProvider):
    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, object]:
        if user_prompt.startswith("Compare l’exigence"):
            return {
                "status": "conforme",
                "comment": "Citation fabriquée.",
                "comparison_quote": "L’offre contient une clause inventée.",
            }
        return super().generate_json(system_prompt, user_prompt)


def test_upload_extract_analyze_and_delete_project(
    session, settings, pdf_bytes: bytes
) -> None:
    owner = User(email="owner@example.com", password_hash="fixture")
    session.add(owner)
    session.commit()
    project = create_project(session, owner.id, name="Réhabilitation")

    document = upload_document(
        session,
        owner.id,
        project.id,
        "cctp.pdf",
        pdf_bytes,
        settings=settings,
    )
    stored_path = settings.documents_dir / document.storage_name
    assert stored_path.exists()
    assert document.extraction_status == "extracted"
    assert document.page_count == 1

    analysis = analyze_document(
        session, owner.id, project.id, document.id, StaticProvider()
    )
    assert analysis.status == "completed"
    assert len(analysis.requirements) == 1
    assert analysis.requirements[0].page == 1
    assert analysis.requirements[0].excerpt in document.extracted_text
    assert "ne figure pas dans le document" not in analysis.result_json
    assert "écarté(s)" in analysis.result_json
    assert analysis.comparison_document_id is None
    assert not analysis.compliance_items

    delete_project(session, owner.id, project.id, settings=settings)
    assert not stored_path.exists()
    assert ProjectRepository(session).get_for_owner(project.id, owner.id) is None


def test_document_access_is_scoped_to_project_owner(
    session, settings, pdf_bytes: bytes
) -> None:
    owner = User(email="owner@example.com", password_hash="fixture")
    other_user = User(email="other@example.com", password_hash="fixture")
    session.add_all([owner, other_user])
    session.commit()
    project = create_project(session, owner.id, name="Projet privé")

    with pytest.raises(ProjectAccessError):
        upload_document(
            session,
            other_user.id,
            project.id,
            "cctp.pdf",
            pdf_bytes,
            settings=settings,
        )


def test_compliance_requires_and_traces_a_comparison_document(
    session, settings
) -> None:
    import pymupdf

    owner = User(email="owner@example.com", password_hash="fixture")
    session.add(owner)
    session.commit()
    project = create_project(session, owner.id, name="Comparaison")

    def create_pdf(text: str) -> bytes:
        pdf = pymupdf.open()
        page = pdf.new_page()
        page.insert_text((72, 72), text)
        content = pdf.tobytes()
        pdf.close()
        return content

    cctp = upload_document(
        session,
        owner.id,
        project.id,
        "cctp.pdf",
        create_pdf("Le titulaire doit respecter les normes applicables."),
        settings=settings,
    )
    offer = upload_document(
        session,
        owner.id,
        project.id,
        "offre.pdf",
        create_pdf("L'offre respecte les normes applicables."),
        role="offer",
        settings=settings,
    )

    analysis = analyze_document(
        session,
        owner.id,
        project.id,
        cctp.id,
        StaticProvider(),
        comparison_document_id=offer.id,
    )

    assert analysis.comparison_document_id == offer.id
    assert len(analysis.compliance_items) == 1
    item = analysis.compliance_items[0]
    assert item.status == "conforme"
    assert item.comparison_excerpt == "L'offre respecte les normes applicables."
    assert item.comparison_page == 1

    checked = analyze_document(
        session,
        owner.id,
        project.id,
        cctp.id,
        ForgedCitationProvider(),
        comparison_document_id=offer.id,
    )
    assert checked.compliance_items[0].status == "a_verifier"
    assert checked.compliance_items[0].comparison_excerpt is None


def test_failed_extraction_is_persisted_for_user_review(
    session, settings
) -> None:
    owner = User(email="owner@example.com", password_hash="fixture")
    session.add(owner)
    session.commit()
    project = create_project(session, owner.id, name="PDF mal formé")

    from document_processing.extractors import DocumentExtractionError

    with pytest.raises(DocumentExtractionError):
        upload_document(
            session,
            owner.id,
            project.id,
            "bad.pdf",
            b"%PDF-1.7\nmalformed",
            settings=settings,
        )
    stored_document = ProjectRepository(session).get_for_owner(
        project.id, owner.id
    ).documents[0]
    assert stored_document.extraction_status == "failed"
    assert stored_document.error_message
