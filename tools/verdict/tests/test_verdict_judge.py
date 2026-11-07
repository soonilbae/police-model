# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 음성 대조 출력 증거
"""판정(judge.py)과 독립 재셈(recheck.py) 단위 시험 — VD-10(postcheck 독립성)·VD-11(문항 글 없음) 포함(docs/tools/verdict.md §6·§8).

독립 재셈은 stats·table·judge 를 import 하지 않으므로, stats 에 부호 오류를 심은 대역은 기록과 재셈이 어긋나 잡혀야 한다.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
import verdict_fx as FX
from pmodel_verdict import judge as J
from pmodel_verdict import plan as P
from pmodel_verdict import recheck as R
from pmodel_verdict import stats as S

PKG = Path(J.__file__).resolve().parent


def _cfg(spec: J.Spec) -> dict:
    return {
        "tasks": list(spec.tasks), "weight_mode": spec.weight_mode, "worse_mode": spec.worse_mode, "stop_threshold_pp": spec.stop_threshold_pp,
        "trend_rule": spec.trend_rule, "checkpoints": list(spec.checkpoints), "n_boot": spec.n_boot, "pilot_seeds": spec.pilot_seeds, "subject_subscores": True,
    }  # fmt: skip


def _judge(sc, spec=None, **kw):
    spec = spec or FX.spec(n_boot=300)
    return J.run_judgement(
        sc["gate"], sc["curve"], sc["bpb"], spec, prereg_id=kw.get("prereg_id", "P"), test_id="T"
    ), spec


def _recheck(rec, sc, spec, prereg_id="P"):
    new = R.recompute_judgement(sc["gate"], sc["curve"], sc["bpb"], _cfg(spec), prereg_id, "T")
    return R.compare_record(rec, new, list(spec.tasks))


# ───────────────────────── 판정 결과 ─────────────────────────


def test_strong_positive_effect_is_go():
    st = FX.structure(200)
    rec, _ = _judge(FX.make_scores(st, effect=0.25, seed=3))
    assert rec["outcome"] == "go" and rec["cell"] == "go"
    assert rec["delta"] > 0.2 and rec["ci_low"] > 0
    assert rec["seed_agree"] is True and set(rec["per_seed"]) == {"0", "1"}
    assert rec["trend"]["positive"] is True and rec["bpb"]["improves"] is True
    assert "go" in rec["sentence"] and "시드 2개" in rec["sentence"]


def test_all_tasks_strongly_negative_is_stop_before_worse():
    """중단(①)이 악화(②)보다 앞 — 모든 과제가 크게 음수여도 첫 칸은 중단."""
    rec, _ = _judge(FX.make_scores(FX.structure(200), effect=-0.2, seed=4))
    assert rec["outcome"] == "stop" and rec["cell"] == "stop"
    assert all(v["ci_high"] < 0 for v in rec["tasks"].values())


def test_one_task_negative_is_worse():
    rec, _ = _judge(
        FX.make_scores(
            FX.structure(200),
            effect={"issue_polarity": 0.3, "polqa": -0.3, "statute_article": 0.3},
            seed=5,
        )
    )
    assert rec["outcome"] == "worse" and rec["cell"] == "worse"
    assert rec["tasks"]["polqa"]["ci_high"] < 0 < rec["tasks"]["issue_polarity"]["ci_low"]


def test_worse_mode_indeterminate_maps_the_worse_cell_to_indeterminate():
    rec, _ = _judge(
        FX.make_scores(
            FX.structure(200),
            effect={"issue_polarity": 0.3, "polqa": -0.3, "statute_article": 0.3},
            seed=5,
        ),
        FX.spec(n_boot=300, worse_mode="indeterminate"),
    )
    assert rec["cell"] == "worse" and rec["outcome"] == "indeterminate"


def test_seed_disagreement_is_indeterminate():
    sc = FX.make_scores(FX.structure(150), effect=0.0, seed=6)
    for kind in ("gate", "curve"):
        for r in sc[kind]:
            if r["model_role"] == "B1":
                r["correct"] = 1 if r["seed"] == 0 else 0
    for r in sc["bpb"]:
        if r["model_role"] == "B1":
            r["bpb"] = 0.5 if r["seed"] == 0 else 1.5
    rec, _ = _judge(sc)
    assert (
        rec["seed_agree"] is False
        and rec["cell"] == "seed_disagree"
        and rec["outcome"] == "indeterminate"
    )
    assert rec["per_seed"]["0"]["outcome"] != rec["per_seed"]["1"]["outcome"]


def test_validity_failure_when_cluster_and_item_intervals_disagree():
    st = FX.structure(240, group_sizes=(8, 10, 12))
    rec, _ = _judge(FX.make_scores(st, effect=0.05, group_sd=0.45, seed=1), FX.spec(n_boot=500))
    assert rec["validity"]["failed"] and rec["validity"]["cluster_vs_item_disagree"]
    assert rec["cell"] == "validity_failed" and rec["outcome"] == "indeterminate"


def test_deterministic_and_seed_changes_with_prereg_id():
    sc = FX.make_scores(FX.structure(120), effect=0.1, seed=2)
    a, _ = _judge(sc)
    b, _ = _judge(sc)
    assert a == b
    c, _ = _judge(sc, prereg_id="P2")
    assert c["ci_low"] != a["ci_low"] or c["ci_high"] != a["ci_high"]


def test_subjects_columns_and_polarity_are_reported_not_judged():
    rec, _ = _judge(FX.make_scores(FX.structure(160), effect=0.1, seed=7, with_flags=True))
    subj = rec["subjects"]["polqa"]
    assert set(subj) == set(FX.SUBJECTS)
    s0 = next(iter(subj.values()))
    assert (
        s0["B0"]["wilson"][0] <= s0["B0"]["estimate"] <= s0["B0"]["wilson"][1]
        and "jeffreys" in s0["B0"]
        and s0["mcnemar_midp"]
    )
    assert (
        rec["validity"]["polarity"]["rule"] == "report_only"
        and rec["validity"]["polarity"]["gap"] is not None
    )
    cols = rec["contamination_columns"]
    assert (
        set(cols) == {"all", "time_split", "probe_positive_excluded"}
        and cols["time_split"]["available"]
        and cols["probe_positive_excluded"]["available"]
    )
    assert rec["main_vs_gate"]["difference"] == pytest.approx(
        rec["main_vs_gate"]["main_last_delta"] - rec["main_vs_gate"]["gate_delta"]
    )


def test_missing_probe_column_is_marked_unavailable_not_zero():
    rec, _ = _judge(FX.make_scores(FX.structure(100), effect=0.1, seed=8))
    cols = rec["contamination_columns"]
    assert cols["time_split"]["available"] is True  # 시점 분리 표시는 필수 — 위 기본 재료가 붙임
    assert (
        cols["probe_positive_excluded"]["available"] is False
    )  # 탐침 양성 표시는 선택 칸 — 없음 ≠ 0
    assert rec["validity"]["time_split_check"] == "ran"


# ───────────────────── D2-0398 ① 시점 분리 표시 없으면 판정 거부 ─────────────────────


def test_d2_0398_missing_time_split_column_rejects_the_judgement():
    """음성 대조 — 표시 칸이 통째로 없는 점수는 옛날처럼 조용히 넘어가지 않고 거부된다(양성 대조: 같은 재료에 칸을 붙이면 판정이 나온다)."""
    st = FX.structure(100)
    ok = FX.make_scores(st, effect=0.1, seed=8)
    rec, _ = _judge(ok)
    bare = FX.make_scores(st, effect=0.1, seed=8, time_split=False)
    assert all("time_split" not in r for r in bare["gate"])
    with pytest.raises(J.TimeSplitMissing, match="시점 분리"):
        _judge(bare)
    print("음성 대조[시점 분리 칸 없음] →", J.time_split_problem(J._items(bare["gate"], "correct")))


def test_d2_0398_partially_marked_time_split_is_also_rejected():
    """일부 문항에만 표시가 있으면 나머지를 「아님」으로 치게 되므로 같이 거부(조용한 대체 금지)."""
    sc = FX.make_scores(FX.structure(60), effect=0.1, seed=8)
    for r in sc["gate"]:
        if r["item_id"] == "polqa-00005":
            del r["time_split"]
    with pytest.raises(J.TimeSplitMissing, match="polqa-00005"):
        _judge(sc)


def test_d2_0398_no_post_release_items_is_recorded_not_silently_skipped():
    """표시 칸은 다 있으나 공개일 뒤 문항이 하나도 없으면(모두 false) 거부하지는 않되 기록에 「검사가 돌지 못함」을 남긴다(없음 ≠ 0)."""
    sc = FX.make_scores(FX.structure(100), effect=0.1, seed=8)
    for r in sc["gate"]:
        r["time_split"] = False
    rec, _ = _judge(sc)
    assert rec["validity"]["time_split_check"] == "not_run_no_post_release_items"
    assert rec["validity"]["time_split_sign_flip"] is None
    assert rec["contamination_columns"]["time_split"]["available"] is False


def test_d2_0407_not_run_time_split_is_loudly_noted_in_record_and_summary_and_recheck_guards_it():
    """D2-0407 — 공개일 뒤 문항이 없는 과제가 있어 시점 분리 열을 못 세면: 판정은 막지 않고, 기록(notice)·결과 요약 문장에 그 사실이 있다.
    음성 대조: 문구를 지운 기록(옛 동작)은 독립 재셈이 잡는다. 양성 대조: 열을 셀 수 있으면 문구 없음(null)."""
    st = FX.structure(100)
    sc = FX.make_scores(st, effect=0.1, seed=8)
    for r in sc["gate"]:
        if (
            r["task"] == "polqa"
        ):  # 과제 하나만 공개일 뒤 문항이 없음 — 다른 과제에는 있어도 열 전체를 못 셈
            r["time_split"] = False
    rec, spec = _judge(sc)
    v = rec["validity"]
    assert v["time_split_check"] == "not_run_no_post_release_items"
    assert v["time_split_tasks_without_post_release_items"] == ["polqa"]
    assert "시점 분리 검사를 하지 못함(공개일 뒤 문항 없음)" in v["time_split_notice"]
    assert v["time_split_notice"] in rec["sentence"] and rec["outcome"] in rec["sentence"]
    assert _recheck(rec, sc, spec) == []
    print("시점 분리 못 돎 요약 →", rec["sentence"][-120:])
    # 음성 대조 — 옛 동작(조용히 기록만)이면 재셈이 잡는다
    old = {**rec, "validity": {**v, "time_split_notice": None}}
    assert any("time_split_notice" in d for d in _recheck(old, sc, spec))
    old2 = {**rec, "sentence": rec["sentence"].replace(v["time_split_notice"], "")}
    assert any("time_split_notice" in d for d in _recheck(old2, sc, spec))
    # 양성 대조 — 셀 수 있으면 문구 없음
    ok, _ = _judge(FX.make_scores(st, effect=0.1, seed=8))
    assert ok["validity"]["time_split_notice"] is None
    assert ok["validity"]["time_split_tasks_without_post_release_items"] == []
    assert "시점 분리" not in ok["sentence"]


def test_d2_0398_independent_recheck_flags_scores_without_time_split():
    """독립 재셈의 안전망 — 표시 없는 점수로 만든 기록(옛 코드 대역)을 postcheck 쪽이 따로 잡는다."""
    st = FX.structure(100)
    bare = FX.make_scores(st, effect=0.1, seed=8, time_split=False)
    spec = FX.spec(n_boot=300)
    ok_rec, _ = _judge(FX.make_scores(st, effect=0.1, seed=8))
    diff = _recheck(ok_rec, bare, spec)
    assert any("time_split_missing" in d for d in diff), diff


# ───────────────────────── 입력 검사 ─────────────────────────


def test_vd11_text_columns_are_rejected():
    sc = FX.make_scores(FX.structure(60), effect=0.1)
    sc["gate"][3]["prompt"] = "x"
    with pytest.raises(J.TextInInput):
        J.run_judgement(
            sc["gate"], sc["curve"], sc["bpb"], FX.spec(n_boot=100), prereg_id="P", test_id="T"
        )
    for key in ("question", "options", "answer", "model_output"):
        assert J.forbidden_keys_in([{"item_id": "a", key: "x"}]) == [key]


def test_missing_scores_are_not_filled_with_wrong_answers():
    sc = FX.make_scores(FX.structure(60), effect=0.1)
    sc["gate"] = [
        r
        for r in sc["gate"]
        if not (r["item_id"] == "polqa-00007" and r["model_role"] == "B1" and r["seed"] == 1)
    ]
    with pytest.raises(J.ScoreError, match="polqa-00007"):
        J.run_judgement(
            sc["gate"], sc["curve"], sc["bpb"], FX.spec(n_boot=100), prereg_id="P", test_id="T"
        )


def test_seed_count_must_match_the_preregistered_number():
    sc = FX.make_scores(FX.structure(60), effect=0.1, seeds=(0, 1, 2))
    with pytest.raises(J.ScoreError, match="시드 수"):
        J.run_judgement(
            sc["gate"], sc["curve"], sc["bpb"], FX.spec(n_boot=100), prereg_id="P", test_id="T"
        )


# ───────────────────────── VD-10 독립 재셈 ─────────────────────────


@pytest.mark.parametrize(
    ("effect", "seed", "flags"), [(0.25, 3, False), (-0.2, 4, False), (0.1, 7, True)]
)
def test_independent_recheck_reproduces_the_record_bit_for_bit(effect, seed, flags):
    sc = FX.make_scores(FX.structure(120), effect=effect, seed=seed, with_flags=flags)
    rec, spec = _judge(sc)
    assert _recheck(rec, sc, spec) == []


def test_independent_recheck_reproduces_cross_task_groups_and_by_items_weighting():
    st = FX.structure(100)
    st["polqa"][0] = (st["polqa"][0][0], st["statute_article"][0][1])  # 한 묶음이 두 과제에 걸침
    sc = FX.make_scores(st, effect=0.1, seed=11)
    spec = FX.spec(n_boot=300, weight_mode="by_items")
    rec, _ = _judge(sc, spec)
    assert rec["sensitivity"]["cross_task_groups"] == 1
    assert _recheck(rec, sc, spec) == []


def test_vd10_planted_sign_error_in_stats_is_caught_by_the_independent_recheck(monkeypatch):
    sc = FX.make_scores(FX.structure(120), effect=0.1, seed=3)
    orig = S.point_deltas
    monkeypatch.setattr(
        S, "point_deltas", lambda st: {t: [-x for x in v] for t, v in orig(st).items()}
    )
    rec, spec = _judge(sc)
    monkeypatch.undo()
    diff = _recheck(rec, sc, spec)
    assert diff and any("delta" in d for d in diff)
    print("심은 부호 오류 →", diff[0])


def test_vd10_planted_interval_index_error_is_caught(monkeypatch):
    """stats.ci_bounds 에 v1 식 색인(비대칭)을 심으면 기록의 구간이 재셈(대칭 색인)과 달라진다."""
    sc = FX.make_scores(FX.structure(120), effect=0.1, seed=3)

    def v1_bounds(values, alpha=S.ALPHA):
        s = sorted(float(v) for v in values)
        n = len(s)
        return s[max(0, int(0.025 * n) - 1)], s[min(n - 1, int(0.975 * n))]

    monkeypatch.setattr(S, "ci_bounds", v1_bounds)
    rec, spec = _judge(sc, FX.spec(n_boot=999))
    monkeypatch.undo()
    assert _recheck(rec, sc, spec) != []


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            out.add(
                ("." * node.level)
                + (node.module or "")
                + "|"
                + ",".join(a.name for a in node.names)
            )
        elif isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
    return out


def _forbidden_import_problems(src: str) -> list[str]:
    tree = ast.parse(src)
    probs = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level >= 1:
            names = [a.name for a in node.names] if not node.module else [node.module]
            probs += [n for n in names if n.split(".")[0] in {"stats", "table", "judge", "oc"}]
        elif isinstance(node, ast.Import):
            probs += [
                a.name
                for a in node.names
                if a.name.split(".")[-1] in {"stats", "table", "judge", "oc"}
            ]
    return probs


def test_vd10_recheck_does_not_import_the_modules_it_checks_static():
    assert _forbidden_import_problems((PKG / "recheck.py").read_text(encoding="utf-8")) == []
    allowed_top = {
        "__future__",
        "hashlib",
        "json",
        "math",
        "collections.abc",
        "fractions",
        "pathlib",
        "typing",
        "numpy",
    }
    for imp in _imports(PKG / "recheck.py"):
        mod = imp.split("|")[0]
        assert mod in allowed_top or mod == ".", imp
    assert any(
        i.startswith(".|") and "fakegen" in i for i in _imports(PKG / "recheck.py")
    )  # 가짜 자료 생성기는 통계 코드가 없는 별도 파일
    fake = (PKG / "fakegen.py").read_text(encoding="utf-8")
    assert _forbidden_import_problems(fake) == []


def test_vd10_negative_a_recheck_that_imports_stats_is_detected_statically():
    """음성 대조: recheck 가 stats 를 import 하는 대역(자기 인증 — v1 L10)을 같은 정적 검사가 잡는다."""
    src = (PKG / "recheck.py").read_text(encoding="utf-8")
    assert _forbidden_import_problems(src + "\nfrom . import stats\n") == ["stats"]
    assert _forbidden_import_problems(src + "\nfrom .table import decide\n") == ["table"]
    assert _forbidden_import_problems(src + "\nfrom . import judge as J\n") == ["judge"]
    print("recheck 대역 + `from . import stats` → 정적 검사가 잡음")


def test_analysis_modules_are_the_three_frozen_files():
    assert P.ANALYSIS_MODULES == (
        "pmodel_verdict/judge.py",
        "pmodel_verdict/stats.py",
        "pmodel_verdict/table.py",
    )
    mods = P.analysis_modules()
    assert [m["path"] for m in mods] == sorted(P.ANALYSIS_MODULES) and all(
        len(m["sha256"]) == 64 for m in mods
    )
    sha = P.analysis_code_sha256(mods)
    changed = [dict(m) for m in mods]
    changed[1] = {**changed[1], "sha256": "0" * 64}
    assert P.analysis_code_sha256(changed) != sha
