"""Chargement de la configuration depuis les variables d'environnement (.env)."""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "BCEAO RFE Chatbot"
    app_version: str = "0.1.0"

    # --- Base de données ---
    database_url: str = "postgresql+psycopg://rfe:rfe@localhost:5432/rfe"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    uploads_dir: str = "./uploads"

    # --- LLM (API compatible OpenAI) ---
    llm_enabled: bool = True
    llm_api_base: str = "http://localhost:11434/v1"
    llm_api_key: str = "changeme"
    llm_model: str = "llama3.1:8b"
    llm_temperature: float = 0.2
    llm_timeout_s: int = 120

    # --- Embeddings ---
    embedding_api_base: str = "http://localhost:11434/v1"
    embedding_api_key: str = "changeme"
    embedding_model: str = "nomic-embed-text"
    embed_dim: int = 768

    # --- Vision / OCR ---
    vision_enabled: bool = True
    vision_api_base: str = "http://localhost:11434/v1"
    vision_api_key: str = "changeme"
    vision_model: str = "llava:13b"
    vision_timeout_s: int = 180

    # --- Corpus de démonstration ---
    corpus_demo_dir: str = "./docs/corpus_rfe_2025"

    # --- Seuils & règles métier (textes officiels RFE 2025) ---
    # Domiciliation des importations de biens/services et des IDE : art. 3 Instr. 02 et art. 2 Instr. 10
    seuil_domiciliation_fcfa: float = 20_000_000
    # Allocations en devises aux voyageurs en billets : art. 2 Instr. 06
    plafond_allocation_voyageurs_fcfa: float = 3_500_000
    delai_apurement_jours: int = 90
    tolerance_change_pct: float = 2.0
    tolerance_arithmetique_pct: float = 1.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
