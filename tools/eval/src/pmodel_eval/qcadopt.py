# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 두 글자 별칭(FQ·ST)
"""채택 규칙 `fq-1`(docs/tools/eval.md §24.4.5) — 두 판정 → 글 없는 제외 목록. 순수 함수(입출력 없음).

① 행 통과 ⇔ 두 판정자 모두 pass(엇갈리면 split, 세 번째 판정자 없음) ② 기한 계산 — 규칙 행 실패 = 그 규칙 문항 전부 제외,
표본 하나라도 제외 = 나머지도 제외(rule_sample_failed) ③ 외부 벤치 단위 — Wilson 95% 상한(결함, n) ≤ 기준이면 포함
④ 정책 — checked_only(기출·묶음·전수 벤치) · drop_failed(표본 벤치). 다시 셈(eval.qc_recheck)은 qcrecheck.py 가 따로 구현.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from . import finalqc as FQ
from . import stats as ST

BLIND_KEYS = ("match", "partial", "mismatch", "abstain")


def decide(la: Mapping[str, Any], lb: Mapping[str, Any], r: FQ.Rule) -> tuple[bool, list[str]]:
    va, vb = la["verdict"], lb["verdict"]
    if va == "pass" and vb == "pass":
        return True, []
    why = (set(la.get("codes") or []) | set(lb.get("codes") or [])) - set(r.codes("pass"))
    if va != vb:
        why.add("split")
    return False, sorted(why)


def policy_of(header: Mapping[str, Any], r: FQ.Rule) -> str:
    scope = str(header["scope"])
    pol = r.doc["policy"]
    if scope == "polqa":
        return str(pol["polqa"])
    if scope.startswith("held:"):
        return str(pol["held"])
    modes = {str(d["mode"]) for d in header["units"].values()}
    return str(pol["bench_sample"] if modes == {"sample"} else pol["bench_full"])


def _line(
    item: str, source: str, unit: str, ok: bool, why: Sequence[str], judges: Mapping[str, Any]
) -> dict[str, Any]:
    return {
        "item_id": item,
        "source": source,
        "unit": unit,
        "status": "passed" if ok else "excluded",
        "reasons": sorted(set(why)),
        "judges": dict(judges),
    }


def kappa(pairs: Sequence[tuple[bool, bool]]) -> tuple[float | None, float | None]:
    """(일치율, Cohen κ) — 통과/제외 두 범주. 재료가 없으면 (None, None), 기대 일치 1 이면 κ = None."""
    n = len(pairs)
    if n == 0:
        return None, None
    po = sum(1 for a, b in pairs if a == b) / n
    pa = sum(1 for a, _ in pairs if a) / n
    pb = sum(1 for _, b in pairs if b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return po, (None if pe >= 1 else (po - pe) / (1 - pe))


def apply(
    header: Mapping[str, Any],
    rows: Sequence[Mapping[str, Any]],
    by_judge: Mapping[str, Mapping[str, Mapping[str, Any]]],
    *,
    held_rule_items: Mapping[str, Sequence[str]] | None,
    bench: Mapping[str, Any] | None,
    review_doc: Mapping[str, Any],
    sheet_content_id: str,
    access: Mapping[str, int],
    r: FQ.Rule,
    limit: int | None,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    """(qc.json, 줄들, measure eval.qcapply)."""
    a, b = r.judges
    used = list(rows[:limit]) if limit is not None else list(rows)
    out: dict[str, dict[str, Any]] = {}
    row_res: dict[str, tuple[bool, list[str]]] = {}
    for row in used:
        rid = str(row["row_id"])
        la, lb = by_judge[a][rid], by_judge[b][rid]
        ok, why = decide(la, lb, r)
        row_res[rid] = (ok, why)
        if row["family"] == "rule":
            continue
        out[str(row["item_id"])] = _line(
            str(row["item_id"]),
            str(row["source"]),
            str(row["unit"]),
            ok,
            why,
            {a: la["verdict"], b: lb["verdict"]},
        )
    rules_doc: dict[str, list[str]] | None = None
    scope = str(header["scope"])
    if scope == "held:deadline":
        assert held_rule_items is not None
        rule_rows = {str(x["item_id"])[len("calc:") :]: x for x in used if x["family"] == "rule"}
        adopted, dropped = [], []
        for rule_id, items in sorted(held_rule_items.items()):
            rrow = rule_rows.get(rule_id)
            if rrow is None:  # 표본 실행에서 규칙 행이 잘린 경우 — 그 규칙은 셈하지 않음
                continue
            r_ok, r_why = row_res[str(rrow["row_id"])]
            sample_fail = any(out[i]["status"] == "excluded" for i in items if i in out)
            (adopted if r_ok and not sample_fail else dropped).append(rule_id)
            for i in items:
                if i in out:
                    ln = out[i]
                    if not r_ok:
                        out[i] = {
                            **ln,
                            "status": "excluded",
                            "reasons": sorted(set(ln["reasons"]) | set(r_why)),
                        }
                    elif sample_fail and ln["status"] == "passed":
                        out[i] = {**ln, "status": "excluded", "reasons": ["rule_sample_failed"]}
                elif limit is None:
                    ok = r_ok and not sample_fail
                    why = [] if ok else (r_why if not r_ok else ["rule_sample_failed"])
                    out[i] = _line(
                        i, str(rrow["source"]), "deadline_calc", ok, why, {a: None, b: None}
                    )
        rules_doc = {"adopted": adopted, "excluded": dropped}
    for x in header.get("pre_excluded_items") or []:
        out[str(x["item_id"])] = _line(
            str(x["item_id"]),
            str(x["source"]),
            str(x["unit"]),
            False,
            [str(x["code"])],
            {a: None, b: None},
        )
    lines = [out[k] for k in sorted(out)]
    pol = policy_of(header, r)
    sources: dict[str, dict[str, Any]] = {}
    for ln in lines:
        s = sources.setdefault(
            ln["source"], {"policy": pol, "checked": 0, "passed": 0, "excluded": 0}
        )
        s["checked"] += 1
        s["passed" if ln["status"] == "passed" else "excluded"] += 1
    by_unit_m: dict[str, dict[str, Any]] = {}
    units_doc: dict[str, dict[str, Any]] = {}
    is_bench = scope.startswith("bench:")
    for unit in sorted(header["units"]):
        urows = [x for x in used if x["unit"] == unit]
        n_rows = len(urows)
        both_abs = sum(
            1
            for x in urows
            if by_judge[a][x["row_id"]].get("blind") == "abstain"
            and by_judge[b][x["row_id"]].get("blind") == "abstain"
        )
        passed = sum(1 for x in urows if row_res[x["row_id"]][0])
        split = sum(1 for x in urows if "split" in row_res[x["row_id"]][1])
        m: dict[str, Any] = {
            "n": n_rows - both_abs,
            "passed": passed,
            "defects": None,
            "split": split,
            "abstain_both": both_abs,
            "wilson_upper": None,
            "threshold": None,
            "meets": None,
            "stage": None,
        }
        if is_bench and bench is not None:
            pool = [
                x
                for x in urows
                if not (
                    by_judge[a][x["row_id"]].get("blind") == "abstain"
                    and by_judge[b][x["row_id"]].get("blind") == "abstain"
                )
            ]
            if bench["defect_rule"] == "agreed":
                defects = sum(
                    1
                    for x in pool
                    if by_judge[a][x["row_id"]]["verdict"] == "fail"
                    and by_judge[b][x["row_id"]]["verdict"] == "fail"
                )
            else:
                defects = sum(1 for x in pool if not row_res[x["row_id"]][0])
            n = len(pool)
            upper = ST.wilson(defects, n)[2] if n > 0 else None
            thr = float(bench["defect_upper_max"])
            stages = list(bench["stages"])
            stage = stages.index(n_rows) + 1 if n_rows in stages else None
            meets = upper is not None and upper <= thr
            m.update(
                {
                    "defects": defects,
                    "wilson_upper": upper,
                    "threshold": thr,
                    "meets": meets,
                    "stage": stage,
                }
            )
            units_doc[unit] = {
                "n": n,
                "defects": defects,
                "wilson_upper": upper,
                "threshold": thr,
                "meets": meets,
                "stage": stage,
            }
        by_unit_m[unit] = m
    reasons = Counter(c for ln in lines for c in ln["reasons"])
    checked = [ln["item_id"] for ln in lines]
    passed_ids = [ln["item_id"] for ln in lines if ln["status"] == "passed"]
    qc = {
        "scope": scope,
        "rule": r.name,
        "rule_sha256": r.sha256,
        "sheet_content_id": sheet_content_id,
        "review": dict(review_doc),
        "sources": dict(sorted(sources.items())),
        "units": units_doc,
        "checked_ids_sha256": FQ.sha_ids(checked),
        "passed_ids_sha256": FQ.sha_ids(passed_ids),
        "counts": {"by_reason": dict(sorted(reasons.items()))},
    }
    judges_m: dict[str, Any] = {}
    for j in (a, b):
        ls = [by_judge[j][x["row_id"]] for x in used]
        bl = Counter(str(x.get("blind")) for x in ls)
        judges_m[j] = {
            "model": next((str(x["model"]) for x in ls), None),
            "sessions": len({str(x["session"]) for x in ls}),
            "pass_rate": (sum(1 for x in ls if x["verdict"] == "pass") / len(ls)) if ls else None,
            "blind": {k: bl.get(k, 0) for k in BLIND_KEYS},
            "self_error": sum(1 for x in ls if "self_error" in (x.get("codes") or [])),
        }
    rate, kap = kappa(
        [
            (
                by_judge[a][x["row_id"]]["verdict"] == "pass",
                by_judge[b][x["row_id"]]["verdict"] == "pass",
            )
            for x in used
        ]
    )
    miss = sum(
        1
        for x in used
        if all(
            by_judge[j][x["row_id"]].get("blind") in ("mismatch", "partial")
            and by_judge[j][x["row_id"]].get("gold_ok") is True
            for j in (a, b)
        )
    )
    meas = {
        "scope": scope,
        "rows": len(used),
        "passed": len(passed_ids),
        "excluded": len(lines) - len(passed_ids),
        "by_reason": dict(sorted(reasons.items())),
        "by_unit": by_unit_m,
        "agreement": {"verdict_rate": rate, "kappa": kap},
        "judges": judges_m,
        "both_blind_miss": miss,
        "rules": rules_doc,
        "access": dict(access),
        "passed_ids_sha256": qc["passed_ids_sha256"],
        "sample": {"limit": limit, "rows_full": len(rows)} if limit is not None else None,
    }
    return qc, lines, meas
