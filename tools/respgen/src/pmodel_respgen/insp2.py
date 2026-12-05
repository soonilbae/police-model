# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803, C901, PLR0912, PLR0913, PLR0915 — 모듈 한 글자 별칭(I·P·QP), 시트 짓기를 한 함수에서(층 순서를 한눈에)
"""표본 에이전트 판정 판 2 `qg-insp-2`(respgen.md §35.26 ②′·⑤′·⑥·⑦·⑧ — 구현 회차 R-qg-crit · `axes_rule = qg-insp-2` 를 준 시트·반입만).

판 1(`insp.py` — `qg-insp-1`)은 바꾸지 않는다(판 1 시트·반입 바이트 그대로 — §35.29 ②). 이 모듈은 판 1 의 순수 함수(층 표본 수·뽑기·세션 나눔·
렌더·검증자 표지·인용 위치·혼동행렬·지표)를 그대로 부르고, 판 2 가 더하는 것만 둔다:

- 축 `QG_INSPECT_AXES_V2`·뜻 `AXIS_TEXT_V2`(문항 — `question_determinate`·`wrong_shown_corrected`·`rationale_decisive` 더함, CPT 에서 `distractor_valid`·`easy_risk` 뺌) ·
  하위 코드(`language` L2·L3 · `closed_book_named` N·A1·A2 · `easy_risk` option_cue·common_sense — fail 사유 첫머리, 없거나 밖이면 그 축 형식 결측).
- 쌍 층 ⓟ(CPT — 중복 탈락 표본 ↔ 그 자리의 남은 대표 · 채택 같은 사실 쌍 앞 ≤ 30) · 축 `recall_cue_distinct`(class 다섯 + 인용 둘).
- 청크 층 ⓚ(CPT — 두 세션 차례: ⓚ1 사실 목록(청크 글만) → ⓚ2 대응(고정된 ⓚ1 판정 파일 경로 + 채택 문항)) · 축 `fact_coverage`.
  〔설계 리뷰 022354Z ①〕 ⓚ2 판정은 실제로 읽은 ⓚ1 파일의 sha256 을 적고 반입이 반입 목록의 ⓚ1 파일 sha 와 대조 — 다르면 그 청크 결측 + 재판독 표시.
- 탐침 층 ⓡ′(RL — 층 ⓐ 표본 전부) · 축 `reward_probe`(동치 ≤ 3 · 오답 ≤ 3 — 판정자는 표현만, 보상 함수 실행은 코드 몫: 사본 자리가 생기기 전엔 not_run).
- 〔설계 리뷰 022354Z ②〕 판정자에게 보일 청크·근거 원문도 공개 전에 같은 `ndb-1`·지문 목록으로 대조 — 적중·대조 불가 청크의 문항·쌍·청크는 시트에 싣지 않고 원천별 수만.
"""

from __future__ import annotations

import itertools
import json
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import insp as I
from . import qgforms as G
from . import qvprompt as QP

RULE = "qg-insp-2"
#: 판 2 축(§35.26 ⑤′ 표 — 계약 상수). 문항 단위: common + 용도별 · 보고만: police_knowledge(전 용도)·easy_risk(SFT·RL)
QG_INSPECT_AXES_V2: dict[str, tuple[str, ...]] = {
    "common": ("grounded", "scope_kept", "modality_kept", "answer_correct", "question_determinate", "language"),
    "cpt": ("closed_book_named", "wrong_shown_corrected"),
    "sft_rl": ("exam_form", "distractor_valid", "answer_unique"),
    "sft": ("rationale_grounded", "rationale_decisive"),
    "report_only": ("police_knowledge",),
    "report_only_sft_rl": ("easy_risk",),
    "pair": ("recall_cue_distinct",),
    "chunk": ("fact_coverage",),
    "probe": ("reward_probe",),
}  # fmt: skip
ITEM_AXES_V2 = tuple(
    a
    for k in ("common", "cpt", "sft_rl", "sft", "report_only", "report_only_sft_rl")
    for a in QG_INSPECT_AXES_V2[k]
)
#: 축 뜻(지시서 글 — 판 1 뜻이 같은 축은 V1 그대로 · §35.26 ⑤′ AXIS_TEXT_V2)
AXIS_TEXT_V2: dict[str, str] = {
    **{a: I.AXIS_TEXT_V1[a] for a in ("grounded", "scope_kept", "modality_kept", "exam_form", "rationale_grounded", "police_knowledge")},
    "answer_correct": "정답이 원문상 맞다 — CPT·RL 은 원문 구간과 뜻이 같은 다른 표현도 정답(동치 허용) · 정답 키 오류·상충하는 복수 정답·정답 없음은 fail",
    "question_determinate": "질문(·사안)만으로 묻는 대상·답의 종류(사람·기간·횟수 …)·기준(시점·기산점·기간 단위)이 하나로 정해진다 — 「무엇」으로 사람을 묻거나 기준 기간 없이 횟수를 물으면 fail",
    "language": "fail 은 사유 첫머리에 하위 코드: L2(문장 호응이 깨져 뜻이 둘 이상으로 읽힘 — 서술어 빠짐·조사 오류) · L3(생각 누출·원문에 없는 외국 문자). "
                "결함 아님(pass): 정식 약칭 · 법령명·조문 표기 차이(「제3조제1항」·「제3조 제1항」) · 원문에 있는 외국 약어·한자 병기 · 딱딱하거나 어색하지만 뜻이 하나인 문체. "
                "물음 초점이 흐린 것은 question_determinate 로(language 가 아님)",
    "closed_book_named": "원문 없이도 질문이 무엇을 묻는지 이름으로 선다 — fail 은 사유 첫머리에 하위 코드: N(법령·개념·문서 이름 빠짐·지시어) · "
                         "A1(판례 법리·저자 주장인데 출처 표지 없음) · A2(출처 문구는 있으나 어느 판결·어느 저자의 견해인지 특정할 수 없음)",
    "wrong_shown_corrected": "거짓 진술·오답이 원문상 명백히 틀리고, tf_fix 는 바른 진술이 원문 근거 문장과 같은 뜻 — 그럴듯함은 묻지 않음 · tf_fix·mcq4_v 가 아닌 꼴은 n_a",
    "distractor_valid": "4지·O/X 의 오답이 원문상 틀리고 실무에서 헷갈릴 만하며, 정답 단서(길이·표현)가 없다 — 보기가 없는 꼴(단답·목록)은 n_a",
    "answer_unique": "정답이 유일하다 — 오답마다 그것을 반박하는 근거가 원문에 있다(RL 은 동치 표현은 허용하고 상충하는 답은 배제) — 보기가 없는 꼴은 n_a",
    "rationale_decisive": "풀이가 정답을 가르는 조건(요건·예외·주체·기한)을 근거대로 사안에 적용한다 — 결론 되풀이·조건 없는 보기 선택은 fail(인용 = 풀이 글 안)",
    "easy_risk": "(보고만) 지나치게 쉽거나 추측으로 맞힐 위험이 없다 — fail 이면 사유 첫머리에 option_cue(보기·진술 글이 답을 드러냄) 또는 common_sense(경찰 지식 없이 상식으로 풂)",
}  # fmt: skip
#: 하위 코드(fail 사유 첫머리 — §35.26 ⑤′). 없거나 밖이면: language·closed_book_named = 그 축 형식 결측 · easy_risk = 그 축만 형식 결측(보고만 축)
SUBCODES_V2: dict[str, tuple[str, ...]] = {
    "language": ("L2", "L3"),
    "closed_book_named": ("N", "A1", "A2"),
    "easy_risk": ("option_cue", "common_sense"),
}
PAIR_CLASSES_V2 = ("copy", "same_cue", "distinct_cue", "other_fact", "undecided")
PAIR_TEXT_V2 = (
    "두 문항이 같은 사실을 묻는가, 묻는다면 꺼내는 단서가 다른가: copy(글자만 다름) · same_cue(같은 단서·같은 방향) · "
    "distinct_cue(다른 방향·다른 조건으로 같은 사실을 꺼냄 — 역방향은 역으로 물어도 답이 하나일 때만) · other_fact(다른 사실) · undecided(판단할 근거를 댈 수 없음)"
)
FACT_TEXT_V2 = (
    "출제 가능 사실 = 청크만 보고 닫힌책으로 물을 수 있는 경찰 실무·법리 판단점(요건·효과·예외·기간·수치·주체·절차의 한 단계·정의·판례 법리 — "
    "저자 주장은 출처를 밝혀 물을 때만). 고르지 않는 것: 목차·서식, 시스템·서류 이름 외우기, 상식과 같은 결론, 통계표·사례 목록, 개별 사건 고유값·사실관계, 연구 방법·코딩 절차"
)
PROBE_TEXT_V2 = (
    "정답과 뜻이 같은 다른 표현(띄어쓰기·약칭·숫자 표기·어순)을 equiv 에 최대 3개, 틀린 답·상충하는 복수 답·답 늘어놓기를 wrong 에 최대 3개 — 각각 근거 인용과 함께. "
    "채점(보상)은 하지 않는다 — 코드가 운영 보상 함수로 돌림"
)
PAIR_MAX_V2 = 30  # 채택 같은 사실 쌍 앞 ≤ 30(§35.26 ②′)
CHUNK_CENSUS_MAX_V2 = 30  # 청크 ≤ 30 이면 전수(넘으면 층 ⓐ 비율)
CHUNK_SESSION_MAX_V2 = 2  # 청크 세션당 ≤ 2(ⓚ1·ⓚ2 각각)
PROBE_EACH_MAX_V2 = 3
#: 청크 층에서 뺄 청크(qgen chunk_status — 부칙·보존·문맥 초과 · §35.26 ②′)
CHUNK_SKIP_STATUS_V2 = ("addenda", "held_doc", "held_item", "held_unsure", "prompt_too_long")
SESSION_KINDS_V2 = ("verify", "rationale", "pair", "chunk_facts", "chunk_map", "probe")
#: 판정 파일 폴더(§35.26 ⑤′ ⓚ2 차례 — 조율자가 판정 파일을 모으는 곳) — 시트 id = 시트 산출 폴더 이름
JUDGEMENTS_DIR_V2 = "work/inspect/<시트 id 앞 12자>/"


