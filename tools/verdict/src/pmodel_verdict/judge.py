# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818 — 모듈 한 글자 별칭(S·T·J·O·P)·계약 오류 이름(TextInInput)·판정 표의 원자 이름
"""판정(docs/tools/verdict.md §6) — 문항 단위 점수 → `outcome_record` 본문. **분석 코드 고정 대상**(stats.py·table.py·judge.py).

`prereg` 의 가짜 자료 판정과 `judge` 의 진짜 판정이 **같은 `run_judgement`** 를 부른다(코드가 결과보다 먼저 완성됐다는 증거 — 옛 규칙 문서 §9).
입력은 문항 글이 없는 점수 기록뿐이다: `{item_id, task, group_id, subject, stem_polarity, correct, seed, model_role}`
(학습 곡선 지점 기록은 `point` 를 더함, 정답 BPB 기록은 `bpb` 를 더함 — 판정 도구로 봉인 문항 글이 흘러오지 않게 글 칸은 거부).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import stats as S
from . import table as T

#: 점수 기록이 가질 수 없는 칸(문항 글·보기·프롬프트·모델 출력) — 하나라도 있으면 `sealed_text_in_input`
FORBIDDEN_TEXT_KEYS = frozenset(
    {
        "prompt",
        "question",
        "options",
        "choices",
        "choice",
        "text",
        "answer",
        "answer_text",
        "stem",
        "context",
        "passage",
        "instruction",
        "response",
        "output",
        "model_output",
        "expected_answer",
        "extracted_answer",
        "title",
    }
)
SCORE_KEYS = (
    "item_id",
    "task",
    "group_id",
    "subject",
    "stem_polarity",
    "correct",
    "seed",
    "model_role",
)
OPTIONAL_KEYS = ("point", "time_split", "probe_positive")
BPB_KEYS = ("item_id", "task", "group_id", "seed", "model_role", "bpb")
MODEL_ROLES = ("B0", "B1")


class ScoreError(ValueError):
    """점수 기록이 모자라거나 모양이 틀림 → `item_scores_incomplete`."""


class TextInInput(ValueError):
    """점수 기록에 문항 글 칸이 있음 → `sealed_text_in_input`."""


class TimeSplitMissing(ValueError):
    """판정 몫 문항 가운데 「시점 분리」 표시(공개일 뒤 문항인가)가 없는 것이 있음 → `time_split_missing`(D2-0398 ①)."""


def time_split_notice(tasks_without: Sequence[str]) -> str:
    """시점 분리 열을 셀 수 없을 때 판정 기록·결과 요약에 적는 한 줄(D2-0407). 과제가 없으면(표시 칸만 없는 경우는 거부되므로 드묾) 과제 이름 없이."""
    who = f"과제 {', '.join(tasks_without)} 는 " if tasks_without else "이 과제는 "
    return (
        f"{who}시점 분리 검사를 하지 못함(공개일 뒤 문항 없음) — 점수 향상이 시험 문항을 미리 본 효과인지 가리는 이 검사가 이번 판정에서 돌지 못했으니 "
        "결과를 읽을 때 그 몫을 따로 감안해야 함"
    )


def time_split_problem(items: Mapping[str, Mapping[str, Any]]) -> str | None:
    """시점 분리 표시가 **모든** 판정 몫 문항에 있어야 한다(없으면 문구, 있으면 None).

    일부만 있으면 표시 없는 문항을 「아님」으로 치게 되어 검사가 조용히 달라지므로 그것도 거부한다.
    """
    unmarked = sorted(i for i, it in items.items() if it["time_split"] is None)
    if not unmarked:
        return None
    return (
        f"판정 몫 문항 {len(items)}개 가운데 {len(unmarked)}개에 「시점 분리」 표시(모델 공개일 뒤에 나온 문항이면 true, 아니면 false)가 없습니다"
        f"(앞 3개 {unmarked[:3]}) — 이 표시가 없으면 점수 향상이 시험을 미리 본 효과인지 가려내는 검사를 돌릴 수 없어 판정하지 않습니다"
    )


@dataclass(frozen=True)
class Spec:
    """판정식 — 사전 등록에 적힌 값(config)에서 읽은 것만."""

    tasks: tuple[str, ...]
    weight_mode: str  # equal | by_items
    worse_mode: str  # worsened | indeterminate
    stop_threshold_pp: float
    trend_rule: str
    checkpoints: tuple[float, ...]
    n_boot: int
    pilot_seeds: int
    polqa_subject_subscores: bool = True

    @property
    def stop_threshold(self) -> float:
        return self.stop_threshold_pp / 100.0


def forbidden_keys_in(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    bad: set[str] = set()
    for r in rows:
        bad |= set(r) & FORBIDDEN_TEXT_KEYS
    return sorted(bad)


def check_rows(rows: Sequence[Mapping[str, Any]], kind: str) -> None:
    """kind = gate | curve | bpb. 글 칸 → TextInInput, 모양 틀림 → ScoreError."""
    bad = forbidden_keys_in(rows)
    if bad:
        raise TextInInput(f"점수 기록에 문항 글 칸이 있습니다: {bad}")
    need = BPB_KEYS if kind == "bpb" else SCORE_KEYS
    for i, r in enumerate(rows):
        miss = [k for k in need if k not in r]
        if miss:
            raise ScoreError(f"{kind} 기록 {i} 에 칸이 없음: {miss}")
        extra = sorted(set(r) - set(need) - set(OPTIONAL_KEYS if kind != "bpb" else ()))
        if extra:
            raise ScoreError(f"{kind} 기록 {i} 에 모르는 칸: {extra}")
        if r["model_role"] not in MODEL_ROLES:
            raise ScoreError(f"{kind} 기록 {i} 의 model_role {r['model_role']!r} ∉ {MODEL_ROLES}")
        if kind != "bpb" and r["correct"] not in (0, 1, True, False):
            raise ScoreError(f"{kind} 기록 {i} 의 correct 가 0/1 이 아님: {r['correct']!r}")
        if kind == "curve" and r["model_role"] == "B1" and r.get("point") is None:
            raise ScoreError(f"curve 기록 {i}(B1)에 point 가 없음")


def _items(rows: Sequence[Mapping[str, Any]], value_key: str) -> dict[str, dict[str, Any]]:
    """item_id → {task, group, meta, v0, v1{(point, seed): 값}}. 중복·모순은 ScoreError."""
    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        it = out.setdefault(
            str(r["item_id"]),
            {
                "task": r["task"],
                "group": str(r["group_id"]),
                "subject": r.get("subject"),
                "polarity": r.get("stem_polarity"),
                "time_split": None,
                "probe_positive": None,
                "v0": None,
                "v1": {},
            },
        )
        if it["task"] != r["task"] or it["group"] != str(r["group_id"]):
            raise ScoreError(f"문항 {r['item_id']!r} 의 과제·묶음이 기록마다 다름")
        for k in ("time_split", "probe_positive"):
            if r.get(k) is not None:
                it[k] = bool(r[k])
        v = r[value_key]
        v = int(v) if value_key == "correct" else float(v)
        if r["model_role"] == "B0":
            if it["v0"] is not None:
                raise ScoreError(f"문항 {r['item_id']!r} 의 B0 기록이 둘 이상")
            it["v0"] = v
        else:
            key = (r.get("point"), r["seed"])
            if key in it["v1"]:
                raise ScoreError(
                    f"문항 {r['item_id']!r} 의 B1 기록이 같은 (지점, 시드) 에 둘 이상: {key}"
                )
            it["v1"][key] = v
    return out


def _seeds_of(items: Mapping[str, Mapping[str, Any]], point: Any) -> list[Any]:
    seeds = sorted({s for it in items.values() for (p, s) in it["v1"] if p == point}, key=str)
    if not seeds:
        raise ScoreError(f"지점 {point!r} 에 B1 기록이 없음")
    for iid, it in sorted(items.items()):
        if it["v0"] is None:
            raise ScoreError(f"문항 {iid!r} 에 B0 기록이 없음")
        miss = [s for s in seeds if (point, s) not in it["v1"]]
        if miss:
            raise ScoreError(
                f"문항 {iid!r} 에 지점 {point!r} 의 B1 시드 {miss} 기록이 없음 — 빠진 점수를 오답으로 채우지 않음"
            )
    return seeds


def _gate_rows(
    items: Mapping[str, Mapping[str, Any]],
    seeds: Sequence[Any],
    *,
    only_seed: Any = None,
    singleton: bool = False,
) -> list[tuple[str, str, list[int]]]:
    rows = []
    use = seeds if only_seed is None else [only_seed]
    for iid in sorted(items):
        it = items[iid]
        num = sum(it["v1"][(None, s)] for s in use) - len(use) * it["v0"]
        rows.append((it["task"], iid if singleton else it["group"], [num]))
    return rows


def _interval_class(lo: float, hi: float) -> int:
    return 1 if lo > 0 else (-1 if hi < 0 else 0)


def _bpb_delta(
    bpb_rows: Sequence[Mapping[str, Any]], spec: Spec, seeds_pick: Sequence[Any] | None = None
) -> dict[str, Any]:
    """과제별 평균(B1 시드 평균 − B0)과 합산(과제 가중) — 낮을수록 좋으므로 음수가 개선."""
    items = _items(bpb_rows, "bpb")
    per: dict[str, float] = {}
    for t in spec.tasks:
        vals = []
        for iid in sorted(items):
            it = items[iid]
            if it["task"] != t:
                continue
            if it["v0"] is None:
                raise ScoreError(f"BPB 문항 {iid!r} 에 B0 가 없음")
            ks = [k for k in it["v1"] if (seeds_pick is None or k[1] in seeds_pick)]
            if not ks:
                raise ScoreError(f"BPB 문항 {iid!r} 에 B1 가 없음")
            vals.append(sum(it["v1"][k] for k in ks) / len(ks) - it["v0"])
        if not vals:
            raise ScoreError(f"BPB 점수에 과제 {t!r} 문항이 없음")
        per[t] = sum(vals) / len(vals)
    n = {t: sum(1 for it in items.values() if it["task"] == t) for t in spec.tasks}
    w = _weights_from_counts(spec, n)
    comb = None
    for t in spec.tasks:
        term = w[t] * per[t]
        comb = term if comb is None else comb + term
    return {"per_task": per, "combined": comb, "improves": comb < 0}


def _weights_from_counts(spec: Spec, n: Mapping[str, int]) -> dict[str, float]:
    ts = sorted(spec.tasks)
    if spec.weight_mode == "equal":
        return {t: 1.0 / len(ts) for t in ts}
    tot = sum(n[t] for t in ts)
    return {t: n[t] / tot for t in ts}


def _trend(
    items: Mapping[str, Mapping[str, Any]],
    spec: Spec,
    seeds: Sequence[Any],
    seed_pick: Any,
    ctx: tuple[str, str, str],
) -> S.TrendResult:
    """학습 곡선 기울기 — 지점 공통 재표본. seed_pick = None 이면 B1 시드 평균(합산 판정), 아니면 그 시드 하나."""
    use = list(seeds) if seed_pick is None else [seed_pick]
    rows = []
    for iid in sorted(items):
        it = items[iid]
        vec = [sum(it["v1"][(p, s)] for s in use) - len(use) * it["v0"] for p in spec.checkpoints]
        rows.append((it["task"], it["group"], vec))
    st = S.build_strata(rows, spec.tasks, len(use), points=len(spec.checkpoints))
    rng = S.make_rng(S.derive_seed(*ctx))
    return S.cb1_trend(st, list(spec.checkpoints), spec.n_boot, rng, spec.weight_mode)


def _atoms_measures(
    *,
    validity_failed: bool,
    seed_disagree: bool,
    gate: S.CB1Result,
    trend_pos: bool,
    bpb_improves: bool,
    spec: Spec,
) -> dict[str, Any]:
    return {
        "validity_failed": validity_failed,
        "seed_disagree": seed_disagree,
        "last_ci_high": gate.ci_combined[1],
        "last_ci_low": gate.ci_combined[0],
        "stop_threshold": spec.stop_threshold,
        "trend_positive": trend_pos,
        "task_ci_high_min": min(hi for _, hi in gate.ci.values()),
        "bpb_improves": bpb_improves,
    }


def _subset_column(
    items: Mapping[str, Mapping[str, Any]],
    seeds: Sequence[Any],
    spec: Spec,
    keep: Any,
    ctx: tuple[str, str, str],
) -> dict[str, Any]:
    sub = {i: it for i, it in items.items() if keep(it)}
    tasks_present = sorted({it["task"] for it in sub.values()})
    if not sub or tasks_present != sorted(spec.tasks):
        return {
            "available": False,
            "items": len(sub),
            "reason": "해당 표시가 붙은 문항이 없거나 일부 과제에 없어 이 열을 셀 수 없음(없음 ≠ 0)",
        }
    st = S.build_strata(_gate_rows(sub, seeds), spec.tasks, len(seeds))
    res = S.cb1(st, spec.n_boot, S.make_rng(S.derive_seed(*ctx)), spec.weight_mode)
    return {
        "available": True,
        "items": len(sub),
        "delta": res.point_combined,
        "ci_low": res.ci_combined[0],
        "ci_high": res.ci_combined[1],
    }


def run_judgement(
    gate_rows: Sequence[Mapping[str, Any]],
    curve_rows: Sequence[Mapping[str, Any]],
    bpb_rows: Sequence[Mapping[str, Any]],
    spec: Spec,
    *,
    prereg_id: str,
    test_id: str,
) -> dict[str, Any]:
    """판정 하나 + 근거 수치 — 돌려주는 값이 `record.json` 의 본문(+ 수치 몇 개는 measures 로)."""
    check_rows(gate_rows, "gate")
    check_rows(curve_rows, "curve")
    check_rows(bpb_rows, "bpb")
    items = _items(gate_rows, "correct")
    got_tasks = sorted({it["task"] for it in items.values()})
    if got_tasks != sorted(spec.tasks):
        raise ScoreError(f"판정 몫 점수의 과제 {got_tasks} ≠ 사전 등록 과제 {sorted(spec.tasks)}")
    why_ts = time_split_problem(items)
    if why_ts:
        raise TimeSplitMissing(why_ts)
    seeds = _seeds_of(items, None)
    if len(seeds) != spec.pilot_seeds:
        raise ScoreError(f"B1 시드 수 {len(seeds)} ≠ 사전 등록 {spec.pilot_seeds}")
    den = len(seeds)

    # ── 주 검정 cb-1 ──
    st = S.build_strata(_gate_rows(items, seeds), spec.tasks, den)
    gate = S.cb1(
        st,
        spec.n_boot,
        S.make_rng(S.derive_seed(prereg_id, test_id, "cb-1/gate")),
        spec.weight_mode,
    )
    # 문항 단위 구간(타당도 검사 ⓪-a 의 대조용 — 묶음을 무시하고 문항마다 한 묶음)
    st_item = S.build_strata(_gate_rows(items, seeds, singleton=True), spec.tasks, den)
    gate_item = S.cb1(
        st_item,
        spec.n_boot,
        S.make_rng(S.derive_seed(prereg_id, test_id, "cb-1/gate-items")),
        spec.weight_mode,
    )
    class_cluster = {
        "__combined__": _interval_class(*gate.ci_combined),
        **{t: _interval_class(*gate.ci[t]) for t in spec.tasks},
    }
    class_item = {
        "__combined__": _interval_class(*gate_item.ci_combined),
        **{t: _interval_class(*gate_item.ci[t]) for t in spec.tasks},
    }
    cluster_item_disagree = sorted(k for k in class_cluster if class_cluster[k] != class_item[k])

    # ── 시점 분리 부호 반전 · 기출 긍정형/부정형 차(보고) ──
    ts_col = _subset_column(
        items,
        seeds,
        spec,
        lambda it: it["time_split"] is True,
        (prereg_id, test_id, "cb-1/time_split"),
    )
    time_flip = None
    # 시점 분리 열을 셀 수 없을 때(표시 칸은 모든 문항에 있으나 공개일 뒤 문항이 없는 과제가 있음 — D2-0407) 판정은 막지 않고 그 사실을 기록·요약에 눈에 띄게 적는다
    ts_none = sorted(
        t
        for t in spec.tasks
        if not any(it["time_split"] is True for it in items.values() if it["task"] == t)
    )
    ts_notice = None if ts_col["available"] else time_split_notice(ts_none)
    if ts_col["available"]:
        # 「부호 반전」 = 시점 분리 열의 구간이 전체 점 추정과 **반대편**에서 0 을 배제(점 추정 부호만 갈리는 잡음은 반전으로 세지 않음)
        time_flip = bool(
            (ts_col["ci_low"] > 0 and gate.point_combined < 0)
            or (ts_col["ci_high"] < 0 and gate.point_combined > 0)
        )
    pol = {}
    for label in ("positive", "negative"):
        sub = [
            (it["task"], it["group"], [sum(it["v1"][(None, s)] for s in seeds) - den * it["v0"]])
            for it in items.values()
            if it["polarity"] == label
        ]
        pol[label] = {
            "items": len(sub),
            "delta": (sum(v[0] for _, _, v in sub) / (den * len(sub))) if sub else None,
        }
    polarity_gap = None
    if pol["positive"]["delta"] is not None and pol["negative"]["delta"] is not None:
        polarity_gap = pol["positive"]["delta"] - pol["negative"]["delta"]
    validity_failed = bool(cluster_item_disagree) or bool(time_flip)

    # ── 추세(개발 평가 지점) ──
    citems = _items(curve_rows, "correct")
    if sorted({it["task"] for it in citems.values()}) != sorted(spec.tasks):
        raise ScoreError("학습 곡선 점수의 과제가 사전 등록 과제와 다름")
    pts = sorted(spec.checkpoints)
    if list(spec.checkpoints) != pts:
        raise ScoreError("학습 곡선 지점이 오름차순이 아님")
    cseeds = None
    for p in spec.checkpoints:
        sd = _seeds_of(citems, p)
        cseeds = sd if cseeds is None else cseeds
        if sd != cseeds:
            raise ScoreError("학습 곡선 지점마다 B1 시드가 다름")
    trend = _trend(citems, spec, cseeds, None, (prereg_id, test_id, "cb-1/trend"))
    trend_pos = bool(
        T.trend_positive(
            spec.trend_rule,
            slope=trend.slope,
            slope_ci_low=trend.slope_ci[0],
            last_step=trend.last_step,
        )
    )

    # ── BPB 방향 ──
    bpb = _bpb_delta(bpb_rows, spec)

    # ── 합산 판정 ──
    m = _atoms_measures(
        validity_failed=validity_failed,
        seed_disagree=False,
        gate=gate,
        trend_pos=trend_pos,
        bpb_improves=bool(bpb["improves"]),
        spec=spec,
    )

    # ── 시드별 따로 적용한 판정 ──
    per_seed: dict[str, Any] = {}
    cell_per_seed = []
    for s in seeds:
        st_s = S.build_strata(_gate_rows(items, seeds, only_seed=s), spec.tasks, 1)
        g_s = S.cb1(
            st_s,
            spec.n_boot,
            S.make_rng(S.derive_seed(prereg_id, test_id, f"cb-1/gate/seed={s}")),
            spec.weight_mode,
        )
        tr_s = _trend(citems, spec, cseeds, s, (prereg_id, test_id, f"cb-1/trend/seed={s}"))
        tp_s = bool(
            T.trend_positive(
                spec.trend_rule,
                slope=tr_s.slope,
                slope_ci_low=tr_s.slope_ci[0],
                last_step=tr_s.last_step,
            )
        )
        bp_s = _bpb_delta(bpb_rows, spec, seeds_pick=[s])
        ms = _atoms_measures(
            validity_failed=validity_failed,
            seed_disagree=False,
            gate=g_s,
            trend_pos=tp_s,
            bpb_improves=bool(bp_s["improves"]),
            spec=spec,
        )
        d_s = T.decide(ms, worse_mode=spec.worse_mode)
        cell_per_seed.append(d_s["outcome"])
        per_seed[str(s)] = {
            "outcome": d_s["outcome"],
            "cell": d_s["cell"],
            "delta": g_s.point_combined,
            "ci_low": g_s.ci_combined[0],
            "ci_high": g_s.ci_combined[1],
            "trend_positive": tp_s,
            "bpb_improves": bool(bp_s["improves"]),
        }
    seed_disagree = len(set(cell_per_seed)) > 1
    m["seed_disagree"] = seed_disagree
    verdict = T.decide(m, worse_mode=spec.worse_mode)

    # ── 민감도: McNemar mid-p · 과목 · 오염 세 열 ──
    mn: dict[str, dict[str, Any]] = {}
    for t in spec.tasks:
        mn[t] = {}
        for s in seeds:
            b = sum(
                1
                for it in items.values()
                if it["task"] == t and it["v1"][(None, s)] == 1 and it["v0"] == 0
            )
            c = sum(
                1
                for it in items.values()
                if it["task"] == t and it["v1"][(None, s)] == 0 and it["v0"] == 1
            )
            mn[t][str(s)] = {"b": b, "c": c, "p": S.mcnemar_midp(b, c)}
    midp_disagree = []
    for t in spec.tasks:
        primary_sig = _interval_class(*gate.ci[t]) != 0
        sens_sig = all(
            v["p"] < 0.05 and (v["b"] > v["c"]) == (gate.point[t] > 0) for v in mn[t].values()
        )
        if primary_sig != sens_sig:
            midp_disagree.append(t)

    subjects: dict[str, Any] = {}
    if spec.polqa_subject_subscores:
        by_subj: dict[tuple[str, str], list[str]] = {}
        for iid in sorted(items):
            it = items[iid]
            if it["subject"] is not None:
                by_subj.setdefault((it["task"], str(it["subject"])), []).append(iid)
        for (t, subj), ids in sorted(by_subj.items()):
            n = len(ids)
            k0 = sum(items[i]["v0"] for i in ids)
            k1 = sum(items[i]["v1"][(None, s)] for i in ids for s in seeds)
            per = []
            for s in seeds:
                b = sum(1 for i in ids if items[i]["v1"][(None, s)] == 1 and items[i]["v0"] == 0)
                c = sum(1 for i in ids if items[i]["v1"][(None, s)] == 0 and items[i]["v0"] == 1)
                per.append({"seed": str(s), "b": b, "c": c, "p": S.mcnemar_midp(b, c)})
            w0, w1 = S.wilson(k0, n), S.wilson(k1, n * den)
            j0, j1 = S.jeffreys(k0, n), S.jeffreys(k1, n * den)
            subjects.setdefault(t, {})[subj] = {
                "items": n,
                "B0": {
                    "k": k0,
                    "n": n,
                    "estimate": w0[0],
                    "wilson": [w0[1], w0[2]],
                    "jeffreys": list(j0),
                },
                "B1": {
                    "k": k1,
                    "n": n * den,
                    "estimate": w1[0],
                    "wilson": [w1[1], w1[2]],
                    "jeffreys": list(j1),
                },
                "mcnemar_midp": per,
            }
    contamination = {
        "all": {
            "available": True,
            "items": len(items),
            "delta": gate.point_combined,
            "ci_low": gate.ci_combined[0],
            "ci_high": gate.ci_combined[1],
        },
        "time_split": ts_col,
        "probe_positive_excluded": _subset_column(
            items,
            seeds,
            spec,
            lambda it: it["probe_positive"] is not True,
            (prereg_id, test_id, "cb-1/probe_excluded"),
        ),
    }
    if not any(it["probe_positive"] is not None for it in items.values()):
        contamination["probe_positive_excluded"] = {
            "available": False,
            "items": 0,
            "reason": "점수 기록에 probe_positive 칸이 없음",
        }
    main_delta = trend.deltas[-1]
    main_vs_gate = {
        "main_last_delta": main_delta,
        "gate_delta": gate.point_combined,
        "difference": main_delta - gate.point_combined,
        "note": "문턱 없이 보고(조사 A §4.2 ①)",
    }

    sign = "+" if gate.point_combined >= 0 else "−"
    sentence = (
        f"판정 {verdict['outcome']}({verdict['path']}) — 마지막 지점 B1 − B0 = {sign}{abs(gate.point_combined) * 100:.2f}%p "
        f"(95% 구간 [{gate.ci_combined[0] * 100:.2f}, {gate.ci_combined[1] * 100:.2f}]%p, 묶음 단위 bootstrap {spec.n_boot}회), B1 데이터 순서 시드 {len(seeds)}개 평균"
        + (f" ※ {ts_notice}" if ts_notice else "")
    )
    return {
        "outcome": verdict["outcome"],
        "path": verdict["path"],
        "cell": verdict["cell"],
        "tasks": {
            t: {
                "delta": gate.point[t],
                "ci_low": gate.ci[t][0],
                "ci_high": gate.ci[t][1],
                "groups": gate.groups_by_task[t],
                "items": gate.items_by_task[t],
                "mcnemar_midp": mn[t],
            }
            for t in spec.tasks
        },
        "delta": gate.point_combined,
        "ci_low": gate.ci_combined[0],
        "ci_high": gate.ci_combined[1],
        "per_seed": per_seed,
        "trend": {
            "rule": spec.trend_rule,
            "positive": trend_pos,
            "slope": trend.slope,
            "slope_ci_low": trend.slope_ci[0],
            "slope_ci_high": trend.slope_ci[1],
            "last_step": trend.last_step,
            "deltas": trend.deltas,
            "checkpoints": list(spec.checkpoints),
        },
        "seed_agree": not seed_disagree,
        "subjects": subjects,
        "contamination_columns": contamination,
        "main_vs_gate": main_vs_gate,
        "validity": {
            "failed": validity_failed,
            "cluster_vs_item_disagree": cluster_item_disagree,
            "time_split_sign_flip": time_flip,
            #: 표시 칸은 모든 문항에 있음(없으면 판정 거부 — D2-0398 ①). 그래도 공개일 뒤 문항이 없는 과제가 있으면 이 검사는 돌지 못함 — 그 사실을 기록에 남김
            "time_split_check": "ran" if ts_col["available"] else "not_run_no_post_release_items",
            #: 셀 수 없을 때만 문구(눈에 띄게 — 결과 요약 문장·measures 에도 같은 문구, D2-0407). 셀 수 있으면 null
            "time_split_notice": ts_notice,
            "time_split_tasks_without_post_release_items": ts_none if ts_notice else [],
            "polarity": {"by_stem": pol, "gap": polarity_gap, "rule": "report_only"},
        },
        "bpb": {
            "per_task": bpb["per_task"],
            "combined": bpb["combined"],
            "improves": bool(bpb["improves"]),
        },
        "sensitivity": {
            "midp_disagree": midp_disagree,
            "cross_task_groups": gate.cross_task_groups,
        },
        "measures_in": dict(m),
        "sentence": sentence,
        "prereg_content_id": prereg_id,
        "test_id": test_id,
        "n_boot": spec.n_boot,
        "versions": {**S.VERSIONS, "table": T.TABLE_VERSION},
    }
