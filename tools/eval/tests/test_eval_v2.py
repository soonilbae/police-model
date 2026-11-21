# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""eval 판 2 수용 시험 EV-09~EV-13(docs/tools/eval.md §13, D2-0231) — test-engineer. GPU·네트워크 없이(가짜 엔진 손잡이).

계약 문안만 보고 쓴 시험: 가짜 엔진의 적재·채점·문항 읽기에 하위 프로세스 시작 코드로 지연을 꽂아(`eval_v2_support`) 고정 몫에 드는지 본다.
음성 대조는 임시 폴더의 도구 사본을 한 곳 깨뜨려 같은 시험이 잡는지 보는 것(원본 구현은 건드리지 않음). 느린 것은 `@pytest.mark.slow`.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import eval_v2_support as S
import pytest

REPO = Path(__file__).resolve().parents[3]


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _load("vslice_lib", REPO / "tests" / "vslice" / "vslice_lib.py")
mu = V.mu
D = 3.0  # 초 — 지연 한 번. 기준 실행의 고정 몫과의 차로 봄
LIMIT = 2  # 문항 5 개 중 앞 2 개 — 스스로 고른 비율 2.5


# ───────────────────────────── 재료 ─────────────────────────────


@pytest.fixture(scope="module")
def ch(tmp_path_factory) -> V.Chain:
    return V.Chain(mu.build(tmp_path_factory.mktemp("ev2_up")))


@pytest.fixture(scope="module")
def py(tmp_path_factory) -> Path:
    return S.delay_python(tmp_path_factory.mktemp("ev2_py"))


def _run(ch, py, tag, *, src=None, load=0.0, score=0.0, read=0.0, suite=None, **over):
    """가짜 엔진으로 eval 한 번(이름마다 달라 캐시 적중 없음) → (산출물 폴더, measures)."""
    V.require("eval", "ckpt")
    name = f"ev2-{tag}"
    env = {
        "PMODEL_EVAL_ENGINE": "fake",
        "TE_LOAD": str(load),
        "TE_SCORE": str(score),
        "TE_READ": str(read),
    }
    if src is not None:
        env.update(S.mutant_env(src, V.NETBLOCK))
    kw = dict(over)
    if suite is not None:
        kw["suite"] = V.art(suite)
    r = V.run_tool(
        "eval",
        "evaluate",
        ch.eval_params("main", native=False, **kw),
        out=ch.out,
        outputs={"results": name},
        env=env,
        python=py,
        run_id=name,
    )
    d = r.need("results")
    assert not ((r.status or {}).get("cached") or {}).get("results"), "캐시 적중 — 실행되지 않음"
    return d, V.measures(d)


def _formula_problem(m: dict) -> str | None:
    """계약 공식 대조: wall = fixed + (표본 − fixed) × ratio, 어느 값도 표본보다 작지 않음, 새 키 둘."""
    ef, wall = m["eval.extrapolated_full"], m["eval.wall_seconds"]
    fs, ratio = ef.get("fixed_seconds"), ef["basis"]["ratio"]
    if fs is None or ef.get("fixed_rss_mb") is None:
        return "fixed_seconds·fixed_rss_mb 없음"
    if ratio <= 1:
        return f"시험 전제 어긋남 — ratio {ratio} ≤ 1"
    want = fs + (wall - fs) * ratio
    if abs(ef["wall_seconds"] - want) > 0.002 * (ratio + 1):  # 반올림(3자리) 여유
        return f"wall {ef['wall_seconds']} ≠ fixed + (표본 − fixed) × ratio = {want:.3f}"
    if ef["wall_seconds"] < wall or ef["peak_rss_mb"] < m["eval.peak_rss_mb"] - 0.06:
        return "외삽 값이 표본 측정값보다 작음"
    if ef["memory_rule"] != "streaming" or ef["fixed_rss_mb"] <= 0:
        return "memory_rule·fixed_rss_mb"
    return None


