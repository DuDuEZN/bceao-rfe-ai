"""Application FastAPI — chatbot réglementaire et d'audit RFE BCEAO/UEMOA 2025."""
from __future__ import annotations

import inspect
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.advisor.chat_orchestrator import liste_motifs, taux_de_change
from app.api import routes_chat, routes_corpus, routes_sessions
from app.config import settings
from app.db.session import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

FASTAPI_KWARGS: dict = {}
if "telemetry" in inspect.signature(FastAPI.__init__).parameters:
    FASTAPI_KWARGS["telemetry"] = {
        "tracing": False,
        "metrics": False,
        "logs": False,
        "operation_spans": False,
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path(settings.uploads_dir).mkdir(parents=True, exist_ok=True)
    init_db()
    logger.info("Base de données initialisée (pgvector + plein texte français)")
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Chatbot réglementaire et d'audit de dossiers — Relations Financières Extérieures "
        "(Règlement n° 06/2024/CM/UEMOA + Instructions n° 01/07/2025/RFE à 15/07/2025/RFE)."
    ),
    lifespan=lifespan,
    **FASTAPI_KWARGS,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_chat.router)
app.include_router(routes_sessions.router)
app.include_router(routes_corpus.router)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "llm": settings.llm_enabled and settings.llm_api_base,
        "vision": settings.vision_enabled and settings.vision_api_base,
        "embeddings": settings.embedding_api_base,
    }


@app.get("/api/referentiel/motifs")
def referentiel_motifs() -> dict:
    return {"motifs": liste_motifs()}


@app.get("/api/referentiel/taux")
def referentiel_taux() -> dict:
    return {"taux_demo": taux_de_change()}
