# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""prep 판 2 수용 시험 PR-08~PR-12(docs/tools/prep.md §16, D2-0231) — test-engineer.

계약 문안만 보고 쓴 시험: 읽기 세 곳(R1·R2·R3)에 하위 프로세스 시작 코드로 지연을 꽂아(`prep_v2_support`) 고정 몫에 드는지 본다.
음성 대조는 임시 폴더의 도구 사본을 한 곳 깨뜨려 같은 시험이 잡는지 보는 것(원본 구현은 건드리지 않음). 느린 것은 `@pytest.mark.slow`.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import prep_fixture as F
import prep_v2_support as V
import pytest
from pmodel_core import manifest as mf
from pmodel_prep import extrap as E  # noqa: N812

D = 2.0  # 초 — 읽기 한 곳의 지연. 기준 실행의 고정 몫(~1 초)과의 차로 봄


# ───────────────────────────── 재료 ─────────────────────────────


def _run(world, tag, *, params=None, src=V.PREP_SRC, r1=0.0, r2=0.0, r3=0.0, **over):
    """law 정제 한 번(이름마다 달라 캐시 적중 없음) → (산출물 폴더, measures)."""
    name = f"law-clean-{tag}"
    p = params if params is not None else world.params("law", **over)
    rc, st, err = V.run_prep_with(
        world.out, world.root / "runs" / name, p, name=name, src=src, r1=r1, r2=r2, r3=r3
    )
    assert rc == 0, err
    assert st["cached"] == {"clean": False}, f"캐시 적중 — 실행되지 않음: {st['cached']}"
    d = world.out / st["clean"]
    return d, json.loads((d / "measures.json").read_text())


def _formula_problem(m: dict) -> str | None:
    """계약 공식 대조: wall = fixed + (표본 − fixed) × ratio, 어느 값도 표본보다 작지 않음, 새 키 둘."""
    ef, wall = m["prep.extrapolated_full"], m["prep.wall_seconds"]
    fs, ratio = ef.get("fixed_seconds"), ef["basis"]["ratio"]
    if fs is None or ef.get("fixed_rss_mb") is None:
        return "fixed_seconds·fixed_rss_mb 없음"
    if ratio <= 1:
        return f"시험 전제 어긋남 — ratio {ratio} ≤ 1"
    want = fs + (wall - fs) * ratio
    if abs(ef["wall_seconds"] - want) > 0.002 * (ratio + 1):  # 반올림(3자리) 여유
        return f"wall {ef['wall_seconds']} ≠ fixed + (표본 − fixed) × ratio = {want:.3f}"
    if ef["wall_seconds"] < wall or ef["peak_rss_mb"] < m["prep.peak_rss_mb"] - 0.06:
        return "외삽 값이 표본 측정값보다 작음"
    if ef["memory_rule"] != "streaming" or ef["fixed_rss_mb"] <= 0:
        return "memory_rule·fixed_rss_mb"
    return None


@pytest.fixture(scope="module")
def base(world):
    """지연 없는 기준 실행(limit=1 — 입력이 표본이 아닌 스스로 고른 비율)."""
    _d, m = _run(world, "base", limit=1)
    assert _formula_problem(m) is None, _formula_problem(m)
    return m["prep.extrapolated_full"]["fixed_seconds"]


def _grew(m, base_fixed, delay) -> bool:
    """지연이 고정 몫에 들었나(기준 실행보다 지연의 80% 이상 늘었나)."""
    return m["prep.extrapolated_full"]["fixed_seconds"] - base_fixed >= 0.8 * delay


# ───────────────────────────── PR-08 고정 몫 외삽 ─────────────────────────────


