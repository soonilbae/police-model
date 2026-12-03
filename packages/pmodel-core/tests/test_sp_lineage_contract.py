"""spine §5.5의 계보 판정과 장부 재검사를 공개 경계에서 확인한다."""

import json
import os

import pytest

from pmodel_core import registry


ROOT_ID = "merkle:sha256:" + "a" * 64
LEAF_ID = "merkle:sha256:" + "b" * 64


def manifest(root, content_id, parents):
    directory = root / "tool" / "sample" / content_id.split(":")[-1][:12]
    directory.mkdir(parents=True)
    path = directory / "manifest.json"
    path.write_text(json.dumps({"content_id": content_id, "parents": parents}))
    return path


def codes(root, action):
    return [p.code for p in registry.guard(root, [LEAF_ID], action=action, accept_risk=None)]


@pytest.mark.parametrize("action", ["resolve", "promote", "report", "serve"])
def test_lineage_transitions(tmp_path, action):
    manifest(tmp_path, LEAF_ID, [{"role": "source", "content_id": ROOT_ID}])
    assert codes(tmp_path, action) == ["lineage_unverified"]
    parent = manifest(tmp_path, ROOT_ID, [])
    assert codes(tmp_path, action) == []
    registry.append(tmp_path, "promotions", {
        "event": "revoke", "content_id": ROOT_ID, "reason": "시험",
        "actor": "decide", "decision_id": "D2-0001",
    })
    ledger = tmp_path / "_registry" / "promotions.jsonl"
    original = ledger.read_bytes()
    assert codes(tmp_path, action) == ["upstream_revoked"]
    parent.unlink()
    registry.forget_index(tmp_path)
    assert "lineage_unverified" in codes(tmp_path, action)
    assert ledger.read_bytes() == original


def check_replacement(root):
    registry.append(root, "promotions", {"event": "revoke", "content_id": ROOT_ID})
    ledger = root / "_registry" / "promotions.jsonl"
    assert registry.read(root, "promotions")[0]["content_id"] == ROOT_ID
    stamp = ledger.stat()
    replacement = ledger.with_suffix(".new")
    replacement.write_bytes(b"!" + ledger.read_bytes()[1:])
    os.utime(replacement, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    replacement.replace(ledger)
    with pytest.raises(registry.RegistryError):
        registry.read(root, "promotions")


def test_ledger_inode(tmp_path):
    check_replacement(tmp_path)


def test_stale_reader_control(tmp_path, monkeypatch):
    read = registry.read
    cached = {}

    def stale(root, ledger):
        if ledger not in cached:
            cached[ledger] = read(root, ledger)
        return cached[ledger]

    monkeypatch.setattr(registry, "read", stale)
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        check_replacement(tmp_path)


def test_warm_index_avoids_manifest_scan(tmp_path, monkeypatch):
    leaf = manifest(tmp_path, LEAF_ID, [])
    scans = []
    scandir = os.scandir

    def count_scans(path):
        scans.append(os.fspath(path))
        return scandir(path)

    monkeypatch.setattr(os, "scandir", count_scans)
    assert codes(tmp_path, "report") == []
    cold = tuple(scans)
    scans.clear()
    assert codes(tmp_path, "report") == []
    assert cold
    assert len(scans) < len(cold)
    assert set(tmp_path.rglob("*")) == {leaf, leaf.parent, leaf.parent.parent, leaf.parent.parent.parent}


def test_decision_ledger_revalidated(tmp_path):
    from pmodel_core import decisions

    decisions.record(tmp_path, kind="approve", decision="시험 승인", evidence="시험",
                     approved_by="tester", refs={"content_id": ROOT_ID})
    assert len(decisions.load(tmp_path)) == 1
    ledger = tmp_path / "ledger" / "decisions.jsonl"
    with ledger.open("ab") as stream:
        stream.write(b"!\n")
    with pytest.raises(decisions.DecisionError):
        decisions.load(tmp_path)


def test_retired_parent_and_separate_roots(tmp_path):
    roots = [tmp_path / "first", tmp_path / "second"]
    for root in roots:
        manifest(root, LEAF_ID, [{"role": "source", "content_id": ROOT_ID}])
    manifest(roots[0] / "_retired", ROOT_ID, [])
    assert codes(roots[0], "resolve") == []
    assert codes(roots[1], "resolve") == ["lineage_unverified"]
