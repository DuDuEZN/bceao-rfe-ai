"""Connexion PostgreSQL (psycopg3 + SQLAlchemy 2.0) et initialisation du schéma."""
from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.db.models import SEARCH_VECTOR_SQL, Base

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


SessionDep = Annotated[Session, Depends(get_db)]


def init_db() -> None:
    """Crée l'extension pgvector, les tables, le trigger tsvector et les index GIN."""
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(conn)
        conn.execute(text(SEARCH_VECTOR_SQL))
        conn.execute(
            text(
                "DROP TRIGGER IF EXISTS trg_rfe_chunks_tsv ON corpus_rfe;"
                "CREATE TRIGGER trg_rfe_chunks_tsv BEFORE INSERT OR UPDATE OF titre, article_ou_section, contenu "
                "ON corpus_rfe FOR EACH ROW EXECUTE FUNCTION rfe_chunks_tsv_update();"
            )
        )
        conn.execute(
            text("CREATE INDEX IF NOT EXISTS idx_corpus_rfe_search ON corpus_rfe USING GIN (search_vector)")
        )
        conn.execute(
            text("CREATE INDEX IF NOT EXISTS idx_corpus_rfe_texte ON corpus_rfe (texte_reference)")
        )
