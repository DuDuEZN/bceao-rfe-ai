#!/usr/bin/env python3
"""Ingestion des PDF officiels RFE 2025 dans le corpus (pgvector + plein texte).

Usage (depuis backend/, environnement activé) :
    python scripts/ingest_rfe_pdfs.py --pdfs ../docs/corpus_rfe_2025
    python scripts/ingest_rfe_pdfs.py --pdfs /chemin/vers/pdfs --remplacer
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pypdf import PdfReader

from app.config import settings
from app.db.session import SessionLocal, init_db
from app.ingestion.chunker_rfe import split_markdown, split_texte_brut
from app.ingestion.indexer import clear_corpus, upsert_chunks


def extraire_pdf(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)


def ingerer_dossier(dossier: Path, remplacer: bool) -> int:
    db = SessionLocal()
    total = 0
    try:
        fichiers = sorted(list(dossier.rglob("*.pdf")) + list(dossier.rglob("*.md")))
        if not fichiers:
            print(f"Aucun PDF/markdown trouvé dans {dossier}")
            return 0
        for fichier in fichiers:
            texte_reference = fichier.stem
            if fichier.suffix.lower() == ".pdf":
                texte = extraire_pdf(fichier.read_bytes())
                chunks = split_texte_brut(texte, texte_reference=texte_reference, source_fichier=fichier.name)
            else:
                chunks = split_markdown(
                    fichier.read_text(encoding="utf-8"),
                    texte_reference=texte_reference,
                    source_fichier=fichier.name,
                )
            if remplacer:
                clear_corpus(db, texte_reference=texte_reference)
            n = upsert_chunks(db, chunks)
            total += n
            print(f"[OK] {fichier.name} : {n} chunks indexés")
    finally:
        db.close()
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingestion des PDF officiels RFE 2025")
    parser.add_argument("--pdfs", type=Path, default=Path(settings.corpus_demo_dir), help="Dossier contenant les PDF/markdown")
    parser.add_argument("--remplacer", action="store_true", help="Supprimer les chunks existants du même texte de référence")
    args = parser.parse_args()

    init_db()
    total = ingerer_dossier(args.pdfs, args.remplacer)
    print(f"Terminé : {total} chunks indexés dans le corpus RFE.")


if __name__ == "__main__":
    main()
