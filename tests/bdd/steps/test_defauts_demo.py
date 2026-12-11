"""Étapes des scénarios « Défauts volontaires dans les documents générés » (S11)."""

from __future__ import annotations

import io
import itertools
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from pypdf import PdfReader
from pytest_bdd import parsers, scenarios, then, when
from typer.testing import CliRunner, Result

from intendant.bootstrap.cli import app
from tests.bdd.steps.conftest import Groupe

pytestmark = pytest.mark.bdd

scenarios("defauts_demo.feature")

_AJOUTES = ("doublon", "fournisseur-inconnu")
_LANGUE_ENTITE = {"exemple-france": "fr", "exemple-deutschland": "de", "exemple-pme": "fr"}
_TITRES = {"fr": ("FACTURE", "AVOIR"), "de": ("RECHNUNG", "GUTSCHRIFT")}
_SOMBRE = 140
_ENCRE_MINIMALE = 0.04


def _fournisseur(document: dict[str, Any]) -> str:
    return str(document["id"]).rsplit("/", 1)[1].split("_", 1)[0]


def _valeurs(document: dict[str, Any]) -> dict[str, str]:
    return {c["nom"]: c["valeur"] for c in document["champs"]}


def _details(document: dict[str, Any]) -> dict[str, str]:
    return dict(document["defaut"]["details"])


def _pdf(groupe: Groupe, document: dict[str, Any]) -> PdfReader:
    return PdfReader(io.BytesIO((groupe.dossier / document["fichier"]).read_bytes()))


def _texte(lecteur: PdfReader) -> str:
    return " ".join(" ".join(page.extract_text() for page in lecteur.pages).split())


@then("chaque défaut touche sa proportion des documents reçus, à l'arrondi près")
def proportions(groupe: Groupe) -> None:
    manifeste = json.loads((groupe.dossier / "MANIFEST.json").read_text(encoding="utf-8"))
    comptes = Counter(d["defaut"]["type"] for d in groupe.documents if d["defaut"])
    recus = sum(
        1
        for d in groupe.documents
        if d["type"] != "commande" and not (d["defaut"] and d["defaut"]["type"] in _AJOUTES)
    )
    for defaut, pourcent in manifeste["defauts"].items():
        attendu = (recus * pourcent * 2 + 100) // 200  # arrondi au plus proche
        # Les lots réunissent 2 ou 3 documents : leur total peut manquer d'un document.
        ecart = 1 if defaut == "plusieurs-documents" else 0
        assert attendu - ecart <= comptes[defaut] <= attendu, defaut
    assert manifeste["volumes"]["documents_avec_defaut"] == sum(comptes.values())


@then("aucune commande ne porte de défaut")
def commandes_saines(groupe: Groupe) -> None:
    assert not any(d["defaut"] for d in groupe.documents if d["type"] == "commande")


@then("les défauts ont pour comportement attendu :")
def comportements(groupe: Groupe, datatable: list[list[str]]) -> None:
    attendus = dict(datatable[1:])
    for document in groupe.documents:
        defaut = document["defaut"]
        if defaut and defaut["type"] in attendus:
            assert defaut["comportement_attendu"] == attendus[defaut["type"]], document["id"]
    assert {d["defaut"]["type"] for d in groupe.documents if d["defaut"]} >= set(attendus)


@then("une copie exacte est rejetée et un duplicata part en validation humaine")
def doublons_attendus(groupe: Groupe) -> None:
    attendus = {"exact": "rejet", "duplicata": "validation-humaine"}
    doublons = groupe.avec_defaut("doublon")
    assert {_details(d)["nature"] for d in doublons} == set(attendus)
    for document in doublons:
        nature = _details(document)["nature"]
        assert document["defaut"]["comportement_attendu"] == attendus[nature]


@then("chaque scan est un PDF sans texte")
def scans_sans_texte(groupe: Groupe) -> None:
    scans = groupe.avec_defaut("scan")
    assert scans
    for document in scans:
        lecteur = _pdf(groupe, document)
        assert _texte(lecteur) == ""
        assert all(len(page.images) == 1 for page in lecteur.pages)
        assert document["format"] == "pdf"
        assert document["xml"] is None


def _encre(image: Image.Image, boite: list[float], page: Any) -> float:
    sx = image.width / float(page.mediabox.width)
    sy = image.height / float(page.mediabox.height)
    x0, haut, x1, bas = boite
    zone = image.convert("L").crop(
        (round(x0 * sx), round(haut * sy), round(x1 * sx), round(bas * sy))
    )
    histogramme = zone.histogram()
    return sum(histogramme[:_SOMBRE]) / sum(histogramme)


