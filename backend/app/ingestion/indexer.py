"""Indexation du corpus RFE : embeddings pgvector + recherche plein texte français."""
from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import Any

import httpx
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import CorpusRFE
from app.ingestion.chunker_rfe import ChunkRFE

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------
def _hash_embedding(texte: str, dim: int) -> list[float]:
    """Embedding de repli déterministe (hachage signé) si aucun endpoint n'est disponible."""
    vecteur = [0.0] * dim
    for token in re.findall(r"\w+", texte.lower()):
        h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
        vecteur[h % dim] += 1.0 if (h >> 64) % 2 == 0 else -1.0
    norme = math.sqrt(sum(v * v for v in vecteur)) or 1.0
    return [v / norme for v in vecteur]


def embed_texts(textes: list[str]) -> list[list[float]]:
    """Embeddings via endpoint compatible OpenAI, avec repli local déterministe."""
    if not textes:
        return []
    headers = {"Authorization": f"Bearer {settings.embedding_api_key}"}
    try:
        response = httpx.post(
            f"{settings.embedding_api_base.rstrip('/')}/embeddings",
            json={"model": settings.embedding_model, "input": textes},
            headers=headers,
            timeout=60,
        )
        response.raise_for_status()
        data = sorted(response.json()["data"], key=lambda d: d["index"])
        embeddings = [d["embedding"] for d in data]
        if all(len(e) == settings.embed_dim for e in embeddings):
            return embeddings
        logger.warning("Dimension d'embedding inattendue (%s) : repli local", [len(e) for e in embeddings][:1])
    except Exception as exc:  # noqa: BLE001
        logger.warning("Endpoint embeddings injoignable (%s) : embedding local de repli", exc)
    return [_hash_embedding(t, settings.embed_dim) for t in textes]


# ---------------------------------------------------------------------------
# Insertion / mise à jour du corpus
# ---------------------------------------------------------------------------
def clear_corpus(db: Session, texte_reference: str | None = None) -> int:
    query = db.query(CorpusRFE)
    if texte_reference:
        query = query.filter(CorpusRFE.texte_reference == texte_reference)
    n = query.delete()
    db.commit()
    return n


def upsert_chunks(db: Session, chunks: list[ChunkRFE], replace_source: bool = True) -> int:
    """Indexe des chunks (embeddings + colonne tsvector remplie par trigger)."""
    if replace_source:
        sources = {c.source_fichier for c in chunks if c.source_fichier}
        for source in sources:
            db.query(CorpusRFE).filter(CorpusRFE.source_fichier == source).delete()
        refs_sans_source = {c.texte_reference for c in chunks if not c.source_fichier}
        for ref in refs_sans_source:
            db.query(CorpusRFE).filter(
                CorpusRFE.texte_reference == ref, CorpusRFE.source_fichier == ""
            ).delete()

    embeddings = embed_texts([c.contenu for c in chunks])
    for chunk, emb in zip(chunks, embeddings):
        db.add(
            CorpusRFE(
                texte_reference=chunk.texte_reference,
                titre=chunk.titre,
                article_ou_section=chunk.article_ou_section,
                tags=chunk.tags,
                contenu=chunk.contenu,
                source_fichier=chunk.source_fichier,
                embedding=emb,
            )
        )
    db.commit()
    return len(chunks)


# ---------------------------------------------------------------------------
# Recherche hybride (vectorielle + plein texte)
# ---------------------------------------------------------------------------
def _tokens_french(query: str) -> str:
    mots = [m for m in re.findall(r"\w+", query.lower()) if len(m) > 2]
    return " & ".join(mots) if mots else query.lower()


def hybrid_search(db: Session, query: str, top_k: int = 6, texte_reference: str | None = None) -> list[dict[str, Any]]:
    """Recherche hybride : similarité vectorielle (pgvector) + ts_rank plein texte, fusion RRF."""
    if not query.strip():
        return []

    filtre = []
    if texte_reference:
        filtre.append(CorpusRFE.texte_reference == texte_reference)

    embedding = embed_texts([query])[0]
    vector_hits: list[CorpusRFE] = (
        db.query(CorpusRFE)
        .filter(CorpusRFE.embedding.isnot(None), *filtre)
        .order_by(CorpusRFE.embedding.cosine_distance(embedding))
        .limit(top_k * 4)
        .all()
    )

    tsquery = func.plainto_tsquery("french", query)
    texte_hits: list[tuple[CorpusRFE, float]] = (
        db.query(CorpusRFE, func.ts_rank(CorpusRFE.search_vector, tsquery).label("rank"))
        .filter(CorpusRFE.search_vector.op("@@")(tsquery), *filtre)
        .order_by(text("rank DESC"))
        .limit(top_k * 4)
        .all()
    )

    scores: dict[int, float] = {}
    chunks: dict[int, CorpusRFE] = {}
    for rang, chunk in enumerate(vector_hits):
        scores[chunk.id] = scores.get(chunk.id, 0.0) + 1.0 / (60 + rang)
        chunks[chunk.id] = chunk
    for rang, (chunk, _rank) in enumerate(texte_hits):
        scores[chunk.id] = scores.get(chunk.id, 0.0) + 1.0 / (60 + rang)
        chunks[chunk.id] = chunk

    tries = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    max_score = tries[0][1] if tries else 1.0
    resultats: list[dict[str, Any]] = []
    for chunk_id, score_rrf in tries:
        chunk = chunks[chunk_id]
        resultats.append(
            {
                "id": chunk.id,
                "texte_reference": chunk.texte_reference,
                "titre": chunk.titre,
                "article_ou_section": chunk.article_ou_section,
                "tags": list(chunk.tags or []),
                "contenu": chunk.contenu,
                "score": round(score_rrf / max_score, 3) if max_score else 0.0,
            }
        )
    return resultats


def corpus_stats(db: Session) -> dict[str, Any]:
    total = db.query(CorpusRFE).count()
    par_texte = (
        db.query(CorpusRFE.texte_reference, func.count(CorpusRFE.id))
        .group_by(CorpusRFE.texte_reference)
        .all()
    )
    return {
        "total_chunks": total,
        "par_texte_reference": {ref: n for ref, n in par_texte},
        "embed_dim": settings.embed_dim,
    }