def test_pr08_formula_and_all_three_reads_in_fixed(world):
    _d, m = _run(world, "pr08", limit=1, r1=1.0, r2=1.0, r3=1.0)
    assert _formula_problem(m) is None, _formula_problem(m)
    ef = m["prep.extrapolated_full"]
    assert ef["fixed_seconds"] >= 3.0 - 0.001  # 지연 × 읽기 횟수(셋)
    assert (
        ef["wall_seconds"] < ef["basis"]["ratio"] * m["prep.wall_seconds"] * 0.9
    )  # 판 1 셈보다 훨씬 작음
    assert ef["basis"]["by"] == "문서" and ef["basis"]["inherited"] is False


@pytest.mark.slow
def test_pr08_negative_ratio_times_everything_is_caught(world, tmp_path):
    """음성 대조: 고정 몫도 비율에 곱하는 판 1 셈 대역 → 공식 대조가 잡음."""
    src = V.mutant_src(
        tmp_path,
        {
            "extrap.py": [
                ("wall_full = max(wall, fs + (wall - fs) * ratio)", "wall_full = wall * ratio")
            ]
        },
    )
    _d, m = _run(world, "pr08-mut", limit=1, src=src, r1=1.0, r2=1.0, r3=1.0)
    prob = _formula_problem(m)
    print("음성 대조(고정 몫도 비율 곱):", prob)
    assert prob and "fixed + (표본 − fixed) × ratio" in prob


# ───────────────────────────── PR-09 세 읽기 모두 고정 ─────────────────────────────

_FIXED_SUM = 'fixed += ctx.r1_seconds + prep.sample_seconds + timing.get("r3_seconds", 0.0)'
SEGMENTS = (
    ("R1", "r1", _FIXED_SUM, 'fixed += prep.sample_seconds + timing.get("r3_seconds", 0.0)'),
    ("R2", "r2", _FIXED_SUM, 'fixed += ctx.r1_seconds + timing.get("r3_seconds", 0.0)'),
    ("R3", "r3", _FIXED_SUM, "fixed += ctx.r1_seconds + prep.sample_seconds"),
)


@pytest.mark.parametrize(("label", "kw", "_old", "_new"), SEGMENTS)
def test_pr09_each_read_counts_in_fixed(world, base, label, kw, _old, _new):
    _d, m = _run(world, f"pr09-{kw}", limit=1, **{kw: D})
    assert _formula_problem(m) is None, _formula_problem(m)
    assert _grew(m, base, D), (label, m["prep.extrapolated_full"]["fixed_seconds"], base)


def test_pr09_sum_of_three_at_least(world, base):
    _d, m = _run(world, "pr09-all", limit=1, r1=D, r2=D, r3=D)
    assert m["prep.extrapolated_full"]["fixed_seconds"] >= 3 * D - 0.001


@pytest.mark.slow
@pytest.mark.parametrize(("label", "kw", "old", "new"), SEGMENTS)
def test_pr09_negative_dropping_one_read_is_caught(world, base, tmp_path, label, kw, old, new):
    """음성 대조: 읽기 한 곳(R1 | R2 | R3)을 고정에서 빼먹은 사본 → 그 지연만큼 fixed_seconds 가 모자라 잡힘."""
    src = V.mutant_src(tmp_path, {"cli.py": [(old, new)]})
    _d, m = _run(world, f"pr09-mut-{kw}", limit=1, src=src, **{kw: D})
    print(
        f"음성 대조({label} 뺌): fixed_seconds =",
        m["prep.extrapolated_full"]["fixed_seconds"],
        "기준",
        base,
    )
    assert not _grew(m, base, D)


# ───────────────────────────── PR-10 이어받기 실행 ─────────────────────────────

UP_BY, UP_RATIO = "후보 묶음", 6.0


@pytest.fixture(scope="module")
def sample_reg(world):
    """표본 id_registry(limit 이 있는 산출물) + 상류 외삽 measure — 입력이 표본인 실행의 재료."""
    reg, _cid = F.make_registry(world.out, world.texts, name="reg-sample-pr10", limit=100)
    V.set_measures(
        reg,
        {
            "pbench.extrapolated_full": {
                "basis": {"by": UP_BY, "ratio": UP_RATIO, "inherited": False},
                "wall_seconds": 1.0,
                "peak_rss_mb": 1.0,
                "memory_rule": "holds_units",
                "base_rss_mb": 1.0,
            }
        },
    )
    return reg


