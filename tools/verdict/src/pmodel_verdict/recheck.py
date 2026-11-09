# SPDX-License-Identifier: Apache-2.0
"""postcheck 의 **독립 재셈**(docs/tools/verdict.md §6 · v1 L10 「거르는 조건 = 세는 조건」 자기 인증 게이트 금지).

이 모듈은 `stats`·`table`·`judge`·`oc` 를 import 하지 않는다(정적 시험 VD-10 이 import 문을 읽어 확인) — 그 모듈에 부호 오류가 있어도 여기서 잡히도록
입력 점수에서 Δ_t·b·c·mid-p(분수 합)·Wilson(닫힌 식)을 처음부터 다시 셈하고, bootstrap 구간은 **같은 시드·같은 난수 줄**을 순수 파이썬 반복으로 다시 돌려
비트까지 같은지 본다. 판정은 사전 등록 문서의 문장(판정 순서)으로 **따로 짠 두 번째 판정 함수**가 같은 답을 내야 한다.
허용하는 import: 표준 라이브러리 · numpy(난수 줄만) · `fakegen`(통계 코드 없음).
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

from . import fakegen

#: 점수·산출물 안에 있으면 안 되는 문항 글 칸 이름(judge 의 목록과 따로 적음 — 같은 목록을 import 해 오지 않는다)
TEXT_KEYS = frozenset(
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
PATH_TEXT = {
    "validity_failed": "⓪-a 타당도 검사 실패",
    "seed_disagree": "⓪-c 시드별 판정 불일치",
    "stop": "① 중단(NO-GO)",
    "worse": "② 악화(WORSE)",
    "go": "③ GO",
    "indeterminate": "④ 판단 불가",
}
Z = 1.959963984540054  # Φ⁻¹(0.975) — 닫힌 값


# ══════════════════════════ 작은 도구 ══════════════════════════


def _seed(a: str, b: str, c: str) -> int:
    return int.from_bytes(hashlib.sha256(f"{a}|{b}|{c}".encode()).digest()[:8], "big")


def _rng(seed: int) -> Any:
    import numpy  # noqa: PLC0415 — 난수 줄만 numpy 에서

    return numpy.random.Generator(numpy.random.PCG64(seed))


def _interval(vals: Sequence[float]) -> tuple[float, float]:
    s = sorted(float(v) for v in vals)
    b = len(s)
    k = (b + 1) // 40  # ⌊(0.05/2)(B+1)⌋ — 정수 연산
    if k < 1:
        raise ValueError(f"재표본 수 {b} 가 너무 작음")
    return s[k - 1], s[b - k]


def _cls(lo: float, hi: float) -> int:
    if lo > 0:
        return 1
    if hi < 0:
        return -1
    return 0


def _mid_p(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    m = min(b, c)
    below = sum(math.comb(n, x) for x in range(m + 1))
    return float(min(Fraction(1), Fraction(2 * below - math.comb(n, m), 2**n)))


def _wilson(k: int, n: int) -> tuple[float | None, float, float]:
    if n <= 0:
        return None, 0.0, 1.0
    p = k / n
    z2 = Z * Z
    centre = p + z2 / (2 * n)
    rad = Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    den = 1 + z2 / n
    return p, max(0.0, (centre - rad) / den), min(1.0, (centre + rad) / den)


# ══════════════════════════ 자료 → 묶음 ══════════════════════════


def _by_item(rows: Sequence[Mapping[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        it = out.setdefault(
            str(r["item_id"]),
            {"task": r["task"], "group": str(r["group_id"]), "y0": None, "y1": {}, "meta": r},
        )
        for k in ("time_split", "probe_positive"):
            if r.get(k) is not None:
                it[k] = bool(r[k])
        v = float(r[key]) if key == "bpb" else int(r[key])
        if r["model_role"] == "B0":
            it["y0"] = v
        else:
            it["y1"][(r.get("point"), r["seed"])] = v
    return out


class _Strata:
    """묶음 단위 합 — 순수 파이썬 리스트."""

    def __init__(
        self,
        rows: Sequence[tuple[str, str, list[int]]],
        tasks: Sequence[str],
        den: int,
        points: int,
    ) -> None:
        self.tasks = sorted(tasks)
        self.den, self.points = den, points
        acc: dict[str, dict[str, list[Any]]] = {}
        for t, gid, vec in rows:
            cell = acc.setdefault(gid, {}).setdefault(t, [[0] * points, 0])
            for j, v in enumerate(vec):
                cell[0][j] += v
            cell[1] += 1
        self.own: dict[str, list[tuple[list[int], int]]] = {t: [] for t in self.tasks}
        self.cross: list[dict[str, tuple[list[int], int]]] = []
        for gid in sorted(acc):
            if len(acc[gid]) > 1:
                self.cross.append({t: (acc[gid][t][0], acc[gid][t][1]) for t in acc[gid]})
            else:
                (t,) = acc[gid]
                self.own[t].append((acc[gid][t][0], acc[gid][t][1]))

    def n_items(self, t: str) -> int:
        return sum(n for _, n in self.own[t]) + sum(c[t][1] for c in self.cross if t in c)

    def point(self, t: str) -> list[float]:
        n = self.n_items(t)
        out = []
        for j in range(self.points):
            s = sum(v[j] for v, _ in self.own[t]) + sum(c[t][0][j] for c in self.cross if t in c)
            out.append(s / (self.den * n))
        return out


def _weights(st: _Strata, mode: str) -> dict[str, float]:
    k = len(st.tasks)
    if mode == "equal":
        return {t: 1.0 / k for t in st.tasks}
    tot = sum(st.n_items(t) for t in st.tasks)
    return {t: st.n_items(t) / tot for t in st.tasks}


def _replicates(st: _Strata, n_boot: int, rng: Any) -> list[dict[str, tuple[list[int], int]]]:
    reps = []
    for _ in range(n_boot):
        cur = {t: ([0] * st.points, 0) for t in st.tasks}
        for t in st.tasks:
            g = len(st.own[t])
            if g == 0:
                continue
            idx = rng.integers(0, g, size=g).tolist()
            num, n = cur[t]
            for i in idx:
                v, m = st.own[t][i]
                for j in range(st.points):
                    num[j] += v[j]
                n += m
            cur[t] = (num, n)
        if st.cross:
            g = len(st.cross)
            idx = rng.integers(0, g, size=g).tolist()
            for i in idx:
                for t, (v, m) in st.cross[i].items():
                    num, n = cur[t]
                    for j in range(st.points):
                        num[j] += v[j]
                    cur[t] = (num, n + m)
        reps.append(cur)
    return reps


def _comb(vals: Mapping[str, float], tasks: Sequence[str], w: Mapping[str, float]) -> float:
    acc = None
    for t in tasks:
        term = w[t] * vals[t]
        acc = term if acc is None else acc + term
    return acc  # type: ignore[return-value]


def _slope(deltas: Sequence[float], coef: Sequence[float]) -> float:
    acc = None
    for d, c in zip(deltas, coef, strict=True):
        term = c * d
        acc = term if acc is None else acc + term
    return acc  # type: ignore[return-value]


def _coef(xs: Sequence[float]) -> list[float]:
    xbar = sum(xs) / len(xs)
    sxx = sum((x - xbar) ** 2 for x in xs)
    return [(x - xbar) / sxx for x in xs]


def _cb(
    rows: Sequence[tuple[str, str, list[int]]],
    tasks: Sequence[str],
    den: int,
    n_boot: int,
    seed: int,
    mode: str,
) -> dict[str, Any]:
    st = _Strata(rows, tasks, den, 1)
    w = _weights(st, mode)
    reps = _replicates(st, n_boot, _rng(seed))
    per = {t: [r[t][0][0] / (den * r[t][1]) for r in reps] for t in st.tasks}
    comb = [_comb({t: per[t][b] for t in st.tasks}, st.tasks, w) for b in range(n_boot)]
    pt = {t: st.point(t)[0] for t in st.tasks}
    return {
        "point": pt,
        "point_comb": _comb(pt, st.tasks, w),
        "ci": {t: _interval(per[t]) for t in st.tasks},
        "ci_comb": _interval(comb),
        "items": {t: st.n_items(t) for t in st.tasks},
        "groups": {t: len(st.own[t]) + sum(1 for c in st.cross if t in c) for t in st.tasks},
        "cross": len(st.cross),
    }


def _trend(
    rows: Sequence[tuple[str, str, list[int]]],
    tasks: Sequence[str],
    den: int,
    xs: Sequence[float],
    n_boot: int,
    seed: int,
    mode: str,
) -> dict[str, Any]:
    st = _Strata(rows, tasks, den, len(xs))
    w = _weights(st, mode)
    coef = _coef(xs)
    reps = _replicates(st, n_boot, _rng(seed))
    slopes = []
    for r in reps:
        cols = []
        for j in range(len(xs)):
            cols.append(_comb({t: r[t][0][j] / (den * r[t][1]) for t in st.tasks}, st.tasks, w))
        slopes.append(_slope(cols, coef))
    pts = [_comb({t: st.point(t)[j] for t in st.tasks}, st.tasks, w) for j in range(len(xs))]
    return {
        "slope": _slope(pts, coef),
        "slope_ci": _interval(slopes),
        "last_step": pts[-1] - pts[-2],
        "deltas": pts,
    }


# ══════════════════════════ 판정(문장으로 짠 두 번째 함수) ══════════════════════════


def decide_by_sentences(
    *,
    validity_failed: bool,
    seed_disagree: bool,
    last_hi: float,
    last_lo: float,
    threshold: float,
    trend_pos: bool,
    task_hi_min: float,
    bpb_improves: bool,
    worse_as: str,
) -> tuple[str, str]:
    """(결과, 칸). 사전 등록 문서의 순서 문장을 위에서부터 읽는 if 사슬."""
    if validity_failed:
        return "indeterminate", "validity_failed"
    if seed_disagree:
        return "indeterminate", "seed_disagree"
    if last_hi < threshold and not trend_pos:
        return "stop", "stop"
    if task_hi_min < 0:
        return ("worse" if worse_as == "worsened" else "indeterminate"), "worse"
    if last_lo > 0 and bpb_improves:
        return "go", "go"
    return "indeterminate", "indeterminate"


def _trend_pos(rule: str, tr: Mapping[str, Any]) -> bool:
    if rule == "ci_slope_positive":
        return tr["slope_ci"][0] > 0
    if rule == "point_slope_positive":
        return tr["slope"] > 0
    return tr["last_step"] > 0


def _num_rows(
    items: Mapping[str, Mapping[str, Any]],
    seeds: Sequence[Any],
    points: Sequence[Any],
    *,
    only: Any = None,
    singleton: bool = False,
) -> list[tuple[str, str, list[int]]]:
    rows = []
    use = list(seeds) if only is None else [only]
    for iid in sorted(items):
        it = items[iid]
        vec = [sum(it["y1"][(p, s)] for s in use) - len(use) * it["y0"] for p in points]
        rows.append((it["task"], iid if singleton else it["group"], vec))
    return rows


def _bpb(
    rows: Sequence[Mapping[str, Any]], tasks: Sequence[str], mode: str, pick: Sequence[Any] | None
) -> tuple[dict[str, float], float, bool]:
    items = _by_item(rows, "bpb")
    per, cnt = {}, {}
    for t in sorted(tasks):
        vals = []
        for iid in sorted(items):
            it = items[iid]
            if it["task"] != t:
                continue
            ks = [k for k in it["y1"] if pick is None or k[1] in pick]
            vals.append(sum(it["y1"][k] for k in ks) / len(ks) - it["y0"])
        per[t], cnt[t] = sum(vals) / len(vals), len(vals)
    if mode == "equal":
        w = {t: 1.0 / len(per) for t in per}
    else:
        tot = sum(cnt.values())
        w = {t: cnt[t] / tot for t in per}
    comb = _comb(per, sorted(per), w)
    return per, comb, comb < 0


def recompute_judgement(
    gate: Sequence[Mapping[str, Any]],
    curve: Sequence[Mapping[str, Any]],
    bpb_rows: Sequence[Mapping[str, Any]],
    cfg: Mapping[str, Any],
    prereg_id: str,
    test_id: str,
) -> dict[str, Any]:
    """cfg = {tasks, weight_mode, worse_mode, stop_threshold_pp, trend_rule, checkpoints, n_boot, pilot_seeds, subject_subscores}. 모든 수치를 처음부터 다시 셈."""
    tasks = sorted(cfg["tasks"])
    items = _by_item(gate, "correct")
    seeds = sorted({s for it in items.values() for (_p, s) in it["y1"]}, key=str)
    den = len(seeds)
    n_boot = cfg["n_boot"]
    mode = cfg["weight_mode"]
    thr = cfg["stop_threshold_pp"] / 100.0
    pts = [None]
    main = _cb(
        _num_rows(items, seeds, pts),
        tasks,
        den,
        n_boot,
        _seed(prereg_id, test_id, "cb-1/gate"),
        mode,
    )
    item_lv = _cb(
        _num_rows(items, seeds, pts, singleton=True),
        tasks,
        den,
        n_boot,
        _seed(prereg_id, test_id, "cb-1/gate-items"),
        mode,
    )
    cls_c = {"__combined__": _cls(*main["ci_comb"]), **{t: _cls(*main["ci"][t]) for t in tasks}}
    cls_i = {
        "__combined__": _cls(*item_lv["ci_comb"]),
        **{t: _cls(*item_lv["ci"][t]) for t in tasks},
    }
    disagree = sorted(k for k in cls_c if cls_c[k] != cls_i[k])

    def column(keep: Any, name: str) -> dict[str, Any]:
        sub = {i: it for i, it in items.items() if keep(it)}
        if not sub or sorted({it["task"] for it in sub.values()}) != tasks:
            return {"available": False}
        r = _cb(
            _num_rows(sub, seeds, pts), tasks, den, n_boot, _seed(prereg_id, test_id, name), mode
        )
        return {
            "available": True,
            "items": len(sub),
            "delta": r["point_comb"],
            "ci_low": r["ci_comb"][0],
            "ci_high": r["ci_comb"][1],
        }

    ts_col = column(lambda it: it.get("time_split") is True, "cb-1/time_split")
    time_flip = None
    if ts_col["available"]:
        time_flip = bool(
            (ts_col["ci_low"] > 0 and main["point_comb"] < 0)
            or (ts_col["ci_high"] < 0 and main["point_comb"] > 0)
        )
    probe_col = column(lambda it: it.get("probe_positive") is not True, "cb-1/probe_excluded")
    if not any(it.get("probe_positive") is not None for it in items.values()):
        probe_col = {"available": False}
    validity_failed = bool(disagree) or bool(time_flip)

    citems = _by_item(curve, "correct")
    cseeds = sorted({s for it in citems.values() for (_p, s) in it["y1"]}, key=str)
    xs = list(cfg["checkpoints"])
    trend = _trend(
        _num_rows(citems, cseeds, xs),
        tasks,
        len(cseeds),
        xs,
        n_boot,
        _seed(prereg_id, test_id, "cb-1/trend"),
        mode,
    )
    tp = _trend_pos(cfg["trend_rule"], trend)
    per_b, comb_b, improves = _bpb(bpb_rows, tasks, mode, None)

    def outcome_of(
        c: Mapping[str, Any], tpos: bool, imp: bool, vfail: bool, sdis: bool
    ) -> tuple[str, str]:
        return decide_by_sentences(
            validity_failed=vfail, seed_disagree=sdis, last_hi=c["ci_comb"][1], last_lo=c["ci_comb"][0], threshold=thr, trend_pos=tpos,
            task_hi_min=min(hi for _, hi in c["ci"].values()), bpb_improves=imp, worse_as=cfg["worse_mode"],
        )  # fmt: skip

    per_seed, outs = {}, []
    for s in seeds:
        g = _cb(
            _num_rows(items, seeds, pts, only=s),
            tasks,
            1,
            n_boot,
            _seed(prereg_id, test_id, f"cb-1/gate/seed={s}"),
            mode,
        )
        tr = _trend(
            _num_rows(citems, cseeds, xs, only=s),
            tasks,
            1,
            xs,
            n_boot,
            _seed(prereg_id, test_id, f"cb-1/trend/seed={s}"),
            mode,
        )
        _pb, _cb_, imp = _bpb(bpb_rows, tasks, mode, [s])
        oc_, cell = outcome_of(g, _trend_pos(cfg["trend_rule"], tr), imp, validity_failed, False)
        outs.append(oc_)
        per_seed[str(s)] = {
            "outcome": oc_,
            "cell": cell,
            "delta": g["point_comb"],
            "ci_low": g["ci_comb"][0],
            "ci_high": g["ci_comb"][1],
        }
    sdis = len(set(outs)) > 1
    outcome, cell = outcome_of(main, tp, improves, validity_failed, sdis)

    mn: dict[str, dict[str, Any]] = {}
    for t in tasks:
        mn[t] = {}
        for s in seeds:
            b = sum(
                1
                for it in items.values()
                if it["task"] == t and it["y1"][(None, s)] == 1 and it["y0"] == 0
            )
            c = sum(
                1
                for it in items.values()
                if it["task"] == t and it["y1"][(None, s)] == 0 and it["y0"] == 1
            )
            mn[t][str(s)] = {"b": b, "c": c, "p": _mid_p(b, c)}
    subjects: dict[str, Any] = {}
    if cfg.get("subject_subscores", True):
        for t in tasks:
            subs = sorted(
                {
                    str(it["meta"].get("subject"))
                    for it in items.values()
                    if it["task"] == t and it["meta"].get("subject") is not None
                }
            )
            for sj in subs:
                ids = [
                    i
                    for i, it in items.items()
                    if it["task"] == t and str(it["meta"].get("subject")) == sj
                ]
                k0 = sum(items[i]["y0"] for i in ids)
                k1 = sum(items[i]["y1"][(None, s)] for i in ids for s in seeds)
                subjects.setdefault(t, {})[sj] = {
                    "items": len(ids),
                    "B0": _wilson(k0, len(ids)),
                    "B1": _wilson(k1, len(ids) * den),
                    "k0": k0,
                    "k1": k1,
                }
    return {
        "main": main,
        "trend": trend,
        "trend_positive": tp,
        "bpb": {"per_task": per_b, "combined": comb_b, "improves": improves},
        "validity": {
            "failed": validity_failed,
            "disagree": disagree,
            "time_flip": time_flip,
            "time_split_all_marked": all("time_split" in it for it in items.values()),
        },
        "per_seed": per_seed,
        "seed_disagree": sdis,
        "outcome": outcome,
        "cell": cell,
        "path": PATH_TEXT[cell],
        "mcnemar": mn,
        "subjects": subjects,
        "columns": {"time_split": ts_col, "probe_positive_excluded": probe_col},
    }


def compare_record(
    rec: Mapping[str, Any], new: Mapping[str, Any], tasks: Sequence[str]
) -> list[str]:
    """record.json 과 재셈 값의 차이(빈 목록 = 같음). bootstrap 값은 비트까지."""
    d: list[str] = []

    def eq(name: str, a: Any, b: Any) -> None:
        if a != b:
            d.append(f"{name}: 기록 {a!r} ≠ 재셈 {b!r}")

    m = new["main"]
    eq("outcome", rec["outcome"], new["outcome"])
    eq("path", rec["path"], new["path"])
    eq("cell", rec.get("cell"), new["cell"])
    eq("delta", rec["delta"], m["point_comb"])
    eq("ci_low", rec["ci_low"], m["ci_comb"][0])
    eq("ci_high", rec["ci_high"], m["ci_comb"][1])
    eq("seed_agree", rec["seed_agree"], not new["seed_disagree"])
    for t in tasks:
        r = rec["tasks"][t]
        eq(f"tasks.{t}.delta", r["delta"], m["point"][t])
        eq(f"tasks.{t}.ci_low", r["ci_low"], m["ci"][t][0])
        eq(f"tasks.{t}.ci_high", r["ci_high"], m["ci"][t][1])
        eq(f"tasks.{t}.groups", r["groups"], m["groups"][t])
        eq(f"tasks.{t}.items", r["items"], m["items"][t])
        for s, v in new["mcnemar"][t].items():
            got = r["mcnemar_midp"][s]
            eq(f"tasks.{t}.mcnemar.{s}.bc", [got["b"], got["c"]], [v["b"], v["c"]])
            eq(f"tasks.{t}.mcnemar.{s}.p", got["p"], v["p"])
    eq("sensitivity.cross_task_groups", rec["sensitivity"]["cross_task_groups"], m["cross"])
    tr = rec["trend"]
    eq("trend.slope", tr["slope"], new["trend"]["slope"])
    eq("trend.slope_ci", [tr["slope_ci_low"], tr["slope_ci_high"]], list(new["trend"]["slope_ci"]))
    eq("trend.last_step", tr["last_step"], new["trend"]["last_step"])
    eq("trend.deltas", tr["deltas"], new["trend"]["deltas"])
    eq("trend.positive", tr["positive"], new["trend_positive"])
    for s, v in new["per_seed"].items():
        g = rec["per_seed"][s]
        eq(
            f"per_seed.{s}",
            [g["outcome"], g["delta"], g["ci_low"], g["ci_high"]],
            [v["outcome"], v["delta"], v["ci_low"], v["ci_high"]],
        )
    eq("bpb.combined", rec["bpb"]["combined"], new["bpb"]["combined"])
    eq("bpb.improves", rec["bpb"]["improves"], new["bpb"]["improves"])
    eq("validity.failed", rec["validity"]["failed"], new["validity"]["failed"])
    eq(
        "validity.cluster_vs_item_disagree",
        rec["validity"]["cluster_vs_item_disagree"],
        new["validity"]["disagree"],
    )
    eq(
        "validity.time_split_sign_flip",
        rec["validity"]["time_split_sign_flip"],
        new["validity"]["time_flip"],
    )
    # D2-0398 ① — 표시 없는 문항이 있는 점수로는 판정이 나올 수 없음(독립 재셈의 안전망)
    marked_all = new["validity"]["time_split_all_marked"]
    if not marked_all:
        d.append(
            "validity.time_split_missing: 점수 기록에 시점 분리 표시가 없는 문항이 있는데 판정이 나옴"
        )
    # D2-0407 — 시점 분리 열을 못 셌으면 기록·요약에 그 사실이 눈에 띄게 있어야 함(조용히 지나가지 않음)
    ts_ran = new["columns"]["time_split"]["available"]
    eq(
        "validity.time_split_check",
        rec["validity"].get("time_split_check"),
        "ran" if ts_ran else "not_run_no_post_release_items",
    )
    notice = rec["validity"].get("time_split_notice")
    if ts_ran and notice is not None:
        d.append("validity.time_split_notice: 검사가 돌았는데 못 했다는 문구가 있음")
    if not ts_ran and (not notice or notice not in str(rec.get("sentence", ""))):
        d.append(
            "validity.time_split_notice: 시점 분리 검사를 못 했는데 기록 또는 요약 문장에 그 사실이 없음"
        )
    for col, v in new["columns"].items():
        g = rec["contamination_columns"][col]
        eq(f"contamination.{col}.available", g["available"], v["available"])
        if v["available"]:
            eq(
                f"contamination.{col}",
                [g["delta"], g["ci_low"], g["ci_high"]],
                [v["delta"], v["ci_low"], v["ci_high"]],
            )
    for t, subs in new["subjects"].items():
        for sj, v in subs.items():
            g = rec["subjects"][t][sj]
            for role, key in (("B0", "k0"), ("B1", "k1")):
                est, lo, hi = v[role]
                got = g[role]
                if (
                    got["k"] != v[key]
                    or abs(got["wilson"][0] - lo) > 1e-12
                    or abs(got["wilson"][1] - hi) > 1e-12
                ):
                    d.append(
                        f"subjects.{t}.{sj}.{role}: Wilson 기록 {got['wilson']} ≠ 재셈 [{lo}, {hi}]"
                    )
    return d


# ══════════════════════════ 작동특성·사전 등록 재셈 ══════════════════════════


def _tail(n: int, max_rate: float, true_rate: float) -> float:
    thr = Fraction(str(max_rate)) * n
    kmin = int(thr // 1) + 1
    r = Fraction(str(true_rate))
    return float(
        sum(Fraction(math.comb(n, x)) * r**x * (1 - r) ** (n - x) for x in range(kmin, n + 1))
    )


def oc_problems(doc: Mapping[str, Any]) -> list[str]:
    """oc.shape + oc.closed_forms_recompute — 닫힌 식은 기록된 값을 읽지 않고 처음부터 다시 셈."""
    p: list[str] = []
    need = (
        "versions",
        "false_worse",
        "audit_demotion",
        "scenarios",
        "false_go",
        "false_stop",
        "reps",
        "mcse_max",
        "fastpath_agreement",
        "assumptions_grid",
        "inputs",
    )
    miss = [k for k in need if k not in doc]
    if miss:
        return [f"oc.shape: oc.json 키 없음 {miss}"]
    fw = doc["false_worse"]
    for k, v in fw["analytic"].items():
        want = float(1 - Fraction(39, 40) ** int(k))
        if abs(v - want) > 1e-12:
            p.append(f"oc.closed_forms_recompute: false_worse.analytic[{k}] 기록 {v} ≠ 재셈 {want}")
    for k, v in fw["sim"].items():
        if not 0 <= v <= 1 or k not in fw.get("sim_mcse", {}):
            p.append(f"oc.shape: false_worse.sim[{k}] 값·표준오차 이상")
    if not doc["audit_demotion"]:
        p.append("oc.shape: audit_demotion 이 비었음")
    for row in doc["audit_demotion"]:
        want = _tail(row["n"], row["max_rate"], row["true_rate"])
        if abs(row["prob"] - want) > 1e-12:
            p.append(
                f"oc.closed_forms_recompute: 감사 강등 true_rate={row['true_rate']} 기록 {row['prob']} ≠ 재셈 {want}"
            )
    if not doc["scenarios"]:
        p.append("oc.shape: scenarios 가 비었음")
    for row in doc["scenarios"]:
        by_rule = {"(설정한 추세 규칙)": row["probs"], **row.get("probs_by_trend_rule", {})}
        for rule, pr in by_rule.items():
            tot = sum(pr.values())
            if any(not 0 <= x <= 1 for x in pr.values()) or abs(tot - 1) > 1e-9:
                p.append(f"oc.shape: {row['name']}·{rule} 확률이 0~1 이 아니거나 합 {tot} ≠ 1")
        if "reps" not in row or "mcse" not in row:
            p.append(f"oc.shape: {row['name']} 에 반복 수·표준오차 없음")
    return p


def prereg_problems(art: Path, doc: Mapping[str, Any], *, fresh_base: Path | None) -> list[str]:
    """prereg.shape + prereg.no_item_text + 분석 코드 지문·보존 ID sha·가짜 자료 판정 재셈. fresh_base 가 있으면 설치된 모듈 바이트와도 대조."""
    p: list[str] = []
    items = doc.get("items")
    if not isinstance(items, list) or [i.get("no") for i in items] != list(range(1, 17)):
        p.append("prereg.shape: items 가 1~16 번 항목을 순서대로 모두 갖지 않음")
    else:
        for it in items:
            v = it.get("value")
            if v is None or v == "" or v == {} or v == []:
                p.append(f"prereg.shape: 항목 {it['no']} 가 비었음")
    if not (art / "prereg.md").is_file():
        p.append("prereg.shape: prereg.md 가 없음")
    mods = doc.get("analysis_modules") or []
    if not mods:
        p.append("prereg.shape: analysis_modules 가 비었음")
    h = hashlib.sha256()
    for m in sorted(mods, key=lambda x: x["path"]):
        h.update(m["path"].encode() + b"\0" + m["sha256"].encode() + b"\n")
    if h.hexdigest() != doc.get("analysis_code_sha256"):
        p.append("prereg.shape: analysis_code_sha256 이 analysis_modules 에서 다시 셈한 값과 다름")
    if fresh_base is not None:
        for m in mods:
            now = hashlib.sha256((fresh_base / m["path"]).read_bytes()).hexdigest()
            if now != m["sha256"]:
                p.append(
                    f"prereg.freeze_fields: 분석 모듈 {m['path']} 의 지금 바이트 sha256 이 기록과 다름"
                )
    if not doc.get("config_snapshot"):
        p.append("prereg.shape: config_snapshot 이 비었음")
    if not isinstance(doc.get("dryrun"), dict) or not doc["dryrun"]:
        p.append("prereg.shape: dryrun 칸이 없음")
    # no_item_text
    bad: set[str] = set()

    def walk(x: Any) -> None:
        if isinstance(x, Mapping):
            bad.update(set(x) & TEXT_KEYS)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(doc)
    if bad:
        p.append(f"prereg.no_item_text: 문항 글 칸 이름이 있음 {sorted(bad)}")
    # 보존 ID sha 재셈
    lists = doc.get("holdout_id_lists") or {}
    gate = lists.get("gate_once") or {}
    ids = [i for t in sorted(gate) for i in gate[t]]
    if isinstance(items, list) and len(items) >= 1:
        want = hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()
        got = ((items[0].get("value") or {}).get("gate_once") or {}).get("sha256")
        if want != got:
            p.append(
                "prereg.shape: 항목 1 의 gate_once sha256 이 holdout_id_lists 에서 다시 셈한 값과 다름"
            )
    # 가짜 자료 판정 재셈
    try:
        cs = doc["config_snapshot"]
        cfg = {
            "tasks": cs["stop_rule.g1_tasks"],
            "weight_mode": cs["stop_rule.g1_task_weight"],
            "worse_mode": cs["stop_rule.g1_any_task_negative"],
            "stop_threshold_pp": cs["stop_rule.pilot_gain_threshold_pp"],
            "trend_rule": cs["stop_rule.trend_rule"],
            "checkpoints": cs["experiments.learning_curve_checkpoints"],
            "n_boot": cs["eval.bootstrap_n"],
            "pilot_seeds": cs["stop_rule.pilot_seeds"],
            "subject_subscores": cs["holdout.polqa_subject_subscores"],
        }
        gv = doc["holdout_id_lists"]["gate_once_groups"]
        sc = fakegen.fake_scores(
            gv,
            seeds=cfg["pilot_seeds"],
            checkpoints=cfg["checkpoints"],
            seed=fakegen.fake_seed(doc["holdout_ids_content_id"]),
        )
        new = recompute_judgement(
            sc["gate"],
            sc["curve"],
            sc["bpb"],
            cfg,
            f"dryrun:{doc['holdout_ids_content_id']}",
            "dryrun",
        )
        dr = doc["dryrun"]
        for name, a, b in (
            ("outcome", dr.get("outcome"), new["outcome"]),
            ("delta", dr.get("delta"), new["main"]["point_comb"]),
            ("ci_low", dr.get("ci_low"), new["main"]["ci_comb"][0]),
            ("ci_high", dr.get("ci_high"), new["main"]["ci_comb"][1]),
            ("cell", dr.get("cell"), new["cell"]),
        ):
            if a != b:
                p.append(f"verdict.prereg_dryrun_recheck: {name} 기록 {a!r} ≠ 독립 재셈 {b!r}")
    except (KeyError, ValueError, TypeError) as e:
        p.append(
            f"verdict.prereg_dryrun_recheck: 가짜 자료 판정을 다시 셀 수 없음 — {type(e).__name__}: {e}"
        )
    return p


def record_shape_problems(rec: Mapping[str, Any]) -> list[str]:
    p: list[str] = []
    need = (
        "outcome",
        "path",
        "tasks",
        "delta",
        "ci_low",
        "ci_high",
        "per_seed",
        "trend",
        "seed_agree",
        "subjects",
        "contamination_columns",
        "main_vs_gate",
        "sentence",
        "prereg_content_id",
        "versions",
    )
    miss = [k for k in need if k not in rec]
    if miss:
        return [f"judged.shape: record.json 키 없음 {miss}"]
    if rec["outcome"] not in ("stop", "worse", "go", "indeterminate"):
        p.append(f"judged.shape: outcome {rec['outcome']!r} 이 닫힌 목록 밖")
    if not rec["path"]:
        p.append("judged.shape: path 가 비었음")
    for t, v in rec["tasks"].items():
        if any(k not in v for k in ("ci_low", "ci_high", "groups", "items")):
            p.append(f"judged.shape: 과제 {t} 에 구간·묶음 수·문항 수 칸이 없음")
    bad: set[str] = set()

    def walk(x: Any) -> None:
        if isinstance(x, Mapping):
            bad.update(set(x) & TEXT_KEYS)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(rec)
    if bad:
        p.append(f"judged.no_item_text: 문항 글 칸 이름이 있음 {sorted(bad)}")
    return p


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))
