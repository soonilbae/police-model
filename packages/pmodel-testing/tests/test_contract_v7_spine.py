# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 제품 모듈은 시험 안에서 늦게 import(없는 이름이 수집을 깨지 않게), print 는 음성 대조 증거
"""계약 판 7 의 spine·선언 대조(docs/tools/ingest.md §12.2·§12.3·§12.6·§12.7·§12.9, docs/tools/spine.md §4 R4·R5·R8·R9).

기대값은 `pmodel_testing.contract_v7`(계약 문안 사본)에서 온다. 구현이 아직이면 「없음/다름」으로 실패한다 — 그것이 4b 의 할 일 목록.
"""

from __future__ import annotations

import ast
import re
import shutil
import tomllib
from pathlib import Path

import pytest
from pmodel_testing import contract_v7 as C
from pmodel_testing import repo

ROOT = repo.find_root(Path(__file__))
SOURCES = ROOT / "recipes/police/sources.toml"
INGEST_TOOL = ROOT / "tools/ingest/tool.toml"
H64 = "0" * 64


def _sources() -> dict:
    with open(SOURCES, "rb") as f:
        return tomllib.load(f)


# ═══════════════════ R4 · §12.7 권리 행위 10개 ═══════════════════
def test_spine_right_actions_v7():
    from pmodel_core import manifest as M

    assert tuple(M.RIGHT_ACTIONS) == C.RIGHT_ACTIONS_V7, (
        f"RIGHT_ACTIONS {M.RIGHT_ACTIONS} ≠ §12.7 의 10개(기존 7개 뒤에 순서대로)"
    )


def test_spine_manifest_rules_version_7():
    from pmodel_core import manifest as M

    assert C.MANIFEST_RULES_VERSION_V7 == M.MANIFEST_RULES_VERSION


def test_sources_toml_actions_v7():
    doc = _sources()
    assert tuple(doc.get("actions", ())) == C.RIGHT_ACTIONS_V7, (
        f"sources.toml 머리 actions {doc.get('actions')}"
    )


def test_sources_toml_new_action_values():
    """D2-0112 ①: serve_passage = poc_only 는 law·precedent·admrul 셋, cross_border_process·release_weights 는 모두 deny
    (원천 행은 적지 않음 = deny). 다른 원천에 allow·poc_only 가 새지 않음."""
    doc = _sources()
    probs = []
    for k, e in doc.items():
        if not isinstance(e, dict):
            continue
        sp = e.get("serve_passage", "deny")
        want = "poc_only" if k in C.SERVE_PASSAGE_POC_ONLY else "deny"
        if sp != want:
            probs.append(f"[{k}] serve_passage = {sp!r} ≠ {want!r}")
        for a in ("cross_border_process", "release_weights"):
            if e.get(a, "deny") != "deny":
                probs.append(f"[{k}] {a} = {e[a]!r} ≠ deny")
    assert not probs, probs


def test_spine_loads_repo_sources_with_10_actions():
    """적용 뒤의 sources.toml 이 spine 로드 검사를 통과(머리 actions ↔ RIGHT_ACTIONS, 행위 값 닫힌 목록)."""
    from pmodel_core.config import load_sources

    reg = load_sources(SOURCES)
    assert not reg.problems, reg.problems


def test_spine_rejects_old_7_actions_header(tmp_path):
    """음성 대조: 머리 actions 를 판 6 의 7개로 되돌린 사본 → spine 로드 문제."""
    from pmodel_core.config import load_sources

    t = SOURCES.read_text(encoding="utf-8")
    m = re.search(r"^actions\s*=\s*\[[^\]]*\]", t, re.M)
    assert m, "sources.toml 머리 actions 줄을 찾지 못함"
    p = tmp_path / "sources.toml"
    p.write_text(
        t[: m.start()]
        + "actions = "
        + repr(list(C.RIGHT_ACTIONS_V6)).replace("'", '"')
        + t[m.end() :],
        encoding="utf-8",
    )
    probs = load_sources(p).problems
    print("음성 대조[actions 7개] →", [x[:120] for x in probs])
    assert any("actions" in x for x in probs), probs


def test_spine_rejects_unknown_action_value(tmp_path):
    """음성 대조: 새 행위에 닫힌 목록 밖 값(permit)."""
    from pmodel_core.config import load_sources

    t = SOURCES.read_text(encoding="utf-8")
    head = re.search(r"^\[law\][^\n]*\n", t, re.M)
    assert head
    p = tmp_path / "sources.toml"
    p.write_text(
        t[: head.end()] + 'release_weights = "permit"\n' + t[head.end() :], encoding="utf-8"
    )
    probs = load_sources(p).problems
    print("음성 대조[release_weights = permit] →", [x[:120] for x in probs])
    assert any("release_weights" in x for x in probs), probs


