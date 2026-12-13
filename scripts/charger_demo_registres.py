"""Prépare l'annuaire local et les sept registres métier de démonstration."""

from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path

from intendant.bootstrap.services import build_pack_services, build_scim_source
from intendant.organisation.application.sectors import RegisterConflictError
from intendant.organisation.domain.directory import DirectoryExport, DirectoryGroup, GroupMapping
from intendant.organisation.domain.org_unit import OrgUnitPath
from intendant.organisation.domain.sectors import (
    SECTOR_REGISTERS,
    TRANSVERSE_REGISTERS,
    RegisterStage,
    SectorRegister,
)
from intendant.organisation.infrastructure.sectors import (
    SECTOR_DATABASE,
    SqliteSectorRegisters,
    SqliteSectorSettings,
)

DEMO_ORG = "exemple-metiers"
ADMIN = "admin@intendant.test"
FIXTURES = {
    "assurance": (
        "SIN",
        (
            "Dégât des eaux dans un local commercial",
            "Bris de vitrine en cours d'expertise",
            "Matériel endommagé, devis de réparation attendu",
            "Infiltration en réserve, dossier réglé",
        ),
    ),
    "approvisionnement": (
        "APP",
        (
            "Commande de consommables pour les ateliers",
            "Réassort de roulements mécaniques",
            "Livraison de capteurs de température",
            "Réception du lot de visserie inox",
        ),
    ),
    "agences-services": (
        "MIS",
        (
            "Cadrage du nouveau portail de support",
            "Production des contenus de lancement",
            "Refonte des formulaires à valider",
            "Guide de prise en main livré au client",
        ),
    ),
    "finance": (
        "CLO",
        (
            "Collecte des justificatifs du site Est",
            "Rapprochement des écritures fournisseurs",
            "Revue du dossier de clôture de novembre",
            "Clôture mensuelle du site Nord",
        ),
    ),
    "btp": (
        "CHA",
        (
            "Préparation du chantier de réfection de toiture",
            "Modernisation de l'éclairage du hall",
            "Réception des travaux du bâtiment B",
            "Réaménagement des vestiaires terminé",
        ),
    ),
    "industrie-manufacturiere": (
        "OF",
        (
            "Série de supports mécaniques à lancer",
            "Assemblage de boîtiers en production",
            "Contrôle dimensionnel des brides usinées",
            "Fabrication du lot de platines terminée",
        ),
    ),
    "commerce": (
        "CDE",
        (
            "Commande de trois lampes de bureau reçue",
            "Préparation du coffret papeterie",
            "Expédition de la commande de casques",
            "Livraison des accessoires de rangement",
            "Retour client sur un support écran",
        ),
    ),
}

# Exemples des autres activités de chaque secteur, placés sur leurs premières étapes.
EXAMPLES = {
    "devis": ("Flotte de véhicules utilitaires", "Multirisque d'un entrepôt logistique"),
    "polices": ("Avenant d'ajout d'un site", "Renouvellement de la responsabilité civile"),
    "attestations": ("Attestation pour un appel d'offres", "Attestation d'un sous-traitant"),
    "soumissions": ("Demande reçue par formulaire web", "Demande d'un courtier partenaire"),
    "stocks": ("Roulements sous le seuil de sécurité", "Surstock de capteurs anciens"),
    "livraisons": ("Livraison bloquée en douane", "Palette endommagée à réception"),
    "douane": ("Classement SH des moteurs électriques", "Certificat d'origine du lot inox"),
    "fournisseurs": ("Taux de retard en hausse", "Audit qualité trimestriel"),
    "demandes-clients": ("Brief de refonte d'intranet", "Demande d'accompagnement RGPD"),
    "integration-clients": ("Espace du client Atelier Nord", "Plan de lancement du portail"),
    "rapports-clients": ("Rapport mensuel d'activité", "Bilan trimestriel et opportunités"),
    "rapprochements": ("Rapprochement bancaire de novembre", "Écart sur le compte fournisseur"),
    "patrimoine": ("Relevé annuel d'un client", "Demande d'arbitrage de portefeuille"),
    "conformite": ("Dossier de lutte anti-blanchiment", "Déclaration réglementaire trimestrielle"),
    "fonds": ("Dossier d'un nouvel investisseur", "Reporting du fonds au 30 novembre"),
    "situations-travaux": ("Situation n°3 du lot gros œuvre", "Situation n°1 du lot électricité"),
    "sous-traitants": ("Attestation URSSAF à renouveler", "Kbis du plâtrier manquant"),
    "non-conformites": ("Cote hors tolérance sur les brides", "Défaut de peinture sur boîtiers"),
    "maintenance": ("Bruit anormal sur le tour n°2", "Révision annuelle du compresseur"),
    "retours": ("Retour d'un casque défectueux", "Échange d'une lampe de bureau"),
    "reassorts": ("Rupture de cahiers en magasin", "Réassort des câbles USB"),
    "facturation": ("Facture de prestation du mois", "Relance d'une facture échue"),
    "ressources-humaines": ("Demande de congés d'été", "Attestation employeur"),
    "systemes-information": ("Accès à l'ERP pour un arrivant", "Poste de travail à remplacer"),
    "juridique": ("Revue d'un contrat de prestation", "Mise à jour des CGV"),
    "achats-indirects": ("Fournitures de bureau", "Contrat de nettoyage des locaux"),
}


