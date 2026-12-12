"""Catalogue des activités métier par secteur."""

import pytest

from intendant.organisation.domain.sectors import (
    COMMON_MODULES,
    REGISTERS,
    SECTOR_MODULES,
    SECTOR_REGISTERS,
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
    assert len(ids) == len(set(ids)) == len(REGISTERS)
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