def _inherit_params(world, sample_reg):
    return F.clean_params(world.out, world.texts["law"][0], sample_reg, "law", limit=100)


@pytest.fixture(scope="module")
def inherit_base(world, sample_reg):
    _d, m = _run(world, "pr10-base", params=_inherit_params(world, sample_reg))
    ef = m["prep.extrapolated_full"]
    assert ef["basis"] == {"by": UP_BY, "ratio": UP_RATIO, "inherited": True}
    return ef["fixed_seconds"]


def test_pr10_inherited_run_excludes_input_reads_and_takes_upstream_basis(
    world, sample_reg, inherit_base
):
    _d, m = _run(world, "pr10", params=_inherit_params(world, sample_reg), r1=D, r2=D, r3=D)
    ef = m["prep.extrapolated_full"]
    assert ef["basis"] == {"by": UP_BY, "ratio": UP_RATIO, "inherited": True}  # 상류 by·최대 비율
    assert _formula_problem(m) is None, _formula_problem(m)
    # 입력 읽기 세 곳(총 3D)이 고정에 들지 않음 — 통제 입력 준비(R1 앞)까지만
    assert ef["fixed_seconds"] - inherit_base < 0.5 * D, (ef["fixed_seconds"], inherit_base)


@pytest.mark.slow
def test_pr10_negative_reads_in_fixed_even_when_inherited_is_caught(
    world, sample_reg, inherit_base, tmp_path
):
    src = V.mutant_src(
        tmp_path,
        {"cli.py": [("        if not inherits:\n", "        if True:\n")]},
    )
    _d, m = _run(
        world, "pr10-mut", params=_inherit_params(world, sample_reg), src=src, r1=D, r2=D, r3=D
    )
    grew = m["prep.extrapolated_full"]["fixed_seconds"] - inherit_base
    print(
        "음성 대조(이어받아도 읽기를 고정으로): 늘어난 고정 몫 =", round(grew, 2), "≥", 0.8 * D * 3
    )
    assert grew >= 0.8 * 3 * D  # 위 시험의 「< 0.5 D」 단언이 이 구현을 잡음


@pytest.mark.slow
def test_pr10_negative_always_document_by_is_caught(world, sample_reg, tmp_path):
    src = V.mutant_src(tmp_path, {"extrap.py": [("by = upstream_by or by", "by = by")]})
    _d, m = _run(world, "pr10-mut-by", params=_inherit_params(world, sample_reg), src=src)
    by = m["prep.extrapolated_full"]["basis"]["by"]
    print("음성 대조(by 를 늘 문서로):", by)
    assert by == "문서" and by != UP_BY


# ───────────────────────────── PR-11 정체성 불변 ─────────────────────────────


def test_pr11_content_id_reproducible_and_not_version1_golden(world, fresh):
    """PR-11(판 2): 판 1 골든과 달라지는 것이 정상(§17.22) — 같은 입력·설정은 다른 임시 루트에서도 같은 content_id, contract_version 2."""
    d_full = world.out / world.results["law"][1]["clean"]
    full_cid = mf.read_manifest(d_full)["content_id"]
    assert full_cid != V.V1_GOLDEN_CONTENT_ID_FULL
    d1, _m = _run(world, "pr11", limit=1)
    m1 = mf.read_manifest(d1)
    assert m1["content_id"] != V.V1_GOLDEN_CONTENT_ID_LIMIT1 and m1["contract_version"] == 2
    # 다른 임시 디렉터리에서 한 번 더 — 같은 content_id
    w2 = fresh()
    rc, st, err = w2.run("law", name="law-clean-again", run="again", limit=1)
    assert rc == 0, err
    assert mf.read_manifest(w2.out / st["clean"])["content_id"] == m1["content_id"]
    rc, st, err = w2.run("law", name="law-clean-again", run="again-full")
    assert rc == 0, err
    assert mf.read_manifest(w2.out / st["clean"])["content_id"] == full_cid
    toml = tomllib.loads((V.REPO / "tools/prep/tool.toml").read_text(encoding="utf-8"))
    assert toml["tool"]["contract_version"] == 2


