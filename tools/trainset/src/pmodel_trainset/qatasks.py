# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(D·VP·VN)
"""QA 과제 후보 짓기(구현 회차 3·4) — T1 115 쟁점 · T2/T2′ 법령 문답 · T3 MRC(스팬·예/아니오·보기·답 없음) · T3′ 「답 없음」 선호 쌍 ·
T11 판결·결정·해석례 문답·요약 · T13 민사 판결 문답(회차 3) · T4 019 주문 라벨 · T5 019 죄명 · T8 019 참조조문 · T12 해석례 극성(회차 4)
(docs/tools/trainset.md §5 표·§5.1~§5.4·§5.7·§5.9·§5.10·§6.3).

정답은 언제나 원천이 적어 둔 필드(극성 표지·조 번호·스팬·보기 번호·답 없음 표시·그럴듯한 스팬·사람 답)에서만 — 모델 호출 0.
이 모듈은 후보와 「과제 판정 사유」만 낸다. 경계(B1~B7)·채널(지시학습·강화학습·선호 쌍)별 빠짐·답 없음 몫은 `build.py` 가 가른다.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Container, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from . import articles
from . import disposal as DP
from . import doctasks as D
from . import interp as IP
from . import prepview as VP
from ._vendor.pmodel_verify import norms as VN

# ── 틀 판 tmpl-1(계약 상수 — 이 도구의 지시 글) ──
ISSUE_SFT_TMPL = "다음 글을 읽고 질문의 쟁점에 대한 판단(긍정 또는 부정), 그 근거, 참조조문을 쓰십시오.\n\n{doc}\n\n질문: {question}"
ISSUE_RL_TMPL = (
    "다음 질문의 쟁점에 대한 판단(긍정 또는 부정)과 참조조문을 쓰십시오.\n\n질문: {question}"
)
ISSUE_RL_TAIL = (
    "\n\n마지막 줄에 「답: 판단: 긍정|부정 / 참조조문: <법령 이름 제N조>, …」 꼴로 적으십시오."
)
LAWQA_UNIT_TMPL = "[근거 조문] 「{law}」 {key}{title}\n{body}"
LAWQA_RL_TMPL = "다음 질문에 답하는 데 근거가 되는 조문은 무엇입니까? 「법령 이름 제N조」 꼴로 적으십시오.\n\n질문: {question}"
LAWQA_MCQ_TMPL = "다음 질문에 답하는 데 근거가 되는 「{law}」의 조문은 무엇입니까?\n{question}"
MRC_TMPL = "다음 글을 읽고 질문에 답하십시오. 글에서 답을 찾을 수 없으면 「{abstain}」이라고 답하십시오.\n\n{passage}\n\n질문: {question}"
MRC_BOOL_TMPL = (
    "다음 글을 읽고 질문에 「예」 또는 「아니오」로 답하십시오.\n\n{passage}\n\n질문: {question}"
)
MRC_CHOICE_TMPL = (
    "다음 글을 읽고 보기 가운데 질문의 답을 고르십시오.\n\n{passage}\n\n질문: {question}"
)
SUM_DEFAULT = "위 글을 요약하십시오."
DISP_TMPL = (
    "다음 판결문(문서 머리와 주문을 뺀 글)을 읽고, 이 판결의 주문에 해당하는 것을 아래 라벨 가운데에서 모두 고르십시오.\n"
    "라벨: {labels}\n\n{doc}"
)
CHARGE_TMPL = "다음 형사 사건의 기초사실을 읽고 죄명을 모두 적으십시오.\n\n{facts}"
REF019_TMPL = "다음 사건의 기초사실을 읽고 적용될 법령 조문을 모두 적으십시오.\n\n{facts}"
INTERP_TMPL = "다음 법령 해석 질의에 「{yes}」 또는 「{no}」로 먼저 답한 뒤 회답을 쓰십시오.\n\n질의: {question}"
SET_RL_TAIL = "\n\n마지막 줄에 「답: <항목>, <항목>, …」 꼴로 적으십시오."
ITEM_SPLIT = re.compile(
    r"[,，、;；\n]"
)  # 검증기 set-f1-1 의 항목 가름과 같은 글자(pmodel-verify norms._ITEM_SPLIT)
P019 = "aihub_019"
P019_TASKS = ("disposition_labels", "charge_names", "reference_articles")
INTERP_SUBSETS = ("interp_qa", "interp_sum")
BOOL_ANSWER = {"yes": "예", "no": "아니오"}
ISSUE_ANSWER = {"yes": "긍정", "no": "부정"}
ABSTAIN = (
    VN.ABSTAIN_1
)  # 계약 상수 abstain-1 — T3 지시학습·강화학습·선호 쌍의 「답 없음」 답(같은 문구)
SMCLASS = re.compile(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?")
CIVIL_EXCLUDED_INSTRUCTION = "법조문"  # 민사 지시 유형 「법조문, 법조항 등 제시 case」(config qa.civil_prec_qa 주석 — 결정 D2-0099 ⑦)
PAIR_TASK = "mrc_unanswerable_pair"

#: 과제 표(계약 §5) — 갈래 · 꼴 · 강화학습(검증기·인수, 없으면 None)
QA_TASKS: Mapping[str, Mapping[str, Any]] = {
    "aihub_115_issue": {"family": "case", "form": "polarity", "rl": {"ref": "issue-1", "args": {}}},
    "aihub_115_criminal_issue": {"family": "case", "form": "polarity", "rl": {"ref": "issue-1", "args": {}}},
    "criminal_statute_qa": {"family": "norm", "form": "open", "rl": {"ref": "exact-1", "args": {"norm": "article"}}},
    "admin_statute_qa": {"family": "norm", "form": "open", "rl": {"ref": "exact-1", "args": {"norm": "article"}}},
    "mrc_span": {"family": "reading", "form": "span", "rl": {"ref": "mrc-1", "args": {}}},
    "mrc_boolean": {"family": "reading", "form": "polarity", "rl": None},
    "mrc_choice": {"family": "reading", "form": "mcq", "rl": {"ref": "mrc-1", "args": {}}},
    "mrc_unanswerable": {"family": "reading", "form": "unanswerable", "rl": {"ref": "mrc-1", "args": {"unanswerable": True}}},
    PAIR_TASK: {"family": "reading", "form": "unanswerable", "rl": None},
    "judgment_qa": {"family": "case", "form": "open", "rl": None},
    "judgment_sum": {"family": "case", "form": "summary", "rl": None},
    "decision_qa": {"family": "case", "form": "open", "rl": None},
    "decision_sum": {"family": "case", "form": "summary", "rl": None},
    "interp_qa": {"family": "interpretation", "form": "open", "rl": None},
    "interp_sum": {"family": "interpretation", "form": "summary", "rl": None},
    "civil_judgment_qa": {"family": "case", "form": "open", "rl": None},
    "disposition_labels": {"family": "label", "form": "set", "rl": {"ref": "set-f1-1", "args": {"item": "label"}}},
    "charge_names": {"family": "label", "form": "set", "rl": {"ref": "set-f1-1", "args": {"item": "charge"}}},
    "interp_polarity": {"family": "interpretation", "form": "polarity", "rl": None},
}  # fmt: skip
#: 과제 → 장부 채널(sft = 지시학습, sft_mcq = T2′ 4지 지시학습, rl = 강화학습, pref = 「답 없음」 쌍, pref_answer = 반대 쌍 재료)
CHANNELS: Mapping[str, tuple[str, ...]] = {
    **{t: ("sft", "rl") if v["rl"] else ("sft",) for t, v in QA_TASKS.items()},
    "criminal_statute_qa": ("sft", "sft_mcq", "rl"),
    "admin_statute_qa": ("sft", "sft_mcq", "rl"),
    PAIR_TASK: ("pref", "pref_answer"),
}
#: 원천 하위(metadata.subset) → 요청 과제 이름(config trainset.tasks 의 값). 115 형사 분류는 산출 이름을 도구가 가름
_DOCQA = {
    "prec_qa": "judgment_qa", "prec_sum": "judgment_sum", "decision_qa": "decision_qa",
    "decision_sum": "decision_sum", "interp_qa": "interp_qa", "interp_sum": "interp_sum",
}  # fmt: skip
SUBSET_TASK: Mapping[str, Mapping[str, str]] = {
    "aihub_115": {"issue_qa": "aihub_115_issue"},
    "aihub_criminal": {"law_qa": "criminal_statute_qa", **_DOCQA},
    "aihub_admin": {"law_qa": "admin_statute_qa", **_DOCQA},
    "aihub_mrc016": {
        "span_extraction": "mrc_span", "span_extraction_how": "mrc_span", "tableqa": "mrc_span",
        "text_entailment": "mrc_boolean", "multiple_choice": "mrc_choice", "unanswerable": "mrc_unanswerable",
    },
    "aihub_mrc151": {
        "span_extraction": "mrc_span", "span_extraction_how": "mrc_span", "tableqa": "mrc_span",
        "text_entailment": "mrc_boolean", "multiple_choice": "mrc_choice",
    },
    "aihub_news_mrc": {
        "span_extraction": "mrc_span", "span_inference": "mrc_span",
        "text_entailment": "mrc_boolean", "unanswerable": "mrc_unanswerable",
    },
}  # fmt: skip
#: QA 과제 판정 사유(장부 dropped 의 이름 — 계약 §5 표의 보류 이름 + 같은 뜻의 공통 이름)
QA_DROPS = (
    "triage_excluded",
    "prompt_missing",
    "answer_missing",
    "doc_ref_unresolved",
    "instruction_only",
    "answer_too_long",
    "answer_not_in_context",
    "polarity_unknown",
    "article_unparsed",
    "article_unlocated",
    "duplicate_option",
    "subset_out_of_scope",
    "instruction_type_excluded",
    "cited_article_missing",
    "no_plausible_span",
    "pairs_off",
    "disposal_unlocated",
    "disposal_unmapped",
    "facts_unlocated",
    "polarity_undetermined",
    "doc_ref_repeat",
)
#: 사람 검수 관문으로 빠지는 이름(계약 §5.9 — 과제 전체 보류. 다른 판정을 다 지난 후보에만 붙음)
REVIEW_DROPS = ("review_pending", "review_failed")
#: 사람 검수 관문이 걸린 과제
REVIEW_TASKS = ("interp_polarity", "deadline_calc")
#: 강화학습 채널에서만 빠지는 QA 이름
QA_RL_DROPS = ("choice_not_span", "multiline_span", "unanswerable_over_share")
#: 선호 쌍 채널에서만 빠지는 이름
PAIR_DROPS = ("pair_not_selected", "pair_unbalanced")


def requested(task: str) -> str:
    """산출 과제 이름 → 요청(config) 이름."""
    return "aihub_115_issue" if task == "aihub_115_criminal_issue" else task


@dataclass(frozen=True)
class Opts:
    """QA 과제가 읽는 파라미터(config 값 그대로)."""

    law_qa_context: str = "unit"
    qa_quality: Mapping[str, Any] = field(default_factory=dict)
    civil_prec_qa: str = "cited_article_must_exist_in_statute"
    llm_policy: Mapping[str, Any] = field(default_factory=dict)
    unknown_origin: str = "register_only"
    police_ministries: tuple[str, ...] = ()
    mrc_pairs: bool = True


# ───────────────────────────── 법령(statute) 색인 ─────────────────────────────


@dataclass
class Statute:
    doc_id: str
    law: str
    arts: dict[str, articles.Article]  # 조 열쇠 → 첫 조(삭제 조 제외)
    elig: list[str]  # T9 적격 조(derive 와 같은 판정) — T2′ 오답 보기
    text: str


def compact(s: str) -> str:
    return "".join(VN.nfc(str(s)).split())


def vn_law(name: str) -> str:
    """검증기 article-1 이 이 법령 이름을 읽은 꼴(「A 및 B 에 관한 법률」의 잘림까지 같게 — 인용 대조가 같은 함수로)."""
    ks = VN.article_keys(f"{name} 제1조")
    return ks[0].split("|", 1)[0] if ks else compact(name)


@dataclass
class StatuteIndex:
    by_name: dict[str, list[Statute]] = field(default_factory=dict)
    keyset: set[str] = field(
        default_factory=set
    )  # article-1 열쇠(법령 이름은 vn_law 꼴) — 민사 인용 조 실재 대조
    docs: dict[str, dict[str, Any]] = field(default_factory=dict)  # 법령 문서 id → 학습 뷰 문서

    @classmethod
    def of_docs(cls, docs: list[dict[str, Any]]) -> StatuteIndex:
        ix = cls()
        for d in sorted(docs, key=lambda x: x["id"]):
            if (d.get("metadata") or {}).get("doc_kind") != "law_main":
                continue
            did, law, text = str(d["id"]), D.law_name(d), str(d.get("text") or "")
            ix.docs[did] = d
            arts = articles.judge(text)
            first: dict[str, articles.Article] = {}
            for a in arts:
                if a.reason != "deleted" and a.key not in first:
                    first[a.key] = a
            st = Statute(did, law, first, [a.key for a in arts if a.reason is None], text)
            ix.by_name.setdefault(compact(law), []).append(st)
            vn = vn_law(law)
            ix.keyset |= {f"{vn}|{k}" for k in first}
        return ix

    def locate(self, title: str, key: str) -> Statute | None:
        """법령 이름(공백 무시) + 조 열쇠 → 그 조가 있는 첫 문서(문서 id 순)."""
        for st in self.by_name.get(compact(title), ()):
            if key in st.arts:
                return st
        return None


# ───────────────────────────── 공통 ─────────────────────────────


def article_key(sm: Any) -> str | None:
    """원천 조 칸(`smClass` — 뒤 공백이 붙은 값 268건 ㉠) → 「제N조[의M]」. 조 문법 밖이면 None."""
    m = SMCLASS.fullmatch(str(sm or "").strip())
    if m is None:
        return None
    return f"제{int(m.group(1))}조" + (f"의{int(m.group(2))}" if m.group(2) else "")


def origin_excluded(r: Mapping[str, Any], o: Opts) -> bool:
    """B6 기록 단위 — 생성 모델 출처 규칙(config qa.llm_generated_policy·qa.unknown_origin)이 학습을 허용하지 않는 기록."""
    meta = r.get("metadata") or {}
    om = meta.get("origin_method")
    model = str(meta.get("origin_model") or "").lower()
    if any(str(p).lower() in model for p in o.llm_policy.get("prohibited_models") or ()):
        return True
    if om in ("synthetic", "machine_noise"):
        return True
    if om in ("llm_permitted", "llm_assisted"):
        level = ((r.get("review") or {}).get("level")) or "none"
        if level == "none":
            return True  # 사람 검토 없는 모델 생성 — 등록만(qa.unknown_origin)·학습 허용은 검토가 있는 것만(reviewed_llm_train)
        return o.llm_policy.get("reviewed_llm_train") != "allow"
    return False


def _cut(doc: Mapping[str, Any]) -> bool:
    """학습 뷰가 이 문서에서 구간을 지웠나(prepview 의 사건 기록)."""
    ev = doc.get("_prep_events") or {}
    return any(k.startswith(("attribute:", "page_role:", "eval_passage")) for k in ev)


#: 학습 뷰가 문서를 뺀 사유(prepview 사건 이름) — 앞의 것이 먼저(measure trainset.boundary.marked_why)
VIEW_WHY = (
    "reserved_duplicate", "duplicate", "eval_overlap", "reserved_doc", "hygiene_fail", "mask_tag",
    "empty_view", "surrogate_comparison",
)  # fmt: skip


def view_why(doc: Mapping[str, Any]) -> str:
    ev = doc.get("_prep_events") or {}
    return next((k for k in VIEW_WHY if ev.get(k)), "other")


#: 지문 문서가 prep 의 중복 표시로만 빠졌으면 다시 쓰는 과제(사람 결정 D2-0505 ⑥ — MRC 계열. 평가와 겹치는 중복은 아래 `dup_only_passage` 가 거르고, B1~B4 가 따로 걸러짐)
DUP_PASSAGE_TASKS = frozenset({"mrc_span", "mrc_boolean", "mrc_choice", "mrc_unanswerable"}) | {
    "mrc_unanswerable_pair"
}
#: 019 에서 지문 문서의 중복 표시를 푸는 과제(사람 결정 D2-0520 ④) — 죄명(T5)·참조조문(T8)은 지문(판결문)을 프롬프트에 쓰지 않아(기초사실 칸) 중복 지문 문제가 없고,
#: 019 「중복」 문서의 대표는 019 밖(판례 코퍼스·115)이라 대표에는 019 의 라벨이 없다 → 대표가 **이 원천 밖**일 때만 풂(대표가 019 안이면 같은 판결의 라벨이 이미 나옴).
#: 주문 라벨(T4)은 판결문을 프롬프트에 쓰므로 그대로 B5. 평가 보존(B1)·차단목록·근접(B2~B4)·평가 겹침 표시는 그대로 거름
DUP_PASSAGE_019 = frozenset({"charge_names", "reference_articles"})


def dup_passage_allowed(task: str, source: str) -> bool:
    """이 과제·원천이 중복 표시로만 빠진 지문 문서를 다시 쓸 수 있나(MRC — D2-0505 ⑥, 019 T5·T8 — D2-0520 ④)."""
    return task in DUP_PASSAGE_TASKS or (source == P019 and task in DUP_PASSAGE_019)


def dup_only_passage(
    doc: Mapping[str, Any],
    mark: Mapping[str, Any] | None,
    *,
    rep_outside: Container[str] | None = None,
) -> bool:
    """지문 문서가 학습 뷰에서 **중복 표시로만** 빠졌나(D2-0505 ⑥). prep 은 사유를 하나만 사건으로 남기므로(`mark_drop` 의 첫째) 중복 앞의 사유가 가려질 수 있어
    ① 사건에 `duplicate`(대표가 아닌 문서 — 보존 문서의 중복 `reserved_duplicate` 는 아님)가 있고 다른 빠짐 사건이 없으며 ② 문서 표시에서 중복을 지워 보아도 빠짐(평가 겹침·위생 실패·가림 표지)이
    없을 때만 참. 표시를 못 읽으면(mark None) 거짓 — 보수 쪽. rep_outside(문서 id 모음)를 주면 ③ 중복의 대표 문서가 그 모음 밖일 때만 참(019 — D2-0520 ④)."""
    ev = doc.get("_prep_events") or {}
    if not ev.get("duplicate") or any(ev.get(k) for k in VIEW_WHY if k != "duplicate"):
        return False
    if mark is None:
        return False
    if rep_outside is not None:
        rep = (mark.get("dup") or {}).get("rep_id")
        if not isinstance(rep, str) or rep in rep_outside:
            return False
    return VP.mark_drop({**mark, "dup": None}) is None


#: 115 지시학습 지문에서 빼는 구간 — 정답(참조조문)·결론이 그대로 든 판결 요약 구간. 헤딩은 `## ` 한 줄(두 단계), 다음 `## ` 헤딩이나 끝까지.
#: `참조조문`·`판결요지` = 사람 결정 D2-0505 ⑤(판결문), `재결요지` = D2-0510 ②(재결문 머리 — 재결문 14,409 에는 앞의 둘이 없음)
ANSWER_SECTIONS = ("참조조문", "판결요지", "재결요지")
#: 재결문 `## 이유` 안에서 정답 참조조문이 줄줄이 적힌 「관계법령」 소절의 머리 줄 — 번호 표지(`4.` `４.`) 나 한글 표지(`가.`)로 시작하는 짧은 줄에 「관계법령」이 든 것(D2-0510 ②)
REASON_SECTION = "이유"
LAW_SUBSECTION_KEY = re.compile(
    r"관계\s*법령"
)  # 「관계 법령」 띄어쓰기 표기도(data-engineer 검증 — 213 문서)
LAW_SUBSECTION_MAX = 40
_NUM_MARK = re.compile(r"^[0-9\uff10-\uff19]+\s*\.")
_HAN_MARK = re.compile(r"^[가-하]\s*\.")
#: 소절 안에서 법 조문 인용이 아닌 괄호 번호 줄(`(1) 청구인 및 피청구인이 제출한 …`) — 인정사실·판단 글이 시작된 것이라 소절이 끝남(표지 `나.` 없이 이어진 문서 — data-engineer 검증)
_PAREN_ITEM = re.compile(r"^\(\d+\)\s")
_CITE = re.compile(r"제\s*\d+\s*조|「")


def _mark_class(line: str) -> str | None:
    """줄머리 표지의 종류 — `n`(번호 `4.`·전각 숫자 포함)·`h`(한글 `가.`)·없으면 None."""
    t = line.strip()
    if _NUM_MARK.match(t) or (
        t.isdigit() and len(t) <= 3
    ):  # 번호만 한 줄에 있고 `. 인정사실` 이 다음 줄로 쪼개진 꼴도 번호 표지
        return "n"
    if _HAN_MARK.match(t):
        return "h"
    return None


def cut_answer_sections(text: str) -> tuple[str, int]:
    """지문에서 정답이 든 구간을 뺀 (글, 뺀 글자 수): ① `## 참조조문`·`## 판결요지`·`## 재결요지` 구간(헤딩 줄부터 다음 `## ` 헤딩 앞까지) ② `## 이유` 안 「관계법령」 소절
    (머리 줄 = 번호·한글 표지로 시작하고 40자 이하이며 「관계법령」(띄어 쓴 「관계 법령」 포함)이 든 줄 — 같은 종류의 표지로 시작하는 다음 줄(한글 표지 소절은 번호 표지 줄에서도)이나 다음 `## ` 헤딩 앞까지. 번호 표지 소절 안의 `가.` 목록은 소절의 일부).
    뺀 자리의 빈 줄은 하나로 합침. 구간이 없으면 (원문 그대로, 0)."""
    lines = text.split("\n")
    keep: list[str] = []
    skipping = False
    section = ""
    sub_class: str | None = None  # 지금 빼는 관계법령 소절의 표지 종류(없으면 None)
    for ln in lines:
        if ln.startswith("## "):
            section = ln[3:].strip()
            skipping = section in ANSWER_SECTIONS
            sub_class = None
        elif section == REASON_SECTION and not skipping:
            mc = _mark_class(ln)
            if sub_class is not None and _PAREN_ITEM.match(ln.strip()) and not _CITE.search(ln):
                sub_class = None
            if sub_class is not None and (mc == sub_class or (mc == "n" and sub_class == "h")):
                sub_class = None  # 같은 종류의 다음 표지 — 소절 끝(한글 표지 소절은 위 단계 번호 표지 `5. 결 론` 에서도 끝남)
            if (
                sub_class is None
                and mc is not None
                and LAW_SUBSECTION_KEY.search(ln)
                and len(ln.strip()) <= LAW_SUBSECTION_MAX
            ):
                sub_class = mc
        if not skipping and sub_class is None:
            keep.append(ln)
    out = "\n".join(keep)
    if len(out) == len(text):
        return text, 0
    while "\n\n\n" in out:
        out = out.replace("\n\n\n", "\n\n")
    out = out.rstrip("\n") + ("\n" if text.endswith("\n") else "")
    return out, len(text) - len(out)


def _join(*parts: str | None) -> str:
    return "\n\n".join(p for p in parts if p)


def _uniq(xs: list[str]) -> list[str]:
    out: list[str] = []
    for x in xs:
        if x and x not in out:
            out.append(x)
    return out


@dataclass
class QaWorld:
    """QA 후보 재료 — 한 실행의 지문 문서(학습 뷰)·법령 색인·표시 겹 조회."""

    docs: Mapping[str, Mapping[str, Any]]  # 지문 문서 id → 학습 뷰 문서
    statute: StatuteIndex | None
    mark_of: Callable[[str], Mapping[str, Any] | None]
    opts: Opts
    seed: int
    want: set[str]  # 요청 과제 이름
    #: 지문 문서 id → 그 문서의 표시(중복만 빠진 지문 판정 — D2-0505 ⑥). None 이면 표시를 못 읽어 중복 지문을 다시 쓰지 않음
    doc_mark_of: Callable[[str], Mapping[str, Any] | None] | None = None
    #: T12 — 해석례 문서 id → 그 문서를 가리키는 해석례 기록 id 목록(id 순). 첫 기록이 과제를 내고 나머지는 doc_ref_repeat(같은 지문·같은 정답이 되풀이되지 않게)
    interp_group: dict[str, list[str]] = field(default_factory=dict)
    unused: Counter[str] = field(
        default_factory=Counter
    )  # 어느 요청 과제에도 들지 않은 기록(하위 → 수)


def qa_cands(records: list[dict[str, Any]], w: QaWorld) -> Iterator[D.Cand]:
    if "interp_polarity" in w.want:
        for r in records:
            ref = r.get("doc_ref") or {}
            if (r.get("metadata") or {}).get("subset") in INTERP_SUBSETS and ref.get("resolved"):
                w.interp_group.setdefault(str(ref.get("doc_id")), []).append(str(r["id"]))
        for ids in w.interp_group.values():
            ids.sort()
    for r in records:
        yield from _record(r, w)


def _base(
    r: Mapping[str, Any],
    task: str,
    w: QaWorld,
    *,
    passage_doc: bool = True,
    dup_passage_ok: bool = False,
    dup_rep_outside: bool = False,
) -> tuple[D.Cand, str | None, Mapping[str, Any] | None]:
    """공통 꼴 — (후보, 지문 글 | None, 학습 뷰 기록 | None). 지문 문서가 없으면 source_doc_id 는 doc_ref 값(없으면 빈 글).
    passage_doc = doc_ref 문서가 지문인가(법령 문답은 지문이 법령 입력의 조 글이라 doc_ref 문서의 학습 뷰 빠짐을 B5 로 보지 않음 — 보존 대조만).
    dup_passage_ok = 지문 문서가 prep 의 중복 표시로만 빠졌으면 B5 로 보지 않고 다시 씀(MRC — D2-0505 ⑥). 평가와 겹치는 중복은 보존·차단목록·근접(B1~B4)이 그대로 거름.
    dup_rep_outside = 그 중복의 대표 문서가 이 원천 문서(w.docs) 밖일 때만 다시 씀(019 T5·T8 — D2-0520 ④)."""
    ref = r.get("doc_ref") or {}
    did = str(ref.get("doc_id") or "") if ref.get("resolved") else ""
    doc = w.docs.get(did) if did else None
    c = D.Cand(
        task,
        did,
        str(r.get("source")),
        None,
        qa_id=str(r["id"]),
        group_id=str(r.get("group_id") or r["id"]),
    )
    mark = w.mark_of(str(r["id"]))
    view = r if mark is None else VP.record_view(r, mark)
    if view is None:
        c.marked = "record:" + str(VP.mark_drop(mark) or "eval_passage")
    if (
        passage_doc
        and doc is not None
        and (doc.get("labels") or {}).get("exclude_reason") is not None
    ):
        if (
            dup_passage_ok
            and w.doc_mark_of is not None
            and dup_only_passage(
                doc, w.doc_mark_of(did), rep_outside=w.docs if dup_rep_outside else None
            )
        ):
            c.passage_dup = True
        else:
            c.marked = c.marked or "passage:" + view_why(doc)
    if origin_excluded(r, w.opts):
        c.reason = "origin_excluded"
    elif ((r.get("triage") or {}).get("exclude_reason")) is not None:
        c.reason = "triage_excluded"
    return c, (str(doc.get("text") or "") if doc is not None else None), view


def _in_passage(
    texts: list[str], passage: str, doc: Mapping[str, Any] | None, c: D.Cand, w: QaWorld
) -> bool:
    """스팬 글이 학습 뷰 지문에 있나 — 없고 뷰가 구간을 지웠으면 B5(marked), 아니면 answer_not_in_context(config qa.quality)."""
    if any(t in passage for t in texts):
        return True
    if doc is not None and _cut(doc):
        c.marked = c.marked or "span_cut"
        return True
    if w.opts.qa_quality.get("answer_not_in_context") == "drop":
        c.reason = c.reason or "answer_not_in_context"
        return False
    return True


def _record(r: dict[str, Any], w: QaWorld) -> Iterator[D.Cand]:
    src = str(r.get("source"))
    sub = str((r.get("metadata") or {}).get("subset"))
    if src == P019:
        got = [t for t in P019_TASKS if t in w.want]
        if not got:
            w.unused[sub] += 1
        for t in got:
            c = _p019(r, t, w)
            if c is not None:
                yield c
        return
    task = (
        "civil_judgment_qa" if src == "aihub_civil" else (SUBSET_TASK.get(src, {}).get(sub) or "")
    )
    if sub in INTERP_SUBSETS and "interp_polarity" in w.want:
        yield _interp_polarity(r, w)
        if task not in w.want:
            return
    if task == "mrc_unanswerable":
        if not ({"mrc_unanswerable", PAIR_TASK} & w.want):
            w.unused[sub] += 1
            return
    elif task == "mrc_span":
        if not ({"mrc_span", PAIR_TASK} & w.want):
            w.unused[sub] += 1
            return
    elif task not in w.want:
        w.unused[sub] += 1
        return
    if task == "aihub_115_issue":
        yield from _issue(r, w)
    elif task in ("criminal_statute_qa", "admin_statute_qa"):
        yield from _lawqa(r, task, w)
    elif task.startswith("mrc_"):
        yield from _mrc(r, task, w)
    elif task == "civil_judgment_qa":
        yield _civil(r, w)
    else:
        yield _docqa(r, task, w)


# ───────────────────────────── T1 115 쟁점 ─────────────────────────────


def _issue(r: dict[str, Any], w: QaWorld) -> Iterator[D.Cand]:
    src = (r.get("metadata") or {}).get("src") or {}
    crim = str(src.get("class_name") or "").startswith("형사")
    task = "aihub_115_criminal_issue" if crim else "aihub_115_issue"
    c, passage, view = _base(r, task, w)
    c.chans = CHANNELS[task]
    if crim:
        c.share_tags = ("aihub_115_criminal_issue",)
    p = (view or r)["prompt"]
    q = str(p.get("question") or "").strip()
    pol = ISSUE_ANSWER.get(str((r.get("answer") or {}).get("polarity")))
    ev = next(
        (
            str(e.get("text") or "").strip()
            for e in r.get("evidence") or []
            if e.get("src_field") == "summ_pass"
        ),
        "",
    )
    refs = str(src.get("reference_rules") or "").strip()
    if c.reason is None:
        if passage is None:
            c.reason = "doc_ref_unresolved"
        elif not q:
            c.reason = "prompt_missing"
        elif pol is None:
            c.reason = "polarity_unknown"
    if c.reason is not None or passage is None or pol is None:
        yield c
        return
    head = f"판단: {pol}"
    body = head + (f"\n근거: {ev}" if ev else "") + (f"\n참조조문: {refs}" if refs else "")
    c.question, c.answer, c.polarity = q, pol, pol
    # 지시학습 지문에서 정답이 든 구간(`## 참조조문`·`## 판결요지`)을 뺌 — 정답 참조조문 44% 가 지문에 그대로였음(D2-0505 ⑤, 베끼기 방지)
    passage, c.cut_chars = cut_answer_sections(passage)
    c.sft_user, c.sft_assistant = ISSUE_SFT_TMPL.format(doc=passage, question=q), body
    c.context_mode, c.context_chars = "doc", len(passage)
    if ev:
        a = len(head) + len("\n근거: ")
        c.evidence_span = [a, a + len(ev)]
    keys, why = D.reference_keys(refs) if refs else ([], "reference_unparsed")
    if why is not None:
        c.rl_reason = why
    else:
        c.rl_expected = {"polarity": pol, "articles": D.render_keys(keys)}
        c.rl_user = ISSUE_RL_TMPL.format(question=q) + ISSUE_RL_TAIL
        c.rl_context_mode = "none"
        c.rl_forbid = tuple(x for x in (refs, ev) if x)
    yield c


# ───────────────────────────── T2 법령 문답 · T2′ 4지 ─────────────────────────────


def _lawqa(r: dict[str, Any], task: str, w: QaWorld) -> Iterator[D.Cand]:
    src = (r.get("metadata") or {}).get("src") or {}
    c, _passage, view = _base(r, task, w, passage_doc=False)
    c.chans = ("sft", "rl")
    m = D.Cand(
        task,
        c.doc_id,
        c.source,
        None,
        qa_id=c.qa_id,
        group_id=c.group_id,
        rid_suffix=":mcq",
        chans=("sft_mcq",),
        form="mcq",
    )
    m.marked, m.reason = c.marked, c.reason
    if c.doc_id:
        c.also_docs = m.also_docs = (
            c.doc_id,
        )  # doc_ref 문서(형사·행정 원천의 법령 문서)도 문서째 보존 대조
    if task == "criminal_statute_qa":
        c.share_tags = m.share_tags = ("criminal_statute_qa",)
    else:
        mins = {x.strip() for x in str(src.get("ministry") or "").split(",") if x.strip()}
        if mins & set(w.opts.police_ministries):
            c.share_tags = m.share_tags = ("admin_statute_qa_police",)
    p = (view or r)["prompt"]
    q = str(p.get("question") or "").strip()
    instr = str(p.get("instruction") or "").strip()
    ans = str((r.get("answer") or {}).get("text") or "").strip()
    key = article_key(src.get("smClass"))
    st = w.statute.locate(str(src.get("title") or ""), key) if (key and w.statute) else None
    if c.reason is None:
        if not q:
            c.reason = "prompt_missing"
        elif key is None:
            c.reason = "article_unparsed"
        elif st is None:
            c.reason = "article_unlocated"
    if c.reason is None and st is not None and key is not None:
        c.doc_id = m.doc_id = (
            st.doc_id
        )  # 지문 문서 = 근거 조가 든 법령 문서(조 단위 보존 B1 ② 가 (문서, 조)로 그대로 걸림)
        c.unit_key = m.unit_key = key
        a = st.arts[key]
        law = st.law
        # ── T2 지시학습(사람 답) ──
        c.question, c.answer = q, ans
        if not ans:
            c.reason = "answer_missing"
        elif len(ans) > int(w.opts.qa_quality.get("max_answer_chars_sft") or 10**9):
            c.reason = "answer_too_long"
        unit = LAWQA_UNIT_TMPL.format(
            law=law, key=key, title=f"({a.title})" if a.title else "", body=a.body
        )
        if w.opts.law_qa_context == "unit":
            c.sft_user = _join(instr, unit, f"질문: {q}")
            c.context_mode, c.context_chars = "unit", len(unit)
        else:
            c.sft_user = _join(instr, f"질문: {q}")
        c.sft_assistant = ans
        # ── T2 강화학습(지문 없음 — GE154) ──
        expect = f"{law} {key}"
        c.rl_user = LAWQA_RL_TMPL.format(question=q) + D.RL_TAIL
        c.rl_expected = expect
        c.rl_context_mode = "none"
        in_q = set(VN.article_keys(q, inherit=vn_law(law)))
        if VN.article_norm(expect) in in_q or re.search(rf"{re.escape(key)}(?!의\d)", compact(q)):
            c.rl_reason = "rl_answer_in_prompt"  # 질문에 정답 조가 듦(계약 §5 T2 — 강화학습만)
        # ── T2′ 4지(같은 법령의 다른 적격 조 3 — derive §3.1 의 sha256 규칙) ──
        wrong = D.distractors(st.doc_id, key, st.elig, w.seed)
        if len(wrong) < 3:
            m.reason = "too_few_articles"
        else:
            order = D.shuffle(m.rid, [key, *wrong], w.seed)
            letter = D.LETTERS[order.index(key)]
            stem = LAWQA_MCQ_TMPL.format(law=law, question=q)
            lines = "\n".join(f"{D.LETTERS[i]}. {t}" for i, t in enumerate(order))
            m.question, m.answer, m.options, m.letter = stem, key, order, letter
            m.qa_options = [{"text": t, "src_pos": None} for t in order]
            m.sft_user, m.sft_assistant = f"{stem}\n{lines}\n답:", f"{letter}. {key}"
    elif c.reason is not None:
        m.reason = c.reason
    if (
        m.reason is None
        and c.reason is not None
        and c.reason not in ("answer_missing", "answer_too_long")
    ):
        m.reason = c.reason
    yield c
    yield m


# ───────────────────────────── T3 MRC · T3′ 쌍 ─────────────────────────────


def _mrc(r: dict[str, Any], task: str, w: QaWorld) -> Iterator[D.Cand]:
    c, passage, view = _base(r, task, w, dup_passage_ok=True)
    ans = r.get("answer") or {}
    p = (view or r)["prompt"]
    q = str(p.get("question") or "").strip()
    doc = w.docs.get(c.doc_id) if c.doc_id else None
    c.context_mode = "embedded"
    if c.reason is None:
        if passage is None:
            c.reason = "doc_ref_unresolved"
        elif not q:
            c.reason = "prompt_missing"
    passage = passage or ""
    c.context_chars = len(passage)
    c.question = q
    mrc_user = MRC_TMPL.format(abstain=ABSTAIN, passage=passage, question=q)
    if task == "mrc_span":
        c.chans = CHANNELS[task] if "mrc_span" in w.want else ()
        c.pool = PAIR_TASK in w.want
        spans = _uniq([str(s.get("text") or "").strip() for s in ans.get("spans") or []])
        if c.reason is None and not spans:
            c.reason = "answer_missing"
        if c.reason is None:
            _in_passage(spans, passage, doc, c, w)
        if c.reason is None:
            c.answer = spans[0]
            c.sft_user, c.sft_assistant = mrc_user, spans[0]
            one = [
                t for t in spans if "\n" not in t
            ]  # 답 줄(answer-line-1)은 한 줄 — 여러 줄 스팬은 답 줄로 쓸 수 없음
            if one:
                c.rl_user, c.rl_expected, c.rl_check = mrc_user + D.RL_TAIL, one, q
            else:
                c.rl_reason = "multiline_span"
        yield c
    elif task == "mrc_boolean":
        c.chans = CHANNELS[task]
        pol = BOOL_ANSWER.get(str(ans.get("polarity")))
        if c.reason is None and pol is None:
            c.reason = "polarity_unknown"
        if c.reason is None and pol is not None:
            c.answer, c.polarity = pol, pol
            c.sft_user = MRC_BOOL_TMPL.format(passage=passage, question=q)
            c.sft_assistant = pol
        yield c
    elif task == "mrc_choice":
        c.chans = CHANNELS[task]
        opts = [
            (str(o.get("text") or "").strip(), o.get("src_pos"))
            for o in (r.get("prompt") or {}).get("options") or []
        ]
        texts = [t for t, _ in opts]
        k = ans.get("choice_index")
        if c.reason is None:
            if not isinstance(k, int) or not 0 <= k < len(opts) or not all(texts):
                c.reason = "answer_missing"
            elif len(set(texts)) != len(texts) or len(texts) > len(D.LETTERS):
                c.reason = "duplicate_option"
        if c.reason is None and isinstance(k, int):
            right = texts[k]
            order = D.shuffle(c.rid, texts, w.seed)
            pos = dict(opts)
            letter = D.LETTERS[order.index(right)]
            lines = "\n".join(f"{D.LETTERS[i]}. {t}" for i, t in enumerate(order))
            c.answer, c.options, c.letter = right, order, letter
            c.qa_options = [{"text": t, "src_pos": pos[t]} for t in order]
            c.sft_user = MRC_CHOICE_TMPL.format(passage=passage, question=q) + f"\n{lines}\n답:"
            c.sft_assistant = f"{letter}. {right}"
            if right not in passage:  # 정답 글이 지문 스팬이면 보기를 빼 스팬 과제로(계약 §5 T3)
                c.rl_reason = "choice_not_span"
            elif "\n" in right:
                c.rl_reason = "multiline_span"
            else:
                c.rl_user, c.rl_expected, c.rl_check = mrc_user + D.RL_TAIL, [right], q
        yield c
    else:  # mrc_unanswerable — 지시학습·강화학습(답 없음 몫) + 「답 없음」 쌍(T3′)
        c.chans = CHANNELS[task] if "mrc_unanswerable" in w.want else ()
        if c.reason is None and ans.get("unanswerable") is not True:
            c.reason = "answer_missing"
        if c.reason is None:
            c.answer = ABSTAIN
            c.sft_user, c.sft_assistant = mrc_user, ABSTAIN
            c.rl_user, c.rl_expected, c.rl_check = mrc_user + D.RL_TAIL, ABSTAIN, q
        if c.chans:
            yield c
        if PAIR_TASK not in w.want:
            return
        pc = D.Cand(
            PAIR_TASK, c.doc_id, c.source, None, qa_id=c.qa_id, group_id=c.group_id, chans=("pref",)
        )
        pc.marked, pc.reason, pc.question, pc.context_mode, pc.context_chars = (
            c.marked,
            c.reason,
            q,
            "embedded",
            len(passage),
        )
        pc.passage_dup = c.passage_dup
        plaus = sorted(
            _uniq([str(s.get("text") or "").strip() for s in ans.get("plausible_spans") or []]),
            key=lambda t: D.sha(f"plausible:{w.seed}:{c.qa_id}:{t}"),
        )
        plaus = [t for t in plaus if VN.text_norm(t) and not VN.is_abstain(t)]
        if pc.reason is None and not w.opts.mrc_pairs:
            pc.reason = "pairs_off"
        if pc.reason is None and not plaus:
            pc.reason = "no_plausible_span"
        if pc.reason is None:
            _in_passage(plaus[:1], passage, doc, pc, w)
        if pc.reason is None:
            pc.answer = ABSTAIN
            pc.pair = {
                "kind": "abstain_preferred", "prompt": mrc_user, "chosen": ABSTAIN, "rejected": plaus[0],
                "chosen_from": "abstain-1", "rejected_from": "answer.plausible_spans",
            }  # fmt: skip
        yield pc


# ───────────────────────────── T11 판결·결정·해석례 · T13 민사 ─────────────────────────────


def _docqa(r: dict[str, Any], task: str, w: QaWorld) -> D.Cand:
    c, passage, view = _base(r, task, w)
    c.chans = CHANNELS[task]
    p = (view or r)["prompt"]
    q = str(p.get("question") or "").strip()
    instr = str(p.get("instruction") or "").strip()
    ans = str((r.get("answer") or {}).get("text") or "").strip()
    is_sum = task.endswith("_sum")
    qq = (instr or SUM_DEFAULT) if is_sum else q
    if c.reason is None:
        if passage is None:
            # 원문 없는 「요약하시오」 류 지시(config qa.quality.instruction_only) · 지문을 붙일 수 없는 맥락 의존 질문(context_dependent attach_or_drop)
            c.reason = "instruction_only" if (is_sum or not q) and instr else "doc_ref_unresolved"
        elif not is_sum and not q:
            c.reason = "prompt_missing"
        elif not ans:
            c.reason = "answer_missing"
        elif len(ans) > int(w.opts.qa_quality.get("max_answer_chars_sft") or 10**9):
            c.reason = "answer_too_long"
    if c.reason is None and passage is not None:
        c.question, c.answer = qq, ans
        c.sft_user = _join(passage, qq) if is_sum else _join(instr, passage, f"질문: {q}")
        c.sft_assistant = ans
        c.context_mode, c.context_chars = "doc", len(passage)
    return c


def _civil(r: dict[str, Any], w: QaWorld) -> D.Cand:
    task = "civil_judgment_qa"
    c, passage, view = _base(r, task, w)
    c.chans = CHANNELS[task]
    meta = r.get("metadata") or {}
    sub = str(meta.get("subset"))
    p = (view or r)["prompt"]
    q = str(p.get("question") or "").strip()
    instr = str(p.get("instruction") or "").strip()
    ans = str((r.get("answer") or {}).get("text") or "").strip()
    if c.reason is None:
        if sub != "judgment_qa":
            c.reason = "subset_out_of_scope"
        elif CIVIL_EXCLUDED_INSTRUCTION in str(
            (meta.get("src") or {}).get("instruction_case") or ""
        ):
            c.reason = "instruction_type_excluded"
        elif passage is None:
            c.reason = "doc_ref_unresolved"
        elif not q:
            c.reason = "prompt_missing"
        elif not ans:
            c.reason = "answer_missing"
        elif w.opts.civil_prec_qa == "cited_article_must_exist_in_statute" and any(
            k not in (w.statute.keyset if w.statute else set()) for k in VN.article_keys(ans)
        ):
            c.reason = "cited_article_missing"
        elif len(ans) > int(w.opts.qa_quality.get("max_answer_chars_sft") or 10**9):
            c.reason = "answer_too_long"
    if c.reason is None and passage is not None:
        c.question, c.answer = q, ans
        c.sft_user = _join(instr, passage, f"질문: {q}")
        c.sft_assistant = ans
        c.context_mode, c.context_chars = "embedded", len(passage)
    return c


# ───────────────────────────── T4·T5·T8 019 판결 ─────────────────────────────


def _facts(src: Mapping[str, Any]) -> str:
    """019 기초사실 칸 `facts.bsisFacts`(문장 목록)를 줄바꿈으로 이음 — eval 「실제 사건 적용」(eval.md §20.4)과 같은 프롬프트 재료."""
    xs = (src.get("facts") or {}).get("bsisFacts") or []
    return "\n".join(str(x).strip() for x in xs if str(x).strip())


def charge_items(s: str) -> list[str]:
    """죄명 항목 — 검증기 set-f1-1(charge) 가름과 같은 글자로 가르고 앞뒤 공백만 뗌(열쇠는 검증기가 다시 정규화)."""
    return [x.strip() for x in ITEM_SPLIT.split(VN.nfc(s)) if x.strip()]


def _p019(r: dict[str, Any], task: str, w: QaWorld) -> D.Cand | None:
    """019 기록 하나 → T4(주문 라벨)·T5(죄명 — 형사만)·T8(참조조문) 후보. T5 는 형사(caseField = 2)가 아니면 후보가 아님(None)."""
    src = (r.get("metadata") or {}).get("src") or {}
    if task == "charge_names" and str(src.get("caseField")) != "2":
        return None
    dup_ok = (
        task in DUP_PASSAGE_019
    )  # T5·T8 — 지문을 프롬프트에 쓰지 않아 중복 표시를 풂(D2-0520 ④)
    c, passage, _view = _base(r, task, w, dup_passage_ok=dup_ok, dup_rep_outside=dup_ok)
    c.chans = ("sft", "rl")
    if c.reason is None and passage is None:
        c.reason = "doc_ref_unresolved"
    if task == "disposition_labels":
        return _disposal(c, passage, src)
    facts = _facts(src)
    if c.reason is None and not facts:
        c.reason = "facts_unlocated"
    if task == "charge_names":
        items = charge_items(str(src.get("caseNm") or ""))
        if c.reason is None and not items:
            c.reason = "answer_missing"
        if c.reason is not None:
            return c
        c.question, c.answer = facts, ", ".join(items)
        c.sft_user, c.sft_assistant = CHARGE_TMPL.format(facts=facts), c.answer
        c.context_mode, c.context_chars = "embedded", len(facts)
        c.rl_user = CHARGE_TMPL.format(facts=facts) + SET_RL_TAIL
        c.rl_expected = items
        c.rl_check = facts
        if charge_in_prompt(items, facts):
            c.rl_reason = "rl_answer_in_prompt"  # 정답 죄명 하나라도 사실 글에 그대로 — 강화학습만 뺌(계약 §5 T5·GE171), 지시학습은 셈만
        return c
    refs = [str(x).strip() for x in src.get("relateLaword") or [] if str(x).strip()]
    if c.reason is None and not refs:
        c.reason = "answer_missing"
    if c.reason is not None:
        return c
    c.question, c.answer = facts, ", ".join(refs)
    c.sft_user, c.sft_assistant = REF019_TMPL.format(facts=facts), c.answer
    c.context_mode, c.context_chars = "embedded", len(facts)
    keys, why = D.reference_keys("\n".join(refs))
    if why is not None:
        c.rl_reason = why
    else:
        c.rl_user = REF019_TMPL.format(facts=facts) + D.RL_TAIL + "\n" + D.REFERENCE_RL_ASK
        c.rl_expected = D.render_keys(keys)
        c.rl_check = facts
    return c


def charge_in_prompt(items: list[str], text: str) -> bool:
    """정답 죄명 열쇠 가운데 하나라도 글(공백을 뺀)에 그대로 있나 — eval 「실제 사건 적용」의 노출 표시와 같은 규칙(죄명 수와 무관)."""
    t = VN.key_norm(text)
    return any(k and k in t for k in (VN.key_norm(x) for x in items))


def _disposal(c: D.Cand, passage: str | None, src: Mapping[str, Any]) -> D.Cand:
    """T4 — 주문 문구(원천 칸 disposalcontent)의 문장마다 닫힌 라벨 표 `disp-1`. 원천 코드 disposalform 은 읽지 않음(TS-07)."""
    body = DP.prompt_body(passage) if passage is not None else None
    if c.reason is None and body is None:
        c.reason = "disposal_unlocated"
    labels, miss = DP.labels_of(src.get("disposalcontent"))
    if c.reason is None and (miss or not labels):
        c.reason = "disposal_unmapped"
    if c.reason is not None or body is None:
        return c
    c.question, c.answer = DP.QUESTION, ", ".join(labels)
    prompt = DISP_TMPL.format(labels=", ".join(DP.LABELS), doc=body)
    c.sft_user, c.sft_assistant = prompt, c.answer
    c.context_mode, c.context_chars = "doc", len(body)
    c.rl_user = prompt + SET_RL_TAIL
    c.rl_expected = labels
    c.rl_check = DP.QUESTION  # 지문(판결문)에 라벨 낱말이 있는 것은 정상 — 지문 과제처럼 질문만 대조(계약 §5.1 구현 — §18.4 ★2 와 같은 규칙)
    return c


# ───────────────────────────── T12 해석례 극성 ─────────────────────────────


def _interp_polarity(r: dict[str, Any], w: QaWorld) -> D.Cand:
    """T12 — 해석례 문서(doc_ref)의 `## 질의요지`·`## 회답` 구간과 극성 판정 `pol-1`. 문서마다 첫 기록(id 순)만 과제를 냄."""
    c, passage, _view = _base(r, "interp_polarity", w)
    c.chans = ("sft",)
    group = w.interp_group.get(c.doc_id, [])
    c.also_records = tuple(x for x in group if x != c.qa_id)
    if c.reason is None:
        if passage is None:
            c.reason = "doc_ref_unresolved"
        elif group and group[0] != c.qa_id:
            c.reason = "doc_ref_repeat"
    if c.reason is not None or passage is None:
        return c
    pol, _cue, q, ans, _fs = IP.judge_doc(passage)
    if pol is None or q is None or ans is None:
        c.reason = "polarity_undetermined"
        return c
    c.question, c.answer, c.polarity = q, pol, pol
    c.sft_user = INTERP_TMPL.format(yes=IP.YES, no=IP.NO, question=q)
    c.sft_assistant = f"{pol}\n{ans}"
    c.context_mode, c.context_chars = "none", 0
    return c
