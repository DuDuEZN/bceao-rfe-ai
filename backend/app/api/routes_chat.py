"""POST /api/chat/message — texte + fichiers scannés + paramètres de transfert (multipart)."""
from __future__ import annotations

import logging
from datetime import date as date_type

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.advisor import chat_orchestrator
from app.db.models import AuditReport, ChatMessage, ChatSession, ScanPiece, TransferSpec
from app.db.session import SessionDep
from app.ingestion.vision_extractor import analyser_scan
from app.schemas import TransferInput

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])

MAX_TAILLE_FICHIER = 15 * 1024 * 1024
TYPES_ACCEPTES = {"application/pdf", "image/png", "image/jpeg", "image/jpg", "image/webp"}


def _optionnel(valeur: str | None) -> str | None:
    valeur = (valeur or "").strip()
    return valeur or None


@router.post("/message")
async def post_message(
    db: SessionDep,
    message: str = Form(""),
    session_id: int | None = Form(None),
    files: list[UploadFile] = File(default=[]),
    # --- Panneau « Caractéristiques du transfert » ---
    motif: str = Form("autre"),
    sens: str | None = Form(None),
    montant: float | None = Form(None),
    devise: str = Form("XOF"),
    contrevaleur_fcfa: float | None = Form(None),
    pays_contrepartie: str | None = Form(None),
    zone_uemoa: bool | None = Form(None),
    type_reglement: str | None = Form(None),
    date_operation: date_type | None = Form(None),
    observations: str | None = Form(None),
) -> dict:
    if not message.strip() and not files:
        raise HTTPException(status_code=422, detail="Message vide : fournir un texte ou au moins un fichier.")

    # --- Session ---
    session: ChatSession | None = None
    if session_id is not None:
        session = db.query(ChatSession).filter_by(id=session_id).first()
        if session is None:
            raise HTTPException(status_code=404, detail=f"Session {session_id} introuvable.")
    if session is None:
        session = ChatSession(titre=(message.strip()[:80] or "Audit de dossier"))
        db.add(session)
        db.commit()
        db.refresh(session)

    # --- Sauvegarde du message utilisateur ---
    user_message = ChatMessage(session_id=session.id, role="user", contenu=message.strip(), meta={})
    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    # --- Analyse vision/OCR des scans ---
    analyses = []
    scan_rows: list[ScanPiece] = []
    for upload in files[:10]:
        data = await upload.read()
        if len(data) > MAX_TAILLE_FICHIER:
            raise HTTPException(status_code=413, detail=f"Fichier trop volumineux (> 15 Mo) : {upload.filename}")
        if upload.content_type not in TYPES_ACCEPTES:
            raise HTTPException(
                status_code=415,
                detail=f"Type de fichier non pris en charge ({upload.content_type}). PDF ou images uniquement.",
            )
        analyse = analyser_scan(upload.filename or "scan", upload.content_type or "application/octet-stream", data)
        analyses.append(analyse)
        scan_rows.append(
            ScanPiece(
                session_id=session.id,
                message_id=user_message.id,
                nom_fichier=analyse.nom_fichier,
                type_document=analyse.type_document,
                score_lisibilite=analyse.score_lisibilite,
                donnees_extraites=analyse.model_dump(mode="json", exclude={"brut", "nom_fichier"}),
                anomalies_visuelles=analyse.anomalies_visuelles,
            )
        )
        db.add(scan_rows[-1])

    # --- Caractéristiques du transfert ---
    transfer = TransferInput(
        motif=motif or "autre",
        sens=_optionnel(sens),
        montant=montant,
        devise=devise or "XOF",
        contrevaleur_fcfa=contrevaleur_fcfa,
        pays_contrepartie=_optionnel(pays_contrepartie),
        zone_uemoa=zone_uemoa,
        type_reglement=_optionnel(type_reglement),
        date_operation=date_operation,
        observations=_optionnel(observations),
    )
    db.add(TransferSpec(session_id=session.id, message_id=user_message.id, **transfer.model_dump()))
    db.commit()

    # --- Routage conversationnel (Q&A / simulation / audit) ---
    try:
        reponse = chat_orchestrator.router(db, message.strip(), analyses, transfer)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Échec du traitement du message")
        raise HTTPException(status_code=500, detail=f"Traitement impossible : {exc}") from exc

    # --- Sauvegarde du message assistant + rapport d'audit éventuel ---
    assistant_message = ChatMessage(
        session_id=session.id,
        role="assistant",
        contenu=reponse["contenu_markdown"],
        meta={
            "type": reponse["type"],
            "questions": reponse.get("questions", []),
            "sources": reponse.get("sources", []),
            "scans": reponse.get("scans", []),
            "audit": reponse.get("audit"),
        },
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(assistant_message)

    if reponse["type"] == "rapport_audit" and reponse.get("audit"):
        db.add(
            AuditReport(
                session_id=session.id,
                message_id=assistant_message.id,
                score_conformite=float(reponse["audit"].get("score_conformite", 0.0)),
                rapport=reponse["audit"],
            )
        )
        db.commit()

    return {
        "session_id": session.id,
        "message_id": assistant_message.id,
        "type": reponse["type"],
        "contenu_markdown": reponse["contenu_markdown"],
        "questions": reponse.get("questions", []),
        "sources": reponse.get("sources", []),
        "scans": reponse.get("scans", []),
        "audit": reponse.get("audit"),
    }
