# SPDX-License-Identifier: Apache-2.0
"""manifest·content_id·derivation_key 단위 테스트 — 결정성과 제외 목록, 쓰기 규약."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import sys
import unicodedata
from pathlib import Path

import pytest
from pmodel_core import manifest as M

H = "0" * 64


def _make_tree(root: Path) -> Path:
    (root / "documents").mkdir(parents=True)
    (root / "documents" / "shard_000000.jsonl").write_bytes(b'{"id":"a"}\n')
    (root / "documents" / "shard_000001.jsonl").write_bytes(b'{"id":"b"}\n')
    _write_rc(root)
    return root


def _ctx(root: Path, **over) -> Path:
    kw = dict(
        argv=["pmodel", "run", "demo"],
        recipe={"path": "recipes/demo/recipe.yaml", "sha256": "a" * 64},
        origin={"x": "config"},
        paths={"output_dir": {"path": "/abs/output", "origin": "env PMODEL_OUTPUT"}},
        re_run="pmodel tool demo demo -c resolved_config.yaml",
    )
    kw.update(over)
    return M.write_run_context(root, **kw)


def _body(params: dict | None = None, **over) -> dict:
    b = {
        "tool": "demo",
        "tool_version": "0.1.0",
        "role": "out",
        "command": "demo",
        "contract_version": 1,
        "parents_in_run": {},
        "params": {"x": 1} if params is None else params,
        "params_hash_excludes": [],
    }
    b.update(over)
    return b


def _write_rc(root: Path, params: dict | None = None, **over) -> Path:
    return M.write_resolved_config(root, body=_body(params, **over))


def _fields(name: str = "demo-a", **over) -> dict:
    f = {
        "contract_version": 1,
        "resumed_from": None,
        "derivation_key": "sha256:" + H,
        "name": name,
        "type": "text_jsonl",
        "provenance_class": "derived",
        "parents": [],
        "producer": {
            "tool": "demo",
            "tool_version": "0.1.0",
            "engine": None,
            "engine_versions": None,
            "image_digest": None,
            "git_sha": None,
        },
        "params_hash": M.params_hash({"x": 1}),
        "resolved_config": M.RESOLVED_CONFIG_NAME,
        "tokenizer_line": None,
        "chat_line": None,
        "rights": {"train": "poc_only"},
        "measures": None,
    }
    f.update(over)
    return f


# ── content_id ────────────────────────────────────────────────────────────


def test_content_id_deterministic_same_dir_twice(tmp_path):
    d = _make_tree(tmp_path / "a")
    assert M.content_id(d) == M.content_id(d)
    assert M.is_content_id(M.content_id(d))


def test_content_id_ignores_mtime_and_location(tmp_path):
    a = _make_tree(tmp_path / "a")
    b = tmp_path / "elsewhere" / "b"
    shutil.copytree(a, b)
    for p in b.rglob("*"):
        os.utime(p, (1_000_000, 1_000_000))
    assert M.content_id(a) == M.content_id(b)


def test_excluded_names_do_not_change_content_id(tmp_path):
    d = _make_tree(tmp_path / "a")
    before = M.content_id(d)
    (d / "manifest.json").write_text("{}", encoding="utf-8")
    (d / "measures.json").write_text('{"n": 1}', encoding="utf-8")
    (d / "logs").mkdir()
    (d / "logs" / "run.log").write_text("noise", encoding="utf-8")
    (d / "documents" / "partial.tmp").write_text("half", encoding="utf-8")
    assert M.content_id(d) == before
    paths = [e["path"] for e in M.file_entries(d)]
    assert "manifest.json" not in paths and "measures.json" not in paths
    assert not any(p.startswith("logs/") or p.endswith(".tmp") for p in paths)


def test_included_names_do_change_content_id(tmp_path):
    """음성 대조: 제외 목록 밖의 파일은 반드시 정체성을 바꾼다."""
    d = _make_tree(tmp_path / "a")
    before = M.content_id(d)
    (d / "documents" / "extra.jsonl").write_text("{}\n", encoding="utf-8")
    assert M.content_id(d) != before


def test_resolved_config_is_part_of_identity(tmp_path):
    d = _make_tree(tmp_path / "a")
    before = M.content_id(d)
    (d / M.RESOLVED_CONFIG_NAME).unlink()
    _write_rc(d, {"x": 2})
    assert M.content_id(d) != before
    assert M.RESOLVED_CONFIG_NAME in [e["path"] for e in M.file_entries(d)]


def test_nested_manifest_and_logs_are_content(tmp_path):
    """제외는 최상위만 — 하위의 같은 이름은 내용이다."""
    d = _make_tree(tmp_path / "a")
    before = M.content_id(d)
    (d / "documents" / "logs").mkdir()
    (d / "documents" / "logs" / "x").write_text("1", encoding="utf-8")
    assert M.content_id(d) != before


def test_content_id_byte_rule(tmp_path):
    """규칙을 바이트까지 고정한다: 행 = path\\0size\\0sha256, 루트 = sha256('\\n'.join)."""
    d = tmp_path / "a"
    d.mkdir()
    (d / "b.txt").write_bytes(b"bb")
    (d / "a.txt").write_bytes(b"a")
    rows = [
        f"a.txt\x001\x00{hashlib.sha256(b'a').hexdigest()}",
        f"b.txt\x002\x00{hashlib.sha256(b'bb').hexdigest()}",
    ]
    expect = "merkle:sha256:" + hashlib.sha256("\n".join(rows).encode()).hexdigest()
    assert M.content_id(d) == expect


def test_nfc_paths(tmp_path):
    nfd = unicodedata.normalize("NFD", "가나.txt")
    nfc = unicodedata.normalize("NFC", "가나.txt")
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    (a / nfd).write_bytes(b"1")
    (b / nfc).write_bytes(b"1")
    assert M.content_id(a) == M.content_id(b)
    assert M.file_entries(a)[0]["path"] == nfc


def test_symlink_rejected(tmp_path):
    d = _make_tree(tmp_path / "a")
    (d / "link").symlink_to(d / M.RESOLVED_CONFIG_NAME)
    with pytest.raises(M.ManifestError, match="심볼릭"):
        M.content_id(d)


# ── params_hash · derivation_key ─────────────────────────────────────────


def _key(**over):
    kw = dict(
        parents=[
            {"role": "a", "content_id": "merkle:sha256:" + "1" * 64},
            {"role": "b", "content_id": "merkle:sha256:" + "2" * 64},
        ],
        params_hash=M.params_hash({"x": 1}),
        resolved_config_sha256=M.resolved_config_sha256(body=_body()),
        tool="demo",
        tool_version="0.1.0",
        engine="stub",
        engine_versions={"stub": "1"},
        contract_version=1,
        source_digest="sha256:" + "3" * 64,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=0,
    )
    kw.update(over)
    return M.derivation_key(**kw)


def test_params_hash_drops_none_and_ignores_order():
    assert M.params_hash({"a": 1, "b": None}) == M.params_hash({"a": 1})
    assert M.params_hash({"a": 1, "b": {"c": 2}}) == M.params_hash({"b": {"c": 2}, "a": 1})
    assert M.params_hash({"a": 1}) != M.params_hash({"a": 2})


def test_derivation_key_deterministic_and_parent_order_free():
    k1 = _key()
    k2 = _key(
        parents=[
            {"role": "b", "content_id": "merkle:sha256:" + "2" * 64},
            {"role": "a", "content_id": "merkle:sha256:" + "1" * 64},
        ]
    )
    assert k1 == k2 and M.is_key(k1)


@pytest.mark.parametrize(
    "field,value",
    [
        ("params_hash", "sha256:" + "9" * 64),
        ("resolved_config_sha256", "sha256:" + "8" * 64),
        ("tool_version", "0.1.1"),
        ("engine", "hf"),
        ("engine_versions", {"stub": "2"}),
        ("contract_version", 2),
        ("source_digest", "sha256:" + "4" * 64),
        ("image_digest", "sha256:" + "5" * 64),
        ("tokenizer_line", "t"),
        ("chat_line", "c"),
        ("seed", 1),
        ("parents", []),
    ],
)
def test_derivation_key_changes_with_each_input(field, value):
    assert _key(**{field: value}) != _key()


def test_derivation_key_resolved_config_none_only_without_parents():
    """resolved_config 를 쓰지 않는 도구(None)는 parents 가 없을 때만 — parent 가 정체성에 들 자리가 없다(판 6, D2-0070)."""
    assert _key(parents=[], resolved_config_sha256=None) != _key(parents=[])
    with pytest.raises(M.ManifestError, match="parents 가 있으면 resolved_config_sha256"):
        _key(resolved_config_sha256=None)


def test_derivation_key_requires_every_argument():
    """기본값이 없다 — 하나라도 빠뜨리면 조용히 넘어가지 않는다."""
    kw = dict(
        parents=[],
        params_hash=M.params_hash({}),
        resolved_config_sha256=None,
        tool="demo",
        tool_version="0",
        engine=None,
        engine_versions=None,
        contract_version=1,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
    )  # seed 누락
    with pytest.raises(TypeError, match="seed"):
        M.derivation_key(**kw)
    M.derivation_key(**kw, seed=None)  # 나머지 인자는 다 갖췄다 — seed 하나만 빠졌을 때 잡혀야 한다


def test_derivation_key_rejects_bad_parent():
    with pytest.raises(M.ManifestError):
        _key(parents=[{"role": "a", "content_id": "abc"}])


def test_tree_digest_tracks_code_not_pycache(tmp_path):
    src = tmp_path / "src"
    (src / "pkg" / "__pycache__").mkdir(parents=True)
    (src / "pkg" / "m.py").write_text("x = 1\n", encoding="utf-8")
    d1 = M.tree_digest([src], tmp_path)
    (src / "pkg" / "__pycache__" / "m.cpython-314.pyc").write_bytes(b"\0")
    assert M.tree_digest([src], tmp_path) == d1
    (src / "pkg" / "m.py").write_text("x = 2\n", encoding="utf-8")
    assert M.tree_digest([src], tmp_path) != d1


# ── 검사 ──────────────────────────────────────────────────────────────────


def test_validate_flags_missing_unknown_and_bad_values(tmp_path):
    d = _make_tree(tmp_path / "a")
    m = _fields()
    m.update(
        content_id=M.content_id(d),
        files=M.file_entries(d),
        version=1,
        created="2026-10-15T00:00:00Z",
        host="h",
    )
    assert M.validate_manifest(m, d) == []
    bad = dict(m, status="SUCCEEDED")
    bad.pop("rights")
    bad["provenance_class"] = "made_up"
    probs = "\n".join(M.validate_manifest(bad, d))
    assert "rights" in probs and "status" in probs and "provenance_class" in probs
    assert any("모르는 행위" in p for p in M.validate_manifest(dict(m, rights={"sell": "allow"})))
    assert any(
        "files[]" in p for p in M.validate_manifest(dict(m, content_id="merkle:sha256:" + H))
    )


# ── 쓰기 규약 S4 ──────────────────────────────────────────────────────────


def test_writer_commit_layout_and_manifest_last(tmp_path):
    out = tmp_path / "output"
    w = M.ArtifactWriter(out, tool="demo", name="demo-a")
    assert w.path.parent == out and w.path.name.startswith("_tmp-")
    assert not M.is_complete(w.path)
    _make_tree(w.path)
    final = w.commit(_fields())
    m = M.read_manifest(final)
    assert final == out / "demo" / "demo-a" / m["content_id"].split(":")[-1][:12]
    assert m["version"] == 1 and m["content_id"] == M.content_id(final)
    assert not w.path.exists()
    assert not list(out.glob("_tmp-*"))
    assert M.verify_dir(final) == []
    assert json.loads((final / "manifest.json").read_text())["files"] == M.file_entries(final)


def test_writer_same_content_is_idempotent_and_new_content_bumps_version(tmp_path):
    out = tmp_path / "output"
    w1 = M.ArtifactWriter(out, tool="demo", name="demo-a")
    _make_tree(w1.path)
    f1 = w1.commit(_fields())
    w2 = M.ArtifactWriter(out, tool="demo", name="demo-a")
    _make_tree(w2.path)
    f2 = w2.commit(_fields())
    assert f1 == f2 and not w2.path.exists()
    w3 = M.ArtifactWriter(out, tool="demo", name="demo-a")
    _make_tree(w3.path)
    (w3.path / "documents" / "more.jsonl").write_text("{}\n", encoding="utf-8")
    f3 = w3.commit(_fields())
    assert f3 != f1 and M.read_manifest(f3)["version"] == 2


def test_writer_invalid_manifest_leaves_no_artifact(tmp_path):
    out = tmp_path / "output"
    w = M.ArtifactWriter(out, tool="demo", name="demo-a")
    _make_tree(w.path)
    with pytest.raises(M.ManifestError, match="규약 위반"):
        w.commit(_fields(provenance_class="bogus"))
    assert not (out / "demo").exists()
    assert w.path.exists() and not M.is_complete(w.path)  # 남기되 manifest 없음 = 없는 것


def test_writer_rejects_computed_fields_and_premade_manifest(tmp_path):
    out = tmp_path / "output"
    w = M.ArtifactWriter(out, tool="demo", name="demo-a")
    _make_tree(w.path)
    with pytest.raises(M.ManifestError, match="계산하는 필드"):
        w.commit(dict(_fields(), version=7))
    (w.path / "manifest.json").write_text("{}", encoding="utf-8")
    with pytest.raises(M.ManifestError, match="commit 만"):
        w.commit(_fields())


def test_writer_resolved_config_must_exist(tmp_path):
    out = tmp_path / "output"
    w = M.ArtifactWriter(out, tool="demo", name="demo-a")
    (w.path / "data.txt").write_text("1", encoding="utf-8")
    with pytest.raises(M.ManifestError, match="resolved_config"):
        w.commit(_fields())


def test_verify_dir_detects_tampering_and_missing_manifest(tmp_path):
    out = tmp_path / "output"
    w = M.ArtifactWriter(out, tool="demo", name="demo-a")
    _make_tree(w.path)
    final = w.commit(_fields())
    (final / "documents" / "shard_000000.jsonl").write_bytes(b"changed\n")
    probs = M.verify_dir(final)
    assert any("바뀐 파일: documents/shard_000000.jsonl" in p for p in probs)
    assert M.verify_dir(tmp_path) and "manifest 가 없다" in M.verify_dir(tmp_path)[0]


def test_bad_names_rejected(tmp_path):
    for bad in (
        "../x",
        "/abs",
        "A",
        "a//b",
        "",
        "demo/a",
        "a_b",
        "a.b.c",
        ".a",
        "a.",
        "-a",
        "a.-b",
    ):
        with pytest.raises(M.ManifestError):
            M.ArtifactWriter(tmp_path, tool="demo", name=bad)


def test_manifest_module_is_stdlib_only():
    """vendored 복사 전제: pmodel_core 나 서드파티를 import 하지 않는다."""
    tree = ast.parse(Path(M.__file__).read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "상대 import 금지"
            mods.add((node.module or "").split(".")[0])
    non_std = sorted(m for m in mods if m not in sys.stdlib_module_names and m != "__future__")
    assert non_std == []


def test_reproducible_across_output_roots(tmp_path):
    """재현성: 같은 내용을 서로 다른 출력 루트에 두 번 쓰면 created·host 를 뺀 manifest 가 같다."""
    docs = []
    for root in ("A", "B"):
        w = M.ArtifactWriter(tmp_path / root, tool="demo", name="demo-a")
        _make_tree(w.path)
        _ctx(
            w.path, argv=["pmodel", "run", "demo", "--out", str(tmp_path / root)]
        )  # 루트별 실행 문맥
        final = w.commit(_fields())
        assert final.relative_to(tmp_path / root) == Path("demo/demo-a") / final.name
        m = M.read_manifest(final)
        docs.append({k: v for k, v in m.items() if k not in ("created", "host")})
    assert docs[0] == docs[1]


@pytest.mark.parametrize(
    "action",
    [
        "download",
        "store",
        "train",
        "evaluate",
        "rag_index",
        "serve_output",
        "distribute",
        "serve_passage",
        "cross_border_process",
        "release_weights",
    ],
)
def test_rights_accept_all_actions(tmp_path, action):
    """설계 §7 권리 레지스트리의 행위 10개(판 7)를 전부 받는다(모르는 행위 거부는 유지)."""
    d = _make_tree(tmp_path / "a")
    m = _fields(rights={action: "poc_only"})
    m.update(
        content_id=M.content_id(d),
        files=M.file_entries(d),
        version=1,
        created="2026-10-15T00:00:00Z",
        host="h",
    )
    assert M.validate_manifest(m, d) == []
    assert any("모르는 행위" in p for p in M.validate_manifest(dict(m, rights={"sell": "allow"})))


def test_rules_version_bumped_for_seven_actions():
    assert M.MANIFEST_RULES_VERSION >= 2


def test_rules_version_bumped_for_body_only_resolved_config():
    """D2-0059: 정체성 규칙(머리 세 줄)·키 입력(resolved_config_sha256)·이름 문법이 바뀌었다."""
    assert M.MANIFEST_RULES_VERSION >= 4


# ── 판 번호 장부 ──────────────────────────────────────────────────────────


def _commit(out: Path, extra: str | None = None) -> Path:
    w = M.ArtifactWriter(out, tool="demo", name="demo-a")
    _make_tree(w.path)
    if extra is not None:
        (w.path / "documents" / "extra.jsonl").write_text(extra, encoding="utf-8")
    return w.commit(_fields())


def test_version_not_reused_after_deletion(tmp_path):
    """v<N> 은 불변 별칭 — 지워진 판의 번호가 다른 내용에 다시 나오면 안 된다(§6.6)."""
    out = tmp_path / "output"
    f1 = _commit(out)
    f2 = _commit(out, "two\n")
    assert M.read_manifest(f2)["version"] == 2
    shutil.rmtree(f2)
    f3 = _commit(out, "three\n")
    assert M.read_manifest(f3)["version"] == 3
    rows = M.read_versions(f1.parent)
    assert [r["version"] for r in rows] == [1, 2, 3]
    assert len({r["content_id"] for r in rows}) == 3


def test_same_content_after_deletion_keeps_its_number(tmp_path):
    """같은 content_id 를 다시 쓰면 장부의 원래 번호(v<N> → 같은 내용)."""
    out = tmp_path / "output"
    f1 = _commit(out)
    _commit(out, "two\n")
    shutil.rmtree(f1)
    again = _commit(out)
    assert again == f1 and M.read_manifest(again)["version"] == 1
    assert [r["version"] for r in M.read_versions(f1.parent)] == [1, 2]


def test_broken_ledger_stops(tmp_path):
    out = tmp_path / "output"
    f1 = _commit(out)
    (f1.parent / M.VERSIONS_LEDGER).write_text("not json\n", encoding="utf-8")
    with pytest.raises(M.ManifestError, match="장부가 깨졌다"):
        _commit(out, "x\n")


# ── resolved_config 본문 · run_context (D2-0059①) ───────────────────────


def test_run_context_shape_and_masking(tmp_path):
    p = _ctx(
        tmp_path,
        argv=["pmodel", "run", "demo", "api_key=abc", "--x", "a\nb"],
        dotlist=["engine.token=zzz", "seed=1"],
        params_ignored={"num_workers": 8},
        recipe=None,
        origin={"x": "params_file"},
    )
    assert p == tmp_path / M.LOGS_DIR / M.RUN_CONTEXT_NAME
    doc = json.loads(p.read_text(encoding="utf-8"))
    assert doc["argv"] == ["pmodel", "run", "demo", "api_key=***", "--x", "a\nb"]
    assert doc["dotlist"] == ["engine.token=***", "seed=1"]
    assert doc["recipe"] is None and doc["params_ignored"] == {"num_workers": 8}
    assert doc["re_run"] and doc["host"] and "finished" not in doc and "pmodel_core" not in doc
    assert {"argv", "recipe", "origin", "paths", "re_run", "host"} <= set(doc)
    assert "abc" not in p.read_text() and "zzz" not in p.read_text()
    with pytest.raises(M.ManifestError, match="한 번만"):
        _ctx(tmp_path)


@pytest.mark.parametrize(
    "over,match",
    [
        ({"recipe": {"path": "r.yaml", "sha256": "nothex"}}, "recipe"),
        ({"origin": {"x": "somewhere"}}, "origin"),
        ({"paths": {"home_dir": {"path": "/x", "origin": "env"}}}, "paths"),
        ({"re_run": ""}, "re_run"),
    ],
)
def test_run_context_rejects_bad_shape(tmp_path, over, match):
    with pytest.raises(M.ManifestError, match=match):
        _ctx(tmp_path, **over)


def test_run_context_does_not_change_content_id(tmp_path):
    """음성 대조 ①: 실행 문맥(argv·레시피 경로/sha·루트 경로·origin·호스트)만 다른 두 산출 → 같은 content_id."""
    a, b = tmp_path / "a", tmp_path / "b"
    for root, recipe_sha, layer in ((a, "a" * 64, "config"), (b, "b" * 64, "config_local")):
        _make_tree(root)
        _ctx(
            root,
            argv=["run", "--out", str(root)],
            recipe={"path": str(root / "r.yaml"), "sha256": recipe_sha},
            origin={"x": layer},
            paths={"output_dir": {"path": str(root), "origin": "인자"}},
        )
    assert (a / "logs" / M.RUN_CONTEXT_NAME).read_bytes() != (
        b / "logs" / M.RUN_CONTEXT_NAME
    ).read_bytes()
    assert M.content_id(a) == M.content_id(b)


def test_body_value_changes_content_id_and_derivation_key(tmp_path):
    """음성 대조 ②③: 본문 값(params 밖 source_review 포함)이 다르면 content_id 도 derivation_key 도 다르다."""
    sr1 = {"source": "s", "pending_human_decision": "Q2-000", "basis": None}
    sr2 = dict(sr1, pending_human_decision=None)
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    _write_rc(a, source_review=sr1)
    _write_rc(b, source_review=sr2)
    assert M.content_id(a) != M.content_id(b)
    ph = M.params_hash(
        _body()["params"]
    )  # params_hash 만으로는 못 가른다 — 그래서 resolved_config_sha256
    ka = _key(
        params_hash=ph,
        resolved_config_sha256=M.resolved_config_sha256(body=_body(source_review=sr1)),
    )
    kb = _key(
        params_hash=ph,
        resolved_config_sha256=M.resolved_config_sha256(body=_body(source_review=sr2)),
    )
    assert ka != kb


def test_resolved_config_sha256_equals_written_file(tmp_path):
    """키에 넣는 값(실행 전 계산) = 쓰인 파일의 sha256 — 정체성 입력 ⊆ 캐시 키 입력(§6.3)."""
    p = _write_rc(tmp_path, {"x": 1, "nest": {"가": [1, 2]}})
    want = M.resolved_config_sha256(body=_body({"x": 1, "nest": {"가": [1, 2]}}))
    assert want == "sha256:" + M.file_sha256(p)
    assert want != M.resolved_config_sha256(body=_body({"x": 1, "nest": {"가": [1, 2]}, "y": None}))
    assert want != M.resolved_config_sha256(
        body=_body({"x": 1, "nest": {"가": [1, 2]}}, command="other")
    )


def test_resolved_config_header_is_three_fixed_lines(tmp_path):
    p = _write_rc(tmp_path)
    rows = p.read_text(encoding="utf-8").split("\n")
    assert rows[0] == f"# pmodel resolved_config (manifest rules {M.MANIFEST_RULES_VERSION})"
    assert rows[1] == "# re-run: pmodel tool demo demo -c resolved_config.yaml"
    assert rows[2] == '# tool: ["demo", "0.1.0"]'
    assert not rows[3].startswith("#")
    got = M.read_resolved_config(p)
    assert (
        got["command"] == "demo"
        and got["body"] == _body()
        and got["rules_version"] == M.MANIFEST_RULES_VERSION
    )
    assert M.artifact_rules_version(tmp_path) == M.MANIFEST_RULES_VERSION


@pytest.mark.parametrize(
    "body,match",
    [
        (_body(re_run_tool="x"), "닫힌 목록 밖"),
        (_body(origin={"x": "config"}), "닫힌 목록 밖"),
        ({k: v for k, v in _body().items() if k != "role"}, "키가 없다"),
        (_body({"x": 1, "num_workers": 4}, params_hash_excludes=["num_workers"]), "cache_ignore"),
        (_body(source_review={"source": "s"}), "source_review"),
    ],
)
def test_resolved_body_rules_enforced(tmp_path, body, match):
    with pytest.raises(M.ManifestError, match=match):
        M.write_resolved_config(tmp_path, body=body)


def test_resolved_config_write_once(tmp_path):
    _write_rc(tmp_path)
    with pytest.raises(M.ManifestError, match="한 번만"):
        _write_rc(tmp_path, {"x": 2})
    with pytest.raises(M.ManifestError, match="본문 규약"):
        M.write_resolved_config(tmp_path / "y", body={"a": 1})
    with pytest.raises(M.ManifestError, match="command"):
        M.write_resolved_config(tmp_path / "y", body=_body(command="Bad Command"))


_H5 = f"# pmodel resolved_config (manifest rules {M.MANIFEST_RULES_VERSION})\n# re-run: pmodel tool demo demo -c resolved_config.yaml\n"
OLD_HEADER = (
    "# pmodel resolved_config (manifest rules 3)\n# re-run: pmodel run demo --recipe resolved_config.yaml\n"
    '# pmodel-core: null\n# tool: ["demo", "0.1.0"]\n# argv: []\n# dotlist: []\n# recipe: null sha256:null\n'
)


@pytest.mark.parametrize(
    "text,match",
    [
        (OLD_HEADER + json.dumps(_body()) + "\n", "규칙 판 3 으로"),  # 옛 판(실행 문맥 머리)
        (json.dumps(_body()) + "\n", "규칙 판 3 이전"),  # 머리 없음(판 1·2)
        (
            _H5 + '# argv: ["x"]\n' + json.dumps(_body()) + "\n",
            "머리 2·3 줄",
        ),  # 실행 문맥 줄 끼워 넣기
        (_H5 + '# tool: ["demo", "0.1.0"]\n' + "x: 1\n", "JSON 이 아니다"),  # YAML 전용 문법
        (
            _H5 + '# tool: ["demo", "0.1.0"]\n' + json.dumps(_body()) + "\n",
            "바이트가 다르다",
        ),  # 키 정렬 아님
    ],
)
def test_resolved_config_bad_or_old_rejected_at_commit(tmp_path, text, match):
    out = tmp_path / "output"
    w = M.ArtifactWriter(out, tool="demo", name="demo-a")
    (w.path / M.RESOLVED_CONFIG_NAME).write_text(text, encoding="utf-8")
    with pytest.raises(M.ManifestError, match=match):
        w.commit(_fields())


def test_resolved_config_cross_checks_manifest(tmp_path):
    out = tmp_path / "output"
    for over, match in (
        ({"params_hash": M.params_hash({"x": 2})}, "params_hash"),
        ({"contract_version": 2}, "contract_version"),
    ):
        w = M.ArtifactWriter(out, tool="demo", name="demo-a")
        _make_tree(w.path)
        with pytest.raises(M.ManifestError, match=match):
            w.commit(_fields(**over))


def test_derivation_key_rejects_bad_resolved_config_sha256():
    with pytest.raises(M.ManifestError, match="resolved_config_sha256"):
        _key(resolved_config_sha256="abc")


def test_old_rules_artifact_identified(tmp_path):
    """옛 판(규칙 판 3 머리) 산출물은 판별되고, 현재 규칙 위반과 다른 문구로 보고된다(auditor A1)."""
    (tmp_path / M.RESOLVED_CONFIG_NAME).write_text(OLD_HEADER + "{}\n", encoding="utf-8")
    assert M.artifact_rules_version(tmp_path) == 3
    assert M.artifact_rules_version(tmp_path / "none") is None


# ── 이름 문법 (§6.6) ──────────────────────────────────────────────────────


@pytest.mark.parametrize("name", ["law-raw", "a", "0x", "law-raw.small", "cpt-qwen3-8b.lr-2e-5"])
def test_good_names_accepted(name):
    M.check_name(name)


@pytest.mark.parametrize("name", ["demo/a", "a_b", "a.b.c", "Law", "a..b", "", "a b", "법령"])
def test_name_grammar_violations_rejected(name):
    with pytest.raises(M.ManifestError, match="규칙" if name else "비었다"):
        M.check_name(name)


def test_tool_name_has_no_variant(tmp_path):
    with pytest.raises(M.ManifestError, match="도구 이름"):
        M.ArtifactWriter(tmp_path, tool="demo.x", name="demo-a")


# ── 판 번호 보존 (D2-0059⑤) ───────────────────────────────────────────────


def test_pre_ledger_artifact_is_backfilled_and_number_kept_after_retire(tmp_path):
    """장부 이전 판(장부 줄 없음)을 은퇴(삭제)해도 번호와 내용의 짝이 장부에 남는다."""
    out = tmp_path / "output"
    old = _commit(out)
    name_dir = old.parent
    (name_dir / M.VERSIONS_LEDGER).unlink()  # 규칙 판 1·2 로 만든 판 흉내 — 장부에 없다
    _commit(out, "two\n")
    assert [(r["version"], r["content_id"]) for r in M.read_versions(name_dir)][0] == (
        1,
        M.read_manifest(old)["content_id"],
    )
    shutil.rmtree(old)  # 은퇴
    f3 = _commit(out, "three\n")
    assert M.read_manifest(f3)["version"] == 3
    again = _commit(out)  # 은퇴한 판과 같은 내용 → 원래 번호
    assert M.read_manifest(again)["version"] == 1


def test_retire_all_artifacts_keeps_numbering(tmp_path):
    """이름 아래 산출물을 전부 지워도(장부만 남김) 다음 번호는 이어진다."""
    out = tmp_path / "output"
    f1 = _commit(out)
    _commit(out, "two\n")
    for child in f1.parent.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
    assert M.read_manifest(_commit(out, "new\n"))["version"] == 3


def test_conflicting_number_stops(tmp_path):
    out = tmp_path / "output"
    f1 = _commit(out)
    led = f1.parent / M.VERSIONS_LEDGER
    led.write_text(json.dumps({"version": 1, "content_id": "merkle:sha256:" + "9" * 64}) + "\n")
    with pytest.raises(M.ManifestError, match="두 내용"):
        _commit(out, "x\n")
