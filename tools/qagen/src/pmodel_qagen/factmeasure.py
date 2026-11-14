# SPDX-License-Identifier: Apache-2.0
"""사실 단위 지표(D2-0464 ③) — 통과율이 아니라 「원문 사실을 문답이 얼마나 덮었나·사실마다 몇 꼴로 물었나」를 재는 순수 함수.

사실 = 조각에서 코드가 뽑은 정답 후보 구간(`qakit.extract_candidates`) 하나. 한 사실의 문항들은 사실 id(`<조각 id>@<시작>-<끝>`)를 공유한다.
입력은 이미 센 값(문자열 id·꼴 이름)뿐이라 엔진·장부 없이 시험한다. 「없음」은 0 이 아니다 — 분모가 0 이면 비율은 None.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any


def _rate(a: int, b: int) -> float | None:
    return None if b == 0 else round(a / b, 4)


def fact_coverage(facts: int, planned: Iterable[str], accepted: Iterable[str]) -> dict[str, Any]:
    """사실 덮음 — `facts` = 생성이 열린 조각들의 후보 구간 수(사실로 여긴 것 전부), `planned` = 문항 자리가 배정된 사실 id, `accepted` = 채택 문항의 사실 id.
    touched = 채택 문항이 하나라도 닿은 사실. 비율의 분모는 사실 수(후보 전부) — 조각당 사실 상한(max_items_per_chunk)이 낮으면 이 비율도 낮게 나온다(그게 정직한 값)."""
    pl, ac = set(planned), set(accepted)
    return {
        "facts": facts,
        "facts_planned": len(pl),
        "facts_touched": len(ac),
        "planned_fraction": _rate(len(pl), facts),
        "touched_fraction": _rate(len(ac), facts),
        "touched_of_planned": _rate(len(ac), len(pl)),
    }


def forms_per_fact(
    planned_forms: Mapping[str, list[str]], accepted_forms: Mapping[str, list[str]]
) -> dict[str, Any]:
    """사실당 꼴 수 분포 — `planned_forms`/`accepted_forms` = 사실 id → 꼴 이름 목록(배정된 것 · 채택된 것). hist 는 사실 수의 분포({"1": n, "2": n, …})이고
    채택 쪽은 채택이 하나라도 있는 사실만 센다. 사실에 같은 꼴이 둘 있으면 둘로 셈(묶음 규칙상 없어야 함)."""

    def one(m: Mapping[str, list[str]]) -> tuple[dict[str, int], float | None, int]:
        sizes = [len(v) for v in m.values() if v]
        hist = Counter(sizes)
        return (
            {str(k): hist[k] for k in sorted(hist)},
            round(sum(sizes) / len(sizes), 3) if sizes else None,
            len(sizes),
        )

    ah, am, an = one(accepted_forms)
    ph, pm, pn = one(planned_forms)
    distinct = [len(set(v)) for v in accepted_forms.values() if v]
    return {
        "facts_with_items": an,
        "hist": ah,
        "mean": am,
        "multi_form_facts": sum(1 for x in distinct if x >= 2),
        "planned": {"facts": pn, "hist": ph, "mean": pm},
    }


def form_mix(accepted_forms: Iterable[str]) -> dict[str, Any]:
    """채택 문항의 꼴 분포 {n, by_form{<꼴>: n}, share{<꼴>: 몫}} — 합이 0 이면 share 는 빈 칸(없음)."""
    c = Counter(accepted_forms)
    n = sum(c.values())
    return {
        "n": n,
        "by_form": dict(sorted(c.items())),
        "share": {k: round(v / n, 4) for k, v in sorted(c.items())} if n else {},
    }


def ambiguous_recorded(
    accepted: Iterable[tuple[bool | None, bool]],
) -> dict[str, Any]:
    """모호함 기록(D2-0464 ① — 탈락 사유가 아니라 기록만). 입력 = 채택 문항마다 (판정이 「답이 둘로 읽힐 수 있다」고 한 값(True/False, 기록이 없으면 None), 같은 문장에 같은 꼴의 값이
    나란히 있는 자리(코드가 표시) 인지). n = 둘 중 하나라도 표시된 채택 문항 수. judge_unknown = 판정 기록이 없는 채택 문항(0 이 아니라 모름)."""
    rows = list(accepted)
    return {
        "n": sum(1 for j, v in rows if j is True or v),
        "judge": sum(1 for j, _ in rows if j is True),
        "value": sum(1 for _, v in rows if v),
        "accepted": len(rows),
        "judge_unknown": sum(1 for j, _ in rows if j is None),
    }


#: 판 3.4 — 거르지 않고 기록만 하는 규칙의 이름(단계별). 이 이름들은 코드가 돌았으면 0 도 사실이라 0 으로 채움(돌지 않은 단계는 없음)
RECORDED_CANDIDATE = ("generic_role_answer",)
RECORDED_SLOT = ("case_value_swap",)
RECORDED_C1 = ("answer_kind", "topic_name_missing")


def rules_recorded(
    plan_recorded: Iterable[Mapping[str, int]], outcome_tags: Iterable[Iterable[str]]
) -> dict[str, Any]:
    """탈락시키지 않고 기록만 하는 규칙의 발동 수(D2-0469) — `candidate` = 후보 추출 단계에서 걸린 후보 수(일반 역할어 정답), `slot` = 배정된 자리 수(판례 사건 문장 수치를 바꾼 거짓),
    `c1` = 마지막 시도 글이 걸린 문항 자리 수(질문-답 종류 어긋남·주제 이름 없음). `plan_recorded` = 조각마다의 계획 기록, `outcome_tags` = 문항 자리마다의 기록 이름들."""
    cand = dict.fromkeys(RECORDED_CANDIDATE, 0)
    slot = dict.fromkeys(RECORDED_SLOT, 0)
    c1 = dict.fromkeys(RECORDED_C1, 0)
    for r in plan_recorded:
        for k, v in r.items():
            if k in slot:
                slot[k] += v
            else:
                cand[k] = cand.get(k, 0) + v
    n = 0
    for tags in outcome_tags:
        n += 1
        for t in tags:
            if t not in slot:
                c1[t] = c1.get(t, 0) + 1
    return {"candidate": cand, "slot": slot, "c1": c1, "slots_seen": n}
