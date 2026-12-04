"""Catalogue de règles métier déterministes — réglementation RFE BCEAO/UEMOA 2025.

Règlement n° 06/2024/CM/UEMOA + Instructions n° 01/07/2025/RFE à 15/07/2025/RFE
(entrées en vigueur le 1er août 2025).

Les seuils sont paramétrables via l'environnement (voir .env.example) afin de rester
alignés sur le texte officiel. Chaque règle porte une référence textuelle utilisée
dans les rapports d'audit et les réponses du chatbot.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.config import settings
from app.schemas import CheckResult, Statut, TransferInput

# ---------------------------------------------------------------------------
# Taux de change indicatifs (démo) — parité fixe EUR/XOF + parités approximatives
# ---------------------------------------------------------------------------
TAUX_DEMO: dict[str, float] = {
    "XOF": 1.0,
    "XAF": 1.0,
    "EUR": 655.957,
    "USD": 610.0,
    "GBP": 775.0,
    "CHF": 685.0,
    "CNY": 84.0,
    "CAD": 445.0,
    "MAD": 61.0,
    "JPY": 4.0,
    "TRY": 18.0,
    "INR": 7.3,
}

# Codes pays UEMOA (démo)
PAYS_UEMOA = {"sn", "ci", "ml", "bf", "bj", "tg", "ne", "gw"}


# ---------------------------------------------------------------------------
# Pièces justificatives
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PieceExigee:
    code: str
    nom: str
    obligatoire: bool = True
    mentions_obligatoires: tuple[str, ...] = ()
    aliases_type_scan: tuple[str, ...] = ()
    description: str = ""


@dataclass(frozen=True)
class MotifDefinition:
    code: str
    libelle: str
    reference: str
    pieces: tuple[PieceExigee, ...]
    delai_apurement_jours: int
    plafond_acompte_pct: float | None = None
    domiciliation_obligatoire: bool = True
    description: str = ""


FACTURE = PieceExigee(
    code="facture",
    nom="Facture commerciale définitive",
    mentions_obligatoires=("numero", "date", "montant", "devise", "vendeur"),
    aliases_type_scan=("facture", "invoice"),
    description="Facture établie par le fournisseur étranger, mentionnant le cas échéant le montant de l'acompte versé (Instruction n° 13/07/2025/RFE, Annexe 1).",
)
FACTURE_PROFORMA = PieceExigee(
    code="facture_proforma",
    nom="Facture proforma",
    obligatoire=False,
    mentions_obligatoires=("numero", "date", "montant", "devise"),
    aliases_type_scan=("facture_proforma", "proforma"),
    description="Facture proforma conforme à la facture définitive attendue.",
)
CONTRAT = PieceExigee(
    code="contrat",
    nom="Contrat commercial ou convention",
    mentions_obligatoires=("date", "signature", "objet"),
    aliases_type_scan=("contrat", "convention"),
    description="Contrat commercial précisant l'objet, les montants et, le cas échéant, l'acompte ; copie certifiée conforme enregistrée pour les services (Instruction n° 13/07/2025/RFE, Annexe 1).",
)
ATTESTATION_IMPORTATION = PieceExigee(
    code="attestation_importation",
    nom="Attestation d'importation (douane)",
    obligatoire=False,
    mentions_obligatoires=("numero", "date", "valeur"),
    aliases_type_scan=("attestation_importation", "declaration_douaniere", "douane"),
    description="Attestation d'importation délivrée par l'Administration des Douanes du pays de destination finale, ou tout document en tenant lieu (Instruction n° 13/07/2025/RFE, Annexe 1).",
)
FORMULAIRE_CHANGE = PieceExigee(
    code="formulaire_change",
    nom="Formulaire de change",
    obligatoire=False,
    mentions_obligatoires=("signature", "montant"),
    aliases_type_scan=("formulaire_de_change", "formulaire_change"),
    description="Formulaire de change dûment signé par le client et l'intermédiaire agréé (Annexe VIII du Règlement n° 06/2024/CM/UEMOA).",
)
DOCUMENT_TRANSPORT = PieceExigee(
    code="document_transport",
    nom="Connaissement / LTA",
    obligatoire=False,
    mentions_obligatoires=("date", "reference_marchandise"),
    aliases_type_scan=("bon_livraison", "transport", "connaissement", "lta"),
    description="Connaissement maritime, LTA ou tout autre document attestant la livraison des marchandises, en l'absence de crédit documentaire (Instruction n° 13/07/2025/RFE, Annexe 1).",
)
DOMICILIATION = PieceExigee(
    code="attestation_domiciliation",
    nom="Dossier / récépissé de domiciliation",
    mentions_obligatoires=("numero_domiciliation", "montant", "banque", "date"),
    aliases_type_scan=("attestation_domiciliation", "domiciliation"),
    description="Domiciliation du transfert auprès d'un intermédiaire agréé, avec numéro d'ordre et répertoire (Règlement n° 06/2024/CM/UEMOA, art. 10 ; Instruction n° 02/07/2025/RFE).",
)
TITRE_DOUANIER_EXPORT = PieceExigee(
    code="titre_douanier_export",
    nom="Titre douanier d'exportation",
    obligatoire=False,
    mentions_obligatoires=("numero", "date", "valeur"),
    aliases_type_scan=("declaration_douaniere", "titre_douanier_export", "douane"),
    description="Titre douanier d'exportation servant à l'apurement du dossier domicilié (Instruction n° 03/07/2025/RFE, art. 8).",
)
ATTESTATION_SERVICE = PieceExigee(
    code="attestation_execution_services",
    nom="Attestation d'exécution des services",
    mentions_obligatoires=("date", "signature", "periode"),
    aliases_type_scan=("attestation_execution", "attestation"),
    description="Justificatif d'exécution des services (attestation du bénéficiaire, rapport, PV de réception).",
)
QUITTANCE = PieceExigee(
    code="quittance",
    nom="Quittance / appel de fonds",
    obligatoire=False,
    mentions_obligatoires=("montant", "date"),
    aliases_type_scan=("quittance", "appel_de_fonds", "avis_echeance"),
    description="Avis d'échéance, quittance ou appel de fonds justifiant le montant réclamé.",
)
FACTURE_ETABLISSEMENT = PieceExigee(
    code="facture_etablissement",
    nom="Facture ou attestation de l'établissement",
    mentions_obligatoires=("date", "montant", "beneficiaire"),
    aliases_type_scan=("facture", "attestation_scolarite", "attestation_hospitalisation"),
    description="Facture, certificat de scolarité ou attestation d'hospitalisation au nom du bénéficiaire.",
)
JUSTIFICATIF_ORIGINE_FONDS = PieceExigee(
    code="justificatif_origine_fonds",
    nom="Justificatif de l'origine des fonds",
    obligatoire=False,
    mentions_obligatoires=("origine",),
    aliases_type_scan=("justificatif_origine_fonds", "releve_bancaire", "avis_imposition"),
    description="Justification de l'origine des fonds (relevés, bulletins, acte de vente, donation).",
)
ACTE_NOTARIE = PieceExigee(
    code="acte_notarie",
    nom="Acte notarié / acte constitutif",
    mentions_obligatoires=("date", "signature", "montant"),
    aliases_type_scan=("acte_notarie", "acte"),
    description="Acte notarié, décision d'agrément ou convention signée fondant le transfert.",
)


# ---------------------------------------------------------------------------
# Motifs de transfert
# ---------------------------------------------------------------------------
MOTIFS: dict[str, MotifDefinition] = {
    "import_biens": MotifDefinition(
        code="import_biens",
        libelle="Importation de biens",
        reference="Instruction n° 02/07/2025/RFE ; Instruction n° 13/07/2025/RFE (Annexe 1)",
        pieces=(FACTURE, DOMICILIATION, ATTESTATION_IMPORTATION, DOCUMENT_TRANSPORT, FORMULAIRE_CHANGE),
        delai_apurement_jours=90,
        description="Importation de biens depuis l'étranger : domiciliation obligatoire au-delà du seuil de 20 000 000 FCFA (art. 3), facture ou contrat, attestation d'importation et justificatifs de règlement.",
    ),
    "export_biens": MotifDefinition(
        code="export_biens",
        libelle="Exportation de biens",
        reference="Instruction n° 03/07/2025/RFE ; Règlement n° 06/2024/CM/UEMOA (art. 11)",
        pieces=(FACTURE, CONTRAT, DOMICILIATION, TITRE_DOUANIER_EXPORT),
        delai_apurement_jours=90,
        description="Rapatriement intégral des recettes d'exportation (art. 11 du Règlement) ; dossier de domiciliation apuré sur titres douaniers d'exportation.",
    ),
    "import_services": MotifDefinition(
        code="import_services",
        libelle="Importation de services",
        reference="Instruction n° 02/07/2025/RFE ; Instruction n° 13/07/2025/RFE (Annexe 1)",
        pieces=(FACTURE, CONTRAT, DOMICILIATION, FORMULAIRE_CHANGE),
        delai_apurement_jours=90,
        description="Paiement de prestations de services : facture ou contrat, copie certifiée conforme du contrat enregistré auprès de l'Administration fiscale, formulaire de change.",
    ),
    "export_services": MotifDefinition(
        code="export_services",
        libelle="Exportation de services",
        reference="Instruction n° 03/07/2025/RFE ; Règlement n° 06/2024/CM/UEMOA (art. 11)",
        pieces=(FACTURE, CONTRAT, DOMICILIATION),
        delai_apurement_jours=90,
        description="Rapatriement des recettes de services prestés à des non-résidents ; dossier de domiciliation et apurement.",
    ),
    "negoce_international": MotifDefinition(
        code="negoce_international",
        libelle="Négoce international de biens",
        reference="Instruction n° 04/07/2025/RFE",
        pieces=(FACTURE, CONTRAT, DOMICILIATION, DOCUMENT_TRANSPORT),
        delai_apurement_jours=90,
        description="Biens importés destinés à un autre État : dossier de suivi, avis de transfert attestant l'encaissement intégral du produit de la vente, apurement du dossier (art. 4 et 8).",
    ),
    "frais_etudes": MotifDefinition(
        code="frais_etudes",
        libelle="Frais de scolarité / études",
        reference="Règlement n° 06/2024/CM/UEMOA (art. 9) ; Instruction n° 13/07/2025/RFE (Annexe 1)",
        pieces=(FACTURE_ETABLISSEMENT, JUSTIFICATIF_ORIGINE_FONDS),
        delai_apurement_jours=180,
        domiciliation_obligatoire=False,
        description="Transferts courants au titre des études : pièces justificatives exigées par l'intermédiaire agréé (Instruction n° 13/07/2025/RFE, Annexe 1).",
    ),
    "frais_medicaux": MotifDefinition(
        code="frais_medicaux",
        libelle="Frais médicaux / hospitalisation",
        reference="Règlement n° 06/2024/CM/UEMOA (art. 9) ; Instruction n° 13/07/2025/RFE (Annexe 1)",
        pieces=(FACTURE_ETABLISSEMENT, ATTESTATION_SERVICE),
        delai_apurement_jours=90,
        domiciliation_obligatoire=False,
        description="Transferts courants au titre de soins à l'étranger : facture de l'établissement et justificatifs d'exécution.",
    ),
    "voyages_affaires": MotifDefinition(
        code="voyages_affaires",
        libelle="Voyages / allocations en devises",
        reference="Instruction n° 06/07/2025/RFE",
        pieces=(FACTURE_PROFORMA, JUSTIFICATIF_ORIGINE_FONDS),
        delai_apurement_jours=0,
        domiciliation_obligatoire=False,
        description="Allocations en devises aux voyageurs : billets limités à la contrevaleur de 3 500 000 FCFA par personne et par voyage (art. 2), titre de voyage et pièce d'identité en cours de validité exigés (art. 3).",
    ),
    "dons_legs": MotifDefinition(
        code="dons_legs",
        libelle="Dons et legs",
        reference="Règlement n° 06/2024/CM/UEMOA (art. 9) ; Instruction n° 13/07/2025/RFE (Annexe 1)",
        pieces=(CONTRAT, JUSTIFICATIF_ORIGINE_FONDS),
        delai_apurement_jours=180,
        domiciliation_obligatoire=False,
        description="Transferts courants à titre de dons ou legs, sur pièces justifiant la libéralité et l'origine des fonds.",
    ),
    "credits_financiers": MotifDefinition(
        code="credits_financiers",
        libelle="Crédits financiers / emprunts",
        reference="Règlement n° 06/2024/CM/UEMOA (art. 16) ; Instruction n° 13/07/2025/RFE (Annexe 3)",
        pieces=(CONTRAT, ACTE_NOTARIE, DOMICILIATION),
        delai_apurement_jours=180,
        description="Emprunts contractés par un résident auprès d'un non-résident : convention de prêt, documents justificatifs des opérations en capital.",
    ),
    "investissements_directs": MotifDefinition(
        code="investissements_directs",
        libelle="Investissements directs et de portefeuille",
        reference="Instruction n° 10/07/2025/RFE ; Règlement n° 06/2024/CM/UEMOA (art. 12 et 15)",
        pieces=(ACTE_NOTARIE, CONTRAT, DOMICILIATION),
        delai_apurement_jours=180,
        description="Opérations d'investissement à l'étranger et IDE : domiciliation au-delà du seuil de 20 000 000 FCFA (art. 2), rapatriement des revenus et du produit de liquidation.",
    ),
    "charges_personnelles": MotifDefinition(
        code="charges_personnelles",
        libelle="Charges familiales / pensions",
        reference="Instruction n° 01/07/2025/RFE ; Instruction n° 13/07/2025/RFE (Annexe 1)",
        pieces=(JUSTIFICATIF_ORIGINE_FONDS,),
        delai_apurement_jours=0,
        domiciliation_obligatoire=False,
        description="Règlements avec non-résidents exécutés par les intermédiaires agréés sur demande de transfert et documents justificatifs (Instruction n° 13/07/2025/RFE).",
    ),
    "autre": MotifDefinition(
        code="autre",
        libelle="Autre transfert",
        reference="Règlement n° 06/2024/CM/UEMOA ; Instruction n° 01/07/2025/RFE",
        pieces=(CONTRAT, JUSTIFICATIF_ORIGINE_FONDS),
        delai_apurement_jours=90,
        description="Transfert ne relevant pas des motifs listés : demande de transfert et documents justificatifs exigés (Instruction n° 01/07/2025/RFE, art. 3).",
    ),
}


def get_motif(code: str) -> MotifDefinition:
    return MOTIFS.get(code, MOTIFS["autre"])


# ---------------------------------------------------------------------------
# Règles de seuils (documentées pour le rapport / la synthèse LLM)
# ---------------------------------------------------------------------------
SEUILS: dict[str, dict[str, object]] = {
    "domiciliation": {
        "seuil_fcfa": settings.seuil_domiciliation_fcfa,
        "reference": "Règlement n° 06/2024/CM/UEMOA (art. 10) ; Instruction n° 02/07/2025/RFE (art. 3)",
        "description": "Toute importation de biens et de services dont le montant excède "
        f"{settings.seuil_domiciliation_fcfa:,.0f} FCFA doit faire l'objet d'une domiciliation auprès "
        "d'un intermédiaire agréé. Même seuil pour les opérations d'investissements directs et de "
        "portefeuille (Instruction n° 10/07/2025/RFE, art. 2).",
    },
    "allocations_voyageurs": {
        "plafond_fcfa": settings.plafond_allocation_voyageurs_fcfa,
        "reference": "Instruction n° 06/07/2025/RFE (art. 2)",
        "description": "Les allocations en devises délivrées aux voyageurs résidents sous forme de billets "
        f"étrangers ne peuvent excéder la contrevaleur de {settings.plafond_allocation_voyageurs_fcfa:,.0f} FCFA "
        "par personne et par voyage ; titre de voyage et pièce d'identité en cours de validité exigés (art. 3).",
    },
    "export_billets_non_residents": {
        "plafond_fcfa": 500_000,
        "reference": "Instruction n° 06/07/2025/RFE (art. 7)",
        "description": "Les voyageurs non-résidents peuvent emporter des billets de banque étrangers jusqu'à "
        "la contrevaleur de 500 000 FCFA, sur présentation au bureau de douane de sortie d'une déclaration "
        "d'entrée de billets ou d'un bordereau de négociation.",
    },
    "acompte": {
        "reference": "Instruction n° 04/07/2025/RFE (art. 7) ; Instruction n° 13/07/2025/RFE (Annexe 1)",
        "description": "Le versement d'un acompte au fournisseur étranger exige des documents attestant "
        "l'exigence du paiement d'acompte par le fournisseur ; la facture ou le contrat commercial doit "
        "mentionner le montant de l'acompte versé.",
    },
    "delai_execution": {
        "delai_jours_ouvres": 5,
        "reference": "Instruction n° 13/07/2025/RFE (art. 6)",
        "description": "Les intermédiaires agréés exécutent ou rejettent les demandes de transfert dans un délai "
        "de 5 jours ouvrés ; tout rejet notifie les documents justificatifs manquants.",
    },
    "apurement": {
        "delai_jours_defaut": settings.delai_apurement_jours,
        "reference": "Instruction n° 03/07/2025/RFE (art. 8) ; Instruction n° 02/07/2025/RFE (TITRE II)",
        "description": "Le dossier de domiciliation est apuré sur titres douaniers (exportations) ou "
        "justificatifs de réception des marchandises et de règlement (importations) ; l'intermédiaire agréé "
        "vérifie que la somme des règlements correspond au montant domicilié.",
    },
}


# ---------------------------------------------------------------------------
# Contrôles déterministes
# ---------------------------------------------------------------------------
def _format_fcfa(montant: float) -> str:
    return f"{montant:,.0f}".replace(",", " ")


def check_domiciliation(transfer: TransferInput, types_scans: set[str]) -> CheckResult:
    motif = get_motif(transfer.motif)
    seuil = float(SEUILS["domiciliation"]["seuil_fcfa"])  # type: ignore[arg-type]
    ref = str(SEUILS["domiciliation"]["reference"])
    fcfa = transfer.montant_fcfa_estime(TAUX_DEMO)

    if not motif.domiciliation_obligatoire:
        return CheckResult(
            code="domiciliation",
            titre="Domiciliation bancaire",
            statut=Statut.NON_APPLICABLE,
            message=f"Motif « {motif.libelle} » : la domiciliation systématique ne s'applique pas (le transfert reste soumis à justification).",
            reference=ref,
        )
    if fcfa is None:
        return CheckResult(
            code="domiciliation",
            titre="Domiciliation bancaire",
            statut=Statut.INFO,
            message="Montant du transfert inconnu : impossible de déterminer si la domiciliation est requise. Renseigner le montant.",
            reference=ref,
        )
    if fcfa < seuil:
        return CheckResult(
            code="domiciliation",
            titre="Domiciliation bancaire",
            statut=Statut.CONFORME,
            message=f"Contrevaleur {_format_fcfa(fcfa)} FCFA inférieure au seuil de {_format_fcfa(seuil)} FCFA : domiciliation systématique non requise.",
            reference=ref,
            details={"contrevaleur_fcfa": fcfa, "seuil_fcfa": seuil},
        )
    if "attestation_domiciliation" in types_scans or "domiciliation" in types_scans:
        return CheckResult(
            code="domiciliation",
            titre="Domiciliation bancaire",
            statut=Statut.CONFORME,
            message=f"Transfert de {_format_fcfa(fcfa)} FCFA (≥ seuil de {_format_fcfa(seuil)} FCFA) : attestation de domiciliation fournie.",
            reference=ref,
            details={"contrevaleur_fcfa": fcfa, "seuil_fcfa": seuil},
        )
    return CheckResult(
        code="domiciliation",
        titre="Domiciliation bancaire",
        statut=Statut.MANQUANT,
        message=f"Transfert de {_format_fcfa(fcfa)} FCFA (≥ seuil de {_format_fcfa(seuil)} FCFA) : la domiciliation auprès d'une banque intermédiaire agréée est obligatoire et aucune attestation n'a été fournie.",
        reference=ref,
        details={"contrevaleur_fcfa": fcfa, "seuil_fcfa": seuil},
    )


def check_acompte(transfer: TransferInput, types_scans: set[str], mentions_par_scan: dict[str, set[str]]) -> CheckResult:
    """Un acompte versé au fournisseur étranger doit être documenté (Instr. 04 art. 7 ; Instr. 13 Annexe 1)."""
    motif = get_motif(transfer.motif)
    ref = str(SEUILS["acompte"]["reference"])
    observations = (transfer.observations or "").lower()
    mentions = set().union(*mentions_par_scan.values()) if mentions_par_scan else set()
    mention_acompte = (
        "acompte" in observations
        or any("acompte" in m for m in mentions)
        or any("acompte" in t for t in types_scans)
    )
    if not mention_acompte:
        return CheckResult(
            code="acompte",
            titre="Acompte au fournisseur étranger",
            statut=Statut.NON_APPLICABLE,
            message="Aucun acompte déclaré. En cas d'acompte, la facture ou le contrat commercial doit le mentionner.",
            reference=ref,
        )
    if not ({"facture", "facture_proforma", "contrat"} & types_scans):
        return CheckResult(
            code="acompte",
            titre="Acompte au fournisseur étranger",
            statut=Statut.MANQUANT,
            message="Acompte déclaré : la facture ou le contrat commercial mentionnant le montant de l'acompte est exigée.",
            reference=ref,
        )
    if not any("acompte" in m for m in mentions):
        return CheckResult(
            code="acompte",
            titre="Acompte au fournisseur étranger",
            statut=Statut.INCOHERENT,
            message="Acompte déclaré mais non mentionné sur la facture ou le contrat fourni : faire établir une facture précisant le montant de l'acompte versé.",
            reference=ref,
        )
    return CheckResult(
        code="acompte",
        titre="Acompte au fournisseur étranger",
        statut=Statut.CONFORME,
        message="Acompte mentionné sur les pièces fournies : documents attestant de l'exigence du paiement d'acompte par le fournisseur à conserver au dossier.",
        reference=ref,
    )


def check_allocations_voyageurs(transfer: TransferInput) -> CheckResult:
    """Allocations en devises en billets : plafond de 3 500 000 FCFA/personne/voyage (Instr. 06/07/2025/RFE, art. 2)."""
    plafond = float(SEUILS["allocations_voyageurs"]["plafond_fcfa"])  # type: ignore[arg-type]
    ref = str(SEUILS["allocations_voyageurs"]["reference"])
    if transfer.motif != "voyages_affaires":
        return CheckResult(
            code="allocations_voyageurs",
            titre="Allocations en devises aux voyageurs",
            statut=Statut.NON_APPLICABLE,
            message="Plafond applicable uniquement aux allocations en devises aux voyageurs.",
            reference=ref,
        )
    fcfa = transfer.montant_fcfa_estime(TAUX_DEMO)
    if fcfa is None:
        return CheckResult(
            code="allocations_voyageurs",
            titre="Allocations en devises aux voyageurs",
            statut=Statut.INFO,
            message="Montant de l'allocation non renseigné : plafond de billets à vérifier (3 500 000 FCFA par personne et par voyage).",
            reference=ref,
        )
    if fcfa > plafond:
        return CheckResult(
            code="allocations_voyageurs",
            titre="Allocations en devises aux voyageurs",
            statut=Statut.INCOHERENT,
            message=f"Allocation de {_format_fcfa(fcfa)} FCFA : au-delà du plafond de {_format_fcfa(plafond)} FCFA par personne et par voyage en billets ; le surplus doit être réglé par carte ou transfert bancaire.",
            reference=ref,
            details={"contrevaleur_fcfa": fcfa, "plafond_fcfa": plafond},
        )
    return CheckResult(
        code="allocations_voyageurs",
        titre="Allocations en devises aux voyageurs",
        statut=Statut.CONFORME,
        message=f"Allocation de {_format_fcfa(fcfa)} FCFA : dans la limite autorisée en billets ({_format_fcfa(plafond)} FCFA).",
        reference=ref,
        details={"contrevaleur_fcfa": fcfa, "plafond_fcfa": plafond},
    )


def check_zone_uemoa(transfer: TransferInput) -> CheckResult:
    ref = "Règlement n° 06/2024/CM/UEMOA — champ d'application"
    if transfer.zone_uemoa is None:
        return CheckResult(
            code="zone_uemoa",
            titre="Zone UEMOA / hors UEMOA",
            statut=Statut.INFO,
            message="Zone de la contrepartie non renseignée : préciser si la contrepartie est dans l'UEMOA.",
            reference=ref,
        )
    if transfer.zone_uemoa:
        devise = transfer.devise
        if devise in ("XOF", "XAF"):
            return CheckResult(
                code="zone_uemoa",
                titre="Zone UEMOA / hors UEMOA",
                statut=Statut.CONFORME,
                message="Contrepartie en zone UEMOA en franc CFA : circulation intra-UEMOA, hors champ des transferts à destination de l'étranger.",
                reference=ref,
            )
        return CheckResult(
            code="zone_uemoa",
            titre="Zone UEMOA / hors UEMOA",
            statut=Statut.INFO,
            message=f"Contrepartie en zone UEMOA mais règlement en {devise} : vérifier la nécessité d'une devise tierce pour un flux intra-UEMOA.",
            reference=ref,
        )
    return CheckResult(
        code="zone_uemoa",
        titre="Zone UEMOA / hors UEMOA",
        statut=Statut.INFO,
        message="Contrepartie hors UEMOA : transfert soumis aux règles RFE (déclaration, domiciliation selon seuil et motif).",
        reference=ref,
    )


def check_pieces(transfer: TransferInput, types_scans: set[str], mentions_par_scan: dict[str, set[str]]) -> list[CheckResult]:
    motif = get_motif(transfer.motif)
    resultats: list[CheckResult] = []
    for piece in motif.pieces:
        trouve = any(alias in types_scans for alias in piece.aliases_type_scan)
        if not trouve:
            if piece.obligatoire:
                resultats.append(
                    CheckResult(
                        code=f"piece_{piece.code}",
                        titre=f"Pièce attendue — {piece.nom}",
                        statut=Statut.MANQUANT,
                        message=f"Pièce obligatoire absente du dossier « {motif.libelle} » : {piece.nom}. {piece.description}",
                        reference=motif.reference,
                    )
                )
            else:
                resultats.append(
                    CheckResult(
                        code=f"piece_{piece.code}",
                        titre=f"Pièce attendue — {piece.nom}",
                        statut=Statut.INFO,
                        message=f"Pièce complémentaire recommandée non fournie : {piece.nom}. {piece.description}",
                        reference=motif.reference,
                    )
                )
            continue
        mentions_attendues = set(piece.mentions_obligatoires)
        mentions_detectees: set[str] = set()
        for alias in piece.aliases_type_scan:
            mentions_detectees |= mentions_par_scan.get(alias, set())
        manquantes = mentions_attendues - mentions_detectees
        if piece.mentions_obligatoires and manquantes:
            resultats.append(
                CheckResult(
                    code=f"piece_{piece.code}",
                    titre=f"Pièce attendue — {piece.nom}",
                    statut=Statut.INCOHERENT,
                    message=f"{piece.nom} fournie mais mentions obligatoires non détectées : {', '.join(sorted(manquantes))}.",
                    reference=motif.reference,
                    details={"mentions_manquantes": sorted(manquantes)},
                )
            )
        else:
            resultats.append(
                CheckResult(
                    code=f"piece_{piece.code}",
                    titre=f"Pièce attendue — {piece.nom}",
                    statut=Statut.CONFORME,
                    message=f"{piece.nom} fournie et mentions obligatoires détectées.",
                    reference=motif.reference,
                )
            )
    return resultats


def check_apurement(transfer: TransferInput) -> CheckResult:
    motif = get_motif(transfer.motif)
    ref = str(SEUILS["apurement"]["reference"])
    jours = motif.delai_apurement_jours or int(SEUILS["apurement"]["delai_jours_defaut"])  # type: ignore[arg-type]
    if jours == 0:
        return CheckResult(
            code="apurement",
            titre="Obligation d'apurement",
            statut=Statut.NON_APPLICABLE,
            message=f"Motif « {motif.libelle} » : pas d'apurement domicilié requis.",
            reference=ref,
        )
    return CheckResult(
        code="apurement",
        titre="Obligation d'apurement",
        statut=Statut.INFO,
        message=f"Motif « {motif.libelle} » : apurement du dossier attendu dans les {jours} jours suivant l'exécution, sur pièces justificatives (facture définitive, documents de transport, déclaration en douane).",
        reference=ref,
        details={"delai_jours": jours},
    )
