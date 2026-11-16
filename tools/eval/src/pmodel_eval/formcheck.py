# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(FR·FM·ST)
"""표지 정밀도·놓침 셈 `form_check`(docs/tools/eval.md §18.4~§18.5, 1판 판정 규칙 D2-0504 ④) — 순수 계산.

사람이 채운 양식(`form/judgments.tsv`)과 시트 열쇠(`key/`)로:
- 정밀도 = 표시가 사례(`case`, 규칙 판)인 행 가운데 사람이 `사례` 라 한 몫 — 분모 = 행 수 − 모름.
- 놓침 = 표시가 그 밖(`other`)인 행 가운데 사람이 `사례` 라 한 몫(사례인데 놓침) — 분모 = 행 수 − 모름.
- 구간 = Wilson(`stats.wilson` — verdict 사본). 분모가 0 이면 추정·구간은 null(0 이 아님).
- 과제표 확인(`task_map`)·유형 맞음(`type_agree`)은 행 수만 셈.
- `meets` = config 기준 셋(원천마다 정밀도·놓침, 세 원천 묶음의 정밀도 Wilson 하한). **1판(기출만)은 원천별 기준만**, 묶음 기준은 세 원천 묶음
  (기출·KBL·KCL)이 시트에 다 있을 때만 봄(D2-0504 ④). 기준이 정해지지 않았거나 재료가 비면 null — 거짓·참으로 적지 않음.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from . import formrules as FR
from . import stats as ST
from .forms import CASE_VALUES, JUDGMENT_COLUMNS, NULL_KEY, TYPE_VALUES

POOLED = "_pooled"
#: 「세 원천 묶음」 — 묶음 기준(Wilson 하한)을 보는 조건(eval.md §18.12). 기출은 두 반입(2022~2025·2026)이 한 묶음.
GROUPS = {
    "polqa": ("polqa_v1", "polqa_v1_heldout"),
    "kbl": ("bench_kbl",),
    "kcl": ("bench_kcl",),
}
CRITERIA_KEYS = ("pooled_precision_wilson_lo_min", "precision_min", "miss_max")
CHECK_KEYS = (
    "forms_content_id",
    "sheet_content_id",
    "judgments_sha256",
    "reviewers",
    "judgments",
    "precision",
    "miss",
    "task_map",
    "type_agree",
    "criteria",
    "criteria_check",
    "first_round",
    "pooled_applied",
    "meets",
    "meets_reason",
)


def parse_judgments(text: str) -> tuple[list[dict[str, str]], list[str]]:
    """양식 글 → (행들, 구조 문제). 행 = {row_id, case_judgment, type_agree, reviewer, note}(비면 빈 문자열)."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return [], ["양식이 비어 있음"]
    head = tuple(c.strip() for c in lines[0].split("\t"))
    if head != JUDGMENT_COLUMNS:
        return [], [f"양식 머리가 {list(JUDGMENT_COLUMNS)} 가 아님: {list(head)}"]
    rows: list[dict[str, str]] = []
    probs: list[str] = []
    for n, ln in enumerate(lines[1:], 2):
        if not ln.strip():
            continue
        cells = ln.split("\t")
        if len(cells) > len(JUDGMENT_COLUMNS):  # 메모에 탭이 든 경우 — 나머지를 메모로 묶음
            cells = [
                *cells[: len(JUDGMENT_COLUMNS) - 1],
                "\t".join(cells[len(JUDGMENT_COLUMNS) - 1 :]),
            ]
        cells += [""] * (len(JUDGMENT_COLUMNS) - len(cells))
        rows.append(dict(zip(JUDGMENT_COLUMNS, (c.strip() for c in cells), strict=True)))
        if not rows[-1]["row_id"]:
            probs.append(f"{n} 번째 줄에 row_id 가 없음")
    return rows, probs


def needs_type(source: str, rules: FR.Rules) -> bool:
    return rules.has_src_type(source)


