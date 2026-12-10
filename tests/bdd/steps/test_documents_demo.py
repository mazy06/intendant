"""Étapes des scénarios « Documents d'achat fictifs avec vérité terrain » (S10)."""

from __future__ import annotations

import io
import json
from collections import defaultdict
from functools import cached_property
from pathlib import Path
from typing import Any

import pytest
from facturx import get_xml_from_pdf, xml_check_xsd
from lxml import etree
from pypdf import PdfReader
from pytest_bdd import given, parsers, scenarios, then
from typer.testing import CliRunner

from morphic.bootstrap.cli import app

pytestmark = pytest.mark.bdd

scenarios("documents_demo.feature")

_GENERATIONS: dict[tuple[str, int], Path] = {}
_TOLERANCE = 0.5


class Groupe:
    """Sortie d'une génération, lue une seule fois pour tous les scénarios."""

    def __init__(self, dossier: Path) -> None:
        self.dossier = dossier

    def jsonl(self, relatif: str) -> list[dict[str, Any]]:
        lignes = (self.dossier / relatif).read_text(encoding="utf-8").splitlines()
        return [json.loads(ligne) for ligne in lignes]

    @cached_property
    def achats(self) -> list[dict[str, Any]]:
        return self.jsonl("transactions/achats.jsonl")

    @cached_property
    def documents(self) -> list[dict[str, Any]]:
        return self.jsonl("verite-terrain/documents.jsonl")

    @cached_property
    def evaluation(self) -> list[dict[str, Any]]:
        return self.jsonl("evaluation/produit-a.jsonl")

    def factures(self, *formats: str) -> list[dict[str, Any]]:
        return [d for d in self.documents if d["type"] != "commande" and d["format"] in formats]


@pytest.fixture(scope="session")
def generations(tmp_path_factory: pytest.TempPathFactory) -> dict[tuple[str, int], Path]:
    _GENERATIONS.clear()
    _GENERATIONS[("racine", 0)] = tmp_path_factory.mktemp("documents-demo")
    return _GENERATIONS


@given(
    parsers.parse('le groupe "{profil}" généré avec la graine {graine:d}'),
    target_fixture="groupe",
)
def groupe_genere(generations: dict[tuple[str, int], Path], profil: str, graine: int) -> Groupe:
    if (profil, graine) not in generations:
        sortie = generations[("racine", 0)] / f"{profil}-{graine}"
        arguments = ["--profile", profil, "--seed", str(graine), "--out", str(sortie)]
        resultat = CliRunner().invoke(app, ["demo", "generate", *arguments])
        assert resultat.exit_code == 0, resultat.output
        generations[(profil, graine)] = sortie
    return Groupe(generations[(profil, graine)])


@then("chaque facture référence une commande et la réception de cette commande")
def factures_liees(groupe: Groupe) -> None:
    for achat in groupe.achats:
        assert achat["facture"]["commande"] == achat["commande"]["numero"]
        assert achat["reception"]["commande"] == achat["commande"]["numero"]


@then("chaque avoir référence une facture du même fournisseur")
def avoirs_lies(groupe: Groupe) -> None:
    factures = {(a["fournisseur"], a["facture"]["numero"]) for a in groupe.achats}
    avoirs = [a for a in groupe.achats if a["avoir"]]
    assert avoirs
    for achat in avoirs:
        assert (achat["fournisseur"], achat["avoir"]["facture"]) in factures


@then("la facture porte les quantités reçues")
def quantites_recues(groupe: Groupe) -> None:
    partielles = 0
    for achat in groupe.achats:
        recues = [ligne["recue"] for ligne in achat["reception"]["lignes"]]
        assert [ligne["quantite"] for ligne in achat["facture"]["lignes"]] == recues
        commandees = [ligne["quantite"] for ligne in achat["commande"]["lignes"]]
        partielles += recues != commandees
    assert partielles > 0


@then(
    parsers.parse(
        "le groupe compte entre {minimum:d} et {maximum:d} documents, en français et en allemand"
    )
)
def volume(groupe: Groupe, minimum: int, maximum: int) -> None:
    assert minimum <= len(groupe.documents) <= maximum
    assert {d["langue"] for d in groupe.documents} == {"fr", "de"}
    manifeste = json.loads((groupe.dossier / "MANIFEST.json").read_text(encoding="utf-8"))
    assert manifeste["volumes"]["documents"] == len(groupe.documents)


def _textes_positionnes(pdf: bytes) -> dict[int, list[tuple[str, float, float]]]:
    """Textes dessinés par page avec leur origine (x, ligne de base en haut-gauche)."""
    textes: dict[int, list[tuple[str, float, float]]] = defaultdict(list)
    for numero, page in enumerate(PdfReader(io.BytesIO(pdf)).pages, start=1):
        hauteur = float(page.mediabox.height)

        def visiteur(
            texte: str,
            cm: list[float],
            tm: list[float],
            _police: object,
            _taille: object,
            numero: int = numero,
            hauteur: float = hauteur,
        ) -> None:
            if texte.strip():
                x = cm[0] * tm[4] + cm[2] * tm[5] + cm[4]
                y = cm[1] * tm[4] + cm[3] * tm[5] + cm[5]
                textes[numero].append((texte.strip(), x, hauteur - y))

        page.extract_text(visitor_text=visiteur)
    return textes