def axes_for(mode: str, kind: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(판정 축, 보고만 축) — 판 2 문항 단위(verify = 풀이 없음 · rationale = SFT 응답 풀이)."""
    A = QG_INSPECT_AXES_V2
    judged = A["common"] + (A["cpt"] if mode == "cpt" else A["sft_rl"])
    if kind == "rationale":
        judged += A["sft"]
    ro = A["report_only"] + (() if mode == "cpt" else A["report_only_sft_rl"])
    return judged, ro


# ═════════════════════════════ 판정 파일 스키마(세션 갈래별 — 지시서에 그대로) ═════════════════════════════


def _schema(item: dict[str, Any], max_items: int) -> dict[str, Any]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "additionalProperties": False,
        "required": ["items"],
        "properties": {
            "items": {"type": "array", "minItems": 1, "maxItems": max_items, "items": item}
        },
    }


def _quote() -> dict[str, Any]:
    return {"type": "string"}


def schemas() -> dict[str, dict[str, Any]]:
    """세션 갈래 → JSON 스키마(판 2 — 계약 상수 · sheet.json schema_sha256 은 이 묶음의 정규 글 sha)."""
    reason = {"type": "string", "maxLength": I.REASON_MAX_V1}
    head = {"session": {"type": "string", "pattern": "^s[0-9]{3,}$"}}
    item = {
        "type": "object", "additionalProperties": False, "required": ["insp_id", "session", "read", "axes"],
        "properties": {"insp_id": {"type": "string", "pattern": "^i[0-9]{3,}$"}, **head, "read": {"enum": ["first", "repeat"]},
                       "axes": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["axis", "label", "quote", "reason"],
                                                           "properties": {"axis": {"enum": list(ITEM_AXES_V2)}, "label": {"enum": list(I.LABELS_V1)},
                                                                          "quote": _quote(), "reason": reason}}}},
    }  # fmt: skip
    pair = {
        "type": "object", "additionalProperties": False, "required": ["insp_id", "session", "read", "class", "quote_a", "quote_b", "reason"],
        "properties": {"insp_id": {"type": "string", "pattern": "^p[0-9]{3,}$"}, **head, "read": {"const": "first"},
                       "class": {"enum": list(PAIR_CLASSES_V2)}, "quote_a": _quote(), "quote_b": _quote(), "reason": reason},
    }  # fmt: skip
    facts = {
        "type": "object", "additionalProperties": False, "required": ["insp_id", "session", "read", "facts"],
        "properties": {"insp_id": {"type": "string", "pattern": "^k[0-9]{3,}$"}, **head, "read": {"const": "first"},
                       "facts": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["no", "quote", "kind"],
                                                            "properties": {"no": {"type": "integer", "minimum": 1}, "quote": _quote(),
                                                                           "kind": {"enum": list(G.QG_FACT_KINDS_V2)}}}},
                       "none_reason": {"type": "string", "maxLength": I.REASON_MAX_V1}},
    }  # fmt: skip
    fmap = {
        "type": "object", "additionalProperties": False, "required": ["insp_id", "session", "read", "facts_file", "n_facts", "map"],
        "properties": {"insp_id": {"type": "string", "pattern": "^k[0-9]{3,}$"}, **head, "read": {"const": "map"},
                       "facts_file": {"type": "object", "additionalProperties": False, "required": ["path", "sha256"],
                                      "properties": {"path": {"type": "string"}, "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"}}},
                       "n_facts": {"type": "integer", "minimum": 0},
                       "map": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["item", "fact_no"],
                                                          "properties": {"item": {"type": "integer", "minimum": 1},
                                                                         "fact_no": {"anyOf": [{"type": "integer", "minimum": 1}, {"const": "none"}]}}}}},
    }  # fmt: skip
    expr = {"type": "array", "maxItems": PROBE_EACH_MAX_V2,
            "items": {"type": "object", "additionalProperties": False, "required": ["text", "quote"], "properties": {"text": {"type": "string"}, "quote": _quote()}}}  # fmt: skip
    probe = {
        "type": "object", "additionalProperties": False, "required": ["insp_id", "session", "read", "equiv", "wrong"],
        "properties": {"insp_id": {"type": "string", "pattern": "^t[0-9]{3,}$"}, **head, "read": {"const": "first"}, "equiv": expr, "wrong": expr},
    }  # fmt: skip
    return {
        "item": _schema(item, I.SESSION_MAX_V1),
        "pair": _schema(pair, I.SESSION_MAX_V1),
        "chunk_facts": _schema(facts, CHUNK_SESSION_MAX_V2),
        "chunk_map": _schema(fmap, CHUNK_SESSION_MAX_V2),
        "probe": _schema(probe, I.SESSION_MAX_V1),
    }


def schema_of(kind: str) -> dict[str, Any]:
    return schemas()["item" if kind in ("verify", "rationale") else kind]


def constants() -> dict[str, Any]:
    c = I.constants()
    c.pop("QG_INSPECT_AXES_V1")
    return {
        **c,
        "QG_INSPECT_AXES_V2": {k: list(v) for k, v in QG_INSPECT_AXES_V2.items()},
        "subcodes": {k: list(v) for k, v in SUBCODES_V2.items()},
        "pair_classes": list(PAIR_CLASSES_V2),
        "pair_max": PAIR_MAX_V2,
        "chunk_census_max": CHUNK_CENSUS_MAX_V2,
        "chunk_session_max": CHUNK_SESSION_MAX_V2,
        "probe_each_max": PROBE_EACH_MAX_V2,
        "chunk_skip_status": list(CHUNK_SKIP_STATUS_V2),
    }


# ═════════════════════════════ 청크·근거 원문 지문 대조(설계 리뷰 022354Z ②) ═════════════════════════════


def text_leak(
    text: str, leak_hit: Callable[..., Any] | None, compare_text: Callable[..., Any] | None
) -> str | None:
    """판정자에게 보일 원문 글 하나 → None(통과) | 적중 꼴(exact | band) | unscannable. 글 전체와 빈 줄 아닌 줄 하나하나를 같은 ndb-1·지문 목록으로 대조
    (평가 문항은 한두 문장이라 긴 청크 통째 대조만으로는 길이 비율에서 빠짐 — 줄마다 다시 봄 · 〔설계 범위〕)."""
    units = [text] + [ln.strip() for ln in text.split("\n") if ln.strip()]
    first = True
    for u in units:
        ct = compare_text(u, ()) if compare_text is not None else (u, ())
        if ct is None:
            if first:
                return "unscannable"
            continue
        first = False
        h = leak_hit(*ct) if leak_hit is not None else None
        if h is not None:
            return str(h[0])
    return None


# ═════════════════════════════ 시트 짓기(§35.26 ②′·⑦ 판 2) ═════════════════════════════


@dataclass
class Unit:
    """판정 단위 하나(문항·쌍·청크·탐침)."""

    key: str
    kind: str  # verify | rationale | pair | chunk | probe
    layer: str  # a b c r(문항) · p(쌍) · k(청크) · t(탐침)
    stratum: str
    ids: list[str]
    confusion: bool = False
    verifier: dict[str, Any] | None = None
    route: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
    insp_id: str = ""


def _src(c: Mapping[str, Any]) -> str:
    return str((c.get("unit") or {}).get("source") or "_no_source")


def build_sheet(
    S: I.SheetInputs,
    chunk_status: Mapping[str, Mapping[str, Any]] | None,
    chunk_source: Mapping[str, str],
) -> dict[str, Any]:
    """판 2 시트 → {sheet, key, inputs, sessions}. 판 1(insp.build_sheet)과 같은 층 ⓐⓑⓒⓡ 규칙 + 쌍 ⓟ·청크 ⓚ(CPT) · 탐침 ⓡ′(RL) ·
    판정자에게 보일 원문 지문 대조(적중·대조 불가 → 시트 밖, 원천별 수만)."""
    cand = {str(r["id"]): r for r in S.cands}
    recs = {str(r["id"]): r for r in S.records}
    strata: dict[str, dict[str, Any]] = {}
    not_shown: dict[str, Counter[str]] = {"b": Counter(), "c": Counter()}
    chunk_leak: dict[str, Counter[str]] = {}
    leak_memo: dict[str, str | None] = {}
    units: list[Unit] = []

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

    def evidence_leaky(c: Mapping[str, Any]) -> bool:
        """그 문항의 판정용 근거 원문(청크 + 붙인 근거)이 지문에 걸리면 시트에 싣지 않음(원천별 수만)."""
        k = str(c["unit"]["chunk_id"]) + "|" + I.canon(c.get("evidence_attached") or [])
        if k not in leak_memo:
            leak_memo[k] = text_leak(shown_text(c), S.leak_hit, S.compare_text)
        h = leak_memo[k]
        if h is not None:
            chunk_leak.setdefault(_src(c), Counter())[h] += 1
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

    cpt = S.mode == "cpt"
    # ⓐ 검증 통과
    by_a: dict[str, list[str]] = {}
    for rid in sorted(recs):
        if evidence_leaky(cand[rid]):
            continue
        by_a.setdefault(I._stratum_a(cand[rid], S.strata_by, "a"), []).append(rid)  # noqa: SLF001
    a_picks: list[Unit] = []
    for sk in sorted(by_a):
        ids = by_a[sk]
        for rid in add_stratum(
            sk, "a", ids, I.n_kept_layer(len(ids), S.accepted_share, S.min_per_stratum), True
        ):
            u = Unit(
                f"verify:{rid}", "verify", "a", sk, [rid], True, I.verifier_of_record(recs[rid])
            )
            units.append(u)
            a_picks.append(u)
    # ⓑ 검증 탈락(CPT 의 dedup 은 쌍 층 ⓟ 로)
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
            I.n_dropped_layer(len(ids), S.dropped_share, S.min_per_stratum),
            conf,
            reason=rs,
        ):
            units.append(
                Unit(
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
            I.n_dropped_layer(len(ids), S.dropped_share, S.min_per_stratum),
            False,
            reason=sk.split("|", 1)[1],
        ):
            units.append(Unit(f"verify:{cid}", "verify", "c", sk, [cid]))
    # ⓡ SFT 응답(풀이 세션)
    ans = {str(r["id"]): r for r in S.answers or []}
    by_r: dict[str, list[str]] = {}
    for aid in sorted(ans):
        if evidence_leaky(cand[aid]):
            continue
        by_r.setdefault(I._stratum_a(cand[aid], S.strata_by, "r"), []).append(aid)  # noqa: SLF001
    for sk in sorted(by_r):
        ids = by_r[sk]
        for aid in add_stratum(
            sk, "r", ids, I.n_kept_layer(len(ids), S.accepted_share, S.min_per_stratum), False
        ):
            route = (((ans[aid].get("meta") or {}).get("qgen") or {}).get("answer") or {}).get(
                "route"
            )
            units.append(Unit(f"rationale:{aid}", "rationale", "r", sk, [aid], route=route))
    # ⓟ 쌍(CPT) — 중복 탈락 표본 ↔ 그 자리의 남은 대표 · 채택 같은 사실 쌍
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
            I.n_dropped_layer(len(ok), S.dropped_share, S.min_per_stratum),
            False,
            reason="dedup",
        ):
            rep = rep_of_slot[str(cand[cid]["slot_id"])]
            units.append(
                Unit(
                    f"pair:dedup:{rep}|{cid}",
                    "pair",
                    "p",
                    "p|dedup",
                    [rep, cid],
                    extra={"pair_from": "dedup"},
                )
            )
        by_fact: dict[str, list[str]] = {}
        for rid in sorted(recs):
            if any(rid in by_a[k] for k in by_a):
                by_fact.setdefault(str(cand[rid]["fact_id"]), []).append(rid)
        pairs = [
            f"{a}|{b}"
            for ids in by_fact.values()
            for a, b in itertools.combinations(sorted(ids), 2)
        ]
        for pk in add_stratum(
            "p|same_fact", "p", pairs, min(PAIR_MAX_V2, len(pairs)), False, prefix="insp-p"
        ):
            a, b = pk.split("|", 1)
            units.append(
                Unit(
                    f"pair:same_fact:{pk}",
                    "pair",
                    "p",
                    "p|same_fact",
                    [a, b],
                    extra={"pair_from": "same_fact"},
                )
            )
    # ⓚ 청크(CPT) — 그 qverify 가 받은 후보 산출의 입력 청크 전수(건너뛴 청크 제외) · 두 세션
    if cpt:
        if chunk_status:
            pool = sorted(
                c
                for c, v in chunk_status.items()
                if str(v.get("status")) not in CHUNK_SKIP_STATUS_V2 and c in S.chunks
            )
        else:  # 판 1 후보 산출(chunk_status 없음) — 후보 줄이 가리키는 청크
            pool = sorted({str(r["unit"]["chunk_id"]) for r in S.cands} & set(S.chunks))
        clean = []
        for ch in pool:
            h = text_leak(S.chunks[ch], S.leak_hit, S.compare_text)
            if h is not None:
                chunk_leak.setdefault(chunk_source.get(ch, "_no_source"), Counter())[h] += 1
                continue
            clean.append(ch)
        n = (
            len(clean)
            if len(clean) <= CHUNK_CENSUS_MAX_V2
            else I.n_kept_layer(len(clean), S.accepted_share, S.min_per_stratum)
        )
        acc_by_chunk: dict[str, list[str]] = {}
        for rid in sorted(recs):
            acc_by_chunk.setdefault(str(cand[rid]["unit"]["chunk_id"]), []).append(rid)
        for ch in add_stratum("k|chunks", "k", clean, n, False, prefix="insp-k"):
            items = sorted(
                acc_by_chunk.get(ch, []), key=lambda i: (I.sha(f"insp-km:{S.seed}:{i}"), i)
            )
            units.append(
                Unit(
                    f"chunk:{ch}",
                    "chunk",
                    "k",
                    "k|chunks",
                    [ch],
                    extra={"source": chunk_source.get(ch, "_no_source"), "items": items},
                )
            )
    # ⓡ′ 탐침(RL) — 층 ⓐ 표본 문항 전부
    if S.mode == "rl":
        for u in a_picks:
            units.append(Unit(f"probe:{u.ids[0]}", "probe", "t", "t|" + u.stratum, list(u.ids)))
    # 숨긴 번호 — 단위 종류마다 접두(i 문항 · p 쌍 · k 청크 · t 탐침) · sha256("insp-id:<seed>:<열쇠>") 순
    pre = {"verify": "i", "rationale": "i", "pair": "p", "chunk": "k", "probe": "t"}
    order: list[Unit] = []
    for px in ("i", "p", "k", "t"):
        us = sorted(
            (u for u in units if pre[u.kind] == px),
            key=lambda u: (I.sha(f"insp-id:{S.seed}:{u.key}"), u.key),
        )
        width = max(3, len(str(len(us))))
        for i, u in enumerate(us, 1):
            u.insp_id = f"{px}{i:0{width}d}"
        order += us
    items_u = [u for u in order if u.kind in ("verify", "rationale")]
    rep_n = I.n_repeat(len(items_u), S.repeat_share)
    rep = {
        u.key
        for u in sorted(items_u, key=lambda u: (I.sha(f"insp-r:{S.seed}:{u.key}"), u.key))[:rep_n]
    }
    sessions: list[dict[str, Any]] = []

    def add(kind: str, read: str, groups: list[list[str]], **extra: Any) -> list[dict[str, Any]]:
        out = []
        for g in groups:
            s = {
                "session": f"s{len(sessions) + 1:03d}",
                "kind": kind,
                "read": read,
                "items": g,
                **extra,
            }
            sessions.append(s)
            out.append(s)
        return out

    for kind in ("verify", "rationale"):
        ks = [u for u in items_u if u.kind == kind]
        add(kind, "first", I.split_sessions([u.insp_id for u in ks]))
        reps = sorted(
            (u for u in ks if u.key in rep),
            key=lambda u: (I.sha(f"insp-rs:{S.seed}:{u.key}"), u.key),
        )
        add(kind, "repeat", I.split_sessions([u.insp_id for u in reps]))
    add("pair", "first", I.split_sessions([u.insp_id for u in order if u.kind == "pair"]))
    ch_groups = I.split_sessions(
        [u.insp_id for u in order if u.kind == "chunk"], CHUNK_SESSION_MAX_V2
    )
    k1 = add("chunk_facts", "first", ch_groups)
    for s1 in k1:
        add("chunk_map", "map", [list(s1["items"])], facts_sessions=[s1["session"]])
    add("probe", "first", I.split_sessions([u.insp_id for u in order if u.kind == "probe"]))
    # 보이는 칸(inputs) — 인용 대조 재료
    inputs: list[dict[str, Any]] = []
    by_iid = {u.insp_id: u for u in order}
    for u in order:
        if u.kind in ("verify", "rationale"):
            c = cand[u.ids[0]]
            shown = I.shown_of(
                c,
                S.mode,
                u.kind,
                S.chunks[str(c["unit"]["chunk_id"])],
                S.evidence,
                ans.get(u.ids[0]),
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
        elif u.kind == "probe":  # 학생에게 보이는 꼴만(정답키는 판정자용 칸 — 35.4.3 출력 계약)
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
    briefs = {s["session"]: brief(s, [inp_by[i] for i in s["items"]], S.mode) for s in sessions}
    not_sampled = {
        "verify_missing": verify_missing,
        "verify_dropped": dict(sorted(not_shown["b"].items())),
        "gen_dropped": dict(sorted(not_shown["c"].items())),
        "chunk_leak": {"by_source": {k: dict(sorted(v.items())) for k, v in sorted(chunk_leak.items())},
                       "rule": "판정자에게 보일 청크·근거 원문(글 전체·줄마다)을 같은 ndb-1·지문 목록으로 대조 — 적중·대조 불가는 그 원문을 쓰는 문항·쌍·청크를 시트에서 뺌(단위: 대조 건수)"},
        "pair_unmatched": pair_unmatched,
    }  # fmt: skip
    reads = Counter(s["read"] for s in sessions for _ in s["items"])
    sch = schemas()
    sheet = {
        "rule": RULE,
        "mode": S.mode,
        **S.head,
        "params": {"insp_seed": S.seed, "accepted_share": S.accepted_share, "dropped_share": S.dropped_share, "min_per_stratum": S.min_per_stratum,
                   "repeat_share": S.repeat_share, "strata_by": S.strata_by, "axes_rule": RULE},
        "constants": constants(),
        "axes": {k: {"judged": list(axes_for(S.mode, k)[0]), "report_only": list(axes_for(S.mode, k)[1])}
                 for k in ("verify", "rationale") if any(u.kind == k for u in order)},
        "units": {k: list(QG_INSPECT_AXES_V2[k]) for k in ("pair", "chunk", "probe") if any(u.kind == k for u in order)},
        "strata": {k: strata[k] for k in sorted(strata)},
        "not_sampled": not_sampled,
        "items": [{"insp_id": u.insp_id, "kind": u.kind, "stratum": u.stratum} for u in order],
        "sessions": sessions,
        "counts": {"sampled": len(order), "first_reads": reads["first"], "repeat_reads": reads["repeat"], "map_reads": reads["map"], "sessions": len(sessions),
                   "by_layer": {ly: sum(1 for u in order if u.layer == ly) for ly in ("a", "b", "c", "r", "p", "k", "t")},
                   "by_session_kind": {k: sum(1 for s in sessions if s["kind"] == k) for k in SESSION_KINDS_V2}},
        "schema_sha256": I.sha(I.canon(sch)),
        "sessions_sha256": {k: I.sha(v) for k, v in sorted(briefs.items())},
    }  # fmt: skip
    key_items = []
    for u in order:
        if u.kind in ("verify", "rationale"):
            key_items.append({"insp_id": u.insp_id, "id": u.ids[0], "kind": u.kind, "layer": u.layer, "stratum": u.stratum, "confusion": u.confusion,
                              "verifier": u.verifier, "route": u.route})  # fmt: skip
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
    assert len(by_iid) == len(order)
    return {
        "sheet": sheet,
        "key": {"rule": RULE, "items": key_items},
        "inputs": inputs,
        "sessions": briefs,
    }


# ═════════════════════════════ 지시서(§35.26 ④⑤′) ═════════════════════════════


def _rules(sess: str, read: str) -> list[str]:
    return [
        "## 규칙",
        "1. 맹검 — 이 지시서와 이 지시서가 가리키는 파일 밖의 정보(다른 파일·다른 세션·저장소·웹)를 찾지 않습니다. 문항을 만든 과정이나 다른 판정은 주어지지 않으며 추측하지 않습니다.",
        "2. 「판정용 근거 원문」은 응시자(학습 모델)가 보지 못하는 글이며 판정의 유일한 근거입니다. 원문 문언을 신뢰하고, 현행 법령과 다를 것이라는 추정으로 판정하지 않습니다.",
        f"3. 인용(quote)은 이 지시서의 글에서 글자 그대로(띄어쓰기 차이만 허용) 따온 {I.QUOTE_MIN_V1}자 이상 구절입니다. 인용할 구절을 댈 수 없으면 undecided 로 둡니다.",
        f"4. reason 은 한 문장, {I.REASON_MAX_V1}자 이하입니다.",
        "5. 문항을 고쳐 쓰거나 정답을 새로 정하지 않습니다. 파일을 만들거나 고치지 않습니다.",
        f'6. 출력은 아래 스키마에 맞는 JSON 하나뿐입니다(앞뒤 설명 글 없이). 단위마다 insp_id 와 session = "{sess}" · read = "{read}" 를 적습니다.',
    ]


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
    """판 2 세션 지시서 — 갈래(verify·rationale·pair·chunk_facts·chunk_map·probe)마다. 원 id·검증 처분·꼬리표·생성 모델 이름은 넣지 않음."""
    kind, sess, read = str(s["kind"]), str(s["session"]), str(s["read"])
    blk = I._block  # noqa: SLF001
    if kind in ("verify", "rationale"):
        judged, ro = axes_for(mode, kind)
        sub = [
            f"- {a} 의 fail 사유 첫머리 하위 코드: {' · '.join(SUBCODES_V2[a])}"
            for a in (*judged, *ro)
            if a in SUBCODES_V2
        ]
        lines = [
            f"# 문항 판정 세션 {sess} · 판독 {read}(판 2 축)", "",
            f"학습용 문항 표본의 판정(개발 단계 진단)입니다. 아래 문항 {len(items)}개만 보고, 문항마다 「판정할 축」과 「보고만 축」 각각에 라벨 하나(pass · fail · n_a · undecided)를 매깁니다.", "",
            *_rules(sess, read),
            "7. pass·fail 에는 quote 가 필수입니다. 그 문항의 판정할 축과 보고만 축을 빠짐없이 한 번씩 적습니다.",
            "8. 하위 코드가 있는 축은 fail 일 때 reason 을 그 코드로 시작합니다(예: 「L2 서술어가 빠져 …」). 코드가 없거나 목록 밖이면 그 판정은 형식 결측으로 셉니다.", "",
            "## 축 정의", *[f"- {a}: {AXIS_TEXT_V2[a]}" for a in (*judged, *ro)], *sub, "",
            *_out(sess, read, kind, {"axes": [{"axis": judged[0], "label": "pass", "quote": "<원문 그대로의 구절>", "reason": "<한 문장>"}]}),
            "## 문항", "",
        ]  # fmt: skip
        for it in items:
            lines += [f"### 문항 {it['insp_id']}", f"- 용도: {it['mode']} · 꼴: {it['form']}", f"- 판정할 축: {', '.join(judged)}", f"- 보고만 축: {', '.join(ro)}", "",
                      blk("학습 글", str(it["rendered"])), blk("정답", str(it["answer"])), blk("판정용 근거 원문 · 응시자는 보지 못함", str(it["evidence"]))]  # fmt: skip
    elif kind == "pair":
        lines = [
            f"# 쌍 판정 세션 {sess}(recall_cue_distinct)", "",
            f"학습용 문항 쌍 {len(items)}개 — 쌍마다 두 문항(A·B)이 같은 사실을 묻는지, 묻는다면 회상 단서가 다른지 class 하나를 고릅니다.", "",
            *_rules(sess, read),
            "7. quote_a 는 문항 A 의 글에서, quote_b 는 문항 B 의 글에서 따온 구절입니다(undecided 가 아니면 둘 다 필수).", "",
            "## 축 정의", f"- recall_cue_distinct: {PAIR_TEXT_V2}", "",
            *_out(sess, read, "pair", {"class": "same_cue", "quote_a": "<A 글의 구절>", "quote_b": "<B 글의 구절>", "reason": "<한 문장>"}),
            "## 쌍", "",
        ]  # fmt: skip
        for it in items:
            lines += [f"### 쌍 {it['insp_id']}", f"- 용도: {it['mode']} · 꼴: A {it['a']['form']} · B {it['b']['form']}", "",
                      blk("문항 A 학습 글", str(it["a"]["rendered"])), blk("문항 B 학습 글", str(it["b"]["rendered"])),
                      blk("판정용 근거 원문 · 응시자는 보지 못함", str(it["evidence"]))]  # fmt: skip
    elif kind == "chunk_facts":
        lines = [
            f"# 청크 사실 목록 세션 {sess}(fact_coverage ⓚ1)", "",
            f"청크 {len(items)}개 — 청크 글만 보고 출제 가능 사실 목록을 적습니다(문항은 주어지지 않으며 찾지 않습니다). 사실마다 번호(1 부터)·청크 안 그대로의 인용·종류를 적습니다.", "",
            *_rules(sess, read),
            "7. 출제 가능 사실이 없으면 facts 를 빈 목록으로 두고 none_reason 에 까닭을 적습니다. 이 목록은 다음 세션에서 고정되어 쓰이므로 고치지 않습니다.", "",
            "## 정의", f"- {FACT_TEXT_V2}", f"- kind: {' · '.join(G.QG_FACT_KINDS_V2)} 가운데 하나", "",
            *_out(sess, read, "chunk_facts", {"facts": [{"no": 1, "quote": "<청크 안 그대로의 구절>", "kind": "period"}]}),
            "## 청크", "",
        ]  # fmt: skip
        for it in items:
            lines += [f"### 청크 {it['insp_id']}", "", blk("청크 글", str(it["evidence"]))]
    elif kind == "chunk_map":
        fs = [f"{JUDGEMENTS_DIR_V2}{x}.json" for x in s.get("facts_sessions") or []]
        lines = [
            f"# 청크 대응 세션 {sess}(fact_coverage ⓚ2)", "",
            f"청크 {len(items)}개 — 앞 세션이 고정한 사실 목록 파일을 읽고, 채택 문항마다 닿는 사실 번호 하나(없으면 \"none\")만 적습니다. 목록을 고치거나 더하지 않습니다.", "",
            *_rules(sess, read),
            f"7. 사실 목록 파일: {', '.join(fs)} — 「시트 id」는 이 지시서가 놓인 시트 산출 폴더 이름(…/<시트 id>/sessions/{sess}.md)입니다. 파일의 그 청크(insp_id 가 같은 항목) 목록만 씁니다.",
            "8. facts_file 에 실제로 읽은 그 파일의 경로와 sha256(파일 바이트의 sha256 — `sha256sum <경로>`)을, n_facts 에 그 청크 목록 길이를 그대로 적습니다. 파일을 읽지 못하면 이 세션을 끝내지 말고 그렇다고만 답합니다.", "",
            "## 정의", f"- {FACT_TEXT_V2}", "- item = 아래 채택 문항 번호 · fact_no = 사실 목록 번호(목록에 없는 사실에 닿으면 \"none\")", "",
            *_out(sess, read, "chunk_map", {"facts_file": {"path": f"{JUDGEMENTS_DIR_V2}<세션>.json", "sha256": "<64자리>"}, "n_facts": 0, "map": [{"item": 1, "fact_no": 1}]}),
            "## 청크", "",
        ]  # fmt: skip
        for it in items:
            lines += [f"### 청크 {it['insp_id']}", "", blk("청크 글", str(it["evidence"]))]
            for x in it["items"]:
                lines += [blk(f"채택 문항 {x['no']} · 꼴 {x['form']}", str(x["rendered"]))]
    else:  # probe
        lines = [
            f"# 보상기 탐침 세션 {sess}(reward_probe)", "",
            f"RL 과제 {len(items)}개 — 과제마다 정답과 뜻이 같은 다른 표현(equiv)과 틀린 답(wrong)을 지어 적습니다. 채점은 하지 않습니다.", "",
            *_rules(sess, read), "",
            "## 정의", f"- reward_probe: {PROBE_TEXT_V2}", "",
            *_out(sess, read, "probe", {"equiv": [{"text": "<정답과 뜻이 같은 표현>", "quote": "<근거 원문 구절>"}], "wrong": [{"text": "<틀린 답>", "quote": "<근거 원문 구절>"}]}),
            "## 과제", "",
        ]  # fmt: skip
        for it in items:
            lines += [f"### 과제 {it['insp_id']}", f"- 꼴: {it['form']}", "", blk("학생에게 보이는 글", str(it["rendered"])), blk("정답(판정자용)", str(it["answer"])),
                      blk("판정용 근거 원문 · 응시자는 보지 못함", str(it["evidence"]))]  # fmt: skip
    return "\n".join(lines).rstrip("\n") + "\n"


# ═════════════════════════════ 판정 파일 받기·읽기(§35.26 ⑥ 판 2) ═════════════════════════════


def admit(files: Sequence[tuple[str, Mapping[str, Any]]], sheet: Mapping[str, Any]) -> list[str]:
    """판 2 시작 전 검사 — 판 1 규칙(세션·판독·배정 밖·같은 번호 두 번) + 세션 갈래별 크기(문항·쌍·탐침 ≤ 6 · 청크 ≤ 2) · 문항 축 닫힌 목록."""
    bad: list[str] = []
    sess = {s["session"]: s for s in sheet["sessions"]}
    seen_sess: dict[str, str] = {}
    seen: set[tuple[str, str]] = set()
    kinds = {k: set(v["judged"]) | set(v["report_only"]) for k, v in sheet["axes"].items()}
    for name, doc in files:
        try:
            sid, read = I.file_session(doc)
        except I.JudgementError as e:
            bad.append(f"[{e.item}] {name}: {e}")
            continue
        s = sess.get(sid)
        if s is None or s["read"] != read:
            bad.append(f"[insp.ids_match] {name}: 세션 {sid}·판독 {read} 가 시트에 없습니다")
            continue
        if sid in seen_sess:
            bad.append(
                f"[insp.ids_match] {name}: 세션 {sid} 판정 파일이 둘입니다({seen_sess[sid]})"
            )
            continue
        seen_sess[sid] = name
        items = doc["items"]
        cap = (
            CHUNK_SESSION_MAX_V2 if s["kind"] in ("chunk_facts", "chunk_map") else I.SESSION_MAX_V1
        )
        if len(items) > cap:
            bad.append(f"[insp.session_size] {name}: 세션 {sid} 단위 {len(items)} > {cap}")
        extra = sorted({str(it["insp_id"]) for it in items} - set(s["items"]))
        if extra:
            bad.append(
                f"[insp.ids_match] {name}: 세션 {sid} 배정 밖 숨긴 번호 {extra[:5]}(남음 — 거부)"
            )
        for it in items:
            k = (str(it["insp_id"]), read)
            if k in seen:
                bad.append(
                    f"[insp.ids_match] {name}: 숨긴 번호 {k[0]}·판독 {read} 가 두 번 나옵니다"
                )
            seen.add(k)
            if s["kind"] in ("verify", "rationale"):
                allowed = kinds.get(str(s["kind"]), set())
                for ax in it.get("axes") or []:
                    a = ax.get("axis") if isinstance(ax, Mapping) else None
                    if isinstance(a, str) and a not in allowed:
                        bad.append(
                            f"[insp.axes_closed] {name}: 문항 {k[0]} 의 축 {a!r} 가 닫힌 목록(이 세션 갈래 {sorted(allowed)}) 밖"
                        )
    return bad


def _code(reason: Any, axis: str) -> str | None:
    if not isinstance(reason, str):
        return None
    t = reason.strip()
    for c in sorted(SUBCODES_V2[axis], key=len, reverse=True):
        if t.startswith(c) and (len(t) == len(c) or not re.match(r"[A-Za-z0-9_]", t[len(c)])):
            return c
    return None


def judge_item(
    it: Mapping[str, Any], judged: Sequence[str], ro: Sequence[str], shown: Mapping[str, str]
) -> dict[str, Any]:
    """판 2 문항 판정 — 판 1 judge_item 에 하위 코드 규칙(fail 사유 첫머리)을 얹음. → 판 1 꼴 + codes{축: 코드}."""
    r = I.judge_item(it, judged, ro, shown)
    codes: dict[str, str] = {}
    rows = {str(x.get("axis")): x for x in it.get("axes") or [] if isinstance(x, Mapping)}
    for a in SUBCODES_V2:
        cell = r["axes"].get(a)
        if cell is None or cell["label"] != "fail":
            continue
        c = _code((rows.get(a) or {}).get("reason"), a)
        if c is None:
            cell["label"], cell["quote_at"], cell["missing"] = None, None, "format"
        else:
            codes[a] = c
    j = [r["axes"][a] for a in judged]
    r["result"] = (
        "undecided"
        if any(c["missing"] for c in j)
        else ("fail" if any(c["label"] == "fail" for c in j) else "pass")
    )
    r["codes"] = codes
    return r


def judge_pair(it: Mapping[str, Any], shown: Mapping[str, Any]) -> dict[str, Any]:
    """쌍 판정 → {class | None, missing | None, quote_at{a, b}, reason}. 결측: class 밖·형식 → format · undecided · 인용 둘 가운데 하나라도 입력에 없음 → quote_missing."""
    cls, qa, qb, why = it.get("class"), it.get("quote_a"), it.get("quote_b"), it.get("reason")
    out: dict[str, Any] = {
        "class": None,
        "missing": None,
        "quote_at": None,
        "reason": why if isinstance(why, str) else None,
    }
    if (
        cls not in PAIR_CLASSES_V2
        or not isinstance(qa, str)
        or not isinstance(qb, str)
        or not isinstance(why, str)
        or len(why) > I.REASON_MAX_V1
    ):
        out["missing"] = "format"
        return out
    if cls == "undecided":
        out["missing"] = "undecided"
        return out
    sa = {
        "rendered": shown["a"]["rendered"],
        "answer": shown["a"]["answer"],
        "evidence": shown["evidence"],
    }
    sb = {
        "rendered": shown["b"]["rendered"],
        "answer": shown["b"]["answer"],
        "evidence": shown["evidence"],
    }
    a, b = I.quote_at(qa, sa), I.quote_at(qb, sb)
    if a is None or b is None:
        out["missing"] = "quote_missing"
        return out
    out["class"], out["quote_at"] = cls, {"a": a, "b": b}
    return out


def judge_facts(it: Mapping[str, Any], chunk_text: str) -> dict[str, Any]:
    """ⓚ1 → {facts[{no, kind, quote_at | None, missing | None}], none_reason, missing | None}. 사실 인용이 청크에 없으면 그 사실만 결측(§35.26 ⑤′)."""
    fs = it.get("facts")
    if not isinstance(fs, list):
        return {"facts": [], "none_reason": None, "missing": "format"}
    out = []
    nos: list[Any] = []
    for x in fs:
        if not isinstance(x, Mapping):
            out.append({"no": None, "kind": None, "quote_at": None, "missing": "format"})
            continue
        no, q, kind = x.get("no"), x.get("quote"), x.get("kind")
        nos.append(no)
        if (
            not (isinstance(no, int) and not isinstance(no, bool) and no >= 1)
            or kind not in G.QG_FACT_KINDS_V2
            or not isinstance(q, str)
        ):
            out.append(
                {
                    "no": no if isinstance(no, int) else None,
                    "kind": None,
                    "quote_at": None,
                    "missing": "format",
                }
            )
            continue
        at = I.quote_at(q, {"rendered": "", "answer": "", "evidence": chunk_text})
        out.append(
            {"no": no, "kind": kind, "quote_at": at, "missing": None if at else "quote_missing"}
        )
    bad_nos = len(set(nos)) != len(nos) or sorted(n for n in nos if isinstance(n, int)) != list(
        range(1, len(nos) + 1)
    )
    nr = it.get("none_reason")
    return {
        "facts": out,
        "none_reason": nr if isinstance(nr, str) else None,
        "missing": "format" if bad_nos else None,
    }


def judge_map(
    it: Mapping[str, Any], facts: Mapping[str, Any] | None, facts_sha: str | None, n_items: int
) -> dict[str, Any]:
    """ⓚ2 → {map[{item, fact_no | none}], missing | None, why}. 반입 검사(§35.26 ⑤′ + 설계 리뷰 022354Z ①): 짝 ⓚ1 판정이 같은 반입 목록에 있음 ·
    facts_file.sha256 = 반입한 ⓚ1 파일 sha(다르면 facts_file_mismatch — 재판독) · n_facts = ⓚ1 목록 길이 · fact_no ⊆ ⓚ1 번호 · item ⊆ 채택 문항 번호. 어기면 그 청크 결측."""
    if facts is None or facts_sha is None:
        return {"map": [], "missing": "facts_absent", "why": "짝 ⓚ1 판정 파일이 반입 목록에 없음"}
    ff = it.get("facts_file")
    got = str(ff.get("sha256") or "").split(":")[-1] if isinstance(ff, Mapping) else ""
    if got != facts_sha:
        return {
            "map": [],
            "missing": "facts_file_mismatch",
            "why": "ⓚ2 가 읽었다고 적은 사실 목록 파일 sha256 이 반입한 ⓚ1 파일과 다름 — 그 대응 세션을 다시 띄움",
        }
    nf = len(facts["facts"])
    m = it.get("map")
    if it.get("n_facts") != nf or not isinstance(m, list):
        return {"map": [], "missing": "format", "why": "n_facts ≠ ⓚ1 목록 길이 또는 map 꼴"}
    out = []
    valid = {x["no"] for x in facts["facts"] if x.get("no") is not None}
    seen = set()
    for x in m:
        item = x.get("item") if isinstance(x, Mapping) else None
        fn = x.get("fact_no") if isinstance(x, Mapping) else None
        if (
            not (isinstance(item, int) and 1 <= item <= n_items)
            or item in seen
            or not (fn == "none" or (isinstance(fn, int) and fn in valid))
        ):
            return {
                "map": [],
                "missing": "format",
                "why": "item 이 채택 문항 번호 밖·중복이거나 fact_no 가 ⓚ1 목록 밖",
            }
        seen.add(item)
        out.append({"item": item, "fact_no": fn})
    return {"map": sorted(out, key=lambda x: x["item"]), "missing": None, "why": None}


def judge_probe(it: Mapping[str, Any], shown: Mapping[str, str]) -> dict[str, Any]:
    """탐침 → {equiv[{text, quote_at, missing}], wrong[…], missing | None} — 보상 함수 실행은 하지 않음(not_run)."""
    out: dict[str, Any] = {"missing": None}
    for k in ("equiv", "wrong"):
        xs = it.get(k)
        if not isinstance(xs, list) or len(xs) > PROBE_EACH_MAX_V2:
            return {"equiv": [], "wrong": [], "missing": "format"}
        rows = []
        for x in xs:
            t, q = (x.get("text"), x.get("quote")) if isinstance(x, Mapping) else (None, None)
            if not isinstance(t, str) or not t.strip() or not isinstance(q, str):
                rows.append({"text_sha256": None, "quote_at": None, "missing": "format"})
                continue
            at = I.quote_at(q, shown)
            rows.append(
                {
                    "text_sha256": I.sha(t),
                    "quote_at": at,
                    "missing": None if at else "quote_missing",
                }
            )
        out[k] = rows
    return out


# ═════════════════════════════ 반입·지표(§35.26 ⑥⑧ 판 2) ═════════════════════════════


def build_inspection(
    judge: Mapping[str, Any],
    sheet_cid: str,
    got: Mapping[str, Any],
    files: Sequence[tuple[str, str, bytes]],
) -> dict[str, Any]:
    """판 2 반입 → {doc, items, copies}. 판 1 칸(셈·축·자기 일치·검증자 대비 …)은 문항 단위만으로 판 1 지표 함수가 셈(이름·뜻 그대로) ·
    판 2 칸(coverage · lang_codes · named_codes · easy_codes · pairs · probes · sessions · question_determinate · map_reread)을 더함."""
    sh, key = got["sheet"], got["key"]
    mode = str(sh["mode"])
    shown = {r["insp_id"]: r for r in got["inputs"]}
    kitem = {k["insp_id"]: k for k in key["items"]}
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
        cname = f"{sid}.json"
        copies[cname] = b
        flist.append(
            {
                "name": path,
                "copy": f"judgements/{cname}",
                "sha256": sha,
                "session": sid,
                "read": read,
                "items": len(doc["items"]),
            }
        )
    facts_of: dict[str, tuple[dict[str, Any], str]] = {}  # 청크 숨긴 번호 → (ⓚ1 판정, ⓚ1 파일 sha)
    for sid, (_path, sha, doc) in sorted(docs.items()):
        s = sess[sid]
        kind = str(s["kind"])
        for it in doc["items"]:
            iid = str(it["insp_id"])
            if kind in ("verify", "rationale"):
                judged, ro = axes_for(mode, kind)
                reads[(iid, s["read"])] = judge_item(it, judged, ro, shown[iid])
            elif kind == "pair":
                unit_reads[(iid, "pair")] = judge_pair(it, shown[iid])
            elif kind == "chunk_facts":
                r = judge_facts(it, str(shown[iid]["evidence"]))
                unit_reads[(iid, "facts")] = r
                facts_of[iid] = (r, sha)
            elif kind == "probe":
                unit_reads[(iid, "probe")] = judge_probe(it, shown[iid])
    for sid, (_path, _sha, doc) in sorted(docs.items()):
        if sess[sid]["kind"] != "chunk_map":
            continue
        for it in doc["items"]:
            iid = str(it["insp_id"])
            fx = facts_of.get(iid)
            unit_reads[(iid, "map")] = judge_map(
                it, fx[0] if fx else None, fx[1] if fx else None, len(kitem[iid]["items"])
            )
    # 판 1 지표 — 문항 단위만(쌍·청크·탐침 세션·키를 뺀 시트로)
    item_sessions = [s for s in sh["sessions"] if s["kind"] in ("verify", "rationale")]
    item_keys = [k for k in key["items"] if k["kind"] in ("verify", "rationale")]
    met = I.metrics({**sh, "sessions": item_sessions}, {**key, "items": item_keys}, reads)
    first = {
        i: reads[(i, "first")]
        for s in item_sessions
        if s["read"] == "first"
        for i in s["items"]
        if (i, "first") in reads
    }
    met.update(v2_metrics(sh, key, first, unit_reads))
    items = []
    for s in sh["sessions"]:
        for iid in s["items"]:
            k = kitem[iid]
            row: dict[str, Any] = {"insp_id": iid, "id": k.get("id"), "kind": k["kind"], "layer": k["layer"], "stratum": k["stratum"],
                                   "session": s["session"], "read": s["read"]}  # fmt: skip
            if "ids" in k:
                row["ids"] = list(k["ids"])
            kind = str(s["kind"])
            r = (
                reads.get((iid, s["read"]))
                if kind in ("verify", "rationale")
                else unit_reads.get(
                    (
                        iid,
                        {
                            "pair": "pair",
                            "chunk_facts": "facts",
                            "chunk_map": "map",
                            "probe": "probe",
                        }[kind],
                    )
                )
            )
            row["status"] = "judged" if r else "unreviewed"
            if r and kind in ("verify", "rationale"):
                row.update(result=r["result"], axes=r["axes"], reason=r["reason"], codes=r["codes"])
            elif r:
                row["unit"] = {k_: v for k_, v in r.items() if k_ != "reason"}
            items.append(row)
    items.sort(key=lambda x: (x["insp_id"], x["read"]))
    doc = {
        "rule": RULE, "grade": "UNDECIDED",
        "grade_why": "판정 품질 미정 — 자기 일치·심은 결함 탐지를 재기 전에는 사람 판단을 대신하지 않음(§35.26 ①) · 운영 경로는 이 산출을 읽지 않음",
        "mode": mode, "sheet_content_id": sheet_cid, "target_content_id": sh.get("target_content_id"), "answers_content_id": sh.get("answers_content_id"),
        "judge": dict(judge), "files": sorted(flist, key=lambda x: (x["session"], x["name"])), **met,
    }  # fmt: skip
    return {"doc": doc, "items": items, "copies": copies}


def v2_metrics(
    sh: Mapping[str, Any],
    key: Mapping[str, Any],
    first: Mapping[str, Mapping[str, Any]],
    unit_reads: Mapping[tuple[str, str], Mapping[str, Any]],
) -> dict[str, Any]:
    """판 2 지표(§35.26 ⑥ 〔CR9〕 칸 · ⑧ 판 2 지표 더함)."""
    kitem = {k["insp_id"]: k for k in key["items"]}
    mode = str(sh["mode"])

    def codes(axis: str) -> dict[str, int]:
        c: Counter[str] = Counter()
        for v in first.values():
            cell = v["axes"].get(axis)
            if cell is None:
                continue
            if v["codes"].get(axis):
                c[v["codes"][axis]] += 1
            elif cell["missing"] == "format":
                c["missing"] += 1
        return {**{k: c.get(k, 0) for k in SUBCODES_V2[axis]}, "missing": c.get("missing", 0)}

    qd = [
        v["axes"]["question_determinate"]
        for v in first.values()
        if "question_determinate" in v["axes"]
    ]
    qd_dec = [c for c in qd if not c["missing"]]
    pairs: dict[str, dict[str, int]] = {}
    for pf in ("dedup", "same_fact"):
        c: Counter[str] = Counter()
        for k in kitem.values():
            if k["kind"] != "pair" or k.get("pair_from") != pf:
                continue
            r = unit_reads.get((k["insp_id"], "pair"))
            if r is None:
                c["unreviewed"] += 1
            elif r["missing"]:
                c["undecided" if r["missing"] == "undecided" else "missing"] += 1
            else:
                c[str(r["class"])] += 1
        pairs[pf] = {k: c.get(k, 0) for k in (*PAIR_CLASSES_V2, "missing", "unreviewed")}
    # 포괄(§35.28 ④ inspection.json coverage — 판정자 분모 ⓑ)
    by_src: dict[str, dict[str, Any]] = {}
    reread: list[str] = []
    for k in sorted(
        (x for x in kitem.values() if x["kind"] == "chunk"), key=lambda x: x["insp_id"]
    ):
        iid = k["insp_id"]
        x = by_src.setdefault(
            str(k.get("source")),
            {
                "chunks": 0,
                "chunks_missing": 0,
                "eligible": 0,
                "covered": 0,
                "share": None,
                "items_unmapped": 0,
            },
        )
        x["chunks"] += 1
        f1, f2 = unit_reads.get((iid, "facts")), unit_reads.get((iid, "map"))
        if f2 is not None and f2["missing"] == "facts_file_mismatch":
            reread.append(iid)
        if f1 is None or f1["missing"] or f2 is None or f2["missing"]:
            x["chunks_missing"] += 1
            continue
        ok_nos = {f["no"] for f in f1["facts"] if not f["missing"]}
        x["eligible"] += len(ok_nos)
        x["covered"] += len(
            {m["fact_no"] for m in f2["map"] if m["fact_no"] != "none" and m["fact_no"] in ok_nos}
        )
        x["items_unmapped"] += sum(1 for m in f2["map"] if m["fact_no"] == "none")
    for x in by_src.values():
        x["share"] = round(x["covered"] / x["eligible"], 6) if x["eligible"] else None
    tot = {
        k: sum(v[k] for v in by_src.values())
        for k in ("chunks", "chunks_missing", "eligible", "covered", "items_unmapped")
    }
    tot["share"] = round(tot["covered"] / tot["eligible"], 6) if tot["eligible"] else None
    # 대응 세션 재판독 표시(설계 리뷰 022354Z ①) — 청크 숨긴 번호 → 그 ⓚ2 세션
    map_sess = {
        i: s["session"] for s in sh["sessions"] if s["kind"] == "chunk_map" for i in s["items"]
    }
    probes_n = {"equiv": 0, "wrong": 0}
    probes_missing = 0
    for k in kitem.values():
        if k["kind"] != "probe":
            continue
        r = unit_reads.get((k["insp_id"], "probe"))
        if r is None or r["missing"]:
            probes_missing += 1
            continue
        for kk in ("equiv", "wrong"):
            probes_n[kk] += sum(1 for x in r[kk] if not x["missing"])
    sessions = Counter(s["kind"] for s in sh["sessions"])
    return {
        "lang_codes": codes("language"),
        "named_codes": codes("closed_book_named") if mode == "cpt" else None,
        "easy_codes": codes("easy_risk") if mode != "cpt" else None,
        "question_determinate": {"judged": len(qd_dec), "fail": sum(1 for c in qd_dec if c["label"] == "fail"),
                                 "fail_share": round(sum(1 for c in qd_dec if c["label"] == "fail") / len(qd_dec), 6) if qd_dec else None},
        "pairs": pairs if mode == "cpt" else None,
        "pairs_note": "중복 탈락 쌍 가운데 distinct_cue = 다른 단서인데 버린 몫 · 쌍은 문항 합격에 넣지 않음",
        "coverage": {"by_source": dict(sorted(by_src.items())), "all": tot} if mode == "cpt" else None,
        "map_reread": {"chunks": sorted(reread), "sessions": sorted({map_sess[i] for i in reread if i in map_sess})},
        "probes": {"equiv": {"accepted": None, "rejected": None}, "wrong": {"accepted": None, "rejected": None},
                   "not_run": probes_n["equiv"] + probes_n["wrong"], "missing": probes_missing,
                   "why": "운영 보상 함수 사본(pmodel-verify mcq-2·trainset exam_rl 렌더 정본)이 생기기 전 — 표현만 받고 실행하지 않음(§35.31)"} if mode == "rl" else None,
        "sessions": {"item": sessions["verify"] + sessions["rationale"] - sum(1 for s in sh["sessions"] if s["read"] == "repeat"),
                     "repeat": sum(1 for s in sh["sessions"] if s["read"] == "repeat"), "pair": sessions["pair"],
                     "chunk_facts": sessions["chunk_facts"], "chunk_map": sessions["chunk_map"], "probe": sessions["probe"]},
        "cpt_pass_without_eval_axes": ({"pass": sum(1 for v in first.values() if v["result"] == "pass"), "of": len(first),
                                        "why": "판 2 CPT 축에는 easy_risk·distractor_valid 가 없어 문항 합격과 같음"} if mode == "cpt" else None),
    }  # fmt: skip
