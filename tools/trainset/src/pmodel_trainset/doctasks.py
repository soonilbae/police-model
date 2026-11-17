# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(VN)
"""문서 과제 후보 짓기 — T6 `holding_to_summary`·T7 `holding_polarity`·T8 `reference_articles`(판례)·T9 `article_number`·T10 `article_cloze`
(docs/tools/trainset.md §5 표·§5.1·§5.5). 정답은 원천 구조(판례 고정 섹션·판시사항 끝 표지·참조조문 글·조 헤딩·조 본문의 수 + 단위)에서만.

**derive 와 같은 판정(계약 §1.2 (가) — 같은 규칙을 따로 구현하고 대조 시험으로 묶음, TS-01·TS-02)**:
- T9 적격·오답 보기 = `articles.py`(derive·pbench 와 **바이트 같은 사본**) + 아래 `distractors`·`shuffle`(출처 `tools/derive/src/pmodel_derive/tasks.py`)
- T7 분절·적격 = 아래 `HOLDING_SECTION`·`SEGMENT`·`segments`·`judge_polarity`(출처 같은 파일 — 상수·몸 그대로)
- 학습 기록의 `meta.qa.question` 은 derive 와 같은 틀 글(`ARTICLE_TMPL`·`POLARITY_TMPL`) — 차단목록 파생 층 열쇠(B3)가 봉인 후보 문항과 같은 글로 대조되게.
이 모듈은 후보와 「과제 판정 사유」만 낸다. 경계(B1~B7)·채널(지시학습·강화학습)별 빠짐은 `build.py` 가 가른다.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from . import articles
from ._vendor.pmodel_verify import norms as VN

RULE_VERSION = "trainset-1"
TEMPLATE = "tmpl-1"
LETTERS = "ABCDEFGHIJ"
# ── derive tasks.py 와 같은 상수(TS-01·TS-02 대조) ──
ARTICLE_TMPL = "「{law}」에서 「{title}」을(를) 정한 조문은 무엇입니까?"
POLARITY_TMPL = "다음 판시사항의 쟁점에 대한 판단은 무엇입니까?\n{issue}"
POLARITY_OPTIONS = ("적극", "소극")
HOLDING_SECTION = re.compile(r"(?:^|\n)## 판시사항\n(.*?)(?=\n## |\Z)", re.S)
MARKS = "가나다라마바사아자차카타파하"
SEGMENT = re.compile(rf"\[\d+\]|(?<![가-힣])[{MARKS}]\.")
LEADING_MARK = re.compile(rf"^(?:\[\d+\]|[{MARKS}]\.)\s*")
MARKER = re.compile(r"\((적극|소극)\)")
END_MARKER = re.compile(r"\((적극|소극)\)[.\s]*$")
MIN_ISSUE_CHARS = 10
# ── 틀 판 tmpl-1(계약 상수 — 이 도구의 지시 글) ──
POLARITY_ASK = "「적극」 또는 「소극」으로 답하십시오."
SUMMARY_TMPL = "다음 판시사항에 대한 판결요지를 쓰십시오.\n{holding}"
REFERENCE_TMPL = "다음 판시사항과 관련된 참조조문을 모두 적으십시오.\n{holding}"
REFERENCE_RL_ASK = "조문은 「법령 이름 제N조」 꼴로 쉼표로 나누어 적습니다."
ARTICLE_RL_TMPL = "「{law}」에서 「{title}」을(를) 정한 조는 몇 조입니까?"
CLOZE_TMPL = "다음 「{law}」 {key}{title}의 빈칸(＿＿)에 들어갈 값은 무엇입니까?\n{body}"
BLANK = "＿＿"
RL_TAIL = "\n\n마지막 줄에 「답: …」 꼴로 답을 적으십시오."
SECTION = {
    name: re.compile(rf"(?:^|\n)## {name}\n(.*?)(?=\n## |\Z)", re.S)
    for name in ("판시사항", "판결요지", "참조조문")
}
#: T10 — 조 본문의 수 + 단위 토큰(계약 §5 T10). 「제N조·항·호」 수와 「3분의 2」 의 「3분」, 네 자리 연도는 빼고 셈
UNITS = (
    "만원", "억원", "천원", "원", "개월", "년", "일", "시간", "분", "초", "세", "명",
    "퍼센트", "%", "배", "회", "층", "제곱미터", "킬로미터", "미터", "킬로그램", "톤", "리터",
)  # fmt: skip
CLOZE_TOKEN = re.compile(
    r"(?<![\d.,제])((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s?(" + "|".join(UNITS) + r")"
)
#: 참조조문 앞 열거 표지(「[1]」·「가.」) — 법령 이름에 섞이지 않게 나눔표로 바꿈
REF_ENUM = re.compile(rf"\[\d+\]|(?<![가-힣])[{MARKS}]\.")
#: 강화학습 참조조문 열쇠의 법령 이름 꼴 — 한글·영숫자·가운뎃점만(괄호·마침표가 든 「구 형법(… 개정되기 전의 것)」 꼴은 정답 열쇠로 쓰지 않음)
LAW_NAME_OK = re.compile(r"^[가-힣A-Za-z0-9·ㆍ]{2,40}$")
#: 법령 이름의 끝말(이 꼴로 끝나지 않는 이름 — 「로폐지」·「실효」·「현행」·「1항」 — 은 괄호 속 연혁 글을 이름으로 잡은 것, 건조 실행 실측 828행)
LAW_NAME_END = ("법", "법률", "령", "규칙", "규정", "조례", "협약", "조약", "협정")
#: 이름 안의 「A 및 B 에 관한 법률」이 「및」에서 잘리는지 보는 앞 낱말(검증기 article-1 의 나눔 규칙 — 건조 실행 실측 2,089행)
LAW_NAME_CUT = ("및", "또는")
#: T10 — 단위 바로 뒤가 이 조각으로 시작하면 낱말의 일부(「100세대」·「700세제곱미터」·「4ㆍ16세월호」·「2회계연도」·「50초과」·「1분기」·「1배출권」 — 건조 실행 실측 221건)
WORD_AFTER_UNIT = {
    "세": ("대", "제곱", "월"),
    "회": ("계",),
    "분": ("기",),
    "초": ("과",),
    "배": ("출",),
}
#: T6 — 판결요지 자리에 든 자리표 글(공백을 뺀 꼴)
SUMMARY_PLACEHOLDER = re.compile(r"^판결요지(?:는)?(?:없음|작성하지않았습니다)\.?$")

#: 과제 표(계약 §5) — doc_kind · 갈래 · 꼴 · 강화학습(검증기·인수, 없으면 None) · 원천
TASKS: Mapping[str, Mapping[str, Any]] = {
    "holding_to_summary": {"kind": "precedent", "family": "case", "form": "summary", "rl": None},
    "holding_polarity": {"kind": "precedent", "family": "case", "form": "polarity", "rl": None},
    "reference_articles": {
        "kind": "precedent",
        "family": "case",
        "form": "set",
        "rl": {"ref": "set-f1-1", "args": {"item": "article"}},
    },
    "article_number": {
        "kind": "law_main",
        "family": "norm",
        "form": "mcq",
        "rl": {"ref": "exact-1", "args": {"norm": "article"}},
    },
    "article_cloze": {
        "kind": "law_main",
        "family": "norm",
        "form": "cloze",
        "rl": {"ref": "exact-1", "args": {"norm": "number"}},
    },
}
#: 과제 판정 사유(장부 dropped 의 이름 — derive 탈락 이름 그대로 + 계약 §5 표의 보류 이름)
JUDGE_DROPS = (
    "no_title",
    "deleted",
    "duplicate_key",
    "duplicate_title",
    "generic_title",
    "too_few_articles",
    "no_marker",
    "multi_marker",
    "too_short",
    "answer_in_prompt",
    "section_missing",
    "no_number",
    "ambiguous_slot",
)
#: 강화학습 채널에서만 빠지는 이름
RL_DROPS = ("reference_unparsed", "rl_answer_in_prompt", "chance_too_high")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def shuffle(item_id: str, texts: list[str], seed: int) -> list[str]:
    """derive tasks.shuffle 그대로."""
    return sorted(texts, key=lambda t: sha(f"shuffle:{seed}:{item_id}:{t}"))


def distractors(doc_id: str, key: str, elig: list[str], seed: int) -> list[str]:
    """derive tasks.distractors 그대로 — 같은 문서의 다른 적격 조를 sha256 오름차순 앞 셋."""
    return sorted(
        (k for k in elig if k != key), key=lambda c: sha(f"distract:{seed}:{doc_id}#{key}#{c}")
    )[:3]


def segments(section: str) -> list[str]:
    """derive tasks.segments 그대로 — 판시사항 구간 → 항목들(표지를 단 조각)."""
    cuts = [0] + [m.start() for m in SEGMENT.finditer(section)] + [len(section)]
    out = []
    for a, b in zip(cuts, cuts[1:], strict=False):
        seg = section[a:b].strip()
        if seg:
            out.append(seg)
    return out


def judge_polarity(seg: str) -> tuple[str | None, str | None, str]:
    """derive tasks.judge_polarity 그대로 — (사유|None, 정답 표지|None, 쟁점 글)."""
    seg = LEADING_MARK.sub("", seg).strip()
    n = len(MARKER.findall(seg))
    m = END_MARKER.search(seg)
    if n > 1:
        return "multi_marker", None, seg
    if not seg:
        return "too_short", None, seg
    if m is None:
        return "no_marker", None, seg
    issue = seg[: m.start()].strip()
    if len(issue) < MIN_ISSUE_CHARS:
        return "too_short", None, issue
    if any(w in issue for w in POLARITY_OPTIONS):
        return "answer_in_prompt", m.group(1), issue
    return None, m.group(1), issue


def ws_norm(s: str) -> str:
    return "".join(str(s).split())


@dataclass
class Cand:
    """과제 후보 하나 — 판정 사유가 None 이면 지을 재료가 다 있음."""

    task: str
    doc_id: str
    source: str
    unit_key: str | None
    reason: str | None = None
    question: str = ""  # meta.qa.question(차단목록·근접 대조 글)
    answer: str = ""
    title: str | None = None
    options: list[str] = field(default_factory=list)  # 근접 대조 보기(SFT 4지·극성)
    sft_user: str = ""
    sft_assistant: str = ""
    polarity: str | None = None
    letter: str | None = None
    context_mode: str = "none"
    context_chars: int = 0
    rl_user: str | None = None
    rl_expected: Any = None
    rl_reason: str | None = None  # 강화학습만 빠지는 사유
    # ── 구현 회차 3(QA 과제) — 문서 과제는 기본값 그대로 ──
    #: 이 후보가 세는 장부 채널. None = 과제 표의 기본(지시학습 + 강화학습이 있으면 강화학습)
    chans: tuple[str, ...] | None = None
    #: 원천 QA 기록 id(qa_ref·exposure_key·기록 단위 보존 대조)
    qa_id: str | None = None
    #: QA 기록의 group_id(문서 과제는 doc:<문서>)
    group_id: str | None = None
    #: 문서째 보존 대조에 더 볼 문서(QA 기록의 doc_ref 문서 — 지문이 다른 문서일 때)
    also_docs: tuple[str, ...] = ()
    #: 기록 단위 보존 대조에 더 볼 기록 id(T12 — 같은 해석례 문서를 가리키는 다른 기록이 보존이면 그 문서의 과제도 뺌, 보수 쪽)
    also_records: tuple[str, ...] = ()
    #: 같은 기록에서 꼴이 다른 둘째 지시학습(T2′ 「:mcq」)
    rid_suffix: str = ""
    share_tags: tuple[str, ...] = ()
    evidence_span: list[int] | None = None
    #: meta.qa.options — [{text, src_pos}] 보인 순서(원천 자리 보존 — 계약 §5.1)
    qa_options: list[dict[str, Any]] | None = None
    #: 과제 표의 검증기·인수 대신
    rl_args: Mapping[str, Any] | None = None
    rl_ref: str | None = None
    #: 강화학습 프롬프트의 지문 mode(None = 지시학습과 같음)
    rl_context_mode: str | None = None
    #: 강화학습 「정답이 프롬프트에 있나」를 볼 글(None = 프롬프트 전체 — 지문 과제는 질문만: 지문 안 정답은 정상)
    rl_check: str | None = None
    #: 강화학습 프롬프트에 있으면 안 되는 글(T1 참조조문·근거 발췌 — TS-13)
    rl_forbid: tuple[str, ...] = ()
    #: 선호 쌍 재료 {prompt, chosen, rejected, kind, chosen_from, rejected_from}
    pair: dict[str, Any] | None = None
    #: 반대 쌍(answer_preferred) 재료 후보(답 있는 스팬)
    pool: bool = False
    #: 과제 표의 꼴 대신(T2′ 4지 = mcq)
    form: str | None = None
    #: B5 사유(QA) — record:<표시 사유> · passage:<지문 문서를 뺀 사유> · span_cut(정답 구간이 지워짐). None = 표시 없음
    marked: str | None = None
    #: 지문 문서가 prep 의 중복 표시로만 학습 뷰에서 빠졌지만 다시 쓴 후보(MRC — D2-0505 ⑥). B5 로 보지 않음
    passage_dup: bool = False
    #: 지시학습 지문에서 정답이 든 구간(`## 참조조문`·`## 판결요지`)을 뺀 글자 수(115 — D2-0505 ⑤). 0 = 뺀 것 없음
    cut_chars: int = 0
    # ── 구현 회차 5(규칙 계산 T14) — 다른 과제는 기본값 그대로 ──
    #: 조 단위 보존·차단 대조에 더 볼 (문서 id, 조 열쇠) — 규칙 행의 계산 근거 조(다른 법령 문서 포함)
    also_units: tuple[tuple[str, str], ...] = ()
    #: 검수 관문을 단위별로 가르는 열쇠(T14 = 규칙 id — 두 판정이 모두 「맞음」인 규칙만 채택, D2-0520 ①②). None = 과제 전체 한 상태
    review_unit: str | None = None
    #: T14 measure 재료 {rule_id, template, extended}
    calc: dict[str, Any] | None = None

    @property
    def rid(self) -> str:
        if self.qa_id is not None:
            return f"{self.task}:{self.qa_id}{self.rid_suffix}"
        return f"{self.task}:{self.doc_id}:{self.unit_key}{self.rid_suffix}"


def section(text: str, name: str) -> str | None:
    m = SECTION[name].search(text)
    if m is None:
        return None
    body = m.group(1).strip()
    return body or None


def law_name(doc: Mapping[str, Any]) -> str:
    return ((doc.get("metadata") or {}).get("src") or {}).get("법령명_한글") or ""


# ───────────────────────────── 판례 ─────────────────────────────


def reference_keys(text: str) -> tuple[list[str], str | None]:
    """참조조문 글 → (`article-1` 열쇠 목록 — 정렬·중복 없음, 강화학습 보류 사유 | None)."""
    cleaned = REF_ENUM.sub(" / ", text)
    keys = sorted(set(VN.article_keys(cleaned)))
    if not keys:
        return keys, "reference_unparsed"
    names = {k.split("|", 1)[0] for k in keys}
    if any(not LAW_NAME_OK.match(n) or not n.endswith(LAW_NAME_END) for n in names):
        return keys, "reference_unparsed"
    compact = "".join(cleaned.split())
    if any(cut + n in compact for n in names for cut in LAW_NAME_CUT):
        return (
            keys,
            "reference_unparsed",
        )  # 이름이 「및」·「또는」에서 잘렸을 수 있음 — 정답 열쇠로 쓰지 않음
    return keys, None


def render_keys(keys: list[str]) -> list[str]:
    """열쇠 → 「법령 이름 제N조」(정답 렌더 — 검증기 set-f1-1(article) 가 같은 열쇠로 다시 읽음)."""
    return [k.replace("|", " ", 1) for k in keys]


def precedent_cands(doc: Mapping[str, Any], tasks: set[str]) -> Iterator[Cand]:
    did, src, text = str(doc["id"]), str(doc.get("source")), str(doc.get("text") or "")
    holding = section(text, "판시사항")
    if "holding_to_summary" in tasks:
        c = Cand("holding_to_summary", did, src, "판결요지")
        summ = section(text, "판결요지")
        if holding is None or summ is None or SUMMARY_PLACEHOLDER.match("".join(summ.split())):
            c.reason = "section_missing"
        else:
            c.question = SUMMARY_TMPL.format(holding=holding)
            c.answer = summ
            c.sft_user, c.sft_assistant = c.question, summ
        yield c
    if "holding_polarity" in tasks:
        secs = HOLDING_SECTION.findall(text)
        segs = [s for sec in secs for s in segments(sec)]
        for k, seg in enumerate(segs, 1):
            c = Cand("holding_polarity", did, src, f"판시사항#{k}")
            why, ans, issue = judge_polarity(seg)
            if why is not None:
                c.reason = why
            else:
                c.question = POLARITY_TMPL.format(issue=issue)
                c.answer = str(ans)
                c.polarity = str(ans)
                c.options = list(POLARITY_OPTIONS)
                c.sft_user = f"{c.question}\n{POLARITY_ASK}"
                c.sft_assistant = str(ans)
            yield c
    if "reference_articles" in tasks:
        c = Cand("reference_articles", did, src, "참조조문")
        ref = section(text, "참조조문")
        if holding is None or ref is None:
            c.reason = "section_missing"
        else:
            c.question = REFERENCE_TMPL.format(holding=holding)
            c.answer = ref
            c.sft_user, c.sft_assistant = c.question, ref
            keys, why = reference_keys(ref)
            if why is not None:
                c.rl_reason = why
            else:
                c.rl_expected = render_keys(keys)
                c.rl_user = f"{c.question}\n{REFERENCE_RL_ASK}{RL_TAIL}"
        yield c


# ───────────────────────────── 법령 ─────────────────────────────


def held_wrong_of(doc_id: str, text: str, held_keys: set[str]) -> set[str]:
    """B1′ — 이 문서의 보존 조마다 derive 평가 후보와 같은 규칙(씨앗 B1P_SEED)으로 오답 셋을 다시 골라 모은 조 열쇠."""
    from .boundary import B1P_SEED  # noqa: PLC0415 — 순환 import 피함

    elig = articles.eligible_keys(text)
    out: set[str] = set()
    for key in elig:
        if key in held_keys:
            out |= set(distractors(doc_id, key, elig, B1P_SEED))
    return out


def cloze_slot(
    doc_id: str, key: str, body: str, seed: int
) -> tuple[str | None, tuple[int, int, str] | None]:
    """T10 — (사유|None, (시작, 끝, 토큰)). 토큰이 본문에 한 번만 나오는 것만 후보(두 번 이상이면 가려도 답이 보임 — ambiguous_slot)."""
    toks = []
    for m in CLOZE_TOKEN.finditer(body):
        num = m.group(1)
        if m.group(2) == "년" and re.fullmatch(r"\d{4}", num):
            continue  # 연도
        if m.group(2) == "분" and body[m.end() : m.end() + 1] == "의":
            continue  # 「3분의 2」 — 분수
        if any(body[m.end() :].startswith(x) for x in WORD_AFTER_UNIT.get(m.group(2), ())):
            continue  # 단위가 낱말의 앞 조각(「100세대」의 「세」)
        toks.append((m.start(), m.end(), m.group(0)))
    if not toks:
        return "no_number", None
    uniq = [t for t in toks if body.count(t[2]) == 1 and VN.num_norm(t[2]) is not None]
    if not uniq:
        return "ambiguous_slot", None
    pick = min(uniq, key=lambda t: sha(f"cloze:{seed}:{doc_id}#{key}:{t[0]}"))
    return None, pick


def law_cands(doc: Mapping[str, Any], tasks: set[str], seed: int) -> Iterator[Cand]:
    did, src, text = str(doc["id"]), str(doc.get("source")), str(doc.get("text") or "")
    arts = articles.judge(text)
    law = law_name(doc)
    elig = [a.key for a in arts if a.reason is None]
    for a in arts:
        if "article_number" in tasks:
            c = Cand("article_number", did, src, a.key, title=a.title)
            if a.reason is not None:
                c.reason = a.reason
            else:
                q = ARTICLE_TMPL.format(law=law, title=a.title)
                if ws_norm(a.key) in ws_norm(q):
                    c.reason = "answer_in_prompt"
                else:
                    wrong = distractors(did, a.key, elig, seed)
                    order = shuffle(c.rid, [a.key, *wrong], seed)
                    lines = "\n".join(f"{LETTERS[i]}. {t}" for i, t in enumerate(order))
                    c.letter = LETTERS[order.index(a.key)]
                    c.question, c.answer, c.options = q, a.key, order
                    c.sft_user = f"{q}\n{lines}\n답:"
                    c.sft_assistant = f"{c.letter}. {a.key}"
                    c.rl_user = ARTICLE_RL_TMPL.format(law=law, title=a.title) + RL_TAIL
                    c.rl_expected = a.key
            yield c
        if "article_cloze" in tasks:
            c = Cand("article_cloze", did, src, a.key)
            if not a.body or a.body.startswith("삭제"):
                c.reason = "no_number"
            else:
                why, slot = cloze_slot(did, a.key, a.body, seed)
                if why is not None or slot is None:
                    c.reason = why or "no_number"
                else:
                    s, e, tok = slot
                    masked = a.body[:s] + BLANK + a.body[e:]
                    tpart = f"({a.title})" if a.title else ""
                    q = CLOZE_TMPL.format(law=law, key=a.key, title=tpart, body=masked)
                    c.question, c.answer = q, tok
                    c.context_mode, c.context_chars = "unit", len(masked)
                    c.sft_user, c.sft_assistant = q, tok
                    c.rl_user = q + RL_TAIL
                    c.rl_expected = tok
            yield c


def answer_text(expected: Any) -> str:
    """강화학습 정답의 글(정답이 프롬프트에 있나 볼 때) — 목록이면 쉼표로 이음, 복합(T1)이면 참조조문 목록."""
    if isinstance(expected, str):
        return expected
    if isinstance(expected, Mapping):
        return ", ".join(expected.get("articles") or [])
    return ", ".join(expected)