def _ast_tuple(path: Path, name: str):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return tuple(ast.literal_eval(node.value))
    return None


def test_ingest_copies_right_actions_v7():
    """§12.7 「ingest 사본 넷」: cli.py RIGHT_ACTIONS·_vendor/manifest.py RIGHT_ACTIONS(AST — import 하지 않음)·
    tool.toml [parameters] rights.keys·errors 의 rights_unknown_action 회복 문구."""
    src = ROOT / "tools/ingest/src/pmodel_ingest"
    probs = []
    for rel in ("cli.py", "_vendor/manifest.py"):
        got = _ast_tuple(src / rel, "RIGHT_ACTIONS")
        if got != C.RIGHT_ACTIONS_V7:
            probs.append(f"{rel} RIGHT_ACTIONS {got}")
    with open(INGEST_TOOL, "rb") as f:
        tool = tomllib.load(f)
    keys = tool["parameters"]["rights"].get("keys")
    if tuple(keys or ()) != C.RIGHT_ACTIONS_V7:
        probs.append(f"tool.toml rights.keys {keys}")
    rec = tool["errors"]["rights_unknown_action"]["recovery"]
    probs += [
        f"tool.toml rights_unknown_action 회복 문구에 {a} 없음"
        for a in C.RIGHT_ACTIONS_V7
        if a not in rec
    ]
    err = (src / "errors.py").read_text(encoding="utf-8")
    m = re.search(r'"rights_unknown_action":\s*\{[^}]*\}', err)
    probs += [
        f"errors.py rights_unknown_action 문구에 {a} 없음"
        for a in C.RIGHT_ACTIONS_V7
        if not (m and a in m.group(0))
    ]
    assert not probs, probs


def test_ingest_params_rights_model_v7():
    """params.py 의 Rights 모델 필드 = 10개, 새 셋의 기본값 = deny."""
    from pmodel_ingest.params import Rights

    fields = tuple(Rights.model_fields)
    assert fields == C.RIGHT_ACTIONS_V7, fields
    d = Rights()
    assert all(
        getattr(d, a) == "deny"
        for a in ("serve_passage", "cross_border_process", "release_weights")
    )


# ═══════════════════ R9 · §12.2 provenance ═══════════════════
def test_spine_provenance_classes_v7():
    from pmodel_core import manifest as M

    assert tuple(M.PROVENANCE_CLASSES) == C.PROVENANCE_CLASSES_V7


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        ("mixed", True),
        ("llm_assisted", True),
        ("machine_noise", True),
        ("human", True),
        ("crowd", False),
        ("Mixed", False),
    ],
)
def test_validate_manifest_provenance_value(value, ok):
    """manifest 검사는 provenance_class 가 목록 안인지만 본다 — 다른 문제와 섞이지 않게 「provenance_class 를 말하는 문제」만 셈."""
    from pmodel_core import manifest as M

    probs = [p for p in M.validate_manifest({"provenance_class": value}) if "provenance_class" in p]
    if not ok:
        print(f"음성 대조[provenance_class={value!r}] →", probs[:1])
    assert (not probs) == ok, probs


def _tool_copy(tmp_path: Path, rule: str | None) -> Path:
    t = INGEST_TOOL.read_text(encoding="utf-8")
    t = re.sub(r'^provenance_rule\s*=\s*"[^"]*"\s*\n', "", t, flags=re.M)
    if rule is not None:
        t = re.sub(
            r"^(\[\[produces\]\]\s*\n)", rf'\1provenance_rule = "{rule}"\n', t, count=0, flags=re.M
        )
    d = tmp_path / "tool"
    shutil.copytree(
        INGEST_TOOL.parent, d, ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc")
    )
    (d / "tool.toml").write_text(t, encoding="utf-8")
    return d / "tool.toml"


def _rule_problems(path: Path) -> list[str]:
    from pmodel_core.spec import load_tool

    return [p for p in load_tool(path).problems if "provenance_rule" in p]


def test_load_tool_provenance_rule(tmp_path):
    """R9: load_tool 이 [[produces]] provenance_rule(static | record_origin)을 받고 모르는 값은 거부."""
    assert _rule_problems(_tool_copy(tmp_path / "a", "record_origin")) == []
    assert _rule_problems(_tool_copy(tmp_path / "b", "static")) == []
    bad = _rule_problems(_tool_copy(tmp_path / "c", "per_record"))
    print("음성 대조[provenance_rule = per_record] →", bad[:1])
    assert bad


def test_ingest_tool_declares_record_origin():
    """§12.9: tool.toml [[produces]] 의 text·qa 두 항목에 provenance_rule = record_origin(raw 는 static — 원천 파일 목록)."""
    from pmodel_core.spec import load_tool

    decl = load_tool(INGEST_TOOL)
    rules = {p.role: getattr(p, "provenance_rule", None) for p in decl.produces}
    assert rules.get("text") == "record_origin" and rules.get("qa") == "record_origin", rules
    assert rules.get("raw") in ("static", None), rules


