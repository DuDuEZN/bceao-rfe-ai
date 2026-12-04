"""Tests des routes API avec DB factice et LLM désactivé."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.advisor import chat_orchestrator
from app.db.session import get_db
from app.main import app
from tests.conftest import FakeDB


def client_avec_db(fake_db: FakeDB) -> TestClient:
    app.dependency_overrides[get_db] = lambda: fake_db
    return TestClient(app)


def teardown_function() -> None:
    app.dependency_overrides.clear()


def test_health():
    client = client_avec_db(FakeDB())
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_referentiel_motifs():
    client = client_avec_db(FakeDB())
    r = client.get("/api/referentiel/motifs")
    assert r.status_code == 200
    codes = [m["code"] for m in r.json()["motifs"]]
    assert "import_biens" in codes
    assert "frais_medicaux" in codes


def test_chat_question_sans_llm(fake_db, monkeypatch):
    monkeypatch.setattr(chat_orchestrator, "chat_complete", lambda *a, **kw: None)
    client = client_avec_db(fake_db)
    r = client.post("/api/chat/message", data={"message": "Quel est le seuil de domiciliation ?"})
    assert r.status_code == 200
    body = r.json()
    assert body["type"] == "reponse"
    assert body["contenu_markdown"]
    assert body["session_id"]


def test_chat_audit_avec_scan(fake_db, facture_scan, monkeypatch):
    monkeypatch.setattr(chat_orchestrator, "chat_complete", lambda *a, **kw: None)
    monkeypatch.setattr(chat_orchestrator, "hybrid_search", lambda *a, **kw: [])
    monkeypatch.setattr("app.api.routes_chat.analyser_scan", lambda *a, **kw: facture_scan)
    client = client_avec_db(fake_db)
    r = client.post(
        "/api/chat/message",
        data={
            "message": "Vérifiez ce dossier",
            "motif": "import_biens",
            "sens": "sortie",
            "montant": "38000",
            "devise": "EUR",
            "contrevaleur_fcfa": "24926366",
            "type_reglement": "transfert_bancaire",
            "date_operation": "2025-08-12",
            "observations": "Acompte de 40 %",
        },
        files={"files": ("facture.pdf", b"%PDF-1.4 fake", "application/pdf")},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["type"] == "rapport_audit"
    assert body["audit"]["motif"] == "import_biens"
    assert body["scans"][0]["nom_fichier"] == "facture.pdf"


def test_historique_session(fake_db, monkeypatch):
    monkeypatch.setattr(chat_orchestrator, "chat_complete", lambda *a, **kw: None)
    client = client_avec_db(fake_db)
    r = client.post("/api/chat/message", data={"message": "Quels documents pour la scolarité ?"})
    session_id = r.json()["session_id"]
    detail = client.get(f"/api/sessions/{session_id}").json()
    assert len(detail["messages"]) == 2
    assert detail["messages"][0]["role"] == "user"
    audits = client.get(f"/api/sessions/{session_id}/audits").json()
    assert audits["audits"] == []


def test_session_inconnue_404(fake_db):
    client = client_avec_db(fake_db)
    assert client.get("/api/sessions/9999").status_code == 404


def test_message_vide_422(fake_db):
    client = client_avec_db(FakeDB())
    r = client.post("/api/chat/message", data={"message": "  "})
    assert r.status_code == 422
