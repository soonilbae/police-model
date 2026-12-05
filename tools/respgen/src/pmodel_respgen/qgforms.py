# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(K)
"""판 5 `qgen` 의 계약 상수 — 꼴 집합 `QG_FORMS_V1`(respgen.md §35.7) · 사실 종류 `QG_FACT_KINDS_V1`(§35.6 ②) · 꼴 배정 `qg-assign-1`(§35.8 ①).

용도(cpt·sft·rl)는 같은 함수를 쓴다 — 용도 프로필(설정 `qa.gen.<용도>`)이 바꾸는 것은 허용 꼴·사실 상한·과잉 생성 수·꼴 몫뿐(§35.4 · 교훈 §4.0.3).
정답 고정이 「코드」인 꼴은 반드시 코드 후보(qakit 사본)에 붙은 사실에서만 만들고, 「모델」 꼴(mcq4_p·ox_a·mcq4_a)은 SFT 에서만 — 후보 없는 사실도 받는다.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: 규칙 판 이름(계약 상수 — §35.3 표)
PLAN_RULE = "qg-plan-1"
ASSIGN_RULE = "qg-assign-1"
GEN_RULE = "qg-gen-1"
KEY_RULE = "qg-key-1"
SHUFFLE_RULE = "qg-shuffle-1"
CHECK_RULE = "qg-check-1"
RULES = (PLAN_RULE, ASSIGN_RULE, GEN_RULE, KEY_RULE, SHUFFLE_RULE, CHECK_RULE)
#: 판 2(§35.27 · §35.29 ⑤ 〔CR1〕 — 판 1 RULES 는 불변): 판 1 여섯 가운데 qg-gen-1·qg-check-1 자리를 qg-gen-2·qg-check-2 로 바꾸고 qg-think-2·plan-span-1 을 더한
#: 판 2 run 전용 목록(qgen 보고 rule_versions · QG_CONST_VERSIONS.rules)
GEN_RULE_V2 = "qg-gen-2"
CHECK_RULE_V2 = "qg-check-2"
THINK_RULE_V2 = "qg-think-2"
PLAN_SPAN_RULE = "plan-span-1"
RULES_V2 = (
    PLAN_RULE,
    ASSIGN_RULE,
    GEN_RULE_V2,
    KEY_RULE,
    SHUFFLE_RULE,
    CHECK_RULE_V2,
    THINK_RULE_V2,
    PLAN_SPAN_RULE,
)


#: 판 3(§35.32 ④ — 판 1 RULES·판 2 RULES_V2 는 불변): 판 2 목록에서 qg-gen-2·qg-check-2 를 qg-gen-3·qg-check-3 으로 바꾸고
#: 출처 특정 규칙 넷(src-mark-1 · dochead-1 · cite-scope-1 · art-of-span-1)을 더한 판 3 run 전용 목록
GEN_RULE_V3 = "qg-gen-3"
CHECK_RULE_V3 = "qg-check-3"
SRC_MARK_RULE = "src-mark-1"
DOCHEAD_RULE = "dochead-1"
CITE_SCOPE_RULE = "cite-scope-1"
ART_OF_SPAN_RULE = "art-of-span-1"
RULES_V3 = (
    PLAN_RULE,
    ASSIGN_RULE,
    GEN_RULE_V3,
    KEY_RULE,
    SHUFFLE_RULE,
    CHECK_RULE_V3,
    THINK_RULE_V2,
    PLAN_SPAN_RULE,
    SRC_MARK_RULE,
    DOCHEAD_RULE,
    CITE_SCOPE_RULE,
    ART_OF_SPAN_RULE,
)


def rules(v2: bool, v3: bool = False) -> tuple[str, ...]:
    if v3:
        return RULES_V3
    return RULES_V2 if v2 else RULES


def gen_rev(rule_versions: Mapping[str, Any] | None) -> int:
    """산출 머리 rule_versions → 생성 규칙 판(1 | 2 | 3). 판 3 은 판 2 의 모든 규칙을 가짐(§35.32 머리 「판 3 = 판 2 전부 + ①~⑤」)."""
    rv = rule_versions or {}
    if GEN_RULE_V3 in rv:
        return 3
    return 2 if GEN_RULE_V2 in rv else 1


MODES = ("cpt", "sft", "rl")

#: 사실 종류(§35.6 ② — D2-1007 「조문/정의/요건/효과/예외/수치·기간 등 다양 꼴」)
QG_FACT_KINDS_V1 = (
    "definition",
    "requirement",
    "effect",
    "exception",
    "number",
    "period",
    "subject",
    "procedure",
    "holding",
    "list",
)
#: 판 2 사실 종류(§35.27 ① — V1 + claim: 논문·교재 저자의 주장·해석 — 근거 문장에 「본다·주장한다·제안한다·생각된다」 같은 주장 표지)
QG_FACT_KINDS_V2 = (*QG_FACT_KINDS_V1, "claim")
#: 판 2 출처 표지가 필요한 사실 종류(qg.source_attributed 대상 — §35.27 ①)
ATTRIB_FACT_KINDS = ("holding", "claim")
#: 판 2 claim 질문의 출처 표지 닫힌 목록(§35.27 ① `QG_ATTRIB_V1` — 정규식 · 「…에 관한 연구는」 「…라는 견해에 따르면」 「…논문은 …라고 본다」 꼴).
#: 지시어 「이 글」 「위 논문」 은 판 1 qg.self_contained 가 그대로 막음(여기 목록과 무관)
QG_ATTRIB_V1 = (
    r"에\s?관한\s?연구(?:는|에서는|에\s?따르면)",
    r"(?:라는|는|다는)\s?견해(?:에\s?따르면|는|에서는|로는)",
    r"논문(?:은|는|에서는|에\s?따르면)",
    r"(?:저자|학자|연구자)(?:는|들은|에\s?따르면)",
)
#: 판 2 holding 질문의 판결 표지(§35.27 ① — 법원 이름과 함께 「판례·판결·판시」 가운데 하나)
QG_HOLDING_MARKS_V1 = ("판례", "판결", "판시")
#: 판 3 원천별 출처 표지 표(§35.32 ① `QG_SOURCE_MARKS_V1` — 계약 표의 행 · 질문에 반드시 넣을 것 · 재료 칸). 행 이름은 후보 기록 source_mark.row ·
#: 파라미터 source_specific_report_only 의 값. 원천 고르기(qgsource.row_of): 청크 metadata.doc_kind(precedent · law_main · admrul_main · *_annex) →
#: KCI(source kci 또는 문서 id 경로에 /kci/) → 그 밖 원천은 인용 판례 행(근거 문장이 판례를 인용할 때만 요구)
QG_SOURCE_MARKS_V1: dict[str, dict[str, Any]] = {
    "precedent": {"required": ["법원명", "사건번호|선고일"], "aux": ["사건명"], "material": ["src.법원명", "src.사건번호", "src.선고일자", "src.사건명"]},
    "law": {"required": ["법령명|약칭", "조"], "aux": ["항·호"], "material": ["src.법령명_한글", "src.법령명약칭", "art-of-span-1"]},
    "admrule": {"required": ["행정규칙명", "조"], "aux": ["규칙 종류"], "material": ["src.행정규칙명", "art-of-span-1"]},
    "annex": {"required": ["규칙(법령)명", "별표 번호|별표 제목"], "aux": [], "material": ["src.행정규칙명", "src.법령명_한글", "src.별표번호", "src.별표제목"]},
    "kci": {"required": ["논문 제목|인용 판례"], "aux": ["저자"], "material": ["metadata.doc_head(dochead-1)", "cite-scope-1"]},
    "cited_case": {"required": ["인용 사건번호(+인용 법원명)"], "aux": ["선고일"], "material": ["cite-scope-1"]},
}  # fmt: skip
SOURCE_MARK_ROWS = tuple(QG_SOURCE_MARKS_V1)
#: 판 3 인용 판례 사건 부호 닫힌 목록(§35.32 ③ ⓑ `QG_CASE_CODES_V1` — 법원 사건 부호. 정규식은 긴 부호부터 고름)
QG_CASE_CODES_V1 = (
    "도", "다", "누", "두", "므", "스", "마", "카", "허", "후", "나", "노", "모", "오", "초", "르", "브", "느", "드", "그", "라", "머", "무", "루", "아",
    "구합", "구단", "가합", "가단", "가소", "고합", "고단", "고정", "고약", "카합", "카단", "카기", "드합", "드단", "감도", "감노", "감고", "재도", "재다", "재노", "재누", "재두",
    "헌가", "헌나", "헌다", "헌라", "헌마", "헌바", "헌사", "헌아",
)  # fmt: skip
#: 판 2 빈 계획 사유 코드(§35.27 ④ `QG_EMPTY_REASONS_V1`)
QG_EMPTY_REASONS_V1 = ("method", "case_facts", "stats", "toc", "other")
#: 판 2 계획 지정 구절 길이(코드포인트 — §35.27 ① ⓑ `QG_PLAN_SPAN_V1` · 판 1 reverse_q 구간 상한 60 과 같은 값)
QG_PLAN_SPAN_V1 = (2, 60)

#: 꼴 표(§35.7). key = code(정답을 코드가 원문에서 고정) | model(모델이 쓴 정답 명제 — 검증 2회 일치가 필요, qverify) ·
#: cand = 그 꼴이 받는 코드 후보 종류(qakit CAND_KINDS — None 이면 후보 없는 사실도 받음) · shape = 모델이 내는 JSON 칸 묶음 ·
#: options = 보기 수(4지 = 4 · O/X 짝 = 2 · 없음 0) · chance = 우연 정답률(§35.7 표 — 0 은 「≈0」) · verifier = 채점 함수 이름(받는 쪽 몫)
QG_FORMS_V1: dict[str, dict[str, Any]] = {
    "span_q": {"modes": ("cpt",), "key": "code", "cand": ("definition", "conclusion", "subject"), "shape": "question",
               "options": 0, "chance": 0.0, "verifier": "span_contains"},
    "reverse_q": {"modes": ("cpt",), "key": "code", "cand": ("definition", "subject"), "shape": "question",
                  "options": 0, "chance": 0.0, "verifier": "span_contains"},
    "value_q": {"modes": ("cpt", "sft", "rl"), "key": "code", "cand": ("number", "boundary_pair", "value_set", "subject"),
                "shape": "question", "options": 0, "chance": 0.0, "verifier": "exact_match"},
    "list_q": {"modes": ("cpt", "rl"), "key": "code", "cand": ("list",), "shape": "question",
               "options": 0, "chance": 0.0, "verifier": "set_f1"},
    "tf_fix": {"modes": ("cpt",), "key": "code", "cand": ("number", "boundary_pair", "subject", "definition"),
               "shape": "statement", "options": 0, "chance": 0.5, "verifier": "truefalse_fix"},
    "mcq4_v": {"modes": ("cpt", "sft", "rl"), "key": "code", "cand": ("number", "boundary_pair", "subject", "definition"),
               "shape": "question", "options": 4, "chance": 0.25, "verifier": "mcq-2"},
    "ox_k": {"modes": ("sft",), "key": "code", "cand": ("number", "boundary_pair", "subject", "definition"),
             "shape": "statement", "options": 0, "chance": 0.5, "verifier": "ox"},
    "ox_pair": {"modes": ("rl",), "key": "code", "cand": ("number", "boundary_pair", "subject", "definition"),
                "shape": "statement", "options": 2, "chance": 0.5, "verifier": "ox_pair"},
    "mcq4_p": {"modes": ("sft",), "key": "model", "cand": None, "shape": "mcq_prop", "options": 4, "chance": 0.25,
               "verifier": "mcq-2"},
    "ox_a": {"modes": ("sft",), "key": "model", "cand": None, "shape": "ox_scene", "options": 0, "chance": 0.5,
             "verifier": "ox", "a_point": True},
    "mcq4_a": {"modes": ("sft",), "key": "model", "cand": None, "shape": "mcq_scene", "options": 4, "chance": 0.25,
               "verifier": "mcq-2", "a_point": True},
    "apply_q": {"modes": ("cpt",), "key": "code", "cand": ("number", "boundary_pair"), "shape": "question",
                "options": 0, "chance": 0.0, "verifier": "span_contains"},
}  # fmt: skip
FORMS = tuple(QG_FORMS_V1)
#: 모델 출력 JSON 칸(꼴 모양별 — 평탄 스키마, §35.8 ② 「보이는 답 글 A 의 JSON 하나」)
SHAPE_KEYS: dict[str, tuple[str, ...]] = {
    "question": ("question",),
    "statement": ("statement",),
    "mcq_prop": ("question", "correct", "wrong"),
    "mcq_scene": ("scene", "question", "correct", "wrong"),
    "ox_scene": ("scene", "statement_true", "statement_false"),
}
#: SFT 꼴 몫 묶음(§35.18 `form_shares` — mcq4 = mcq4_v + mcq4_p + mcq4_a)
SHARE_GROUP = {
    "mcq4_v": "mcq4",
    "mcq4_p": "mcq4",
    "mcq4_a": "mcq4",
    "ox_k": "ox",
    "ox_a": "ox",
    "value_q": "short",
}
SCENARIO_FORMS = ("mcq4_a",)  # 상황 4지(§35.18 scenario_mcq_max_share 의 분자)
#: 질문 틀(설계 범위 — 꼴마다 셋 이상, sha256("tmpl:<seed>:<자리 id>") 에서 돌려 씀. 모델에게 「이 틀로」가 아니라 「이런 틀 하나」로 줌)
QG_TEMPLATES_V1: dict[str, tuple[str, ...]] = {
    "span_q": ("…에서 …은(는) 무엇입니까?", "…에 해당하는 것은 무엇입니까?", "…을(를) 무엇이라고 합니까?"),
    "reverse_q": ("…이란 무엇입니까?", "…에 대해 정한 내용은 무엇입니까?", "…은(는) 어떤 일을 하여야(할 수) 합니까?"),
    "value_q": ("…은(는) 얼마입니까?", "…의 기간은 어떻게 됩니까?", "…을(를) 하는 주체는 누구입니까?"),
    "list_q": ("…에 해당하는 것을 모두 쓰십시오.", "…의 요건을 빠짐없이 나열하십시오.", "…에 해당하는 항목은 무엇입니까?"),
    "tf_fix": ("~한다 꼴의 평서문 한 문장", "~할 수 있다·~하여야 한다 꼴을 살린 평서문 한 문장", "법령 이름과 조문을 앞세운 평서문 한 문장"),
    "mcq4_v": ("다음 중 …은(는) 무엇입니까?", "…에 해당하는 것은 어느 것입니까?", "…으로 옳은 것은 무엇입니까?"),
    "ox_k": ("~한다 꼴의 평서문 한 주장", "~할 수 있다·~하여야 한다 꼴을 살린 평서문 한 주장", "법령 이름과 조문을 앞세운 평서문 한 주장"),
    "ox_pair": ("~한다 꼴의 평서문 진술 틀 하나", "법령 이름과 조문을 앞세운 진술 틀 하나", "~하여야 한다 꼴을 살린 진술 틀 하나"),
    "mcq4_p": ("…에 관한 설명으로 옳은 것은?", "…에 대한 다음 설명 중 옳은 것은?", "…에 관하여 옳은 것은 무엇입니까?"),
    "ox_a": ("짧은 사안 두세 문장 + 「이 경우 … 한 주장」", "짧은 사안 + 판단 한 문장", "경찰관 A 가 겪은 짧은 사안 + 판단 한 문장"),
    "mcq4_a": ("짧은 사안 + 「이 경우 옳은 조치는?」", "짧은 사안 + 「이때 적용되는 기준으로 옳은 것은?」", "경찰관 A 의 짧은 사안 + 「옳은 것은?」"),
    "apply_q": ("「경찰관 A 가 …한 경우 …은 무엇입니까?」", "「…한 상황에서 …은 얼마입니까?」", "「경찰관 A 가 …하려면 …은 언제까지입니까?」"),
}  # fmt: skip
#: 상황 적용 꼴에서 사안이 이미 법적 결론·끝난 조치를 사실로 주는 표현(§35.10 `qg.scenario_decides` — 문자열 규칙)
QG_SCENE_BAN_V1 = (
    "적법하다",
    "적법한",
    "위법하다",
    "위법한",
    "체포하였다",
    "체포했다",
    "구속하였다",
    "구속했다",
    "처벌받았다",
    "유죄",
    "무죄",
)
#: O/X 짝(ox_pair)의 사용자 질문 줄 — 진술 둘을 보기 칸에(§35.7 · 과제 하나·보상 둘 다 맞아야 1)
QG_OX_PAIR_STEM_V1 = "다음 두 진술이 각각 옳으면 O, 틀리면 X 를 고르십시오."
#: 첫 파일럿에서 「보고만」으로 둘 수 있는 검사(§35.10 거름 권한 표의 「새 의미 검사」 묶음 + qverify 축 질문 이름) — 그 밖을
#: checks_report_only 에 넣으면 param_invalid(구조·운영된 규칙은 처음부터 탈락 — 채택 규칙의 면제)
REPORT_ONLY_ALLOWED = (
    "qg.scope_kept",
    "qg.distractor_rules",
    "qg.option_len_cv",
    "qg.scenario_decides",
    "qg.seed_copy",
    "qv.axis.scope_narrow",
    "qv.axis.modality_same",
    "qv.axis.general_knowledge",
)
#: 원문에서 읽는 사실 종류(코드 후보 종류 → 사실 종류의 기본값 — 모델이 고른 종류가 우선, 이 표는 기록·꼬리표에)
CAND_FACT_KIND = {
    "number": "number",
    "boundary_pair": "number",
    "value_set": "number",
    "subject": "subject",
    "definition": "definition",
    "list": "list",
    "conclusion": "holding",
}
_PERIOD_UNITS = ("일", "개월", "월", "년", "주", "시간", "분")


def fact_kind_of(cand_kind: str, span: str) -> str:
    """코드 후보 → 사실 종류 — 수치 가운데 기간 단위(일·개월·년·주·시간·분)는 period."""
    k = CAND_FACT_KIND.get(cand_kind, "number")
    if k == "number" and any(u in span for u in _PERIOD_UNITS):
        return "period"
    return k


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def canon(x: Any) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def forms_for(profile: Any, mode: str, stratum: str | None) -> list[str]:
    """프로필이 허용하는 꼴(원천 갈래별 표 또는 목록) ∩ 그 용도의 꼴(QG_FORMS_V1) — 순서는 QG_FORMS_V1 순."""
    raw = profile.forms
    allowed = (raw.get(stratum or "") or []) if isinstance(raw, Mapping) else list(raw)
    return [f for f in FORMS if f in allowed and mode in QG_FORMS_V1[f]["modes"]]


# ───────────────────────────── 꼴 배정 qg-assign-1 ─────────────────────────────


@dataclass(frozen=True)
class FactForms:
    """사실 하나에 쓸 수 있는 꼴(코드 열쇠·후보 종류·a_point·근거 닫기를 모두 본 뒤)."""

    chunk_id: str
    fact_id: str
    feasible: tuple[str, ...]


def order_key(seed: int, chunk_id: str, fact_id: str, form: str) -> str:
    """배정 순서 sha256("qg:<seed>:<chunk_id>:<fact_id>:<꼴>")(§35.8 ①)."""
    return sha(f"qg:{seed}:{chunk_id}:{fact_id}:{form}")


def assign_cpt(facts: Sequence[FactForms], *, seed: int, per_fact: int) -> list[list[str]]:
    """CPT — 사실마다 서로 다른 꼴 `per_fact` 개. 청크 안 서로 다른 꼴 수를 min(4, 사실별 가능 꼴 합집합)까지 먼저 채움:
    앞 사실이 이미 쓴 꼴은 그 목표에 닿기 전까지 뒤로 미룸(그다음은 해시 순 — D2-1007 「4종 이상」 · 리뷰 084019Z 지적 3)."""
    union = {f for x in facts for f in x.feasible}
    target = min(4, len(union))
    used: set[str] = set()
    out: list[list[str]] = []
    for x in facts:
        picked: list[str] = []
        for _ in range(min(per_fact, len(x.feasible))):
            rest = [f for f in x.feasible if f not in picked]
            fill = len(used) < target
            rest.sort(key=lambda f: (fill and f in used, order_key(seed, x.chunk_id, x.fact_id, f)))
            picked.append(rest[0])
            used.add(rest[0])
        out.append(picked)
    return out


class ShareState:
    """SFT·RL 꼴 배정의 run 누적 셈(§35.8 ① — 몫 목표에서 가장 모자란 꼴부터 · 상황 4지 상한)."""

    def __init__(self, shares: Mapping[str, float] | None, scenario_max: float | None) -> None:
        self.shares = dict(shares or {})
        self.scenario_max = scenario_max
        self.by_group: dict[str, int] = dict.fromkeys(self.shares, 0)
        self.scenario = 0
        self.n = 0

    def pick(self, x: FactForms, *, seed: int) -> str | None:
        cands = list(x.feasible)
        if self.scenario_max is not None:
            cands = [
                f
                for f in cands
                if f not in SCENARIO_FORMS
                or (self.scenario + 1) <= self.scenario_max * (self.n + 1)
            ]
        if not cands:
            return None
        if self.shares:
            in_groups = [f for f in cands if SHARE_GROUP.get(f) in self.shares]
            pool = in_groups or cands

            def deficit(f: str) -> float:
                g = SHARE_GROUP.get(f)
                return (
                    self.shares[g] * (self.n + 1) - self.by_group[g] if g in self.shares else -1.0
                )

            best = max(deficit(f) for f in pool)
            pool = [f for f in pool if deficit(f) == best]
        else:
            pool = cands
        f = min(pool, key=lambda f: order_key(seed, x.chunk_id, x.fact_id, f))
        self.n += 1
        g = SHARE_GROUP.get(f)
        if g in self.by_group:
            self.by_group[g] += 1
        if f in SCENARIO_FORMS:
            self.scenario += 1
        return f


def template_of(seed: int, slot_id: str, form: str, i: int) -> int:
    """후보 i 번의 질문 틀 번호 — sha256("tmpl:<seed>:<자리 id>") 에서 시작해 차례로(과잉 생성은 다른 틀 — §35.8 ①)."""
    n = len(QG_TEMPLATES_V1[form])
    return (int(sha(f"tmpl:{seed}:{slot_id}")[:8], 16) + i) % n


# ───────────────────────────── 상수 판 사전 ─────────────────────────────

_HERE = Path(__file__).resolve().parent
QAGEN_COPY_DIR = _HERE / "_qagen"


def qagen_copy_files() -> dict[str, str]:
    """사본 묶음의 {상대 경로: sha256} — 이 묶음 자신의 __init__.py 는 빼고(respgen 것)."""
    out: dict[str, str] = {}
    for p in sorted(QAGEN_COPY_DIR.rglob("*.py")):
        rel = p.relative_to(QAGEN_COPY_DIR).as_posix()
        if rel == "__init__.py" or "__pycache__" in rel:
            continue
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def const_versions(
    prompt_sha: str,
    *,
    v2: bool = False,
    prompt_v2_sha: str | None = None,
    v3: bool = False,
    prompt_v3_sha: str | None = None,
) -> dict[str, Any]:
    """`QG_CONST_VERSIONS`(§35.20 — 실행 열쇠·산출 머리의 규칙 상수 판 사전). v2(§35.29 ⑤): 판 2 run 만 판 2 상수를 더함(판 1 run 사전 그대로).
    v3(§35.32 ④): 판 2 사전에서 qg-gen-2·qg-check-2·QG_PROMPT_V2 를 빼고 판 3 키(규칙 넷 · QG_PROMPT_V3 · QG_SOURCE_MARKS_V1 · QG_CASE_CODES_V1)를 더함."""
    d = _const_versions_v1(prompt_sha)
    if not (v2 or v3):
        return d
    if v3:
        d = _const_versions_v2(d, None)
        for k in (GEN_RULE_V2, CHECK_RULE_V2, "QG_PROMPT_V2"):
            d.pop(k, None)
        d["rules"] = list(RULES_V3)
        d.update({
            GEN_RULE_V3: GEN_RULE_V3, CHECK_RULE_V3: CHECK_RULE_V3, SRC_MARK_RULE: SRC_MARK_RULE, DOCHEAD_RULE: DOCHEAD_RULE,
            CITE_SCOPE_RULE: CITE_SCOPE_RULE, ART_OF_SPAN_RULE: ART_OF_SPAN_RULE, "QG_PROMPT_V3": prompt_v3_sha,
            "QG_SOURCE_MARKS_V1": sha(canon(QG_SOURCE_MARKS_V1)), "QG_CASE_CODES_V1": list(QG_CASE_CODES_V1),
        })  # fmt: skip
        return d
    return _const_versions_v2(d, prompt_v2_sha)


def _const_versions_v2(d: dict[str, Any], prompt_v2_sha: str | None) -> dict[str, Any]:
    from . import insp2 as INSP  # noqa: PLC0415
    from . import qvrun as QVR  # noqa: PLC0415

    d["rules"] = list(RULES_V2)
    d.update({
        GEN_RULE_V2: GEN_RULE_V2, CHECK_RULE_V2: CHECK_RULE_V2, THINK_RULE_V2: THINK_RULE_V2, PLAN_SPAN_RULE: PLAN_SPAN_RULE,
        QVR.PICK_RULE_V2: QVR.PICK_RULE_V2, QVR.COV_RULE_V2: QVR.COV_RULE_V2,
        "QG_FACT_KINDS_V2": list(QG_FACT_KINDS_V2), "QG_PROMPT_V2": prompt_v2_sha, "QG_ATTRIB_V1": list(QG_ATTRIB_V1),
        "QG_HOLDING_MARKS_V1": list(QG_HOLDING_MARKS_V1), "QG_EMPTY_REASONS_V1": list(QG_EMPTY_REASONS_V1),
        "QG_PLAN_SPAN_V1": list(QG_PLAN_SPAN_V1), "QG_INSPECT_AXES_V2": sha(canon(INSP.QG_INSPECT_AXES_V2)),
    })  # fmt: skip
    return d


def _const_versions_v1(prompt_sha: str) -> dict[str, Any]:
    from . import consts as K  # noqa: PLC0415
    from ._qagen import qakit as QK  # noqa: PLC0415
    from ._qagen._vendor.pmodel_gen import factcheck as FC  # noqa: PLC0415

    return {
        "rules": list(RULES),
        "QG_FORMS_V1": sha(canon(QG_FORMS_V1)),
        "QG_FACT_KINDS_V1": list(QG_FACT_KINDS_V1),
        "QG_TEMPLATES_V1": sha(canon(QG_TEMPLATES_V1)),
        "QG_SCENE_BAN_V1": list(QG_SCENE_BAN_V1),
        "QG_OX_PAIR_STEM_V1": QG_OX_PAIR_STEM_V1,
        "QG_PROMPT_V1": prompt_sha,
        "qagen_copy": sha(canon(qagen_copy_files())),
        "qakit": QK.QAKIT_VERSION,
        "factcheck": FC.CHECKER_VERSION,
        "numnorm": FC.NUMNORM,
        "RW_MIN_HANGUL_V1": K.RW_MIN_HANGUL_V1,
        "OPTION_LEN_CV_MAX": OPTION_LEN_CV_MAX,
    }


#: 4지 보기 길이 변동계수 상한(§35.4 표 「보기 균형」 — SFT·RL 거름 · CPT 기록)
OPTION_LEN_CV_MAX = 0.25
