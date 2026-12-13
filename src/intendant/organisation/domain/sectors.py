"""Profils de modules et héritage du secteur dans l'arbre d'organisation."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from intendant.organisation.domain.org_unit import OrgUnitPath

Module = Literal[
    "factures",
    "connaissances",
    "sinistres",
    "devis",
    "polices",
    "attestations",
    "soumissions",
    "approvisionnements",
    "stocks",
    "livraisons",
    "douane",
    "fournisseurs",
    "missions-clients",
    "demandes-clients",
    "integration-clients",
    "rapports-clients",
    "clotures-financieres",
    "rapprochements",
    "patrimoine",
    "conformite",
    "fonds",
    "chantiers",
    "situations-travaux",
    "sous-traitants",
    "ordres-fabrication",
    "non-conformites",
    "maintenance",
    "commandes-clients",
    "retours",
    "reassorts",
    "facturation",
    "ressources-humaines",
    "systemes-information",
    "juridique",
    "achats-indirects",
]


@dataclass(frozen=True, slots=True)
class RegisterStage:
    id: str
    libelle: str


@dataclass(frozen=True, slots=True)
class SectorRegister:
    id: Module
    libelle: str
    description: str
    etapes: tuple[RegisterStage, ...]


def _register(
    module: Module, label: str, description: str, stages: tuple[tuple[str, str], ...]
) -> SectorRegister:
    return SectorRegister(
        module, label, description, tuple(RegisterStage(*stage) for stage in stages)
    )


SECTOR_REGISTERS: dict[str, tuple[SectorRegister, ...]] = {
    "assurance": (
        _register(
            "sinistres",
            "Sinistres",
            "Suivez les déclarations, les pièces attendues et les règlements.",
            (
                ("declare", "Déclaré"),
                ("instruction", "En instruction"),
                ("justificatifs", "Justificatifs attendus"),
                ("cloture", "Clôturé"),
            ),
        ),
        _register(
            "devis",
            "Devis",
            "Préparez et comparez les devis des assureurs avant leur revue.",
            (
                ("recu", "Demande reçue"),
                ("preparation", "En préparation"),
                ("comparaison", "En comparaison"),
                ("a-valider", "À valider"),
                ("envoye", "Envoyé"),
            ),
        ),
        _register(
            "polices",
            "Polices et avenants",
            "Vérifiez les polices, les avenants, les renouvellements et les résiliations.",
            (
                ("a-verifier", "À vérifier"),
                ("ecart", "Écart signalé"),
                ("a-valider", "À valider"),
                ("applique", "Appliqué"),
            ),
        ),
        _register(
            "attestations",
            "Attestations d'assurance",
            "Vérifiez chaque attestation contre la police avant de la délivrer.",
            (
                ("demandee", "Demandée"),
                ("verification", "Vérification de la police"),
                ("a-valider", "À valider"),
                ("delivree", "Délivrée"),
            ),
        ),
        _register(
            "soumissions",
            "Soumissions",
            "Recevez les demandes par email ou formulaire, qualifiez-les et suivez leur origine.",
            (
                ("recue", "Reçue"),
                ("qualification", "En qualification"),
                ("en-cours", "En cours"),
                ("transmise", "Transmise"),
            ),
        ),
    ),
    "approvisionnement": (
        _register(
            "approvisionnements",
            "Commandes fournisseurs",
            "Suivez les commandes fournisseurs jusqu'à leur réception.",
            (
                ("a-confirmer", "À confirmer"),
                ("confirme", "Confirmé"),
                ("expedie", "Expédié"),
                ("receptionne", "Réceptionné"),
            ),
        ),
        _register(
            "stocks",
            "Stocks et ruptures",
            "Repérez les risques de rupture ou de surstock avant qu'ils ne bloquent l'activité.",
            (
                ("surveille", "Sous surveillance"),
                ("risque", "Risque détecté"),
                ("action", "Action engagée"),
                ("resolu", "Résolu"),
            ),
        ),
        _register(
            "livraisons",
            "Anomalies de livraison",
            "Traitez les retards, les avaries et les blocages en douane.",
            (
                ("detectee", "Détectée"),
                ("traitement", "En traitement"),
                ("attente-tiers", "En attente d'un tiers"),
                ("resolue", "Résolue"),
            ),
        ),
        _register(
            "douane",
            "Documents douaniers",
            "Vérifiez codes SH, certificats d'origine et déclarations, justifications à l'appui.",
            (
                ("a-classer", "À classer"),
                ("verification", "En vérification"),
                ("a-valider", "À valider"),
                ("valide", "Validé"),
            ),
        ),
        _register(
            "fournisseurs",
            "Suivi des fournisseurs",
            "Suivez la fiabilité, la qualité et l'historique de chaque fournisseur.",
            (
                ("a-evaluer", "À évaluer"),
                ("surveillance", "Sous surveillance"),
                ("plan-action", "Plan d'action"),
                ("conforme", "Conforme"),
            ),
        ),
    ),
    "agences-services": (
        _register(
            "missions-clients",
            "Missions et approbations",
            "Suivez les jalons, les passages de relais et les validations du client.",
            (
                ("cadrage", "En cadrage"),
                ("production", "En production"),
                ("validation", "En validation"),
                ("livre", "Livré"),
            ),
        ),
        _register(
            "demandes-clients",
            "Demandes et qualification",
            "Recueillez demandes, briefs et documents, puis qualifiez les opportunités.",
            (
                ("recue", "Reçue"),
                ("qualification", "En qualification"),
                ("qualifiee", "Qualifiée"),
                ("ecartee", "Écartée"),
            ),
        ),
        _register(
            "integration-clients",
            "Intégration des clients",
            "Préparez l'espace du client, le plan de projet et la liste de lancement.",
            (
                ("a-lancer", "À lancer"),
                ("configuration", "En configuration"),
                ("lancement", "En lancement"),
                ("actif", "Actif"),
            ),
        ),
        _register(
            "rapports-clients",
            "Rapports et croissance",
            "Préparez les rapports clients, signalez les risques et repérez les opportunités.",
            (
                ("a-preparer", "À préparer"),
                ("redaction", "En rédaction"),
                ("revue", "En revue"),
                ("envoye", "Envoyé"),
            ),
        ),
    ),
    "finance": (
        _register(
            "clotures-financieres",
            "Clôtures",
            "Suivez la collecte des justificatifs, les rapprochements et la revue de clôture.",
            (
                ("collecte", "En collecte"),
                ("rapprochement", "En rapprochement"),
                ("revue", "En revue"),
                ("cloture", "Clôturé"),
            ),
        ),
        _register(
            "rapprochements",
            "Rapprochements",
            "Rapprochez les comptes et justifiez chaque écart.",
            (
                ("a-rapprocher", "À rapprocher"),
                ("ecart", "Écart à justifier"),
                ("justifie", "Justifié"),
                ("rapproche", "Rapproché"),
            ),
        ),
        _register(
            "patrimoine",
            "Gestion de patrimoine",
            "Préparez les relevés des clients et suivez leurs demandes de service.",
            (
                ("recue", "Demande reçue"),
                ("en-cours", "En cours"),
                ("a-valider", "À valider"),
                ("traitee", "Traitée"),
            ),
        ),
        _register(
            "conformite",
            "Conformité et rapports",
            "Rassemblez les pièces réglementaires et signalez les informations manquantes.",
            (
                ("a-collecter", "À collecter"),
                ("incomplet", "Incomplet"),
                ("revue", "En revue"),
                ("depose", "Déposé"),
            ),
        ),
        _register(
            "fonds",
            "Administration de fonds",
            "Tenez les dossiers investisseurs et préparez les données de reporting des fonds.",
            (
                ("a-collecter", "À collecter"),
                ("preparation", "En préparation"),
                ("revue", "En revue"),
                ("publie", "Publié"),
            ),
        ),
    ),
    "btp": (
        _register(
            "chantiers",
            "Chantiers",
            "Suivez la préparation, les travaux et les réserves de chantier.",
            (
                ("preparation", "En préparation"),
                ("travaux", "En travaux"),
                ("reception", "En réception"),
                ("termine", "Terminé"),
            ),
        ),
        _register(
            "situations-travaux",
            "Situations de travaux",
            "Établissez et vérifiez les situations avant leur facturation.",
            (
                ("a-etablir", "À établir"),
                ("verification", "En vérification"),
                ("validee", "Validée"),
                ("facturee", "Facturée"),
            ),
        ),
        _register(
            "sous-traitants",
            "Sous-traitants",
            "Vérifiez les documents obligatoires et les attestations des sous-traitants.",
            (
                ("a-verifier", "À vérifier"),
                ("incomplet", "Incomplet"),
                ("conforme", "Conforme"),
            ),
        ),
    ),
    "industrie-manufacturiere": (
        _register(
            "ordres-fabrication",
            "Ordres de fabrication",
            "Suivez la fabrication et le contrôle qualité des produits.",
            (
                ("planifie", "Planifié"),
                ("production", "En production"),
                ("qualite", "Contrôle qualité"),
                ("termine", "Terminé"),
            ),
        ),
        _register(
            "non-conformites",
            "Non-conformités",
            "Analysez les écarts de qualité et suivez les actions correctives.",
            (
                ("detectee", "Détectée"),
                ("analyse", "En analyse"),
                ("action-corrective", "Action corrective"),
                ("close", "Close"),
            ),
        ),
        _register(
            "maintenance",
            "Maintenance",
            "Planifiez et suivez les interventions sur les équipements.",
            (
                ("signalee", "Signalée"),
                ("planifiee", "Planifiée"),
                ("en-cours", "En cours"),
                ("terminee", "Terminée"),
            ),
        ),
    ),
    "commerce": (
        _register(
            "commandes-clients",
            "Commandes clients",
            "Suivez les commandes en magasin et en ligne, leur livraison et leurs retours.",
            (
                ("recue", "Reçue"),
                ("preparation", "En préparation"),
                ("expediee", "Expédiée"),
                ("livree", "Livrée"),
                ("retour", "En retour"),
            ),
        ),
        _register(
            "retours",
            "Retours",
            "Contrôlez les produits retournés et décidez du remboursement ou de l'échange.",
            (
                ("demande", "Demandé"),
                ("reception", "Réceptionné"),
                ("controle", "En contrôle"),
                ("rembourse", "Remboursé ou échangé"),
            ),
        ),
        _register(
            "reassorts",
            "Réassorts",
            "Repérez les ruptures en magasin et suivez les réassorts.",
            (
                ("a-commander", "À commander"),
                ("commande", "Commandé"),
                ("recu", "Reçu"),
            ),
        ),
    ),
}
TRANSVERSE_REGISTERS: tuple[SectorRegister, ...] = (
    _register(
        "facturation",
        "Facturation",
        "Émettez les factures clients, relancez-les et suivez leur encaissement.",
        (
            ("a-facturer", "À facturer"),
            ("emise", "Émise"),
            ("relancee", "Relancée"),
            ("encaissee", "Encaissée"),
        ),
    ),
    _register(
        "ressources-humaines",
        "Ressources humaines",
        "Instruisez les demandes des collaborateurs jusqu'à leur traitement.",
        (
            ("demande", "Demande"),
            ("instruction", "En instruction"),
            ("a-valider", "À valider"),
            ("traitee", "Traitée"),
        ),
    ),
    _register(
        "systemes-information",
        "Systèmes d'information",
        "Qualifiez les demandes informatiques et suivez leur résolution.",
        (
            ("demande", "Demande"),
            ("qualification", "Qualification"),
            ("en-cours", "En cours"),
            ("resolue", "Résolue"),
        ),
    ),
    _register(
        "juridique",
        "Juridique",
        "Analysez les demandes juridiques et les contrats avant leur revue.",
        (
            ("demande", "Demande"),
            ("analyse", "Analyse"),
            ("revue", "En revue"),
            ("cloturee", "Clôturée"),
        ),
    ),
    _register(
        "achats-indirects",
        "Achats indirects",
        "Du besoin à la réception : fournitures, services et frais généraux.",
        (
            ("besoin", "Besoin exprimé"),
            ("consultation", "Consultation"),
            ("commande", "Commandé"),
            ("receptionne", "Réceptionné"),
        ),
    ),
)
TRANSVERSE_MODULES: tuple[Module, ...] = tuple(register.id for register in TRANSVERSE_REGISTERS)
"""Fonctions communes à toutes les unités, quel que soit leur secteur."""
COMMON_MODULES: tuple[Module, ...] = ("factures", "connaissances", *TRANSVERSE_MODULES)
REGISTERS = {
    register.id: register
    for group in (TRANSVERSE_REGISTERS, *SECTOR_REGISTERS.values())
    for register in group
}
SECTOR_MODULES = {
    sector: (*COMMON_MODULES, *(register.id for register in registers))
    for sector, registers in SECTOR_REGISTERS.items()
}


@dataclass(frozen=True, slots=True)
class UnitSector:
    uo: str
    choix: str | None
    secteur: str | None
    origine: str | None
    modules: tuple[Module, ...]


def effective_sector(unit: str, assigned: Mapping[str, str]) -> UnitSector:
    lineage = ("", *(node.value for node in OrgUnitPath(unit).lineage()))
    for ancestor in reversed(lineage):
        if (sector := assigned.get(ancestor)) is not None and sector in SECTOR_MODULES:
            return UnitSector(unit, assigned.get(unit), sector, ancestor, SECTOR_MODULES[sector])
    return UnitSector(unit, assigned.get(unit), None, None, COMMON_MODULES)
