"""Catalogue des activités métier par secteur."""

import pytest

from intendant.organisation.domain.sectors import (
    COMMON_MODULES,
    REGISTERS,
    SECTOR_MODULES,
    SECTOR_REGISTERS,
    TRANSVERSE_MODULES,
    TRANSVERSE_REGISTERS,
    effective_sector,
)

MIN_ACTIVITIES = 3
MIN_STAGES = 3


def test_chaque_secteur_propose_plusieurs_activites_metier() -> None:
    for sector, registers in SECTOR_REGISTERS.items():
        assert len(registers) >= MIN_ACTIVITIES, sector
        for register in registers:
            assert len(register.etapes) >= MIN_STAGES, register.id
            assert len({stage.id for stage in register.etapes}) == len(register.etapes)
            assert register.libelle
            assert register.description


def test_une_activite_appartient_a_un_seul_secteur() -> None:
    ids = [register.id for registers in SECTOR_REGISTERS.values() for register in registers]
    assert len(ids) == len(set(ids)) == len(REGISTERS) - len(TRANSVERSE_REGISTERS)
    assert not set(ids) & set(COMMON_MODULES)


@pytest.mark.parametrize(
    ("sector", "activities"),
    [
        ("assurance", {"devis", "polices", "attestations", "soumissions", "sinistres"}),
        ("approvisionnement", {"stocks", "livraisons", "douane", "fournisseurs"}),
        ("agences-services", {"demandes-clients", "missions-clients", "rapports-clients"}),
        ("finance", {"clotures-financieres", "rapprochements", "conformite", "fonds"}),
    ],
)
def test_les_activites_reprennent_les_metiers_du_secteur(sector: str, activities: set[str]) -> None:
    assert activities <= {register.id for register in SECTOR_REGISTERS[sector]}


def test_les_modules_d_une_unite_suivent_les_activites_de_son_secteur() -> None:
    unit = effective_sector("exemple-france", {"": "assurance"})
    assert unit.modules == SECTOR_MODULES["assurance"]
    assert unit.modules[: len(COMMON_MODULES)] == COMMON_MODULES
    assert unit.modules[len(COMMON_MODULES)] == "sinistres"
    assert set(unit.modules[len(COMMON_MODULES) :]) == {r.id for r in SECTOR_REGISTERS["assurance"]}


def test_les_fonctions_transverses_sont_ouvertes_a_toutes_les_unites() -> None:
    assert {register.libelle for register in TRANSVERSE_REGISTERS} == {
        "Facturation",
        "Ressources humaines",
        "Systèmes d'information",
        "Juridique",
        "Achats indirects",
    }
    for register in TRANSVERSE_REGISTERS:
        assert len(register.etapes) >= MIN_STAGES, register.id
        assert REGISTERS[register.id] == register
    without_sector = effective_sector("exemple-france", {})
    with_sector = effective_sector("exemple-france", {"": "btp"})
    for unit in (without_sector, with_sector):
        assert set(TRANSVERSE_MODULES) <= set(unit.modules)
    assert set(TRANSVERSE_MODULES) <= set(COMMON_MODULES)
