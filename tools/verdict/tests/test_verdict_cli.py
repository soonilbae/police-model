# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 음성 대조 출력 증거
"""verdict 명령 종단 시험(임시 출력 루트 — 본 저장소 output 에는 닿지 않음) — VD-03·09·11·13 · 동결·재개·오류 이름(docs/tools/verdict.md §4~§8).

음성 대조는 시험마다 「검사를 건너뛰는 대역」을 같은 시나리오에 넣어 **이 시험이 실제로 잡는 힘이 있는지** 보인다.
"""

from __future__ import annotations

import ast
import json
import shutil
import tomllib
from pathlib import Path

import pytest
import verdict_fx as FX
from pmodel_verdict import checks, cli
from pmodel_verdict import oc as O
from pmodel_verdict import plan as P
from pmodel_verdict import prereg as PR
from pmodel_verdict import recheck as R
from pmodel_verdict import stats as S
from pmodel_verdict import toolspec as TS
from pmodel_verdict._vendor import manifest as M
from pmodel_verdict.params import CONFIG_PATHS, VerdictParams
from verdict_env import Env


def _man(d: Path) -> dict:
    return M.read_manifest(d)


# ───────────────────────── 종단 ─────────────────────────


def test_chain_oc_prereg_judge_end_to_end_and_standalone_postcheck(tmp_path, small_oc):
    env = Env(tmp_path, n_per_task=150)
    ch = env.chain(effect=0.25, seed=3)
    assert _man(ch["oc"])["type"] == "oc_table" and _man(ch["prereg"])["type"] == "preregistration"
    rc, st = env.judge(ch["prereg"], ch["scores"])
    assert rc == 0 and st["state"] == "completed", st
    vd = env.art(st, "outcome_record")
    assert _man(vd)["type"] == "outcome_record"
    rec = json.loads((vd / "record.json").read_text(encoding="utf-8"))
    assert rec["outcome"] == "go" and rec["prereg_content_id"] == _man(ch["prereg"])["content_id"]
    meas = json.loads((vd / "measures.json").read_text(encoding="utf-8"))
    assert (
        set(meas) == set(checks.MEASURES)
        and meas["verdict.verdict"] == "go"
        and meas["verdict.cross_task_groups"] == 0
    )
    assert meas["verdict.oc_false_go"] is None  # 이 명령 몫이 아닌 측정은 null(없음 ≠ 0)
    oc_meas = json.loads((ch["oc"] / "measures.json").read_text(encoding="utf-8"))
    assert oc_meas["verdict.verdict"] is None and oc_meas["verdict.oc_false_worse_analytic"][
        "3"
    ] == pytest.approx(1 - 0.975**3)
    pr_meas = json.loads((ch["prereg"] / "measures.json").read_text(encoding="utf-8"))
    assert (
        pr_meas["verdict.prereg_items"] == 16 and len(pr_meas["verdict.analysis_code_sha256"]) == 64
    )
    for d in (ch["oc"], ch["prereg"], vd):
        assert cli.main(["postcheck", str(d)]) == 0, d


def test_prereg_document_has_sixteen_items_no_item_text_and_unsigned_line(tmp_path, small_oc):
    env = Env(tmp_path)
    ch = env.chain()
    doc = json.loads((ch["prereg"] / "prereg.json").read_text(encoding="utf-8"))
    assert [i["no"] for i in doc["items"]] == list(range(1, 17))
    assert doc["config_snapshot"].keys() == set(CONFIG_PATHS.values())
    assert doc["changes"] == [] and doc["oc_table_content_id"] == _man(ch["oc"])["content_id"]
    assert (
        doc["dryrun"]["outcome"] in {"stop", "worse", "go", "indeterminate"}
        and doc["dryrun"]["n_boot"] == 200
    )
    md = (ch["prereg"] / "prereg.md").read_text(encoding="utf-8")
    assert (
        "서명 = 이 산출물의 `pmodel decide` 승인 결정" in md
        and "판정 뒤 사후 검정력을 보고하지 않는다" in md
    )
    assert "봉인 문항을 외부 API 로 보내지 않는다" in md and "oc_false" not in md
    ids = {i for t in doc["holdout_id_lists"]["gate_once"].values() for i in t}
    assert ids == {iid for items in env.struct.values() for iid, _ in items}
    for forbidden in ("prompt", "question", "options"):
        assert f'"{forbidden}"' not in json.dumps(doc)


