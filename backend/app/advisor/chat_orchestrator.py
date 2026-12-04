"""Routage conversationnel : Q&A réglementaire / simulation de transfert / audit de scans."""
from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.config import settings
from app.engine.auditor import run_audit
from app.engine.rules_catalog import MOTIFS, TAUX_DEMO, get_motif
from app.ingestion.indexer import hybrid_search
from app.ingestion.vision_extractor import json_compact
from app.llm_client import chat_complete
from app.schemas import ScanAnalysis, TransferInput

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Tu es l'assistant réglementaire officiel de l'application bceao-rfe-chatbot, dédié à la "
    "réglementation des Relations Financières Extérieures (RFE) de la BCEAO / UEMOA : "
    "Règlement n° 06/2024/CM/UEMOA et Instructions n° 01/07/2025/RFE à 15/07/2025/RFE "
    "(en vigueur depuis le 1er août 2025). "
    "Réponds en français, en Markdown soigné, de manière factuelle et opérationnelle. "
    "Cite toujours les textes (instruction / article) fournis dans le CONTEXTE RÉGLEMENTAIRE. "
    "N'invente jamais une règle ou un seuil absent du contexte ; signale les zones d'incertitude. "
    "Structure tes réponses : règle applicable, conditions/seuils, documents exigés et mentions "
    "attendues sur chaque document (numéro, dates, montants, devise, cachets/signatures, "
    "justification d'exécution, obligations d'apurement)."
)


def _detecter_intention(message: str, nb_scans: int, transfer: TransferInput) -> str:
    bas = message.lower()
    if nb_scans > 0:
        return "audit"
    if any(m in bas for m in ("audit", "analyse ce dossier", "vérifier ce dossier", "contrôle", "controle", "analyser")):
        return "audit"
    champs_transfert = [transfer.motif not in (None, "autre"), transfer.sens is not None, transfer.montant is not None, transfer.pays_contrepartie is not None]
    if any(champs_transfert):
        return "simulation"
    if any(m in bas for m in ("je veux", "je souhaite", "puis-je", "je dois", "je vais", "transférer", "transferer", "payer", "envoyer", "importer", "exporter", "domicilier", "simuler")):
        return "simulation"
    return "question"


CHAMPS_BLOQUANTS = [
    ("motif", "le motif du transfert (importation de biens, services, scolarité, soins médicaux, dons...)"),
    ("sens", "le sens du flux (sortie ou entrée de devises)"),
    ("montant", "le montant et la devise du transfert"),
    ("pays_contrepartie", "le pays de la contrepartie (zone UEMOA ou hors UEMOA)"),
    ("type_reglement", "le mode de règlement (transfert bancaire, espèces, chèque...)"),
]


def _champs_manquants(transfer: TransferInput) -> list[str]:
    manquants: list[str] = []
    if transfer.motif in (None, "", "autre"):
        manquants.append("motif")
    if transfer.sens is None:
        manquants.append("sens")
    if transfer.montant is None or transfer.montant <= 0:
        manquants.append("montant")
    if transfer.pays_contrepartie is None and transfer.zone_uemoa is None:
        manquants.append("pays_contrepartie")
    if transfer.type_reglement is None:
        manquants.append("type_reglement")
    return manquants


def _questions_clarification(manquants: list[str]) -> list[str]:
    libelles = dict(CHAMPS_BLOQUANTS)
    return [f"Pouvez-vous préciser {libelles[c]} ?" for c in manquants[:3]]


def _format_contexte(hits: list[dict[str, Any]]) -> str:
    if not hits:
        return "(Aucun extrait du corpus n'a été retrouvé — préciser que la réponse s'appuie sur les règles par défaut du moteur.)"
    blocs = []
    for i, h in enumerate(hits, 1):
        blocs.append(
            f"[{i}] {h['texte_reference']} — {h['article_ou_section']} ({h['titre']})\n{h['contenu'][:1200]}"
        )
    return "\n\n".join(blocs)


