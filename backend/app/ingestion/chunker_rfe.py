"""Découpage du corpus RFE par article / instruction / annexe + tags thématiques."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

TAGS_MOTS_CLES: dict[str, tuple[str, ...]] = {
    "domiciliation": ("domiciliation", "domicilié", "banque intermédiaire"),
    "importation": ("importation", "importations", "acheter à l'étranger"),
    "exportation": ("exportation", "exportations", "recettes d'exportation"),
    "services": ("service", "services", "prestation", "consulting"),
    "seuil": ("seuil", "au-delà de", "plafond", "montant maximal"),
    "acompte": ("acompte", "avance"),
    "especes": ("espèces", "billets", "numéraire"),
    "apurement": ("apurement", "apuré", "apurée"),
    "voyages": ("voyage", "allocations", "per diem"),
    "scolarite": ("scolarité", "études", "étudiant"),
    "medical": ("médical", "hospitalisation", "soins"),
    "dons": ("don", "dons", "legs", "libéralité"),
    "credits": ("crédit", "emprunt", "prêt"),
    "investissement": ("investissement", "IDE", "participation"),
    "comptes_etranger": ("compte à l'étranger", "compte hors zone"),
    "sanctions": ("sanction", "amende", "infraction"),
    "documents": ("pièce", "justificatif", "document"),
    "change": ("change", "devise", "contre-valeur", "contrevaleur"),
    "obligation_declaration": ("déclaration", "déclarer", "formulaire"),
}

HEADING_RE = re.compile(r"^(#{1,3})\s+(Article\s+\d+[^\n]*|Annexe\s+[^\n]*|Section\s+[^\n]*|[^\n]+)$", re.MULTILINE)


@dataclass
class ChunkRFE:
    texte_reference: str
    titre: str
    article_ou_section: str
    tags: list[str] = field(default_factory=list)
    contenu: str = ""
    source_fichier: str = ""


def detect_tags(texte: str) -> list[str]:
    bas = texte.lower()
    return [tag for tag, mots in TAGS_MOTS_CLES.items() if any(m in bas for m in mots)]


def split_markdown(texte: str, texte_reference: str, source_fichier: str = "") -> list[ChunkRFE]:
    """Découpe un document markdown en chunks par en-tête (## Article ... / ### ...).

    Le titre global (premier `#`) identifie le texte de référence ; chaque
    en-tête de niveau 2/3 démarre un chunk (article, instruction, annexe).
    """
    lignes = texte.splitlines()
    titre_global = texte_reference
    for ligne in lignes:
        if ligne.startswith("# ") and not ligne.startswith("## "):
            titre_global = ligne[2:].strip()
            break

    sections: list[tuple[str, list[str]]] = [("Préambule", [])]
    for ligne in lignes:
        if ligne.startswith("## ") or ligne.startswith("### "):
            sections.append((ligne.lstrip("#").strip(), []))
        else:
            sections[-1][1].append(ligne)

    chunks: list[ChunkRFE] = []
    for titre_section, corps in sections:
        contenu = "\n".join(corps).strip()
        if len(contenu) < 40 and titre_section == "Préambule":
            continue
        if not contenu:
            continue
        chunks.append(
            ChunkRFE(
                texte_reference=texte_reference,
                titre=titre_global,
                article_ou_section=titre_section,
                tags=detect_tags(f"{titre_section} {contenu}"),
                contenu=f"{titre_section}\n\n{contenu}",
                source_fichier=source_fichier,
            )
        )
    return chunks


def split_texte_brut(texte: str, texte_reference: str, source_fichier: str = "", taille: int = 1800) -> list[ChunkRFE]:
    """Découpe un texte PDF brut en fenêtres de ~`taille` caractères sur frontières de paragraphes."""
    texte = re.sub(r"\n{3,}", "\n\n", texte).strip()
    if not texte:
        return []
    paragraphs = texte.split("\n\n")
    pages: list[str] = []
    courant: list[str] = []
    taille_courante = 0
    for p in paragraphs:
        if taille_courante + len(p) > taille and courant:
            pages.append("\n\n".join(courant))
            courant, taille_courante = [], 0
        courant.append(p)
        taille_courante += len(p)
    if courant:
        pages.append("\n\n".join(courant))

    return [
        ChunkRFE(
            texte_reference=texte_reference,
            titre=texte_reference,
            article_ou_section=f"Extrait {i + 1}",
            tags=detect_tags(page),
            contenu=page,
            source_fichier=source_fichier,
        )
        for i, page in enumerate(pages)
    ]