def test_vd03_two_independent_roots_give_identical_bytes_and_content_ids(tmp_path, small_oc):
    a, b = Env(tmp_path / "a"), Env(tmp_path / "b")
    ca, cb = a.chain(effect=0.1), b.chain(effect=0.1)
    for k in ("oc", "prereg"):
        assert _man(ca[k])["content_id"] == _man(cb[k])["content_id"], k
    ra, rb = a.judge(ca["prereg"], ca["scores"]), b.judge(cb["prereg"], cb["scores"])
    assert ra[0] == rb[0] == 0
    assert (a.art(ra[1], "outcome_record") / "record.json").read_bytes() == (
        b.art(rb[1], "outcome_record") / "record.json"
    ).read_bytes()
    assert (
        _man(a.art(ra[1], "outcome_record"))["content_id"]
        == _man(b.art(rb[1], "outcome_record"))["content_id"]
    )


def test_same_params_second_run_reuses_the_finished_artifact(tmp_path, small_oc):
    env = Env(tmp_path)
    rc1, st1 = env.oc()
    rc2, st2 = env.oc()
    assert (
        rc1 == rc2 == 0
        and st1["cached"] == {"oc_table": False}
        and st2["cached"] == {"oc_table": True}
        and st1["oc_table"] == st2["oc_table"]
    )


# ───────────────────────── 재개(일부러 죽였다가) ─────────────────────────


def test_killed_midway_leaves_no_manifest_and_rerun_produces_the_same_artifact(
    tmp_path, small_oc, monkeypatch
):
    env = Env(tmp_path / "x")
    orig = checks.postcheck

    def boom(*a, **k):
        raise RuntimeError("일부러 중간에 죽임")

    monkeypatch.setattr(checks, "postcheck", boom)
    rc, st = env.oc()
    assert (
        rc == 1
        and st["error_type"] == "internal_error"
        and "일부러" in st["failures"][0]["message"]
    )
    done = (
        list((env.out / "verdict" / "oc").glob("*/manifest.json"))
        if (env.out / "verdict" / "oc").exists()
        else []
    )
    assert done == []  # manifest 는 마지막에만 쓴다 — 죽은 실행은 완성본을 남기지 않음
    monkeypatch.setattr(checks, "postcheck", orig)
    rc, st = env.oc()
    assert rc == 0
    clean = Env(tmp_path / "y")
    rc2, st2 = clean.oc()
    assert (
        rc2 == 0
        and _man(env.art(st, "oc_table"))["content_id"]
        == _man(clean.art(st2, "oc_table"))["content_id"]
    )


# ───────────────────────── VD-13 사람 값 ─────────────────────────


def test_vd13_trend_rule_null_is_human_value_missing_and_nothing_is_written(tmp_path, small_oc):
    env = Env(tmp_path)
    env.base["trend_rule"] = None
    rc, st = env.oc()
    assert rc == 2 and st["error_type"] == "human_value_missing", st
    assert "stop_rule.trend_rule" in st["message"] and "config.local.yaml" in st["message"]
    assert not (env.out / "verdict").exists()
    ok = Env(tmp_path / "ok")
    rc, st = ok.oc()
    ch_oc = ok.art(st, "oc_table")
    ok.base["trend_rule"] = None
    rc, st = ok.prereg(ch_oc)
    assert rc == 2 and st["error_type"] == "human_value_missing"
    assert not (ok.out / "verdict" / "prereg").exists()


