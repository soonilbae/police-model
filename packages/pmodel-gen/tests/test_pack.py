# SPDX-License-Identifier: Apache-2.0
"""생성기 묶음 읽기·선언 검사·지문·파라미터 참조·compose·render(엔진 설계 §E4) — 합성 묶음에서. 네트워크 없음."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import packkit
import pytest
from pmodel_gen import GENCORE_VERSION
from pmodel_gen import pack as P
from pmodel_gen.errors import GenError

PARAMS = ("n_candidates", "min_len", "fact_checks", "harness", "agent_max_model_calls", "c2_retry")


def load(root: Path, names=PARAMS) -> P.Pack:
    return P.load_pack(root, engine_version=GENCORE_VERSION, param_names=names)


def bad(root: Path, needle: str, **kw) -> None:
    with pytest.raises(GenError) as ei:
        load(root, **kw)
    assert ei.value.error == "pack_invalid" and ei.value.item == "pack.valid", ei.value.message
    assert needle in ei.value.message, ei.value.message


def test_load_valid_pack_and_identity(tmp_path):
    pk = load(packkit.write_pack(tmp_path / "p"))
    assert pk.id == "sft-mini" and pk.version == "1.0" and pk.purpose == "sft"
    assert pk.identity() == {
        "id": "sft-mini",
        "version": "1.0",
        "request_digest": pk.request_digest,
    }
    assert pk.param_refs == {"flow.generate.n": "n_candidates"}
    assert len(pk.request_digest) == 64 and len(pk.check_digest) == 64
    assert (
        pk.skill("base").version == 1
        and pk.schema("schemas/question.schema.json").obj["type"] == "object"
    )


def test_digest_sides_request_vs_check(tmp_path):
    """요청 쪽 파일(skill)을 고치면 request_digest 만, 검사 쪽 파일(checks.yaml)을 고치면 check_digest 만 바뀐다(§E4.4 〔GE5〕)."""
    root = packkit.write_pack(tmp_path / "p")
    a = load(root)
    (root / "skills" / "base" / "SKILL.md").write_text(
        packkit.skill("base", 2, "바뀐 지시"), encoding="utf-8"
    )
    b = load(root)
    assert (a.request_digest != b.request_digest) and (a.check_digest == b.check_digest)
    (root / "checks.yaml").write_text(packkit.CHECKS_YAML + "# 주석\n", encoding="utf-8")
    c = load(root)
    assert (b.request_digest == c.request_digest) and (b.check_digest != c.check_digest)
    # pack.yaml 의 version 은 사람이 읽는 판 이름 — 어느 지문에도 들지 않음(비교 대상)
    (root / "pack.yaml").write_text(
        packkit.PACK_YAML.replace('version: "1.0"', 'version: "1.1"'), encoding="utf-8"
    )
    d = load(root)
    assert (d.request_digest, d.check_digest) == (
        c.request_digest,
        c.check_digest,
    ) and d.version == "1.1"


def test_pack_declaration_rejections(tmp_path):
    root = packkit.write_pack(tmp_path / "p")
    y = packkit.PACK_YAML
    cases = [
        ("schema: pack-1", "schema: pack-9", "선언 꼴"),
        ("purpose: sft", "purpose: zzz", "어휘"),
        ("engine: {min: gc-4}", "engine: {min: gc-99}", "엔진"),
        ('version: "1.0"', "version: 1.0", "version 은 문자열"),
        ("record: record.yaml", "record: record.yaml\nzzz: 1", "모르는 최상위 키"),
    ]
    for old, new, needle in cases:
        (root / "pack.yaml").write_text(y.replace(old, new), encoding="utf-8")
        bad(root, needle)
    (root / "pack.yaml").write_text(y.replace("record: record.yaml\n", ""), encoding="utf-8")
    bad(root, "필수 키 없음")
    (root / "pack.yaml").write_text(y, encoding="utf-8")
    load(root)


def test_pack_file_rules(tmp_path):
    root = packkit.write_pack(tmp_path / "p")
    (root / "stray.txt").write_text("x", encoding="utf-8")
    bad(root, "stray.txt")
    (root / "stray.txt").unlink()
    (root / "skills" / "orphan").mkdir()
    (root / "skills" / "orphan" / "SKILL.md").write_text(packkit.skill("orphan"), encoding="utf-8")
    bad(root, "orphan")  # compose 틀이 가리키지 않는 skill(지문에 몰래 드는 파일)
    shutil.rmtree(root / "skills" / "orphan")
    (root / "skills" / "src-x").mkdir()
    (root / "skills" / "src-x" / "SKILL.md").write_text(packkit.skill("other"), encoding="utf-8")
    bad(root, "src-x")  # 머리 name ≠ 폴더 이름
    shutil.rmtree(root / "skills" / "src-x")
    (root / "prompts" / "question.user.txt").unlink()
    bad(root, "선언이 가리키는 파일이 없음")


def test_schema_declaration_rules(tmp_path):
    root = packkit.write_pack(tmp_path / "p")
    sp = root / "schemas" / "question.schema.json"
    good = sp.read_text(encoding="utf-8")
    sp.write_text(json.dumps({**json.loads(good), "additionalProperties": True}), encoding="utf-8")
    bad(root, "additionalProperties")
    sp.write_text(json.dumps({**json.loads(good), "pattern": "x"}), encoding="utf-8")
    bad(root, "모르는 키워드")
    sp.write_text("{", encoding="utf-8")
    bad(root, "읽지 못")


def test_param_reference_rules(tmp_path):
    """파라미터가 있는 자리에 숫자를 직접 적으면 거부(test_pack_no_param_values) · 없는 파라미터 이름 거부 · 닫힌 변환표(§E4.5 〔GE10·GE27〕)."""
    root = packkit.write_pack(tmp_path / "p")
    y = packkit.PACK_YAML
    (root / "pack.yaml").write_text(y.replace("n: {param: n_candidates}", "n: 3"), encoding="utf-8")
    bad(root, "flow.generate.n")
    (root / "pack.yaml").write_text(
        y.replace("{param: n_candidates}", "{param: nope}"), encoding="utf-8"
    )
    bad(root, "없는 파라미터")
    (root / "pack.yaml").write_text(y, encoding="utf-8")
    pk = load(root)

    def flow(**kw):
        return P.resolve_refs(pk, SimpleNamespace(n_candidates=kw.get("n", 2)))["flow"]["generate"][
            "n"
        ]

    assert (
        flow(n=2) == 2 and flow(n=True) == 1 and flow(n=False) == 0
    )  # 정수 그대로 · 불리언 → 1/0(지금 c2_retry)
    with pytest.raises(GenError) as ei:
        flow(n="zzz")
    assert ei.value.error == "pack_invalid"
    # loop 자리: on(불리언·harness 닫힌 목록) · call_limit(정수|null)
    y2 = (
        y
        + "loop:\n  gen: {on: {param: harness}, tools: [], call_limit: {param: agent_max_model_calls}}\n"
    )
    (root / "pack.yaml").write_text(y2, encoding="utf-8")
    pk2 = load(root)  # 따옴표 없는 `on` 키(YAML 1.1 불리언)도 읽힘
    r = P.resolve_refs(
        pk2, SimpleNamespace(n_candidates=1, harness="agent", agent_max_model_calls=3)
    )
    assert r["loop"]["gen"]["on"] is True and r["loop"]["gen"]["call_limit"] == 3
    r = P.resolve_refs(
        pk2, SimpleNamespace(n_candidates=1, harness="single_call", agent_max_model_calls=None)
    )
    assert r["loop"]["gen"]["on"] is False and r["loop"]["gen"]["call_limit"] is None
    with pytest.raises(GenError):
        P.resolve_refs(pk2, SimpleNamespace(n_candidates=1, harness="zzz", agent_max_model_calls=3))
    (root / "pack.yaml").write_text(
        y2.replace("on: {param: harness}", "on: true"), encoding="utf-8"
    )
    bad(root, "loop.gen.on")


def test_loop_tools_must_be_declared_llm_tools(tmp_path):
    root = packkit.write_pack(tmp_path / "p")
    y = (
        packkit.PACK_YAML
        + "loop:\n  gen: {tools: [read_x], call_limit: {param: agent_max_model_calls}}\n"
    )
    (root / "pack.yaml").write_text(y, encoding="utf-8")
    bad(root, "plugins.llm_tool")


def test_unsupported_cell_and_solve_role_names(tmp_path):
    root = packkit.write_pack(tmp_path / "p")
    (root / "pack.yaml").write_text(
        packkit.PACK_YAML.replace("  rewrite:", "  nonsense: {}\n  rewrite:"), encoding="utf-8"
    )
    bad(root, "닫힌 목록")


def test_compose_axes_optional_and_missing(tmp_path):
    pk = load(packkit.write_pack(tmp_path / "p"))
    assert [s.name for s in P.compose(pk, "gen", {"stratum": "law"})] == ["base", "src-law"]
    with pytest.raises(GenError):
        P.compose(pk, "gen", {"stratum": ""})  # 필수 축 값이 비었음
    # 끝의 ? = 비었거나 skill 이 없으면 건너뜀 — 합성 묶음에 선택 틀을 하나 더해 확인
    root = pk.root
    (root / "pack.yaml").write_text(
        packkit.PACK_YAML.replace(
            "  gen.answer: [base, ans]", '  gen.answer: [base, ans, "opt-{stratum}?"]'
        ),
        encoding="utf-8",
    )
    pk2 = load(root)
    assert [s.name for s in P.compose(pk2, "gen.answer", {"stratum": "law"})] == ["base", "ans"]
    assert (
        P.check_compose(pk2, "gen", [{"stratum": "law"}, {"stratum": "zzz"}]) != []
    )  # src-zzz 없음


def test_render_strict_slots_and_braces(tmp_path):
    assert P.render("{a}-{b}", {"a": "1", "b": "2"}) == "1-2"
    assert P.render("{{리터럴}} {a}", {"a": "x"}) == "{리터럴} x"
    with pytest.raises(GenError):
        P.render("{a}", {"a": "1", "z": "2"})  # 틀에 없는 자리를 채우려 함
    with pytest.raises(GenError):
        P.render("{a} {b}", {"a": "1"})  # 채우지 않은 자리


def test_pack_findings_version_bump_rule(tmp_path):
    root = packkit.write_pack(tmp_path / "p")
    a = load(root)
    prev = a.identity()
    assert P.pack_findings(a, None) == [] and P.pack_findings(a, prev) == []
    (root / "skills" / "base" / "SKILL.md").write_text(
        packkit.skill("base", 1, "고침"), encoding="utf-8"
    )
    b = load(root)
    got = P.pack_findings(b, prev)
    assert got and got[0][0] == "pack.version_bumped"  # 지문은 달라졌는데 version 이 그대로
    (root / "pack.yaml").write_text(
        packkit.PACK_YAML.replace('version: "1.0"', 'version: "1.1"'), encoding="utf-8"
    )
    assert P.pack_findings(load(root), prev) == []
    # 다른 묶음 id 와는 비교하지 않음(첫 산출)
    assert P.pack_findings(b, {**prev, "id": "other"}) == []
