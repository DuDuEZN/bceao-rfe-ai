"""Modèles ORM — corpus RFE, sessions de chat, messages, scans, transferts, audits."""
from __future__ import annotations

from datetime import date, datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.config import settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class CorpusRFE(Base):
    """Corpus réglementaire RFE 2025 découpé par article / instruction / annexe."""

    __tablename__ = "corpus_rfe"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    texte_reference: Mapped[str] = mapped_column(String(255), index=True)
    titre: Mapped[str] = mapped_column(String(512))
    article_ou_section: Mapped[str] = mapped_column(String(255), default="")
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(64)), default=list)
    contenu: Mapped[str] = mapped_column(Text)
    source_fichier: Mapped[str] = mapped_column(String(512), default="")
    embedding = mapped_column(Vector(settings.embed_dim), nullable=True)
    search_vector = mapped_column(TSVECTOR, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    titre: Mapped[str] = mapped_column(String(255), default="Nouvelle conversation")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="ChatMessage.id"
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))  # user | assistant
    contenu: Mapped[str] = mapped_column(Text)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped[ChatSession] = relationship(back_populates="messages")
    scans: Mapped[list["ScanPiece"]] = relationship(
        back_populates="message", cascade="all, delete-orphan"
    )


class ScanPiece(Base):
    """Pièce scannée jointe à un message, avec analyse vision/OCR structurée."""

    __tablename__ = "scan_pieces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    message_id: Mapped[int | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="CASCADE"), nullable=True, index=True
    )
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    nom_fichier: Mapped[str] = mapped_column(String(512))
    type_document: Mapped[str] = mapped_column(String(64), default="inconnu")
    score_lisibilite: Mapped[float] = mapped_column(Float, default=0.0)
    donnees_extraites: Mapped[dict] = mapped_column(JSONB, default=dict)
    anomalies_visuelles: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    message: Mapped[ChatMessage | None] = relationship(back_populates="scans")


class TransferSpec(Base):
    """Caractéristiques du transfert renseignées dans le panneau dédié."""

    __tablename__ = "transfer_specs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    message_id: Mapped[int | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="SET NULL"), nullable=True
    )
    motif: Mapped[str] = mapped_column(String(64), default="autre")
    sens: Mapped[str | None] = mapped_column(String(16), nullable=True)  # sortie | entree
    montant: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    devise: Mapped[str] = mapped_column(String(8), default="XOF")
    contrevaleur_fcfa: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    pays_contrepartie: Mapped[str | None] = mapped_column(String(96), nullable=True)
    zone_uemoa: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    type_reglement: Mapped[str | None] = mapped_column(String(32), nullable=True)
    date_operation: Mapped[date | None] = mapped_column(Date, nullable=True)
    observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditReport(Base):
    """Rapport d'audit structuré (contrôles déterministes + RAG + synthèse)."""

    __tablename__ = "audit_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    message_id: Mapped[int | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="SET NULL"), nullable=True
    )
    score_conformite: Mapped[float] = mapped_column(Float, default=0.0)
    rapport: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


SEARCH_VECTOR_SQL = """
CREATE OR REPLACE FUNCTION rfe_chunks_tsv_update() RETURNS trigger AS $$
BEGIN
  NEW.search_vector := to_tsvector('french',
      coalesce(NEW.titre, '') || ' ' || coalesce(NEW.article_ou_section, '') || ' ' ||
      coalesce(NEW.texte_reference, '') || ' ' || coalesce(NEW.contenu, ''));
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""
