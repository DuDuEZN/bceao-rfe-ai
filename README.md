# bceao-rfe-chatbot

**Chatbot réglementaire et d'audit de dossiers** dédié à la réglementation des Relations Financières Extérieures (RFE) de la **BCEAO / UEMOA** :

- **Règlement n° 06/2024/CM/UEMOA**
- **Instructions n° 01/07/2025/RFE à 15/07/2025/RFE** (entrée en vigueur : 1er août 2025)

Déploiement **100 % local / on-premise** : PostgreSQL 16 + pgvector, backend FastAPI, frontend React + TypeScript, LLM/Vision branchables sur un endpoint **local (Ollama, vLLM, LM Studio)** ou distant **sans modifier le code métier**.

> 📄 Le dossier `docs/corpus_rfe_2025/` contient les **PDF officiels fournis** (Règlement n° 06/2024/CM/UEMOA + Annexes PJ18 et Instructions n° 01, 02, 03, 04, 06, 09, 10, 13 du 07/07/2025/RFE) ainsi que leur **transcription OCR** (`ocr/*.ocr.md`), prête à être indexée dans la base. Les seuils du moteur sont **paramétrables** dans `.env`.

---

## Architecture

```
bceao-rfe-chatbot/
├── docker-compose.yml               # PostgreSQL 16 (pgvector) + Backend + Frontend + (profil) Ollama
├── .env.example                     # DB, endpoints LLM/Vision locaux ou distants, seuils
├── docs/corpus_rfe_2025/            # PDF officiels + transcription OCR (Règlement + Instructions)
├── backend/
│   ├── pyproject.toml
│   ├── Dockerfile
│   ├── app/
│   │   ├── main.py                  # FastAPI + CORS + endpoints
│   │   ├── config.py                # Variables d'environnement (pydantic-settings)
│   │   ├── schemas.py               # TransferInput / ScanAnalysis / AuditReport
│   │   ├── llm_client.py            # Client OpenAI-compatible (repli déterministe si indisponible)
│   │   ├── db/{session,models}.py   # PostgreSQL (psycopg3), corpus pgvector + tsvector
│   │   ├── ingestion/
│   │   │   ├── chunker_rfe.py       # Découpage par article/instruction/annexe + tags
│   │   │   ├── indexer.py           # Embeddings pgvector + plein texte français + fusion RRF
│   │   │   └── vision_extractor.py  # OCR/Vision -> JSON structuré + score de lisibilité
│   │   ├── engine/
│   │   │   ├── rules_catalog.py     # Seuils, plafonds, matrice de pièces par motif
│   │   │   ├── cross_validator.py   # Cohérences montants/devises/dates/arithmétique/motif
│   │   │   └── auditor.py           # Assemblage contrôles + RAG + rapport d'audit
│   │   ├── advisor/chat_orchestrator.py  # Routage Q&A / simulation / audit
│   │   └── api/
│   │       ├── routes_chat.py       # POST /api/chat/message (multipart)
│   │       ├── routes_sessions.py   # Historique conversations / audits / scans
│   │       └── routes_corpus.py     # Indexation PDF, seed, recherche, stats
│   ├── scripts/
│   │   ├── ingest_rfe_pdfs.py       # Ingestion des PDF officiels
│   │   ├── ocr_pdfs.py              # OCR local des PDF scannés (pypdfium2 + RapidOCR)
│   │   └── seed_demo.py             # Seed corpus + dossier d'exemple
│   └── tests/                       # pytest : règles, cohérence, chunker, API
└── frontend/
    ├── Dockerfile / nginx.conf
    └── src/
        ├── App.tsx
        └── components/
            ├── ChatSidebar.tsx      # Conversations + tiroir « Caractéristiques du transfert »
            ├── ChatThread.tsx       # Fil, badges de scans, indicateur de traitement
            ├── MessageComposer.tsx  # Saisie + pièces scannées + paramètres rapides
            └── AuditReportView.tsx  # Rapport structuré (réglementation/manquants/incohérences)
```

---

## Démarrage rapide (Docker)

```bash
cp .env.example .env
# Ajuster LLM_API_BASE / VISION_API_BASE (local ou distant) dans .env

docker compose up -d --build
# Indexation du corpus officiel (OCR) + dossier d'exemple :
docker compose exec backend python scripts/seed_demo.py --avec-exemple
```

- Interface : http://localhost:8080
- API Swagger : http://localhost:8000/docs

### LLM / Vision local (optionnel)

```bash
docker compose --profile ollama up -d
docker compose exec ollama ollama pull llama3.1:8b
docker compose exec ollama ollama pull llava:13b        # vision/OCR
docker compose exec ollama ollama pull nomic-embed-text # embeddings
```

`.env` (Ollama via compose) :

```
LLM_API_BASE=http://ollama:11434/v1
VISION_API_BASE=http://ollama:11434/v1
EMBEDDING_API_BASE=http://ollama:11434/v1
```

Toute API compatible **OpenAI** fonctionne sans modifier le code : Ollama, vLLM, LM Studio, Mistral, OpenAI…

> Sans LLM/Vision joignable, l'application reste **entièrement fonctionnelle** : réponses déterministes (règles + corpus RAG) et analyse dégradée des scans.

---

## Démarrage sans Docker (dev)

```bash
# 1. PostgreSQL 16 + pgvector
createdb rfe && psql -d rfe -c "CREATE EXTENSION IF NOT EXISTS vector;"

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp ../.env.example ../.env   # DATABASE_URL=postgresql+psycopg://...@localhost:5432/rfe
python scripts/seed_demo.py --avec-exemple
uvicorn app.main:app --reload --port 8000

# 3. Frontend
cd ../frontend
npm install
npm run dev   # http://localhost:5173 (proxy /api -> :8000)
```

