#!/usr/bin/env python3
"""OCR de PDF scannés (corpus RFE officiel) -> markdown structuré.

Rendu des pages via pypdfium2, binarisation, OCR RapidOCR (local, sans GPU),
puis restructuration en markdown (TITRE -> ##, Article -> ###).

Usage (depuis backend/) :
    python scripts/ocr_pdfs.py --pdfs ../docs/corpus_rfe_2025/pdf_officiels --out ../docs/corpus_rfe_2025
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RE_TITRE = re.compile(r"^\s*(TITRE|ANNEXE)\b", re.IGNORECASE)
RE_ARTICLE = re.compile(r"^\s*(Article\s+(?:premier|\d+[^\s:]*))\s*:", re.IGNORECASE)


def lignes_ocr(resultats: list) -> list[str]:
    """Réordonne les boîtes OCR en lignes de texte (tri par y puis x)."""
    boites = []
    for box, texte, _score in resultats:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        boites.append((min(ys), min(xs), max(ys), texte))
    boites.sort(key=lambda b: (b[0], b[1]))
    lignes: list[str] = []
    ligne_courante: list[tuple[float, str]] = []
    y_ref = -100.0
    for y0, x0, y1, texte in boites:
        if abs(y0 - y_ref) > max(14.0, (y1 - y0) * 0.7):
            if ligne_courante:
                lignes.append(" ".join(t for _, t in sorted(ligne_courante)))
                ligne_courante = []
            y_ref = y0
        ligne_courante.append((x0, texte))
    if ligne_courante:
        lignes.append(" ".join(t for _, t in sorted(ligne_courante)))
    return lignes


def seuil_otsu(image_gris) -> float:
    """Seuil d'Otsu (numpy) pour une binarisation adaptative de chaque page."""
    import numpy as np

    donnees = np.asarray(image_gris, dtype=np.float64).ravel()
    hist, _ = np.histogram(donnees, bins=256, range=(0, 256))
    total = hist.sum()
    somme_totale = np.dot(np.arange(256), hist)
    somme_b, poids_b = 0.0, 0.0
    meilleur, seuil = 0.0, 160.0
    for t in range(256):
        poids_b += hist[t]
        if poids_b == 0:
            continue
        poids_f = total - poids_b
        if poids_f == 0:
            break
        somme_b += t * hist[t]
        moyenne_b = somme_b / poids_b
        moyenne_f = (somme_totale - somme_b) / poids_f
        variance = poids_b * poids_f * (moyenne_b - moyenne_f) ** 2
        if variance > meilleur:
            meilleur, seuil = variance, float(t)
    return seuil


def ocr_pdf(chemin: Path, scale: float = 2.5) -> str:
    import numpy as np
    import pypdfium2 as pdfium
    from PIL import Image
    from rapidocr_onnxruntime import RapidOCR

    engine = RapidOCR()
    pdf = pdfium.PdfDocument(str(chemin))
    pages_md: list[str] = []
    for i in range(len(pdf)):
        image = pdf[i].render(scale=scale).to_pil().convert("L")
        t = seuil_otsu(image)
        seuil = (np.array(image) > t).astype(np.uint8) * 255
        resultat, _ = engine(Image.fromarray(seuil).convert("RGB"))
        if not resultat:
            pages_md.append(f"<!-- page {i + 1} : OCR vide -->")
            continue
        lignes = lignes_ocr(resultat)
        blocs: list[str] = []
        sous_titre: list[str] = []
        for ligne in lignes:
            if RE_TITRE.match(ligne):
                blocs.append(f"\n## {ligne.strip()}\n")
            elif RE_ARTICLE.match(ligne):
                blocs.append(f"\n### {ligne.strip()}\n")
            else:
                sous_titre.append(ligne)
                blocs.append(ligne)
        pages_md.append(f"\n<!-- page {i + 1} -->\n" + "\n".join(blocs))
        print(f"  page {i + 1}/{len(pdf)} ok (otsu={t:.0f}, {len(lignes)} lignes)", flush=True)
    return "\n\n".join(pages_md)


def main() -> None:
    parser = argparse.ArgumentParser(description="OCR des PDF scannés du corpus RFE")
    parser.add_argument("--pdfs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scale", type=float, default=2.5)
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    for pdf in sorted(args.pdfs.glob("*.pdf")):
        print(f"[OCR] {pdf.name}", flush=True)
        texte = ocr_pdf(pdf, args.scale)
        destination = args.out / f"{pdf.stem}.ocr.md"
        destination.write_text(f"# {pdf.stem}\n\n{texte}\n", encoding="utf-8")
        print(f"  -> {destination.name}", flush=True)


if __name__ == "__main__":
    main()
