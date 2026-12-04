"""Indexation des PDF officiels RFE 2025 + recherche dans le corpus."""
from __future__ import annotations

import io
import logging
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from pypdf import PdfReader

from app.config import settings
from app.db.session import SessionDep
from app.ingestion.chunker_rfe import split_markdown, split_texte_brut
from app.ingestion.indexer import clear_corpus, corpus_stats, hybrid_search, upsert_chunks

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/corpus", tags=["corpus"])

MAX_PDF_OCTETS = 50 * 1024 * 1024


def _extraire_texte_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"Lecture PDF impossible : {exc}") from exc


@router.post("/ingest-pdf")
async def ingest_pdf(db: SessionDep, files: list[UploadFile] = File(...), remplacer: bool = True) -> dict:
    """Indexe un ou plusieurs PDF officiels (Règlement / Instructions) dans le corpus."""
    if not files:
        raise HTTPException(status_code=422, detail="Aucun fichier fourni.")
    total = 0
    textes: list[str] = []
    for upload in files:
        if upload.content_type != "application/pdf":
            raise HTTPException(status_code=415, detail=f"Seuls les PDF sont acceptés ({upload.filename}).")
        data = await upload.read()
        if len(data) > MAX_PDF_OCTETS:
            raise HTTPException(status_code=413, detail=f"PDF trop volumineux : {upload.filename}")
        nom = Path(upload.filename or "document.pdf").stem
        texte = _extraire_texte_pdf(data)
        if remplacer:
            clear_corpus(db, texte_reference=nom)
        chunks = split_texte_brut(texte, texte_reference=nom, source_fichier=upload.filename or "document.pdf")
        total += upsert_chunks(db, chunks)
        textes.append(nom)
    return {"chunks_indexes": total, "textes": textes}


@router.post("/seed-demo")
def seed_demo(db: SessionDep) -> dict:
    """Charge le corpus de démonstration (extraits RFE 2025 en markdown)."""
    dossier = Path(settings.corpus_demo_dir)
    if not dossier.is_dir():
        raise HTTPException(status_code=404, detail=f"Répertoire corpus introuvable : {dossier}")
    total = 0
    textes: list[str] = []
    for fichier in sorted(dossier.rglob("*.md")):
        if fichier.name.lower() == "readme.md":
            continue
        chunks = split_markdown(fichier.read_text(encoding="utf-8"), texte_reference=fichier.stem, source_fichier=fichier.name)
        total += upsert_chunks(db, chunks)
        textes.append(fichier.name)
    if total == 0:
        raise HTTPException(status_code=422, detail="Aucun fichier markdown trouvé dans le corpus.")
    return {"chunks_indexes": total, "fichiers": textes}


@router.get("/search")
def search(db: SessionDep, q: str, top_k: int = 6, texte_reference: str | None = None) -> dict:
    return {"requete": q, "resultats": hybrid_search(db, q, top_k=max(1, min(top_k, 20)), texte_reference=texte_reference)}


@router.get("/stats")
def stats(db: SessionDep) -> dict:
    return corpus_stats(db)


@router.delete("/purge")
def purge(db: SessionDep, texte_reference: str | None = None) -> dict:
    return {"chunks_supprimes": clear_corpus(db, texte_reference)}
