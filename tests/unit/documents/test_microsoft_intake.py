"""Contrat minimal de lecture des bibliothèques Graph."""

import json
from email.message import Message
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest

from intendant.documents.infrastructure.microsoft_intake import MicrosoftFiles


def test_graph_releve_une_piece_et_ne_transmet_pas_le_jeton_au_telechargement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    credentials = tmp_path / "secret"
    credentials.write_text("demo")
    settings = {
        "locataire": "00000000-0000-0000-0000-000000000001",
        "application": "00000000-0000-0000-0000-000000000002",
        "secret_fichier": str(credentials),
        "bibliotheque": "b!bibliotheque",
        "dossier": "dossier",
    }
    source = MicrosoftFiles("sharepoint", settings, 20)
    signed_url = "https://demo.sharepoint.com/document"
    redirect_headers = Message()
    redirect_headers["Location"] = signed_url
    opener = Mock()
    opener.open.side_effect = [
        BytesIO(json.dumps({"access_token": "demo"}).encode()),
        BytesIO(
            json.dumps(
                {
                    "value": [
                        {"id": "folder", "folder": {}},
                        {"id": "shortcut", "file": {}, "remoteItem": {}},
                        {"id": "piece", "name": "facture.pdf", "size": 6, "file": {}},
                    ]
                }
            ).encode()
        ),
        HTTPError("https://graph.microsoft.com/content", 302, "Found", redirect_headers, BytesIO()),
        BytesIO(b"%PDF-1"),
    ]
    monkeypatch.setattr(source, "_opener", opener)

    [piece] = source.read()
    assert piece.name == "facture.pdf"
    assert piece.content == b"%PDF-1"
    _, catalogue, content, download = [call.args[0] for call in opener.open.call_args_list]
    assert "/items/dossier/children?" in catalogue.full_url
    assert content.full_url.endswith("/items/piece/content")
    assert download.full_url == signed_url
    assert not download.has_header("Authorization")

    with pytest.raises(OSError, match="Hôte de téléchargement Microsoft inattendu"):
        source._download("https://sharepoint.com.example.test/document")