@pytest.mark.slow
def test_pr11_negative_measurement_in_artifact_splits_content_id(world, tmp_path):
    """음성 대조: 시간 값을 산출물 파일로 넣은 사본 → content_id 가 달라짐(재현성이 깨짐을 이 시험이 잡는다)."""
    d0, _ = _run(world, "pr11-base", limit=1)
    src = V.mutant_src(
        tmp_path,
        {
            "cli.py": [
                (
                    'meas[MS.NS + "peak_rss_mb"] = _peak_rss_mb()\n',
                    'meas[MS.NS + "peak_rss_mb"] = _peak_rss_mb()\n'
                    '    (w.path / "timing.json").write_text(json.dumps({"w": meas[MS.NS + "wall_seconds"]}))\n',
                )
            ]
        },
    )
    d, _m = _run(world, "pr11-mut", limit=1, src=src)
    cid = mf.read_manifest(d)["content_id"]
    print(
        "음성 대조(시간을 산출물에 넣음): content_id =",
        cid[:30],
        "≠ 기준",
        mf.read_manifest(d0)["content_id"][:30],
    )
    assert cid != mf.read_manifest(d0)["content_id"]


# ───────────────────────────── PR-12 재기록 금지 ─────────────────────────────

NEW_KEYS = ("fixed_seconds", "fixed_rss_mb")


