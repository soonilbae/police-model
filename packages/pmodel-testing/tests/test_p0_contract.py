# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201, N803, N806 — 한글 문자열, 늦은 import, print 는 음성 대조 출력 증거
"""P0 spine 수용 시험 — 계약 쪽(docs/tools/spine.md §5.14 A07 ①·A08·A13·A24·A29). test-engineer(S2-T).

CLI 를 띄우지 않는 항목만 여기 둔다(CLI 항목은 test_p0_smoke·test_p0_registry·test_p0_sealed).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from pmodel_testing import repo, smoke, toolspec

ROOT = repo.find_root(Path(__file__))
FIX = Path(__file__).resolve().parent / "fixtures" / "gates"

pytestmark = pytest.mark.disable_socket


# ── A13 합성 fixture 로 PASS·FAIL·INDETERMINATE ───────────────────────────────


def _fixture_gate(tmp_path: Path, gates_text: str | None = None):
    from pmodel_core import gates as G
    from pmodel_core import spec as S

    tool = tmp_path / "tool.toml"
    tool.write_text(
        '[tool]\nname = "fx"\n[[produces]]\ntype = "smoke_results"\nrole = "out"\n[measures]\n'
        'names = ["fx.score", "fx.score_ci_low", "fx.score_ci_high", "fx.n"]\n',
        encoding="utf-8",
    )
    gp = tmp_path / "gates.toml"
    gp.write_text(
        gates_text if gates_text is not None else (FIX / "gates.toml").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    cfg = json.loads((FIX / "config.json").read_text(encoding="utf-8"))
    gs = G.load_gates(
        gp,
        config=cfg,
        recipe={"stages": {"ev": {"tool": "fx", "command": "x"}}},
        tools={"fx": S.load_tool(tool)},
    )
    return G, gs.gates["ev.score_min"], cfg


def _zero_filling_evaluate(G, gate, measures, *, config):
    """음성 대조 대역: 빠진 measure 를 0 으로 치는 판정(「안 잰 0」 사고, v1 교훈 8)."""
    filled = {
        k: (0 if measures.get(k) is None else measures[k])
        for k in (
            gate.measure,
            gate.spec.get("ci_low"),
            gate.spec.get("ci_high"),
            gate.spec.get("n_measure"),
        )
        if k
    }
    filled["fx.n"] = measures.get("fx.n", 100)
    return G.evaluate(gate, filled, config=config)


def test_a13_fixture_regenerates_identically(tmp_path):
    subprocess.run(
        [sys.executable, "-I", str(FIX / "make_gate_fixtures.py"), str(tmp_path)],
        check=True,
        timeout=60,
    )
    for p in sorted(FIX.rglob("*")):
        if p.is_file() and p.name != "make_gate_fixtures.py" and "__pycache__" not in p.parts:
            assert (tmp_path / p.relative_to(FIX)).read_bytes() == p.read_bytes(), (
                f"생성기 ≠ 커밋된 기대 출력: {p.name}"
            )


@pytest.mark.parametrize("case", ["pass", "fail", "indeterminate"])
def test_a13_three_verdicts(tmp_path, case):
    G, gate, cfg = _fixture_gate(tmp_path)
    want = json.loads((FIX / "expected.json").read_text(encoding="utf-8"))[case]
    m = json.loads((FIX / case / "measures.json").read_text(encoding="utf-8"))
    r = G.evaluate(gate, m, config=cfg)
    print(f"A13[{case}]: {r.outcome} — {r.reason}")
    assert r.outcome == want and getattr(G, want) == want


@pytest.mark.parametrize(
    "why, measures, cfg_patch",
    [
        ("미측정", {"fx.score_ci_low": 0.6, "fx.score_ci_high": 0.8, "fx.n": 100}, None),
        (
            "기준값 null",
            {"fx.score": 0.7, "fx.score_ci_low": 0.6, "fx.score_ci_high": 0.8, "fx.n": 100},
            {"score_min": None},
        ),
        (
            "표본 부족",
            {"fx.score": 0.7, "fx.score_ci_low": 0.6, "fx.score_ci_high": 0.8, "fx.n": 5},
            None,
        ),
        (
            "표본 수 미측정",
            {"fx.score": 0.7, "fx.score_ci_low": 0.6, "fx.score_ci_high": 0.8},
            None,
        ),
    ],
)
def test_a13_indeterminate_not_zero(tmp_path, why, measures, cfg_patch):
    G, gate, cfg = _fixture_gate(tmp_path)
    if cfg_patch:
        cfg = {"fx_gate": {**cfg["fx_gate"], **cfg_patch}}
    r = G.evaluate(gate, measures, config=cfg)
    assert r.outcome == G.INDETERMINATE, (why, r)


def test_a13_negative_zero_filling_gives_fail(tmp_path):
    G, gate, cfg = _fixture_gate(tmp_path)
    r = _zero_filling_evaluate(G, gate, {"fx.n": 100}, config=cfg)
    print("음성 대조 A13(빠진 measure = 0 대역):", r.outcome)
    assert r.outcome == G.FAIL  # 진짜 판정은 INDETERMINATE(위 시험) — 대역이면 FAIL 로 위장


def test_a13_negative_unknown_operator_is_load_error(tmp_path):
    from pmodel_core import gates as G

    bad = (FIX / "gates.toml").read_text(encoding="utf-8").replace('op = ">="', 'op = "=>"')
    with pytest.raises(G.GateSpecError) as ei:
        _fixture_gate(tmp_path, bad)
    assert ei.value.code == "gate_spec_invalid"


# ── A07 ① shipped 레시피가 outdated 게이트를 통과 ──────────────────────────────


def _load(p: Path):
    if p.suffix == ".toml":
        return tomllib.loads(p.read_text(encoding="utf-8"))
    import yaml

    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


SCOPES = {
    "config.yaml": "config",
    "config.local.yaml.example": "config",
    "recipe.yaml": "recipe",
    "sources.toml": "sources",
    "gates.toml": "gates",
}


def test_a07_shipped_recipes_pass_outdated():
    from pmodel_core import outdated

    checked = 0
    for rd in sorted((ROOT / "recipes").iterdir()):
        rules = outdated.load_rules(rd)
        for fname, scope in SCOPES.items():
            p = rd / fname
            if p.is_file():
                assert outdated.check(_load(p), scope=scope, where=str(p), rules=rules) == [], p
                checked += 1
    assert checked >= 4, f"검사한 파일 {checked} 개 — shipped 레시피를 찾지 못함"
    assert len(outdated.load_rules(ROOT / "recipes/police")) >= 2, (
        "shipped 규칙 표(outdated.toml)가 비었다"
    )


def test_a07_rules_catch_removed_and_renamed_value():
    from pmodel_core import outdated

    rules = outdated.load_rules(ROOT / "recipes/police")
    doc = {"rights_law_precedent_admrul": "x", "sources": {"use": {"tiny": "sample", "ok": True}}}
    probs = outdated.check(doc, scope="config", where="config.local.yaml", rules=rules)
    assert [p.code for p in probs] == ["outdated_key", "outdated_key"]
    assert all(p.next for p in probs), "이주 안내(다음 행동) 문구가 비었다"
    rest = tuple(r for r in rules if r.path != "rights_law_precedent_admrul")
    gone = outdated.check(doc, scope="config", where="config.local.yaml", rules=rest)
    print("음성 대조 A07(규칙 표에서 삭제 키 항목을 뺌):", [p.message for p in gone])
    assert all("rights_law_precedent_admrul" not in p.message for p in gone)


# ── A08 pydantic 정본 → tool.toml [parameters] ────────────────────────────────


def test_a08_spine_generator_equals_declarations(tmp_path):
    from pmodel_core import toolgen

    root = smoke.make_repo(tmp_path, freeze=False)
    for td, base in (
        (ROOT / "tools" / "ingest", ROOT),
        (root / "tools" / "stub-a", root),
        (root / "tools" / "stub-b", root),
    ):
        assert toolgen.diff(td, base) == [], td.name


def test_a08_two_generators_agree_on_ingest():
    """ingest 자기 생성기(toolspec.py)와 spine 생성기가 같은 표를 낸다 — 갈라지면 규칙이 두 곳이 된 것."""
    from pmodel_core import toolgen

    code = (
        "import json, sys; sys.path.insert(0, 'tools/ingest/src'); from pmodel_ingest import toolspec; "
        "print(json.dumps(toolspec.parameters_table(), ensure_ascii=False))"
    )
    r = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120
    )
    assert r.returncode == 0, r.stderr[-1500:]
    ingest_gen = json.loads(r.stdout)
    spine_gen = toolgen.parameters_table(toolgen.schema_of(ROOT, ROOT / "tools" / "ingest"))
    assert ingest_gen == spine_gen


def _set_limit_default(src: str, value: str) -> str:
    """stub params.py 의 `limit` 기본값 None → value. 형식(줄바꿈)과 무관하게, 자리가 하나가 아니면 실패(조용한 무변이 금지)."""
    new, n = re.subn(
        r"(limit: int \| None = Field\(\s*default=)None(,\s*ge=1)", rf"\g<1>{value}\g<2>", src
    )
    assert n == 1, f"limit 기본값 자리를 하나로 찾지 못함({n}) — stub params.py 가 바뀜"
    return new


def test_a08_negative_changed_default_is_reported(tmp_path):
    from pmodel_core import toolgen

    root = smoke.make_repo(tmp_path, freeze=False)
    p = root / "tools/stub-b/src/pmodel_stub_b/params.py"
    p.write_text(_set_limit_default(p.read_text(encoding="utf-8"), "7"), encoding="utf-8")
    d = toolgen.diff(root / "tools/stub-b", root)
    print("음성 대조 A08(기본값 바꿈):", d)
    assert d and all(x.startswith("limit.") for x in d)


def test_a08_cli_params_table_check(tmp_path):
    root = smoke.make_repo(tmp_path, freeze=False)
    ok = smoke.pmodel(root, "tool", "stub-a", "--params-table", "--check", "--json")
    assert ok.rc == 0, ok
    p = root / "tools/stub-a/src/pmodel_stub_a/params.py"
    p.write_text(_set_limit_default(p.read_text(encoding="utf-8"), "3"), encoding="utf-8")
    bad = smoke.pmodel(root, "tool", "stub-a", "--params-table", "--check", "--json")
    assert bad.rc == 2 and "params_table_mismatch" in bad.codes, bad
    assert "limit" in bad.stdout


# ── A29 smoke 타입은 stub 만 생산·소비 ──────────────────────────────────────────


def smoke_type_leaks(tool_tomls: list[Path], smoke_types: set[str]) -> list[str]:
    out = []
    for p in tool_tomls:
        doc = tomllib.loads(p.read_text(encoding="utf-8"))
        for sect in ("produces", "consumes"):
            out += [
                f"{p}: [[{sect}]] {it.get('type')}"
                for it in doc.get(sect, [])
                if it.get("type") in smoke_types
            ]
    return out


def _smoke_types() -> set[str]:
    doc = tomllib.loads(repo.types_toml(ROOT).read_text(encoding="utf-8"))
    return {k for k, v in doc["types"].items() if v.get("status") == "smoke"}


def test_a29_smoke_types_only_in_stubs():
    st = _smoke_types()
    assert st == {"smoke_items", "smoke_results", "smoke_bundle"}, st
    assert smoke_type_leaks(sorted((ROOT / "tools").glob("*/tool.toml")), st) == []
    used = {
        it["type"]
        for p in smoke.STUBS.glob("*/tool.toml")
        for sect in ("produces", "consumes")
        for it in tomllib.loads(p.read_text(encoding="utf-8")).get(sect, [])
    }
    assert used == st, f"stub 이 smoke 타입을 다 쓰지 않음: {st - used}"


def test_a29_stub_tool_tomls_pass_shape_checks(tmp_path, registry):
    root = smoke.make_repo(tmp_path, freeze=False)
    for t in ("stub-a", "stub-b"):
        td = root / "tools" / t
        doc = tomllib.loads((td / "tool.toml").read_text(encoding="utf-8"))
        assert toolspec.validate_tool_toml(doc, td, registry, root) == [], t
        assert toolspec.postcheck_coverage(doc, registry, t) == [], t


def test_a29_negative_product_tool_consuming_smoke_type(tmp_path):
    cp = tmp_path / "ingest" / "tool.toml"
    cp.parent.mkdir()
    shutil.copy(ROOT / "tools/ingest/tool.toml", cp)
    with open(cp, "a", encoding="utf-8") as f:
        f.write('\n[[consumes]]\ntype = "smoke_items"\nrole = "probe"\n')
    leaks = smoke_type_leaks([cp], _smoke_types())
    print("음성 대조 A29:", leaks)
    assert leaks


# ── A24 줄 수·의존 기록 ───────────────────────────────────────────────────────


def test_a24_measure_loc_within_limits_and_recorded():
    r = subprocess.run(
        [sys.executable, "-I", str(ROOT / "scripts/measure_loc.py"), "--root", str(ROOT)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    print("A24 measure_loc:\n" + r.stdout)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "spine  pmodel_core" in r.stdout and "런타임 의존" in r.stdout


def test_a24_negative_limit_one_line_fails(tmp_path):
    """인자 대역: measure_loc 에 상한 인자가 없어 사본의 상수를 1 로 바꿔 돌린다(스크립트는 고치지 않음)."""
    src = (ROOT / "scripts/measure_loc.py").read_text(encoding="utf-8")
    assert "SPINE_MAX_LINES = 6000" in src
    cp = tmp_path / "measure_loc.py"
    cp.write_text(src.replace("SPINE_MAX_LINES = 6000", "SPINE_MAX_LINES = 1"), encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-I", str(cp), "--root", str(ROOT)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    print("음성 대조 A24:", r.returncode, r.stdout.strip().splitlines()[-1:])
    assert r.returncode == 1