# ═══════════════════ R5 · §12.3 원천 항목 새 키 ═══════════════════
def test_spine_source_passthrough_v7():
    from pmodel_core import config as K

    assert tuple(K.SOURCE_PASSTHROUGH) == C.SOURCE_PASSTHROUGH_V7


def test_source_entry_params_passes_new_keys(tmp_path):
    """새 키 다섯이 원천 항목 → 도구 파라미터로 그대로 옮겨짐(R5)."""
    from pmodel_core.config import load_sources, source_entry_params

    t = SOURCES.read_text(encoding="utf-8")
    head = re.search(r"^\[aihub_mrc016\][^\n]*\n", t, re.M)
    add = (
        'review = { level = "sampled", by = "crowd", coverage = ["가상 검수"] }\n'
        'origin_parts = { context = "human" }\nthird_party_excerpt = ["context"]\nregister_only_subsets = ["tableqa"]\n'
        f'split_index = {{ path = "policecorpus/행정_문서_대상_기계독해_데이터/_intake/members.tsv", sha256 = "{H64}", '
        'key_column = "path", split_column = "split", subset_column = "subset", split_map = { train = "train" } }\n'
    )
    p = tmp_path / "sources.toml"
    p.write_text(t[: head.end()] + add + t[head.end() :], encoding="utf-8")
    params, _ = source_entry_params(load_sources(p), "aihub_mrc016")
    assert params.get("review") == {"level": "sampled", "by": "crowd", "coverage": ["가상 검수"]}
    assert params.get("origin_parts") == {"context": "human"}
    assert params.get("third_party_excerpt") == ["context"]
    assert params.get("register_only_subsets") == ["tableqa"]
    assert (params.get("split_index") or {}).get("sha256") == H64


# ═══════════════════ R8 · §12.6 source_inventory 꼴 ═══════════════════
GOOD_INV = {
    "digest": "sha256:" + "a" * 64,
    "files": 3,
    "bytes": 120,
    "sidecars": [{"path": "x/_intake/members.tsv", "sha256": "b" * 64}],
}


def _inv_probs(inv) -> list[str]:
    from pmodel_core import manifest as M

    base = {
        "tool": "ingest",
        "tool_version": "0.1.0",
        "role": "raw",
        "command": "register",
        "contract_version": 7,
        "params": {},
        "parents_in_run": {},
    }
    without = set(M.check_resolved_body(base))
    return [p for p in M.check_resolved_body({**base, "source_inventory": inv}) if p not in without]


def test_source_inventory_good_shape_accepted():
    assert _inv_probs(GOOD_INV) == []
    assert _inv_probs({**GOOD_INV, "sidecars": []}) == []


@pytest.mark.parametrize(
    ("name", "inv"),
    [
        ("digest 접두 없음", {**GOOD_INV, "digest": "a" * 64}),
        ("digest 대문자", {**GOOD_INV, "digest": "sha256:" + "A" * 64}),
        ("files 문자열", {**GOOD_INV, "files": "3"}),
        ("bytes 음수", {**GOOD_INV, "bytes": -1}),
        ("files bool", {**GOOD_INV, "files": True}),
        ("sidecars 객체", {**GOOD_INV, "sidecars": {"path": "x"}}),
        ("sidecar sha256 없음", {**GOOD_INV, "sidecars": [{"path": "x"}]}),
        ("키 하나 없음", {k: v for k, v in GOOD_INV.items() if k != "bytes"}),
        ("모르는 키", {**GOOD_INV, "mtime": 1}),
        ("객체 아님", "sha256:" + "a" * 64),
    ],
)
def test_source_inventory_bad_shape_rejected(name, inv):
    probs = _inv_probs(inv)
    print(f"음성 대조[source_inventory {name}] →", probs[:1])
    assert probs and all("source_inventory" in p for p in probs), probs


# ═══════════════════ R7 · §12.4 공용 이름 ═══════════════════
def test_spine_input_is_sample_names():
    """공용 오류 이름 input_is_sample(class input, exit 2)와 판정 함수 is_sample_artifact 가 spine 에 있음."""
    from pmodel_core import manifest as M

    assert callable(getattr(M, "is_sample_artifact", None)), "is_sample_artifact 없음"
    spine_src = "\n".join(
        p.read_text(encoding="utf-8")
        for p in (ROOT / "packages/pmodel-core/src/pmodel_core").glob("*.py")
    )
    assert '"input_is_sample"' in spine_src, "공용 오류 이름 input_is_sample 이 spine 에 없음"
