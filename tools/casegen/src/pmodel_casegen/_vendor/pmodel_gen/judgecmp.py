# vendored from: packages/pmodel-gen/src/pmodel_gen/judgecmp.py
# sha256: 933f115b660c6d708e2fdcf34090b752160135397a79425e283f3d4fa357d0cd
# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, N812, N806 — 사람용 표 글자(가운뎃점·물결) · 모듈 한 글자 별칭 · 표 줄 목록 L
"""판정 방식 비교 `judge_compare`(엔진 설계 §E9.10 (다)) — 갈래 장부(judge_rerun)들을 **단위**로 짝 비교해 채택 규칙으로 채택·기각·라벨 더 필요를 적는다.

공개 자리:
- `judge_compare_precheck(tool, p, out, f) -> list[Finding]`
- `run_judge_compare(tool, *, raw, out, bundle, argv, t0) -> dict` — 산출 역할 `judge_report`
- `post_judge_report(tool, d, out, p) -> list[Finding]`
- 순수 함수 `build_report(...)`·`decide(...)`·`recompute_problems(doc)` — 시험·postcheck 가 씀

셈의 정의(설계 범위 안의 결정 — 산출 md 머리에도 적음):
- 단위 = 기준 장부 단위(GE56). 기준 장부 항목(origin base|both)만 단위 셈에 듦. 갈래 X 의 단위 결과 = 시도 순으로 X 가 처음 통과시킨 항목을 「채택」, 없으면 탈락(`incomplete` 은 탈락).
- `no_rewrite_lost` = 기준 갈래가 그 단위의 **첫 판정 항목**을 채택했는데 X 는 그 단위를 채택하지 않은 수(장부에 X 를 위한 고쳐 쓴 시도가 없어 X 에게 불리한 치우침).
- 라벨: 행의 라벨 가운데 `defect = null`(qa-v1 등)은 무시. 한 행에 여러 판의 라벨이 남으면 `superseded` 의 `round` 판은 버리고, 그래도 여럿이면 머리 `rounds` 순서의 마지막 판. 감사자 둘 이상이 모두 결함 = 일치 결함, 모두 정상 = 정상, 갈림 = 뺌(`label_split_excluded`), 감사자 하나뿐인 행 = 뺌.
  항목의 판단 = 항목 `row_ids` 행들의 판단(결함·정상이 섞이면 갈림).
- 결함 포착률·정상 통과율 = 라벨 있는 모든 항목(기준 장부 + 개발 묶음 전용)에서 셈.
- 판정 통과분 결함률(GE71·D2-0478 ④): 공통 = X 와 기준 갈래가 같은 시도를 채택한 단위. 공통 몫 결함률 = 공통 단위의 채택 항목 가운데 라벨 있는 것(층위 `new_pass`·`pair` 행만으로 라벨된 항목은 뺌)을
  층 가중 — 층 몫 = 공통 단위의 `stratum` 분포, 라벨 없는 층은 공통 라벨 전체 비율로 채움(`filled_strata`). 새 통과분(X 만 채택) 결함 수는 라벨이 없으면 낙관 0·보수 N_new,
  추가 라벨 표본 = 새 통과분을 sha256(`topup:<seed>:<item_id>`) 순으로 늘어놓은 앞 min(N_new, new_pass_topup_max) 개(D2-0478 ②). 표본 가운데 두 감사자 라벨이 없는 것이
  `topup_pick`(라벨할 대상 — 이미 다른 판 라벨이 있는 항목은 빼고 고름, D2-0486 ③ 고침). 표본이 모두 라벨되면(`topup_pick` 빔) `topup` = 표본의 {일치 결함 k, 판단 가능 n}
  으로 점 추정 — n = N_new 이면 D_new = k, 아니면 (k ÷ n) × N_new. 표본이 덜 라벨됐으면 `topup` = null(점 추정 없음 — 라벨 하나로 넓혀 세지 않음). 새 통과분이 0 이면 점 추정 = 공통 몫.
  새 통과분 추가 라벨 판(층위 `new_pass`)의 행은 rejudge 가 붙인 `row_ids` 밖에서 행 `origin.item_id`(감사 열쇠의 판정 항목 id)로 항목에 붙는다.
  `dev_estimate` = 개발 묶음 전용 항목 가운데 층위 `judge_fail` 행이고 기준 갈래 탈락·X 통과인 항목의 일치 결함 몫(참고).
- 비용: 판정 토큰 = 항목 `tokens.prompt + tokens.completion`(OpenAI usage 의 completion 이 추론 몫을 포함 — reasoning 은 더하지 않음). `tokens_per_item` = 모든 항목의 판정 토큰 평균.
  `tokens_per_accepted` = (X 채택 단위들의 기준 장부 생성 토큰(호출 칸 gen·gen.* 의 usage prompt+completion) + X 의 기준 장부 항목 전부의 판정 토큰) ÷ X 채택 단위 수.
- 차이(diffs): `accept_rate` = 점 추정 est(단위 짝 차의 평균) + 단위 짝 부트스트랩 구간 lo·hi(참고 — 단위 재표집, BOOT_N·BOOT_SEED = compare 상수) X − 기준 · `pass_defect` = est 점 추정 차, lo 낙관 끝 차, hi 보수 끝 차(기준 갈래 값 = 기준 점 추정) ·
  `tokens_per_accepted` = est X ÷ 기준.
- 채택 규칙(`decide` — D2-0471 ②·D2-0478 ④·D2-0479 ①·D2-0486 ③): ① 채택률 차는 **점 추정**(단위 짝 차의 평균 `est`) ≥ −폭₁ — 비용 절감 갈래만 거르는 조건이고,
  품질 개선 갈래(kind quality)에는 적용하지 않고 기록만(D2-0479 ①·D2-0483 — 「결함 개선(보수 끝) + 비용 ≤ 상한」만). 부트스트랩 구간(lo·hi)은 참고로 남김.
- `chosen` = 채택된 갈래 가운데(품질 갈래 먼저 — 결함률 점 추정(없으면 보수 끝) 낮은 순, 다음 비용 갈래 — 채택 1건당 토큰 작은 순, 같으면 결함 포착률 높은 순), 채택 없음이면
  「라벨 더 필요」 갈래가 있으면 null(아직 못 정함), 없으면 기준 갈래 이름(지금 판정 유지).
"""

from __future__ import annotations

import hashlib
import math
import random
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .bound import F, M
from .compare import BOOT_N, BOOT_SEED, _q
from .measures import usage_of

if TYPE_CHECKING:
    from .gencli import GenTool

