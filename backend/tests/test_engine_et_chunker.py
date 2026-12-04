"""Tests du chunker RFE et de l'orchestrateur (audit sans LLM)."""
from __future__ import annotations

from app.advisor import chat_orchestrator
from app.engine.auditor import run_audit
from app.ingestion.chunker_rfe import detect_tags, split_markdown
from app.schemas import TransferInput

CORPUS_EXEMPLE = """# Instruction n° 03/07/2025/RFE — Importations de biens

Texte introductif de l'instruction sur les importations.

## Article 3 — Domiciliation des importations

Toute importation de biens dont la contrevaleur atteint 20 000 000 FCFA doit être
domiciliée auprès d'une banque intermédiaire agréée avant tout règlement.

## Article 5 — Acomptes

L'acompte versé avant l'arrivée des marchandises ne peut excéder 30 % du montant
domicilié.
"""


def test_split_markdown_par_article():
    chunks = split_markdown(CORPUS_EXEMPLE, texte_reference="instruction_03", source_fichier="instruction_03.md")
    titres = [c.article_ou_section for c in chunks]
    assert any("Article 3" in t for t in titres)
    assert any("Article 5" in t for t in titres)
    assert all(c.texte_reference == "instruction_03" for c in chunks)


def test_tags_detectes():
    tags = detect_tags("Domiciliation obligatoire au-delà de 20 000 000 FCFA, acompte limité.")
    assert "domiciliation" in tags
    assert "seuil" in tags
    assert "acompte" in tags


def test_audit_complet_rapport_conforme_vs_manquant(transfer_complet, facture_scan):
    rapport = run_audit(transfer_complet, scans=[facture_scan], rag_hits=[])
    assert rapport.motif == "import_biens"
    codes_manquants = {c.code for c in rapport.manquants}
    assert "piece_attestation_domiciliation" in codes_manquants
    assert "piece_facture" not in codes_manquants
    assert any("acompte" in c.message.lower() for c in rapport.incoherences)
    assert rapport.recommandations
    assert 0.0 <= rapport.score_conformite <= 1.0
    markdown = rapport.to_markdown()
    assert "Rapport d'audit" in markdown
    assert "Recommandations" in markdown


def test_audit_corpus_officiel_references(transfer_complet, facture_scan):
    rapport = run_audit(transfer_complet, scans=[facture_scan], rag_hits=[])
    references = [c.reference for c in rapport.conforme + rapport.manquants + rapport.incoherences + rapport.infos]
    assert any("02/07/2025/RFE" in r for r in references if r)


def test_orchestrateur_audit_sans_llm(fake_db, transfer_complet, facture_scan, monkeypatch):
    monkeypatch.setattr(chat_orchestrator, "chat_complete", lambda *a, **kw: None)
    reponse = chat_orchestrator.router(fake_db, "Vérifiez ce dossier svp", [facture_scan], transfer_complet)
    assert reponse["type"] == "rapport_audit"
    assert reponse["audit"]["motif"] == "import_biens"
    assert reponse["contenu_markdown"]


def test_orchestrateur_questions_clarification(fake_db, monkeypatch):
    monkeypatch.setattr(chat_orchestrator, "chat_complete", lambda *a, **kw: None)
    transfer = TransferInput()  # aucune donnée
    reponse = chat_orchestrator.router(fake_db, "Je veux payer un fournisseur étranger", [], transfer)
    assert reponse["type"] == "questions_clarification"
    assert 1 <= len(reponse["questions"]) <= 3
