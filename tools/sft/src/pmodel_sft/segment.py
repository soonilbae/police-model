# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭
"""C 조각 이음 · 정식 멈춤 판정 · 파일럿 확인(docs/tools/sft.md §8.1·§8.2·§9·§13·§14 — 구현 회차 S4). torch 를 import 하지 않는다.

- **조각 끝**: 경보 지점 걸음 = round(몫 × T)(Python round — 계약 문안 그대로). 이음이 없으면 첫 지점, 있으면 `resume` 의 until_share 다음 지점.
- **정식 판정**(alarm.drop): 지점 평균 = 받은 생성 채점 묶음(벤치마다 하나 — 묶음 = eval_suite_content_id)의 정확도 단순 평균, 정확도 = results.jsonl 의 reward 평균
  (분모 = 채점 대상 전체 — 추출 실패는 reward 0 으로 이미 오답). 하락 = 출발 − 지점, 구간 = 문항 짝 bootstrap(벤치 안 같은 item_id 끼리 짝 · 벤치별 재표집 · 1,000 회) —
  공용 엔진 사본 forget.forgetting_point 를 그대로 씀(cpt §15.8 과 같은 계약 상수·같은 씨앗 규칙, 지점 열쇠 = 지점 걸음).
- **파일럿 확인**(pilot.gap): 격차 = A0 정확도 − 파일럿 정확도(두 묶음 문항을 합친 점 추정 — reward 합 ÷ 줄 수).
판정 결과(경보 여부·문턱·인정)는 measure 에 싣지 않는다(logs 에만 — 감사 TC3·D2-0595). measure 에는 입력에서 정해지는 측정값만.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ._vendor.pmodel_train import forget as FG

EVAL_TYPE = "eval_results"
STATE_TYPE = "sft_state"
NATIVE_TYPE = "checkpoint_native"
SERIES_TYPE = "checkpoint_series"
#: 정식 멈춤·파일럿 확인이 받는 채점 — 생성 채점 render-7 · 생각 끔(sft.md §8.1 ②·§8.2)
RENDER_GEN = "render-7"
THINKING_OFF = "off"
QUAD = ("resume", "alarm_model", "alarm_results", "alarm_reference")
PILOT = ("pilot_model", "pilot_results", "reference_results")
#: sft_state 의 state.json 키(sft.md §14 — types.toml sft_state)
STATE_KEYS = (
    "records",
    "init",
    "chat_source",
    "params_digest",
    "segment_key",
    "until_share",
    "step",
    "steps",
    "num_gpus",
    "format",
    "probe",
)
STATE_PROBE_KEYS = ("share", "avg", "drop_pp", "by_bench")
STATE_FORMATS = ("torch_save", "dcp")
#: 조각 열쇠 규칙(segment_key 의 계산 규칙이 바뀌면 올림)
SEGMENT_RULE = "sft-seg-1"


def _digest(d: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def point_step(share: float, total: int) -> int:
    """경보 지점 걸음 = round(몫 × T)(sft.md §14 trace.sft_order — 문안 그대로 Python round)."""
    return round(share * total)


def alarm_shares_problems(shares: Sequence[float], total: int | None) -> list[str]:
    """params.alarm_shares — 오름차순·(0,1) 안·중복 없음, T 를 알면 지점 걸음이 1 이상·T 미만·서로 다름(조각마다 걸음이 하나 이상)."""
    probs = []
    if not shares:
        return ["alarm_points 가 비었습니다"]
    if any(not (0 < float(s) < 1) for s in shares):
        probs.append(f"alarm_points {list(shares)} 에 (0, 1) 밖의 값이 있습니다")
    if any(b <= a for a, b in zip(shares, shares[1:], strict=False)):
        probs.append(f"alarm_points {list(shares)} 가 오름차순(중복 없음)이 아닙니다")
    if total and not probs:
        steps = [point_step(s, total) for s in shares]
        if (
            steps[0] < 1
            or steps[-1] >= total
            or any(b <= a for a, b in zip(steps, steps[1:], strict=False))
        ):
            probs.append(
                f"경보 지점 걸음 {steps}(round(몫 × T), T = {total})이 1 이상·T 미만·서로 다름이 아닙니다 — 조각마다 걸음이 하나 이상이어야 합니다"
            )
    return probs


def segment_key(
    params_digest: str, until_share: float, records: str, init: str, chat_source: str | None
) -> str:
    """조각 열쇠(sft.md §13 edges.alarm_same) — 조각의 params_digest·until_share·입력 content_id 들의 sha256 16진."""
    return _digest(
        {
            "rule": SEGMENT_RULE,
            "params_digest": params_digest,
            "until_share": until_share,
            "records": records,
            "init": init,
            "chat_source": chat_source,
        }
    )


# ───────────────────────── 생성 채점 결과(eval_results) ─────────────────────────


def read_results(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """bundle.json · results.jsonl 줄(item_id·reward). 반환 (bundle, rows, 문제)."""
    try:
        bundle = json.loads((d / "bundle.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {}, [], [f"bundle.json 을 읽지 못함 — {e}"]
    rows: list[dict[str, Any]] = []
    try:
        for ln in (d / "results.jsonl").read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                rows.append({"item_id": str(r["item_id"]), "reward": float(r["reward"])})
    except (OSError, ValueError, KeyError, TypeError) as e:
        return bundle, [], [f"results.jsonl 을 읽지 못함(item_id·reward) — {e}"]
    probs = []
    if not rows:
        probs.append("results.jsonl 에 줄이 없음")
    if len({r["item_id"] for r in rows}) != len(rows):
        probs.append("results.jsonl 에 같은 item_id 가 둘 이상(생성 채점은 문항당 한 줄)")
    for k in ("eval_suite_content_id", "model_content_id", "render", "dropped_items"):
        if k not in bundle:
            probs.append(f"bundle.json 키 없음 {k}")
    return bundle, rows, probs


def view(bundle: Mapping[str, Any]) -> dict[str, Any]:
    """두 묶음이 「같은 채점」인지 대조하는 칸(sft.md §8.1 · §8.2): 묶음 · 렌더 id · 생각 · 추출 규칙 · 생성 설정 · 뺀 문항 집합."""
    rd = bundle.get("render") or {}
    return {
        "render": rd.get("id"),
        "thinking": (rd.get("thinking") or {}).get("mode"),
        "extract_ref": bundle.get("extract_ref"),
        "gen_config": bundle.get("gen_config"),
        # 계약 꼴 [{item_id, reason}] — 꼴 밖 원소(글 등)도 내부 오류 없이 그 값으로 대조(어긋남을 칸 이름으로 알리게)
        "dropped": sorted(
            str(x.get("item_id")) if isinstance(x, dict) else repr(x)
            for x in bundle.get("dropped_items") or []
        ),
    }


def bench_name(bundle: Mapping[str, Any]) -> str:
    """벤치 표시 이름 = 과제 이름들 + 묶음 content_id 16진 앞 8자(벤치 이름을 코드에 두지 않음 — 산출에서 읽음)."""
    suite = str(bundle.get("eval_suite_content_id") or "")
    tasks = "+".join(sorted(bundle.get("scores") or {})) or "suite"
    return f"{tasks}@{suite.split(':')[-1][:8]}"


def pair_problems(
    a: Sequence[tuple[str, dict[str, Any]]],
    b: Sequence[tuple[str, dict[str, Any]]],
    *,
    a_model: str | None,
    b_model: str | None,
    a_label: str,
    b_label: str,
) -> list[str]:
    """두 결과 묶음 목록(이름, bundle)이 짝인지 — 모델 content_id · eval_suite 집합 같음(각 목록 안 중복 없음) · 묶음마다 render-7·생각 끔·추출 규칙·생성 설정·
    뺀 문항 집합 같음. 어긋난 칸을 모두 적음."""
    probs = []
    for label, lst, want in ((a_label, a, a_model), (b_label, b, b_model)):
        for name, bd in lst:
            if want is not None and bd.get("model_content_id") != want:
                probs.append(f"{label} {name} 의 모델 {bd.get('model_content_id')} ≠ 기대 {want}")
            v = view(bd)
            if v["render"] != RENDER_GEN or v["thinking"] != THINKING_OFF:
                probs.append(
                    f"{label} {name} 이 생성 채점·생각 끔이 아님(render {v['render']!r} · thinking {v['thinking']!r})"
                )
        suites = [str(bd.get("eval_suite_content_id")) for _, bd in lst]
        if len(set(suites)) != len(suites):
            probs.append(f"{label} 에 같은 평가 묶음이 둘 이상")
    sa = {str(bd.get("eval_suite_content_id")): (n, bd) for n, bd in a}
    sb = {str(bd.get("eval_suite_content_id")): (n, bd) for n, bd in b}
    if set(sa) != set(sb):
        probs.append(
            f"평가 묶음 집합(bundle.eval_suite_content_id)이 다름({a_label} 에만 {len(set(sa) - set(sb))}개 · {b_label} 에만 {len(set(sb) - set(sa))}개)"
        )
    for s in sorted(set(sa) & set(sb)):
        va, vb = view(sa[s][1]), view(sb[s][1])
        diff = [k for k in ("extract_ref", "dropped") if va[k] != vb[k]]
        ga, gb = va["gen_config"], vb["gen_config"]
        if (
            ga != gb
        ):  # 생성 설정은 하위 칸 이름까지(어긋난 칸을 모두 — sft.md 오류 문구 <어긋난 칸>)
            if isinstance(ga, dict) and isinstance(gb, dict):
                diff += [
                    f"gen_config.{k}" for k in sorted(set(ga) | set(gb)) if ga.get(k) != gb.get(k)
                ]
            else:
                diff.append("gen_config")
        if diff:
            probs.append(f"묶음 {s.split(':')[-1][:8]} 의 {diff} 가 두 쪽에서 다름")
    return probs


def item_rewards(rows: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    return {str(r["item_id"]): float(r["reward"]) for r in rows}


def drop_point(
    point: Sequence[tuple[dict[str, Any], list[dict[str, Any]]]],
    ref: Sequence[tuple[dict[str, Any], list[dict[str, Any]]]],
    step: int,
) -> dict[str, Any]:
    """지점의 생성 채점 하락(sft.md §8.1 ②) — 벤치마다 문항 짝(같은 item_id) · forget.forgetting_point(같은 재표집·구간 꼴).
    반환 {point_avg, start_avg, drop_pp, ci, by_bench{이름: {acc, base, diff_pp, questions}}, unpaired}."""
    by_ref = {str(bd.get("eval_suite_content_id")): (bd, rows) for bd, rows in ref}
    base: dict[tuple[str, str], float] = {}
    now: dict[tuple[str, str], float] = {}
    benches: dict[str, dict[str, Any]] = {}
    unpaired = 0
    for bd, rows in point:
        s = str(bd.get("eval_suite_content_id"))
        if s not in by_ref:
            continue
        name = bench_name(bd)
        rb = item_rewards(by_ref[s][1])
        ra = item_rewards(rows)
        keys = sorted(set(ra) & set(rb))
        unpaired += len(set(ra) ^ set(rb))
        for k in keys:
            base[(name, k)] = rb[k]
            now[(name, k)] = ra[k]
        benches[name] = {"part": FG.PART_FORGET, "in_alarm_avg": True, "items": len(keys)}
    pt = FG.forgetting_point(base, now, benches, step)
    base_avg = (
        sum(v["base"] for v in pt["by_bench"].values()) / len(pt["by_bench"])
        if pt["by_bench"]
        else None
    )
    return {
        "point_avg": pt["avg"],
        "start_avg": base_avg,
        "drop_pp": pt["drop_pp"],
        "ci": pt["ci"],
        "by_bench": {
            b: {k: v[k] for k in ("acc", "base", "diff_pp", "questions")}
            for b, v in sorted(pt["by_bench"].items())
        },
        "unpaired": unpaired,
    }


#: 문턱 비교(부동소수 여유 1e-9 %p — sft.md §19 「하락 2.0 정확히 = 통과」·「격차 5.0 정확히 = 통과」)는 공용 엔진 forget.over(tr-5 — S4 의 이 자리 함수를 옮김)
OVER_EPS_PP = FG.OVER_EPS_PP
over = FG.over


def alarmed(pt: Mapping[str, Any], judge: Mapping[str, Any]) -> bool:
    """정식 판정 — 하락 > drop_pp 이고(ci_excludes_zero 면) 구간이 0 을 덮지 않음(cpt forgetting_alarmed 와 같은 식 · 지점 열쇠 조건 없음 · 문턱 비교는 over)."""
    if not over(pt.get("drop_pp"), float(judge["drop_pp"])):
        return False
    if judge["ci_excludes_zero"]:
        lo, hi = pt["ci"]
        return lo > 0 or hi < 0
    return True


def pooled_accuracy(results: Sequence[tuple[dict[str, Any], list[dict[str, Any]]]]) -> float | None:
    """여러 묶음 문항을 합친 점 추정 — reward 합 ÷ 줄 수(분모 = 채점 대상 전체, sft.md §8.2)."""
    n = sum(len(rows) for _, rows in results)
    return sum(r["reward"] for _, rows in results for r in rows) / n if n else None


# ───────────────────────── 학습 상태(sft_state) ─────────────────────────


def state_problems(art: Path) -> list[str]:
    """state.sft_shape(types.toml sft_state) — state.json 키 · until_share ∈ (0,1) · step = round(until_share × steps)(표본이면 sample_steps) ·
    format 닫힌 값 · num_gpus ≥ 1 · params_digest·segment_key 64자 16진 · state/progress.json 이 있고 step 같음 · world = num_gpus · rng_rank*.pt 하나 이상."""
    try:
        st = json.loads((art / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"state.sft_shape: state.json 을 읽지 못함 — {e}"]
    if not isinstance(st, dict):
        return ["state.sft_shape: state.json 이 객체가 아님"]
    miss = [k for k in STATE_KEYS if k not in st]
    if miss:
        return [f"state.sft_shape: state.json 키 없음 {miss}"]
    probs = []
    us, step, steps = st["until_share"], st["step"], st["steps"]
    if not (isinstance(us, (int, float)) and 0 < us < 1):
        probs.append(f"state.sft_shape: until_share {us!r} 가 (0, 1) 안이 아님")
    elif not (isinstance(steps, int) and isinstance(step, int)):
        probs.append("state.sft_shape: step·steps 가 정수가 아님")
    else:
        want = st.get("sample_steps", point_step(us, steps))
        if step != want:
            probs.append(f"state.sft_shape: step {step} ≠ round(until_share × steps) = {want}")
    if st["format"] not in STATE_FORMATS:
        probs.append(f"state.sft_shape: format {st['format']!r} ∉ {STATE_FORMATS}")
    if not (isinstance(st["num_gpus"], int) and st["num_gpus"] >= 1):
        probs.append("state.sft_shape: num_gpus 가 1 이상 정수가 아님")
    for k in ("params_digest", "segment_key"):
        v = st[k]
        if not (isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdef" for c in v)):
            probs.append(f"state.sft_shape: {k} 가 64자 16진이 아님")
    pr = st["probe"]
    if pr is not None and not (isinstance(pr, dict) and set(pr) == set(STATE_PROBE_KEYS)):
        probs.append(
            f"state.sft_shape: probe 칸 {sorted(pr) if isinstance(pr, dict) else pr!r} ≠ {list(STATE_PROBE_KEYS)}"
        )
    try:
        prog = json.loads((art / "state" / "progress.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [*probs, f"state.sft_shape: state/progress.json 을 읽지 못함 — {e}"]
    if prog.get("step") != step or prog.get("world") != st["num_gpus"]:
        probs.append(
            f"state.sft_shape: progress.json step·world({prog.get('step')}·{prog.get('world')}) ≠ state.json({step}·{st['num_gpus']})"
        )
    if not list((art / "state").glob("rng_rank*.pt")):
        probs.append("state.sft_shape: state/ 에 rng_rank*.pt 가 없음")
    return probs
