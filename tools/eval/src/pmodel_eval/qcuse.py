# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(FQ)
"""evaluate 의 선택 입력 `qc`(제외 목록 qc_exclusions 여럿 — docs/tools/eval.md §24.9.1, 구현 회차 QC3).

목록이 있으면 평가 묶음 문항 가운데 그 목록 원천의 문항을 정책대로 뺀다 — 뺀 문항은 bundle `dropped_items`(사유 `qc_excluded`·`qc_unchecked`),
점수·구간은 남은 문항으로. 목록이 없으면 이 모듈을 부르지 않는다(결과·bundle·measures 가 고치기 전과 바이트 같음 — `[compat]` evaluate).

- `checked_only`(기출·떼어 둔 몫·전수 벤치): 목록에서 통과한 문항만 남김 — 목록의 제외 줄은 `qc_excluded`, 목록에 없는 문항은 `qc_unchecked`.
- `drop_failed`(표본 벤치): 목록의 제외 줄만 `qc_excluded` — 목록에 없는 문항은 그대로 둠.
- 목록 원천에 없는 묶음 문항은 손대지 않는다. 단위 판정 `meets = false` 인 벤치도 도구는 막지 않는다(D2-0048) — 보고에 넣을지는 분석 계획 고정 문서 몫.
- 봉인 범위(polqa) 목록이 묶음 문항을 다 덮지 못하면(`qc.scope_matches`) 그 문항은 `qc_unchecked` 로 빼고 measure `eval.qc.alerts` 에 `polqa_unchecked` 를 적는다(멈추지 않음 — 수를 보고).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import finalqc as FQ

REASONS = ("qc_excluded", "qc_unchecked")
MEASURE = "eval.qc"


@dataclass
class QcList:
    content_id: str
    header: dict[str, Any]
    lines: dict[str, dict[str, Any]]  # item_id → 줄


@dataclass
class QcPlan:
    drops: dict[str, str] = field(default_factory=dict)  # item_id → 사유
    bundle: dict[str, Any] = field(default_factory=dict)  # bundle.json 의 qc 칸
    measure: dict[str, Any] = field(default_factory=dict)  # measures eval.qc
    problems: list[tuple[str, str]] = field(
        default_factory=list
    )  # (검사 이름, 문구) — 모두 input_invalid


def load(cid: str, d: Path) -> tuple[QcList | None, list[tuple[str, str]]]:
    """목록 하나 읽기 — 타입 checks(qc.fields·jsonl.parse_utf8·qc.no_text) + 하류 requires `qc.policy_known`."""
    from .qcflow import qc_boundary  # noqa: PLC0415 — qc 입력이 있을 때만 읽음

    header, lines, probs = qc_boundary(d)
    if probs:
        return None, [
            ("inputs.boundary_recheck", f"qc(qc_exclusions) 경계 검사 실패: {'; '.join(probs[:5])}")
        ]
    r = FQ.rule()
    if header.get("rule") != r.name or header.get("rule_sha256") != r.sha256:
        return None, [
            (
                "qc.policy_known",
                f"제외 목록 `{d.name}` 의 규칙 판({header.get('rule')}, sha {str(header.get('rule_sha256'))[:12]})을 이 평가 도구가 모릅니다"
                f"(이 도구 = {r.name}, sha {r.sha256[:12]}) — 같은 판의 eval 로 qcapply 를 다시 돌립니다",
            )
        ]
    return QcList(cid, header, {str(x["item_id"]): x for x in lines}), []


def plan(lists: Sequence[QcList], items: Sequence[Mapping[str, Any]]) -> QcPlan:
    """평가 묶음 문항 전체(`items` — limit 전)에 목록을 적용 → 뺄 문항·bundle 칸·measure. 문제는 `problems` 에 모음."""
    out = QcPlan()
    suite_sources = {str(it["source"]) for it in items}
    owner: dict[str, QcList] = {}
    for ql in lists:
        srcs = set((ql.header.get("sources") or {}).keys())
        if not srcs & suite_sources:
            out.problems.append(
                (
                    "qc.related",
                    f"제외 목록 {ql.content_id[len('merkle:sha256:') :][:12]}(범위 {ql.header.get('scope')})의 원천 {sorted(srcs)} 이 "
                    f"평가 묶음 원천 {sorted(suite_sources)} 과 하나도 겹치지 않습니다 — 엉뚱한 목록이 조용히 0 개를 빼지 않게 멈춥니다",
                )
            )
        for s in sorted(srcs):
            if s in owner:
                out.problems.append(
                    (
                        "qc.related",
                        f"원천 {s} 이 제외 목록 둘({owner[s].header.get('scope')} · {ql.header.get('scope')})에 함께 있습니다 — 원천마다 목록 하나만 줍니다",
                    )
                )
            owner.setdefault(s, ql)
    units_seen: dict[str, bool | None] = {}
    for ql in lists:
        for u, d in sorted((ql.header.get("units") or {}).items()):
            if u in units_seen:
                out.problems.append(
                    (
                        "qc.related",
                        f"판정 단위 {u} 가 제외 목록 둘에 함께 있습니다 — 단위마다 목록 하나만 줍니다",
                    )
                )
            units_seen[u] = d.get("meets")
    by_source: dict[str, dict[str, Any]] = {}
    mismatch: list[str] = []
    for it in items:
        iid, src = str(it["id"]), str(it["source"])
        ql = owner.get(src)
        if ql is None:
            continue
        pol = str(ql.header["sources"][src]["policy"])
        c = by_source.setdefault(
            src, {"policy": pol, "items": 0, "kept": 0, "qc_excluded": 0, "qc_unchecked": 0}
        )
        c["items"] += 1
        ln = ql.lines.get(iid)
        if ln is not None and str(ln["source"]) != src:
            mismatch.append(iid)
            continue
        why = None
        if ln is not None and ln["status"] == "excluded":
            why = "qc_excluded"
        elif ln is None and pol == "checked_only":
            why = "qc_unchecked"
        if why is None:
            c["kept"] += 1
        else:
            c[why] += 1
            out.drops[iid] = why
    if mismatch:
        out.problems.append(
            (
                "qc.related",
                f"평가 묶음 문항 {len(mismatch)}개의 원천이 제외 목록 줄의 원천과 다릅니다(예: {mismatch[0]}) — 같은 반입에서 지은 목록을 줍니다",
            )
        )
    n_ex = sum(1 for v in out.drops.values() if v == "qc_excluded")
    n_un = sum(1 for v in out.drops.values() if v == "qc_unchecked")
    alerts = sorted(
        {
            "polqa_unchecked"
            for s, c in by_source.items()
            if c["qc_unchecked"] and owner[s].header.get("scope") == "polqa"
        }
    )  # qc.scope_matches — 봉인 기출 목록이 묶음 문항을 다 덮지 못함(셈·경보, 멈추지 않음)
    out.bundle = {
        "content_ids": [ql.content_id for ql in lists],
        "dropped": {"excluded": n_ex, "unchecked": n_un},
        "units": dict(sorted(units_seen.items())),
    }
    out.measure = {
        **out.bundle,
        "by_source": dict(sorted(by_source.items())),
        "alerts": alerts,
    }
    return out
