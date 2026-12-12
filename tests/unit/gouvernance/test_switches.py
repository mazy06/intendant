from pathlib import Path

import pytest

from intendant.gouvernance.infrastructure.switches import Switches


def test_a_failed_audit_keeps_previous_effective_state(tmp_path: Path) -> None:
    switches = Switches(tmp_path)

    def rejected() -> None:
        raise OSError("journal indisponible")

    with pytest.raises(OSError, match="journal indisponible"):
        switches.change("entite", "produit", paused=True, audit=rejected)

    assert not switches.paused("entite/bu", "releve")
    switches.change("entite", "produit", paused=True, audit=lambda: None)
    with pytest.raises(OSError, match="journal indisponible"):
        switches.change("entite", "produit", paused=False, audit=rejected)

    assert Switches(tmp_path).paused("entite/bu", "releve")
    assert not switches.paused("entite-bis", "releve")
