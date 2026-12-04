"""Tests du contrôle de cohérence inter-pièces (montants, devises, dates, arithmétique)."""
from __future__ import annotations

from app.engine.cross_validator import convert_to_fcfa, validate_transfer
from app.schemas import ScanAnalysis, TransferInput


def test_contrevaleur_incoherente():
    transfer = TransferInput(montant=38_000.0, devise="EUR", contrevaleur_fcfa=10_000_000.0)
    incoherences = validate_transfer(transfer, scans=[])
    codes = {i.code for i in incoherences}
    assert "contrevaleur_incoherente" in codes


def test_contrevaleur_coherente():
    transfer = TransferInput(montant=38_000.0, devise="EUR", contrevaleur_fcfa=24_926_366.0)
    assert not [i for i in validate_transfer(transfer, scans=[]) if i.code == "contrevaleur_incoherente"]


def test_incoherence_arithmetique_facture(facture_scan):
    facture_scan.montant_lignes = [20_000.0, 5_000.0]  # somme 25 000 != 38 000
    transfer = TransferInput(montant=38_000.0, devise="EUR")
    incoherences = validate_transfer(transfer, scans=[facture_scan])
    assert any(i.code == "arithmetique_facture" for i in incoherences)


def test_piece_posterieure_a_loperation(facture_scan):
    transfer = TransferInput(montant=38_000.0, devise="EUR", date_operation="2025-06-01")
    incoherences = validate_transfer(transfer, scans=[facture_scan])
    assert any(i.code == "date_posterieure" for i in incoherences)


def test_piece_trop_ancienne(facture_scan):
    transfer = TransferInput(montant=38_000.0, devise="EUR", date_operation="2027-08-12")
    incoherences = validate_transfer(transfer, scans=[facture_scan])
    assert any(i.code == "date_ancienne" for i in incoherences)


def test_motif_incompatible_avec_pieces():
    scan = ScanAnalysis(
        nom_fichier="attestation_sante.pdf",
        type_document="attestation_hospitalisation",
        montant=500_000.0,
        devise="XOF",
    )
    transfer = TransferInput(motif="import_biens", montant=5_000_000, devise="XOF")
    incoherences = validate_transfer(transfer, scans=[scan])
    assert any(i.code == "motif_pieces_non_concordantes" for i in incoherences)


def test_montant_absent_signale():
    incoherences = validate_transfer(TransferInput(motif="autre"), scans=[])
    assert any(i.code == "montant_absent" for i in incoherences)


def test_conversion():
    assert convert_to_fcfa(1000, "EUR") == 655_957.0
    assert convert_to_fcfa(1000, "DEVISE_INCONNUE") is None