### Tests

```bash
cd backend && pytest          # 41 tests : règles, cohérence, chunker, routes API (sans DB ni réseau)
```

### OCR des PDF scannés (corpus officiel)

Les textes officiels fournis sont des **scans** : la transcription OCR est déjà incluse dans `docs/corpus_rfe_2025/ocr/`. Pour la régénérer :

```bash
cd backend
pip install -e ".[ocr]"
python scripts/ocr_pdfs.py --pdfs ../docs/corpus_rfe_2025/pdf_officiels --out ../docs/corpus_rfe_2025/ocr
```

### Ingestion des PDF officiels

```bash
python scripts/ingest_rfe_pdfs.py --pdfs /chemin/vers/pdfs --remplacer
# ou via l'API : POST /api/corpus/ingest-pdf (multipart, fichiers PDF)
```

---

## API principale

### `POST /api/chat/message` (multipart/form-data)

| Champ | Type | Description |
|---|---|---|
| `message` | str | Texte de l'utilisateur (question, description du transfert, demande d'audit) |
| `session_id` | int? | Reprise d'une conversation existante |
| `files` | File[] | Scans joints (PDF, PNG, JPEG, WebP — 10 max, 15 Mo/fichier) |
| `motif` | str | `import_biens`, `export_biens`, `import_services`, `frais_etudes`, `frais_medicaux`, `dons_legs`, `credits_financiers`, `investissements_directs`, `charges_personnelles`, `autre`… |
| `sens` | str? | `sortie` / `entree` |
| `montant`, `devise` | float, str | Montant du transfert et code devise |
| `contrevaleur_fcfa` | float? | Contrevaleur (sinon calculée au taux indicatif) |
| `pays_contrepartie`, `zone_uemoa` | str?, bool? | Localisation de la contrepartie |
| `type_reglement` | str? | `transfert_bancaire`, `especes`, `cheque`, `carte_bancaire`, `autre` |
| `date_operation`, `observations` | date?, str? | Date et précisions (ex. « acompte de 40 % ») |

Comportement (routage automatique) :

1. **Question** → RAG sur le corpus RFE 2025 (pgvector + plein texte français) + réponse sourcée.
2. **Simulation de transfert** → si des données bloquantes manquent, **2 à 3 questions courtes** sont posées ; sinon règles/seuils applicables, **documents exigés avec mentions attendues** (numéro, dates, montants, devise, cachets/signatures, justification d'exécution, apurement).
3. **Audit de scans** (fichiers joints) → (a) extraction vision/OCR structurée JSON + score de lisibilité ; (b) **moteur de règles déterministe** (domiciliation > 20 M FCFA, acompte documenté sur les pièces, allocations voyageurs 3,5 M FCFA, zone UEMOA, pièces attendues par motif, cohérences arithmétiques/temporelles) ; (c) interrogation du corpus ; (d) **rapport structuré** : réglementation / présent-conforme / manquants / incohérences / recommandations.

Autres routes : `GET /api/sessions`, `GET /api/sessions/{id}`, `GET /api/sessions/{id}/audits`, `GET /api/sessions/{id}/scans`, `GET /api/corpus/stats`, `GET /api/corpus/search?q=`, `GET /api/referentiel/motifs`, `GET /api/health`.

---

## Base de données (PostgreSQL 16 + pgvector)

| Table | Rôle |
|---|---|
| `corpus_rfe` | Corpus découpé par article/instruction/annexe : `texte_reference`, `titre`, `article_ou_section`, `tags[]`, `contenu`, `embedding` (pgvector), `search_vector` (tsvector + GIN, trigger français) |
| `chat_sessions` / `chat_messages` | Conversations et messages (payload structuré en JSONB) |
| `scan_pieces` | Scans : `nom_fichier`, `type_document`, `score_lisibilite`, `donnees_extraites` JSONB, `anomalies_visuelles` JSONB |
| `transfer_specs` | Caractéristiques du transfert : `motif`, `sens`, `montant`, `devise`, `contrevaleur_fcfa`, `pays_contrepartie`, `zone_uemoa`, `type_reglement`, `date_operation` |
| `audit_reports` | Rapports d'audit (score + JSONB complet) |

> Modifier `EMBED_DIM` implique de re-créer la table `corpus_rfe` et de ré-indexer le corpus.

## Seuils par défaut (paramétrables dans `.env`, issus des textes officiels)

| Règle | Valeur | Référence |
|---|---|---|
| Domiciliation bancaire des importations de biens/services | > 20 000 000 FCFA | Instruction n° 02/07/2025/RFE, art. 3 |
| Domiciliation des IDE et investissements de portefeuille | > 20 000 000 FCFA | Instruction n° 10/07/2025/RFE, art. 2 |
| Allocations en devises aux voyageurs (exportation de billets) | ≤ 3 500 000 FCFA | Instruction n° 06/07/2025/RFE, art. 2 |
| Exportation de billets par les non-résidents | ≤ 500 000 FCFA | Instruction n° 06/07/2025/RFE, art. 7 |
| Délai d'exécution des opérations domiciliées | 5 jours ouvrés | Instruction n° 13/07/2025/RFE, art. 6 |
| Acompte | documenté sur facture/contrat (pas de plafond en %) | Instruction n° 04/07/2025/RFE, art. 7 & Instruction n° 13, Annexe 1 |
| Apurement des dossiers d'exportation | sur titres douaniers | Instruction n° 03/07/2025/RFE, art. 8 |
| Rapatriement intégral des recettes d'exportation | obligatoire | Règlement n° 06/2024/CM/UEMOA, art. 11 |