OUT_TYPE = "judge_compare"
ERR = "judge_compare_setup_mismatch"
FILES = ("judge_compare.json", "judge_compare.md", "judge_compare.tsv")
CRITERIA_KEYS = (
    "acceptance_drop_max_pp",
    "defect_rise_max_pp",
    "require_cost_reduction",
    "quality_cost_cap",
    "defect_decide_on",
    "new_pass_topup_max",
)
ARM_KEYS = {"name", "kind", "metrics"}
METRIC_KEYS = {
    "n_units",
    "accept_rate",
    "no_rewrite_lost",
    "items_judged",
    "capture",
    "normal_pass",
    "label_split_excluded",
    "pass_defect",
    "probe",
    "tokens_per_item",
    "tokens_per_accepted",
    "latency_p50",
    "latency_p90",
    "incomplete",
}
TOP_KEYS = {
    "tool",
    "reference_arm",
    "arms",
    "diffs",
    "decision",
    "chosen",
    "criteria",
    "quality_target_ref",
    "inputs",
}


def measure_names(tool_name: str) -> list[str]:
    return [f"{tool_name}.judge_compare.arms", f"{tool_name}.judge_compare.decision"]


def _r(x: float | None) -> float | None:
    return None if x is None else round(x, 6)


def _rate(k: int, n: int) -> float | None:
    return None if n == 0 else round(k / n, 6)


# ───────────────────────────── 라벨 ─────────────────────────────


def row_judgments(
    audits: Sequence[tuple[Mapping[str, Any], list[dict], list[dict]]],
) -> tuple[dict[str, str], dict[str, dict]]:
    """행 id → defect|ok|split|single, 행 id → 행. 여러 개발 묶음(판)을 합친다."""
    rows: dict[str, dict] = {}
    by_row: dict[str, list[dict]] = {}
    order: dict[str, int] = {}
    superseded: set[str] = set()
    for head, rws, lbs in audits:
        for i, r in enumerate(head.get("rounds") or []):
            order.setdefault(str(r.get("round")), len(order) + i)
        for s in head.get("superseded") or []:
            superseded.add(str(s.get("round")))
        for r in rws:
            rows[r["row_id"]] = r
        for lb in lbs:
            if lb.get("defect") is None:
                continue
            by_row.setdefault(lb["row_id"], []).append(lb)
    out: dict[str, str] = {}
    for rid, lbs in by_row.items():
        rounds = sorted({str(x.get("round")) for x in lbs}, key=lambda r: (order.get(r, 10**6), r))
        if len(rounds) > 1:
            keep = [r for r in rounds if r not in superseded and r.split("-")[0] not in superseded]
            rounds = keep or rounds
        last = rounds[-1]
        mine = [x for x in lbs if str(x.get("round")) == last]
        per: dict[str, bool] = {}
        for x in mine:
            per[str(x.get("reviewer"))] = bool(x["defect"])
        if len(per) < 2:
            out[rid] = "single"
        elif all(per.values()):
            out[rid] = "defect"
        elif not any(per.values()):
            out[rid] = "ok"
        else:
            out[rid] = "split"
    return out, rows


def item_judgment(
    item: Mapping[str, Any],
    judg: Mapping[str, str],
    *,
    skip_layers: frozenset[str] = frozenset(),
    rows: Mapping[str, dict] | None = None,
) -> str | None:
    """항목의 판단 — defect|ok|split, 라벨 없음 None. `skip_layers` 층위 행은 보지 않음."""
    got = set()
    for rid in item.get("row_ids") or []:
        if rows is not None and skip_layers and (rows.get(rid) or {}).get("layer") in skip_layers:
            continue
        j = judg.get(rid)
        if j in ("defect", "ok", "split"):
            got.add(j)
    if not got:
        return None
    if "split" in got or got == {"defect", "ok"}:
        return "split"
    return got.pop()


def _rows_layers(item: Mapping[str, Any], rows: Mapping[str, dict]) -> set[str]:
    return {str((rows.get(r) or {}).get("layer")) for r in item.get("row_ids") or []}


# ───────────────────────────── 갈래 지표 ─────────────────────────────


def _is_base(it: Mapping[str, Any]) -> bool:
    return it.get("origin") in ("base", "both")


def unit_items(items: Sequence[Mapping[str, Any]]) -> dict[str, list[Mapping[str, Any]]]:
    by: dict[str, list[Mapping[str, Any]]] = {}
    for it in items:
        if _is_base(it):
            by.setdefault(str(it["unit_id"]), []).append(it)
    for v in by.values():
        v.sort(key=lambda x: (int(x.get("attempt") or 0), x["item_id"]))
    return by


def adopted(by_unit: Mapping[str, list[Mapping[str, Any]]]) -> dict[str, Mapping[str, Any] | None]:
    """단위 → 처음 통과한 항목(없으면 None)."""
    return {
        u: next((it for it in its if it.get("outcome") == "pass"), None)
        for u, its in by_unit.items()
    }


def _tok(it: Mapping[str, Any]) -> int:
    t = it.get("tokens") or {}
    return int(t.get("prompt") or 0) + int(t.get("completion") or 0)