def _paths_with(obj, names, prefix=()):
    """JSON 안에서 이름이 names 에 드는 키의 경로 목록."""
    hit = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in names:
                hit.append((*prefix, k))
            hit += _paths_with(v, names, (*prefix, k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hit += _paths_with(v, names, (*prefix, i))
    return hit


def _identity_problems(d: Path) -> list[str]:
    """fixed_* 는 measures.json 의 prep.extrapolated_full 안에만 — params·resolved_config·manifest·logs 에 없음."""
    probs = []
    for p in sorted(d.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(d).as_posix()
        text = p.read_text(encoding="utf-8", errors="ignore") if p.suffix != ".zst" else ""
        if rel == "measures.json":
            paths = _paths_with(json.loads(text), set(NEW_KEYS))
            bad = [x for x in paths if x[:1] != ("prep.extrapolated_full",)]
            if bad or len(paths) != 2:
                probs.append(f"measures.json 의 자리: {paths}")
        elif rel == "logs/measures_meaning.json":
            # 판 2 가 더한 「measure 이름 뜻풀이」 — 외삽 칸 모양을 글로 설명할 뿐 값이 아님(정체성 파일이 아님). 값 모양(이름: 숫자)만 막음
            if re.search(r"fixed_(?:seconds|rss_mb)[\"']?\s*[:=]\s*[0-9]", text):
                probs.append(f"{rel} 에 고정 몫 값이 있음")
        elif any(k in text for k in NEW_KEYS):
            probs.append(f"{rel} 에 고정 몫 이름이 있음")
    return probs


def test_pr12_fixed_values_only_inside_extrapolated_full(world):
    d, m = _run(world, "pr12", limit=1)
    assert "fixed_seconds" in m["prep.extrapolated_full"]
    assert _identity_problems(d) == []
    assert not any(k in json.dumps(mf.read_manifest(d)) for k in NEW_KEYS)


def test_pr12_checker_flags_tampered_copy(world, tmp_path):
    """(검사 자체의 음성 대조) 산출물 사본의 resolved_config 에 고정 몫을 적으면 위 검사가 잡음."""
    import shutil

    d, _m = _run(world, "pr12-copy", limit=1)
    cp = tmp_path / "copy"
    shutil.copytree(d, cp)
    rc = cp / "resolved_config.yaml"
    rc.write_text(rc.read_text(encoding="utf-8") + "fixed_seconds: 1.0\n", encoding="utf-8")
    assert _identity_problems(cp)


@pytest.mark.slow
def test_pr12_negative_fixed_value_in_resolved_config_is_caught(world, tmp_path):
    """음성 대조: 고정 몫을 resolved_config 본문에 적은 사본 → 쓰기 규약(artifact.resolved_config)이 산출물을 거부."""
    src = V.mutant_src(
        tmp_path,
        {
            "cli.py": [
                (
                    "    final = w.commit(",
                    "    (w.path / M.RESOLVED_CONFIG_NAME).unlink()\n"
                    "    M.write_resolved_config(\n"
                    "        w.path,\n"
                    '        body={**body, "params": {**body["params"],'
                    ' "fixed_seconds": meas["prep.extrapolated_full"]["fixed_seconds"]}},\n'
                    "    )\n"
                    "    final = w.commit(",
                )
            ]
        },
    )
    name = "law-clean-pr12-mut"
    rc, _st, err = V.run_prep_with(
        world.out,
        world.root / "runs" / name,
        world.params("law", limit=1),
        name=name,
        src=src,
    )
    print("음성 대조(resolved_config 에 적음): rc =", rc, "·", err.strip().splitlines()[-1][:120])
    assert (
        rc != 0 and "resolved_config" in err
    )  # 쓰기 규약의 resolved_config 검사가 산출물을 남기지 않음
    assert not list((world.out / "prep" / name).glob("*/manifest.json"))


# ───────────────────────────── 외삽 함수 자체(판 1 호출은 판 1 과 같은 값) ─────────────────────────────


def test_extrapolate_function_math_and_version1_call_unchanged():
    sample = {"units_in": 100, "units_taken": 1}
    got = E.extrapolate(
        dict(sample),
        by="문서",
        wall=10.0,
        peak=500.0,
        base=100.0,
        inputs_sample=False,
        upstream=None,
        fixed_seconds=4.0,
        fixed_rss_mb=300.0,
    )
    assert got["wall_seconds"] == pytest.approx(4.0 + 6.0 * 100) and got["peak_rss_mb"] >= 500.0
    assert got["fixed_seconds"] == 4.0 and got["fixed_rss_mb"] == 300.0
    big = E.extrapolate(
        dict(sample),
        by="문서",
        wall=10.0,
        peak=500.0,
        base=100.0,
        inputs_sample=False,
        upstream=None,
        fixed_seconds=50.0,
        fixed_rss_mb=300.0,
    )
    assert big["wall_seconds"] >= 10.0  # 고정 몫이 표본 시간보다 커도 표본보다 작지 않음
    v1 = E.extrapolate(
        dict(sample),
        by="문서",
        wall=10.0,
        peak=500.0,
        base=100.0,
        inputs_sample=False,
        upstream=None,
    )
    assert v1 == {
        "basis": {"by": "문서", "ratio": 100.0, "inherited": False},
        "wall_seconds": 1000.0,
        "peak_rss_mb": 500.0,
        "memory_rule": "streaming",
        "base_rss_mb": 100.0,
    }
    hu = E.extrapolate(
        dict(sample),
        by="문서",
        wall=10.0,
        peak=500.0,
        base=100.0,
        inputs_sample=False,
        upstream=None,
        fixed_seconds=4.0,
        fixed_rss_mb=300.0,
        memory_rule="holds_units",
    )
    assert hu["peak_rss_mb"] == pytest.approx(300.0 + 200.0 * 100)  # 공통 §A3 holds_units 식
