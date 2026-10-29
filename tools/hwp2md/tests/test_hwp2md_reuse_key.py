# SPDX-License-Identifier: Apache-2.0
"""캐시 키에 엔진 행동(판·커밋·탐침)만 넣는다. 바이너리 해시·파이썬 판은 키 밖(§5.18.6 E1)."""

from pmodel_hwp2md import checks

_SHA = "sha256:" + "ab" * 32


def _key(probe: str, *, sha: str = "dead", py: str = "3.12") -> str:
    ident = {
        "rhwp": "v0.8.7",
        "rhwp_commit": "abc",
        "rhwp_probe": probe,
        "rhwp_sha256": sha,
        "python": py,
    }
    return checks.convert_derivation_key(
        parents=[{"role": "raw", "content_id": "merkle:sha256:" + "cd" * 32}],
        params_hash=_SHA,
        resolved_config_sha256=_SHA,
        source_digest="sha256:" + "ef" * 32,
        engine_versions=checks.cache_engine_versions(ident),
    )


def test_probe_change_changes_cache_key_but_binary_hash_does_not():
    assert _key("sha256:" + "11" * 32) != _key("sha256:" + "22" * 32)
    assert _key("sha256:" + "11" * 32, sha="aaaa") == _key(
        "sha256:" + "11" * 32, sha="bbbb", py="3.13"
    )


def test_behavior_keys_only():
    ev = checks.cache_engine_versions(
        {"rhwp": "v", "rhwp_commit": "c", "rhwp_probe": "p", "rhwp_sha256": "s", "python": "3.12"}
    )
    assert ev == {"rhwp": "v", "rhwp_commit": "c", "rhwp_probe": "p"}
