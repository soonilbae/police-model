# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803, C901, PLR0911, PLR0912, PLR0913, PLR0915 — 모듈 한 글자 별칭(I·I2·PL·QP), 시트 짓기·지표를 한 함수에서(층 순서를 한눈에)
"""표본 에이전트 판정 판 3 `qg-insp-3`(respgen.md §35.36 ②②′⑤⑥ — 구현 회차 R-qv3 · `axes_rule = qg-insp-3` 를 준 시트·반입만).

판 1(`insp.py`)·판 2(`insp2.py`)는 바꾸지 않는다(그 판 시트·반입 바이트 그대로 — §35.29 ②). 판 3 시트는 판 2 의 모든 층(ⓐⓑⓒⓡ · 쌍 ⓟ · 청크 ⓚ · 탐침 ⓡ′)에 더해:

- **시트 열쇠의 검사 결과**(§35.36 ② 4): key 문항마다 code_checks(후보의 qgen 검사 — 보고만 포함) · verify_checks(qv_report 처분 줄 checks — 판 3 run · 판 1·2 run 은
  검증자 표지에서) · votes(꼬리표) — 지시서에는 싣지 않음(맹검).
- **심은 사본**(§35.36 ⑥): qv_report.planted 의 사본을 후보 칸에서 같은 규칙(qvplant.make_copy)으로 다시 지어 층 ⓐ 사이에 섞음(표시 없음) — key.json 에도 넣지 않음.
  시트는 planted_commit = sha256(seed ‖ 사본 id 목록)만. 반입은 시트를 입력에서 다시 지어 사본의 숨긴 번호를 앎(_hidden — 산출에 쓰지 않음).
  기반 문항이 다른 층 표본에 없으면 층 s(s|extra — 혼동행렬 밖)로 더해 **독립 판독**(리뷰 101120Z ③ — 기반과 사본을 다른 세션에 둠, 못 하면 표시).
- **응답 탈락 층 ⓡb**(§35.36 ⑤ · 리뷰 101120Z ④): qanswer 장부를 다시 돌린 1차 응답 가운데 생성 판정 탈락(gen_failed) · 주장 대조 탈락(claim_failed) — 원인별 층 rb|<경로>|<원인>.
- **짝 대조**(§35.36 ②′ · D2-1276 (나)): compare_report[0] = 기존판 ⓐ · [1] = 기존판 반복 ⓑ · 이 run 의 verify_report = 신규판 ⓒ — 변형(actual · 축별 반사실 cf · rerun)마다
  네 칸(둘 다 통과 · 새 보류 · 새 통과 · 둘 다 탈락) · 새 보류·새 통과 각 ≤ 30 · 같은 칸 각 ≤ 15 — 판정자는 칸을 모름(층 x — 다른 층 표본과 겹치면 한 번만 판독).
"""

from __future__ import annotations

import itertools
import json
import random
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from . import insp as I
from . import insp2 as I2
from . import qvplant as PL
from . import qvprompt as QP

RULE = "qg-insp-3"
#: 판 3 축(§35.36 ③ SFT·RL 판정 지시 보강 · ⑤ 응답 판정 축) — 판 2 축 + 풀이 세션에 fact_error · unsupported_assertion
QG_INSPECT_AXES_V3: dict[str, tuple[str, ...]] = {
    **I2.QG_INSPECT_AXES_V2,
    "sft": ("rationale_grounded", "rationale_decisive", "fact_error", "unsupported_assertion"),
}
ITEM_AXES_V3 = tuple(
    a
    for k in ("common", "cpt", "sft_rl", "sft", "report_only", "report_only_sft_rl")
    for a in QG_INSPECT_AXES_V3[k]
)
AXIS_TEXT_V3: dict[str, str] = {
    **I2.AXIS_TEXT_V2,
    # police_bench 1차 판정 지시 v2.0 을 우리 용도로(§35.36 ③ — SFT·RL 보고만 축의 판정 지시 · 지위 그대로)
    "easy_risk": "(보고만) 지나치게 쉽거나 추측으로 맞힐 위험이 없다 — fail 은 「전문지식 없이 정답에 닿는 구체 경로를 한 문장으로 적을 수 있을 때만」"
                 "(지식 축 문턱 · 반대 답 시험): 사유 첫머리에 option_cue(보기·진술 글이 답을 드러냄) 또는 common_sense(경찰 지식 없이 상식으로 풂)를 쓰고 이어서 그 경로 한 문장",
    "distractor_valid": "4지·O/X 의 오답이 원문상 틀리고 실무에서 헷갈릴 만하며, 정답 단서(길이·표현)가 없다 — 사유에 「정답과 가장 가까운 오답의 차이가 조치·권한·의무·절차의 "
                        "무엇을 바꾸는지」 한 문장(같은 조치 시험 — 바꾸는 것이 없으면 fail) — 보기가 없는 꼴(단답·목록)은 n_a",
    "fact_error": "응답(풀이·답 줄)에 원문과 어긋나는 사실 진술이 하나라도 있으면 fail — 인용 = 그 진술(응답 글 안)",
    "unsupported_assertion": "응답에 원문에 근거가 없고 옳다고도 할 수 없는 단정(원문에 없는 요건·예외·수치·법리)이 있으면 fail — 원문에 없어도 널리 확립된 일반 법 지식으로 "
                             "옳은 진술은 pass(사유에 「일반 지식」) · 인용 = 그 단정",
}  # fmt: skip
SUBCODES_V3 = dict(I2.SUBCODES_V2)
#: 검사 → 대응 판정자 축(QV_AXIS_MAP_V2 — 계약 상수 §35.36 ② 4). 값 None = 대응 없음(보고만) · 「uniq」 = SFT·RL answer_unique, CPT answer_correct
QV_AXIS_MAP_V2: dict[str, str | None] = {
    "qv.blind": "answer_correct",
    "qv.uniqueness": "uniq",
    "qg.scope_kept": "scope_kept", "qv.axis.scope_terms": "scope_kept", "qv.axis.scope_narrow": "scope_kept",
    "qg.modality_kept": "modality_kept", "qv.axis.modality_quote": "modality_kept", "qv.axis.modality_same": "modality_kept",
    "qg.source_specific": "closed_book_named", "qg.source_attributed": "closed_book_named", "qg.key_named": "closed_book_named",
    "qv.axis.source_identifiable": "closed_book_named",
    "qv.axis.question_determinate": "question_determinate",
    "qg.no_new_entities": "grounded", "qg.span_in_chunk": "grounded",
    "qg.self_contained": "closed_book_named", "qg.no_context_attribution": "closed_book_named",
    "qg.lang": "language", "qg.think_leak": "language",
    "qv.axis.general_knowledge": None,
}  # fmt: skip
#: 판 1·2 검증 run(처분 줄에 checks 가 없음)의 검증자 표지 이름 → 검사 이름
V12_CHECK_NAMES = {
    "blind": "qv.blind",
    "uniqueness": "qv.uniqueness",
    "scope_narrow": "qv.axis.scope_narrow",
    "modality_same": "qv.axis.modality_same",
}
CHANGE_CELLS = ("both_pass", "new_hold", "new_pass", "both_drop")
CHANGE_NEW_MAX = 30  # 새 보류 · 새 통과 각 전수 ≤ 30(넘으면 무작위 30 — §35.36 ②′ 3)
CHANGE_SAME_MAX = 15  # 같은 칸 각 15
CHANGE_MIN = 0.5  # 채택 판정 문턱(§35.36 ②′ 5 — 35.10 과 같은 값 · 설계 범위 기본)
AUTH_MIN_HITS = 20  # 승격·강등 공통 조건(§35.36 ② 6)
BOOT_B = 1000  # 짝 대조 부트스트랩 반복(리뷰 101120Z ② — 칸 안 복원 추출 · 결정적 씨앗)
BOOT_Q = (0.025, 0.975)
GRADES = ("UNDECIDED", "MEASURED", "LOW")
ACCEPT = ("pass", "pass_split")
#: 응답 판정의 결함(⑤) = 문항 합격 판정과 같은 규칙(판정 축 가운데 하나라도 fail) — 풀이 세션 축 전부