@pytest.fixture(scope="module")
def base(ch, py):
    """지연 없는 기준 실행(limit — 스스로 고른 비율)."""
    _d, m = _run(ch, py, "base", limit=LIMIT)
    assert _formula_problem(m) is None, _formula_problem(m)
    return m["eval.extrapolated_full"]["fixed_seconds"]


def _grew(m, base_fixed, delay) -> bool:
    """지연이 고정 몫에 들었나(기준 실행보다 지연의 80% 이상 늘었나)."""
    return m["eval.extrapolated_full"]["fixed_seconds"] - base_fixed >= 0.8 * delay


# ───────────────────────────── EV-09 고정 몫 외삽 ─────────────────────────────


def test_ev09_formula_and_engine_load_in_fixed(ch, py, base):
    _d, m = _run(ch, py, "ev09", limit=LIMIT, load=D)
    assert _formula_problem(m) is None, _formula_problem(m)
    assert _grew(m, base, D), (m["eval.extrapolated_full"]["fixed_seconds"], base)
    ef = m["eval.extrapolated_full"]
    assert ef["fixed_seconds"] >= D  # 적재 지연 이상
    assert (
        ef["wall_seconds"] < ef["basis"]["ratio"] * m["eval.wall_seconds"] * 0.9
    )  # 판 1 셈보다 훨씬 작음
    assert ef["basis"]["by"] == "문항" and ef["basis"]["inherited"] is False


@pytest.mark.slow
def test_ev09_negative_ratio_times_everything_is_caught(ch, py, tmp_path):
    """음성 대조: 고정 몫도 비율에 곱하는 판 1 셈 대역 → 공식 대조가 잡음."""
    src = S.mutant_src(
        tmp_path,
        {
            "extrap.py": [
                ("wall_full = max(wall, fs + (wall - fs) * ratio)", "wall_full = wall * ratio")
            ]
        },
    )
    _d, m = _run(ch, py, "ev09-mut", limit=LIMIT, load=D, src=src)
    prob = _formula_problem(m)
    print("음성 대조(고정 몫도 비율 곱):", prob)
    assert prob and "fixed + (표본 − fixed) × ratio" in prob


# ───────────────────────────── EV-10 고정 끝 표지 ─────────────────────────────


def test_ev10_scoring_delay_is_outside_fixed_and_multiplied(ch, py, base):
    _d, m = _run(ch, py, "ev10", limit=LIMIT, score=D)
    assert _formula_problem(m) is None, _formula_problem(m)
    ef = m["eval.extrapolated_full"]
    assert ef["fixed_seconds"] - base < 0.5 * D, (
        ef["fixed_seconds"],
        base,
    )  # 채점 지연이 고정에 안 듦
    assert ef["wall_seconds"] >= 0.9 * D * ef["basis"]["ratio"]  # 비율을 곱하는 쪽


@pytest.mark.slow
def test_ev10_negative_fixed_end_after_score_is_caught(ch, py, base, tmp_path):
    """음성 대조: 고정 끝을 `S.score` 뒤로 잡은 사본 → 채점 지연이 고정에 들어가 잡힘."""
    old = (  # D2-0418 로 prefix 인자가, D2-0433 ② few-shot 으로 fewshot_prefix·condition 인자가, render-3(eval.md §29 ②)으로 chat 인자가 붙음 — 현재 cli.py 의 모양 그대로
        "    rows = S.score(\n"
        "        plan.kept,\n"
        "        tier,\n"
        "        scorer,\n"
        "        enc,\n"
        "        ci_seed=p.ci_seed,\n"
        "        prefix=hf.bos_prefix(plan.model_dir),\n"
        "        fewshot_prefix=sel.prefixes if sel else None,\n"
        "        condition=FS.row_condition(sel.k, sel.seed) if sel else None,\n"
        "        chat=plan.chat,\n"
        "    )\n"
    )
    new = (
        old
        + "    pre_score = time.monotonic()\n"
        + "    fixed_rss = extrap.rss_now_mb()\n"
        + "    fixed_seconds = (pre_score - t0) - plan.filter_seconds"
        + " - (plan.read_seconds if suite_is_sample else 0.0)\n"
    )
    src = S.mutant_src(tmp_path, {"cli.py": [(old, new)]})
    _d, m = _run(ch, py, "ev10-mut", limit=LIMIT, score=D, src=src)
    grew = m["eval.extrapolated_full"]["fixed_seconds"] - base
    print("음성 대조(고정 끝을 채점 뒤로): 늘어난 고정 몫 =", round(grew, 2), "≥", 0.8 * D)
    assert grew >= 0.8 * D  # 위 시험의 「< 0.5 D」 단언이 이 구현을 잡음


