# SPDX-License-Identifier: Apache-2.0
"""§41.3·§41.5 설정 안내와 수지 재계산."""

import hashlib
import re
import shutil

import census_fixture as CF
import pytest
import sft_fixture as S
from pmodel_mix import sftmix
from pmodel_mix.shards import iter_shards
from test_sft_balance_contract import mixed, params, world


def test_share_unmet_capacity(world):
    rc, status, _ = S.run_sft(
        world, world.root / "too-many", params(world, **{"mix.sft_total_records": 1000})
    )
    assert (rc, status["error_type"]) == (2, "share_unmet")
    message = " ".join(f["message"] for f in status["failures"])
    assert "mix.sft_total_records" in message
    assert ".yaml" not in message
    assert re.search(r"반복 없이[^\n]*?(?<!\d)108(?!\d)", message), message
    assert re.search(r"반복 상한[^\n]*?(?<!\d)227(?!\d)", message), message


def test_balance_defect_guidance(world, mixed, tmp_path, monkeypatch):
    directory = tmp_path / "mix" / "changed" / mixed.name
    shutil.copytree(mixed, directory)
    assert not sftmix.postcheck(directory, out=world.out)
    records = directory / "records"
    rows = list(iter_shards(records))
    rows.pop()
    for shard in records.glob("*.zst"):
        shard.unlink()
    CF.write_sharded(records, rows, 50_000)

    def require_balance_failure():
        messages = [
            m
            for key, m in sftmix.postcheck(directory, out=world.out)
            if key == "mix.balance_recount"
        ]
        assert messages, "mix.balance_recount 누락"
        assert any("도구" in m and "설정" in m for m in messages), messages

    with monkeypatch.context() as patch:
        patch.setattr(sftmix, "postcheck", lambda *args, **kwargs: [])
        with pytest.raises(AssertionError, match="mix.balance_recount"):
            require_balance_failure()
    require_balance_failure()


def test_record_bytes(mixed):
    (shard,) = (mixed / "records").glob("*.zst")
    assert hashlib.sha256(shard.read_bytes()).hexdigest() == (
        "4c8683b19ca923d1b956e55031d9139cfc578bc89b1ebd4d6b9095740e59de71"
    )
