from __future__ import annotations

from io import BytesIO
from zipfile import BadZipFile, ZipFile, is_zipfile


class InvalidDocumentError(ValueError):
    """The uploaded content is not a supported, well-formed document."""


def validate_document(filename: str, content: bytes, max_bytes: int) -> str:
    extension = filename.lower().rsplit(".", maxsplit=1)[-1] if "." in filename else ""
    if extension not in {"pdf", "docx"}:
        raise InvalidDocumentError("Seuls les fichiers PDF et DOCX sont acceptés.")
    if not content:
        raise InvalidDocumentError("Le fichier est vide.")
    if len(content) > max_bytes:
        raise InvalidDocumentError("Le fichier dépasse la taille maximale autorisée.")
    if extension == "pdf":
        if not content.startswith(b"%PDF-"):
            raise InvalidDocumentError("Le contenu ne correspond pas à un PDF valide.")
        return extension
    if not is_zipfile(BytesIO(content)):
        raise InvalidDocumentError("Le contenu ne correspond pas à un fichier DOCX.")
    try:
        with ZipFile(BytesIO(content)) as archive:
            members = archive.infolist()
            names = {member.filename for member in members}
            total_uncompressed_size = sum(member.file_size for member in members)
            unsafe_path = any(
                name.startswith(("/", "\\"))
                or ".." in name.replace("\\", "/").split("/")
                for name in names
            )
            if (
                unsafe_path
                or len(members) > 2000
                or total_uncompressed_size > 100 * 1024 * 1024
            ):
                raise InvalidDocumentError("L’archive DOCX dépasse les limites de sécurité.")
            if not {"[Content_Types].xml", "word/document.xml"}.issubset(names):
                raise InvalidDocumentError("Le fichier ZIP n’est pas un document DOCX.")
            if archive.testzip() is not None:
                raise InvalidDocumentError("L’archive DOCX est endommagée.")
    except BadZipFile as exc:
        raise InvalidDocumentError("L’archive DOCX est endommagée.") from exc
    return extension
