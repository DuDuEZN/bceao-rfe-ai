# Corpus RFE 2025 — textes officiels

- `pdf_officiels/` — **PDF officiels** fournis (scans) :
  - `Reglement-relatif-aux-RFE.pdf` — **Règlement n° 06/2024/CM/UEMOA** du 20/12/2024 relatif aux RFE ;
  - `PJ18_Annexes au Reglèment 06 DU 20-12-2024 relatif aux RFE DEFINITIF.pdf` — Annexes I à IX (formulaires, listes) ;
  - **Instructions n° 01, 02, 03, 04, 06, 09, 10 et 13/07/2025/RFE**.
- `ocr/` — transcription OCR (RapidOCR, via `backend/scripts/ocr_pdfs.py`) des pages scannées,
  structurée en markdown (`## TITRE`, `### Article`), prête pour l'indexation (pgvector + tsvector).

**Qualité OCR** : transcription automatique de bonne qualité mais non certifiée — quelques mots
peuvent être altérés. En production, réindexer à partir des PDF officiels avec un endpoint
vision/OCR de meilleure qualité (`POST /api/corpus/ingest-pdf` + `VISION_*` configuré).

Réindexer le corpus :

```bash
cd backend
python scripts/ingest_rfe_pdfs.py --pdfs ../docs/corpus_rfe_2025 --remplacer
# ou, si un endpoint LLM est configuré :
curl -F "files=@../docs/corpus_rfe_2025/pdf_officiels/Reglement-relatif-aux-RFE.pdf" \
     http://localhost:8000/api/corpus/ingest-pdf
```

> Instructions non fournies (05, 07, 08, 11, 12, 14, 15/07/2025/RFE) : les références du moteur
> citent le Règlement et l'Instruction n° 13/07/2025/RFE (Annexes) lorsque le texte n'est pas
> disponible. Ajouter les PDF manquants dans `pdf_officiels/` puis relancer l'OCR/l'indexation.
