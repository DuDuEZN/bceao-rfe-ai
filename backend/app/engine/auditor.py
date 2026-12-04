"""Assemblage des contrôles déterministes + RAG + synthèse du rapport d'audit."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.config import settings
from app.engine import rules_catalog
from app.engine.cross_validator import validate_transfer
from app.engine.rules_catalog import get_motif
from app.schemas import CheckResult, ScanAnalysis, SourceReglementaire, Statut, TransferInput


class AuditReport(BaseModel):
    motif: str
    motif_libelle: str
    sens: str | None = None
    montant_fcfa: float | None = None
    reglementation: list[SourceReglementaire] = Field(default_factory=list)
    conforme: list[CheckResult] = Field(default_factory=list)
    manquants: list[CheckResult] = Field(default_factory=list)
    incoherences: list[CheckResult] = Field(default_factory=list)
    infos: list[CheckResult] = Field(default_factory=list)
    incoherences_pieces: list[dict[str, Any]] = Field(default_factory=list)
    anomalies_scans: list[dict[str, Any]] = Field(default_factory=list)
    recommandations: list[str] = Field(default_factory=list)
    score_conformite: float = 0.0

    def to_markdown(self) -> str:
        motif = get_motif(self.motif)
        lignes: list[str] = []
        montant = f"{self.montant_fcfa:,.0f}".replace(",", " ") if self.montant_fcfa else "non renseigné"
        lignes.append(f"## 📋 Rapport d'audit — {motif.libelle}")
        lignes.append(f"**Contrevaleur estimée :** {montant} FCFA  |  **Sens :** {self.sens or 'non précisé'}")
        lignes.append(f"**Score de conformité :** {self.score_conformite:.0f} %\n")

        lignes.append("### Ce que dit la réglementation")
        if self.reglementation:
            for src in self.reglementation:
                extrait = f" — « {src.extrait[:220]}… »" if len(src.extrait) > 220 else (f" — « {src.extrait} »" if src.extrait else "")
                lignes.append(f"- **{src.texte_reference}, {src.article_ou_section or src.titre}**{extrait}")
        else:
            lignes.append(f"- {motif.reference} : {motif.description}")
        lignes.append("")

        def bloc(titre: str, checks: list[CheckResult], icone: str) -> None:
            lignes.append(f"### {icone} {titre}")
            if not checks:
                lignes.append("- Néant.")
            for c in checks:
                lignes.append(f"- **{c.titre}** : {c.message}" + (f" _({c.reference})_" if c.reference else ""))
            lignes.append("")

        bloc("Ce qui est présent / conforme", self.conforme, "✅")
        bloc("Ce qui manque", self.manquants, "❌")
        bloc("Incohérences détectées", self.incoherences, "⚠️")
        if self.incoherences_pieces:
            lignes.append("### ⚠️ Incohérences inter-pièces")
            for i in self.incoherences_pieces:
                lignes.append(f"- [{i.get('gravite', 'moyenne')}] {i.get('message', '')}")
            lignes.append("")
        if self.anomalies_scans:
            lignes.append("### 🔍 Anomalies visuelles / lisibilité des scans")
            for a in self.anomalies_scans:
                lignes.append(f"- **{a.get('nom_fichier', '')}** (lisibilité {float(a.get('score_lisibilite', 0)) * 100:.0f} %) : " + "; ".join(a.get("anomalies", []) or ["aucune"]))
            lignes.append("")
        bloc("Informations", self.infos, "ℹ️")

        lignes.append("### 🧭 Recommandations d'action")
        if self.recommandations:
            for i, r in enumerate(self.recommandations, 1):
                lignes.append(f"{i}. {r}")
        else:
            lignes.append("1. Aucune action particulière identifiée : dossier conforme aux contrôles automatisés.")
        return "\n".join(lignes)


def build_sources(rag_hits: list[dict[str, Any]]) -> list[SourceReglementaire]:
    sources: list[SourceReglementaire] = []
    for hit in rag_hits:
        sources.append(
            SourceReglementaire(
                texte_reference=str(hit.get("texte_reference", "")),
                article_ou_section=str(hit.get("article_ou_section", "")),
                titre=str(hit.get("titre", "")),
                extrait=str(hit.get("contenu", ""))[:400],
                score=float(hit.get("score", 0.0)),
            )
        )
    return sources


def run_audit(
    transfer: TransferInput,
    scans: list[ScanAnalysis],
    rag_hits: list[dict[str, Any]],
) -> AuditReport:
    motif = get_motif(transfer.motif)
    types_scans = {s.type_document for s in scans if s.type_document != "inconnu"}
    mentions_par_scan: dict[str, set[str]] = {}
    scans_montants: dict[str, float] = {}
    for s in scans:
        if s.type_document == "inconnu":
            continue
        mentions_par_scan.setdefault(s.type_document, set()).update(s.mentions_obligatoires_detectees)
        if s.montant is not None:
            existing = scans_montants.get(s.type_document)
            if existing is None or abs(s.montant) < abs(existing):
                scans_montants[s.type_document] = s.montant

    checks: list[CheckResult] = []
    checks.append(rules_catalog.check_domiciliation(transfer, types_scans))
    checks.append(rules_catalog.check_acompte(transfer, types_scans, mentions_par_scan))
    checks.append(rules_catalog.check_allocations_voyageurs(transfer))
    checks.append(rules_catalog.check_zone_uemoa(transfer))
    checks.append(rules_catalog.check_apurement(transfer))
    checks.extend(rules_catalog.check_pieces(transfer, types_scans, mentions_par_scan))

    conforme = [c for c in checks if c.statut == Statut.CONFORME]
    manquants = [c for c in checks if c.statut == Statut.MANQUANT]
    incoherences = [c for c in checks if c.statut == Statut.INCOHERENT]
    infos = [c for c in checks if c.statut == Statut.INFO]

    incoherences_pieces = [i.model_dump() for i in validate_transfer(
        transfer, scans, settings.tolerance_change_pct, settings.tolerance_arithmetique_pct
    )]

    anomalies_scans = [
        {
            "nom_fichier": s.nom_fichier,
            "score_lisibilite": s.score_lisibilite,
            "anomalies": s.anomalies_visuelles,
        }
        for s in scans
        if s.anomalies_visuelles or s.score_lisibilite < 0.5
    ]

    recommandations: list[str] = []
    for c in manquants:
        recommandations.append(f"Obtenir / fournir : {c.titre.replace('Pièce attendue — ', '')}.")
    for c in incoherences:
        recommandations.append(f"Corriger : {c.message}")
    for i in incoherences_pieces:
        if i.get("gravite") == "elevee":
            recommandations.append(f"Régler l'incohérence : {i.get('message', '')}")
    for a in anomalies_scans:
        if float(a["score_lisibilite"]) < 0.5:
            recommandations.append(
                f"Re-scanner « {a['nom_fichier']} » en meilleure qualité (lisibilité {float(a['score_lisibilite']) * 100:.0f} %) : les contrôles pourraient ne pas détecter toutes les mentions."
            )
    recommandations.append(
        f"Conserver les justificatifs d'exécution pour l'apurement du dossier (délai de {motif.delai_apurement_jours or settings.delai_apurement_jours} jours)."
    )
    seen: set[str] = set()
    recommandations = [r for r in recommandations if not (r in seen or seen.add(r))]

    applicable = [c for c in checks if c.statut != Statut.NON_APPLICABLE]
    if not applicable:
        score = 0.0
    else:
        penalite = len(manquants) * 0.15 + len(incoherences) * 0.2 + len(incoherences_pieces) * 0.1
        score = round(max(0.0, min(1.0, len(conforme) / len(applicable) - penalite)), 2)
        if penalite == 0 and len(conforme) == len(applicable):
            score = 1.0

    return AuditReport(
        motif=motif.code,
        motif_libelle=motif.libelle,
        sens=transfer.sens,
        montant_fcfa=transfer.montant_fcfa_estime(rules_catalog.TAUX_DEMO),
        reglementation=build_sources(rag_hits) or [
            SourceReglementaire(texte_reference=motif.reference, article_ou_section="", titre=motif.libelle, extrait=motif.description)
        ],
        conforme=conforme,
        manquants=manquants,
        incoherences=incoherences,
        infos=infos,
        incoherences_pieces=incoherences_pieces,
        anomalies_scans=anomalies_scans,
        recommandations=recommandations,
        score_conformite=score,
    )
