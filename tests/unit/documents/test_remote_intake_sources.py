import json
import stat
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from intendant.documents.application.intake import IntakeChoice
from intendant.documents.infrastructure import remote_sources
from intendant.documents.infrastructure.intake_selection import IntakeSelection


def test_profiles_are_scoped_and_selection_persists(tmp_path: Path) -> None:
    profiles = tmp_path / "profiles.json"
    profiles.write_text(
        json.dumps(
            [
                {
                    "uo": "fr/services",
                    "id": "drive-fr",
                    "nom": "Factures France",
                    "type": "google-drive",
                    "connexion": {"dossier": "drive-folder", "identifiants": "/run/secret.json"},
                }
            ]
        )
    )
    path = tmp_path / "source.sqlite"
    preferences = IntakeSelection(path, str(profiles))
    choice = IntakeChoice("google-drive", "drive-fr")
    assert preferences.profiles("fr/recherche") == []
    with pytest.raises(ValueError, match="Connexion indisponible"):
        preferences.choose("fr/recherche", choice)
    preferences.choose("fr/services", choice)
    reloaded = IntakeSelection(path, str(profiles))
    assert reloaded.read("fr/services") == choice
    assert reloaded.read("fr/recherche") is None
    source = reloaded.selected_source("fr/services")
    assert source is not None
    assert source.settings["dossier"] == "drive-folder"
    assert reloaded.profiles("fr/services")[0].nom == "Factures France"


def test_drive_scans_child_pages_and_bounds_contents(monkeypatch: pytest.MonkeyPatch) -> None:
    credentials = SimpleNamespace(valid=True)
    oauth = SimpleNamespace(
        Credentials=SimpleNamespace(
            from_service_account_file=Mock(return_value=credentials),
        )
    )
    monkeypatch.setattr(remote_sources, "import_module", lambda _: oauth)
    calls = []

    def fetch(
        _self: remote_sources.DriveFiles, endpoint: str, params: dict[str, str], limit: int
    ) -> bytes:
        calls.append((endpoint, dict(params), limit))
        if endpoint == "files":
            if "pageToken" not in params:
                return json.dumps(
                    {
                        "nextPageToken": "next",
                        "files": [
                            {"mimeType": "application/vnd.google-apps.shortcut", "id": "skip"},
                            {
                                "mimeType": "application/pdf",
                                "id": "too-large",
                                "name": "grand.pdf",
                                "size": "30",
                            },
                        ],
                    }
                ).encode()
            return json.dumps(
                {
                    "files": [
                        {
                            "mimeType": "application/pdf",
                            "id": "invoice",
                            "name": "facture.pdf",
                            "size": "3",
                        },
                    ]
                }
            ).encode()
        return b"pdf"

    monkeypatch.setattr(remote_sources.DriveFiles, "_get", fetch)
    source = remote_sources.DriveFiles(
        "drive", {"identifiants": "test.json", "dossier": "folder"}, 12
    )
    oversized, accepted = list(source.read())
    assert oversized.content == b""
    assert oversized.size == 30
    assert accepted.content == b"pdf"
    assert calls[-1] == ("files/invoice", {"alt": "media", "supportsAllDrives": "true"}, 12)
    assert "'folder' in parents" in calls[0][1]["q"]


def test_sftp_checks_host_key_and_does_not_read_links(monkeypatch: pytest.MonkeyPatch) -> None:
    ssh, remote = Mock(), Mock()
    ssh.open_sftp.return_value = remote
    remote.listdir_iter.return_value = [
        SimpleNamespace(filename="lien", st_mode=stat.S_IFLNK),
        SimpleNamespace(filename="facture.xml", st_mode=stat.S_IFREG),
    ]
    remote.open.return_value = BytesIO(b"<x/>")
    policy = object()
    monkeypatch.setattr(
        remote_sources,
        "import_module",
        lambda _: SimpleNamespace(
            SSHClient=lambda: ssh,
            RejectPolicy=lambda: policy,
        ),
    )
    source = remote_sources.SftpFiles(
        "serveur",
        {
            "hote": "demo.test",
            "utilisateur": "intendant",
            "dossier": "/factures",
            "known_hosts": "trusted_hosts",
            "cle_privee": "private_key",
        },
        64,
    )
    [file] = source.read()
    assert file.content == b"<x/>"
    ssh.load_host_keys.assert_called_once_with("trusted_hosts")
    ssh.set_missing_host_key_policy.assert_called_once_with(policy)
    remote.open.assert_called_once_with("/factures/facture.xml", "rb")
    source.close()
    ssh.close.assert_called_once()


def test_sftp_browse_and_sync_use_the_same_scoped_subfolder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    profiles = tmp_path / "profiles.json"
    profiles.write_text(
        json.dumps(
            [
                {
                    "uo": "fr/services",
                    "id": "depot-ssh",
                    "nom": "Serveur France",
                    "type": "sftp",
                    "connexion": {"dossier": "/inbox"},
                }
            ]
        )
    )
    ssh, remote = Mock(), Mock()
    ssh.open_sftp.return_value = remote
    remote.lstat.return_value = SimpleNamespace(st_mode=stat.S_IFDIR)
    remote.listdir_iter.return_value = [
        SimpleNamespace(filename="factures", st_mode=stat.S_IFDIR),
        SimpleNamespace(filename="lien", st_mode=stat.S_IFLNK),
    ]
    monkeypatch.setattr(
        remote_sources,
        "import_module",
        lambda _: SimpleNamespace(
            SSHClient=lambda: ssh,
            RejectPolicy=object,
        ),
    )
    settings = IntakeSelection(tmp_path / "sources.sqlite", str(profiles))
    profile = json.loads(profiles.read_text())
    profile[0]["connexion"].update(
        hote="demo.test",
        utilisateur="intendant",
        known_hosts="trusted_hosts",
        cle_privee="private_key",
    )
    profiles.write_text(json.dumps(profile))

    listing = settings.browse("fr/services", "sftp", "depot-ssh", "annee")
    assert listing.chemin == "/inbox/annee"
    assert [folder.relatif for folder in listing.dossiers] == ["annee/factures"]
    remote.lstat.assert_called_once_with("/inbox/annee")
    ssh.close.assert_called_once()
    with pytest.raises(ValueError, match="racine autorisée"):
        settings.browse("fr/services", "sftp", "depot-ssh", "../autre")
    with pytest.raises(ValueError, match="Connexion indisponible"):
        settings.browse("fr/recherche", "sftp", "depot-ssh", "")
    settings.choose("fr/services", IntakeChoice("sftp", "depot-ssh", listing.dossiers[0].relatif))
    source = settings.selected_source("fr/services")
    assert source is not None
    assert source.settings["sous_dossier"] == "annee/factures"