# ───────────────────────────── EV-11 문항 읽기는 고정이 아님(입력이 표본일 때) ─────────────────────────────

UP_BY, UP_RATIO = "후보 묶음", 6.0


@pytest.fixture(scope="module")
def sample_suite(ch):
    """표본 suite(resolved_config 에 limit 이 있는 산출물) + 상류 외삽 measure — 입력이 표본인 실행의 재료."""
    from pmodel_core import manifest as mf

    src = ch.holdout().need("suite_main")
    body = mf.read_resolved_config(src / mf.RESOLVED_CONFIG_NAME)["body"]
    params = {**body["params"], "limit": 50}
    new_body = {**body, "params": params}

    def mutate(p: Path) -> None:
        (p / mf.RESOLVED_CONFIG_NAME).unlink()
        mf.write_resolved_config(p, body=new_body)
        (p / mf.MEASURES_NAME).write_text(
            json.dumps(
                {
                    "pbench.extrapolated_full": {
                        "basis": {"by": UP_BY, "ratio": UP_RATIO, "inherited": False},
                        "wall_seconds": 1.0,
                        "peak_rss_mb": 1.0,
                        "memory_rule": "holds_units",
                        "base_rss_mb": 1.0,
                    }
                }
            )
            + "\n",
            encoding="utf-8",
        )

    return V.recommit(
        src,
        mutate,
        name="suite-main-sample-ev2",
        fields={"params_hash": mf.params_hash(params)},
        out=ch.out,
    )


@pytest.fixture(scope="module")
def inherit_base(ch, py, sample_suite):
    _d, m = _run(ch, py, "ev11-base", suite=sample_suite, limit=50)
    assert m["eval.extrapolated_full"]["basis"] == {
        "by": UP_BY,
        "ratio": UP_RATIO,
        "inherited": True,
    }
    return m["eval.extrapolated_full"]["fixed_seconds"]


def test_ev11_suite_not_sample_reading_is_fixed(ch, py, base):
    _d, m = _run(ch, py, "ev11-a", limit=LIMIT, read=D)
    assert _formula_problem(m) is None, _formula_problem(m)
    assert _grew(m, base, D), (
        m["eval.extrapolated_full"]["fixed_seconds"],
        base,
    )  # suite 전체를 읽으므로 고정


def test_ev11_suite_sample_reading_is_not_fixed_and_basis_inherited(
    ch, py, sample_suite, inherit_base
):
    _d, m = _run(ch, py, "ev11-b", suite=sample_suite, limit=50, read=D)
    ef = m["eval.extrapolated_full"]
    assert ef["basis"] == {"by": UP_BY, "ratio": UP_RATIO, "inherited": True}  # 상류 by·비율
    assert _formula_problem(m) is None, _formula_problem(m)
    assert ef["fixed_seconds"] - inherit_base < 0.5 * D, (
        ef["fixed_seconds"],
        inherit_base,
    )  # 읽기 지연이 고정에 안 듦