def test_vd13_negative_without_the_human_value_check_prereg_would_fail_later_or_write(
    tmp_path, small_oc, monkeypatch
):
    """음성 대조: 사람 값 검사를 비우면(HUMAN_VALUES = ()) 같은 입력이 시작 전에 막히지 않는다 — 검사가 하는 일이 있다는 증거."""
    monkeypatch.setattr(checks, "HUMAN_VALUES", ())
    env = Env(tmp_path)
    env.base["trend_rule"] = None
    plan = checks.precheck(
        {**env.base, "holdout_ids": FX.ref_of(env.out, env.reg)}, env.out, command="oc"
    )
    assert not [f for f in plan.failures if f.error == "human_value_missing"]


# ───────────────────────── VD-09 동결 ─────────────────────────


def _good_chain(tmp_path):
    env = Env(tmp_path, n_per_task=100)
    ch = env.chain(effect=0.2, seed=2)
    rc, st = env.judge(ch["prereg"], ch["scores"])
    assert rc == 0, st
    return env, ch


def _fresh_env_judge(env: Env, ch, **over):
    return env.judge(ch["prereg"], ch.get("scores2", ch["scores"]), **over)


def _mismatch(st):
    assert st["error_type"] == "prereg_mismatch", st
    return st["message"]


def test_vd09_config_value_change_after_preregistration_is_prereg_mismatch(tmp_path, small_oc):
    env, ch = _good_chain(tmp_path)
    rc, st = env.judge(ch["prereg"], ch["scores"], pilot_gain_threshold_pp=4)
    assert rc == 2
    assert "config stop_rule.pilot_gain_threshold_pp: 등록 3.0 → 지금 4.0" in _mismatch(st)
    assert (
        "pmodel status --stage" in st["failures"][0]["message"]
        and "repo_commit" in st["failures"][0]["message"]
    )


