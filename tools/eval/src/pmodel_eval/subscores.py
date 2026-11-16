# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(FR·ST)
"""「사례 적용」 하위 점수(docs/tools/eval.md §18.6~§18.7) — 승인된 표지 산출 `item_forms` 를 `evaluate` 가 선택 입력으로 받을 때만.

- 결과 줄에 `metadata.item_form = {case_form, src_type}`(표지 줄이 있는 문항만).
- bundle.json 에 `forms{content_id, rule, task_map}` 와 `subscores{by_source, by_task, src_type}` — 칸마다 `{case, other}` 두 쪽.
  main(보기 고르기) 칸 = `{n, accuracy(순환 평균), accuracy_strict, strict_wilson[lo, hi], strict_jeffreys[lo, hi], chance}`,
  easy(정답 BPB) 칸 = `{n, bpb}`. 문항이 없는 칸은 n = 0 에 나머지는 null(0 이 아님).
- 구간은 엄격 정오(모든 순환에서 맞힘)에 매다 — Wilson·베타(Jeffreys), 부트스트랩·정규 근사 안 씀. 하위 점수는 순위·종합 점수에 쓰지 않음(보고).
- 표지를 못 단 문항(표지 줄이 없음·`unmarked`)은 하위 점수에 들지 않고 `eval.forms.unmarked_items` 로 셈.
입력(표지)이 없으면 이 모듈은 불리지 않는다 — 결과 바이트가 이 판 전과 같다.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from . import formrules as FR
from . import stats as ST
from .forms import NULL_KEY

SIDES = ("case", "other")


def item_form_meta(row: Mapping[str, Any]) -> dict[str, Any]:
    """표지 줄 → 결과 줄 metadata.item_form."""
    return {"case_form": row["case_form"], "src_type": row["src_type"]}


def annotate_rows(
    results: Sequence[dict[str, Any]], forms_by_id: Mapping[str, Mapping[str, Any]]
) -> None:
    """결과 줄(제자리)에 metadata.item_form 을 더함 — 표지 줄이 있는 문항만."""
    for r in results:
        f = forms_by_id.get(r["item_id"])
        if f is not None:
            r["metadata"]["item_form"] = item_form_meta(f)


def _item_scores(
    results: Sequence[Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """문항 id → {rewards[], n_options, task}."""
    out: dict[str, dict[str, Any]] = {}
    for r in results:
        d = out.setdefault(
            r["item_id"], {"rewards": [], "n_options": len(r["model_output"]), "task": r["task"]}
        )
        d["rewards"].append(float(r["reward"]))
    return out


def _block(
    ids: Sequence[str], scores: Mapping[str, Mapping[str, Any]], easy: bool
) -> dict[str, Any]:
    n = len(ids)
    if easy:
        vals = [sum(scores[i]["rewards"]) / len(scores[i]["rewards"]) for i in ids]
        return {"n": n, "bpb": sum(vals) / n if n else None}
    if n == 0:
        return {
            "n": 0,
            "accuracy": None,
            "accuracy_strict": None,
            "strict_wilson": None,
            "strict_jeffreys": None,
            "chance": None,
        }
    vals = [sum(scores[i]["rewards"]) / len(scores[i]["rewards"]) for i in ids]
    k = sum(1 for i in ids if all(x == 1.0 for x in scores[i]["rewards"]))
    _p, lo, hi = ST.wilson(k, n)
    jlo, jhi = ST.jeffreys(k, n)
    return {
        "n": n,
        "accuracy": sum(vals) / n,
        "accuracy_strict": k / n,
        "strict_wilson": [lo, hi],
        "strict_jeffreys": [jlo, jhi],
        "chance": sum(1.0 / scores[i]["n_options"] for i in ids) / n,
    }


def compute(
    results: Sequence[Mapping[str, Any]],
    source_by_id: Mapping[str, str],
    forms_by_id: Mapping[str, Mapping[str, Any]],
    rules: FR.Rules,
    tier: str | None,
) -> tuple[dict[str, Any], int, int]:
    """(subscores, 표지를 단 채점 문항 수, 표지 없는 채점 문항 수). 표지 있음 = 표지 줄이 있고 case·other 인 문항.

    results = 채점한 줄들(문항 id 로 묶음), source_by_id = 평가 묶음 문항의 원천, forms_by_id = 표지 줄.
    """
    scores = _item_scores(results)
    easy = tier == "easy"
    groups: dict[tuple[str, str, str], dict[str, list[str]]] = {}
    marked = 0
    for iid in sorted(scores):
        f = forms_by_id.get(iid)
        if f is None or f["case_form"] not in SIDES:
            continue
        marked += 1
        side = f["case_form"]
        src = source_by_id.get(iid) or f["source"]
        keys = [("by_source", src, ""), ("by_task", scores[iid]["task"], "")]
        if rules.has_src_type(src):
            keys.append(("src_type", src, f["src_type"] if f["src_type"] is not None else NULL_KEY))
        for k in keys:
            groups.setdefault(k, {"case": [], "other": []})[side].append(iid)
    doc: dict[str, Any] = {"by_source": {}, "by_task": {}, "src_type": {}}
    for (kind, a, b), sides in sorted(groups.items()):
        blk = {s: _block(sides[s], scores, easy) for s in SIDES}
        if kind == "src_type":
            doc["src_type"].setdefault(a, {})[b] = blk
        else:
            doc[kind][a] = blk
    return doc, marked, len(scores) - marked