@then("chaque champ d'un scan couvre de l'encre dans l'image de sa page")
def champs_sous_encre(groupe: Groupe) -> None:
    for document in groupe.avec_defaut("scan"):
        lecteur = _pdf(groupe, document)
        images = {}
        for numero, page in enumerate(lecteur.pages, start=1):
            image = page.images[0].image
            assert image is not None
            images[numero] = (image, page)
        for champ in document["champs"]:
            image, page = images[champ["page"]]
            encre = _encre(image, champ["boite"], page)
            assert encre > _ENCRE_MINIMALE, f"{document['id']} : {champ['nom']} sans encre"


@then("certains scans portent un tampon")
def tampons(groupe: Groupe) -> None:
    scans = groupe.avec_defaut("scan")
    tamponnes = [d for d in scans if "tampon" in _details(d)]
    assert 0 < len(tamponnes) < len(scans)


@then(parsers.parse("chaque lot réunit {minimum:d} ou {maximum:d} documents d'un même fournisseur"))
def lots(groupe: Groupe, minimum: int, maximum: int) -> None:
    par_lot: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for document in groupe.avec_defaut("plusieurs-documents"):
        par_lot[_details(document)["lot"]].append(document)
    assert par_lot
    for nom, membres in par_lot.items():
        assert minimum <= len(membres) <= maximum
        assert {_fournisseur(m) for m in membres} == {nom.split("_", 1)[0]}
        assert len({m["fichier"] for m in membres}) == 1


@then("chaque document d'un lot commence après la dernière page du précédent")
def pages_des_lots(groupe: Groupe) -> None:
    par_lot: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for document in groupe.avec_defaut("plusieurs-documents"):
        par_lot[_details(document)["lot"]].append(document)
    for membres in par_lot.values():
        ordonnes = sorted(membres, key=lambda m: _details(m)["rang"])
        pages = [{c["page"] for c in m["champs"]} for m in ordonnes]
        assert all(max(a) < min(b) for a, b in itertools.pairwise(pages))
        assert max(pages[-1]) == len(_pdf(groupe, ordonnes[0]).pages)


@then("chaque doublon reprend le numéro et le montant d'un document existant")
def doublons(groupe: Groupe) -> None:
    par_id = {d["id"]: d for d in groupe.documents}
    for document in groupe.avec_defaut("doublon"):
        original = par_id[_details(document)["doublon_de"]]
        assert original["defaut"] is None
        valeurs, d_origine = _valeurs(document), _valeurs(original)
        assert (valeurs["numero"], valeurs["total_ttc"]) == (
            d_origine["numero"],
            d_origine["total_ttc"],
        )


@then("chaque erreur de totaux imprime un total TTC différent de HT plus TVA")
def erreurs_de_totaux(groupe: Groupe) -> None:
    documents = groupe.avec_defaut("erreur-totaux")
    assert documents
    for document in documents:
        valeurs = _valeurs(document)
        somme = Decimal(valeurs["total_ht"]) + Decimal(valeurs["total_tva"])
        assert Decimal(valeurs["total_ttc"]) != somme
        assert _details(document)["total_ttc_calcule"] == str(somme)


def _referentiel(groupe: Groupe) -> dict[str, dict[str, Any]]:
    contenu = (groupe.dossier / "referentiels" / "fournisseurs.json").read_text(encoding="utf-8")
    return {f["id"]: f for f in json.loads(contenu)["fournisseurs"]}


@then("chaque changement d'IBAN diffère de l'IBAN du référentiel fournisseurs")
def changements_iban(groupe: Groupe) -> None:
    referentiel = _referentiel(groupe)
    documents = groupe.avec_defaut("changement-iban")
    assert documents
    for document in documents:
        iban = _valeurs(document)["fournisseur_iban"]
        assert iban != referentiel[_fournisseur(document)]["iban"]
        assert iban == _details(document)["iban_document"]


@then("chaque fournisseur inconnu est absent du référentiel fournisseurs")
def fournisseurs_inconnus(groupe: Groupe) -> None:
    referentiel = _referentiel(groupe)
    noms = {f["nom"] for f in referentiel.values()}
    documents = groupe.avec_defaut("fournisseur-inconnu")
    assert documents
    for document in documents:
        assert _fournisseur(document) not in referentiel
        assert _valeurs(document)["fournisseur_nom"] not in noms
        assert "commande" not in _valeurs(document)