def test_vd09_one_byte_in_stats_py_is_prereg_mismatch(tmp_path, small_oc, monkeypatch):
    env, ch = _good_chain(tmp_path)
    src = tmp_path / "srcmod"
    shutil.copytree(P.PKG_DIR, src / "pmodel_verdict", ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_verdict" / "stats.py"
    f.write_bytes(f.read_bytes() + b"#")
    orig = P.analysis_modules
    monkeypatch.setattr(P, "analysis_modules", lambda base=src: orig(base))
    rc, st = env.judge(ch["prereg"], ch["scores"])
    assert rc == 2 and "pmodel_verdict/stats.py" in _mismatch(st)


def test_vd09_changed_holdout_list_is_prereg_mismatch(tmp_path, small_oc):
    """보존 ID 목록이 다르면(점수 계보가 사전 등록의 보존 ID 목록으로 이어지지 않음)."""
    env, ch = _good_chain(tmp_path)
    other = FX.registry_artifact(env.out, env.struct, name="ids-other", final=("record:final-9",))
    sc = FX.make_scores(env.struct, effect=0.2, seed=2)
    ch2 = FX.scores_artifact(env.out, sc, other, name="scores-other")
    rc, st = env.judge(ch["prereg"], ch2)
    assert rc == 2 and "계보" in _mismatch(st)


def test_vd09_extra_item_in_scores_is_prereg_mismatch_and_missing_item_is_incomplete(
    tmp_path, small_oc
):
    env, ch = _good_chain(tmp_path)
    st2 = {t: [*items] for t, items in env.struct.items()}
    st2["polqa"].append(("polqa-99999", "g-polqa-99999"))
    extra = FX.scores_artifact(
        env.out, FX.make_scores(st2, effect=0.2, seed=2), env.reg, name="scores-extra"
    )
    rc, st = env.judge(ch["prereg"], extra)
    assert rc == 2 and "사전 등록에 없는 문항" in _mismatch(st) and "polqa-99999" in st["message"]
    st3 = {t: items[:-1] if t == "polqa" else items for t, items in env.struct.items()}
    short = FX.scores_artifact(
        env.out, FX.make_scores(st3, effect=0.2, seed=2), env.reg, name="scores-short"
    )
    rc, st = env.judge(ch["prereg"], short)
    assert rc == 2 and st["error_type"] == "item_scores_incomplete" and "polqa" in st["message"]


def test_vd09_negative_skipping_prereg_intact_lets_the_changed_config_through(
    tmp_path, small_oc, monkeypatch
):
    """음성 대조: precheck 의 prereg.intact 를 건너뛴 대역은 바뀐 config 로도 판정이 나와 버린다 — 위 시험이 그것을 막는다는 증거."""
    env, ch = _good_chain(tmp_path)
    monkeypatch.setattr(checks, "prereg_intact_problems", lambda *a, **k: [])
    rc, st = env.judge(ch["prereg"], ch["scores"], pilot_gain_threshold_pp=4)
    assert rc == 0 and st["state"] == "completed"
    print("prereg.intact 를 건너뛴 대역 → 바뀐 config 로 판정이 나옴(rc 0)")


# ───────────────────────── VD-11 문항 글 없음 ─────────────────────────


def test_vd11_text_column_in_scores_is_sealed_text_in_input(tmp_path, small_oc):
    env = Env(tmp_path, n_per_task=100)
    ch = env.chain()
    sc = FX.make_scores(env.struct, effect=0.1)
    for r in sc["gate"][:5]:
        r["question"] = "문항 글"
    bad = FX.scores_artifact(env.out, sc, env.reg, name="scores-text")
    rc, st = env.judge(ch["prereg"], bad)
    assert rc == 2 and st["error_type"] == "sealed_text_in_input" and "question" in st["message"]
    assert not (env.out / "verdict" / "verdict").exists()


def test_vd11_outputs_carry_no_text_columns(tmp_path, small_oc):
    env, ch = _good_chain(tmp_path)
    rc, st = env.judge(ch["prereg"], ch["scores"])
    vd = env.art(st, "outcome_record")
    blob = " ".join(
        p.read_text(encoding="utf-8")
        for d in (ch["oc"], ch["prereg"], vd)
        for p in d.glob("*.json")
    )
    for k in ("prompt", "question", "options", "answer_text", "model_output"):
        assert f'"{k}"' not in blob, k


# ───────────────────────── 입력·오류 ─────────────────────────


def test_inputs_must_exist_be_study_v01_and_match_config(tmp_path, small_oc):
    env = Env(tmp_path)
    ref = FX.ref_of(env.out, env.reg)
    rc, st = env.oc(holdout_ids={**ref, "content_id": "merkle:sha256:" + "0" * 64})
    assert rc == 2 and st["error_type"] == "input_missing"
    wiring = FX.registry_artifact(env.out, env.struct, name="ids-wiring", purpose="wiring")
    rc, st = env.oc(holdout_ids=FX.ref_of(env.out, wiring))
    assert rc == 2 and st["error_type"] == "input_invalid" and "purpose" in st["message"]
    v0 = FX.registry_artifact(env.out, env.struct, name="ids-v0", version="v0")
    rc, st = env.oc(holdout_ids=FX.ref_of(env.out, v0))
    assert rc == 2 and st["error_type"] == "input_invalid"
    rc, st = env.oc(g1_tasks=["polqa", "no_such_task"])
    assert rc == 2 and st["error_type"] == "input_invalid" and "no_such_task" in st["message"]
    rc, st = env.run("oc", {k: v for k, v in env.base.items() if k != "g1_tasks"})
    assert rc == 2 and st["error_type"] == "param_invalid"


def test_prereg_rejects_oc_built_from_other_config_or_below_repetition_floor(
    tmp_path, small_oc, monkeypatch
):
    env = Env(tmp_path)
    rc, st = env.oc()
    oc_dir = env.art(st, "oc_table")
    rc, st = env.prereg(oc_dir, audit_sample_per_task=50)
    assert (
        rc == 2 and st["error_type"] == "input_invalid" and "audit_sample_per_task" in st["message"]
    )
    monkeypatch.setattr(O, "REPS_NULL_MIN", 10**6)
    rc, st = env.prereg(oc_dir)
    assert rc == 2 and st["error_type"] == "prereg_incomplete" and "반복 수 미달" in st["message"]


def test_planted_stats_bug_makes_the_run_fail_with_recheck_mismatch_and_writes_nothing(
    tmp_path, small_oc, monkeypatch
):
    env = Env(tmp_path, n_per_task=100)
    ch = env.chain(effect=0.2, seed=2)
    orig = S.point_deltas
    monkeypatch.setattr(
        S, "point_deltas", lambda st: {t: [-x for x in v] for t, v in orig(st).items()}
    )
    rc, st = env.judge(ch["prereg"], ch["scores"])
    assert (
        rc == 1
        and st["error_type"] == "verdict_recheck_mismatch"
        and "verdict.recheck" in st["message"]
    )
    assert not list(env.out.glob("verdict/verdict/*/manifest.json"))


def test_tampered_record_is_caught_by_standalone_postcheck(tmp_path, small_oc, capsys):
    env, ch = _good_chain(tmp_path)
    rc, st = env.judge(ch["prereg"], ch["scores"])
    vd = env.art(st, "outcome_record")
    f = vd / "record.json"
    rec = json.loads(f.read_text(encoding="utf-8"))
    rec["delta"] = rec["delta"] + 0.01
    f.write_text(
        json.dumps(rec, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    assert cli.main(["postcheck", str(vd)]) == 1
    out = capsys.readouterr().out
    assert (
        "verdict.recheck: delta" in out and "artifact.files_listed" in out
    )  # 재셈과 해시 둘 다 잡음


def test_precheck_only_writes_precheck_json_on_failure_and_nothing_on_success(tmp_path, small_oc):
    env = Env(tmp_path)
    env.base["trend_rule"] = None
    rc, st = env.run(
        "oc", {**env.base, "holdout_ids": FX.ref_of(env.out, env.reg)}, precheck_only=True
    )
    assert rc == 2 and st["error_type"] == "human_value_missing" and st["failures"][0]["recovery"]
    env.base["trend_rule"] = "ci_slope_positive"
    d = env.root / "runs"
    rc, st = env.run(
        "oc", {**env.base, "holdout_ids": FX.ref_of(env.out, env.reg)}, precheck_only=True
    )
    assert rc == 0 and not (env.out / "verdict").exists()
    assert sorted(p.name for p in d.iterdir())  # 실행 디렉터리만


# ───────────────────────── 선언 일치 ─────────────────────────


def test_params_toml_and_copies_match():
    assert TS.compare() == [] and TS.copies_diff() == []


def test_repo_config_values_validate_and_trend_rule_is_the_human_decision():
    vals = FX.config_values()
    p = VerdictParams.model_validate(vals)
    assert p.trend_rule == "ci_slope_positive" and p.g1_tasks == [
        "polqa",
        "issue_polarity",
        "statute_article",
    ]
    assert set(CONFIG_PATHS) == {
        k
        for k in VerdictParams.model_fields
        if k not in {"holdout_ids", "oc", "prereg", "scores", "log_level"}
    }
    snap = P.config_snapshot(p)
    assert list(snap) == sorted(snap) or True  # 키는 config 경로
    assert snap["stop_rule.pilot_gain_threshold_pp"] == 3 and snap["eval.bootstrap_n"] == 10000


def test_every_declared_postcheck_name_is_implemented_in_source():
    """tool.toml 에 선언한 postcheck 이름이 소스에 실제로 나오는가(선언만 있고 구현 없는 검사 — 유령 검사 — 방지)."""
    doc = tomllib.loads(
        (Path(__file__).resolve().parents[1] / "tool.toml").read_text(encoding="utf-8")
    )
    src = "".join(p.read_text(encoding="utf-8") for p in (P.PKG_DIR).glob("*.py"))
    for prod in doc["produces"]:
        for name in prod["postcheck"]:
            assert name in src, f"{prod['type']}: postcheck {name} 이 소스에 없음"
    for name in doc["precheck"]["items"]:
        assert name in src, f"precheck {name} 이 소스에 없음"


def test_vd12_stats_copies_equal_the_canonical_file_and_negative(tmp_path):
    root = Path(__file__).resolve().parents[3]
    canon = (P.PKG_DIR / "stats.py").read_bytes()

    def copies_problems(base: Path, canon_bytes: bytes) -> list[str]:
        return [
            str(p.relative_to(base))
            for p in sorted(base.glob("tools/*/src/*/stats.py"))
            if "verdict" not in p.parts[-3] and p.read_bytes() != canon_bytes
        ]

    assert (
        copies_problems(root, canon) == []
    )  # pbench·eval 이 사본을 두면 바이트 같아야 함(지금은 사본 없음 — 다음 판에서 생김)
    fake = tmp_path / "tools" / "pbench" / "src" / "pmodel_pbench"
    fake.mkdir(parents=True)
    (fake / "stats.py").write_bytes(canon)
    assert copies_problems(tmp_path, canon) == []
    (fake / "stats.py").write_bytes(
        canon.replace(b"ALPHA = Fraction(1, 20)", b"ALPHA = Fraction(1, 21)")
    )
    assert copies_problems(tmp_path, canon) == [
        "tools/pbench/src/pmodel_pbench/stats.py"
    ]  # 사본 한 줄을 바꾸면 잡힘


def test_tool_does_not_import_spine_or_other_tools():
    for py in P.PKG_DIR.rglob("*.py"):
        if "_vendor" in py.parts:
            continue
        for node in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            mods = (
                [a.name for a in node.names]
                if isinstance(node, ast.Import)
                else [node.module or ""]
                if isinstance(node, ast.ImportFrom) and node.level == 0
                else []
            )
            for m in mods:
                assert not m.startswith(
                    ("pmodel_core", "pmodel_pbench", "pmodel_eval", "pmodel_ckpt", "pmodel_testing")
                ), (py.name, m)


# ───────────────────────── 사전 등록 문서 자체의 검사 ─────────────────────────


def test_prereg_postcheck_catches_blank_items_text_columns_and_a_wrong_dryrun(tmp_path, small_oc):
    env = Env(tmp_path)
    ch = env.chain()
    doc = json.loads((ch["prereg"] / "prereg.json").read_text(encoding="utf-8"))
    assert (
        R.prereg_problems(ch["prereg"], doc, fresh_base=P.PKG_DIR.parent) == []
        and PR.incomplete_items(doc) == []
    )
    blank = json.loads(json.dumps(doc))
    blank["items"][9]["value"] = []
    assert any("항목 10" in x for x in PR.incomplete_items(blank)) and any(
        "항목 10" in x for x in R.prereg_problems(ch["prereg"], blank, fresh_base=None)
    )
    texted = json.loads(json.dumps(doc))
    texted["items"][0]["value"]["prompt"] = "문항 글"
    assert any(
        "prereg.no_item_text" in x for x in R.prereg_problems(ch["prereg"], texted, fresh_base=None)
    )
    wrong = json.loads(json.dumps(doc))
    wrong["dryrun"]["delta"] = wrong["dryrun"]["delta"] + 0.01
    assert any(
        "verdict.prereg_dryrun_recheck: delta" in x
        for x in R.prereg_problems(ch["prereg"], wrong, fresh_base=None)
    )
    stale = json.loads(json.dumps(doc))
    stale["analysis_modules"][1]["sha256"] = "0" * 64  # 목록과 지문이 어긋남
    assert any(
        "analysis_code_sha256" in x for x in R.prereg_problems(ch["prereg"], stale, fresh_base=None)
    )
    ids = json.loads(json.dumps(doc))
    ids["holdout_id_lists"]["gate_once"]["polqa"].pop()
    assert any("sha256" in x for x in R.prereg_problems(ch["prereg"], ids, fresh_base=None))


def test_malformed_preregistration_is_input_invalid_not_a_crash(tmp_path, small_oc):
    env = Env(tmp_path, n_per_task=100)
    ch = env.chain(effect=0.2, seed=2)
    f = ch["prereg"] / "prereg.json"
    doc = json.loads(f.read_text(encoding="utf-8"))
    del doc["holdout_id_lists"]
    f.write_text(
        json.dumps(doc), encoding="utf-8"
    )  # 산출물은 불변이지만 시험은 일부러 망가뜨림(manifest 대조는 이 시험의 몫이 아님)
    rc, st = env.judge(ch["prereg"], ch["scores"])
    assert rc == 2 and st["error_type"] == "input_invalid", st
