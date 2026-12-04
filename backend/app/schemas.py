"""Schémas Pydantic partagés (transfert, analyse de scan, rapport d'audit)."""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# Transfert
# ---------------------------------------------------------------------------
SENS_VALUES = ("sortie", "entree")
TYPE_REGLEMENT_VALUES = ("transfert_bancaire", "especes", "cheque", "carte_bancaire", "autre")


class TransferInput(BaseModel):
    """Caractéristiques du transfert fournies par l'utilisateur (panneau dédié)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    motif: str = "autre"
    sens: str | None = None
    montant: float | None = Field(default=None, ge=0)
    devise: str = "XOF"
    contrevaleur_fcfa: float | None = Field(default=None, ge=0)
    pays_contrepartie: str | None = None
    zone_uemoa: bool | None = None
    type_reglement: str | None = None
    date_operation: date | None = None
    observations: str | None = None

    @field_validator("sens")
    @classmethod
    def _check_sens(cls, v: str | None) -> str | None:
        if v is not None and v not in SENS_VALUES:
            raise ValueError(f"sens doit valoir {' ou '.join(SENS_VALUES)}")
        return v

    @field_validator("devise")
    @classmethod
    def _upper_devise(cls, v: str) -> str:
        return v.strip().upper()

    def montant_fcfa_estime(self, taux: dict[str, float]) -> float | None:
        if self.contrevaleur_fcfa is not None:
            return float(self.contrevaleur_fcfa)
        if self.montant is None:
            return None
        rate = taux.get(self.devise)
        return float(self.montant) * rate if rate else None


# ---------------------------------------------------------------------------
# Analyse vision / OCR d'un scan
# ---------------------------------------------------------------------------
class ScanAnalysis(BaseModel):
    """Résultat structuré de l'extraction vision/OCR d'une pièce scannée."""

    model_config = ConfigDict(str_strip_whitespace=True)

    nom_fichier: str
    type_document: str = "inconnu"
    date_document: date | None = None
    emetteur: str | None = None
    destinataire: str | None = None
    montant: float | None = None
    devise: str | None = None
    numero_reference: str | None = None
    mentions_obligatoires_detectees: list[str] = Field(default_factory=list)
    montant_lignes: list[float] = Field(default_factory=list)
    resume: str = ""
    score_lisibilite: float = 0.0
    anomalies_visuelles: list[str] = Field(default_factory=list)
    mode_extraction: str = "indisponible"  # vision | texte | indisponible
    brut: dict[str, Any] = Field(default_factory=dict)

    @field_validator("devise")
    @classmethod
    def _upper_devise(cls, v: str | None) -> str | None:
        return v.strip().upper() if isinstance(v, str) and v.strip() else v

    @field_validator("score_lisibilite")
    @classmethod
    def _clamp_score(cls, v: float) -> float:
        return max(0.0, min(1.0, float(v)))


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------
class Statut(str, Enum):
    CONFORME = "conforme"
    MANQUANT = "manquant"
    INCOHERENT = "incoherent"
    INFO = "info"
    NON_APPLICABLE = "non_applicable"


class CheckResult(BaseModel):
    code: str
    titre: str
    statut: Statut
    message: str
    reference: str = ""
    details: dict[str, Any] = Field(default_factory=dict)


class Incoherence(BaseModel):
    code: str
    gravite: str = "moyenne"  # faible | moyenne | elevee
    message: str
    pieces: list[str] = Field(default_factory=list)


class SourceReglementaire(BaseModel):
    texte_reference: str
    article_ou_section: str
    titre: str
    extrait: str = ""
    score: float = 0.0
