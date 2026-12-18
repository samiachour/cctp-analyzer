from __future__ import annotations

_COMPLIANCE_LABELS = {
    "conforme": "Conforme",
    "non_conforme": "Non conforme",
    "a_verifier": "À vérifier",
    "non_specifie": "Non spécifié",
}
_REQUIREMENT_LABELS = {
    "functional": "Fonctionnelle",
    "technical": "Technique",
    "hardware": "Matériel",
    "software": "Logiciel",
    "standard": "Norme / réglementation",
    "performance": "Performance",
    "operations": "Exploitation",
    "obligation": "Obligation",
    "delivery": "Livraison",
    "acceptance": "Réception",
    "warranty": "Garantie",
    "maintenance": "Maintenance",
}
_RISK_LABELS = {
    "ambiguity": "Ambiguïté",
    "contradiction": "Contradiction",
    "missing_information": "Information manquante",
    "technical": "Risque technique",
    "feasibility": "Faisabilité",
}
_SEVERITY_LABELS = {
    "low": "Faible",
    "medium": "Moyenne",
    "high": "Élevée",
    "unknown": "À évaluer",
}
_RESPONSIBLE_PARTY_LABELS = {
    "prestataire": "Prestataire",
    "maitre_ouvrage": "Maître d’ouvrage",
    "other": "Autre partie",
    "unclear": "À préciser",
}


def requirement_category_label(value: str) -> str:
    return _REQUIREMENT_LABELS.get(value, value.replace("_", " ").capitalize())


def risk_category_label(value: str) -> str:
    return _RISK_LABELS.get(value, value.replace("_", " ").capitalize())


def severity_label(value: str | None) -> str:
    return _SEVERITY_LABELS.get(value or "unknown", "À évaluer")


def compliance_status_label(value: str) -> str:
    return _COMPLIANCE_LABELS.get(value, value.replace("_", " ").capitalize())


def responsible_party_label(value: str | None) -> str:
    if value is None:
        return "—"
    return _RESPONSIBLE_PARTY_LABELS.get(
        value, value.replace("_", " ").capitalize()
    )
