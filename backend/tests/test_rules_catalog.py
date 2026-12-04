"""Tests du moteur de règles métier déterministes (seuils, plafonds, pièces)."""
from __future__ import annotations

from app.engine import rules_catalog as rc
from app.schemas import Statut, TransferInput


def test_domiciliation_manquante_au_dela_du_seuil():
    transfer = TransferInput(motif="import_biens", montant=25_000_000, devise="XOF")
    resultat = rc.check_domiciliation(transfer, types_scans=set())
    assert resultat.statut == Statut.MANQUANT
    assert "20 000 000" in resultat.message


def test_domiciliation_conforme_avec_dossier():
    transfer = TransferInput(motif="import_biens", montant=25_000_000, devise="XOF")
    resultat = rc.check_domiciliation(transfer, types_scans={"attestation_domiciliation"})
    assert resultat.statut == Statut.CONFORME


def test_domiciliation_non_requise_en_dessous_du_seuil():
    transfer = TransferInput(motif="import_biens", montant=10_000_000, devise="XOF")
    resultat = rc.check_domiciliation(transfer, types_scans=set())
    assert resultat.statut == Statut.CONFORME


def test_domiciliation_non_applicable_scolarite():
    transfer = TransferInput(motif="frais_etudes", montant=30_000_000, devise="XOF")
    resultat = rc.check_domiciliation(transfer, types_scans=set())
    assert resultat.statut == Statut.NON_APPLICABLE


def test_domiciliation_non_applicable_ide_en_dessous_du_seuil():
    transfer = TransferInput(motif="investissements_directs", montant=10_000_000, devise="XOF")
    assert rc.check_domiciliation(transfer, types_scans=set()).statut == Statut.CONFORME


def test_acompte_non_declare_non_applicable():
    resultat = rc.check_acompte(
        TransferInput(motif="import_biens", montant=5_000_000), types_scans=set(), mentions_par_scan={}
    )
    assert resultat.statut == Statut.NON_APPLICABLE


def test_acompte_declare_sans_facture_manquant():
    transfer = TransferInput(motif="import_biens", montant=5_000_000, observations="Acompte")
    resultat = rc.check_acompte(transfer, types_scans=set(), mentions_par_scan={})
    assert resultat.statut == Statut.MANQUANT


def test_acompte_declare_non_mentionne_sur_facture_incoherent():
    transfer = TransferInput(motif="import_biens", montant=5_000_000, observations="Acompte de 40 %")
    resultat = rc.check_acompte(
        transfer,
        types_scans={"facture"},
        mentions_par_scan={"facture": {"numero", "date", "montant", "devise", "vendeur"}},
    )
    assert resultat.statut == Statut.INCOHERENT


def test_acompte_declare_et_mentionne_conforme():
    transfer = TransferInput(motif="import_biens", montant=5_000_000, observations="Acompte")
    resultat = rc.check_acompte(
        transfer,
        types_scans={"facture"},
        mentions_par_scan={"facture": {"acompte"}},
    )
    assert resultat.statut == Statut.CONFORME


def test_allocation_voyageurs_au_dela_du_plafond():
    transfer = TransferInput(motif="voyages_affaires", montant=4_000_000, devise="XOF", type_reglement="especes")
    resultat = rc.check_allocations_voyageurs(transfer)
    assert resultat.statut == Statut.INCOHERENT
    assert "3 500 000" in resultat.message


def test_allocation_voyageurs_dans_le_plafond():
    transfer = TransferInput(motif="voyages_affaires", montant=2_000_000, devise="XOF")
    assert rc.check_allocations_voyageurs(transfer).statut == Statut.CONFORME


def test_allocation_voyageurs_non_applicable_autre_motif():
    assert rc.check_allocations_voyageurs(TransferInput(motif="import_biens")).statut == Statut.NON_APPLICABLE


def test_zone_uemoa_devise_xof_conforme():
    transfer = TransferInput(motif="autre", zone_uemoa=True, devise="XOF")
    assert rc.check_zone_uemoa(transfer).statut == Statut.CONFORME


def test_zone_non_renseignee():
    assert rc.check_zone_uemoa(TransferInput()).statut == Statut.INFO


def test_pieces_manquantes_import_biens():
    transfer = TransferInput(motif="import_biens", montant=5_000_000, devise="XOF")
    resultats = rc.check_pieces(transfer, types_scans=set(), mentions_par_scan={})
    manquants = {r.code for r in resultats if r.statut == Statut.MANQUANT}
    assert "piece_facture" in manquants
    assert "piece_attestation_domiciliation" in manquants


def test_pieces_fournies_avec_mentions_manquantes():
    transfer = TransferInput(motif="import_biens", montant=5_000_000, devise="XOF")
    resultats = rc.check_pieces(
        transfer,
        types_scans={"facture"},
        mentions_par_scan={"facture": {"numero", "date", "montant"}},  # devise/vendeur absents
    )
    facture = next(r for r in resultats if r.code == "piece_facture")
    assert facture.statut == Statut.INCOHERENT
    assert set(facture.details["mentions_manquantes"]) == {"devise", "vendeur"}


def test_pieces_document_transport_non_obligatoire():
    transfer = TransferInput(motif="import_biens", montant=5_000_000, devise="XOF")
    resultats = rc.check_pieces(transfer, types_scans=set(), mentions_par_scan={})
    transport = next(r for r in resultats if r.code == "piece_document_transport")
    assert transport.statut == Statut.INFO


def test_apurement_import_biens():
    resultat = rc.check_apurement(TransferInput(motif="import_biens"))
    assert resultat.statut == Statut.INFO
    assert resultat.details["delai_jours"] == 90


def test_references_officielles():
    assert "02/07/2025/RFE" in rc.MOTIFS["import_biens"].reference
    assert "03/07/2025/RFE" in rc.MOTIFS["export_biens"].reference
    assert "10/07/2025/RFE" in rc.MOTIFS["investissements_directs"].reference
    assert "06/07/2025/RFE" in rc.SEUILS["allocations_voyageurs"]["reference"]
    assert "13/07/2025/RFE" in rc.SEUILS["delai_execution"]["reference"]


def test_conversion_fcfa():
    assert rc.TAUX_DEMO["EUR"] > 650
    assert rc.TAUX_DEMO["XOF"] == 1.0