def _reference_moteur(transfer: TransferInput | None) -> str:
    lignes = [
        f"- Seuil de domiciliation : {settings.seuil_domiciliation_fcfa:,.0f} FCFA (au-delà, domiciliation auprès d'un intermédiaire agréé obligatoire — Instr. 02 art. 3 ; Instr. 10 art. 2).",
        f"- Allocations en devises aux voyageurs en billets : {settings.plafond_allocation_voyageurs_fcfa:,.0f} FCFA par personne et par voyage (Instr. 06 art. 2).",
        "- Délai d'exécution des demandes de transfert : 5 jours ouvrés (Instr. 13 art. 6).",
        f"- Apurement des dossiers domiciliés : {settings.delai_apurement_jours} jours (Instr. 03 art. 8).",
    ]
    if transfer:
        motif = get_motif(transfer.motif)
        lignes.insert(0, f"- Motif « {motif.libelle} » ({motif.reference}) : {motif.description}")
    return "\n".join(lignes)


# ---------------------------------------------------------------------------
# Mode déterministe (sans LLM)
# ---------------------------------------------------------------------------
def _reponse_deterministe_question(question: str, hits: list[dict[str, Any]]) -> str:
    if not hits:
        return (
            "### Réponse\n"
            "Aucun extrait correspondant n'a été retrouvé dans le corpus RFE indexé. "
            "Vérifiez l'indexation du corpus (route `POST /api/corpus/ingest-pdf`) ou reformulez la question.\n\n"
            "### Règles par défaut du moteur\n"
            + _reference_moteur(None)
        )
    lignes = ["### Extraits réglementaires pertinents"]
    for h in hits:
        extrait = h["contenu"][:600]
        lignes.append(f"**{h['texte_reference']} — {h['article_ou_section']}**\n\n> {extrait}\n")
    return "\n".join(lignes)


def _reponse_deterministe_simulation(transfer: TransferInput, hits: list[dict[str, Any]]) -> str:
    motif = get_motif(transfer.motif)
    lignes = [f"## Simulation de transfert — {motif.libelle}\n"]
    lignes.append("### Règles et seuils applicables")
    lignes.append(_reference_moteur(transfer))
    lignes.append("\n### Documents exigés (avec mentions attendues)")
    for piece in motif.pieces:
        statut = "obligatoire" if piece.obligatoire else "complémentaire"
        mentions = ", ".join(piece.mentions_obligatoires) or "—"
        lignes.append(f"- **{piece.nom}** ({statut}) : {piece.description} Mentions attendues : {mentions}.")
    lignes.append(f"\n### Obligations postérieures\n- Apurement du dossier : {motif.delai_apurement_jours or settings.delai_apurement_jours} jours après exécution, sur pièces justificatives.")
    if hits:
        lignes.append("\n### Sources du corpus")
        for h in hits[:3]:
            lignes.append(f"- {h['texte_reference']}, {h['article_ou_section']}")
    return "\n".join(lignes)


# ---------------------------------------------------------------------------
# Points d'entrée
# ---------------------------------------------------------------------------
def traiter_question(db: Session, message: str, transfer: TransferInput | None) -> dict[str, Any]:
    hits = hybrid_search(db, message, top_k=6)
    contexte = _format_contexte(hits)
    raw = chat_complete(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"CONTEXTE RÉGLEMENTAIRE (corpus RFE 2025) :\n{contexte}\n\nQUESTION DE L'UTILISATEUR :\n{message}",
            },
        ]
    )
    contenu = raw or _reponse_deterministe_question(message, hits)
    return {
        "type": "reponse",
        "contenu_markdown": contenu,
        "sources": hits,
    }


