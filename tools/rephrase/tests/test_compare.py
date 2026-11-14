# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 몽키패치·환경 변수 설정 뒤에 모듈을 불러야 하는 곳에서 지역 import 를 씀
"""compare(파일럿 비교표) 시험 + 선언·공용 사본 시험 — envs/gen-agent. GN-15 · RP-09 · RP-10 · tool.toml 일치."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import rephrase_testlib as T
from pmodel_rephrase import _frame as F
from pmodel_rephrase import checks as CK
from pmodel_rephrase import toolspec
from pmodel_rephrase._vendor.pmodel_gen import compare as CP
from pmodel_rephrase.cli import GENTOOL
from pmodel_rephrase.params import RephraseParams

REPO = T.REPO


def arm(out, c, r, b, tmp, name, model, *, knobs=None, **over):
    rc, st, log = T.run(
        "generate",
        T.params(c, r, b, model=model, **over),
        out,
        tmp / f"run-{name}",
        outputs={"pieces": f"rp-{name}", "units": f"rp-{name}-units"},
        knobs=knobs,
    )
    assert rc == 0, log
    return T.ref_of(out, T.art_dir(out, "rephrase", f"rp-{name}-units"))


@pytest.fixture
def arms(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 4)
    a = arm(out, c, r, b, tmp_path, "a", T.model("qwen-x"), knobs={"judge": "judge-follows"})
    s = arm(
        out,
        c,
        r,
        b,
        tmp_path,
        "b",
        T.model("solar-x", license="LicenseRef-upstage-solar-license", family="solar"),
        knobs={"gen": ["refuse", "faithful"], "by_unit": {"prec-2": {"gen": "drop_number"}}},
    )
    return out, tmp_path, a, s, (c, r, b)


def compare(out, tmp, refs, licenses=("Apache-2.0",)):
    return T.run(
        "compare",
        {"arms": refs, "training_licenses": list(licenses)},
        out,
        tmp / "run-cmp",
        outputs={"report": "gen-pilot-compare"},
    )


def report(out):
    d = T.art_dir(out, "rephrase", "gen-pilot-compare")
    return d, json.loads((d / "compare.json").read_text())


def test_compare_table_columns_license_cell_and_diff(arms):
    out, tmp, a, s, _ = arms
    rc, st, log = compare(out, tmp, [a, s])
    assert rc == 0, log
    d, rep = report(out)
    rows = {r["model"]: r for r in rep["rows"]}
    assert set(rows) == {"qwen-x", "solar-x"}
    qa, sa = rows["qwen-x"], rows["solar-x"]
    assert qa["license_allowed"] is True and sa["license_allowed"] is False
    assert (
        "파일럿 측정용" in sa["considerations"]["pilot_note"]
        and "Q2-161" in sa["considerations"]["pilot_note"]
        and qa["considerations"]["pilot_note"] is None
    )
    assert (
        qa["metrics"]["c1_pass_first"]["rate"] == 1.0
        and sa["metrics"]["c1_pass_first"]["rate"] < 1.0
    ), "solar 갈래는 첫 시도 거절·숫자 누락이 있음"
    assert (
        sa["metrics"]["retry_recovery"]["recovered"] >= 1
        and sa["metrics"]["refusal_empty_rate"] > 0
    )
    assert qa["audit_accuracy"] is None and sa["audit_accuracy"] is None, (
        "사람 감사 칸은 입력이 없으면 null(재지 않음)"
    )
    assert qa["metrics"]["c2_pass_aux"]["note"].startswith("보조")
    md = (d / "compare.md").read_text(encoding="utf-8")
    assert (
        "추천은 없습니다" in md
        and "재지 않음" in md
        and "학습 허용 목록 밖" in md
        and "2차 통과(보조·자기 판정)" in md
    )
    assert (
        (d / "compare.tsv")
        .read_text()
        .splitlines()[0]
        .startswith("tool\tmodel\tn_units\tc1_pass_first")
    )
    diff = {x["metric"]: x for x in rep["diff"]}
    assert (
        diff["c1_pass_first"]["n_pairs"] == 4
        and diff["c1_pass_first"]["a"] == "qwen-x"
        and diff["c1_pass_first"]["est"] > 0
    )
    assert (
        diff["c1_pass_first"]["lo"] <= diff["c1_pass_first"]["est"] <= diff["c1_pass_first"]["hi"]
    )
    assert CK.postcheck(d, out=out) == []
    # 같은 입력 다시 → 캐시
    rc, st, _ = compare(out, tmp, [a, s])
    assert st["cached"] == {"report": True}
    # 열 순서는 도구 이름·모델 이름 순(입력 순서에 안 흔들림)
    rc, st, _ = compare(out, tmp, [s, a])
    assert rc == 0 and [r["model"] for r in report(out)[1]["rows"]] == ["qwen-x", "solar-x"]


def test_compare_setup_mismatch_names_the_differing_field(arms):
    out, tmp, a, _, (c, r, b) = arms
    other = arm(out, c, r, b, tmp, "c", T.model("solar-x"), boundary_terms=["이상"])
    rc, st, log = compare(out, tmp, [a, other])
    assert rc == 2 and st["error_type"] == "compare_setup_mismatch", log
    assert "setup_params_sha256" in json.dumps(st["failures"], ensure_ascii=False)


def test_compare_rejects_non_pilot_ledger(arms):
    out, tmp, a, s, _ = arms
    d = Path(out) / a["path"][len("<output>/") :]
    uj = json.loads((d / "units.json").read_text())
    uj["scope"] = "all"
    (d / "units.json").write_text(json.dumps(uj), encoding="utf-8")
    rc, st, log = compare(out, tmp, [a, s])
    assert rc == 2 and "compare.pilot_only" in json.dumps(st["failures"]), log


def test_compare_recompute_catches_copied_or_tampered_numbers(arms):
    out, tmp, a, s, _ = arms
    rc, _, log = compare(out, tmp, [a, s])
    assert rc == 0, log
    d, rep = report(out)
    p = RephraseParams.model_validate({"arms": [a, s]})
    assert CP.post_report(GENTOOL, d, out, p) == []
    # 장부 measure 를 그대로 옮기는 대역 — 장부 한 줄을 바꾼 fixture 에서 재계산과 갈려 잡힌다
    ad = Path(out) / s["path"][len("<output>/") :]
    lines = list(F.iter_shards(ad / "units"))
    for ln in lines:
        ln["status"] = "generated" if ln["status"] != "generated" else "check_failed"
    F.write_sharded(ad / "units", lines)
    found = CP.post_report(GENTOOL, d, out, p)
    assert "compare.recompute" in {x.item for x in found}


def test_compare_precheck_requires_ledger_type(arms):
    out, tmp, a, s, (c, _, _) = arms
    rc, st, log = T.run("compare", {"arms": [c]}, out, tmp / "bad", outputs={"report": "x"})
    assert rc == 2 and st["error_type"] == "input_missing", log


# ───────────────────────────── 선언 · 사본 ─────────────────────────────


def test_tool_toml_matches_models_and_declares_gen_agent_image():
    assert toolspec.compare() == [] and toolspec.copies_diff() == []
    import tomllib

    t = tomllib.loads((REPO / "tools/rephrase/tool.toml").read_text(encoding="utf-8"))
    assert (
        t["tool"]["image"] == "pmodel/gen-agent"
        and t["commands"]["generate"]["network"] is True
        and t["commands"]["compare"]["network"] is False
    )
    assert t["tool"]["determinism"] == "nondeterministic" and t["tool"]["seeded"] is True
    assert "tools/rephrase/pack" in t["source"]["include"] and t["tool"]["commands"] == [
        "generate",
        "compare",
        "audit_import",
        "rejudge",
        "judge_compare",
    ]
    # 판정 방식 비교 명령 셋(rephrase.md §14.1) — rejudge 만 판정 끝점에 닿음
    assert (
        t["commands"]["audit_import"]["network"] is False
        and t["commands"]["rejudge"]["network"] is True
        and t["commands"]["judge_compare"]["network"] is False
    )


@pytest.mark.parametrize(
    "rel", ["_frame.py", "_vendor/manifest.py", "_vendor/keyindex.py", "_vendor/__init__.py"]
)
def test_shared_modules_identical_with_chunk_and_derive(rel):
    a = (REPO / "tools/rephrase/src/pmodel_rephrase" / rel).read_bytes()
    assert a == (REPO / "tools/chunk/src/pmodel_chunk" / rel).read_bytes()
    if rel != "_vendor/__init__.py":
        assert a == (REPO / "tools/derive/src/pmodel_derive" / rel).read_bytes()


def test_all_skills_load_and_have_version_one():
    from pmodel_rephrase import gencore as G
    from pmodel_rephrase import units as U

    names = sorted(p.name for p in U.SKILLS_DIR.iterdir())
    assert len(names) == 15 and all(n.startswith(("rp-", "rj-")) for n in names)
    for n in names:
        sk = G.load_skill(U.SKILLS_DIR, n)
        assert sk.version >= 1 and len(sk.body) > 60
    for body in (
        G.load_skill(U.SKILLS_DIR, "rp-base").body,
        G.load_skill(U.SKILLS_DIR, "rj-base").body,
    ):
        assert "숫자" in body and "경계어" in body
    assert (
        "양태" in G.load_skill(U.SKILLS_DIR, "rp-base").body
        and "덧붙인 설명" in G.load_skill(U.SKILLS_DIR, "rp-base").body
    )


def test_no_exam_question_text_or_absolute_paths_in_package():
    for p in (REPO / "tools/rephrase").rglob("*"):
        if p.is_file() and p.suffix in (".py", ".md", ".txt", ".toml"):
            t = p.read_text(encoding="utf-8")
            assert "/DATA/" not in t or p.name.startswith("test_"), p
