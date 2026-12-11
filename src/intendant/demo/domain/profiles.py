"""Profils de génération (cadrage 12, section 5) et comptes de démonstration fixes."""

from __future__ import annotations

from dataclasses import dataclass

from intendant.demo.domain.defect_rates import CATALOG, DefectRates

ALL_STAFF = "GRP-TOUS-SALARIES"
DOMAIN = "exemple-industries.test"


class UnknownProfileError(ValueError):
    pass


@dataclass(frozen=True)
class UnitSpec:
    """Part des salariés (pour mille) rattachés à une UO ; `org_unit` vide : siège sans UO."""

    org_unit: str | None
    groups: tuple[str, ...]
    share_permille: int
    language: str


@dataclass(frozen=True)
class EntitySpec:
    """Entité juridique : `purchases` achats (commande, réception, facture) par an."""

    path: str
    country: str
    legal_name: str
    suppliers: int
    customers: int
    purchases: int


@dataclass(frozen=True)
class Persona:
    id: str
    given_name: str
    family_name: str
    language: str
    active: bool
    groups: tuple[str, ...]
    user_name: str | None = None


@dataclass(frozen=True)
class Profile:
    name: str
    employees: int
    inactive_permille: int
    units: tuple[UnitSpec, ...]
    entities: tuple[EntitySpec, ...]
    products: int
    group_units: tuple[tuple[str, str], ...]
    """Groupe de l'annuaire → UO : vérité terrain, identique au `directory.yaml` du pack."""
    personas: tuple[Persona, ...] = ()
    defects: DefectRates = CATALOG
    """Proportions des défauts volontaires, surchargeables à la génération."""

    def org_units_of(self, entity: EntitySpec) -> tuple[str, ...]:
        """UO opérationnelles du profil qui passent les commandes pour l'entité."""
        paths = {unit.org_unit for unit in self.units if unit.org_unit is not None}
        return tuple(
            sorted(p for p in paths if p == entity.path or p.startswith(f"{entity.path}/"))
        )

    @property
    def group_names(self) -> tuple[str, ...]:
        names = [g for unit in self.units for g in unit.groups]
        names += [g for persona in self.personas for g in persona.groups]
        return tuple(dict.fromkeys([*names, ALL_STAFF]))


# Comptes de démonstration existants (S3, S8, royaume Keycloak) : conservés tels quels.
_PERSONAS = (
    Persona(
        id="u-001",
        given_name="Alice",
        family_name="Martin",
        language="fr",
        active=True,
        groups=("GRP-FR-SERVICES", "GRP-FR-COMPTA", ALL_STAFF),
    ),
    Persona(
        id="u-002",
        given_name="Bruno",
        family_name="Petit",
        language="fr",
        active=True,
        groups=("GRP-FR-SERVICES", "GRP-FR-EQUIPEMENTS", ALL_STAFF),
    ),
    Persona(
        id="u-003",
        given_name="Clara",
        family_name="Weber",
        language="de",
        active=True,
        groups=("GRP-DE-EQUIPEMENTS", ALL_STAFF),
    ),
    Persona(
        id="u-004",
        given_name="David",
        family_name="Roux",
        language="fr",
        active=False,
        groups=("GRP-FR-EQUIPEMENTS", ALL_STAFF),
    ),
    Persona(
        id="u-005",
        given_name="Emma",
        family_name="Klein",
        language="de",
        active=True,
        groups=(ALL_STAFF,),
    ),
    Persona(
        id="u-admin-local",
        given_name="Admin",
        family_name="Local",
        language="fr",
        active=True,
        groups=("GRP-ADMIN-LOCAL-FR", "GRP-ADMIN-LOCAL-DE"),
        user_name="admin@intendant.test",
    ),
)

PROFILES: dict[str, Profile] = {
    "eti-standard": Profile(
        name="eti-standard",
        employees=1500,
        inactive_permille=30,
        units=(
            UnitSpec("exemple-france/bu-equipements", ("GRP-FR-EQUIPEMENTS",), 420, "fr"),
            UnitSpec("exemple-france/bu-services", ("GRP-FR-SERVICES",), 130, "fr"),
            UnitSpec(
                "exemple-france/bu-services/comptabilite",
                ("GRP-FR-SERVICES", "GRP-FR-COMPTA"),
                30,
                "fr",
            ),
            UnitSpec("exemple-deutschland/bu-equipements", ("GRP-DE-EQUIPEMENTS",), 320, "de"),
            UnitSpec(None, (), 100, "fr"),
        ),
        entities=(
            EntitySpec(
                "exemple-france",
                "FR",
                legal_name="Exemple France SAS",
                suppliers=120,
                customers=90,
                purchases=170,
            ),
            EntitySpec(
                "exemple-deutschland",
                "DE",
                legal_name="Exemple Deutschland GmbH",
                suppliers=80,
                customers=60,
                purchases=115,
            ),
        ),
        products=80,
        group_units=(
            ("GRP-FR-SERVICES", "exemple-france/bu-services"),
            ("GRP-FR-COMPTA", "exemple-france/bu-services/comptabilite"),
            ("GRP-FR-EQUIPEMENTS", "exemple-france/bu-equipements"),
            ("GRP-DE-EQUIPEMENTS", "exemple-deutschland/bu-equipements"),
            ("GRP-ADMIN-LOCAL-FR", "exemple-france"),
            ("GRP-ADMIN-LOCAL-DE", "exemple-deutschland"),
        ),
        personas=_PERSONAS,
    ),
    "petite-pme": Profile(
        name="petite-pme",
        employees=40,
        inactive_permille=30,
        units=(UnitSpec("exemple-pme", ("GRP-PME",), 900, "fr"), UnitSpec(None, (), 100, "fr")),
        entities=(
            EntitySpec(
                "exemple-pme",
                "FR",
                legal_name="Exemple PME SARL",
                suppliers=25,
                customers=20,
                purchases=20,
            ),
        ),
        products=30,
        group_units=(("GRP-PME", "exemple-pme"),),
    ),
}


def profile(name: str) -> Profile:
    try:
        return PROFILES[name]
    except KeyError:
        known = ", ".join(sorted(PROFILES))
        raise UnknownProfileError(f"profil inconnu « {name} » ; profils : {known}") from None
