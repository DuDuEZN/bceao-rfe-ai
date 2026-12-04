#!/usr/bin/env python3
"""Seed de démonstration : corpus RFE 2025 (markdown) + dossier d'exemple.

Usage (depuis backend/) :
    python scripts/seed_demo.py
    python scripts/seed_demo.py --corpus ../docs/corpus_rfe_2025 --avec-exemple
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings
from app.db.session import SessionLocal, init_db
from app.ingestion.chunker_rfe import split_markdown
from app.ingestion.indexer import upsert_chunks


def seed_corpus(dossier: Path) -> int:
    db = SessionLocal()
    try:
        total = 0
        for fichier in sorted(dossier.rglob("*.md")):
            chunks = split_markdown(
                fichier.read_text(encoding="utf-8"),
                texte_reference=fichier.stem,
                source_fichier=fichier.name,
            )
            total += upsert_chunks(db, chunks)
            print(f"[corpus] {fichier.name} : {len(chunks)} chunks")
        return total
    finally:
        db.close()


def seed_exemple() -> None:
    from datetime import date

    from app.db.models import AuditReport, ChatMessage, ChatSession, ScanPiece, TransferSpec

    db = SessionLocal()
    try:
        if db.query(ChatSession).filter_by(titre="Démo — importation de matériel").first():
            print("[exemple] dossier de démonstration déjà présent, ignoré")
            return
        session = ChatSession(titre="Démo — importation de matériel")
        db.add(session)
        db.commit()
        db.refresh(session)

        db.add(
            ChatMessage(
                session_id=session.id,
                role="user",
                contenu="Je veux importer du matériel informatique depuis la France pour 25 000 000 FCFA. Quelles sont les règles ?",
                meta={},
            )
        )
        db.commit()
        db.refresh(session)

        db.add(
            TransferSpec(
                session_id=session.id,
                motif="import_biens",
                sens="sortie",
                montant=38_000.0,
                devise="EUR",
                contrevaleur_fcfa=24_926_366.0,
                pays_contrepartie="France",
                zone_uemoa=False,
                type_reglement="transfert_bancaire",
                date_operation=date(2025, 8, 12),
                observations="Acompte de 40 % du montant de la facture",
            )
        )
        db.add(
            ScanPiece(
                session_id=session.id,
                nom_fichier="facture_fournisseur_demo.pdf",
                type_document="facture",
                score_lisibilite=0.82,
                donnees_extraites={
                    "type_document": "facture",
                    "date_document": "2025-07-30",
                    "montant": 38_000.0,
                    "devise": "EUR",
                    "mentions_obligatoires_detectees": ["numero", "date", "montant", "devise", "vendeur"],
                    "anomalies_visuelles": ["cachet du vendeur peu lisible"],
                },
                anomalies_visuelles=["cachet du vendeur peu lisible"],
            )
        )
        db.add(
            ChatMessage(
                session_id=session.id,
                role="assistant",
                contenu=(
                    "## 📋 Rapport d'audit (démo)\n\n"
                    "**Transfert de 25 000 000 FCFA** — motif *importation de biens*.\n\n"
                    "- ❌ Domiciliation obligatoire au-delà de 20 000 000 FCFA (Instr. 02 art. 3) : dossier absent.\n"
                    "- ⚠️ Acompte déclaré de 40 % : à faire mentionner sur la facture (Instr. 13, Annexe 1).\n"
                    "- ✅ Facture commerciale fournie avec numéros, dates et montants.\n\n"
                    "_Dossier de démonstration généré par scripts/seed_demo.py._"
                ),
                meta={"type": "rapport_audit", "demo": True},
            )
        )
        db.add(AuditReport(session_id=session.id, score_conformite=0.5, rapport={"demo": True, "motif": "import_biens"}))
        db.commit()
        print("[exemple] dossier de démonstration créé")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed de démonstration RFE 2025")
    parser.add_argument("--corpus", type=Path, default=Path(settings.corpus_demo_dir))
    parser.add_argument("--avec-exemple", action="store_true", help="Créer également un dossier d'exemple")
    args = parser.parse_args()

    init_db()
    total = seed_corpus(args.corpus)
    print(f"Corpus seedé : {total} chunks.")
    if args.avec_exemple:
        seed_exemple()


if __name__ == "__main__":
    main()
