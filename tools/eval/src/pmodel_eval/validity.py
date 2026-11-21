# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(G·S)
"""하네스 타당성 관문 규칙(docs/tools/eval.md §27.3 · §27.4 — 사람 결정 D2-0579 [3]) — 순수 파이썬(결과 묶음 줄·bundle·measures 를 받음).

검사(값 = config eval.validity):
  (a) 벤치·채점 방식마다 정확도 95% 구간 하한(문항 단위 부트스트랩 — 시드 `{ci_seed}:__all__`, evaluate 의 전체 구간과 같은 재표집) > 우연 수준 + chance_margin_pp
  (b) 벤치·채점 방식마다 고른 보기 자리의 최대 몫 ≤ 정답 자리의 최대 몫 + position_margin_pp
      — 우도는 (문항, 순환) 줄마다, 생성은 표지를 읽은 줄만(추출 실패·multi·기권 뺌 — 그것은 (d)·정확도 쪽에서 셈). 정답 자리 몫도 같은 줄에서 셈.
  (c) 채팅 틀 선언 from_tokenizer 모델만: render-3 우도와 render-7 생성이 둘 다 있는 벤치들의 평균 정확도 차 ≤ render_gap_pp.
      둘이 함께 있는 벤치가 없으면 null(재지 않음 — 이유를 남김).
  (d) 생성 결과: 결과 줄 수 = 묶음 문항 − 장부 dropped(길이 초과·제외 목록) · 표본 아님 · harness eval-3·extract-2 · 정확도 = 줄 reward 평균(분모 전체).
판정: 기준점 행(체크포인트 init.mode 가 pretrained·random — 학습 계보 없음) — (a)(b)(d) 하나라도 실패 → exclude_row, (c) 만 실패 → exclude_likelihood.
학습한 행 — 실패가 있으면 flag_trained(빼지 않고 「하네스 경보」), 없으면 pass. 다른 단계의 상태를 바꾸지 않음(D2-0048).
공개 점수 재현(§27.4)은 보고만 — |차| > PUBLIC_FLAG_PP_V1 이면 표시.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from . import genscore as G
from . import scoring as S

RULE = "validity-1"
PUBLIC_FLAG_PP_V1 = 5
BASELINE_MODES = ("pretrained", "random")
LIKELIHOOD_RENDERS = ("render-1", "render-3")
VERDICTS = ("pass", "exclude_row", "exclude_likelihood", "flag_trained")
DOC_KEYS = (
    "rule",
    "row",
    "model_content_id",
    "lineage",
    "baseline",
    "chat_template",
    "values",
    "inputs",
    "checks",
    "verdict",
    "failed",
    "reasons",
    "public_reference",
)


def _pp(x: float) -> float:
    return x / 100.0


def _r(x: float | None) -> float | None:
    return None if x is None else round(x, 10)


def item_scores(rows: Sequence[Mapping[str, Any]]) -> list[float]:
    per: dict[int, list[float]] = {}
    for r in rows:
        per.setdefault(int(r["problem_idx"]), []).append(float(r["reward"]))
    return [sum(v) / len(v) for _k, v in sorted(per.items())]


def accuracy(rows: Sequence[Mapping[str, Any]]) -> float | None:
    v = item_scores(rows)
    return sum(v) / len(v) if v else None


def check_a(
    rows: Sequence[Mapping[str, Any]],
    chance: float | None,
    margin_pp: float,
    *,
    bootstrap_n: int,
    ci_seed: int,
) -> dict[str, Any]:
    vals = item_scores(rows)
    lo, _hi = S.bootstrap_ci(vals, bootstrap_n, f"{ci_seed}:__all__")
    ok = lo is not None and chance is not None and lo > chance + _pp(margin_pp)
    return {
        "n": len(vals),
        "accuracy": _r(sum(vals) / len(vals)) if vals else None,
        "ci_low": _r(lo),
        "chance": _r(chance),
        "margin_pp": margin_pp,
        "pass": bool(ok),
    }


def _pos(letter: Any) -> int | None:
    if isinstance(letter, str) and len(letter) == 1 and letter in S.LETTERS:
        return S.LETTERS.index(letter)
    return None


def check_b(rows: Sequence[Mapping[str, Any]], margin_pp: float) -> dict[str, Any]:
    chosen: Counter[int] = Counter()
    gold: Counter[int] = Counter()
    for r in rows:
        c, g = _pos(r.get("extracted_answer")), _pos(r.get("expected_answer"))
        if c is None or g is None:
            continue
        chosen[c] += 1
        gold[g] += 1
    n = sum(chosen.values())
    if n == 0:
        return {"n_rows": 0, "chosen_max": None, "gold_max": None, "chosen_pos": None, "gold_pos": None,
                "margin_pp": margin_pp, "pass": False}  # fmt: skip
    cp, cn = min(chosen.items(), key=lambda kv: (-kv[1], kv[0]))
    gp, gn = min(gold.items(), key=lambda kv: (-kv[1], kv[0]))
    ok = cn / n <= gn / n + _pp(margin_pp)
    return {
        "n_rows": n,
        "chosen_max": _r(cn / n),
        "gold_max": _r(gn / n),
        "chosen_pos": S.LETTERS[cp],
        "gold_pos": S.LETTERS[gp],
        "margin_pp": margin_pp,
        "pass": bool(ok),
    }


def check_d(
    rows: Sequence[Mapping[str, Any]], bundle: Mapping[str, Any], measures: Mapping[str, Any]
) -> dict[str, Any]:
    led = measures.get("eval.ledger") or {}
    dropped = led.get("dropped") or {}
    beyond = int(dropped.get("beyond_limit") or 0)
    n_in = led.get("in")
    expect = (
        None
        if not isinstance(n_in, int)
        else n_in - sum(int(v) for k, v in dropped.items() if k != "beyond_limit")
    )
    why: list[str] = []
    if beyond:
        why.append(
            f"표본 실행(앞 {n_in - beyond if isinstance(n_in, int) else '?'} 문항만) — 묶음 전체가 아님"
        )
    if expect is None or expect != len(rows):
        why.append(f"결과 줄 {len(rows)} ≠ 묶음 문항 − 장부 dropped {expect}")
    if (
        bundle.get("harness_version") != G.HARNESS_VERSION_GEN
        or bundle.get("extract_ref") != G.EXTRACT_REF
    ):
        why.append(
            f"옛 판 결과(harness {bundle.get('harness_version')} · 추출 {bundle.get('extract_ref')} — {G.HARNESS_VERSION_GEN}·{G.EXTRACT_REF} 가 아님)"
        )
    if any(not isinstance((r.get("scoring_details") or {}).get("extract"), dict) for r in rows):
        why.append("추출 기록이 없는 줄이 있음")
    if any(int(r.get("repeat", 0)) != 0 for r in rows):
        why.append("문항당 한 줄이 아님")
    acc = accuracy(rows)
    m_acc = measures.get("eval.accuracy")
    if acc is not None and (not isinstance(m_acc, (int, float)) or abs(float(m_acc) - acc) > 1e-12):
        why.append(f"measure 정확도 {m_acc} ≠ 줄 reward 평균 {acc}(분모가 채점 대상 전체가 아님)")
    return {"n_rows": len(rows), "n_items": expect, "pass": not why, "why": why}


def bench_labels(inputs: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """suite content_id → 벤치 이름(과제 이름 정렬 이음, 같은 이름의 다른 묶음은 @ + content_id 앞 12)."""
    names: dict[str, str] = {}
    for x in inputs:
        names.setdefault(x["suite"], ",".join(x["tasks"]) or x["suite"][15:27])
    seen: Counter[str] = Counter(names.values())
    return {s: (n if seen[n] == 1 else f"{n}@{s[15:27]}") for s, n in names.items()}


def evaluate(
    *,
    row: str,
    model_content_id: str,
    decl: Mapping[str, Any],
    init_mode: str | None,
    inputs: Sequence[Mapping[str, Any]],
    values: Mapping[str, Any],
    bootstrap_n: int,
    ci_seed: int,
) -> dict[str, Any]:
    """inputs[{role(likelihood|generation), content_id, suite, tasks, render, rows, bundle, measures, gen_cond}] → baseline_validity 문서."""
    labels = bench_labels(inputs)
    a: dict[str, dict[str, Any]] = {}
    b: dict[str, dict[str, Any]] = {}
    d: dict[str, dict[str, Any]] = {}
    acc_by: dict[tuple[str, str], float | None] = {}
    failed: list[str] = []
    reasons: list[str] = []
    for x in inputs:
        bench = labels[x["suite"]]
        sc = "generate_parse" if x["role"] == "generation" else "letter_likelihood"
        a.setdefault(bench, {})[sc] = ca = check_a(
            x["rows"],
            x["bundle"].get("chance"),
            values["chance_margin_pp"],
            bootstrap_n=bootstrap_n,
            ci_seed=ci_seed,
        )
        b.setdefault(bench, {})[sc] = cb = check_b(x["rows"], values["position_margin_pp"])
        acc_by[(bench, x["render"])] = ca["accuracy"]
        if not ca["pass"]:
            failed.append(f"a:{bench}:{sc}")
            reasons.append(
                f"(a) {bench} {sc}: 정확도 95% 하한 {ca['ci_low']} ≤ 우연 {ca['chance']} + {values['chance_margin_pp']}%p"
            )
        if not cb["pass"]:
            failed.append(f"b:{bench}:{sc}")
            reasons.append(
                f"(b) {bench} {sc}: 고른 자리 {cb['chosen_pos']} 몫 {cb['chosen_max']} > 정답 자리 {cb['gold_pos']} 몫 {cb['gold_max']} + {values['position_margin_pp']}%p"
                if cb["n_rows"]
                else f"(b) {bench} {sc}: 보기 표지를 읽은 줄이 없음"
            )
        if x["role"] == "generation":
            d.setdefault(bench, {})[sc] = cd = check_d(x["rows"], x["bundle"], x["measures"])
            if not cd["pass"]:
                failed.append(f"d:{bench}:{sc}")
                reasons.append(f"(d) {bench}: " + "; ".join(cd["why"]))
    c: dict[str, Any] | None = None
    instruct = decl.get("chat_template") == "from_tokenizer"
    if instruct:
        both = sorted(
            bn
            for bn in {k[0] for k in acc_by}
            if (bn, "render-3") in acc_by and (bn, "render-7") in acc_by
        )
        if both:
            lk = [acc_by[(bn, "render-3")] for bn in both]
            gn = [acc_by[(bn, "render-7")] for bn in both]
            if all(v is not None for v in lk + gn):
                lm = sum(lk) / len(lk)  # type: ignore[arg-type]
                gm = sum(gn) / len(gn)  # type: ignore[arg-type]
                gap = abs(lm - gm)
                c = {
                    "benches": both,
                    "likelihood": _r(lm),
                    "generation": _r(gm),
                    "gap": _r(gap),
                    "margin_pp": values["render_gap_pp"],
                    "pass": gap <= _pp(values["render_gap_pp"]) + 1e-12,
                }
                if not c["pass"]:
                    failed.append("c")
                    reasons.append(
                        f"(c) 채팅 틀 우도 {c['likelihood']} 와 생성 채점 {c['generation']} 의 차 {c['gap']} > {values['render_gap_pp']}%p — 생성 채점으로만 비교"
                    )
        if c is None:
            reasons.append("(c) 재지 않음 — render-3 우도와 render-7 생성이 함께 있는 벤치가 없음")
    baseline = init_mode in BASELINE_MODES
    hard = [f for f in failed if f != "c"]
    if baseline:
        verdict = "exclude_row" if hard else ("exclude_likelihood" if failed else "pass")
    else:
        verdict = "flag_trained" if failed else "pass"
    return {
        "rule": RULE,
        "row": row,
        "model_content_id": model_content_id,
        "lineage": init_mode,
        "baseline": baseline,
        "chat_template": decl.get("chat_template"),
        "values": {
            k: values[k]
            for k in ("chance_margin_pp", "position_margin_pp", "render_gap_pp", "denominator")
        },
        "inputs": [
            {
                "role": x["role"],
                "content_id": x["content_id"],
                "render": x["render"],
                "suite": x["suite"],
                "bench": labels[x["suite"]],
            }  # fmt: skip
            for x in inputs
        ],
        "checks": {"a": a, "b": b, "c": c, "d": d},
        "verdict": verdict,
        "failed": failed,
        "reasons": reasons,
        "public_reference": public_reference(
            row, inputs, labels, acc_by, values.get("public_reference") or []
        ),
    }


def our_condition(x: Mapping[str, Any]) -> dict[str, Any]:
    if x["role"] == "generation":
        gc = x["bundle"].get("gen_config") or {}
        th = ((x["bundle"].get("render") or {}).get("thinking") or {}).get("mode")
        return {
            "render": x["render"],
            "thinking": th,
            "shots": 0,
            "max_tokens": gc.get("max_tokens"),
        }
    return {"render": x["render"], "shots": 0}


def public_reference(
    row: str,
    inputs: Sequence[Mapping[str, Any]],
    labels: Mapping[str, str],
    acc_by: Mapping[tuple[str, str], float | None],
    refs: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """§27.4 — 공개 점수 항목마다 조건이 같은 우리 결과와의 차(보고만). 항목이 없으면 「비교 자료 없음」."""
    mine = [e for e in refs if e.get("model") == row]
    if not mine:
        return {"status": "비교 자료 없음", "flag_pp": PUBLIC_FLAG_PP_V1, "items": []}
    items = []
    for e in mine:
        cands = [x for x in inputs if labels[x["suite"]] == e["bench"]]
        got: dict[str, Any] = {"model": e["model"], "bench": e["bench"], "value": e["value"],
                               "condition": dict(e["condition"]), "source": e["source"]}  # fmt: skip
        if not cands:
            items.append(
                {**got, "status": "벤치 없음", "ours": None, "diff_pp": None, "flag": None}
            )
            continue
        hit = next(
            (x for x in sorted(cands, key=lambda x: x["role"] != "generation")
             if e["condition"] and all(our_condition(x).get(k) == v for k, v in e["condition"].items())),
            None,
        )  # fmt: skip
        if hit is None:
            items.append(
                {**got, "status": "조건 다름", "ours": None, "diff_pp": None, "flag": None}
            )
            continue
        ours = acc_by[(labels[hit["suite"]], hit["render"])]
        diff = None if ours is None else round((ours - float(e["value"])) * 100, 6)
        flag = diff is not None and abs(diff) > PUBLIC_FLAG_PP_V1
        items.append(
            {
                **got,
                "status": "비교함",
                "ours": ours,
                "diff_pp": diff,
                "flag": "재현 차 큼 — 렌더·생각 끄기·출력 상한 확인" if flag else None,
            }  # fmt: skip
        )
    return {"status": "비교함", "flag_pp": PUBLIC_FLAG_PP_V1, "items": items}