def gen_tokens_by_unit(base_calls: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    out: Counter[str] = Counter()
    for r in base_calls:
        c = str(r.get("cell") or "")
        if (c == "gen" or c.startswith("gen.")) and r.get("unit_id"):
            a, b = usage_of(r)
            out[str(r["unit_id"])] += a + b
    return dict(out)


def _topup_order(seed: int, ids: Sequence[str]) -> list[str]:
    return sorted(ids, key=lambda i: (hashlib.sha256(f"topup:{seed}:{i}".encode()).hexdigest(), i))


def pass_defect_bounds(
    dc: float | None, n_common: int, n_new: int, topup: Mapping[str, Any] | None
) -> dict[str, float | None]:
    """공통 몫 결함률·공통·새 통과분 수·추가 라벨에서 낙관·보수·점 추정(산출 json 만으로 다시 셈 — recompute 가 씀)."""
    nx = n_common + n_new
    if dc is None or nx == 0:
        return {"optimistic": None, "conservative": None, "point": None}
    base = dc * n_common
    opt, cons = base / nx, (base + n_new) / nx
    point: float | None = None
    if n_new == 0:
        point = dc
    elif topup and topup.get("n"):
        k, n = int(topup["k"]), int(topup["n"])
        d_new = float(k) if n >= n_new else k / n * n_new
        point = (base + d_new) / nx
    return {"optimistic": _r(opt), "conservative": _r(cons), "point": _r(point)}


def topup_sample(
    new_items: Sequence[Mapping[str, Any]],
    judg: Mapping[str, str],
    rows: Mapping[str, dict],
    *,
    seed: int,
    topup_max: int | None,
) -> tuple[dict[str, Any] | None, list[str]]:
    """새 통과분 추가 라벨(D2-0478 ②·D2-0486 ③) — (topup, topup_pick).

    표본 = 새 통과분 항목을 `topup` 순으로 늘어놓은 앞 min(N_new, topup_max) 개. 표본 가운데 판단이 없는(라벨 없음·감사자 하나) 항목이 `topup_pick`.
    표본이 모두 판단되면 topup = {n(일치 결함 + 일치 정상), k(일치 결함), round(라벨 판들)} — 갈림은 n 에서 빠짐. 덜 판단되면 topup = None(점 추정 없음)."""
    if not new_items:
        return None, []
    order = _topup_order(seed, [str(it["item_id"]) for it in new_items])
    size = len(order) if not topup_max else min(len(order), int(topup_max))
    by_id = {str(it["item_id"]): it for it in new_items}
    sample = [by_id[i] for i in order[:size]]
    judged = [(it, item_judgment(it, judg, rows=rows)) for it in sample]
    pick = [str(it["item_id"]) for it, j in judged if j is None]
    if pick:
        return None, pick
    lab = [(it, j) for it, j in judged if j in ("defect", "ok")]
    rounds = sorted(
        {
            str((rows.get(r) or {}).get("round"))
            for it, _j in lab
            for r in it.get("row_ids") or []
            if judg.get(r) in ("defect", "ok")
        }
    )
    return {
        "n": len(lab),
        "k": sum(1 for _it, j in lab if j == "defect"),
        "round": ",".join(rounds),
    }, []


def attach_rows(
    items: Sequence[Mapping[str, Any]], extra: Mapping[str, Sequence[str]]
) -> list[dict[str, Any]]:
    """행 `origin.item_id` 로 이어지는 개발 묶음 행(새 통과분 추가 라벨 — 층위 new_pass)을 항목 `row_ids` 에 더한 사본(이미 있으면 그대로)."""
    out: list[dict[str, Any]] = []
    for it in items:
        add = [r for r in extra.get(str(it["item_id"])) or () if r not in (it.get("row_ids") or [])]
        out.append({**it, "row_ids": [*(it.get("row_ids") or []), *add]} if add else dict(it))
    return out


def item_refs(rows: Mapping[str, dict]) -> dict[str, list[str]]:
    """판정 항목 id → 그 항목을 가리키는 행 id 들(행 `origin.item_id` — 새 통과분 추가 라벨 판의 감사 열쇠에서 옴)."""
    out: dict[str, list[str]] = {}
    for rid, r in sorted(rows.items()):
        iid = (r.get("origin") or {}).get("item_id")
        if iid:
            out.setdefault(str(iid), []).append(rid)
    return out


def arm_metrics(
    arm: Mapping[str, Any],
    ref: Mapping[str, Any],
    *,
    judg: Mapping[str, str],
    rows: Mapping[str, dict],
    gen_tok: Mapping[str, int],
    seed: int,
    topup_max: int | None,
) -> dict[str, Any]:
    items = arm["items"]
    by_unit = unit_items(items)
    ad = adopted(by_unit)
    ref_by = unit_items(ref["items"])
    ref_ad = adopted(ref_by)
    units = sorted(by_unit)
    accepted = [u for u in units if ad[u] is not None]
    lost = sum(
        1
        for u in units
        if ref_ad.get(u) is not None
        and ref_by[u]
        and ref_ad[u]["item_id"] == ref_by[u][0]["item_id"]
        and ad[u] is None
    )
    base_items = [it for it in items if _is_base(it)]
    # 라벨 지표
    cap_k = cap_n = ok_k = ok_n = split = 0
    for it in items:
        j = item_judgment(it, judg, rows=rows)
        if j == "split":
            split += 1
        elif j == "defect":
            cap_n += 1
            cap_k += it.get("outcome") != "pass"
        elif j == "ok":
            ok_n += 1
            ok_k += it.get("outcome") == "pass"
    # 판정 통과분 결함률
    common = [
        u
        for u in accepted
        if ref_ad.get(u) is not None and ref_ad[u]["item_id"] == ad[u]["item_id"]
    ]
    new = [u for u in accepted if u not in set(common)]
    skip = frozenset({"new_pass", "pair"})
    lab: list[tuple[str, bool]] = []
    for u in common:
        it = ad[u]
        j = item_judgment(it, judg, skip_layers=skip, rows=rows)
        if j in ("defect", "ok"):
            lab.append((str(it.get("stratum") or "?"), j == "defect"))
    k_all, n_all = sum(1 for _s, d in lab if d), len(lab)
    unweighted = _rate(k_all, n_all)
    weights = Counter(str(ad[u].get("stratum") or "?") for u in common)
    filled: list[str] = []
    weighted: float | None = None
    if n_all:
        tot = sum(weights.values())
        acc = 0.0
        for h, w in sorted(weights.items()):
            lh = [d for s, d in lab if s == h]
            if lh:
                dh = sum(lh) / len(lh)
            else:
                dh = k_all / n_all
                filled.append(h)
            acc += w / tot * dh
        weighted = _r(acc)
    topup, pick = topup_sample([ad[u] for u in new], judg, rows, seed=seed, topup_max=topup_max)
    bounds = pass_defect_bounds(weighted, len(common), len(new), topup)
    # 개발 묶음 판정 탈락 층 참고
    ref_out = {it["item_id"]: it.get("outcome") for it in ref["items"]}
    dk = dn = 0
    if arm is not ref:
        for it in items:
            if it.get("origin") != "audit" or "judge_fail" not in _rows_layers(it, rows):
                continue
            if ref_out.get(it["item_id"]) == "pass" or it.get("outcome") != "pass":
                continue
            j = item_judgment(it, judg, rows=rows)
            if j in ("defect", "ok"):
                dn += 1
                dk += j == "defect"
    dev = None if arm is ref else {"k": dk, "n": dn, "rate": _rate(dk, dn)}
    # 망침
    pr = (arm["head"].get("probe") or {}) if arm.get("head") else {}
    bk = pr.get("by_kind") or {}
    cbk = pr.get("caught_by_kind") or {}
    probe = (
        None
        if not pr
        else {
            "n": pr.get("n"),
            "caught": pr.get("caught"),
            "by_kind": {
                k: {"n": bk.get(k), "caught": cbk.get(k, 0)} for k in sorted(set(bk) | set(cbk))
            },
        }
    )
    # 비용
    toks = [_tok(it) for it in items]
    judge_base = sum(_tok(it) for it in base_items)
    gen_acc = sum(int(gen_tok.get(u, 0)) for u in accepted)
    lat = [float(it["latency_ms"]) for it in items if it.get("latency_ms") is not None]
    return {
        "n_units": len(units),
        "accept_rate": {
            "n": len(units),
            "accepted": len(accepted),
            "rate": _rate(len(accepted), len(units)),
        },
        "no_rewrite_lost": lost,
        "items_judged": {
            "n": len(base_items),
            "pass": sum(1 for it in base_items if it.get("outcome") == "pass"),
        },
        "capture": {"k": cap_k, "n": cap_n, "rate": _rate(cap_k, cap_n)},
        "normal_pass": {"k": ok_k, "n": ok_n, "rate": _rate(ok_k, ok_n)},
        "label_split_excluded": split,
        "pass_defect": {
            "common": {
                "k": k_all,
                "n": n_all,
                "units": len(common),
                "weighted": weighted,
                "unweighted": unweighted,
                "filled_strata": sorted(filled),
            },
            "new_pass_n": len(new),
            **bounds,
            "topup": topup,
            "topup_pick": pick,
            "dev_estimate": dev,
        },
        "probe": probe,
        "tokens_per_item": None if not toks else round(sum(toks) / len(toks), 1),
        "tokens_per_accepted": None
        if not accepted
        else round((gen_acc + judge_base) / len(accepted), 1),
        "latency_p50": _q(lat, 0.5),
        "latency_p90": _q(lat, 0.9),
        "incomplete": sum(1 for it in items if it.get("outcome") == "incomplete"),
    }


def accept_diff(arm: Mapping[str, Any], ref: Mapping[str, Any]) -> dict[str, Any]:
    """채택률 차 X − 기준 — 단위 짝 부트스트랩(단위 재표집)."""
    a = adopted(unit_items(arm["items"]))
    b = adopted(unit_items(ref["items"]))
    common = sorted(set(a) & set(b))
    d = [int(a[u] is not None) - int(b[u] is not None) for u in common]
    if not d:
        return {
            "arm": arm["name"],
            "metric": "accept_rate",
            "n_pairs": 0,
            "est": None,
            "lo": None,
            "hi": None,
        }
    rnd = random.Random(f"{BOOT_SEED}:judge_compare:{arm['name']}:accept_rate")
    k = len(d)
    means = sorted(sum(d[rnd.randrange(k)] for _ in range(k)) / k for _ in range(BOOT_N))
    return {
        "arm": arm["name"],
        "metric": "accept_rate",
        "n_pairs": k,
        "est": _r(sum(d) / k),
        "lo": _r(means[int(0.025 * BOOT_N)]),
        "hi": _r(means[int(0.975 * BOOT_N) - 1]),
    }


def derived_diffs(
    name: str, m: Mapping[str, Any], ref_m: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """산출 json 의 지표만으로 다시 셀 수 있는 차이 — 결함률 두 끝·점 추정 차, 채택 1건당 토큰 비."""
    pd, rd = m["pass_defect"], ref_m["pass_defect"]
    dref = rd.get("point")

    def sub(x: float | None) -> float | None:
        return None if x is None or dref is None else _r(x - dref)

    ta, tr = m.get("tokens_per_accepted"), ref_m.get("tokens_per_accepted")
    return [
        {
            "arm": name,
            "metric": "pass_defect",
            "est": sub(pd.get("point")),
            "lo": sub(pd.get("optimistic")),
            "hi": sub(pd.get("conservative")),
        },
        {
            "arm": name,
            "metric": "tokens_per_accepted",
            "est": None if not ta or not tr else _r(ta / tr),
            "lo": None,
            "hi": None,
        },
    ]


def decide(
    arm: Mapping[str, Any], diffs: Sequence[Mapping[str, Any]], criteria: Mapping[str, Any]
) -> dict[str, Any]:
    """채택 규칙(D2-0471 ②·D2-0478 ②④·D2-0479 ① — GE57). 산출 json(갈래·차이·기준 사본)만 씀."""
    name, kind = arm["name"], arm["kind"]
    rule = "quality" if kind == "quality" else "cost"
    dd = {d["metric"]: d for d in diffs if d["arm"] == name}
    acc, pdf, tk = (
        dd.get("accept_rate") or {},
        dd.get("pass_defect") or {},
        dd.get("tokens_per_accepted") or {},
    )
    why: list[str] = []
    drop = float(criteria["acceptance_drop_max_pp"]) / 100
    if acc.get("est") is None:
        return {"arm": name, "outcome": "reject", "rule": rule, "why": "채택률 차를 잴 단위가 없음"}
    # ① 채택률 — 점 추정(D2-0478 ④ 와 같은 꼴, D2-0486 ③). 품질 개선 갈래는 거르지 않고 기록만(D2-0479 ①·D2-0483)
    if rule == "quality":
        ok1 = True
        why.append(
            f"① 채택률 차 점 추정 {acc['est']:+.4f}(기록만 — 품질 개선 갈래는 채택률 기준을 적용하지 않음)"
        )
    else:
        ok1 = acc["est"] >= -drop - 1e-12
        why.append(f"① 채택률 차 점 추정 {acc['est']:+.4f} {'≥' if ok1 else '<'} −{drop:.4f}")
    lo, hi, est = pdf.get("lo"), pdf.get("hi"), pdf.get("est")
    if rule == "cost":
        rise = float(criteria["defect_rise_max_pp"]) / 100
        if lo is None or hi is None:
            d2 = "needs"
            why.append("② 결함률 차를 잴 라벨이 없음")
        elif hi <= rise + 1e-12:
            d2 = "pass"
            why.append(f"② 결함률 차 보수 끝 {hi:+.4f} ≤ +{rise:.4f}")
        elif lo > rise + 1e-12:
            d2 = "reject"
            why.append(f"② 결함률 차 낙관 끝 {lo:+.4f} > +{rise:.4f}")
        elif est is not None:
            d2 = "pass" if est <= rise + 1e-12 else "reject"
            why.append(f"② 두 끝 사이 — 추가 라벨 점 추정 차 {est:+.4f}")
        else:
            d2 = "needs"
            why.append(f"② 두 끝 사이({lo:+.4f}~{hi:+.4f}) — 새 통과분 라벨 필요")
        ratio = tk.get("est")
        if criteria.get("require_cost_reduction"):
            ok3 = ratio is not None and ratio < 1
            why.append(f"③ 채택 1건당 토큰 비 {ratio} {'< 1' if ok3 else '≥ 1(또는 잴 수 없음)'}")
        else:
            ok3 = True
    else:
        if lo is None or hi is None:
            d2 = "needs"
            why.append("② 결함률을 잴 라벨이 없음")
        elif hi < -1e-12:
            d2 = "pass"
            why.append(f"② 결함률 차 보수 끝 {hi:+.4f} < 0(개선)")
        elif lo >= -1e-12:
            d2 = "reject"
            why.append(f"② 결함률 차 낙관 끝 {lo:+.4f} ≥ 0(개선 아님)")
        elif est is not None:
            d2 = "pass" if est < -1e-12 else "reject"
            why.append(f"② 두 끝 사이 — 추가 라벨 점 추정 차 {est:+.4f}")
        else:
            d2 = "needs"
            why.append(f"② 두 끝 사이({lo:+.4f}~{hi:+.4f}) — 새 통과분 라벨 필요")
        cap = criteria.get("quality_cost_cap")
        ratio = tk.get("est")
        ok3 = ratio is not None and cap is not None and ratio <= float(cap) + 1e-12
        why.append(f"③ 채택 1건당 토큰 비 {ratio} {'≤' if ok3 else '>'} 상한 {cap}")
    if not ok1 or not ok3 or d2 == "reject":
        out = "reject"
    elif d2 == "needs":
        out = "needs_labels"
    else:
        out = "adopt"
    return {"arm": name, "outcome": out, "rule": rule, "why": " · ".join(why)}


def choose(
    arms: Sequence[Mapping[str, Any]], decision: Sequence[Mapping[str, Any]], ref_name: str
) -> str | None:
    out = {d["arm"]: d["outcome"] for d in decision}
    ad = [a for a in arms if out.get(a["name"]) == "adopt"]
    if not ad:
        return None if "needs_labels" in out.values() else ref_name

    def key(a: Mapping[str, Any]) -> tuple:
        m = a["metrics"]
        pd = m["pass_defect"]
        dval = pd.get("point") if pd.get("point") is not None else pd.get("conservative")
        cap = (m["capture"] or {}).get("rate") or 0.0
        if a["kind"] == "quality":
            return (0, math.inf if dval is None else dval, -cap, a["name"])
        t = m.get("tokens_per_accepted")
        return (1, math.inf if t is None else t, -cap, a["name"])

    return str(sorted(ad, key=key)[0]["name"])


def build_report(
    tool_name: str,
    arms: Sequence[Mapping[str, Any]],
    audits: Sequence[tuple[Mapping[str, Any], list[dict], list[dict]]],
    base_calls: Sequence[Mapping[str, Any]],
    criteria: Mapping[str, Any],
    *,
    seed: int,
    quality_target: Mapping[str, Any] | None,
    inputs: list[dict[str, str]],
) -> dict[str, Any]:
    """arms = [{name, kind, mode, head, items}] — 기준(kind reference)은 정확히 하나(precheck 가 보장)."""
    judg, rows = row_judgments(audits)
    extra = item_refs(rows)
    if extra:
        arms = [{**a, "items": attach_rows(a["items"], extra)} for a in arms]
    gen_tok = gen_tokens_by_unit(base_calls)
    ref = next(a for a in arms if a["kind"] == "reference")
    ordered = [ref, *sorted((a for a in arms if a is not ref), key=lambda a: a["name"])]
    out_arms = [
        {
            "name": a["name"],
            "kind": a["kind"],
            "metrics": arm_metrics(
                a,
                ref,
                judg=judg,
                rows=rows,
                gen_tok=gen_tok,
                seed=seed,
                topup_max=criteria.get("new_pass_topup_max"),
            ),
        }
        for a in ordered
    ]
    ref_m = out_arms[0]["metrics"]
    diffs: list[dict[str, Any]] = []
    for a, oa in zip(ordered[1:], out_arms[1:], strict=True):
        diffs.append(accept_diff(a, ref))
        diffs += derived_diffs(oa["name"], oa["metrics"], ref_m)
    decision = [decide(oa, diffs, criteria) for oa in out_arms[1:]]
    qt = None
    if quality_target:
        lim = (quality_target.get("defect_max_pct") or {}).get(tool_name)
        qt = {
            "defect_max_pct": lim,
            "arms": {
                oa["name"]: {
                    k: oa["metrics"]["pass_defect"].get(k)
                    for k in ("point", "optimistic", "conservative")
                }
                for oa in out_arms
            },
            "note": "참고 — 개발 묶음 추정. 멈출 기준의 판단은 단계 4 새 표본 두 감사자 감사(D2-0468 ②·D2-0471 ⑤)",
        }
    return {
        "tool": tool_name,
        "reference_arm": ref["name"],
        "arms": out_arms,
        "diffs": diffs,
        "decision": decision,
        "chosen": choose(out_arms, decision, ref["name"]),
        "criteria": {**{k: criteria.get(k) for k in CRITERIA_KEYS}, "seed": seed},
        "quality_target_ref": qt,
        "inputs": inputs,
    }


def measures_of(tool_name: str, doc: Mapping[str, Any]) -> dict[str, Any]:
    n = measure_names(tool_name)
    return {
        n[0]: {
            a["name"]: {
                "kind": a["kind"],
                "n_units": a["metrics"]["n_units"],
                "accept_rate": a["metrics"]["accept_rate"]["rate"],
                "pass_defect_point": a["metrics"]["pass_defect"]["point"],
                "tokens_per_accepted": a["metrics"]["tokens_per_accepted"],
            }
            for a in doc["arms"]
        },
        n[1]: {d["arm"]: d["outcome"] for d in doc["decision"]},
    }


# ───────────────────────────── 표 ─────────────────────────────


def _f(v: Any) -> str:
    if v is None:
        return "재지 않음"
    if isinstance(v, float):
        return f"{v:.4f}"
    return str(v)


def render_md(doc: Mapping[str, Any]) -> str:
    L = [
        f"# 판정 방식 비교표 — {doc['tool']}",
        "",
        f"> 기준 갈래 `{doc['reference_arm']}`. 단위 = 기준 장부 단위(처음 통과한 시도 = 채택). 결함률은 **참고 — 개발 묶음 추정**이며 멈출 기준의 판단은 새 표본 감사입니다.",
        "> 판정 토큰 = prompt + completion(추론 몫 포함). 채택 1건당 토큰 = (채택 단위의 기준 장부 생성 토큰 + 그 갈래의 기준 장부 항목 전부 판정 토큰) ÷ 채택 단위 수.",
        "",
        "| 갈래 | 종류 | 단위 | 채택률 | 고쳐 쓰기 없어 잃음 | 판정 항목(통과) | 결함 포착률 | 정상 통과율 | 라벨 갈림 뺌 | 결함률 점 추정 | 낙관 끝 | 보수 끝 | 새 통과분 | 망침 감도 | 판정 1회 토큰 | 채택 1건당 토큰 | 지연 p50/p90(ms) | 판정 미완 |",
        "|" + "---|" * 18,
    ]
    for a in doc["arms"]:
        m = a["metrics"]
        pd = m["pass_defect"]
        pr = m.get("probe") or {}
        L.append(
            "| "
            + " | ".join(
                [
                    a["name"],
                    a["kind"],
                    str(m["n_units"]),
                    _f(m["accept_rate"]["rate"]),
                    str(m["no_rewrite_lost"]),
                    f"{m['items_judged']['n']}({m['items_judged']['pass']})",
                    f"{_f(m['capture']['rate'])} ({m['capture']['k']}/{m['capture']['n']})",
                    f"{_f(m['normal_pass']['rate'])} ({m['normal_pass']['k']}/{m['normal_pass']['n']})",
                    str(m["label_split_excluded"]),
                    _f(pd["point"]),
                    _f(pd["optimistic"]),
                    _f(pd["conservative"]),
                    str(pd["new_pass_n"]),
                    "재지 않음" if not pr else f"{pr.get('caught')}/{pr.get('n')}",
                    _f(m["tokens_per_item"]),
                    _f(m["tokens_per_accepted"]),
                    f"{_f(m['latency_p50'])}/{_f(m['latency_p90'])}",
                    str(m["incomplete"]),
                ]
            )
            + " |"
        )
    L += ["", "## 차이(갈래 − 기준)", ""]
    for d in doc["diffs"]:
        L.append(
            f"- {d['arm']} · {d['metric']}: {_f(d['est'])} ({_f(d['lo'])}~{_f(d['hi'])})"
            + (f", 짝 단위 {d['n_pairs']}" if "n_pairs" in d else "")
        )
    L += ["", "## 채택 판정", ""]
    for d in doc["decision"]:
        L.append(f"- {d['arm']}({d['rule']}): **{d['outcome']}** — {d['why']}")
    L.append(
        f"- 고른 갈래: {doc['chosen'] if doc['chosen'] is not None else '아직 못 정함(라벨 더 필요)'}"
    )
    picks = [
        (a["name"], a["metrics"]["pass_defect"]["topup_pick"])
        for a in doc["arms"]
        if a["metrics"]["pass_defect"].get("topup_pick")
    ]
    if picks:
        L += ["", "## 새 통과분 추가 라벨 대상(두 감사자 — D2-0478 ②)", ""]
        for n, ids in picks:
            L.append(f"- {n}: {len(ids)}개 — " + ", ".join(i[:16] for i in ids))
    if doc.get("quality_target_ref"):
        q = doc["quality_target_ref"]
        L += ["", "## 멈출 기준과 나란히(참고)", "", f"- 상한 {q['defect_max_pct']}% · {q['note']}"]
    L += ["", "## 기준 값(config 사본)", "", f"- {doc['criteria']}"]
    return "\n".join(L) + "\n"


def render_tsv(doc: Mapping[str, Any]) -> str:
    cols = [
        "arm",
        "kind",
        "n_units",
        "accept_rate",
        "no_rewrite_lost",
        "capture",
        "normal_pass",
        "pass_defect_point",
        "pass_defect_optimistic",
        "pass_defect_conservative",
        "new_pass_n",
        "tokens_per_item",
        "tokens_per_accepted",
        "outcome",
    ]
    out = {d["arm"]: d["outcome"] for d in doc["decision"]}
    lines = ["\t".join(cols)]
    for a in doc["arms"]:
        m = a["metrics"]
        pd = m["pass_defect"]
        vals = [
            a["name"],
            a["kind"],
            m["n_units"],
            m["accept_rate"]["rate"],
            m["no_rewrite_lost"],
            m["capture"]["rate"],
            m["normal_pass"]["rate"],
            pd["point"],
            pd["optimistic"],
            pd["conservative"],
            pd["new_pass_n"],
            m["tokens_per_item"],
            m["tokens_per_accepted"],
            out.get(a["name"], "reference"),
        ]
        lines.append("\t".join("" if v is None else str(v) for v in vals))
    return "\n".join(lines) + "\n"


# ───────────────────────────── 산출만으로 다시 셈(recompute) ─────────────────────────────


def fields_problems(doc: Any) -> list[str]:
    if not isinstance(doc, dict) or not set(doc) >= TOP_KEYS:
        return [f"judge_compare.json 머리 키가 어긋남(빠짐 {sorted(TOP_KEYS - set(doc or {}))})"]
    p: list[str] = []
    refs = [a for a in doc["arms"] if a.get("kind") == "reference"]
    if len(refs) != 1:
        p.append(f"kind = reference 갈래가 {len(refs)}개(정확히 하나여야 함)")
    names = [a.get("name") for a in doc["arms"]]
    for a in doc["arms"]:
        if not set(a) >= ARM_KEYS or a.get("kind") not in ("reference", "cost", "quality"):
            p.append(f"갈래 {a.get('name')} 의 키·종류가 어긋남")
        elif not set(a["metrics"]) >= METRIC_KEYS:
            p.append(
                f"갈래 {a['name']} 의 지표 키가 빠짐 {sorted(METRIC_KEYS - set(a['metrics']))}"
            )
    for d in doc["decision"]:
        if d.get("arm") not in names or d.get("outcome") not in ("adopt", "reject", "needs_labels"):
            p.append(f"판정 {d} 의 갈래·결과가 어긋남")
    return p


def recompute_problems(doc: Mapping[str, Any]) -> list[str]:
    """산출 json 만으로 다시 셈(GE92 — 범위): 비율(채택률·포착률·정상 통과율) = 셈 ÷ 분모, 결함률 두 끝·점 추정 = 공통 몫·공통·새 통과분 수·추가 라벨에서,
    파생 차이(결함률 차·토큰 비)·채택 판정·고른 갈래·기준 값 사본. **범위 밖**(입력을 다시 읽어야 함): 셈 자체(단위·항목·라벨 수)·층 가중 공통 몫·채택률 차의 부트스트랩 구간 —
    이것들은 judge_rerun·gen_audit·기준 장부에서 지어지고 precheck 의 입력 경계 재검사가 받친다."""
    p: list[str] = []
    arms = doc["arms"]
    for a in arms:
        m = a["metrics"]
        for key, kk, nn in (
            ("accept_rate", "accepted", "n"),
            ("capture", "k", "n"),
            ("normal_pass", "k", "n"),
        ):
            x = m[key]
            if x.get("rate") != _rate(int(x[kk]), int(x[nn])):
                p.append(f"{a['name']} {key}.rate {x.get('rate')} ≠ {x[kk]}/{x[nn]}")
        pd = m["pass_defect"]
        want = pass_defect_bounds(
            pd["common"].get("weighted"),
            int(pd["common"]["units"]),
            int(pd["new_pass_n"]),
            pd.get("topup"),
        )
        for k, v in want.items():
            if pd.get(k) != v:
                p.append(f"{a['name']} pass_defect.{k} {pd.get(k)} ≠ 다시 셈 {v}")
        if int(pd["common"]["units"]) + int(pd["new_pass_n"]) != int(m["accept_rate"]["accepted"]):
            p.append(f"{a['name']} 공통 + 새 통과분 ≠ 채택 단위 수")
    ref = next((a for a in arms if a["kind"] == "reference"), None)
    if ref is None:
        return [*p, "기준 갈래가 없음"]
    dd = [d for d in doc["diffs"] if d["metric"] != "accept_rate"]
    want_d = [
        x
        for a in arms
        if a is not ref
        for x in derived_diffs(a["name"], a["metrics"], ref["metrics"])
    ]
    key = lambda d: (d["arm"], d["metric"])  # noqa: E731
    if sorted(dd, key=key) != sorted(want_d, key=key):
        p.append("파생 차이(결함률 차·토큰 비)가 다시 셈과 다름")
    crit = doc["criteria"]
    want_dec = [decide(a, doc["diffs"], crit) for a in arms if a is not ref]
    if sorted(doc["decision"], key=lambda d: d["arm"]) != sorted(want_dec, key=lambda d: d["arm"]):
        p.append("채택 판정이 다시 셈과 다름")
    if doc["chosen"] != choose(arms, doc["decision"], ref["name"]):
        p.append(
            f"고른 갈래 {doc['chosen']} 가 다시 셈 {choose(arms, doc['decision'], ref['name'])} 와 다름"
        )
    return p


# ───────────────────────────── 입력 읽기 ─────────────────────────────


def _read_audit(d: Path) -> tuple[dict[str, Any], list[dict], list[dict]]:
    from . import audit as AU  # noqa: PLC0415

    fn = getattr(AU, "read_dev_audit", None)
    if fn is not None:
        return fn(d)  # type: ignore[no-any-return]
    return (
        F.read_json(d / "audit.json"),
        list(F.iter_shards(d / "rows")),
        list(F.iter_shards(d / "labels")),
    )


def _inputs(p: Any, out: Path) -> tuple[list[Any], list[Any], Any]:
    assert p.judge_arms and p.audits is not None and p.base
    arms = [
        F.load_input(
            out,
            f"judge_arms[{i}]",
            r.model_dump(),
            expect_type="judge_rerun",
            consumer_is_sample=True,
        )
        for i, r in enumerate(p.judge_arms)
    ]
    auds = [
        F.load_input(
            out, f"audits[{i}]", r.model_dump(), expect_type="gen_audit", consumer_is_sample=True
        )
        for i, r in enumerate(p.audits)
    ]
    base = F.load_input(
        out, "base", p.base.model_dump(), expect_type="generation_units", consumer_is_sample=True
    )
    return arms, auds, base


def _arm_of(inp: Any) -> dict[str, Any]:
    from . import rejudge as RJ  # noqa: PLC0415

    head, items, _calls = RJ.read_rerun(inp.dir)
    arm = head.get("arm") or {}
    return {
        "name": str(arm.get("name") or arm.get("mode")),
        "kind": arm.get("kind"),
        "mode": arm.get("mode"),
        "head": head,
        "items": items,
        "content_id": inp.content_id,
    }


def _base_seed(base: Any) -> int:
    try:
        return int(
            M.read_resolved_config(base.dir / M.RESOLVED_CONFIG_NAME)["body"]["params"].get("seed")
            or 0
        )
    except Exception:  # noqa: BLE001 — 시드가 없는 기준 장부는 0
        return 0


def _setup_of(head: Mapping[str, Any]) -> dict[str, Any]:
    pk = head.get("pack") or {}
    return {
        "checker_version": head.get("checker_version"),
        "request_digest": pk.get("request_digest"),
        "check_digest": pk.get("check_digest"),
    }


def setup_findings(arms: Sequence[Mapping[str, Any]], base_cid: str) -> list[Any]:
    """same_items·same_base·same_setup·no_rewrite·no_limit·has_reference — 갈래 장부 머리·항목·호출만 봄."""
    from . import rejudge as RJ  # noqa: PLC0415

    f: list[Any] = []

    def bad(item: str, msg: str) -> None:
        f.append(F.Finding(item, ERR, msg))

    refs = [a for a in arms if a["kind"] == "reference"]
    if len(refs) != 1:
        bad(
            "judge_compare.has_reference",
            f"기준 갈래(kind = reference)가 {len(refs)}개입니다 — 정확히 하나(current)여야 합니다",
        )
    names = Counter(a["name"] for a in arms)
    if any(n > 1 for n in names.values()):
        bad(
            "judge_compare.has_reference",
            f"갈래 이름이 겹칩니다 {sorted(k for k, n in names.items() if n > 1)}",
        )
    a0 = arms[0]
    for a in arms:
        h = a["head"]
        if h.get("limit") is not None:
            bad(
                "judge_compare.no_limit",
                f"갈래 {a['name']} 가 limit {h.get('limit')} 이 걸린 파일럿 산출입니다 — limit 없이 rejudge 를 다시 돌린 뒤",
            )
        if (h.get("base") or {}).get("content_id") != base_cid:
            bad(
                "judge_compare.same_base",
                f"갈래 {a['name']} 의 기준 장부 {(h.get('base') or {}).get('content_id')} 가 base 입력 {base_cid} 와 다릅니다",
            )
        if h.get("items_digest") != a0["head"].get("items_digest"):
            bad(
                "judge_compare.same_items",
                f"갈래 {a0['name']}·{a['name']} 의 판정 대상 글(items_digest)이 다릅니다",
            )
        s0, s1 = _setup_of(a0["head"]), _setup_of(h)
        diff = [k for k in s0 if s0[k] != s1[k]]
        if diff:
            bad(
                "judge_compare.same_setup",
                f"갈래 {a0['name']}·{a['name']} 의 {', '.join(diff)} 가 다릅니다(검사기 판·묶음 지문의 판정 밖 부분)",
            )
        ids = [it["item_id"] for it in a["items"]]
        _h, _i, calls = (
            RJ.read_rerun(Path(a["dir"])) if a.get("dir") else ({}, [], a.get("calls") or [])
        )
        gen = sum(1 for c in calls if str(c.get("cell") or "").split(".")[0] == "gen")
        if len(ids) != len(set(ids)) or gen:
            bad(
                "judge_compare.no_rewrite",
                f"갈래 {a['name']} 에 고쳐 쓰기·후보 고르기 흔적이 있습니다(같은 항목 판정 {len(ids) - len(set(ids))}번 더 · 생성 칸 호출 {gen}) — 고정 글을 한 번씩 판정해야 합니다",
            )
    return f


def judge_compare_precheck(tool: GenTool, p: Any, out: Path, f: list[Any]) -> list[Any]:
    """judge_compare 시작 전 전수 조사 — 입력 읽기·폐기·입력 경계 재검사(GE86)·같은 조건 여섯·채택 기준 값(params.decided)."""
    from . import audit as AU  # noqa: PLC0415
    from . import rejudge as RJ  # noqa: PLC0415

    try:
        ins, auds, base = _inputs(p, out)
    except F.Fail as e:
        return f + e.findings
    for why in F.revoked_problems(out, [i.content_id for i in (*ins, *auds, base)]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for i in ins:
        for why in RJ.rerun_boundary_problems(i.dir):
            f.append(F.Finding("inputs.boundary_recheck", "input_invalid", f"{i.ref}: {why}"))
    for i in auds:
        for why in AU.dev_audit_boundary_problems(i.dir):
            f.append(F.Finding("inputs.boundary_recheck", "input_invalid", f"{i.ref}: {why}"))
    if any(x.item == "inputs.boundary_recheck" for x in f):
        return f
    arms = []
    for i in ins:
        a = _arm_of(i)
        a["dir"] = str(i.dir)
        arms.append(a)
    f += setup_findings(arms, base.content_id)
    need = [
        "acceptance_drop_max_pp",
        "defect_rise_max_pp",
        "require_cost_reduction",
        "defect_decide_on",
        "new_pass_topup_max",
    ]
    if any(a["kind"] == "quality" for a in arms):
        need.append("quality_cost_cap")
    miss = [k for k in need if getattr(p, k, None) is None]
    if miss:
        f.append(
            F.Finding(
                "params.decided",
                "params_undecided",
                f"채택 기준 값이 비어 있습니다({', '.join(miss)}) — config synth.generation.judge_compare 에 값을 적은 뒤 같은 명령",
            )
        )
    return f


# ───────────────────────────── 명령 · postcheck ─────────────────────────────


def _criteria(p: Any) -> dict[str, Any]:
    return {k: getattr(p, k, None) for k in CRITERIA_KEYS}


def run_judge_compare(
    tool: GenTool,
    *,
    raw: dict[str, Any],
    out: Path,
    bundle: dict[str, Any],
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    del t0
    p = tool.params_cls.model_validate(raw)
    ins, auds, base = _inputs(p, out)
    body = F.resolved_body(
        role="judge_report",
        command="judge_compare",
        params=tool.params_for(p, "judge_compare", "builtin"),
        cache_ignore=tool.cache_ignore,
    )
    parents = (
        [{"role": "judge_arms", "content_id": i.content_id} for i in ins]
        + [{"role": "audits", "content_id": i.content_id} for i in auds]
        + [{"role": "base", "content_id": base.content_id}]
    )
    key = F.derivation_key(body, parents)
    name = str((bundle.get("outputs") or {}).get("judge_report") or f"{tool.name}-judge-compare")
    hit = F.cached(out, key, name)
    if hit is not None:
        return {"judge_report": hit.relative_to(out).as_posix(), "cached": {"judge_report": True}}
    arms = [_arm_of(i) for i in ins]
    audits = [_read_audit(i.dir) for i in auds]
    base_calls = list(F.iter_shards(base.dir / "calls"))
    qt = p.quality_target.model_dump() if getattr(p, "quality_target", None) is not None else None
    doc = build_report(
        tool.name,
        arms,
        audits,
        base_calls,
        _criteria(p),
        seed=_base_seed(base),
        quality_target=qt,
        inputs=[{"role": x["role"], "content_id": x["content_id"]} for x in parents],
    )
    m = measures_of(tool.name, doc)

    def write(d: Path) -> None:
        F.write_json(d / "judge_compare.json", doc)
        (d / "judge_compare.md").write_text(render_md(doc), encoding="utf-8")
        (d / "judge_compare.tsv").write_text(render_tsv(doc), encoding="utf-8")

    oc = F.Outcome(
        "judge_report",
        OUT_TYPE,
        name,
        body,
        parents,
        F.rights_min([]),
        write,
        lambda d: post_judge_report(tool, d, out, p),
        key=key,
    )
    final = F.commit(
        out,
        oc,
        measures=m,
        meaning=tool.meaning,
        argv=argv,
        bundle=bundle,
        command="judge_compare",
        ignored={k: raw[k] for k in tool.cache_ignore if k in raw},
    )
    return {"judge_report": final.relative_to(out).as_posix(), "cached": {"judge_report": False}}


def post_judge_report(tool: GenTool, d: Path, out: Path, p: Any) -> list[Any]:
    """`judge_compare.fields`·`judge_compare.recompute`(산출만으로 — 범위는 `recompute_problems`) + measure 대조 + `artifact.*`."""
    del out
    f: list[Any] = []
    for fn in FILES:
        if not (d / fn).is_file():
            f.append(F.Finding("judge_compare.fields", "postcheck_failed", f"{fn} 가 없습니다"))
    if f:
        return f
    doc = F.read_json(d / "judge_compare.json")
    fp = fields_problems(doc)
    if fp:
        return [F.Finding("judge_compare.fields", "postcheck_failed", x) for x in fp]
    rp = recompute_problems(doc)
    crit = _criteria(p)
    if {k: doc["criteria"].get(k) for k in CRITERIA_KEYS} != crit:
        rp.append("criteria 사본이 파라미터와 다릅니다")
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    want = measures_of(tool.name, doc)
    for k, v in want.items():
        if ms.get(k) != v:
            rp.append(f"measure {k} 가 표와 다릅니다")
    f += [F.Finding("judge_compare.recompute", "postcheck_failed", x) for x in rp]
    return f + F.common_postcheck(d, measure_names(tool.name))


__all__ = [
    "build_report",
    "decide",
    "judge_compare_precheck",
    "post_judge_report",
    "recompute_problems",
    "run_judge_compare",
]
