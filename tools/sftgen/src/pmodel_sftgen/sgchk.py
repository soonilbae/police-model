# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(C·FC·NH·PF)
"""검사 쪽 플러그인의 몸 — 결정 검사(§8)·망침(§7 breaker)·레코드(§4)·run 끝 중복 제거(§6). 요청 쪽(`sgreq`)을 import 하지 않는다.

검사는 모두 탈락 검사(always). 공용 사실 검사는 엔진 사본 `factcheck` 의 함수를 불러 **자기 검사 id(`sg.*`)** 로 등록한다(엔진 §E4.6 #8).
같은 함수(`question_checks`·`answer_checks`)를 postcheck 가 처음부터 다시 돌린다(자기 인증 금지 — `sg.values_rechecked`·`sg.core_rechecked`).
상수(되풀이 닮음 문턱 `ECHO_SIM`·지시어 목록·메타 질문 꼴)는 사람 값이 아니라 검사 정의다 — 파일럿에서 규칙별 발동·적중을 재고 조정한다(계약 §8 끝, D2-0468 ⑤).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from . import core as C
from . import formfit as FF
from . import nearhash as NH
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import packflow as PF
from ._vendor.pmodel_gen.quotes import find_norm, norm1, snap_quote, verify_quote
from .sgtypes import RULE_VERSION, SlotUnit

CHECK_RULE = "sg-check-3"  # 판 3(묶음 1.2 — D2-0539 감사): 사례 상황·꾸민 순서·순서 열거 넘침 검사 넷을 더함(규칙 form_rules.yaml)
ECHO_SIM = 0.8  # 응답 글자 2-gram 가운데 질문에도 있는 몫이 이 이상이면 되풀이(판 2 — 분모를 짧은 쪽에서 응답으로 바꿈: 첫 보기 6건 오탐)
ANSWER_MIN_CHARS = 10
_CTX_REF = re.compile(
    r"위\s*(?:의\s*)?(?:글|자료|내용|조문|본문|문서|사례|원문)|이\s*(?:글|자료|문서|본문|조각|원문)(?:에|의|은|는|을|를|에서|에\s*따르면)|"
    r"(?<![항조호목])(?<![항조호목]\s)본문|제시된|주어진|다음\s*글|아래\s*(?:글|자료|내용)|해당\s*(?:글|자료|문서)"
)  # 「제1항 본문」「같은 항 본문」처럼 항·조·호·목 뒤 「본문」은 법률 용어(단서의 짝)라 옆 글 지칭이 아님
_A_CTX_REF = re.compile(
    r"위\s*(?:의\s*)?(?:글|자료|내용|조문|본문|문서|원문)(?:에|의|에서)|이\s*(?:글|자료|문서|본문|원문)(?:에|의|에서)|(?<![항조호목])(?<![항조호목]\s)본문(?:에|의|에서)|제시된|주어진\s*(?:글|자료)|원문에\s*따르면|자료에\s*따르면"
)
_META = re.compile(
    r"(?:개정|신설|시행|공포|발령|제정)\s*(?:일|일자|연도|년도|날짜|된\s*날|한\s*날|번호|시기)|언제\s*(?:개정|신설|시행|공포|발령|제정)|"
    r"사건\s*번호|발령\s*번호|몇\s*쪽|쪽\s*번호|표\s*번호|별표\s*번호|몇\s*번째\s*(?:조|항|호)"
)
_Q_FORM = re.compile(
    r"(?:\?|까\??|시오\.?|세요[.?]?|인가\??|는가\??|나요\??|무엇인지|설명)\s*[)」”\"']*\s*$"
)
_HANGUL = re.compile(r"[가-힣]")
_PROVISO = re.compile(r"다만|단서|그러하지\s*아니")
_PROVISO_A = re.compile(
    r"다만|단서|그러하지\s*아니|예외|제외(?:합니다|됩니다|하고|하며|되며|되고|하면|되면|한다|된다)"
)  # 응답 쪽은 풀어 쓴 말(「… 은 예외입니다」「… 는 제외합니다」)도 단서를 담은 것으로 봄 — 「검정제외자」 같은 이름 속 「제외」는 아님
QUESTION_CHECKS = (
    "sg.q_language",
    "sg.no_context_reference",
    "sg.key_named",
    "sg.no_metadata_question",
    "sg.answer_not_in_question",
    "sg.q_no_new_values",
    "sg.eval_match",
    "sg.eval_near",
    "sg.q_situation",
    "sg.q_no_invented_order",
)
ANSWER_CHECKS = (
    "sg.a_language",
    "sg.evidence_in_source",
    "sg.core_present",
    "sg.a_no_new_values",
    "sg.a_no_new_names",
    "sg.a_quotes_verbatim",
    "sg.a_fact_consistency",
    "sg.a_no_context_reference",
    "sg.a_source_named",
    "sg.not_question_echo",
    "sg.a_no_invented_order",
    "sg.a_list_scope",
)


def _nows(s: str) -> str:
    return "".join(str(s).split())


def _one(cid: str, ok: bool | None, detail: Any = "") -> PF.CheckOne:
    return PF.CheckOne(cid, ok, detail)


def core_text(su: SlotUnit) -> str:
    return "\n".join(su.chunk.text[a:b] for a, b in su.core.spans)


def key_question_answer(question: str, answer: str) -> str:
    """차단목록 파생 층 열쇠 `sha256(norm(question) + '␞' + norm(answer))`(pbench norm.key_question_answer 사본)."""
    import hashlib  # noqa: PLC0415

    return (
        "sha256:"
        + hashlib.sha256((NH.norm(question) + "␞" + NH.norm(answer)).encode("utf-8")).hexdigest()
    )


def eval_keys(question: str, su: SlotUnit) -> list[str]:
    """질문의 차단목록 열쇠 — 질문 · 질문 + 핵심(설명형은 핵심이 없어 질문만)."""
    keys = [NH.key_question(question)]
    if su.core.kind != "none":
        keys.append(key_question_answer(question, core_text(su)))
    return keys


# ───────────────────────────── 질문 단계 ─────────────────────────────


def check_question(cid: str, su: SlotUnit, q: str, *, env: Any, p: Any) -> PF.CheckOne:
    rules = p.qa_rules
    src = su.chunk.text
    if cid == "sg.q_language":
        why = FC.foreign_script(src, q)
        ok = why is None and bool(_HANGUL.search(q)) and bool(_Q_FORM.search(q.strip()))
        return _one(cid, ok, why or ("" if ok else "물음·요청 꼴이 아님"))
    if cid == "sg.no_context_reference":
        if not rules.self_contained_question:
            return _one(cid, None, "qa_rules.self_contained_question = false")
        m = _CTX_REF.search(q)
        return _one(cid, m is None, m.group(0) if m else "")
    if cid == "sg.key_named":
        if not rules.self_contained_question:
            return _one(cid, None, "qa_rules.self_contained_question = false")
        if su.chunk.regulation:
            law = su.chunk.law_name or ""
            ok = bool(law) and _nows(law) in _nows(q)
            return _one(cid, ok, "" if ok else f"법령 이름 「{law}」 이 질문에 없음")
        names = target_names(su)
        hit = [w for n in names for w in C.key_phrase(n, 3).split() if w and w in _nows(q)]
        if not hit:  # 판 2 — 조각 앞머리 낱말만 후보로 삼으면 제대로 이름 붙인 질문(첫 보기 4자리 8건)도 걸림 → 원문에 나오는 낱말이 질문에 있으면 이름이 있는 것
            hit = named_by_source(q, src)
        return _one(
            cid, bool(hit), "" if hit else f"대상 이름({', '.join(names[:3])})이 질문에 없음"
        )
    if cid == "sg.no_metadata_question":
        if not rules.forbid_metadata_questions:
            return _one(cid, None, "qa_rules.forbid_metadata_questions = false")
        m = _META.search(q)
        return _one(cid, m is None, m.group(0) if m else "")
    if cid == "sg.answer_not_in_question":
        return _one(cid, *_answer_leak(su, q))
    if cid == "sg.q_no_new_values":
        if su.form == "situation_to_rule":
            return _one(cid, None, "사례 적용은 상황 값을 지음")
        added = new_values(src, q)
        return _one(cid, not added, added)
    if cid == "sg.eval_match":
        keys = getattr(env, "keys", set()) or set()
        hit = [k for k in eval_keys(q, su) if k in keys]
        return _one(cid, not hit, hit[:1])
    if cid == "sg.eval_near":
        nd, idx = p.near_dup, getattr(env, "near", None)
        if nd is None or idx is None:
            return _one(cid, None, "근접 색인 없음")
        r = NH.near_check(
            q, idx, short_min_words=nd.short_min_words, answer_token_vocab=nd.answer_token_vocab
        )
        return _one(cid, not r.near, {"how": r.how, "skipped": r.skipped})
    if cid == "sg.q_situation":
        if su.form != "situation_to_rule":
            return _one(cid, None, "사례 적용 꼴만")
        ok, why = FF.situation_in(q)
        return _one(cid, ok, why)
    if cid == "sg.q_no_invented_order":
        if su.form == "procedure_order":
            return _one(cid, None, "절차 순서 꼴은 순서 틀이 정답")
        bad = FF.invented_order(q, src, su.core)
        return _one(cid, not bad, bad)
    raise KeyError(cid)


#: 질문 낱말 접두어가 이것으로 시작하면 「대상 이름」으로 안 셈(의문사·서술 군말·흔한 도메인 낱말) — 검사 정의(사람 값 아님)
_NAME_STOP_PREFIX = (
    "무엇", "어떻", "어떤", "어떠", "설명", "방법", "이유", "경우", "다음", "사항", "내용",
    "대하", "관하", "관련", "따라", "따른", "따르", "위하", "있는", "있습", "하는", "합니",
    "입니", "해야", "하여", "되는", "됩니", "말합", "뜻합", "어느", "각각", "구분", "기준",
    "때문", "경찰관", "경찰청", "경찰서", "공무원", "대상자", "사람", "상황",
)  # fmt: skip
_Q_WORD = re.compile(r"[가-힣A-Za-z0-9]{3,}")


def named_by_source(q: str, src: str) -> list[str]:
    """질문 낱말(조사·어미를 떼며 3자까지 줄임) 가운데 원문에 그대로 나오는 것 — 「이 절차는 무엇입니까?」처럼 원문 낱말이 하나도 없는 질문만 이름 없음."""
    flat = _nows(src)
    out: list[str] = []
    for m in _Q_WORD.finditer(q):
        t = m.group(0)
        for k in range(len(t), 2, -1):
            stem = t[:k]
            if stem.startswith(_NAME_STOP_PREFIX):
                break
            if stem in flat:
                out.append(stem)
                break
    return out


def target_names(su: SlotUnit) -> list[str]:
    """그 밖 층의 대상 이름 후보(sg.key_named) — 꼴마다: 용어 · 규칙 문장의 앞 낱말(규정 열쇠 = 가장 가까운 머리는 답이라 뺌 — sg.answer_not_in_question 과 맞물림) ·
    두 구간 제목 · 머리 경로 · 핵심 글·조각 글 앞 낱말."""
    from .sgtypes import heading_path  # noqa: PLC0415

    c = su.core
    path = heading_path(su.chunk, c.start)
    out: list[str] = []
    if c.kind == "term":
        out.append(c.key or "")
    elif c.kind == "rule":
        out.append(C.key_phrase(c.elements[0], 3))
        path = path[:-1]
    elif c.kind == "pair":
        out += list(c.elements[:2])
    out += list(reversed(path))
    if c.kind in ("steps", "set", "none"):
        out.append(C.key_phrase(core_text(su)[:120], 3))
        out.append(C.key_phrase(su.chunk.text[:120], 3))
    return [x for x in out if x]


def _definition_body(sent: str, term: str) -> str:
    m = re.search(
        r"(?:이)?(?:란|라\s*함은|라고\s*함은|이라\s*함은|이란)(.+?)(?:을|를)?\s*(?:말한다|뜻한다|이른다)",
        sent,
    )
    return (m.group(1) if m else sent).strip()


def _answer_leak(su: SlotUnit, q: str) -> tuple[bool, Any]:
    c, nq = su.core, _nows(q)
    if c.kind == "term":
        body = _nows(_definition_body(c.elements[0], c.key or ""))
        leak = len(body) >= 8 and body in nq
        return (not leak, "정의 문장이 질문에 있음" if leak else "")
    if c.kind == "set":
        hits = [k for k in c.keys if C.phrase_in(k, q) >= 0]
        return (len(hits) < 2, hits if len(hits) >= 2 else "")
    if c.kind == "rule":
        if su.chunk.regulation:
            arts = FC.article_tokens(c.key or "")
            hit = sorted(arts & FC.article_tokens(q))
            return (not hit, hit)
        key = _nows(c.key or "")
        leak = len(key) >= 4 and key in nq
        return (not leak, c.key if leak else "")
    return (True, "")


def new_values(src: str, out: str) -> dict[str, Any]:
    """출력의 수치·기간·금액·조문 번호 가운데 원문에 없는 것(엔진 `factcheck.value_diff` 의 「더해진 값」 — 빠진 값은 허용)."""
    _missing, added = FC.value_diff(FC.value_counter(src), FC.value_counter(out), allow_repeat=True)
    arts = sorted(FC.article_tokens(out) - FC.article_tokens(src))
    d: dict[str, Any] = {}
    if added:
        d["values"] = dict(sorted(added.items()))
    if arts:
        d["articles"] = arts
    return d


# ───────────────────────────── 응답 단계 ─────────────────────────────


def snap_evidence(evidence: Any, src: str) -> tuple[list[dict[str, Any]], list[str]]:
    """구조 출력 `evidence` → 조각 안 구간(정규화 `norm-1` 뒤 부분 문자열 → 원문 구간, 숫자·낱말이 다른 인용은 못 찾음 — qagen `snap_quote` 와 같은 규칙). (찾은 것, 못 찾은 인용)."""
    found: list[dict[str, Any]] = []
    miss: list[str] = []
    for e in evidence if isinstance(evidence, list) else []:
        q = str((e or {}).get("quote") or "") if isinstance(e, dict) else ""
        if not q.strip():
            miss.append(q)
            continue
        real = q if verify_quote(q, src)["found"] else snap_quote(q, src)
        hits = find_norm(src, real, min_len=2) if real else []
        if not real or not hits:
            miss.append(q)
            continue
        a, b = hits[0]
        found.append({"quote": src[a:b], "start": a, "end": b})
    return found, miss


def _overlaps(spans: Iterable[tuple[int, int]], a: int, b: int) -> bool:
    return any(s < b and a < e for s, e in spans)


def check_answer(
    cid: str,
    su: SlotUnit,
    ans: str,
    *,
    question: str,
    fields: Mapping[str, Any] | None,
    env: Any,
    p: Any,
) -> PF.CheckOne:
    src = su.chunk.text
    if cid == "sg.a_language":
        why = FC.foreign_script(src, ans)
        lv = FC.speech_level_counts(ans)
        ok = why is None and lv["hamnida"] >= 1 and lv["handa"] == 0
        return _one(cid, ok, why or ("" if ok else lv))
    if cid == "sg.evidence_in_source":
        found, miss = snap_evidence((fields or {}).get("evidence"), src)
        if not found or miss:
            return _one(cid, False, {"found": len(found), "missing": [m[:40] for m in miss]})
        if su.core.kind != "none" and not any(
            _overlaps(su.core.spans, e["start"], e["end"]) for e in found
        ):
            return _one(cid, False, "근거 인용이 핵심 구간과 겹치지 않음")
        return _one(cid, True, {"found": len(found)})
    if cid == "sg.core_present":
        return _one(cid, *core_present(su, ans))
    if cid == "sg.a_no_new_values":
        base = src + ("\n" + question if su.form == "situation_to_rule" else "")
        added = new_values(base, ans)
        return _one(cid, not added, added)
    if cid == "sg.a_no_new_names":
        known = set(getattr(env, "law_names", set()) or set()) | (
            {su.chunk.law_name} if su.chunk.law_name else set()
        )
        r = FC.check_no_new_entities(src + "\n" + question, ans, known_names=known)
        return _one(cid, r.status != "fail", r.detail)
    if cid == "sg.a_quotes_verbatim":
        known = set(getattr(env, "law_names", set()) or set()) | (
            {su.chunk.law_name} if su.chunk.law_name else set()
        )
        bad = [
            s
            for s in FC.quoted_segments(ans)
            if s not in known
            and _nows(s) not in {_nows(k) for k in known}
            and not find_norm(src, s, min_len=2)
        ]
        return _one(cid, not bad, [b[:40] for b in bad])
    if cid == "sg.a_fact_consistency":
        return _one(
            cid,
            *fact_consistency(su, ans, fields, enabled=list(p.fact_checks), terms=p.boundary_terms),
        )
    if cid == "sg.a_no_context_reference":
        m = _A_CTX_REF.search(ans)
        return _one(cid, m is None, m.group(0) if m else "")
    if cid == "sg.a_source_named":
        if not su.chunk.regulation:
            return _one(cid, None, "법령·행정규칙 층만")
        law = su.chunk.law_name or ""
        ok = bool(law) and _nows(law) in _nows(ans)
        return _one(cid, ok, "" if ok else f"법령 이름 「{law}」 이 응답에 없음")
    if cid == "sg.not_question_echo":
        if len(_nows(ans)) < ANSWER_MIN_CHARS:
            return _one(cid, False, "응답이 너무 짧음")
        sim = _bigram_sim(ans, question)
        return _one(cid, sim < ECHO_SIM, {"sim": round(sim, 3)})
    if cid == "sg.a_no_invented_order":
        if su.form == "procedure_order":
            return _one(cid, None, "절차 순서 꼴은 순서 틀이 정답")
        bad = FF.invented_order(ans, src, su.core)
        return _one(cid, not bad, bad)
    if cid == "sg.a_list_scope":
        if su.core.kind not in ("steps", "set"):
            return _one(cid, None, "절차 순서·요건 나열 꼴만")
        over = FF.ordinal_overcount(ans, su.core)
        return _one(cid, over is None, over or "")
    raise KeyError(cid)


def _bigram_sim(a: str, b: str) -> float:
    """응답(a) 글자 2-gram 가운데 질문(b)에도 있는 몫 — 응답이 질문에 거의 다 들어 있으면 되풀이.

    판 1 은 분모가 두 쪽 중 짧은 쪽이라, 질문이 짧고 응답이 길면(법령 이름·용어를 응답이 다시 말하는 정의 질문 등) 질문이 응답에 다 들어 있다는 이유만으로 걸렸다(첫 보기 6건).
    """
    x, y = _nows(a), _nows(b)
    ga = {x[i : i + 2] for i in range(len(x) - 1)}
    gb = {y[i : i + 2] for i in range(len(y) - 1)}
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / len(ga)


def core_present(su: SlotUnit, ans: str) -> tuple[bool | None, Any]:
    """꼴별 결정 검사(계약 §5.1 표) — 용어 · 순서 · 집합 전부 · 규정 열쇠 · 두 구간."""
    c = su.core
    if c.kind == "none":
        return None, "설명형 — 코드 고정 핵심 없음(근거 대조만)"
    if c.kind == "term":
        ok = _nows(c.key or "") in _nows(ans)
        return ok, "" if ok else f"용어 「{c.key}」 가 응답에 없음"
    if c.kind == "steps":
        ok, missing = C.order_ok(ans, c.keys)
        return ok, ("" if ok else ({"missing": missing} if missing else "단계 순서가 원문과 다름"))
    if c.kind == "set":
        missing = C.all_present(ans, c.keys)
        return not missing, ({"missing": missing} if missing else "")
    if c.kind == "rule":
        if su.chunk.regulation:
            arts = FC.article_tokens(c.key or "")
            law = su.chunk.law_name or ""
            ok = bool(arts & FC.article_tokens(ans)) and _nows(law) in _nows(ans)
        else:
            ok = C.phrase_in(C.key_phrase(c.key or "", 3), ans) >= 0
        return ok, "" if ok else f"규정 열쇠 「{c.key}」 가 응답에 없음"
    if c.kind == "pair":
        missing = C.all_present(ans, c.keys)
        return not missing, ({"missing": missing} if missing else "")
    return None, ""


def fact_consistency(
    su: SlotUnit,
    ans: str,
    fields: Mapping[str, Any] | None,
    *,
    enabled: Sequence[str],
    terms: Sequence[str],
) -> tuple[bool | None, Any]:
    """근거·핵심이 가리키는 원문과 응답 사이에서 경계어 짝·양태 갈래·부정 수·단서가 어긋나지 않음 — 켜는 갈래는 `fact_checks`(D2-0153 facts_match_source)."""
    src = su.chunk.text
    found, _miss = snap_evidence((fields or {}).get("evidence"), src)
    ref = "\n".join([core_text(su) if su.core.kind != "none" else "", *(e["quote"] for e in found)])
    if not ref.strip():
        return None, "대조할 근거 없음"
    probs: dict[str, Any] = {}
    t = tuple(terms or FC.DEFAULT_BOUNDARY_TERMS)
    if "numbers" in enabled:
        extra = sorted(set(FC.boundary_pairs(ans, t)) - set(FC.boundary_pairs(src, t)))
        if extra:
            probs["boundary"] = [f"{n} {w}" for n, w in extra]
    if "modality" in enabled:
        more = sorted(FC.modality_classes(ans) - FC.modality_classes(src))
        if more:
            probs["modality"] = more
    if "polarity" in enabled and FC.negation_count(ans) > FC.negation_count(src):
        probs["polarity"] = {"answer": FC.negation_count(ans), "source": FC.negation_count(src)}
    if (
        "proviso" in enabled
        and su.core.kind == "rule"
        and _PROVISO.search(ref)
        and not _PROVISO.search(ans)
    ):
        probs["proviso"] = "근거의 단서(다만…)가 응답에 없음"
    elif "proviso" in enabled and not _PROVISO_A.search(ans):
        # 판 3(묶음 1.2 — 감사 S075·S058 꼴): 근거로 옮긴 문장 바로 뒤에 붙은 단서(「… 한다. 다만, …」)를 응답이 통째로 뺌
        # (응답에 「다만·예외·제외합니다」가 없고 단서 몸의 열쇠 어구도 없을 때)
        tail = [
            x
            for e in found
            if (x := FF.proviso_dropped(src, e["end"], ans, e["quote"])) is not None
        ]
        if tail:
            probs["proviso_after_evidence"] = tail
    return (not probs), probs


# ───────────────────────────── 등록되는 검사 함수 ─────────────────────────────


def _make(cid: str) -> Any:
    def fn(ctx: Any, draft: PF.Draft, args: Mapping[str, Any]) -> PF.CheckOne:
        su: SlotUnit = ctx.unit
        if cid in QUESTION_CHECKS:
            return check_question(cid, su, draft.text, env=ctx.shared, p=ctx.params)
        q = (ctx.state.steps or {}).get("question", "")
        return check_answer(
            cid, su, draft.text, question=q, fields=draft.fields, env=ctx.shared, p=ctx.params
        )

    fn.__name__ = cid.replace(".", "_")
    return fn


CHECKS = {cid: _make(cid) for cid in (*QUESTION_CHECKS, *ANSWER_CHECKS)}


def question_checks(su: SlotUnit, q: str, *, env: Any, p: Any) -> list[PF.CheckOne]:
    return [check_question(cid, su, q, env=env, p=p) for cid in QUESTION_CHECKS]


def answer_checks(
    su: SlotUnit, ans: str, *, question: str, fields: Mapping[str, Any] | None, env: Any, p: Any
) -> list[PF.CheckOne]:
    return [
        check_answer(cid, su, ans, question=question, fields=fields, env=env, p=p)
        for cid in ANSWER_CHECKS
    ]


# ───────────────────────────── 망침(판정 감도) ─────────────────────────────

BREAK_KINDS = (
    "number_out",
    "number_in",
    "boundary",
    "modality",
    "drop_element",
    "add_element",
    "swap_steps",
    "rule_key",
)
#: 위 갈래가 모두 못 만들 때의 마지막 수 — 엔진 사실 검사의 갈래별 망침(부정·단서 — 계약 §7 의 양태 뒤집음과 같은 뜻의 일반형)
FALLBACK_KINDS = ("negation", "proviso")
_NUM = re.compile(r"(?<![\d.,])(\d{1,6})(?![\d.,])")
_BOUND = {"이상": "초과", "초과": "이상", "이하": "미만", "미만": "이하", "이내": "초과"}
_MOD = (
    ("하여야 합니다", "할 수 있습니다"),
    ("할 수 있습니다", "하여야 합니다"),
    ("해야 합니다", "할 수 있습니다"),
    ("하여서는 아니 됩니다", "할 수 있습니다"),
)


def _break_one(kind: str, su: SlotUnit, text: str) -> str | None:
    src = su.chunk.text
    src_nums = [int(m.group(1)) for m in _NUM.finditer(src)]
    if kind in ("number_out", "number_in"):
        m = _NUM.search(text)
        if not m:
            return None
        v = int(m.group(1))
        if kind == "number_out":
            w = v + 1
            while w in src_nums:
                w += 1
        else:
            others = sorted({x for x in src_nums if x != v})
            if not others:
                return None
            w = others[0]
        return text[: m.start(1)] + str(w) + text[m.end(1) :]
    if kind == "boundary":
        for a, b in _BOUND.items():
            m = re.search(rf"(\d\s*[가-힣%]{{0,4}}\s*){a}", text)
            if m:
                i = m.end() - len(a)
                return text[:i] + b + text[i + len(a) :]
        return None
    if kind == "modality":
        for a, b in _MOD:
            if a in text:
                return text.replace(a, b, 1)
        return None
    c = su.core
    if kind == "drop_element" and c.kind in ("set", "steps") and len(c.keys) >= 2:
        w = c.keys[-1].split()[0]
        sents = re.split(r"(?<=[.다])\s+", text)
        keep = [s for s in sents if w not in s]
        if 0 < len(keep) < len(sents):
            return " ".join(keep)
        return None
    if kind == "add_element" and c.kind == "set":
        from .core import list_blocks  # noqa: PLC0415

        others = [
            src[a:b].strip()
            for blk in list_blocks(src)
            for a, b in blk.items
            if not _overlaps(c.spans, a, b) and src[a:b].strip()
        ]
        if not others:
            return None
        return text.rstrip() + f" 또한 {others[0][:60]}도 요건에 해당합니다."
    if kind == "swap_steps" and c.kind == "steps" and len(c.keys) >= 2:
        a, b = c.keys[0].split()[0], c.keys[1].split()[0]
        ia, ib = text.find(a), text.find(b)
        if ia < 0 or ib < 0 or ia == ib:
            return None
        t = text.replace(a, "\x00").replace(b, a).replace("\x00", b)
        return t if t != text else None
    if kind == "rule_key" and c.kind == "rule" and su.chunk.regulation:
        arts = sorted(FC.article_tokens(src) - FC.article_tokens(c.key or ""))
        mine = sorted(FC.article_tokens(c.key or ""))
        if not arts or not mine or mine[0] not in text:
            return None
        return text.replace(mine[0], arts[0], 1)
    return None


def break_answer(ctx: Any, text: str, per_kind: Mapping[str, int]) -> tuple[str, str] | None:
    """`sg.break_answer` — 통과 응답을 망쳐 같은 판정 칸으로(망친 글은 산출에 안 들어감). 갈래는 지금까지 적게 쓴 것부터(같으면 고정 순서)."""
    su: SlotUnit = ctx.unit
    for kind in sorted(BREAK_KINDS, key=lambda k: (per_kind.get(k, 0), BREAK_KINDS.index(k))):
        bad = _break_one(kind, su, text)
        if bad is not None and bad != text:
            return kind, bad
    for k in FALLBACK_KINDS:
        bad = FC.break_fact_kind(text, k, FC.DEFAULT_BOUNDARY_TERMS)
        if bad is not None and bad != text:
            return f"fc_{k}", bad
    return None


# ───────────────────────────── 레코드 ─────────────────────────────


def build_record(ctx: Any, outcome: Any) -> list[dict[str, Any]]:
    """`sg.sft_record` — 채택 단위의 레코드(계약 §4·§3.2). 응답은 완결 문장 대화로 직접 짓고 하류가 다시 펴지 않음(T8)."""
    if outcome.status != "generated":
        return []
    su: SlotUnit = ctx.unit
    env, p = ctx.shared, ctx.params
    steps = ctx.state.steps or {}
    q = steps.get("question", "")
    a = outcome.text or ""
    fields = ctx.state.memo.get("fields") or {}
    evidence, _miss = snap_evidence(fields.get("evidence"), su.chunk.text)
    c2 = outcome.c2 or {}
    ukey = su.unit_key_article
    last_key = (outcome.attempts[-1] if outcome.attempts else {}).get("unit_key")
    pk = env._pack()
    judge_name = (
        (env.judge_identity() or {}).get("name") if hasattr(env, "judge_identity") else None
    )
    rec = {
        "id": su.record_id,
        "task_name": f"sftgen.{su.form}",
        "messages": [{"role": "user", "content": q}, {"role": "assistant", "content": a}],
        "meta": {
            "source": su.chunk.source,
            "source_doc_id": su.chunk.doc_id,
            "unit_key": ukey,
            "group_id": su.chunk.doc_id,
            "split": "train",
            "rule_version": RULE_VERSION,
            "qa": {"question": q, "answer": a},
            "task": {"family": su.family, "form": su.form, "share_tags": su.share_tags},
            "context": {
                "doc_id": su.chunk.doc_id,
                "chunk_id": su.chunk.id,
                "mode": "none",
                "chars": len(su.chunk.text),
            },
            "exposure_key": f"{su.chunk.doc_id}#{ukey or ''}",
            "gen": {
                "unit_id": su.chunk.id,
                "unit_key": last_key,
                "chunk_sha256": su.chunk.sha256,
                "use": "pilot_only" if p.scope == "pilot" else "train",
                "pack": {"id": pk.id, "version": pk.version, "request_digest": pk.request_digest},
                "generator": {"name": p.model.name, "family": p.model.family},
                "judge": {
                    "model": judge_name or p.model.name,
                    "outcome": "pass",
                    "items": list(c2.get("checklist") or []),
                    "quotes": list(c2.get("quotes") or []),
                },
                "form": su.form,
                "stratum": su.stratum,
                "asker": su.asker,
                "core": su.core.as_record(),
                "evidence": evidence,
                "attempts": len(outcome.attempts),
                "flags": [],
            },
        },
    }
    outcome.piece_ids = [rec["id"]]
    return [rec]


# ───────────────────────────── run 끝 중복 제거 ─────────────────────────────


def slot_id_of(rec: Mapping[str, Any]) -> str:
    """레코드에서 자리 id 를 다시 지음 — `<조각 id>@<꼴>@<핵심 시작>-<핵심 끝>`(레코드 id 끝의 `@시작-끝` 과 gen.unit_id·form)."""
    g = rec["meta"]["gen"]
    return f"{g['unit_id']}@{g['form']}@{str(rec['id']).rsplit('@', 1)[-1]}"


def dedup_pass(outcomes: Sequence[Any], units: Mapping[str, SlotUnit]) -> dict[str, dict[str, Any]]:
    """`sg.dedup`(run 끝 훅 — 계약 §6, GE101): 같은 run 안 정규화 질문(`norm-1`)이 앞서 남긴 것과 같으면 뒤 자리를 `check_failed{c1, sg.dedup}` 로 내리고 레코드를 버림(다시 쓰지 않음)."""
    kept: dict[str, str] = {}
    dropped: dict[str, dict[str, Any]] = {}
    for o in sorted(outcomes, key=lambda x: x.unit_id):
        if o.status != "generated" or not o.records:
            continue
        q = o.records[0]["meta"]["qa"]["question"]
        k = NH.norm(q)
        if k in kept:
            dropped[o.unit_id] = {"of": kept[k]}
            o.status, o.stage, o.reasons = "check_failed", "c1", ["sg.dedup"]
            o.text = None
            o.piece_ids, o.records = [], []
            if o.attempts:
                o.attempts[-1].setdefault("c1", {})["sg.dedup"] = "fail"
            o.extra["dedup"] = dropped[o.unit_id]
        else:
            kept[k] = o.unit_id
    return dropped


__all__ = [
    "ANSWER_CHECKS",
    "BREAK_KINDS",
    "CHECKS",
    "QUESTION_CHECKS",
    "answer_checks",
    "break_answer",
    "build_record",
    "dedup_pass",
    "norm1",
    "question_checks",
]