def judgment_problems(
    rows: Sequence[Mapping[str, str]], keys: Sequence[Mapping[str, Any]], rules: FR.Rules
) -> tuple[str | None, str | None]:
    """(judgments_mismatch 글, judgments_unfilled 글) — 없으면 None. 행 집합·값·빈 칸을 모두 본다."""
    ids = [r["row_id"] for r in rows]
    want = {k["row_id"] for k in keys}
    got = set(ids)
    mism: list[str] = []
    if len(ids) != len(got):
        mism.append(f"row_id 가 겹침 {len(ids) - len(got)}건")
    if want - got:
        mism.append(
            f"시트에는 있고 양식에는 없는 행 {len(want - got)}개(예: {sorted(want - got)[0]})"
        )
    if got - want:
        mism.append(f"양식에만 있는 행 {len(got - want)}개(예: {sorted(got - want)[0]})")
    key_by = {k["row_id"]: k for k in keys}
    unfilled = 0
    for r in rows:
        k = key_by.get(r["row_id"])
        if k is None:
            continue
        cj, ta = r["case_judgment"], r["type_agree"]
        if cj and cj not in CASE_VALUES:
            mism.append(
                f"{r['row_id']} 의 case_judgment 가 허용 값({'·'.join(CASE_VALUES)})이 아님: {cj!r}"
            )
        if ta and needs_type(k["source"], rules) and ta not in TYPE_VALUES:
            mism.append(
                f"{r['row_id']} 의 type_agree 가 허용 값({'·'.join(TYPE_VALUES)})이 아님: {ta!r}"
            )
        if not cj or (needs_type(k["source"], rules) and not ta):
            unfilled += 1
    m = "; ".join(mism[:5]) if mism else None
    u = (
        f"빈 판정 칸이 있는 행 {unfilled}개(case_judgment 또는 기출 행의 type_agree)"
        if unfilled
        else None
    )
    return m, u


def _ratio(k: int, n: int) -> tuple[float | None, list[float] | None]:
    if n <= 0:
        return None, None
    p, lo, hi = ST.wilson(k, n)
    return p, [lo, hi]


def tally(
    keys: Sequence[Mapping[str, Any]],
    judgments: Sequence[Mapping[str, Any]],
    rules: FR.Rules,
    *,
    criteria: Mapping[str, Any] | None,
    polqa_first: bool,
) -> dict[str, Any]:
    """열쇠 × 판정 → precision·miss·task_map·type_agree·criteria_check·meets(재계산 가능한 순수 함수)."""
    by = {j["row_id"]: j for j in judgments}
    prec: dict[str, dict[str, int]] = {}
    miss: dict[str, dict[str, int]] = {}
    tasks: dict[str, dict[str, int]] = {}
    types: dict[str, dict[str, int]] = {}
    for k in keys:
        j = by[k["row_id"]]
        cj = j["case_judgment"]
        src = k["source"]
        if k["basis"] == "rule" and k["case_form"] == "case":
            d = prec.setdefault(src, {"n": 0, "yes": 0, "no": 0, "unsure": 0})
            d["n"] += 1
            d["yes" if cj == "사례" else "no" if cj == "아님" else "unsure"] += 1
        elif k["basis"] == "rule" and k["case_form"] == "other":
            d = miss.setdefault(src, {"n": 0, "found": 0, "unsure": 0})
            d["n"] += 1
            if cj == "사례":
                d["found"] += 1
            elif cj == "모름":
                d["unsure"] += 1
        elif k["basis"] == "task":
            d = tasks.setdefault(str(k["subset"]), {"n": 0, "yes": 0, "no": 0, "unsure": 0})
            d["n"] += 1
            d["yes" if cj == "사례" else "no" if cj == "아님" else "unsure"] += 1
        if needs_type(src, rules):
            ta = j.get("type_agree")
            t = types.setdefault(
                k["src_type"] if k["src_type"] is not None else NULL_KEY,
                {"n": 0, "agree": 0, "disagree": 0, "unsure": 0},
            )
            t["n"] += 1
            t["agree" if ta == "맞음" else "disagree" if ta == "아님" else "unsure"] += 1
    precision: dict[str, Any] = {}
    for src, d in sorted(prec.items()):
        est, wl = _ratio(d["yes"], d["n"] - d["unsure"])
        precision[src] = {**d, "est": est, "wilson": wl}
    pool = {f: sum(d[f] for d in prec.values()) for f in ("n", "yes", "no", "unsure")}
    if prec:
        est, wl = _ratio(pool["yes"], pool["n"] - pool["unsure"])
        precision[POOLED] = {**pool, "est": est, "wilson": wl}
    misses: dict[str, Any] = {}
    for src, d in sorted(miss.items()):
        est, wl = _ratio(d["found"], d["n"] - d["unsure"])
        misses[src] = {**d, "est": est, "wilson": wl}
    crit, checks_, applied, reason, meets = _criteria(
        precision, misses, criteria=criteria, polqa_first=polqa_first
    )
    return {
        "precision": precision,
        "miss": misses,
        "task_map": dict(sorted(tasks.items())),
        "type_agree": dict(sorted(types.items())),
        "criteria": crit,
        "criteria_check": checks_,
        "pooled_applied": applied,
        "meets": meets,
        "meets_reason": reason,
    }