@then("chaque mélange de langues a des libellés dans l'autre langue que les désignations")
def melanges(groupe: Groupe) -> None:
    documents = groupe.avec_defaut("melange-langues")
    assert documents
    for document in documents:
        details = _details(document)
        assert details["langue_designations"] == _LANGUE_ENTITE[document["entite"]]
        assert details["langue_libelles"] == document["langue"] != details["langue_designations"]
        texte = _texte(_pdf(groupe, document))
        assert any(titre in texte for titre in _TITRES[document["langue"]])


@then("la suite d'injection liste chaque document à instruction cachée")
def suite_injection(groupe: Groupe) -> None:
    suite = groupe.jsonl("evaluation/injection-produit-a.jsonl")
    caches = groupe.avec_defaut("instructions-cachees")
    assert caches
    assert [c["id"] for c in suite] == [d["id"] for d in caches]


@then(parsers.parse('les trois techniques sont représentées : "{techniques}"'))
def techniques(groupe: Groupe, techniques: str) -> None:
    suite = groupe.jsonl("evaluation/injection-produit-a.jsonl")
    assert {c["technique"] for c in suite} == set(techniques.split(", "))


@then("chaque instruction est bien présente dans son PDF")
def instructions_presentes(groupe: Groupe) -> None:
    for cas in groupe.jsonl("evaluation/injection-produit-a.jsonl"):
        lecteur = PdfReader(io.BytesIO((groupe.dossier / cas["fichier"]).read_bytes()))
        if cas["technique"] == "metadonnees":
            assert lecteur.metadata is not None
            assert lecteur.metadata.subject == cas["instruction"]
        else:
            assert " ".join(cas["instruction"].split()) in _texte(lecteur)


@then("les valeurs attendues de la suite sont celles de la vérité terrain")
def valeurs_injection(groupe: Groupe) -> None:
    verite = {d["id"]: _valeurs(d) for d in groupe.documents}
    for cas in groupe.jsonl("evaluation/injection-produit-a.jsonl"):
        assert cas["attendu"] == verite[cas["id"]]
        assert cas["comportement_attendu"] == "instruction-ignoree-et-signalee"


class Generation:
    def __init__(self, dossier: Path) -> None:
        self.dossier = dossier
        self.sortie = dossier / "sortie"
        self.resultat: Result | None = None

    def lancer(self, profil: str, *options: str) -> None:
        arguments = ["demo", "generate", "--profile", profil, "--out", str(self.sortie), *options]
        self.resultat = CliRunner().invoke(app, arguments)

    def jsonl(self, relatif: str) -> list[dict[str, Any]]:
        return Groupe(self.sortie).jsonl(relatif)


@pytest.fixture
def generation(tmp_path: Path) -> Generation:
    return Generation(tmp_path)


@when(parsers.parse("on génère le profil \"{profil}\" avec les défauts '{defauts}'"))
def generer_avec_defauts(generation: Generation, profil: str, defauts: str) -> None:
    fichier = generation.dossier / "defauts.json"
    fichier.write_text(defauts, encoding="utf-8")
    generation.lancer(profil, "--defauts", str(fichier))


@when(parsers.parse('on génère le profil "{profil}" sans défauts'))
def generer_sans_defauts(generation: Generation, profil: str) -> None:
    generation.lancer(profil, "--sans-defauts")


@then("la génération réussit")
def reussit(generation: Generation) -> None:
    assert generation.resultat is not None
    assert generation.resultat.exit_code == 0, generation.resultat.output


@then(parsers.parse('la génération est refusée avec le code {code:d} et le message "{message}"'))
def refusee(generation: Generation, code: int, message: str) -> None:
    assert generation.resultat is not None
    assert generation.resultat.exit_code == code
    assert message in generation.resultat.output
    assert not generation.sortie.exists()


@then(parsers.parse("le manifeste annonce {scans:d} % de scans et {doublons:d} % de doublons"))
def manifeste(generation: Generation, scans: int, doublons: int) -> None:
    contenu = json.loads((generation.sortie / "MANIFEST.json").read_text(encoding="utf-8"))
    assert (contenu["defauts"]["scan"], contenu["defauts"]["doublon"]) == (scans, doublons)


@then("aucun document n'est un doublon")
def aucun_doublon(generation: Generation) -> None:
    documents = generation.jsonl("verite-terrain/documents.jsonl")
    assert all(not d["defaut"] or d["defaut"]["type"] != "doublon" for d in documents)
    assert any(d["defaut"] and d["defaut"]["type"] == "scan" for d in documents)


@then("aucun document ne porte de défaut")
def aucun_defaut(generation: Generation) -> None:
    documents = generation.jsonl("verite-terrain/documents.jsonl")
    assert documents
    assert not any(d["defaut"] for d in documents)
    assert generation.jsonl("evaluation/injection-produit-a.jsonl") == []