def axes_for(mode: str, kind: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    A = QG_INSPECT_AXES_V3
    judged = A["common"] + (A["cpt"] if mode == "cpt" else A["sft_rl"])
    if kind == "rationale":
        judged += A["sft"]
    ro = A["report_only"] + (() if mode == "cpt" else A["report_only_sft_rl"])
    return judged, ro


def schemas() -> dict[str, dict[str, Any]]:
    """판 3 스키마 — 판 2 묶음에서 문항 축 닫힌 목록만 ITEM_AXES_V3 로."""
    sc = json.loads(json.dumps(I2.schemas()))
    sc["item"]["properties"]["items"]["items"]["properties"]["axes"]["items"]["properties"]["axis"][
        "enum"
    ] = list(ITEM_AXES_V3)
    return sc


def schema_of(kind: str) -> dict[str, Any]:
    return schemas()["item" if kind in ("verify", "rationale") else kind]


def constants() -> dict[str, Any]:
    c = I2.constants()
    c.pop("QG_INSPECT_AXES_V2")
    return {
        **c,
        "QG_INSPECT_AXES_V3": {k: list(v) for k, v in QG_INSPECT_AXES_V3.items()},
        "QV_AXIS_MAP_V2": dict(QV_AXIS_MAP_V2),
        "change": {"cells": list(CHANGE_CELLS), "new_max": CHANGE_NEW_MAX, "same_max": CHANGE_SAME_MAX, "min": CHANGE_MIN,
                   "bootstrap": {"B": BOOT_B, "q": list(BOOT_Q)}},
        "authority": {"min_hits": AUTH_MIN_HITS, "self_agree_min": I.SELF_AGREE_MIN_V1, "precision_min": CHANGE_MIN},
        "QV_PLANT_V1": {k: {"axis": v["axis"], "code": v["code"], "modes": list(v["modes"])} for k, v in PL.QV_PLANT_V1.items()},
    }  # fmt: skip


# ═════════════════════════════ 지시서(판 2 꼴 + 판 3 축) ═════════════════════════════


def _out(sess: str, read: str, kind: str, example: Mapping[str, Any]) -> list[str]:
    sc = json.loads(json.dumps(schema_of(kind)))
    it = sc["properties"]["items"]["items"]
    it["properties"]["session"] = {"const": sess}
    it["properties"]["read"] = {"const": read}
    return [
        "## 출력 스키마(JSON Schema)",
        I._fenced(json.dumps(sc, ensure_ascii=False, indent=2), "json"),  # noqa: SLF001
        "## 출력 예(꼴만 — 값은 예시)",
        I._fenced(
            I.canon(
                {"items": [{"insp_id": "<숨긴 번호>", "session": sess, "read": read, **example}]}
            ),
            "json",
        ),  # noqa: SLF001
    ]


def brief(s: Mapping[str, Any], items: Sequence[Mapping[str, Any]], mode: str) -> str:
    """판 3 세션 지시서 — 문항·풀이 세션은 판 3 축 · 그 밖 갈래(쌍·청크·탐침)는 판 2 지시서 그대로."""
    kind, sess, read = str(s["kind"]), str(s["session"]), str(s["read"])
    if kind not in ("verify", "rationale"):
        return I2.brief(s, items, mode)
    blk = I._block  # noqa: SLF001
    judged, ro = axes_for(mode, kind)
    sub = [
        f"- {a} 의 fail 사유 첫머리 하위 코드: {' · '.join(SUBCODES_V3[a])}"
        for a in (*judged, *ro)
        if a in SUBCODES_V3
    ]
    lines = [
        f"# 문항 판정 세션 {sess} · 판독 {read}(판 3 축)", "",
        f"학습용 문항 표본의 판정(개발 단계 진단)입니다. 아래 문항 {len(items)}개만 보고, 문항마다 「판정할 축」과 「보고만 축」 각각에 라벨 하나(pass · fail · n_a · undecided)를 매깁니다.", "",
        *I2._rules(sess, read),  # noqa: SLF001
        "7. pass·fail 에는 quote 가 필수입니다. 그 문항의 판정할 축과 보고만 축을 빠짐없이 한 번씩 적습니다.",
        "8. 하위 코드가 있는 축은 fail 일 때 reason 을 그 코드로 시작합니다(예: 「L2 서술어가 빠져 …」). 코드가 없거나 목록 밖이면 그 판정은 형식 결측으로 셉니다.", "",
        "## 축 정의", *[f"- {a}: {AXIS_TEXT_V3[a]}" for a in (*judged, *ro)], *sub, "",
        *_out(sess, read, kind, {"axes": [{"axis": judged[0], "label": "pass", "quote": "<원문 그대로의 구절>", "reason": "<한 문장>"}]}),
        "## 문항", "",
    ]  # fmt: skip
    for it in items:
        lines += [f"### 문항 {it['insp_id']}", f"- 용도: {it['mode']} · 꼴: {it['form']}", f"- 판정할 축: {', '.join(judged)}", f"- 보고만 축: {', '.join(ro)}", "",
                  blk("학습 글", str(it["rendered"])), blk("정답", str(it["answer"])), blk("판정용 근거 원문 · 응시자는 보지 못함", str(it["evidence"]))]  # fmt: skip
    return "\n".join(lines).rstrip("\n") + "\n"


# ═════════════════════════════ 시트 짓기(§35.36 ②′⑤⑥ 판 3) ═════════════════════════════


@dataclass
class V3Inputs:
    """판 3 시트의 더한 재료(읽기는 insprun)."""

    report: dict[str, Any]  # verify_report report.json(planted · judge_pack)
    facts: dict[str, dict[str, Any]]  # 후보 산출 facts(사실 id → 줄 — 범위 확대 사본)
    chunk_rows: dict[str, dict[str, Any]]  # 청크 id → 청크 줄(출처 지움 사본의 메타)
    compare: list[list[dict[str, Any]]] = field(
        default_factory=list
    )  # compare_report 처분 줄([0] 기존판 · [1] 기존판 반복)
    compare_cids: list[str] = field(default_factory=list)
    first: list[dict[str, Any]] | None = None  # qanswer 1차 응답 전체(qarun.first_responses)
    head: dict[str, Any] = field(default_factory=dict)  # 판정 지시판 · 끝점 · qgen 보고만 목록
    mass: dict[str, int] | None = (
        None  # 생산 묶음 고정 표본 수(사람 결정 D2-1283 ② — 없으면 비율 규칙)
    )
    quality_from: str | None = None  # base = ⓠ 표본·청크 층 문항을 compare[0](기존판) 채택 집합에서(R-qg-mass-b · 리뷰 135845Z ①)


def _held(st: Any) -> bool:
    return st not in ACCEPT


def change_cells(base: Mapping[str, Mapping[str, Any]], new: Mapping[str, Mapping[str, Any]], rerun: Mapping[str, Mapping[str, Any]] | None,
                 ids: Sequence[str]) -> dict[str, dict[str, list[str]]]:  # fmt: skip
    """변형 → 칸 → id(정렬). 변형 = actual(신규판 실제 처분) · 처분 줄 cf 의 첫 호출 변형(축별 반사실 — @k 는 시트에서 뽑지 않음) · rerun(기존판 × 기존판 반복)."""
    variants = {"actual"} | {v for i in ids for v in (new[i].get("cf") or {}) if "@" not in v}
    out: dict[str, dict[str, list[str]]] = {}

    def cell(b: bool, v: bool) -> str:
        return {
            (False, False): "both_pass",
            (False, True): "new_hold",
            (True, False): "new_pass",
            (True, True): "both_drop",
        }[(b, v)]

    for v in sorted(variants):
        cs: dict[str, list[str]] = {c: [] for c in CHANGE_CELLS}
        for i in ids:
            st = (
                new[i]["status"]
                if v == "actual"
                else ((new[i].get("cf") or {}).get(v) or {}).get("status", new[i]["status"])
            )
            cs[cell(_held(base[i]["status"]), _held(st))].append(i)
        out[v] = cs
    if rerun is not None:
        cs = {c: [] for c in CHANGE_CELLS}
        for i in ids:
            cs[cell(_held(base[i]["status"]), _held(rerun[i]["status"]))].append(i)
        out["rerun"] = cs
    return out


def build_sheet(S: I.SheetInputs, chunk_status: Mapping[str, Mapping[str, Any]] | None, chunk_source: Mapping[str, str], X: V3Inputs) -> dict[str, Any]:  # fmt: skip
    """판 3 시트 → {sheet, key, inputs, sessions, _hidden(산출에 쓰지 않음 — 반입이 사본 숨긴 번호를 앎)}. 층 규칙은 판 2 그대로(같은 순서 · 같은 접두)."""
    cand = {str(r["id"]): r for r in S.cands}
    recs = {str(r["id"]): r for r in S.records}
    outs = {str(o["id"]): o for o in S.outcomes}
    strata: dict[str, dict[str, Any]] = {}
    not_shown: dict[str, Counter[str]] = {
        "b": Counter(),
        "c": Counter(),
        "x": Counter(),
        "rb": Counter(),
        "s": Counter(),
    }
    chunk_leak: dict[str, Counter[str]] = {}
    leak_memo: dict[str, str | None] = {}
    units: list[I2.Unit] = []

    def add_stratum(
        key: str,
        layer: str,
        ids: list[str],
        n: int,
        confusion: bool,
        prefix: str = "insp",
        **extra: Any,
    ) -> list[str]:
        got = (sorted(ids, key=lambda i: (I.sha(f"{prefix}:{S.seed}:{i}"), i))[:n] if S.focus is None
               else I.focus_draw(ids, S.focus, prefix, S.seed))  # §35.34 ⑨ 집중 목록 — 층마다 그 id 전부
        strata[key] = {
            "layer": layer,
            "population": len(ids),
            "drawn": len(got),
            "confusion": confusion,
            **extra,
        }
        return got

    def shown_text(c: Mapping[str, Any]) -> str:
        return I.evidence_of(c, S.chunks[str(c["unit"]["chunk_id"])], S.evidence)

    mass = X.mass

    def n_keep(size: int) -> int:
        """통과·채택 응답 층 — 생산 묶음이면 원천별 고정 수(D2-1283 ② 5) · 아니면 비율 규칙(§35.26 ②)."""
        return (
            min(size, int(mass["pass_per_source"]))
            if mass
            else I.n_kept_layer(size, S.accepted_share, S.min_per_stratum)
        )

    def n_vdrop(size: int) -> int:
        return (
            min(size, int(mass["vdrop_per_reason"]))
            if mass
            else I.n_dropped_layer(size, S.dropped_share, S.min_per_stratum)
        )

    def n_gdrop(size: int) -> int:
        return (
            min(size, int(mass["gdrop_per_reason"]))
            if mass
            else I.n_dropped_layer(size, S.dropped_share, S.min_per_stratum)
        )

    def evidence_leaky(c: Mapping[str, Any]) -> bool:
        k = str(c["unit"]["chunk_id"]) + "|" + I.canon(c.get("evidence_attached") or [])
        if k not in leak_memo:
            leak_memo[k] = I2.text_leak(shown_text(c), S.leak_hit, S.compare_text)
        h = leak_memo[k]
        if h is not None:
            chunk_leak.setdefault(I2._src(c), Counter())[h] += 1  # noqa: SLF001
        return h is not None

    def leak_excluded(c: Mapping[str, Any], layer: str) -> bool:
        q = QP._q(c)  # noqa: SLF001
        opts = [str(o["text"]) for o in c.get("options") or []]
        ct = S.compare_text(q, opts) if S.compare_text is not None else (q, tuple(opts))
        if ct is None:
            not_shown[layer]["leak_unscannable"] += 1
            return True
        h = S.leak_hit(*ct) if S.leak_hit is not None else None
        if h is not None:
            not_shown[layer][f"leak_{h[0]}"] += 1
            return True
        return False

    def ver_checks(i: str) -> dict[str, str]:
        o = outs.get(i) or {}
        if "checks" in o:
            return dict(o["checks"])
        return {}

    cpt = S.mode == "cpt"
    # ⓐ 검증 통과
    by_a: dict[str, list[str]] = {}
    for rid in sorted(recs):
        if evidence_leaky(cand[rid]):
            continue
        by_a.setdefault(I._stratum_a(cand[rid], S.strata_by, "a"), []).append(rid)  # noqa: SLF001
    a_picks: list[I2.Unit] = []
    for sk in sorted(by_a):
        ids = by_a[sk]
        for rid in add_stratum(sk, "a", ids, n_keep(len(ids)), True):
            u = I2.Unit(
                f"verify:{rid}", "verify", "a", sk, [rid], True, I.verifier_of_record(recs[rid])
            )
            units.append(u)
            a_picks.append(u)
    # ⓑ 검증 탈락(CPT dedup 은 쌍 층 ⓟ)
    by_b: dict[str, list[str]] = {}
    verify_missing = 0
    for o in sorted(S.outcomes, key=lambda x: str(x["id"])):
        st = o.get("status")
        if st == "verify_missing":
            verify_missing += 1
            continue
        if st != "dropped":
            continue
        rs = str(o.get("reason"))
        if rs in I.VERIFY_NOT_SHOWN_V1:
            not_shown["b"][rs] += 1
            continue
        c = cand[str(o["id"])]
        if leak_excluded(c, "b") or evidence_leaky(c):
            continue
        by_b.setdefault(f"b|{rs}", []).append(str(o["id"]))
    dedup_ids = by_b.pop("b|dedup", []) if cpt else []
    for sk in sorted(by_b):
        ids = by_b[sk]
        rs = sk.split("|", 1)[1]
        conf = rs not in I.VERIFY_NON_QUALITY_V1
        for cid in add_stratum(
            sk,
            "b",
            ids,
            n_vdrop(len(ids)),
            conf,
            reason=rs,
        ):
            units.append(
                I2.Unit(
                    f"verify:{cid}",
                    "verify",
                    "b",
                    sk,
                    [cid],
                    conf,
                    I.verifier_of_drop(rs, str(cand[cid]["form"]), S.mode),
                )
            )
    # ⓒ 생성 단계 탈락
    by_c: dict[str, list[str]] = {}
    for cid in sorted(cand):
        c = cand[cid]
        if c.get("status") != "dropped":
            continue
        rs = str(c.get("reason"))
        if rs in I.GEN_NOT_SHOWN_V1:
            not_shown["c"][rs] += 1
            continue
        if not str(c.get("question") or "").strip() or not (c.get("answer") or {}).get("sentence"):
            not_shown["c"]["no_text"] += 1
            continue
        if leak_excluded(c, "c") or evidence_leaky(c):
            continue
        by_c.setdefault(f"c|{rs}", []).append(cid)
    for sk in sorted(by_c):
        ids = by_c[sk]
        for cid in add_stratum(
            sk,
            "c",
            ids,
            n_gdrop(len(ids)),
            False,
            reason=sk.split("|", 1)[1],
        ):
            units.append(I2.Unit(f"verify:{cid}", "verify", "c", sk, [cid]))
    # ⓡ SFT 응답(채택 — ⓡa)
    ans = {str(r["id"]): r for r in S.answers or []}
    by_r: dict[str, list[str]] = {}
    for aid in sorted(ans):
        if evidence_leaky(cand[aid]):
            continue
        by_r.setdefault(I._stratum_a(cand[aid], S.strata_by, "r"), []).append(aid)  # noqa: SLF001
    for sk in sorted(by_r):
        ids = by_r[sk]
        for aid in add_stratum(sk, "r", ids, n_keep(len(ids)), False):
            route = (((ans[aid].get("meta") or {}).get("qgen") or {}).get("answer") or {}).get(
                "route"
            )
            units.append(I2.Unit(f"rationale:{aid}", "rationale", "r", sk, [aid], route=route))
    # ⓡb SFT 1차 응답 탈락(§35.36 ⑤ ② · 리뷰 101120Z ④ — 생성 판정 탈락 · 주장 대조 탈락, 원인별)
    first_sum: dict[str, Any] | None = None
    if X.first is not None:
        first_sum = {"responses": len(X.first), "by_route": dict(sorted(Counter(x["route_p1"] for x in X.first).items())),
                     "by_cause": {k: dict(sorted(Counter(str(x["cause"]) for x in X.first if x["route_p1"] == k).items()))
                                  for k in ("gen_failed", "claim_failed")}}  # fmt: skip
        by_rb: dict[str, list[str]] = {}
        resp: dict[str, dict[str, Any]] = {}
        for x in sorted(X.first, key=lambda r: r["id"]):
            if x["route_p1"] not in ("gen_failed", "claim_failed") or x["id"] not in cand:
                continue
            if evidence_leaky(cand[x["id"]]) or not str(x["response"]).strip():
                not_shown["rb"]["leak_or_empty"] += 1
                continue
            by_rb.setdefault(f"rb|{x['route_p1']}|{x['cause']}", []).append(x["id"])
            resp[x["id"]] = x
        for sk in sorted(by_rb):
            ids = by_rb[sk]
            for aid in add_stratum(
                sk,
                "rb",
                ids,
                n_vdrop(len(ids)),
                False,
                reason=sk.split("|", 1)[1],
            ):
                x = resp[aid]
                user = (
                    str(recs[aid]["messages"][0]["content"])
                    if aid in recs
                    else QP.user_turn(cand[aid])
                )
                units.append(I2.Unit(f"rationale_failed:{aid}", "rationale", "rb", sk, [aid],
                                     extra={"response": {"messages": [{"role": "user", "content": user}, {"role": "assistant", "content": str(x["response"])}]},
                                            "route_p1": x["route_p1"], "cause": x["cause"]}))  # fmt: skip
    # ⓠ 판 2 품질 표본(R-qg-mass-b · 설계 리뷰 135845Z ① — quality_from base 시트만): compare[0](기존판)의 실제 채택 집합에서 층 ⓐ 와 같은 규칙
    # (원천 층 · 같은 몫 · 같은 해시 순 insp) → 이미 다른 층 표본인 문항은 그 첫 판독을 재사용(표지 quality 만) · 빠진 것만 층 q 로 더함(혼동행렬 밖)
    base_acc: list[str] | None = None
    if X.quality_from == "base" and X.compare:
        base_acc = sorted(
            str(o["id"]) for o in X.compare[0] if o.get("status") in ACCEPT and str(o["id"]) in cand
        )
        have = {u.key: u for u in units}
        by_q: dict[str, list[str]] = {}
        for rid in base_acc:
            if evidence_leaky(cand[rid]):
                continue
            by_q.setdefault(I._stratum_a(cand[rid], S.strata_by, "q"), []).append(rid)  # noqa: SLF001
        for sk in sorted(by_q):
            reused = added = 0
            for rid in add_stratum(sk, "q", by_q[sk], n_keep(len(by_q[sk])), False):
                u = have.get(f"verify:{rid}")
                if u is None:
                    u = I2.Unit(f"verify:{rid}", "verify", "q", sk, [rid], False, None)
                    units.append(u)
                    have[u.key] = u
                    added += 1
                else:
                    reused += 1
                u.extra["quality"] = sk
            strata[sk].update(reused=reused, added=added)
    # ⓟ 쌍(CPT)
    pair_unmatched = 0
    if cpt:
        rep_of_slot = {str(cand[r]["slot_id"]): r for r in sorted(recs)}
        ok = [
            i
            for i in dedup_ids
            if str(cand[i]["slot_id"]) in rep_of_slot
            and not evidence_leaky(cand[rep_of_slot[str(cand[i]["slot_id"])]])
        ]
        pair_unmatched = len(dedup_ids) - len(ok)
        for cid in add_stratum(
            "p|dedup",
            "p",
            ok,
            n_vdrop(len(ok)),
            False,
            reason="dedup",
        ):
            rep = rep_of_slot[str(cand[cid]["slot_id"])]
            units.append(
                I2.Unit(
                    f"pair:dedup:{rep}|{cid}",
                    "pair",
                    "p",
                    "p|dedup",
                    [rep, cid],
                    extra={"pair_from": "dedup"},
                )
            )
        by_fact: dict[str, list[str]] = {}
        for rid in (
            sorted(recs) if not mass else []
        ):  # 생산 묶음은 같은 사실 쌍을 두지 않음(포괄·중복 판정은 소표본 ⓠ 몫)
            if any(rid in by_a[k] for k in by_a):
                by_fact.setdefault(str(cand[rid]["fact_id"]), []).append(rid)
        pairs = [
            f"{a}|{b}"
            for ids in by_fact.values()
            for a, b in itertools.combinations(sorted(ids), 2)
        ]
        for pk in (
            []
            if mass  # 생산 묶음 — 같은 사실 쌍 층을 두지 않음(층 자체 없음)
            else add_stratum(
                "p|same_fact", "p", pairs, min(I2.PAIR_MAX_V2, len(pairs)), False, prefix="insp-p"
            )
        ):
            a, b = pk.split("|", 1)
            units.append(
                I2.Unit(
                    f"pair:same_fact:{pk}",
                    "pair",
                    "p",
                    "p|same_fact",
                    [a, b],
                    extra={"pair_from": "same_fact"},
                )
            )
    # ⓚ 청크(CPT · 생산 묶음은 두지 않음 — §35.36 ② 5)
    if cpt and not mass:
        if chunk_status:
            pool = sorted(
                c
                for c, v in chunk_status.items()
                if str(v.get("status")) not in I2.CHUNK_SKIP_STATUS_V2 and c in S.chunks
            )
        else:
            pool = sorted({str(r["unit"]["chunk_id"]) for r in S.cands} & set(S.chunks))
        clean = []
        for ch in pool:
            h = I2.text_leak(S.chunks[ch], S.leak_hit, S.compare_text)
            if h is not None:
                chunk_leak.setdefault(chunk_source.get(ch, "_no_source"), Counter())[h] += 1
                continue
            clean.append(ch)
        n = (
            len(clean)
            if len(clean) <= I2.CHUNK_CENSUS_MAX_V2
            else I.n_kept_layer(len(clean), S.accepted_share, S.min_per_stratum)
        )
        acc_by_chunk: dict[str, list[str]] = {}
        for rid in sorted(recs) if base_acc is None else base_acc:  # quality_from base — ⓠ2 분모 = 같은 청크의 기존판 채택 문항
            acc_by_chunk.setdefault(str(cand[rid]["unit"]["chunk_id"]), []).append(rid)
        for ch in add_stratum("k|chunks", "k", clean, n, False, prefix="insp-k"):
            items = sorted(
                acc_by_chunk.get(ch, []), key=lambda i: (I.sha(f"insp-km:{S.seed}:{i}"), i)
            )
            units.append(
                I2.Unit(
                    f"chunk:{ch}",
                    "chunk",
                    "k",
                    "k|chunks",
                    [ch],
                    extra={"source": chunk_source.get(ch, "_no_source"), "items": items},
                )
            )
    # ⓡ′ 탐침(RL)
    if S.mode == "rl":
        for u in a_picks:
            units.append(I2.Unit(f"probe:{u.ids[0]}", "probe", "t", "t|" + u.stratum, list(u.ids)))
    by_key = {u.key: u for u in units}
    # ⓧ 짝 대조(§35.36 ②′) — 변형·칸마다 뽑고 다른 층 표본과 겹치면 그 단위에 칸 표지만 더함
    change_sheet: dict[str, Any] | None = None
    if X.compare:
        base = {str(o["id"]): o for o in X.compare[0]}
        rerun = {str(o["id"]): o for o in X.compare[1]} if len(X.compare) > 1 else None
        ids = []
        for i in sorted(set(outs) & set(base) & (set(rerun) if rerun is not None else set(outs))):
            reasons = {
                str((d_ or {}).get("reason"))
                for d_ in (outs[i], base[i], (rerun or {}).get(i))
                if d_
            }
            if reasons & set(I.VERIFY_NOT_SHOWN_V1):
                not_shown["x"]["not_shown_reason"] += 1
                continue
            if i not in cand or leak_excluded(cand[i], "x") or evidence_leaky(cand[i]):
                continue
            ids.append(i)
        cells = change_cells(base, outs, rerun, ids)
        change_sheet = {"base_report": X.compare_cids[0], "rerun_report": X.compare_cids[1] if len(X.compare_cids) > 1 else None,
                        "new_report": S.head.get("report_content_id"), "population": len(ids), "variants": {}}  # fmt: skip
        for v, cs in cells.items():
            vs: dict[str, Any] = {}
            for c, members in cs.items():
                cap = CHANGE_NEW_MAX if c in ("new_hold", "new_pass") else CHANGE_SAME_MAX
                got = sorted(members, key=lambda i: (I.sha(f"insp-x:{S.seed}:{v}:{c}:{i}"), i))[
                    :cap
                ]
                vs[c] = {"population": len(members), "drawn": len(got)}
                for i in got:
                    k = f"verify:{i}"
                    u = by_key.get(k)
                    if u is None:
                        u = I2.Unit(k, "verify", "x", "x|change", [i], False, None)
                        units.append(u)
                        by_key[k] = u
                    u.extra.setdefault("change", []).append([v, c])
            change_sheet["variants"][v] = {"cells": vs}
        n_x = sum(1 for u in units if u.layer == "x")
        if n_x:
            strata["x|change"] = {"layer": "x", "population": n_x, "drawn": n_x, "confusion": False}
    # ⓢ 심은 사본(§35.36 ⑥) — qv_report.planted 를 같은 규칙으로 다시 지음 · 기반이 표본에 없으면 층 s 로 더함
    plant_rows = list(X.report.get("planted") or [])
    plant_units: list[I2.Unit] = []
    plant_mismatch = 0
    s_bases: list[str] = []
    for row in sorted(plant_rows, key=lambda r: str(r["plant_id"])):
        bid = str(row["base_id"])
        b = cand.get(bid)
        if b is None:
            plant_mismatch += 1
            continue
        cp = PL.make_copy(str(row["kind"]), b, fact=X.facts.get(str(b["fact_id"])), chunk_row=X.chunk_rows[str(b["unit"]["chunk_id"])],
                          source=shown_text(b), mode=S.mode)  # fmt: skip
        if cp is None or cp["id"] != row["plant_id"]:
            plant_mismatch += 1
            continue
        if evidence_leaky(b):
            not_shown["s"]["leak"] += 1
            continue
        u = I2.Unit(
            f"plant:{cp['id']}",
            "verify",
            "s",
            "s|planted",
            [str(cp["id"])],
            extra={"rec": cp, "plant": {"plant_id": cp["id"], "base_id": bid, "kind": row["kind"]}},
        )
        units.append(u)
        plant_units.append(u)
        if f"verify:{bid}" not in by_key and bid not in s_bases:
            s_bases.append(bid)
    for bid in sorted(s_bases):
        u = I2.Unit(f"verify:{bid}", "verify", "s", "s|extra", [bid], False, None)
        units.append(u)
        by_key[u.key] = u
    if s_bases:
        strata["s|extra"] = {
            "layer": "s",
            "population": len(s_bases),
            "drawn": len(s_bases),
            "confusion": False,
        }
    # 숨긴 번호 — 판 2 와 같은 규칙(접두 i·p·k·t · sha256("insp-id:<seed>:<열쇠>") 순)
    pre = {"verify": "i", "rationale": "i", "pair": "p", "chunk": "k", "probe": "t"}
    order: list[I2.Unit] = []
    for px in ("i", "p", "k", "t"):
        us = sorted(
            (u for u in units if pre[u.kind] == px),
            key=lambda u: (I.sha(f"insp-id:{S.seed}:{u.key}"), u.key),
        )
        width = max(3, len(str(len(us))))
        for i, u in enumerate(us, 1):
            u.insp_id = f"{px}{i:0{width}d}"
        order += us
    planted_keys = {u.key for u in plant_units}
    items_u = [u for u in order if u.kind in ("verify", "rationale")]
    rep_pool = [
        u for u in items_u if u.key not in planted_keys
    ]  # 사본은 반복 판독 밖(자기 일치는 자연 문항만)
    rep_n = I.n_repeat(len(rep_pool), S.repeat_share)
    rep = {
        u.key
        for u in sorted(rep_pool, key=lambda u: (I.sha(f"insp-r:{S.seed}:{u.key}"), u.key))[:rep_n]
    }
    sessions: list[dict[str, Any]] = []

    def add(kind: str, read: str, groups: list[list[str]], **extra: Any) -> list[dict[str, Any]]:
        out_ = []
        for g in groups:
            s_ = {
                "session": f"s{len(sessions) + 1:03d}",
                "kind": kind,
                "read": read,
                "items": g,
                **extra,
            }
            sessions.append(s_)
            out_.append(s_)
        return out_

    base_iid = {
        u.insp_id: by_key[f"verify:{u.extra['plant']['base_id']}"].insp_id
        for u in plant_units
        if f"verify:{u.extra['plant']['base_id']}" in by_key
    }
    for kind in ("verify", "rationale"):
        ks = [u for u in items_u if u.kind == kind]
        groups = I.split_sessions([u.insp_id for u in ks])
        if kind == "verify" and base_iid:
            groups = separate(groups, base_iid)
        add(kind, "first", groups)
        reps = sorted(
            (u for u in ks if u.key in rep),
            key=lambda u: (I.sha(f"insp-rs:{S.seed}:{u.key}"), u.key),
        )
        add(kind, "repeat", I.split_sessions([u.insp_id for u in reps]))
    add("pair", "first", I.split_sessions([u.insp_id for u in order if u.kind == "pair"]))
    k1 = add(
        "chunk_facts",
        "first",
        I.split_sessions([u.insp_id for u in order if u.kind == "chunk"], I2.CHUNK_SESSION_MAX_V2),
    )
    for s1 in k1:
        add("chunk_map", "map", [list(s1["items"])], facts_sessions=[s1["session"]])
    add("probe", "first", I.split_sessions([u.insp_id for u in order if u.kind == "probe"]))
    # 보이는 칸
    inputs: list[dict[str, Any]] = []
    for u in order:
        if u.kind in ("verify", "rationale"):
            c = u.extra.get("rec") or cand[u.ids[0]]
            base_c = cand[str(u.extra["plant"]["base_id"])] if "plant" in u.extra else c
            shown = I.shown_of(
                c,
                S.mode,
                u.kind,
                S.chunks[str(base_c["unit"]["chunk_id"])],
                S.evidence,
                u.extra.get("response") or ans.get(u.ids[0]),
            )
            inputs.append(
                {
                    "insp_id": u.insp_id,
                    "kind": u.kind,
                    "mode": S.mode,
                    "form": str(c["form"]),
                    **shown,
                }
            )
        elif u.kind == "probe":
            c = cand[u.ids[0]]
            inputs.append({"insp_id": u.insp_id, "kind": "probe", "mode": S.mode, "form": str(c["form"]), "rendered": QP.user_turn(c),
                           "answer": I.answer_text(c, S.mode), "evidence": shown_text(c)})  # fmt: skip
        elif u.kind == "pair":
            ca, cb = cand[u.ids[0]], cand[u.ids[1]]
            inputs.append({"insp_id": u.insp_id, "kind": "pair", "mode": S.mode,
                           "a": {"form": str(ca["form"]), "rendered": I.cpt_render(ca), "answer": I.answer_text(ca, S.mode)},
                           "b": {"form": str(cb["form"]), "rendered": I.cpt_render(cb), "answer": I.answer_text(cb, S.mode)},
                           "evidence": shown_text(ca)})  # fmt: skip
        else:
            ch = u.ids[0]
            inputs.append({"insp_id": u.insp_id, "kind": "chunk", "mode": S.mode, "evidence": S.chunks[ch],
                           "items": [{"no": n, "form": str(cand[r]["form"]), "rendered": I.cpt_render(cand[r]), "answer": I.answer_text(cand[r], S.mode)}
                                     for n, r in enumerate(u.extra["items"], 1)]})  # fmt: skip
    inp_by = {r["insp_id"]: r for r in inputs}
    briefs = {s_["session"]: brief(s_, [inp_by[i] for i in s_["items"]], S.mode) for s_ in sessions}
    not_sampled = {
        "verify_missing": verify_missing,
        "verify_dropped": dict(sorted(not_shown["b"].items())),
        "gen_dropped": dict(sorted(not_shown["c"].items())),
        "chunk_leak": {"by_source": {k: dict(sorted(v.items())) for k, v in sorted(chunk_leak.items())},
                       "rule": "판정자에게 보일 청크·근거 원문(글 전체·줄마다)을 같은 ndb-1·지문 목록으로 대조 — 적중·대조 불가는 그 원문을 쓰는 문항·쌍·청크를 시트에서 뺌(단위: 대조 건수)"},
        "pair_unmatched": pair_unmatched,
        "change": dict(sorted(not_shown["x"].items())),
        "answers_failed": dict(sorted(not_shown["rb"].items())),
        "planted": {"rebuild_mismatch": plant_mismatch, **dict(sorted(not_shown["s"].items()))},
    }  # fmt: skip
    reads = Counter(s_["read"] for s_ in sessions for _ in s_["items"])
    pids = sorted(str(u.extra["plant"]["plant_id"]) for u in plant_units)
    sheet = {
        "rule": RULE,
        "mode": S.mode,
        **S.head,
        **X.head,
        "params": {"insp_seed": S.seed, "accepted_share": S.accepted_share, "dropped_share": S.dropped_share, "min_per_stratum": S.min_per_stratum,
                   "repeat_share": S.repeat_share, "strata_by": S.strata_by, "axes_rule": RULE, "mass": mass,
                   **({"quality_from": X.quality_from} if X.quality_from else {})},
        "constants": constants(),
        "axes": {k: {"judged": list(axes_for(S.mode, k)[0]), "report_only": list(axes_for(S.mode, k)[1])}
                 for k in ("verify", "rationale") if any(u.kind == k for u in order)},
        "units": {k: list(QG_INSPECT_AXES_V3[k]) for k in ("pair", "chunk", "probe") if any(u.kind == k for u in order)},
        "strata": {k: strata[k] for k in sorted(strata)},
        "not_sampled": not_sampled,
        "items": [{"insp_id": u.insp_id, "kind": u.kind} for u in order],
        "sessions": sessions,
        "counts": {"sampled": len(order), "first_reads": reads["first"], "repeat_reads": reads["repeat"], "map_reads": reads["map"], "sessions": len(sessions),
                   "by_session_kind": {k: sum(1 for s_ in sessions if s_["kind"] == k) for k in I2.SESSION_KINDS_V2}},
        "change": change_sheet,
        "first_responses": first_sum,
        "planted_commit": I.sha(f"{S.seed}\n" + "\n".join(pids)) if plant_rows else None,
        "schema_sha256": I.sha(I.canon(schemas())),
        "sessions_sha256": {k: I.sha(v) for k, v in sorted(briefs.items())},
    }  # fmt: skip
    key_items = []
    for u in order:
        if u.key in planted_keys:
            continue  # 심은 사본은 열쇠에도 없음(반입이 시트를 다시 지어 앎)
        if u.kind in ("verify", "rationale"):
            cid = u.ids[0]
            c = cand[cid]
            vc = ver_checks(cid)
            if not vc and u.verifier is not None:  # 판 1·2 검증 run — 검증자 표지에서
                vc = {
                    V12_CHECK_NAMES[k]: v
                    for k, v in (u.verifier.get("checks") or {}).items()
                    if v is not None
                }
            row = {"insp_id": u.insp_id, "id": cid, "kind": u.kind, "layer": u.layer, "stratum": u.stratum, "confusion": u.confusion,
                   "verifier": u.verifier, "route": u.route, "unit_key": u.key,
                   "code_checks": dict(sorted((c.get("checks") or {}).items())), "verify_checks": dict(sorted(vc.items())),
                   "votes": dict(sorted(((outs.get(cid) or {}).get("votes") or {}).items())),
                   "change": sorted(u.extra.get("change") or [])}  # fmt: skip
            if u.layer == "rb":
                row["route_p1"], row["cause"] = u.extra["route_p1"], u.extra["cause"]
            if u.extra.get("quality"):  # quality_from base 시트만(그 밖 시트의 열쇠 바이트 그대로)
                row["quality"] = u.extra["quality"]
            key_items.append(row)
        elif u.kind == "pair":
            key_items.append(
                {
                    "insp_id": u.insp_id,
                    "ids": list(u.ids),
                    "kind": "pair",
                    "layer": "p",
                    "stratum": u.stratum,
                    "pair_from": u.extra["pair_from"],
                }
            )
        elif u.kind == "chunk":
            key_items.append({"insp_id": u.insp_id, "id": u.ids[0], "kind": "chunk", "layer": "k", "stratum": u.stratum, "source": u.extra["source"],
                              "items": list(u.extra["items"])})  # fmt: skip
        else:
            key_items.append(
                {
                    "insp_id": u.insp_id,
                    "id": u.ids[0],
                    "kind": "probe",
                    "layer": "t",
                    "stratum": u.stratum,
                }
            )
    hidden = {
        "planted": {u.insp_id: dict(u.extra["plant"]) for u in plant_units},
        "base_iid": base_iid,
    }
    return {
        "sheet": sheet,
        "key": {"rule": RULE, "items": key_items},
        "inputs": inputs,
        "sessions": briefs,
        "_hidden": hidden,
    }


def separate(groups: list[list[str]], base_iid: Mapping[str, str]) -> list[list[str]]:
    """사본과 기반이 같은 세션이면 사본을 다음 세션(돌아가며)의 첫 자리 문항과 맞바꿈 — 결정적 · 바꿀 곳이 없으면 그대로(반입이 「독립 아님」으로 셈)."""
    g = [list(x) for x in groups]
    where = {i: k for k, x in enumerate(g) for i in x}
    for p in sorted(base_iid):
        b = base_iid[p]
        if where.get(p) != where.get(b) or len(g) < 2:
            continue
        k = where[p]
        for step in range(1, len(g)):
            k2 = (k + step) % len(g)
            cand_ = next(
                (
                    x
                    for x in g[k2]
                    if x not in base_iid
                    and x != b
                    and base_iid.get(x) != b
                    and x not in base_iid.values()
                ),
                None,
            )
            if cand_ is None:
                continue
            i1, i2 = g[k].index(p), g[k2].index(cand_)
            g[k][i1], g[k2][i2] = cand_, p
            where[p], where[cand_] = k2, k
            break
    return g


# ═════════════════════════════ 반입(§35.36 ②②′⑤⑥ — 판 3 지표) ═════════════════════════════


def _w(strata: Mapping[str, Mapping[str, Any]], k: Mapping[str, Any]) -> Fraction:
    st = strata[k["stratum"]]
    return Fraction(st["population"], st["drawn"]) if st["drawn"] else Fraction(0)


def _r(x: Fraction | float | None) -> float | None:
    return None if x is None else round(float(x), 6)


def _div(a: Fraction | int, b: Fraction | int) -> float | None:
    return None if not b else _r(Fraction(a) / Fraction(b))


def _views(a: Fraction, b: Fraction, c: Fraction, d: Fraction) -> dict[str, Any]:
    """두 관점(§35.36 ② 3) — 결함 탐지(양성 = 결함) · 유효 출고(양성 = 정상). a 결함·걸림 · b 결함·통과(잘못 통과) · c 정상·걸림(잘못 버림) · d 정상·통과."""
    return {
        "defect_view": {
            "precision": _div(a, a + c),
            "recall": _div(a, a + b),
            "wrong_pass_share": _div(b, a + b),
        },
        "valid_view": {
            "precision": _div(d, b + d),
            "recall": _div(d, c + d),
            "wrong_drop_share": _div(c, c + d),
            "residual_defect": _div(b, b + d),
        },
    }


CELL_MEANING = {
    "a": "결함·걸림(옳게 막음)",
    "b": "결함·통과(잘못 통과)",
    "c": "정상·걸림(잘못 버림)",
    "d": "정상·통과(옳게 냄)",
}
POSITIVE = {
    "defect_view": "양성 = 결함(결함 탐지 관점)",
    "valid_view": "양성 = 정상·유효(유효 출고 관점)",
}


def first_table(counts: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """첫 보고 표(장부 D2-1285 ①) — 네 칸마다 뜻 · 표본 값 · 원천 층 가중 값을 나란히 · 두 관점의 양성 뜻."""
    return {"positive": dict(POSITIVE),
            "rows": [{"cell": k, "meaning": CELL_MEANING[k], "sample": (counts.get("sample") or {}).get(k), "weighted": (counts.get("weighted") or {}).get(k)}
                     for k in "abcd"],
            "weight_rule": "가중 = 층(원천·사유) 모집단 ÷ 추출 수 — 표본 값과 가중 값을 섞어 읽지 않음"}  # fmt: skip


def _cells(
    rows: Sequence[tuple[bool, bool, Fraction]],
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    a = b = c = d = Fraction(0)
    for defect, flagged, w in rows:
        if defect and flagged:
            a += w
        elif defect:
            b += w
        elif flagged:
            c += w
        else:
            d += w
    return a, b, c, d


def confusion2(rows: Sequence[tuple[bool, bool, Fraction]]) -> dict[str, Any]:
    """가중·표본 네 칸과 두 관점(같은 네 칸에서 잘못 통과 수·잘못 버림 수를 모두 복원)."""
    wa, wb, wc, wd = _cells(rows)
    sa, sb, sc, sd = _cells([(x, y, Fraction(1)) for x, y, _w_ in rows])
    return {
        "n": len(rows),
        "counts": {
            "weighted": {"a": _r(wa), "b": _r(wb), "c": _r(wc), "d": _r(wd)},
            "sample": {"a": int(sa), "b": int(sb), "c": int(sc), "d": int(sd)},
        },
        "weighted": _views(wa, wb, wc, wd),
        "sample": _views(sa, sb, sc, sd),
    }


def _target(targets: Mapping[str, Any] | None, mode: str) -> dict[str, Any]:
    t = (targets or {}).get(mode) or {}
    return {"residual_max": t.get("residual_max")}


def residual_alarm(view: Mapping[str, Any], t: Mapping[str, Any]) -> dict[str, Any] | None:
    """사람 결정 D2-1283 ① — 판정자 기준 잔존 결함률(통과 가운데 결함 · 원천 층 가중 추정)이 용도 경보선을 넘으면 경보(관문 아님).
    잘못 버림은 목표 없이 출고 재현율·비용으로만 보고. 경보선이 없으면 None."""
    mx = t.get("residual_max")
    if mx is None:
        return None
    r = view.get("residual_defect")
    return {"residual_defect": r, "residual_max": mx, "alarm": None if r is None else bool(r > mx),
            "rule": "잔존 결함률(가중) > 경보선 → 경보 · 잔존 결함률을 셀 수 없으면(통과 판독 0) null"}  # fmt: skip


def exact_lower(k: int, n: int, alpha: float = 0.05) -> float | None:
    """단측 (1 − α) 정확 이항(Clopper-Pearson) 하한 — P(X ≥ k | n, p) = α 인 p(k = 0 이면 0 · n = 0 이면 None). 이분 탐색(결정적)."""
    if n <= 0:
        return None
    if k <= 0:
        return 0.0
    from math import comb  # noqa: PLC0415

    def tail(p: float) -> float:
        return sum(comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(k, n + 1))

    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if tail(mid) > alpha:
            hi = mid
        else:
            lo = mid
    return round(lo, 6)


def _check_value(k: Mapping[str, Any], chk: str) -> str | None:
    v = (
        (k.get("verify_checks") or {}).get(chk)
        if chk.startswith("qv.")
        else (k.get("code_checks") or {}).get(chk)
    )
    return v if v in ("pass", "fail") else None


def by_check(first: Mapping[str, Mapping[str, Any]], kitem: Mapping[str, Mapping[str, Any]], strata: Mapping[str, Any], mode: str,
             authority: Mapping[str, str]) -> dict[str, Any]:  # fmt: skip
    """검사 단위 혼동행렬(§35.36 ② 4 · QV_AXIS_MAP_V2) — 층 ⓐⓑⓒ 첫 판독 · 층 가중. 걸림 = 그 검사 fail(권한 탈락 · 보고만 적중 둘 다)."""
    names: set[str] = set()
    for k in kitem.values():
        names |= set(k.get("code_checks") or {}) | set(k.get("verify_checks") or {})
    out: dict[str, Any] = {}
    for chk in sorted(names):
        if chk not in QV_AXIS_MAP_V2 or QV_AXIS_MAP_V2[chk] is None:
            continue
        ax = QV_AXIS_MAP_V2[chk]
        ax = ("answer_correct" if mode == "cpt" else "answer_unique") if ax == "uniq" else ax
        rows: list[tuple[bool, bool, Fraction]] = []
        codes: Counter[str] = Counter()
        for i, v in first.items():
            k = kitem.get(i)
            if k is None or k.get("layer") not in ("a", "b", "c") or k.get("kind") != "verify":
                continue
            cv = _check_value(k, chk)
            lab = (v["axes"].get(ax) or {}).get("label")
            if cv is None or lab not in ("pass", "fail"):
                continue
            rows.append((lab == "fail", cv == "fail", _w(strata, k)))
            if lab == "fail" and (v.get("codes") or {}).get(ax):
                codes[str(v["codes"][ax])] += 1
        cm = confusion2(rows)
        out[chk] = {"axis": ax, "authority": authority.get(chk), **cm, "hits": cm["counts"]["sample"]["a"] + cm["counts"]["sample"]["c"],
                    "defect_codes": dict(sorted(codes.items())) or None}  # fmt: skip
    return out


def sensitivity(hidden: Mapping[str, Any], first: Mapping[str, Mapping[str, Any]], first_session: Mapping[str, str],
                report_planted: Sequence[Mapping[str, Any]], mode: str) -> dict[str, Any]:  # fmt: skip
    """심은 결함 민감도(§35.36 ⑥ 5 · 리뷰 101120Z ③) — 판정자 행: 분모 = 판독된 사본 가운데 기반 문항이 판정자 정상(첫 판독 합격)이고 기반을 다른 세션에서
    독립 판독한 것만 · 코드·검증 행: qv_report.planted 전부(별도 분모) · 감사자 행: 이 반입 밖(null)."""
    planted = hidden.get("planted") or {}
    base_iid = hidden.get("base_iid") or {}
    kinds = PL.kinds_for(mode)
    by: dict[str, dict[str, Any]] = {k: {"planted": 0, "judged": 0, "base_judged": 0, "base_normal": 0, "independent": 0, "effective": 0, "detected": 0}
                                     for k in kinds}  # fmt: skip
    for iid, pl in sorted(planted.items()):
        kind = str(pl["kind"])
        d = by.setdefault(
            kind,
            {
                "planted": 0,
                "judged": 0,
                "base_judged": 0,
                "base_normal": 0,
                "independent": 0,
                "effective": 0,
                "detected": 0,
            },
        )
        d["planted"] += 1
        ax = PL.QV_PLANT_V1[kind]["axis"]
        lab = ((first.get(iid) or {}).get("axes", {}).get(ax) or {}).get("label")
        judged = lab in ("pass", "fail")
        d["judged"] += int(judged)
        b = base_iid.get(iid)
        bres = (first.get(b) or {}).get("result") if b else None
        d["base_judged"] += int(bres in ("pass", "fail"))
        normal = bres == "pass"
        d["base_normal"] += int(normal)
        indep = (
            bool(b)
            and first_session.get(iid) is not None
            and first_session.get(b) is not None
            and first_session.get(iid) != first_session.get(b)
        )
        d["independent"] += int(indep)
        if judged and normal and indep:
            d["effective"] += 1
            d["detected"] += int(lab == "fail")
    for d in by.values():
        d["missed"] = d["effective"] - d["detected"]
        d["rate"] = _div(d["detected"], d["effective"])
    eff = sum(d["effective"] for d in by.values())
    det = sum(d["detected"] for d in by.values())
    code_row: dict[str, Any] = {}
    ver_row: dict[str, Any] = {}
    for k in kinds:
        rs = [r for r in report_planted if r.get("kind") == k]
        cc = PL.QV_PLANT_V1[k]["code"]
        code_row[k] = {"planted": len(rs), "detected": sum(1 for r in rs if (r["detected"]["code"] or {}).get(cc) == "fail"),
                       "skipped": sum(1 for r in rs if (r["detected"]["code"] or {}).get(cc) == "skip")}  # fmt: skip
        ver_row[k] = {
            "planted": len(rs),
            "detected": sum(1 for r in rs if r["detected"].get("disposition") == "dropped"),
        }
    return {
        "rule": PL.RULE,
        "rows": {
            "inspector": {"by_kind": by, "effective": eff, "detected": det, "rate": _div(det, eff), "lower95": exact_lower(det, eff),
                          "denominator_rule": "판독된 사본 ∧ 기반 문항 첫 판독 합격 ∧ 기반과 다른 세션(독립 판독) — 유효 분모 0 이면 rate null"},
            "code": {"by_kind": code_row, "denominator_rule": "qv_report.planted 전부(그 종류의 코드 검사 fail = 탐지 · skip = 다시 셈 불가)"},
            "verifier": {"by_kind": ver_row, "denominator_rule": "qv_report.planted 전부(처분 탈락 = 탐지)"},
            "auditors": {"auditor_1": None, "auditor_2": None, "why": "35.16 D 층 감사 결과는 이 반입이 받지 않음 — 감사 산출의 행(별도 분모)"},
        },
        "natural_rows_separate": "자연 문항 정렬(filter_quality · self_agreement)·승인 감사 잔존 오류(35.16 A)와 섞지 않음",
    }  # fmt: skip


def grade_of(sens: Mapping[str, Any], sens_min: float | None) -> tuple[str, str]:
    """사람 결정 D2-1283 ② — 분모 = 판독된 사본 ∧ 기반 문항 판정자 정상 ∧ 기반 독립 판독(리뷰 101120Z ③).
    유효 분모 0 · 사본 없음 · 기준 null → UNDECIDED · 관측 탐지율 < 기준 → LOW(경보) · 단측 95% 정확 이항 하한 ≥ 기준 → MEASURED(「기준 충족」) ·
    그 밖(관측은 기준 이상이나 하한 미달) → UNDECIDED(같은 판정판 누적 — insp-tally 에서 판정)."""
    ins = sens["rows"]["inspector"]
    if not any(d["planted"] for d in ins["by_kind"].values()):
        return "UNDECIDED", "심은 결함이 시트에 없음"
    if not ins["effective"]:
        return (
            "UNDECIDED",
            "유효 분모 0 — 기반 문항이 판정자 정상이고 독립 판독인 사본이 없음(리뷰 101120Z ③ · D2-1283 ②)",
        )
    if sens_min is None:
        return "UNDECIDED", "탐지율 기준 없음(sensitivity_min null)"
    rate, lb = ins["rate"], ins["lower95"]
    if rate is not None and rate < sens_min:
        return (
            "LOW",
            f"경보 — 관측 탐지율 {rate} < 기준 {sens_min}(유효 {ins['effective']}) · 권한 변경 근거로 쓰지 않음(지시서·잣대 고침 재료)",
        )
    if lb is not None and lb >= sens_min:
        return (
            "MEASURED",
            f"기준 충족 — 단측 95% 정확 이항 하한 {lb} ≥ {sens_min}(탐지 {ins['detected']}/{ins['effective']}) · 사람 승인을 대신하지 않음",
        )
    return (
        "UNDECIDED",
        f"관측 탐지율 {rate} ≥ 기준이나 하한 {lb} < {sens_min} — 같은 판정판 누적(insp-tally)에서 판정",
    )


def _metrics_of(rows: Sequence[tuple[bool, bool, bool, Fraction]]) -> dict[str, float | None]:
    """rows = (결함, 기존판 걸림, 변형 걸림, 가중) → 두 판의 네 지표."""
    out: dict[str, float | None] = {}
    for tag, idx in (("base", 1), ("v", 2)):
        a, b, c, d = _cells([(r[0], r[idx], r[3]) for r in rows])
        vw = _views(a, b, c, d)
        out[f"{tag}.defect_precision"] = vw["defect_view"]["precision"]
        out[f"{tag}.defect_recall"] = vw["defect_view"]["recall"]
        out[f"{tag}.valid_precision"] = vw["valid_view"]["precision"]
        out[f"{tag}.valid_recall"] = vw["valid_view"]["recall"]
    return out


METRICS4 = ("defect_precision", "defect_recall", "valid_precision", "valid_recall")


def _delta(m: Mapping[str, float | None]) -> dict[str, float | None]:
    return {
        k: (
            None
            if m[f"v.{k}"] is None or m[f"base.{k}"] is None
            else round(float(m[f"v.{k}"]) - float(m[f"base.{k}"]), 6)
        )
        for k in METRICS4
    }


def change_of(
    sh: Mapping[str, Any],
    kitem: Mapping[str, Mapping[str, Any]],
    first: Mapping[str, Mapping[str, Any]],
    seed: int,
) -> dict[str, Any] | None:
    """짝 대조(§35.36 ②′ · D2-1276 (나) · 리뷰 101120Z ②) — 변형마다 칸 판독 · 새 보류 결함 몫 · 새 통과 정상 몫 · 뒤바뀜 몫 · 두 관점 지표의 판 사이 차이
    (같은 칸 가중 표본 위 — 신규 − 기존)와 칸 안 복원 추출 부트스트랩 구간 · 기존판 반복(rerun)의 같은 차이 = 잡음 폭 · 채택 조건 넷(판단 아님 — 사람·조율자 재료)."""
    ch = sh.get("change")
    if not ch:
        return None
    pop = ch["variants"]
    members: dict[str, dict[str, list[str]]] = {v: {c: [] for c in CHANGE_CELLS} for v in pop}
    for iid, k in kitem.items():
        for v, c in k.get("change") or []:
            members[v][c].append(iid)
    res: dict[str, Any] = {}
    boots: dict[str, dict[str, tuple[float, float] | None]] = {}
    for v in sorted(pop):
        cells: dict[str, Any] = {}
        judged_by: dict[str, list[tuple[bool, bool, bool]]] = {}
        for c in CHANGE_CELLS:
            jj = [
                i
                for i in sorted(members[v][c])
                if (first.get(i) or {}).get("result") in ("pass", "fail")
            ]
            base_flag = c in ("new_pass", "both_drop")
            v_flag = c in ("new_hold", "both_drop")
            judged_by[c] = [(first[i]["result"] == "fail", base_flag, v_flag) for i in jj]
            cells[c] = {**pop[v]["cells"][c], "judged": len(jj), "defect": sum(1 for i in jj if first[i]["result"] == "fail"),
                        "ok": sum(1 for i in jj if first[i]["result"] == "pass")}  # fmt: skip

        def rows_of(
            sample: Mapping[str, Sequence[tuple[bool, bool, bool]]], cells_=cells
        ) -> list[tuple[bool, bool, bool, Fraction]]:
            out_: list[tuple[bool, bool, bool, Fraction]] = []
            for c in CHANGE_CELLS:
                xs = sample[c]
                if not xs:
                    continue
                w = Fraction(cells_[c]["population"], len(xs))
                out_ += [(a, b, d, w) for a, b, d in xs]
            return out_

        point = _metrics_of(rows_of(judged_by))
        rnd = random.Random(f"qg-insp-3:boot:{seed}:{v}")
        draws: dict[str, list[float]] = {k: [] for k in METRICS4}
        for _ in range(BOOT_B):
            smp = {
                c: [xs[rnd.randrange(len(xs))] for _j in range(len(xs))] if xs else []
                for c, xs in judged_by.items()
            }
            dd = _delta(_metrics_of(rows_of(smp)))
            for k in METRICS4:
                if dd[k] is not None:
                    draws[k].append(dd[k])
        ci: dict[str, tuple[float, float] | None] = {}
        for k in METRICS4:
            xs = sorted(draws[k])
            ci[k] = (
                (
                    round(xs[int(BOOT_Q[0] * (len(xs) - 1))], 6),
                    round(xs[int(BOOT_Q[1] * (len(xs) - 1) + 0.5)], 6),
                )
                if len(xs) >= 20
                else None
            )
        boots[v] = ci
        nh, np_ = cells["new_hold"], cells["new_pass"]
        total = sum(pop[v]["cells"][c]["population"] for c in CHANGE_CELLS)
        res[v] = {
            "cells": cells,
            "new_hold": {"n": nh["population"], "judged": nh["judged"], "defect": nh["defect"], "defect_share": _div(nh["defect"], nh["judged"])},
            "new_pass": {"n": np_["population"], "judged": np_["judged"], "ok": np_["ok"], "ok_share": _div(np_["ok"], np_["judged"])},
            "flip_share": _div(nh["population"] + np_["population"], total),
            "metrics": {"base": {k: point[f"base.{k}"] for k in METRICS4}, "variant": {k: point[f"v.{k}"] for k in METRICS4}},
            "delta": {k: {"point": _delta(point)[k], "ci95": list(ci[k]) if ci[k] else None} for k in METRICS4},
        }  # fmt: skip
    noise = boots.get("rerun")
    for v, r in res.items():
        if v == "rerun":
            r["role"] = "잡음 폭(기존판 × 기존판 반복 — 씨앗만 다름)"
            continue
        out_: dict[str, bool | None] = {}
        for k in METRICS4:
            a, b = boots[v].get(k), (noise or {}).get(k)
            out_[k] = None if a is None or b is None else bool(a[0] > b[1] or a[1] < b[0])
        r["outside_noise"] = out_
        r["rerun_flip"] = res["rerun"]["flip_share"] if "rerun" in res else None
        prec = r["metrics"]["variant"]["defect_precision"]
        cond = {
            "precision_ge_min": None if prec is None else prec >= CHANGE_MIN,
            "new_hold_defect_ge_min": None if r["new_hold"]["defect_share"] is None else r["new_hold"]["defect_share"] >= CHANGE_MIN,
            "new_pass_ok_ge_min": (True if r["new_pass"]["n"] == 0 else (None if r["new_pass"]["ok_share"] is None else r["new_pass"]["ok_share"] >= CHANGE_MIN)),
            "outside_noise_valid_precision": out_["valid_precision"],
        }  # fmt: skip
        r["adopt"] = {"conditions": cond, "ok": all(x is True for x in cond.values()),
                      "rule": "넷 가운데 하나라도 못 갖추면(거짓·미측정) 채택하지 않음(§35.36 ②′ 5 · D2-1276 (나)) — 제안일 뿐 설정을 바꾸지 않음"}  # fmt: skip
    return {"base_report": ch["base_report"], "rerun_report": ch["rerun_report"], "new_report": ch["new_report"], "population": ch["population"],
            "variants": res}  # fmt: skip


def qanswer_filter(first: Mapping[str, Mapping[str, Any]], kitem: Mapping[str, Mapping[str, Any]], strata: Mapping[str, Any],
                   sh: Mapping[str, Any]) -> dict[str, Any] | None:  # fmt: skip
    """§35.36 ⑤ — 같은 1차 응답 모집단의 거름 전·후 결함률(리뷰 101120Z ④ — 생성 판정 탈락 층 포함) · 주장 대조·생성 판정의 두 관점 · 경로별."""
    fs = sh.get("first_responses")
    rows_r = [
        (i, k)
        for i, k in kitem.items()
        if k.get("layer") == "r" and i in first and first[i]["result"] in ("pass", "fail")
    ]
    rows_b = [
        (i, k)
        for i, k in kitem.items()
        if k.get("layer") == "rb" and i in first and first[i]["result"] in ("pass", "fail")
    ]
    if fs is None and not rows_r:
        return None

    def share(rs: Sequence[tuple[str, Mapping[str, Any]]]) -> dict[str, Any]:
        num = den = Fraction(0)
        for i, k in rs:
            w = _w(strata, k)
            den += w
            num += w * int(first[i]["result"] == "fail")
        return {
            "judged": len(rs),
            "defect_share_weighted": _div(num, den),
            "defect_share_sample": _div(
                sum(1 for i, _k in rs if first[i]["result"] == "fail"), len(rs)
            ),
        }

    tc = [(i, k) for i, k in rows_r if k.get("route") == "teacher_correct"]
    by_route = {
        r: share([(i, k) for i, k in rows_r if k.get("route") == r])
        for r in ("teacher_correct", "rewritten_with_answer")
    }
    claim_rows = [(first[i]["result"] == "fail", False, _w(strata, k)) for i, k in tc] + \
                 [(first[i]["result"] == "fail", True, _w(strata, k)) for i, k in rows_b if k.get("route_p1") == "claim_failed"]  # fmt: skip
    gen_rows = [(first[i]["result"] == "fail", False, _w(strata, k)) for i, k in tc] + \
               [(first[i]["result"] == "fail", k.get("route_p1") == "gen_failed", _w(strata, k)) for i, k in rows_b]  # fmt: skip
    uns = [
        (i, k)
        for i, k in rows_b
        if k.get("route_p1") == "claim_failed" and k.get("cause") == "claim_unsupported"
    ]
    uns_ok = [
        i
        for i, _k in uns
        if ((first[i]["axes"].get("unsupported_assertion") or {}).get("label")) == "pass"
    ]
    return {
        "first_responses": fs,
        "before": {**share(tc + rows_b), "population": "1차 응답 전체 = 1차 채택(teacher_correct — 층 r) + 1차 생성 판정 탈락 + 1차 주장 대조 탈락(층 rb) · 주장 대조 결측은 뺌"},
        "after": {**share(rows_r), "population": "채택 응답(층 r — 두 경로)"},
        "after_teacher_correct": share(tc),
        "by_route": by_route,
        "claim_filter": {"population": "1차 채택(teacher_correct) + 1차 주장 대조 탈락 — 걸림 = 주장 대조 탈락", **confusion2(claim_rows)},
        "gen_filter": {"population": "1차 응답 전체 — 걸림 = 1차 생성 판정 탈락", **confusion2(gen_rows)},
        "decisive_claims": {"auditor_listed": None, "extractor_hit": None, "missed": None, "status": "not_run",
                            "why": "독립 감사자가 먼저 적은 결정적 주장·예외 목록 대비 주장 추출기 적중(장부 D2-1285 ③ — 자리만 · 처분 권한 없음 · 감사 입력이 생기는 다음 회차)"},
        "unsupported_but_ok": {"claim_unsupported_judged": len(uns), "inspector_pass": len(uns_ok), "share": _div(len(uns_ok), len(uns)),
                               "why": "주장 대조가 「근거 없음」으로 버린 응답 가운데 판정자가 unsupported_assertion pass(원문에 없지만 옳은 일반 지식)로 본 몫"},
        "note": "자기 재작성 경로의 결함률(25.5% ㉠)과는 문항 모집단이 달라 짝 비교가 아님 — 참고 병기만(§35.36 ⑤ 3 ⓐ)",
    }  # fmt: skip


def build_inspection(judge: Mapping[str, Any], sheet_cid: str, got: Mapping[str, Any], files: Sequence[tuple[str, str, bytes]], hidden: Mapping[str, Any],
                     report_planted: Sequence[Mapping[str, Any]], *, sensitivity_min: float | None, targets: Mapping[str, Any] | None) -> dict[str, Any]:  # fmt: skip
    """판 3 반입 → {doc, items, copies}. 판 1·2 칸은 자연 문항(층 a·b·c·r)과 판 2 단위로 그 판 지표 함수가 셈(이름·뜻 그대로) · 판 3 칸을 더함."""
    sh, key = got["sheet"], got["key"]
    mode = str(sh["mode"])
    shown = {r["insp_id"]: r for r in got["inputs"]}
    kitem = {k["insp_id"]: k for k in key["items"]}
    planted = hidden.get("planted") or {}
    sess = {s["session"]: s for s in sh["sessions"]}
    reads: dict[tuple[str, str], dict[str, Any]] = {}
    unit_reads: dict[tuple[str, str], dict[str, Any]] = {}
    flist = []
    copies: dict[str, bytes] = {}
    docs: dict[str, tuple[str, str, dict[str, Any]]] = {}
    for path, sha, b in files:
        doc = I.parse_file(b.decode("utf-8"))
        sid, read = I.file_session(doc)
        docs[sid] = (path, sha, doc)
        copies[f"{sid}.json"] = b
        flist.append(
            {
                "name": path,
                "copy": f"judgements/{sid}.json",
                "sha256": sha,
                "session": sid,
                "read": read,
                "items": len(doc["items"]),
            }
        )
    facts_of: dict[str, tuple[dict[str, Any], str]] = {}
    for sid, (_path, sha, doc) in sorted(docs.items()):
        s = sess[sid]
        kind = str(s["kind"])
        for it in doc["items"]:
            iid = str(it["insp_id"])
            if kind in ("verify", "rationale"):
                judged, ro = axes_for(mode, kind)
                reads[(iid, s["read"])] = I2.judge_item(it, judged, ro, shown[iid])
            elif kind == "pair":
                unit_reads[(iid, "pair")] = I2.judge_pair(it, shown[iid])
            elif kind == "chunk_facts":
                r = I2.judge_facts(it, str(shown[iid]["evidence"]))
                unit_reads[(iid, "facts")] = r
                facts_of[iid] = (r, sha)
            elif kind == "probe":
                unit_reads[(iid, "probe")] = I2.judge_probe(it, shown[iid])
    for sid, (_path, _sha, doc) in sorted(docs.items()):
        if sess[sid]["kind"] != "chunk_map":
            continue
        for it in doc["items"]:
            iid = str(it["insp_id"])
            fx = facts_of.get(iid)
            unit_reads[(iid, "map")] = I2.judge_map(
                it, fx[0] if fx else None, fx[1] if fx else None, len(kitem[iid]["items"])
            )
    # 판 1 지표 — 자연 문항(층 a·b·c·r)만(사본·짝 대조 층 x·기반 층 s·응답 탈락 층 rb 는 각자 칸에서)
    base_keys = [
        k
        for k in key["items"]
        if k["kind"] in ("verify", "rationale") and k["layer"] in ("a", "b", "c", "r")
    ]
    bk = {k["insp_id"] for k in base_keys}
    base_sessions = [
        {**s, "items": [i for i in s["items"] if i in bk]}
        for s in sh["sessions"]
        if s["kind"] in ("verify", "rationale")
    ]
    base_sessions = [s for s in base_sessions if s["items"]]
    met = I.metrics({**sh, "sessions": base_sessions}, {**key, "items": base_keys}, reads)
    first_all = {i: reads[(i, "first")] for s in sh["sessions"] if s["kind"] in ("verify", "rationale") and s["read"] == "first" for i in s["items"]
                 if (i, "first") in reads}  # fmt: skip
    first_base = {i: v for i, v in first_all.items() if i in bk}
    met.update(I2.v2_metrics(sh, key, first_base, unit_reads))
    first_session = {
        i: s["session"] for s in sh["sessions"] if s["read"] == "first" for i in s["items"]
    }
    strata = sh["strata"]
    # 두 관점(§35.36 ② 3) — 혼동행렬 모집단 = 층 ⓐ + 층 ⓑ 품질 탈락(첫 판독 · 미결 제외) · 끝단 값 = 생성 단계 탈락층 정상 몫을 잘못 버림에 더함
    conf = [
        (i, kitem[i])
        for i in sorted(first_base)
        if kitem[i]["confusion"] and first_base[i]["result"] in ("pass", "fail")
    ]
    rows = [
        (
            first_base[i]["result"] == "fail",
            (k["verifier"] or {}).get("disposition") == "dropped",
            _w(strata, k),
        )
        for i, k in conf
    ]
    fq = confusion2(rows)
    a, b, c, d = _cells(rows)
    gen_ok = Fraction(0)
    for t in (met["gen_filter"]["by_reason"] or {}).values():
        dd = t["pass"] + t["fail"]
        if dd:
            gen_ok += Fraction(t["pass"], dd) * t["population"]
    tg = _target(targets, mode)
    vv = fq["weighted"]["valid_view"]
    filter_quality = {
        "mode": mode, **fq,
        "end_to_end": {"wrong_drop_added": _r(gen_ok), "valid_view": {"recall": _div(d, c + gen_ok + d), "wrong_drop_share": _div(c + gen_ok, c + gen_ok + d)},
                       "rule": "생성 단계 탈락층(ⓒ)의 판정자 정상 몫을 층 모집단으로 가중해 잘못 버림(c)에 더함 — 코드 거름의 잘못 버림까지"},
        "targets": tg, "alarm": residual_alarm(vv, tg), "first_table": first_table(fq["counts"]),
        "note": "품질 보고는 판정자 기준(§35.36 ① 1) — 검증 통과율을 품질로 보고하지 않음",
    }  # fmt: skip
    authority = dict(sh.get("authority") or {})
    sens = sensitivity(hidden, first_all, first_session, report_planted, mode)
    grade, why = grade_of(sens, sensitivity_min)
    items = []
    for s in sh["sessions"]:
        for iid in s["items"]:
            if iid in planted:
                pl = planted[iid]
                row: dict[str, Any] = {
                    "insp_id": iid,
                    "id": pl["plant_id"],
                    "kind": "verify",
                    "layer": "s",
                    "stratum": "s|planted",
                    "session": s["session"],
                    "read": s["read"],
                }
            else:
                k = kitem[iid]
                row = {
                    "insp_id": iid,
                    "id": k.get("id"),
                    "kind": k["kind"],
                    "layer": k["layer"],
                    "stratum": k["stratum"],
                    "session": s["session"],
                    "read": s["read"],
                }
                if "ids" in k:
                    row["ids"] = list(k["ids"])
            kind = str(s["kind"])
            r = (reads.get((iid, s["read"])) if kind in ("verify", "rationale")
                 else unit_reads.get((iid, {"pair": "pair", "chunk_facts": "facts", "chunk_map": "map", "probe": "probe"}[kind])))  # fmt: skip
            row["status"] = "judged" if r else "unreviewed"
            if r and kind in ("verify", "rationale"):
                row.update(result=r["result"], axes=r["axes"], reason=r["reason"], codes=r["codes"])
            elif r:
                row["unit"] = {k_: v for k_, v in r.items() if k_ != "reason"}
            items.append(row)
    items.sort(key=lambda x: (x["insp_id"], x["read"]))
    qk = [k for k in key["items"] if k.get("quality")]
    quality = quality_base(qk, first_all, strata, kitem, unit_reads, mode) if qk else None
    doc = {
        "rule": RULE, "grade": grade, "grade_why": why,
        "mode": mode, "sheet_content_id": sheet_cid, "target_content_id": sh.get("target_content_id"), "answers_content_id": sh.get("answers_content_id"),
        "verify_pack": sh.get("verify_pack"), "endpoint_model": sh.get("endpoint_model"),
        "judge": dict(judge), "files": sorted(flist, key=lambda x: (x["session"], x["name"])), **met,
        "filter_quality": filter_quality,
        "by_check": by_check(first_base, kitem, strata, mode, authority),
        "sensitivity": sens,
        "change": change_of(sh, kitem, first_all, int(sh["params"]["insp_seed"])),
        "qanswer_filter": qanswer_filter(first_all, kitem, strata, sh),
        "reward_check": ({"key_error": None, "wrong_rewarded": None, "equiv_rejected": None, "swap_pairs": None, "format_only_wrong": None, "status": "not_run",
                          "why": "RL 운영 보상기 시험 칸(장부 D2-1285 ④ — 정답키 오류 · 틀린 답 보상 · 동치 답 거부 세 분자 + 보기 위치 교환 짝 · 형식만 맞는 오답) — 운영 보상 함수 사본이 생기는 RL 회차에서 채움"}
                         if mode == "rl" else None),
        "params": {"sensitivity_min": sensitivity_min, "filter_targets": targets},
    }  # fmt: skip
    if quality is not None:  # quality_from base 시트의 반입만(그 밖 반입 바이트 그대로)
        doc["quality_base"] = quality
    return {"doc": doc, "items": items, "copies": copies}


QUALITY_RULE = "qg-insp-q-1"


def quality_base(qk: Sequence[Mapping[str, Any]], first: Mapping[str, Mapping[str, Any]], strata: Mapping[str, Mapping[str, Any]],
                 kitem: Mapping[str, Mapping[str, Any]], unit_reads: Mapping[tuple[str, str], Mapping[str, Any]], mode: str) -> dict[str, Any]:  # fmt: skip
    """판 2 품질 표본(층 ⓠ — 기존판 실제 채택 집합) 축별 결함 몫(ⓠ1·ⓠ3 재료) · 청크 층 대응 없는 문항 몫(ⓠ2 — 분모 = 같은 청크의 기존판 채택 문항).
    표본 = 첫 판독(재사용 포함) · 가중 = 층 모집단 ÷ 뽑은 수(원천 층 추정) · 미결·결측 축은 분모 밖."""
    judged, _ro = axes_for(mode, "verify")
    rows: dict[str, dict[str, Fraction]] = {}
    n = Fraction(0)
    used = 0
    fail_any = Fraction(0)
    for k in qk:
        r = first.get(k["insp_id"])
        if r is None or r["result"] not in ("pass", "fail"):
            continue
        st = strata[str(k["quality"])]
        w = Fraction(int(st["population"]), int(st["drawn"])) if st.get("drawn") else Fraction(0)
        used += 1
        n += w
        fail_any += w * (r["result"] == "fail")
        for ax in judged:
            cell = (r.get("axes") or {}).get(ax) or {}
            lab = cell.get("label")
            if lab not in ("pass", "fail"):
                continue
            x = rows.setdefault(ax, {"judged": Fraction(0), "fail": Fraction(0), "n": Fraction(0), "k": Fraction(0)})
            x["judged"] += w
            x["fail"] += w * (lab == "fail")
            x["n"] += 1
            x["k"] += lab == "fail"
    by_axis = {ax: {"sample": {"judged": int(x["n"]), "fail": int(x["k"]), "fail_share": _div(x["k"], x["n"])},
                    "weighted": {"fail_share": _div(x["fail"], x["judged"])}} for ax, x in sorted(rows.items())}  # fmt: skip
    items = unmapped = 0
    for kk in kitem.values():
        if kk["kind"] != "chunk":
            continue
        f1, f2 = unit_reads.get((kk["insp_id"], "facts")), unit_reads.get((kk["insp_id"], "map"))
        if f1 is None or f1["missing"] or f2 is None or f2["missing"]:
            continue
        items += len(f2["map"])
        unmapped += sum(1 for m in f2["map"] if m["fact_no"] == "none")
    q_strata = {s: {k_: v[k_] for k_ in ("population", "drawn", "reused", "added") if k_ in v} for s, v in sorted(strata.items()) if v.get("layer") == "q"}
    return {"rule": QUALITY_RULE, "strata": q_strata, "sampled": len(qk), "judged": used,
            "overall_fail_share": {"weighted": _div(fail_any, n)},
            "by_axis": by_axis,
            "q3_axes": {"axes": ["question_determinate", "scope_kept", "language"],
                        "sample_fail_share_sum": _r(sum(Fraction(str(by_axis[a]["sample"]["fail_share"])) for a in ("question_determinate", "scope_kept", "language")
                                                        if a in by_axis and by_axis[a]["sample"]["fail_share"] is not None))},
            "unmapped": {"items": items, "unmapped": unmapped, "share": _div(unmapped, items),
                         "rule": "청크 층 ⓚ2 대응 판독(빠짐 없는 청크)의 문항 줄 — 문항 = 같은 청크의 기존판 채택 문항(시트 quality_from base)"},
            "rule_text": "표본 = 기존판(compare_report[0]) 실제 채택 집합을 층 ⓐ 와 같은 규칙으로 뽑은 층 ⓠ(다른 층과 겹치는 문항은 첫 판독 재사용) · ⓠ1 = by_axis.answer_correct · "
                         "ⓠ3 = question_determinate · scope_kept · language 결함 몫 합(closed_book_named 하위 코드 A2 는 보고만) · ⓠ2 = unmapped.share"}  # fmt: skip
