"""Extraction vision/OCR structurée des scans (JSON) + score de lisibilité.

Deux chemins :
- image (png/jpg/...) : modèle vision multimodal (API compatible OpenAI) ;
- PDF : extraction texte pypdf puis structuration par le LLM.
En cas d'indisponibilité : analyse dégradée non bloquante (score faible + anomalie).
"""
from __future__ import annotations

import base64
import io
import json
import logging
from pathlib import PurePosixPath

import httpx
from pypdf import PdfReader

from app.config import settings
from app.llm_client import parse_json_response
from app.schemas import ScanAnalysis

logger = logging.getLogger(__name__)

VISION_PROMPT = """Tu es un expert en analyse de documents bancaires (UEMOA / BCEAO).
Analyse le document fourni et renvoie STRICTEMENT un objet JSON avec les clés :
{
  "type_document": "facture | facture_proforma | contrat | attestation_domiciliation | bon_livraison | declaration_douaniere | attestation_execution | quittance | releve_bancaire | attestation_scolarite | attestation_hospitalisation | acte_notarie | autre",
  "date_document": "YYYY-MM-DD ou null",
  "emetteur": "string ou null",
  "destinataire": "string ou null",
  "montant": nombre ou null,
  "devise": "code ISO (XOF, EUR, USD...) ou null",
  "numero_reference": "string ou null",
  "mentions_obligatoires_detectees": ["numero", "date", "montant", "devise", "vendeur", "acheteur", "signature", "cachet", "numero_domiciliation", "banque", "reference_marchandise", "valeur", "periode", "beneficiaire", "origine"],
  "montant_lignes": [nombres],
  "resume": "résumé en 1-2 phrases",
  "score_lisibilite": 0.0 à 1.0,
  "anomalies_visuelles": ["flou", "document tronqué", "montant illisible", "cachet absent", ...]
}
Règles : montant = montant TOTAL du document. montant_lignes = montants des lignes ou sous-totaux détectés.
Sois prudent : n'invente aucune valeur ; utilise null si illisible."""

PROMPT_TEXTE = """Tu es un expert en analyse de documents bancaires (UEMOA / BCEAO).
Voici le texte extrait d'un document. Renvoie STRICTEMENT le même objet JSON que décrit :
{{
  "type_document": "...", "date_document": "YYYY-MM-DD ou null", "emetteur": "...", "destinataire": "...",
  "montant": null, "devise": null, "numero_reference": null,
  "mentions_obligatoires_detectees": [], "montant_lignes": [], "resume": "",
  "score_lisibilite": 0.0, "anomalies_visuelles": []
}}
Types autorisés pour type_document : facture, facture_proforma, contrat, attestation_domiciliation,
bon_livraison, declaration_douaniere, attestation_execution, quittance, releve_bancaire,
attestation_scolarite, attestation_hospitalisation, acte_notarie, autre.

Texte du document :
---
{contenu}
---"""

IMAGES_MIME = {"image/png", "image/jpeg", "image/jpg", "image/webp", "image/gif"}


def _extraire_texte_pdf(data: bytes, max_pages: int = 6) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages[:max_pages]]
        return "\n\n".join(p for p in pages if p.strip())
    except Exception as exc:  # noqa: BLE001
        logger.warning("Lecture PDF impossible : %s", exc)
        return ""


def _appeler_vision(contenu: list[dict[str, object]]) -> dict | None:
    if not settings.vision_enabled:
        return None
    headers = {"Authorization": f"Bearer {settings.vision_api_key}"}
    try:
        response = httpx.post(
            f"{settings.vision_api_base.rstrip('/')}/chat/completions",
            json={
                "model": settings.vision_model,
                "messages": [{"role": "user", "content": contenu}],
                "temperature": 0.0,
                "max_tokens": 1200,
                "stream": False,
            },
            headers=headers,
            timeout=settings.vision_timeout_s,
        )
        response.raise_for_status()
        texte = response.json()["choices"][0]["message"]["content"]
        return parse_json_response(texte)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Vision/OCR indisponible (%s)", exc)
        return None


def _nettoyer(data: dict | None, nom_fichier: str, mode: str) -> ScanAnalysis:
    if not isinstance(data, dict):
        return ScanAnalysis(
            nom_fichier=nom_fichier,
            mode_extraction=mode,
            score_lisibilite=0.1 if mode == "texte" else 0.0,
            anomalies_visuelles=["extraction impossible / endpoint vision indisponible"]
            if mode != "texte"
            else ["contenu texte insuffisant pour l'extraction"],
            resume="Analyse dégradée : endpoint vision/OCR indisponible ou réponse illisible."
            if mode != "texte"
            else "Texte extrait du PDF insuffisant pour une extraction structurée.",
        )
    return ScanAnalysis(
        nom_fichier=nom_fichier,
        type_document=str(data.get("type_document") or "autre"),
        date_document=data.get("date_document") or None,
        emetteur=data.get("emetteur"),
        destinataire=data.get("destinataire"),
        montant=float(m) if (m := data.get("montant")) is not None else None,
        devise=data.get("devise"),
        numero_reference=data.get("numero_reference"),
        mentions_obligatoires_detectees=[str(x) for x in data.get("mentions_obligatoires_detectees") or []],
        montant_lignes=[float(x) for x in data.get("montant_lignes") or [] if isinstance(x, (int, float))],
        resume=str(data.get("resume") or ""),
        score_lisibilite=float(data.get("score_lisibilite") or 0.5),
        anomalies_visuelles=[str(x) for x in data.get("anomalies_visuelles") or []],
        mode_extraction=mode,
        brut=data,
    )


def analyser_scan(nom_fichier: str, content_type: str, data: bytes) -> ScanAnalysis:
    """Analyse un scan (image ou PDF) et retourne une extraction JSON structurée."""
    suffixe = PurePosixPath(nom_fichier).suffix.lower().lstrip(".")
    est_image = content_type in IMAGES_MIME or suffixe in {"png", "jpg", "jpeg", "webp", "gif"}
    est_pdf = content_type == "application/pdf" or suffixe == "pdf"

    if est_image:
        b64 = base64.b64encode(data).decode("ascii")
        resultat = _appeler_vision(
            [
                {"type": "text", "text": VISION_PROMPT},
                {"type": "image_url", "image_url": {"url": f"data:{content_type or 'image/png'};base64,{b64}"}},
            ]
        )
        return _nettoyer(resultat, nom_fichier, "vision")

    if est_pdf:
        texte = _extraire_texte_pdf(data)
        if len(texte.strip()) > 60:
            resultat = _appeler_vision(
                [{"type": "text", "text": PROMPT_TEXTE.format(contenu=texte[:8000])}]
            )
            analyse = _nettoyer(resultat, nom_fichier, "vision")
            if analyse.mode_extraction == "vision":
                return analyse
        return _nettoyer(None, nom_fichier, "texte")

    return ScanAnalysis(
        nom_fichier=nom_fichier,
        type_document="autre",
        score_lisibilite=0.0,
        anomalies_visuelles=[f"type de fichier non pris en charge (.{suffixe or 'inconnu'})"],
        mode_extraction="indisponible",
        resume="Seuls les PDF et les images sont analysables.",
    )


def json_compact(analyse: ScanAnalysis) -> str:
    return json.dumps(analyse.model_dump(mode="json", exclude={"brut"}), ensure_ascii=False)
