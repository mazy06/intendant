"""Étapes des scénarios « Injection du groupe fictif dans les ERP » (S12), avec des ERP en
mémoire : Odoo réel est couvert par la suite de contrat de `ErpInjector`."""

from __future__ import annotations

from pathlib import Path

import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from typer.testing import CliRunner, Result

from intendant.demo.application.inject import ErpInjectionError
from intendant.demo.domain.defect_rates import CATALOG
from intendant.demo.domain.generator import generate
from intendant.demo.domain.injection import EntityLoad, InjectionReport, entity_loads
from intendant.demo.domain.profiles import profile
from intendant.demo.entrypoints.cli import build_demo_cli
from intendant.demo.infrastructure.dataset_reader import JsonFilesDatasetReader
from intendant.demo.infrastructure.files import JsonFilesDatasetWriter
from intendant.demo.public import ErpInjector, GenerateDemoGroup, InjectDemoGroup
from tests.fakes.erp import InMemoryErp

pytestmark = pytest.mark.bdd

scenarios("injection_erp.feature")


class ErpInjoignable:
    name = "injoignable"

    def inject(self, load: EntityLoad) -> InjectionReport:
        raise ErpInjectionError(f"ERP de {load.entity} injoignable")


class Monde:
    def __init__(self, racine: Path) -> None:
        self.racine = racine
        self.dossier = racine / "demo"
        self.loads: tuple[EntityLoad, ...] = ()
        self.erps: dict[str, ErpInjector] = {}
        self.resultats: list[Result] = []

    def injecter(self, dossier: Path) -> None:
        def non_utilise() -> GenerateDemoGroup:
            raise AssertionError("la génération n'est pas en jeu ici")

        cli = build_demo_cli(
            non_utilise, lambda: InjectDemoGroup(JsonFilesDatasetReader(), self.erps)
        )
        self.resultats.append(CliRunner().invoke(cli, ["inject", "--from", str(dossier)]))

    @property
    def resultat(self) -> Result:
        return self.resultats[-1]


@pytest.fixture
def monde(tmp_path: Path) -> Monde:
    return Monde(tmp_path)


@given(parsers.parse('le groupe "{nom}" généré avec la graine {graine:d}'))
def groupe(monde: Monde, nom: str, graine: int) -> None:
    jeu = generate(profile(nom), graine, CATALOG)
    JsonFilesDatasetWriter().write(jeu, (), monde.dossier)  # référentiels et transactions
    monde.loads = entity_loads(jeu)


@given(parsers.parse('un ERP pour "{premiere}" et un ERP pour "{seconde}"'))
def deux_erp(monde: Monde, premiere: str, seconde: str) -> None:
    monde.erps = {premiere: InMemoryErp("odoo"), seconde: InMemoryErp("erpnext")}


@given(parsers.parse('un ERP pour "{entite}" seulement'))
def un_erp(monde: Monde, entite: str) -> None:
    monde.erps = {entite: InMemoryErp("odoo")}


@given(parsers.parse('un ERP injoignable pour "{entite}"'))
def erp_injoignable(monde: Monde, entite: str) -> None:
    monde.erps = {entite: ErpInjoignable()}


@when("on injecte le groupe")
@when("on injecte à nouveau le groupe")
def injecter(monde: Monde) -> None:
    monde.injecter(monde.dossier)


@when(parsers.parse('on injecte le dossier "{nom}"'))
def injecter_dossier(monde: Monde, nom: str) -> None:
    (monde.racine / nom).mkdir()
    monde.injecter(monde.racine / nom)


@then("l'injection réussit")
def reussit(monde: Monde) -> None:
    assert monde.resultat.exit_code == 0, monde.resultat.output


@then(parsers.parse("l'injection échoue avec le code {code:d}"))
def echoue(monde: Monde, code: int) -> None:
    assert monde.resultat.exit_code == code, monde.resultat.output


def _erp(monde: Monde, entite: str) -> InMemoryErp:
    erp = monde.erps[entite]
    assert isinstance(erp, InMemoryErp)
    return erp


@then("chaque ERP contient les fournisseurs, commandes et réceptions de son entité seulement")
def cloisonnes(monde: Monde) -> None:
    for load in monde.loads:
        erp = _erp(monde, load.entity)
        assert erp.suppliers == {s.id for s in load.suppliers}
        assert set(erp.orders) == {p.order_number for p in load.purchases}
        assert set(erp.receipts) == set(erp.orders)


@then("chaque commande porte l'UO qui l'a passée")
def uo(monde: Monde) -> None:
    for load in monde.loads:
        erp = _erp(monde, load.entity)
        for purchase in load.purchases:
            assert erp.orders[purchase.order_number].org_unit == purchase.org_unit
        assert all(u.startswith(load.entity) for u in erp.org_units)


@then("la seconde injection ne crée rien et retrouve tout")
def rejeu(monde: Monde) -> None:
    premiere, seconde = monde.resultats[0].output, monde.resultats[1].output
    assert "créés rien" in seconde, seconde
    assert "créés rien" not in premiere


@then(parsers.parse('la sortie signale que "{entite}" n\'a aucun ERP configuré'))
def sans_erp(monde: Monde, entite: str) -> None:
    assert f"{entite} : aucun ERP configuré" in monde.resultat.output


@then("la sortie invite à relancer l'injection")
def relancer(monde: Monde) -> None:
    assert "Relancez-la pour la reprendre" in monde.resultat.output
