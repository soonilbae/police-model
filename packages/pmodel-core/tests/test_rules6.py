# SPDX-License-Identifier: Apache-2.0
"""규칙 판 6(D2-0070) — 같은 실행의 parents 를 resolved_config 본문 `parents_in_run` 으로 정체성에 넣는다.

결함(감사): 같은 내용·다른 parent 인 두 실행이 같은 content_id 에 정착하면 처음 manifest 가 남아 parents 가 옛
산출물을 가리켰다. 판 6 에서는 parent 가 본문에 들어가므로 content_id 가 갈리고, manifest.parents ⊆ 본문을
commit 이 검사한다. 설계 정본: docs/design/architecture.md §6.3·§6.6, docs/tools/spine.md 「규칙 판 6」.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pmodel_core import keyindex as K
from pmodel_core import manifest as M

C1 = "merkle:sha256:" + "1" * 64


def _body(**over) -> dict:
    b = {
        "tool": "demo",
        "tool_version": "0.1.0",
        "role": "text",
        "command": "build",
        "contract_version": 1,
        "parents_in_run": {},
        "params": {"x": 1},
        "params_hash_excludes": [],
    }
    b.update(over)
    return b


def _fields(name: str, key: str, body: dict, parents: list[dict], resolved: bool = True) -> dict:
    return {
        "contract_version": 1,
        "resumed_from": None,
        "derivation_key": key,
        "name": name,
        "type": "t",
        "provenance_class": "derived",
        "parents": parents,
        "producer": {
            "tool": body["tool"],
            "tool_version": body["tool_version"],
            "engine": None,
            "engine_versions": None,
            "image_digest": None,
            "git_sha": None,
        },
        "params_hash": M.params_hash(body["params"]),
        "resolved_config": M.RESOLVED_CONFIG_NAME if resolved else None,
        "tokenizer_line": None,
        "chat_line": None,
        "rights": {},
        "measures": None,
    }


def _key(body: dict, parents: list[dict]) -> str:
    return M.derivation_key(
        parents=parents,
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=body["tool"],
        tool_version=body["tool_version"],
        engine=None,
        engine_versions=None,
        contract_version=1,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )


def _run(out: Path, name: str, data: str, body: dict, parents: list[dict]) -> tuple[Path, str]:
    """한 실행 = 내용 쓰기 → resolved_config → commit → 포인터 기록(도구가 하는 순서)."""
    key = _key(body, parents)
    w = M.ArtifactWriter(out, tool=body["tool"], name=name)
    (w.path / "data.txt").write_text(data, encoding="utf-8")
    M.write_resolved_config(w.path, body=body)
    d = w.commit(_fields(name, key, body, parents))
    K.record(out, key, d)
    return d, key


def _raw(out: Path, data: str) -> str:
    d, _ = _run(out, "src-raw", data, _body(role="raw", params={"src": data}), [])
    return M.read_manifest(d)["content_id"]


def _text(out: Path, raw_cid: str, data: str = "같은 내용\n") -> tuple[Path, str]:
    parents = [{"role": "raw", "content_id": raw_cid}]
    return _run(out, "src-text", data, _body(parents_in_run={"raw": raw_cid}), parents)


# ── 닫힌 키 ──────────────────────────────────────────────────────────────


def test_rules6_parents_in_run_kept():
    assert M.MANIFEST_RULES_VERSION >= 6
    assert "parents_in_run" in M.RESOLVED_REQUIRED_KEYS


def test_parents_in_run_required():
    """빠뜨리면 거부(같은 실행의 parent 를 적었는지 도구가 매번 밝힌다 — 없으면 {})."""
    body = _body()
    assert M.check_resolved_body(body) == []
    del body["parents_in_run"]
    assert any("parents_in_run" in p for p in M.check_resolved_body(body))
    with pytest.raises(M.ManifestError, match="본문 최상위 키가 없다: parents_in_run"):
        M.render_resolved_config(body=body)


@pytest.mark.parametrize(
    "pir, frag",
    [
        ([["raw", C1]], "객체"),
        ({"raw": "abc"}, "merkle:sha256"),
        ({"": C1}, "역할이 비어"),
        ({"text": C1}, "자기 역할"),
    ],
)
def test_parents_in_run_shape(pir, frag):
    probs = M.check_resolved_body(_body(parents_in_run=pir))
    assert any(frag in p for p in probs), probs


# ── 정체성: 같은 내용·다른 parent → 다른 content_id ──────────────────────────


def test_same_content_different_parent_gives_different_content_id(tmp_path):
    out = tmp_path / "output"
    raw_a, raw_b = _raw(out, "a\n"), _raw(out, "b\n")
    da, ka = _text(out, raw_a)
    db, kb = _text(out, raw_b)
    ma, mb = M.read_manifest(da), M.read_manifest(db)
    assert ma["content_id"] != mb["content_id"] and da != db and ka != kb
    # 결함의 핵심: 두 번째 실행의 manifest.parents 가 첫 parent 를 가리키지 않는다
    assert ma["parents"] == [{"role": "raw", "content_id": raw_a}]
    assert mb["parents"] == [{"role": "raw", "content_id": raw_b}]
    assert M.verify_dir(da) == [] and M.verify_dir(db) == []
    # 포인터가 각각 제 산출물에 적중
    assert K.lookup(out, ka, tool="demo", name="src-text") == (da, K.FOUND_INDEX)
    assert K.lookup(out, kb, tool="demo", name="src-text") == (db, K.FOUND_INDEX)


def test_same_parent_gives_same_content_id(tmp_path):
    out = tmp_path / "output"
    raw = _raw(out, "a\n")
    d1, k1 = _text(out, raw)
    d2, k2 = _text(out, raw)  # 다시 돌림 → 같은 자리에 정착(멱등)
    assert (d1, k1) == (d2, k2)
    assert K.lookup(out, k1, tool="demo", name="src-text") == (d1, K.FOUND_INDEX)


def test_reproducible_across_output_roots(tmp_path):
    """재현성: 다른 출력 루트에서 두 번 → raw·text 의 content_id·derivation_key 가 같다."""
    got = []
    for tag in ("a", "b"):
        out = tmp_path / tag / "output"
        raw = _raw(out, "a\n")
        d, k = _text(out, raw)
        got.append((raw, M.read_manifest(d)["content_id"], k))
    assert got[0] == got[1]


# ── 계보 ⊆ 정체성: commit 이 manifest.parents 와 본문을 대조 ─────────────────


def _commit_text(out: Path, body: dict, parents: list[dict], resolved: bool = True) -> Path:
    w = M.ArtifactWriter(out, tool="demo", name="src-text")
    (w.path / "data.txt").write_text("x\n", encoding="utf-8")
    if resolved:
        M.write_resolved_config(w.path, body=body)
    return w.commit(_fields("src-text", "sha256:" + "0" * 64, body, parents, resolved))


def test_lineage_parent_outside_identity_rejected(tmp_path):
    """판 5 까지의 모양(parents 는 manifest 에만, 본문 parents_in_run 비어 있음) → commit 이 거부, 산출물 없음."""
    out = tmp_path / "output"
    with pytest.raises(M.ManifestError, match="manifest.parents 의 raw=.* 가 정체성에 없다"):
        _commit_text(out, _body(), [{"role": "raw", "content_id": C1}])
    assert not (out / "demo").exists()


def test_lineage_identity_parent_missing_from_manifest_rejected(tmp_path):
    with pytest.raises(
        M.ManifestError, match="parents_in_run 의 raw=.* 가 manifest.parents 에 없다"
    ):
        _commit_text(tmp_path / "output", _body(parents_in_run={"raw": C1}), [])


def test_lineage_other_tool_parent_via_art_ref_accepted(tmp_path):
    """다른 도구의 parent 는 params 안 art 참조 `{ref, content_id, path}`(§6.6)로 이미 정체성에 든다."""
    body = _body(
        params={
            "input": {"ref": "art://up@v1", "content_id": C1, "path": "<output>/up/up/111111111111"}
        }
    )
    d = _commit_text(tmp_path / "output", body, [{"role": "input", "content_id": C1}])
    assert M.verify_dir(d) == []


def test_lineage_parents_with_null_resolved_config_rejected(tmp_path):
    with pytest.raises(M.ManifestError, match="parents 가 있는데 resolved_config 가 null"):
        _commit_text(
            tmp_path / "output", _body(), [{"role": "raw", "content_id": C1}], resolved=False
        )


# ── 옛 판(5 이하) ─────────────────────────────────────────────────────────


def test_rules5_artifact_rejected_and_pointer_not_hit(tmp_path, monkeypatch):
    """판 5 로 만든 산출물: 판 6 검사가 「규칙 판 5 로 만든」으로 따로 보고하고, 판 6 키로는 그 포인터가 적중하지 않으며,
    같은 내용을 판 6 으로 다시 만들면 다른 content_id(머리 첫 줄의 판이 다르다)에 정착한다."""
    out = tmp_path / "output"
    raw = C1
    monkeypatch.setattr(M, "MANIFEST_RULES_VERSION", 5)
    w = M.ArtifactWriter(out, tool="demo", name="src-text")
    (w.path / "data.txt").write_text("같은 내용\n", encoding="utf-8")
    body = _body(parents_in_run={"raw": raw})
    M.write_resolved_config(w.path, body=body)
    parents = [{"role": "raw", "content_id": raw}]
    k5 = _key(body, parents)
    old = w.commit(_fields("src-text", k5, body, parents))
    K.record(out, k5, old)
    monkeypatch.setattr(M, "MANIFEST_RULES_VERSION", 6)
    probs = M.verify_dir(old)
    assert any("규칙 판 5 로 만든 resolved_config" in p for p in probs), probs
    k6 = _key(body, parents)
    assert k6 != k5
    assert K.lookup(out, k6, tool="demo", name="src-text")[0] is None
    new, _ = _text(out, raw)
    assert new != old and M.read_manifest(new)["content_id"] != M.read_manifest(old)["content_id"]