def traiter_simulation(db: Session, message: str, transfer: TransferInput) -> dict[str, Any]:
    manquants = _champs_manquants(transfer)
    requete = f"{message} {transfer.motif} {transfer.pays_contrepartie or ''}".strip()
    hits = hybrid_search(db, requete, top_k=5)

    if manquants:
        questions = _questions_clarification(manquants)
        raw = chat_complete(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"CONTEXTE RÉGLEMENTAIRE :\n{_format_contexte(hits)}\n\n"
                        f"DEMANDE : {message}\nDonnées déjà connues : {json.dumps(transfer.model_dump(mode='json'), ensure_ascii=False)}\n"
                        f"Données manquantes : {', '.join(manquants)}.\n"
                        "Pose 2 à 3 questions COURTES et ciblées pour obtenir les données bloquantes, "
                        "puis indique brièvement pourquoi chaque donnée est nécessaire (seuil, motif, zone). "
                        "Ne simule pas encore le transfert."
                    ),
                },
            ]
        )
        contenu = raw or (
            "Pour simuler votre transfert, j'ai besoin de quelques précisions :\n"
            + "\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1))
            + "\n\n_Renseignez-les dans le tiroir « Caractéristiques du transfert » ou répondez ici._"
        )
        return {
            "type": "questions_clarification",
            "contenu_markdown": contenu,
            "questions": questions,
            "sources": hits,
        }

    motif = get_motif(transfer.motif)
    raw = chat_complete(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"CONTEXTE RÉGLEMENTAIRE :\n{_format_contexte(hits)}\n\n"
                    f"DEMANDE : {message}\nCARACTÉRISTIQUES DU TRANSFERT : {json.dumps(transfer.model_dump(mode='json'), ensure_ascii=False)}\n"
                    "Simule le transfert : règles et seuils applicables (domiciliation, plafonds, zone), "
                    "documents exigés avec les SPÉCIFICITÉS attendues sur chaque document (mentions obligatoires, "
                    "montants, dates, cachets/signatures, justification d'exécution, obligations d'apurement), "
                    "et points de vigilance."
                ),
            },
        ]
    )
    contenu = raw or _reponse_deterministe_simulation(transfer, hits)
    return {
        "type": "simulation",
        "contenu_markdown": contenu,
        "sources": hits,
    }


def traiter_audit(
    db: Session,
    message: str,
    scans: list[ScanAnalysis],
    transfer: TransferInput,
) -> dict[str, Any]:
    requete = f"{transfer.motif} domiciliation documents exigés {message}"
    hits = hybrid_search(db, requete, top_k=6)
    rapport = run_audit(transfer, scans, hits)

    raw = chat_complete(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"CONTEXTE RÉGLEMENTAIRE :\n{_format_contexte(hits)}\n\n"
                    f"CARACTÉRISTIQUES DU TRANSFERT : {json.dumps(transfer.model_dump(mode='json'), ensure_ascii=False)}\n\n"
                    f"EXTRACTIONS VISION/OCR DES SCANS (JSON) :\n"
                    + "\n".join(json_compact(s) for s in scans)
                    + "\n\nRAPPORT D'AUDIT DÉTERMINISTE (JSON) :\n"
                    + rapport.model_dump_json()
                    + "\n\nRédige une synthèse d'audit claire en Markdown : ce que dit la réglementation, "
                    "ce qui est présent/conforme, ce qui manque ou est incohérent, et les recommandations "
                    "d'action priorisées. Ne contredis pas le rapport déterministe ; complète-le."
                ),
            },
        ]
    )
    contenu = raw or rapport.to_markdown()
    return {
        "type": "rapport_audit",
        "contenu_markdown": contenu,
        "audit": rapport.model_dump(mode="json"),
        "scans": [s.model_dump(mode="json", exclude={"brut"}) for s in scans],
        "sources": hits,
    }


def router(
    db: Session,
    message: str,
    scans: list[ScanAnalysis],
    transfer: TransferInput,
) -> dict[str, Any]:
    intention = _detecter_intention(message, len(scans), transfer)
    logger.info("Intention détectée : %s", intention)
    if intention == "audit":
        return traiter_audit(db, message, scans, transfer)
    if intention == "simulation":
        return traiter_simulation(db, message, transfer)
    return traiter_question(db, message, transfer)


def liste_motifs() -> list[dict[str, Any]]:
    return [
        {
            "code": m.code,
            "libelle": m.libelle,
            "reference": m.reference,
            "description": m.description,
            "pieces": [p.nom for p in m.pieces],
            "delai_apurement_jours": m.delai_apurement_jours,
            "plafond_acompte_pct": m.plafond_acompte_pct,
        }
        for m in MOTIFS.values()
    ]


def taux_de_change() -> dict[str, float]:
    return dict(TAUX_DEMO)
