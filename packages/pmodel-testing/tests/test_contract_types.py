# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품·무거운 모듈은 시험 안에서 늦게 import(수집만으로 실패하지 않게), print 는 음성 대조 출력 증거
"""types.toml 계약(설계 §6.1·§2.4, D2-0048): strict 로드, 검사 이름 유일, requires ⊆ 생산자 postcheck."""

from __future__ import annotations

import re
import tomllib

from pmodel_testing import repo

_CHECK = re.compile(r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")


def _raw(root):
    with open(repo.types_toml(root), "rb") as f:
        return tomllib.load(f)


def test_types_toml_loads_strict(root):
    from pmodel_core.spec import load_types

    reg = load_types(repo.types_toml(root), strict=True)  # 문제가 있으면 ConfigError
    assert reg.exists and reg.names()


def test_offset_unit_and_dialects_declared(root):
    d = _raw(root)
    assert d.get("offset_unit") == "codepoint"
    assert "md-v1" in d.get("text_dialects", [])


def test_check_names_unique_and_well_formed(registry):
    probs = []
    for name in registry.names():
        t = registry.get(name)
        for fld in ("checks", "requires"):
            xs = list(getattr(t, fld))
            dup = sorted({x for x in xs if xs.count(x) > 1})
            if dup:
                probs.append(f"{name}.{fld} 중복: {dup}")
            bad = [x for x in xs if not _CHECK.match(x)]
            if bad:
                probs.append(f"{name}.{fld} 이름 모양 `<범위>.<이름>` 아님: {bad}")
        both = set(registry.checks(name)) & set(registry.requires(name))
        if both:
            probs.append(
                f"{name}: 같은 이름이 checks 와 requires 양쪽(상속 포함)에 있음: {sorted(both)}"
            )
    assert not probs, "\n".join(probs)


def test_enums_present_for_v1_types(root):
    d = _raw(root)["types"]
    rf = d["raw_files"].get("enums", {})
    for k in ("format", "magic", "triage_flags", "exclude_reason", "route"):
        assert rf.get(k), f"raw_files.enums.{k} 없음"
    assert set(rf["exclude_reason"]) <= set(rf["triage_flags"]), (
        "raw_files exclude_reason ⊄ triage_flags"
    )
    tj = d["text_jsonl"].get("enums", {})
    for k in ("triage_flags", "exclude_reason"):
        assert tj.get(k), f"text_jsonl.enums.{k} 없음"
    assert set(tj["exclude_reason"]) <= set(tj["triage_flags"]), (
        "text_jsonl exclude_reason ⊄ triage_flags"
    )


def _producers(root):
    out: dict[str, list[tuple[str, dict]]] = {}
    for td in repo.tool_dirs(root):
        doc = repo.load_toml(td / "tool.toml")
        for it in doc.get("produces", []):
            out.setdefault(it.get("type"), []).append((td.name, it))
    return out


def test_requires_subset_of_every_producer_postcheck(root, registry):
    """하류 요구(requires, is_a 상속 포함)는 그 타입(또는 하위 타입)을 내는 **모든** 생산자의 postcheck 에 있어야 한다."""
    prods = _producers(root)
    probs = []
    for ty, lst in prods.items():
        if not registry.has(ty):
            continue
        for tool, it in lst:
            miss = [r for r in registry.requires(ty) if r not in it.get("postcheck", [])]
            if miss:
                probs.append(f"{tool} → {ty}: requires 중 postcheck 에 없는 것 {miss}")
    assert not probs, "\n".join(probs)


def test_report_types_with_requires_but_no_producer(root, registry):
    """정보: requires 가 있는데 생산 도구가 아직 없는 타입(실패 아님 — 생산 도구 계약 때 위 시험이 잡는다)."""
    prods = _producers(root)
    orphan = [n for n in registry.names() if registry.get(n).requires and n not in prods]
    print("생산자 없는 requires 타입:", orphan)