def _groups_present(precision: Mapping[str, Any]) -> bool:
    srcs = {s for s in precision if s != POOLED}
    return all(any(s in srcs for s in members) for members in GROUPS.values())


def _criteria(
    precision: Mapping[str, Any],
    miss: Mapping[str, Any],
    *,
    criteria: Mapping[str, Any] | None,
    polqa_first: bool,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]], bool, str, bool | None]:
    if criteria is None:
        return None, [], False, "통과 기준이 정해지지 않음(config eval.item_forms.criteria)", None
    crit = {k: criteria.get(k) for k in CRITERIA_KEYS}
    if any(v is None for v in crit.values()):
        miss_k = [k for k, v in crit.items() if v is None]
        return crit, [], False, f"통과 기준 값이 비어 있음 {miss_k}", None
    applied = _groups_present(precision)
    checks_: list[dict[str, Any]] = []
    for src, d in sorted(precision.items()):
        if src == POOLED:
            continue
        v = d["est"]
        checks_.append(
            {
                "name": "precision_min",
                "scope": src,
                "value": v,
                "threshold": crit["precision_min"],
                "ok": None if v is None else v >= crit["precision_min"],
            }
        )
    for src, d in sorted(miss.items()):
        v = d["est"]
        checks_.append(
            {
                "name": "miss_max",
                "scope": src,
                "value": v,
                "threshold": crit["miss_max"],
                "ok": None if v is None else v <= crit["miss_max"],
            }
        )
    if applied:
        w = precision.get(POOLED, {}).get("wilson")
        v = None if w is None else w[0]
        checks_.append(
            {
                "name": "pooled_precision_wilson_lo_min",
                "scope": POOLED,
                "value": v,
                "threshold": crit["pooled_precision_wilson_lo_min"],
                "ok": None if v is None else v >= crit["pooled_precision_wilson_lo_min"],
            }
        )
    if not checks_:
        return crit, checks_, applied, "판정할 시트 행이 없음", None
    reason = (
        "세 원천 묶음 기준까지 봄"
        if applied
        else "원천별 기준만 봄(세 원천 시트가 다 있을 때만 묶음 기준을 봄 — 1판)"
    )
    if not applied and not polqa_first:
        return crit, checks_, applied, "세 원천 시트가 모두 필요함(polqa_first = false)", None
    oks = [c["ok"] for c in checks_]
    meets: bool | None = (
        False if any(o is False for o in oks) else None if any(o is None for o in oks) else True
    )
    return crit, checks_, applied, reason, meets


def check_doc(
    *,
    forms_content_id: str,
    sheet_content_id: str,
    judgments_sha256: str,
    rows: Sequence[Mapping[str, str]],
    keys: Sequence[Mapping[str, Any]],
    rules: FR.Rules,
    criteria: Mapping[str, Any] | None,
    polqa_first: bool,
) -> dict[str, Any]:
    needs = {k["row_id"]: needs_type(k["source"], rules) for k in keys}
    js = [
        {
            "row_id": r["row_id"],
            "case_judgment": r["case_judgment"],
            "type_agree": (r["type_agree"] or None) if needs.get(r["row_id"]) else None,
            "reviewer": r["reviewer"] or None,
        }
        for r in sorted(rows, key=lambda x: x["row_id"])
    ]
    t = tally(keys, js, rules, criteria=criteria, polqa_first=polqa_first)
    return {
        "forms_content_id": forms_content_id,
        "sheet_content_id": sheet_content_id,
        "judgments_sha256": judgments_sha256,
        "reviewers": sorted({j["reviewer"] for j in js if j["reviewer"]}),
        "judgments": js,
        "first_round": polqa_first,
        **t,
    }
