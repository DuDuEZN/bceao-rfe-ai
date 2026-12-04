"""Contrôles de cohérence inter-pièces : montants, devises, dates, arithmétique, motif."""
from __future__ import annotations

from datetime import date, timedelta

from app.engine.rules_catalog import TAUX_DEMO, get_motif
from app.schemas import Incoherence, ScanAnalysis, TransferInput


def convert_to_fcfa(montant: float, devise: str) -> float | None:
    rate = TAUX_DEMO.get((devise or "").upper())
    return float(montant) * rate if rate else None


def _parse_date(value: object) -> date | None:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
            try:
                from datetime import datetime

                return datetime.strptime(value.strip(), fmt).date()
            except ValueError:
                continue
    return None


def validate_transfer(
    transfer: TransferInput,
    scans: list[ScanAnalysis],
    tolerance_change_pct: float = 2.0,
    tolerance_arithmetique_pct: float = 1.0,
) -> list[Incoherence]:
    incoherences: list[Incoherence] = []

    # --- Montant / devise / contrevaleur ---
    if transfer.montant is None or transfer.montant <= 0:
        incoherences.append(
            Incoherence(
                code="montant_absent",
                gravite="moyenne",
                message="Montant du transfert non renseigné : les contrôles de seuil ne peuvent pas être appliqués.",
            )
        )
    elif transfer.devise not in TAUX_DEMO:
        incoherences.append(
            Incoherence(
                code="devise_inconnue",
                gravite="moyenne",
                message=f"Devise « {transfer.devise} » non référencée dans la table de conversion : vérifier la devise du règlement.",
            )
        )

    if transfer.montant and transfer.contrevaleur_fcfa and transfer.devise in TAUX_DEMO:
        attendu = float(transfer.montant) * TAUX_DEMO[transfer.devise]
        ecart_pct = abs(float(transfer.contrevaleur_fcfa) - attendu) / attendu * 100.0
        if ecart_pct > tolerance_change_pct:
            incoherences.append(
                Incoherence(
                    code="contrevaleur_incoherente",
                    gravite="elevee",
                    message=(
                        f"Contrevaleur déclarée ({transfer.contrevaleur_fcfa:,.0f} FCFA) incompatible avec le montant "
                        f"({transfer.montant:,.0f} {transfer.devise} ≈ {attendu:,.0f} FCFA) : écart de {ecart_pct:.1f} %."
                    ),
                )
            )

    # --- Cohérence arithmétique intra-pièce (somme des lignes vs total) ---
    for scan in scans:
        if scan.montant is not None and scan.montant_lignes:
            somme = sum(scan.montant_lignes)
            ecart_pct = abs(somme - scan.montant) / scan.montant * 100.0 if scan.montant else 0.0
            if ecart_pct > tolerance_arithmetique_pct:
                incoherences.append(
                    Incoherence(
                        code=f"arithmetique_{scan.type_document}",
                        gravite="elevee",
                        message=(
                            f"Pièce « {scan.nom_fichier} » : la somme des lignes ({somme:,.0f}) ne correspond pas "
                            f"au total affiché ({scan.montant:,.0f} {scan.devise or ''}) — écart {ecart_pct:.1f} %."
                        ),
                        pieces=[scan.nom_fichier],
                    )
                )

    # --- Cohérence date : pièce postérieure à l'opération / pièce trop ancienne ---
    date_op = transfer.date_operation
    for scan in scans:
        d = _parse_date(scan.date_document)
        if d and date_op and d > date_op:
            incoherences.append(
                Incoherence(
                    code="date_posterieure",
                    gravite="elevee",
                    message=(
                        f"Pièce « {scan.nom_fichier} » datée du {d.isoformat()}, postérieure à la date "
                        f"d'opération déclarée ({date_op.isoformat()})."
                    ),
                    pieces=[scan.nom_fichier],
                )
            )
        elif d and date_op and d < date_op - timedelta(days=365):
            incoherences.append(
                Incoherence(
                    code="date_ancienne",
                    gravite="faible",
                    message=f"Pièce « {scan.nom_fichier} » datée du {d.isoformat()} : plus d'un an avant l'opération, vérifier sa validité.",
                    pieces=[scan.nom_fichier],
                )
            )

    # --- Cohérence motif déclaré vs pièces fournies ---
    motif = get_motif(transfer.motif)
    aliases_obligatoires = {a for p in motif.pieces if p.obligatoire for a in p.aliases_type_scan}
    types_scans = {s.type_document for s in scans if s.type_document != "inconnu"}
    if scans and not (types_scans & aliases_obligatoires):
        attendus = ", ".join(p.nom for p in motif.pieces if p.obligatoire)
        incoherences.append(
            Incoherence(
                code="motif_pieces_non_concordantes",
                gravite="moyenne",
                message=(
                    f"Pièces fournies ({', '.join(s.type_document for s in scans) or 'type inconnu'}) non concordantes "
                    f"avec le motif « {motif.libelle} » : attendu {attendus}."
                ),
                pieces=[s.nom_fichier for s in scans],
            )
        )

    # --- Devise des pièces vs devise du transfert ---
    if transfer.montant:
        for scan in scans:
            if scan.montant is not None and scan.devise and scan.devise != transfer.devise:
                fcfa_piece = convert_to_fcfa(scan.montant, scan.devise)
                fcfa_transfert = convert_to_fcfa(transfer.montant, transfer.devise)
                if fcfa_piece and fcfa_transfert and abs(fcfa_piece - fcfa_transfert) / fcfa_transfert > 0.10:
                    incoherences.append(
                        Incoherence(
                            code="devise_montant_piece",
                            gravite="moyenne",
                            message=(
                                f"Pièce « {scan.nom_fichier} » en {scan.devise} ({scan.montant:,.0f}) incompatible "
                                f"avec le transfert en {transfer.devise} ({transfer.montant:,.0f}) : écart > 10 %."
                            ),
                            pieces=[scan.nom_fichier],
                        )
                    )

    return incoherences
