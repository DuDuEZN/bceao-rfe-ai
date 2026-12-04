"""Historique des conversations, messages, scans et rapports d'audit."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.db.models import AuditReport, ChatMessage, ChatSession, ScanPiece, TransferSpec
from app.db.session import SessionDep

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _session_ou_404(db: SessionDep, session_id: int) -> ChatSession:
    session = db.query(ChatSession).filter_by(id=session_id).first()
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session {session_id} introuvable.")
    return session


@router.get("")
def liste_sessions(db: SessionDep, limit: int = 50) -> dict:
    sessions = db.query(ChatSession).order_by(ChatSession.id.desc()).limit(limit).all()
    return {
        "sessions": [
            {
                "id": s.id,
                "titre": s.titre,
                "created_at": s.created_at.isoformat(),
                "nb_messages": db.query(ChatMessage).filter_by(session_id=s.id).count(),
            }
            for s in sessions
        ]
    }


@router.post("")
def creer_session(db: SessionDep, titre: str = "Nouvelle conversation") -> dict:
    session = ChatSession(titre=titre[:255])
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "titre": session.titre, "created_at": session.created_at.isoformat()}


@router.get("/{session_id}")
def detail_session(db: SessionDep, session_id: int) -> dict:
    session = _session_ou_404(db, session_id)
    return {
        "id": session.id,
        "titre": session.titre,
        "created_at": session.created_at.isoformat(),
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "contenu": m.contenu,
                "meta": m.meta,
                "created_at": m.created_at.isoformat(),
                "scans": [
                    {
                        "id": sc.id,
                        "nom_fichier": sc.nom_fichier,
                        "type_document": sc.type_document,
                        "score_lisibilite": sc.score_lisibilite,
                        "donnees_extraites": sc.donnees_extraites,
                        "anomalies_visuelles": sc.anomalies_visuelles,
                    }
                    for sc in db.query(ScanPiece).filter_by(message_id=m.id).all()
                ],
            }
            for m in db.query(ChatMessage).filter_by(session_id=session_id).order_by(ChatMessage.id).all()
        ],
        "transferts": [
            {
                "motif": t.motif,
                "sens": t.sens,
                "montant": float(t.montant) if t.montant is not None else None,
                "devise": t.devise,
                "contrevaleur_fcfa": float(t.contrevaleur_fcfa) if t.contrevaleur_fcfa is not None else None,
                "pays_contrepartie": t.pays_contrepartie,
                "zone_uemoa": t.zone_uemoa,
                "type_reglement": t.type_reglement,
                "date_operation": t.date_operation.isoformat() if t.date_operation else None,
                "observations": t.observations,
            }
            for t in db.query(TransferSpec).filter_by(session_id=session_id).all()
        ],
    }


@router.get("/{session_id}/audits")
def audits_session(db: SessionDep, session_id: int) -> dict:
    _session_ou_404(db, session_id)
    audits = (
        db.query(AuditReport)
        .filter_by(session_id=session_id)
        .order_by(AuditReport.id.desc())
        .all()
    )
    return {
        "audits": [
            {
                "id": a.id,
                "message_id": a.message_id,
                "score_conformite": a.score_conformite,
                "rapport": a.rapport,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ]
    }


@router.get("/{session_id}/scans")
def scans_session(db: SessionDep, session_id: int) -> dict:
    _session_ou_404(db, session_id)
    scans = db.query(ScanPiece).filter_by(session_id=session_id).order_by(ScanPiece.id).all()
    return {
        "scans": [
            {
                "id": sc.id,
                "message_id": sc.message_id,
                "nom_fichier": sc.nom_fichier,
                "type_document": sc.type_document,
                "score_lisibilite": sc.score_lisibilite,
                "donnees_extraites": sc.donnees_extraites,
                "anomalies_visuelles": sc.anomalies_visuelles,
            }
            for sc in scans
        ]
    }


@router.delete("/{session_id}")
def supprimer_session(db: SessionDep, session_id: int) -> dict:
    session = _session_ou_404(db, session_id)
    db.delete(session)
    db.commit()
    return {"supprime": session_id}