@pytest.mark.slow
@pytest.mark.parametrize(
    ("tag", "label"),
    [("b", "표본 suite 인데 읽기를 늘 고정으로"), ("a", "표본이 아닌데 읽기를 늘 고정에서 뺌")],
)
def test_ev11_negative_reading_rule_broken_is_caught(
    ch, py, base, sample_suite, inherit_base, tmp_path, tag, label
):
    mid = "(plan.read_seconds if suite_is_sample else 0.0)"
    src = S.mutant_src(tmp_path, {"cli.py": [(mid, "0.0" if tag == "b" else "plan.read_seconds")]})
    if tag == "b":
        _d, m = _run(ch, py, "ev11-mut-b", suite=sample_suite, limit=50, read=D, src=src)
        grew = m["eval.extrapolated_full"]["fixed_seconds"] - inherit_base
        print(f"음성 대조({label}): 늘어난 고정 몫 =", round(grew, 2), "≥", 0.8 * D)
        assert grew >= 0.8 * D  # 표본 suite 시험의 「< 0.5 D」 단언이 잡음
    else:
        _d, m = _run(ch, py, "ev11-mut-a", limit=LIMIT, read=D, src=src)
        print(f"음성 대조({label}):", m["eval.extrapolated_full"]["fixed_seconds"], "기준", base)
        assert not _grew(m, base, D)  # 표본이 아닌 suite 시험이 이 구현을 잡음


# ───────────────────────────── EV-12 정체성 불변 ─────────────────────────────


def _content_id(d: Path) -> str:
    return json.loads((d / "manifest.json").read_text())["content_id"]


def test_ev12_contract_version_1_and_measurements_stay_out_of_content_id(ch, py):
    """측정(시간·메모리 — 지연을 달리하면 fixed_seconds 가 달라짐)이 content_id 에 들지 않음, contract_version = 1."""
    a, ma = _run(ch, py, "ev12-a", limit=LIMIT)
    b, mb = _run(ch, py, "ev12-b", limit=LIMIT, load=1.0, score=1.0)
    fa, fb = (m["eval.extrapolated_full"]["fixed_seconds"] for m in (ma, mb))
    assert abs(fa - fb) > 0.5, (fa, fb)  # 측정은 실제로 달랐음
    assert _content_id(a) == _content_id(b)
    assert json.loads((a / "manifest.json").read_text())["contract_version"] == 1
    import tomllib

    toml = tomllib.loads((REPO / "tools/eval/tool.toml").read_text(encoding="utf-8"))
    assert toml["tool"]["contract_version"] == 1


@pytest.mark.slow
def test_ev12_negative_measurement_in_content_splits_content_id(ch, py, tmp_path):
    """음성 대조: 시간 값을 산출물 파일로 넣은 사본 → 같은 입력 두 번의 content_id 가 갈라짐."""
    old = "    wall = round(time.monotonic() - t0, 3)\n"
    new = old + '    (w.path / "timing.json").write_text(json.dumps({"wall": wall}))\n'
    src = S.mutant_src(tmp_path, {"cli.py": [(old, new)]})
    a, _ = _run(ch, py, "ev12-mut-a", limit=LIMIT, src=src)
    b, _ = _run(ch, py, "ev12-mut-b", limit=LIMIT, src=src, load=1.0)
    print("음성 대조(시간을 산출물에 넣음):", _content_id(a)[:30], "≠", _content_id(b)[:30])
    assert _content_id(a) != _content_id(b)


def test_ev12_source_digest_change_only_moves_derivation_key(ch, py, tmp_path):
    """계약 §13 판 올림 문단(2026-10-25 정정): 소스 digest 만 바뀌면 `derivation_key` 가 바뀌고, 그 키가 본문(bundle·trace)에
    실려 content_id 도 바뀜(허용). 그러나 본문에서 달라지는 것은 그 키뿐이어야 함 — 점수·문항 줄은 같음.
    동작이 같고 소스 한 줄(주석)만 다른 사본을 같은 입력으로 돌려 비교."""
    src = S.mutant_src(
        tmp_path,
        {"extrap.py": [("MEMORY_RULE = (", "# te: 소스 digest 만 바꾸는 주석\nMEMORY_RULE = (")]},
    )
    a, _ = _run(ch, py, "ev12-src-a", limit=LIMIT)
    b, _ = _run(ch, py, "ev12-src-b", limit=LIMIT, src=src)
    ka, kb = (json.loads((x / "manifest.json").read_text())["derivation_key"] for x in (a, b))
    assert ka != kb, "시험 전제: 소스 digest 가 달라져야 함"

    def body(d: Path, key: str) -> tuple[str, str]:
        return tuple(
            (d / f).read_text().replace(key, "<KEY>") for f in ("bundle.json", "eval_trace.jsonl")
        )

    assert body(a, ka) == body(b, kb), (
        "derivation_key 말고도 본문이 달라짐 — 소스 주석만 바꿨는데 결과가 갈림"
    )


