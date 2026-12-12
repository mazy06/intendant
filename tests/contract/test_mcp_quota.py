from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from intendant.documents.infrastructure import mcp_quota
from intendant.documents.infrastructure.mcp_quota import McpReadQuota


def test_quota_is_atomic_and_renews_per_subject_and_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = 100
    monkeypatch.setattr(mcp_quota, "time", SimpleNamespace(time=lambda: now))
    file = tmp_path / "mcp-quota.sqlite"

    def try_read(_: int) -> bool:
        return McpReadQuota(file, 3)("alice", "agent")

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(try_read, range(16))) == 3

    quota = McpReadQuota(file, 3)
    assert quota("alice", "autre-agent")
    assert quota("bruno", "agent")
    now = 159
    assert not quota("alice", "agent")
    now = 160
    assert quota("alice", "agent")
