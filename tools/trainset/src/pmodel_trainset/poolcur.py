# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(E·X) · 한글 문장부호
"""`exam_pool` 풀 전용 거름 — 규칙 판 `ex-pool-2`(EG-fix — docs/tools/examgen.md §20.12 ④ 차례 2·3 · ⑥ X8, 장부 D2-0809).

생성판 시범 넷의 결함 59 행 가운데 36 행(61%)이 examgen 판정 밖 재료(풀의 참 보기·닻·주제)였다(§20.12 ①). 그 재료를 풀에서 거른다:

- ㉯-1 `not_in_force_article` — 법령 조 단위 시행 거름. 규칙판 문항 짓기의 R2·R2′(`examrules.law_in_force(…, in_force_on)` — 조문참고자료·본문 꼬리표의 항·호까지,
  같은 공포일 부칙의 시행일 > 기준일)를 **그대로** 풀에도 쓴다(조 상태 셈은 `exam.rule_select` 와 같은 함수 · 같은 입력).
- ㉯-2 `prec_stale_article` — 판례 개정표 대조. 같은 run 의 정제 판례 원천 칸 `참조조문` 에서 「구 X(… 개정되기 전의 것) 제N조」로 (법령, 조) → 가장 늦은 개정일 표를
  짓고, 그 조를 「구」 없이 인용한 판례의 원천 칸 `선고일자` 가 그 개정일보다 이르면 그 판례의 문장을 뺀다(원천이 적어 둔 칸만 — 제목·내용 휴리스틱 아님).
  선고일자를 못 읽는 판례는 대조할 수 없어 남기고 measure 로 센다(`prec_undated` — 0 과 결측을 가름).
- ㉯-3 `stale_org` — 교재·매뉴얼 문장에 낡은 조직명 닫힌 목록 `EX_POOL_STALE_ORG_V1` 이 있으면 뺀다.
- ㉲ `not_self_contained_v2` — 문장 안 지시어(「위와 같은·위 <이름>·이 절·이 장·본장·본절·다음 산식」) · 문장 머리 이음말(「반대로·여기에는·여기서·이러한·이와 같이·그러한·이 경우」).
  `prec_fact_sentence` — 판례 문장의 과거 시제 끝(「…었다·였다·졌다」 — 판결요지 안 사건 사실).

참 문장 함수 `ex-true-5`(`exam.law_material`·`exam.prec_material`)와 규칙판 경로(`exam.build`·`rule_select`)는 이 모듈을 부르지 않는다 —
승인된 규칙판 산출(D2-0799)의 바이트가 그대로다. 순수 함수 — 같은 입력이면 같은 결과(사후 검사 `trainset.exam_pool_rederive` 가 다시 부름).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import exam as E
from . import examrules as X

#: 풀 규칙 판(풀 레코드 `rules.pool` · measure `trainset.rule_version.pool`)
POOL_RULE = "ex-pool-2"
#: 버림 이름(판정 차례 — 한 문장은 처음 걸린 이름 하나로 셈)
POOL2_DROPS: tuple[str, ...] = (
    "not_in_force_article",
    "prec_stale_article",
    "stale_org",
    "not_self_contained_v2",
    "prec_fact_sentence",
)
#: 갈래 → 그 갈래에 쓰는 거름(밖이면 measure 칸이 null — 재지 않음)
APPLIES: Mapping[str, frozenset[str]] = {
    "norm": frozenset({"not_in_force_article", "not_self_contained_v2"}),
    "case": frozenset({"prec_stale_article", "not_self_contained_v2", "prec_fact_sentence"}),
    "text": frozenset({"stale_org", "not_self_contained_v2"}),
}

# ───────────────────────────── 계약 상수(고치면 판 올림) ─────────────────────────────

#: ㉯-3 낡은 조직명(닫힌 목록 — 계약 §20.12 ④ 2: 지방경찰청 → 시·도경찰청 2021 · 학교폭력대책자치위원회 → 교육지원청 심의위원회 2020 ·
#: 안전행정부·행정자치부 → 행정안전부 · 국민안전처 폐지 2017). 글자 그대로 포함이면 걸림(「지방경찰청장」·「행정자치부장관」 포함)
EX_POOL_STALE_ORG_V1: tuple[str, ...] = (
    "지방경찰청",
    "학교폭력대책자치위원회",
    "자치위원회",
    "안전행정부",
    "행정자치부",
    "국민안전처",
    "지방경찰정",  # 원문 오기(「지방경찰청」 — 오기도 그대로 학습 재료가 됨, 조율자 판단 D2-0813 ②)
)
#: 이름 뒤 경계 — 글 끝 · 한글 아닌 글자 · 조사 하나 뒤 한글 아님(「이 절차」·「이 장소」는 다른 낱말이라 밖)
_NOUN_END = (
    r"(?=$|[^가-힣]|(?:은|는|이|가|을|를|의|에|에서|에서는|에는|으로|로|과|와|도|만)(?![가-힣]))"
)
#: ㉲ 문장 안 지시어(계약 §20.12 ④ 3 — 앞 문장·앞 절을 가리키는 말). 「위」·「본」 앞이 한글이면 다른 낱말(「범위와 같은」·「기본장」)
EX_POOL_DEMONSTRATIVE_V1 = re.compile(
    r"(?<![가-힣])위와\s*같[은이]"
    r"|(?<![가-힣])위\s(?!반)[가-힣]{1,8}(?:은|는|이|가|을|를|의|에)\s"
    r"|(?<![가-힣])이\s(?:절|장)"
    + _NOUN_END
    + r"|(?<![가-힣])본(?:장|절)"
    + _NOUN_END
    + r"|(?<![가-힣])다음\s*산식"
)
#: ㉲ 문장 머리 이음말(앞 문장에 기댄 머리)
EX_POOL_HEAD_V1: tuple[str, ...] = (
    "반대로",
    "여기에는",
    "여기서",
    "이러한",
    "이와 같이",
    "그러한",
    "이 경우",
)
#: ㉲ 판례 문장 과거 시제 끝(판결요지 안 사건 사실 — 「피고인은 … 하였다.」)
EX_POOL_PREC_PAST_V1 = re.compile(r"(?:었|였|졌)다\.?$")
#: ㉯-2 개정표 — 「구 <법령>(<연>. <월>. <일>[.] … 개정되기(폐지되기) 전의 것) 제N조(의M)」. 날짜 = 괄호 안 첫 날짜(개정·폐지일)
EX_PREC_AMEND_RE_V1 = re.compile(
    r"구\s*(?P<law>[가-힣ㆍ·\s]+?(?:법|법률|령|규칙))\s*"
    r"\(\s*(?P<y>\d{4})\s*\.\s*(?P<m>\d{1,2})\s*\.\s*(?P<d>\d{1,2})\s*\.?[^()]*?(?:개정|폐지)되기\s*전의\s*것\s*\)\s*"
    r"(?P<art>제\s*\d+\s*조(?:\s*의\s*\d+)?)"
)
#: ㉯-2 「구」 없는 인용 — 참조조문을 「,」·「/」로 나눈 조각 머리의 「<법령> 제N조(의M)」(조각 머리 항목 표지 「[n]」·「가.」·「가.나.다.」는 모두 뗌).
#: 이름 없는 조각(「제5조 제1항」)은 앞 조각의 법령 · 「같은 법」·「동법」은 앞 법령 · 「구」로 시작하는 조각과 그 뒤 이름 없는 조각은 인용 밖
EX_PREC_ITEM_HEAD_V1 = re.compile(r"^\s*(?:\[\d+\]\s*)*(?:[가-하]\s*\.\s*)*")
EX_PREC_CITE_RE_V1 = re.compile(
    r"^(?P<law>[가-힣ㆍ·\s]+?(?:법|법률|시행령|시행규칙|령|규칙))\s*(?P<art>제\s*\d+\s*조(?:\s*의\s*\d+)?)"
)
EX_PREC_ART_ONLY_V1 = re.compile(r"^(?P<art>제\s*\d+\s*조(?:\s*의\s*\d+)?)")
_SAME_LAW = ("같은법", "동법")


def _nz(s: str) -> str:
    return "".join(s.split())


# ───────────────────────────── ㉲ 자족성 ─────────────────────────────


def demonstrative(st: str) -> str | None:
    """문장 안 지시어 · 문장 머리 이음말 → 걸린 글, 아니면 None."""
    m = EX_POOL_DEMONSTRATIVE_V1.search(st)
    if m is not None:
        return m.group(0).strip()
    head = st.lstrip("\"'“‘「『(（[ ")
    for w in EX_POOL_HEAD_V1:
        if head.startswith(w):
            return w
    return None


def prec_past(st: str) -> bool:
    return EX_POOL_PREC_PAST_V1.search(st.strip()) is not None


def stale_org(st: str) -> str | None:
    for w in EX_POOL_STALE_ORG_V1:
        if w in st:
            return w
    return None


# ───────────────────────────── ㉯-2 판례 개정표 ─────────────────────────────


def amend_keys(ref: str) -> list[tuple[tuple[str, str], int]]:
    """참조조문 글 → [((법령, 조), 개정일 YYYYMMDD)] — 「구 X(… 개정되기 전의 것) 제N조」마다."""
    out = []
    for m in EX_PREC_AMEND_RE_V1.finditer(ref):
        y, mo, d = int(m.group("y")), int(m.group("m")), int(m.group("d"))
        if not (1 <= mo <= 12 and 1 <= d <= 31):
            continue
        out.append(((_nz(m.group("law")), _nz(m.group("art"))), y * 10000 + mo * 100 + d))
    return out


def plain_cites(ref: str) -> list[tuple[str, str]]:
    """참조조문 글 → 「구」 없이 인용한 (법령, 조) 목록(EX_PREC_CITE_RE_V1 — 조각 머리 규칙)."""
    out: list[tuple[str, str]] = []
    last: str | None = None
    for part in re.split(r"[,/]", ref):
        p = EX_PREC_ITEM_HEAD_V1.sub("", part, count=1).strip()
        if not p:
            continue
        if p.startswith("구") and (len(p) == 1 or p[1].isspace() or p[1] in "(（"):
            last = None
            continue
        m = EX_PREC_CITE_RE_V1.match(p)
        if m is not None:
            law = _nz(m.group("law"))
            if law in _SAME_LAW:
                if last is None:
                    continue
                law = last
            elif law.startswith(_SAME_LAW) and last is not None:
                # 「동법시행령」·「같은 법 시행령」 — 앞 법령 이름 + 꼬리
                tail = law[3:] if law.startswith("같은법") else law[2:]
                law = last + tail
            last = law
            out.append((law, _nz(m.group("art"))))
            continue
        m2 = EX_PREC_ART_ONLY_V1.match(p)
        if m2 is not None and last is not None:
            out.append((last, _nz(m2.group("art"))))
    return out


def amend_table(docs: Iterable[Mapping[str, Any]]) -> dict[tuple[str, str], int]:
    """같은 run 의 판례 문서 전부(원천 칸 참조조문) → (법령, 조) → 가장 늦은 개정일."""
    table: dict[tuple[str, str], int] = {}
    for d in docs:
        md = d.get("metadata") or {}
        if md.get("doc_kind") != "precedent":
            continue
        for k, dt in amend_keys(str((md.get("src") or {}).get("참조조문") or "")):
            if dt > table.get(k, 0):
                table[k] = dt
    return table


def stale_hits(
    src: Mapping[str, Any], table: Mapping[tuple[str, str], int]
) -> tuple[list[tuple[str, str, int]], bool]:
    """판례 원천 칸 → (선고일자보다 늦은 개정이 있는 「구」 없는 인용 [(법령, 조, 개정일)], 선고일자를 못 읽어 대조 못 함)."""
    cites = [c for c in plain_cites(str(src.get("참조조문") or "")) if c in table]
    if not cites:
        return [], False
    decided = X.case_date(src)
    if decided is None:
        return [], True
    return [
        (law, art, table[(law, art)]) for law, art in cites if table[(law, art)] > decided
    ], False


# ───────────────────────────── 적용 ─────────────────────────────


@dataclass
class PoolFilter:
    """풀 전용 거름의 결과 — 남은 후보 · 버림 셈 · measure 재료."""

    keep: list[Any] = field(default_factory=list)
    dropped: Counter[str] = field(default_factory=Counter)
    family: str = ""
    amend_keys: int | None = None
    prec_undated: int | None = None
    law_articles: Counter[str] | None = None

    def measure(self) -> dict[str, Any]:
        on = APPLIES.get(self.family, frozenset())
        return {
            "rule": POOL_RULE,
            "dropped": {n: (int(self.dropped.get(n, 0)) if n in on else None) for n in POOL2_DROPS},
            "prec": None
            if self.family != "case"
            else {"amend_keys": self.amend_keys, "undated_kept": self.prec_undated},
            "law_articles": None
            if self.law_articles is None
            else dict(sorted(self.law_articles.items())),
        }


def law_status(
    ein: E.ExamIn, ecs: Mapping[str, Any], in_force_on: str | None
) -> tuple[dict[str, dict[str, tuple[str, str | None, bool]]], Counter[str]]:
    """출제 범위 법령 문서마다 조 열쇠 → R2·R2′ 상태(`exam.rule_select` 와 같은 함수·같은 입력)."""
    adds: dict[str, Mapping[str, Any]] = {}
    for d in ein.docs:
        md = d.get("metadata") or {}
        k = str((md.get("src") or {}).get("법령키") or "")
        if md.get("doc_kind") == "law_addenda" and k:
            adds[k] = d
    status: dict[str, dict[str, tuple[str, str | None, bool]]] = {}
    arts_c: Counter[str] = Counter()
    for d in sorted(ein.docs, key=lambda x: str(x["id"])):
        if str(d["id"]) not in ecs:
            continue
        ld = X.LawDoc.of(d)
        if ld is None:
            continue
        k = str(((d.get("metadata") or {}).get("src") or {}).get("법령키") or "")
        res = X.law_in_force(d, adds.get(k), E._law_arts(ld), in_force_on)  # noqa: SLF001 — 같은 도구의 조 함수(규칙 한 벌)
        status[ld.id] = res
        for st, _dt, _o in res.values():
            arts_c[st] += 1
    return status, arts_c


def apply(
    family: str,
    cands: Sequence[Any],
    ein: E.ExamIn,
    ecs: Mapping[str, Any],
    in_force_on: str | None,
) -> PoolFilter:
    """풀 후보(exampool.PoolCand) → 거른 결과. 차례 = POOL2_DROPS(갈래 밖 거름은 건너뜀)."""
    pf = PoolFilter(family=family)
    on = APPLIES.get(family, frozenset())
    status: dict[str, dict[str, tuple[str, str | None, bool]]] = {}
    srcs: dict[str, Mapping[str, Any]] = {}
    table: dict[tuple[str, str], int] = {}
    if "not_in_force_article" in on:
        status, pf.law_articles = law_status(ein, ecs, in_force_on)
    if "prec_stale_article" in on:
        table = amend_table(ein.docs)
        pf.amend_keys = len(table)
        pf.prec_undated = 0
        srcs = {str(d["id"]): (d.get("metadata") or {}).get("src") or {} for d in ein.docs}
    stale_doc: dict[str, tuple[bool, bool]] = {}
    for c in cands:
        st = c.text
        why: str | None = None
        if "not_in_force_article" in on:
            s = status.get(c.origin.doc_id, {}).get(c.origin.unit_key or "")
            if s is not None and s[0] == "not_in_force":
                why = "not_in_force_article"
        if why is None and "prec_stale_article" in on:
            did = c.origin.doc_id
            if did not in stale_doc:
                hits, undated = stale_hits(srcs.get(did) or {}, table)
                stale_doc[did] = (bool(hits), undated)
            hit, undated = stale_doc[did]
            if hit:
                why = "prec_stale_article"
            elif undated:
                pf.prec_undated = (pf.prec_undated or 0) + 1
        if why is None and "stale_org" in on and stale_org(st) is not None:
            why = "stale_org"
        if why is None and "not_self_contained_v2" in on and demonstrative(st) is not None:
            why = "not_self_contained_v2"
        if why is None and "prec_fact_sentence" in on and prec_past(st):
            why = "prec_fact_sentence"
        if why is not None:
            pf.dropped[why] += 1
            continue
        pf.keep.append(c)
    return pf


__all__ = [
    "APPLIES",
    "EX_POOL_DEMONSTRATIVE_V1",
    "EX_POOL_HEAD_V1",
    "EX_POOL_PREC_PAST_V1",
    "EX_POOL_STALE_ORG_V1",
    "EX_PREC_AMEND_RE_V1",
    "EX_PREC_CITE_RE_V1",
    "POOL2_DROPS",
    "POOL_RULE",
    "PoolFilter",
    "amend_keys",
    "amend_table",
    "apply",
    "demonstrative",
    "law_status",
    "plain_cites",
    "prec_past",
    "stale_hits",
    "stale_org",
]