@dataclass(frozen=True)
class DemoDirectory:
    export: DirectoryExport

    def read(self) -> DirectoryExport:
        return self.export


def demo_unit(sector: str) -> str:
    return f"{DEMO_ORG}/bu-{sector}"


def import_directory(pack: Path) -> None:
    source = build_scim_source(pack / "annuaire-demo").read()
    admin = next((user for user in source.users if user.active and user.user_name == ADMIN), None)
    if admin is None:
        print("Compte administrateur absent de l'annuaire de démonstration.", file=sys.stderr)
        raise SystemExit(2)
    units = (("metiers", DEMO_ORG), *((sector, demo_unit(sector)) for sector in FIXTURES))
    groups = tuple(
        DirectoryGroup(
            f"demo-{slug}", f"GRP-DEMO-{slug.upper()}", (admin.id,) if unit == DEMO_ORG else ()
        )
        for slug, unit in units
    )
    mappings = tuple(
        GroupMapping(group.display_name, OrgUnitPath(unit))
        for group, (_, unit) in zip(groups, units, strict=True)
    )
    extended = DemoDirectory(replace(source, groups=(*source.groups, *groups)))
    report = build_pack_services(pack).import_directory.execute(
        extended, additional_mappings=mappings
    )
    print(f"Annuaire de démonstration · {report.org_units} UO · {report.users} comptes")


def seed_registers(pack: Path) -> int:
    settings = SqliteSectorSettings(pack / SECTOR_DATABASE)
    registers = SqliteSectorRegisters(settings)
    assigned = settings.read()
    created = 0
    for sector, (prefix, titles) in FIXTURES.items():
        unit = demo_unit(sector)
        if unit not in assigned:
            settings.choose(unit, sector)
        elif assigned[unit] != sector:
            continue
        main, *others = SECTOR_REGISTERS[sector]
        cases = [
            (main, f"DEMO-REG-{prefix}-{index:02d}", stage, title)
            for index, (stage, title) in enumerate(zip(main.etapes, titles, strict=True), start=1)
        ]
        cases += [
            (register, f"DEMO-REG-{register.id.upper()}-{index:02d}", stage, title)
            for register in (*others, *TRANSVERSE_REGISTERS)
            for index, (stage, title) in enumerate(
                zip(register.etapes, EXAMPLES[register.id], strict=False), start=1
            )
        ]
        created += _add_cases(registers, unit, cases)
    return created


def _add_cases(
    registers: SqliteSectorRegisters,
    unit: str,
    cases: list[tuple[SectorRegister, str, RegisterStage, str]],
) -> int:
    created = 0
    for register, reference, stage, title in cases:
        try:
            registers.add(unit, register.id, reference, title, stage.id)
        except RegisterConflictError:
            continue
        created += 1
    return created


def main() -> None:
    pack = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("packs/exemple-groupe")
    if pack.name != "exemple-groupe" or not (pack / "annuaire-demo").is_dir():
        print("Cette commande est réservée au pack local exemple-groupe.", file=sys.stderr)
        raise SystemExit(2)
    import_directory(pack)
    created = seed_registers(pack)
    print(f"Registres de démonstration · {len(FIXTURES)} BU · {created} nouveaux dossiers")


if __name__ == "__main__":
    main()