# ───────────────────────────── EV-13 재기록 금지 ─────────────────────────────

NEW_KEYS = ("fixed_seconds", "fixed_rss_mb")


def _paths_with(obj, names, prefix=()):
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
    """fixed_* 는 measures.json 의 eval.extrapolated_full 안에만 — params·resolved_config·manifest·bundle·logs 에 없음."""
    probs = []
    for p in sorted(d.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(d).as_posix()
        text = p.read_text(encoding="utf-8", errors="ignore")
        if rel == "measures.json":
            paths = _paths_with(json.loads(text), set(NEW_KEYS))
            if len(paths) != 2 or any(x[:1] != ("eval.extrapolated_full",) for x in paths):
                probs.append(f"measures.json 의 자리: {paths}")
        elif any(k in text for k in NEW_KEYS):
            probs.append(f"{rel} 에 고정 몫 이름이 있음")
    return probs


def test_ev13_fixed_values_only_inside_extrapolated_full(ch, py):
    d, m = _run(ch, py, "ev13", limit=LIMIT)
    assert "fixed_seconds" in m["eval.extrapolated_full"]
    assert _identity_problems(d) == []


def test_ev13_checker_flags_tampered_copy(ch, py, tmp_path):
    """(검사 자체의 음성 대조) 산출물 사본의 resolved_config 에 고정 몫을 적으면 위 검사가 잡음."""
    d, _m = _run(ch, py, "ev13-copy", limit=LIMIT)
    cp = tmp_path / "copy"
    import shutil

    shutil.copytree(d, cp)
    rc = cp / "resolved_config.yaml"
    rc.write_text(rc.read_text(encoding="utf-8") + "fixed_seconds: 1.0\n", encoding="utf-8")
    assert _identity_problems(cp)


@pytest.mark.slow
def test_ev13_negative_fixed_value_in_resolved_config_is_caught(ch, py, tmp_path):
    """음성 대조: 고정 몫을 resolved_config 본문 params 에 적은 사본 → 쓰기 규약(artifact.resolved_config)이 산출물을 거부."""
    old = "    body = checks.resolved_body(p)\n"
    new = old + '    body["params"]["fixed_seconds"] = fixed_seconds\n'
    src = S.mutant_src(tmp_path, {"cli.py": [(old, new)]})
    V.require("eval", "ckpt")
    name = "ev2-ev13-mut"
    r = V.run_tool(
        "eval",
        "evaluate",
        ch.eval_params("main", native=False, limit=LIMIT),
        out=ch.out,
        outputs={"results": name},
        env={"PMODEL_EVAL_ENGINE": "fake", **S.mutant_env(src, V.NETBLOCK)},
        python=py,
        run_id=name,
    )
    print("음성 대조(resolved_config 에 적음): rc =", r.rc)
    if r.rc != 0:  # 쓰기 규약이 거부했으면 그것으로 잡힌 것
        assert not V.name_dirs(ch.out, "eval", name)
        return
    probs = _identity_problems(
        r.need("results")
    )  # 거부가 없으면 위 검사(제품 쪽에는 이 자리를 보는 검사가 없음)가 잡음
    print("   산출물이 만들어졌고 위 검사가 잡음:", probs)
    assert probs