@then("le texte de chaque champ se trouve dans sa boîte, sur sa page, pour chaque document")
def champs_positionnes(groupe: Groupe) -> None:
    for document in groupe.documents:
        textes = _textes_positionnes((groupe.dossier / document["fichier"]).read_bytes())
        for champ in document["champs"]:
            x0, haut, _x1, bas = champ["boite"]
            assert any(
                texte == champ["texte"]
                and abs(x - x0) <= _TOLERANCE
                and haut - _TOLERANCE <= ligne <= bas + _TOLERANCE
                for texte, x, ligne in textes[champ["page"]]
            ), f"{document['fichier']} : {champ['nom']} introuvable à sa position"


@then("au moins une facture compte deux pages avec des champs positionnés sur la page 2")
def deux_pages(groupe: Groupe) -> None:
    longues = [
        d
        for d in groupe.documents
        if d["type"] == "facture" and any(c["page"] == 2 for c in d["champs"])
    ]
    assert longues
    pdf = (groupe.dossier / longues[0]["fichier"]).read_bytes()
    assert len(PdfReader(io.BytesIO(pdf)).pages) >= 2


@then(parsers.parse("chaque langue utilise {nombre:d} mises en page"))
def mises_en_page(groupe: Groupe, nombre: int) -> None:
    for langue in ("fr", "de"):
        utilisees = {
            d["mise_en_page"]
            for d in groupe.documents
            if d["langue"] == langue and d["type"] != "commande"
        }
        assert len(utilisees) == nombre


@then("un fournisseur garde toujours la même mise en page")
def mise_en_page_constante(groupe: Groupe) -> None:
    par_fournisseur: dict[str, set[str]] = defaultdict(set)
    for document in groupe.documents:
        if document["type"] != "commande":
            fournisseur = Path(document["fichier"]).name.split("_", 1)[0]
            par_fournisseur[fournisseur].add(document["mise_en_page"])
    assert all(len(mises) == 1 for mises in par_fournisseur.values())


@then(
    parsers.parse(
        'les factures françaises existent en "{francais}" et les allemandes en "{allemand}"'
    )
)
def formats_par_pays(groupe: Groupe, francais: str, allemand: str) -> None:
    for langue, attendus in (("fr", francais), ("de", allemand)):
        formats = {
            d["format"]
            for d in groupe.documents
            if d["langue"] == langue and d["type"] != "commande"
        }
        assert formats - {"pdf"} == set(attendus.split(", "))


def _xml(groupe: Groupe, document: dict[str, Any]) -> bytes:
    if document["xml"]:
        return (groupe.dossier / document["xml"]).read_bytes()
    _nom, xml = get_xml_from_pdf((groupe.dossier / document["fichier"]).read_bytes())
    return bytes(xml)


@then("chaque fichier électronique est valide selon son schéma XSD")
def xsd_valides(groupe: Groupe) -> None:
    electroniques = groupe.factures("factur-x", "cii", "ubl", "xrechnung")
    assert electroniques
    for document in electroniques:
        xml = _xml(groupe, document)
        flavor = "factur-x" if document["format"] in ("factur-x", "cii") else "ubl-2.1"
        assert xml_check_xsd(xml, flavor=flavor, level="en16931")


def _premier(arbre: etree._Element, *chemins: str) -> str:
    for chemin in chemins:
        trouves = arbre.xpath(chemin)
        if trouves:
            return str(trouves[0].text)
    raise AssertionError(f"aucun de {chemins}")


def _valeurs(document: dict[str, Any]) -> dict[str, str]:
    return {c["nom"]: c["valeur"] for c in document["champs"]}


@then("les numéros et montants des fichiers électroniques sont ceux de la vérité terrain")
def valeurs_electroniques(groupe: Groupe) -> None:
    for document in groupe.factures("factur-x", "cii", "ubl", "xrechnung"):
        arbre = etree.fromstring(_xml(groupe, document))
        attendu = _valeurs(document)
        numero = _premier(
            arbre,
            "/*/*[local-name()='ID']",
            "//*[local-name()='ExchangedDocument']/*[local-name()='ID']",
        )
        total = _premier(
            arbre,
            "//*[local-name()='TaxInclusiveAmount']",
            "//*[local-name()='GrandTotalAmount']",
        )
        assert numero == attendu["numero"]
        assert total == attendu["total_ttc"]


@then("chaque Factur-X contient un XML CII de même numéro et même total")
def facturx_embarque(groupe: Groupe) -> None:
    facturx = groupe.factures("factur-x")
    assert facturx
    for document in facturx:
        arbre = etree.fromstring(_xml(groupe, document))
        assert etree.QName(arbre).localname == "CrossIndustryInvoice"
        attendu = _valeurs(document)
        assert (
            _premier(arbre, "//*[local-name()='ExchangedDocument']/*[local-name()='ID']")
            == (attendu["numero"])
        )
        assert _premier(arbre, "//*[local-name()='GrandTotalAmount']") == attendu["total_ttc"]


@then("le jeu d'évaluation liste chaque facture et chaque avoir avec ses valeurs attendues")
def jeu_evaluation(groupe: Groupe) -> None:
    attendus = {d["fichier"]: _valeurs(d) for d in groupe.documents if d["type"] != "commande"}
    assert {c["fichier"]: c["attendu"] for c in groupe.evaluation} == attendus
    assert {c["type"] for c in groupe.evaluation} == {"facture", "avoir"}


@then("chaque fichier cité par le jeu d'évaluation existe")
def fichiers_existent(groupe: Groupe) -> None:
    for cas in groupe.evaluation:
        assert (groupe.dossier / cas["fichier"]).is_file()
        if cas["xml"]:
            assert (groupe.dossier / cas["xml"]).is_file()
