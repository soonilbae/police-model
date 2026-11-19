# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·FC·G·K)
"""문답 **검사 쪽** 코드 — 마지막 요청이 나간 뒤 판정·기록만 바꾸는 것(엔진 설계 §E4.4·GE47): C1 결정 검사·묶음 단계 근접 중복·망침(breaker)·산출 레코드 짓기.

이 모듈은 `qgreq`(요청 쪽)를 import 하지 않는다 — 그래서 요청 쪽만 고친 것은 `checker_version` 을 바꾸지 않는다(import 닫힘 지문).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from . import gencore as G
from . import qakit as K
from . import qgpost as QP
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen.packflow import CheckOne
from .qgtypes import (
    BASE_C1,
    C1_IDS,
    QG_IDS,
    RULE_VERSION,
    TOPIC_STRATA,
    CheckCtx,
    SlotUnit,
    _titled,
    _without_titles,
    assistant_content,
    candidate_text,
    final_text,
    topic_names,
    user_content,
)

#: 질문에 남은 빈칸·정답 자리표시(모델이 「[정답]」 같은 표지를 그대로 낸 사례 — 파일럿 Qwen 판례 정의 질문)
_PLACEHOLDER = re.compile(
    r"〔\s*\?\s*〕|\[\s*정답\s*\]|\(\s*정답\s*\)|_{3,}|\(\s{2,}\)|\[\s*\?\s*\]|\[\s{2,}\]"
)


def think_leak_tool_aware(
    raws: Sequence[Mapping[str, Any]], final_text: str, *, separate_channel: bool = False
) -> str | None:
    """판 2.5 부터 공용 `G.think_leak` 이 도구 호출의 이름·인수를 보인 글자 수에 셈(판 2.3 에 qagen 만 있던 보정을 공용으로 올림) — 옛 이름을 위한 얇은 위임."""
    return G.think_leak(raws, final_text, separate_channel=separate_channel)


def key_named_check(su: SlotUnit, text: str) -> tuple[str, str | None]:
    """`qg.key_named`(D2-0464 — 「지식을 이름으로 부르는 질문」) — (상태 pass|skip|fail, 실패 이유). 법령·행정규칙은 법령 이름과(조각 글에서 이 사실의 조문 제목 줄이
    있으면) 조문 번호를 질문에 밝혀야 하고, 역방향·응용(할 일) 문항은 핵심어(정답 구간의 반대편 — 정의 용어·주체)를 그대로 써야 한다.
    법령 이름을 알 수 없으면(조각 메타에 없음) 그 몫은 skip(핵심어 몫은 그대로 봄)."""
    flat = K.norm1(text)
    status = "pass"
    if su.legal:
        names = _titled(su, None)  # type: ignore[arg-type]
        if not names:
            status = "skip"
        elif not any(K.norm1(n) in flat for n in names):
            return "fail", f"법령 이름({names[0]!r})이 질문에 없음"
        else:
            art = K.article_key(su.chunk.text, su.slot.sent_start)
            if art and not K.article_named(text, art):
                return (
                    "fail",
                    f"조문 번호({art})가 질문에 없음 — 「{names[0]} {art}」 처럼 법령 이름과 조문을 함께 밝혀야 함",
                )
    anchor = su.anchor
    if anchor and K.norm1(anchor) not in flat:
        return "fail", f"핵심어 {anchor!r} 가 질문에 없음 — 묻는 대상을 이름으로 밝혀야 함"
    return status, None


def topic_name_note(su: SlotUnit, text: str) -> str | None:
    """교재·논문·매뉴얼 질문이 주제 이름(절 제목·문서 제목)의 핵심어를 하나도 안 불렀으면 그 이유, 아니면 None — 판 3.4 부터 **탈락이 아니라 기록만**(D2-0469 ③: 개발 묶음에서 주제 이름 C1 은
    결함 9 · 정상 35 — 빼도 결함 막음 14 → 13). 법령 이름이 질문에 있으면 이름을 부른 것. 주제 이름이 없거나 핵심어가 없으면 None. 안내(프롬프트)는 그대로 유지."""
    if su.legal or su.chunk.stratum not in TOPIC_STRATA:
        return None
    names = topic_names(su.chunk, su.slot.sent_start, su.span)
    named = K.topic_named(text, names)
    if named is None or named or K.law_named(text):
        return None
    return f"주제 이름이 질문에 없음 — 이 문항의 주제 {'·'.join(f'「{n}」' for n in names[:2])} 가운데 하나를 질문에 밝혀야 함"


def recorded_tags(su: SlotUnit, info_recorded: Sequence[Mapping[str, Any]] | None) -> list[str]:
    """한 문항에서 **탈락시키지 않고 기록만 한** 규칙 이름들(정렬·중복 없음) — 자리 단계(`slot.extra.recorded`: 사건 수치 바꿈)와 C1 단계(`info.recorded`: 질문-답 종류·주제 이름 없음)를 합침."""
    tags = {*(su.slot.extra.get("recorded") or ()), *(r["rule"] for r in info_recorded or ())}
    return sorted(tags)


def mask_names(su: SlotUnit, text: str) -> str:
    """질문·진술에서 **법령 이름·별표 표지·주제 이름**을 가린 글(`qg.fact_preserve` 비교용, 판 3.4 — D2-0469 ③). 이름 속 숫자(「별표 2」·「182경찰민원콜센터」)가 근거 문장에 없는 새 값으로 잡히던 것을
    막음. 가리는 것은 이 조각의 이름 그대로(법령 이름·약칭·별표 표지·별표 제목·거르지 않은 머리글·문서 제목)뿐이라 이름 밖의 숫자·부정·경계어는 그대로 비교한다. 공용 `factcheck.py` 는 건드리지 않음."""
    names: list[str] = [*_titled(su, None)]  # type: ignore[arg-type]
    if su.chunk.annex:
        label, atitle = su.chunk.annex
        names += [atitle, f"{label} {atitle}" if label else "", label or ""]
    if su.chunk.stratum in TOPIC_STRATA:
        names += topic_names(su.chunk, su.slot.sent_start, raw=True)
    out = unicodedata.normalize("NFC", text)
    for n in sorted({unicodedata.normalize("NFC", x) for x in names if x}, key=len, reverse=True):
        out = out.replace(n, " ")
    return out


def text_checks(
    ctx: CheckCtx,
    su: SlotUnit,
    text: str,
    final: str | None = None,
    *,
    retrieval: bool = True,
) -> tuple[dict[str, str], list[dict[str, Any]], dict[str, Any]]:
    """모델 글(질문 또는 참 진술) 하나에 qagen C1 결정적 검사 전부(qagen.md §5) — 반환 (검사 id → pass|fail|skip, 실패 [{check, detail}], 측정 {bm25, overlap}).
    생성 중 C1·자기 점검 도구·postcheck `qg.recheck` 가 같은 함수를 부른다.
    `retrieval=False` 는 역검색 순위를 재지 않음(순위 None·검사 skip) — 자기 점검 도구는 BM25 를 돌려주지 않아(SELF_CHECK_IDS) 큰 원천에서 버리는 계산이었음."""
    ch = dict.fromkeys((*BASE_C1[:1], *QG_IDS), "skip")
    failed: list[dict[str, Any]] = []
    rec: list[
        dict[str, Any]
    ] = []  # 판 3.4 — 탈락시키지 않고 기록만 하는 규칙의 발동({rule, detail})
    info: dict[str, Any] = {"recorded": rec}

    def fail(cid: str, detail: str) -> None:
        ch[cid] = "fail"
        failed.append({"check": cid, "detail": detail})

    s, chunk = su.slot, su.chunk
    span, sent = su.span, su.sentence
    final = final if final is not None else final_text(su, text)
    # 꼴
    ch["c1.form_parse"] = "pass"
    ph = _PLACEHOLDER.search(text)
    if ph:
        fail("c1.form_parse", f"빈칸 표시 {ph.group(0)!r} 가 글에 남음")
    if s.form == "truefalse":
        if text.count(span) != 1:
            fail("c1.form_parse", "참거짓 진술에 정답 구절이 정확히 한 번 있어야 함")
        elif re.search(r"[?？]|입니까|무엇인가|고르시오|고르십시오|쓰시오", text):
            fail("c1.form_parse", "진술이 아니라 질문 꼴(의문·발문 어휘)")
    # 코드 몫 — 정답 구간이 조각 글 좌표에 그대로
    probs = K.verify_item(
        chunk.text,
        start=s.start,
        end=s.end,
        span=span,
        sent_start=s.sent_start,
        sent_end=s.sent_end,
        sentence=sent,
        form=s.form,
        kind=s.kind,
        options=s.options,
        truth=s.truth,
        swap={"from": span, "to": s.swap_to} if s.swap_to else None,
        statement=text if s.form == "truefalse" else None,
        reject_in_evidence=ctx.rules.reject_swap_value_in_evidence,
    )
    ch["qg.span_in_source"] = "pass"
    if probs:
        fail("qg.span_in_source", "; ".join(probs))
    # 정답 노출 — 참거짓 진술은 정답 구절이 진술에 들어 있는 것이 정상이라 해당 없음
    if s.form != "truefalse":
        ch["qg.answer_not_in_question"] = "pass"
        if s.kind == "list":
            items = [re.sub(_LISTHEAD, "", ln) for ln in span.split("\n") if ln.strip()]
            leaked = [i for i in items if K.answer_in_question(i, text, min_len=4)]
            if leaked:
                fail("qg.answer_not_in_question", f"목록 항목이 질문에 있음 {leaked[0][:20]!r}")
        elif K.answer_in_question(span, _without_titles(su, text)):
            fail("qg.answer_not_in_question", f"정답 구절 {span!r} 이 질문에 있음")
        elif ak := K.answer_kind_problem(text, span, s.kind, s.form):
            # 판 3.4 — 질문이 묻는 것과 정답 종류가 어긋남(감사 판 11 Q031)은 탈락이 아니라 기록만(D2-0469 — 개발 묶음 한 감사자 갈림 1)
            rec.append({"rule": "answer_kind", "detail": ak})
    # 혼자 섬 / 문맥 귀속 / 서지
    if ctx.rules.self_contained_question:
        refs = dict(
            K.unresolved_references(text)
        )  # 판 3.4 — 문맥 귀속 + 풀리지 않은 지시어 한 규칙
        ch["qg.no_context_attribution"] = "pass"
        if "context" in refs:
            fail("qg.no_context_attribution", f"문맥 귀속 표현 {refs['context']!r}")
        ch["qg.self_contained"] = "pass"
        if len(K.norm1(text)) < 8:
            fail("qg.self_contained", "질문이 너무 짧아 혼자 서지 못함")
        else:
            aw = K.article_without_law(
                text, _titled(su, ctx)
            )  # 판 2.6 — 「법 제78조」「조례 제29조」「제8조의2 제1항」: 법령 이름 없는 조항 번호(이 조각의 법령 이름이 글에 있으면 풀린 것)
            dx = refs.get(
                "deixis"
            )  # 판 2.5 — 동법·이러한·위 ~·이 사건·제3항에 따라(법령 이름 없이) …
            if aw:
                fail("qg.self_contained", f"법령 이름 없는 조항 번호 {aw!r}")
            elif dx:
                fail("qg.self_contained", f"풀리지 않은 지시어 {dx}")
            elif not su.legal and (lr := K.list_reference(text)):
                fail(
                    "qg.self_contained",
                    f"풀리지 않은 지시어 다음 각 호·목({lr!r}) — 가리키는 목록이 글에 없음",
                )
            elif not su.legal and (ic := K.individual_case_reference(text)):
                fail(
                    "qg.self_contained", f"개별 사건의 인물·표현 {ic!r}"
                )  # 판 2.8 — 원고·피고·소외 N·망인·갑/을·익명(○○)
        # D2-0464 — 지식의 열쇠를 이름으로 밝혔나: 법령·행정규칙은 법령 이름 + 조문 번호, 역방향·응용(할 일) 문항은 핵심어(정의 용어·주체). 그 밖의 갈래의
        # 개념·기관·절차 이름은 코드가 알 수 없어 판정(`key_named`)이 봄
        kstat, kdetail = key_named_check(su, text)
        ch["qg.key_named"] = kstat
        if kdetail:
            fail("qg.key_named", kdetail)
        elif tn := topic_name_note(su, text):
            rec.append(
                {"rule": "topic_name_missing", "detail": tn}
            )  # 판 3.4 — 주제 이름 없는 질문은 탈락이 아니라 기록만(D2-0469 ③)
    if ctx.rules.forbid_metadata_questions:
        ch["qg.no_metadata_question"] = "pass"
        m = K.metadata_question(text)
        if m:
            fail("qg.no_metadata_question", f"서지 질문 표현 {m!r}")
    # 사실 보존 · 새 개체 · 언어
    en = ctx.fact_enabled()
    # 판 3.2 — 응용 문항의 상황 값(코드가 정한 x)은 규칙 문장에 없는 값이라 「질문에만 있는 값」으로 잡히지 않게 근거에 보탬
    ev = f"{sent} {su.app['x_text']} {su.app['x_text']}" if su.app else sent
    # 판 3.4 — 비교 전에 질문 속 법령 이름·별표 표지·주제 이름을 가림(이름 속 숫자가 새 값으로 잡히던 것 — D2-0469 ③, 공용 factcheck 는 그대로)
    text_f = mask_names(su, text)
    probs2 = (
        K.statement_fact_problems(text_f, ev, boundary_terms=ctx.boundary_terms, enabled=en)
        if s.form == "truefalse"
        else K.question_fact_problems(text_f, ev, boundary_terms=ctx.boundary_terms, enabled=en)
    )
    ch["qg.fact_preserve"] = "pass" if en else "skip"
    if probs2:
        fail("qg.fact_preserve", "; ".join(f"{a}: {b}" for a, b in probs2))
    r = FC.check_no_new_entities(
        chunk.text,
        text,
        known_names=(*ctx.known_names, *K.own_title_names(chunk.title, chunk.abbrs)),
    )  # 판 3.1 — 조각 자신의 법령·규칙 이름(조각 글에는 이름 줄이 없고 `출처:` 로만 줌)과 그 약칭·접미 꼴은 새 이름이 아님
    ch["qg.no_new_entities"] = r.status
    if r.failed:
        fail("qg.no_new_entities", r.detail)
    # 간체자·깨진 글자 + (fc-3) 원문보다 많은 한자·원문에 없는 가나 — 어체·반복은 문항 한 줄에는 재지 않음
    why = (
        K.language_purity(text)
        or K.korean_problem(text, span=span if s.form == "truefalse" else None)
        or FC.foreign_script(chunk.text, text)
        or K.format_problem(
            text, truefalse=s.form == "truefalse", multi_sentence=s.form == "application"
        )  # 판 2.5 — 각주 번호 누출·빈칸 표시·글자 그대로의 \n·잘린 진술·「무엇은 …」 비문
    )
    ch["qg.language_purity"] = "pass"
    if why:
        fail("qg.language_purity", why)
    # 응용 — 짧은 상황 + 질문 꼴, 상황에 사건 고유 날짜·금액·이름이 없음(D2-0464 ③)
    if s.form == "application":
        ch["qg.application_ok"] = "pass"
        # 판 3.2 — 상황 값은 규칙 문장에 없는 값이라 상황 검사의 「사건 고유 금액·날짜」에 걸리지 않게 근거에 보탬 · 적용 판단(상황 값과 규칙 값의 비교)이 있어야 함
        ap = K.application_problem(text, ev) or K.application_judgment_problem(text, su.app)
        if ap:
            fail("qg.application_ok", ap)
    # 역검색 답 가능성 — 문턱이 null 이면 순위만 기록(0 이 아님)
    rank = (
        ctx.bm25.rank_of(final, (chunk.id, s.sent_start, bm25_sentence_end(su)))
        if ctx.bm25 is not None and retrieval
        else None
    )
    info["bm25"] = {"rank": rank, "k": ctx.bm25_k}
    if ctx.bm25_k is not None and rank is not None:
        ch["qg.bm25_retrieve"] = "pass"
        if rank > ctx.bm25_k:
            fail("qg.bm25_retrieve", f"역검색 순위 {rank} > k {ctx.bm25_k}")
    info["overlap"] = K.overlap_with_evidence(final, sent)
    # 출력 쪽 「같음」
    if ctx.eval_keys:
        ch["qg.eval_match"] = "pass"
        hit = K.eval_hit(text, ctx.eval_keys) or K.eval_hit(final, ctx.eval_keys)
        if hit:
            fail("qg.eval_match", f"차단목록 열쇠 {hit[:20]}…")
    return ch, failed, info


def bm25_sentence_end(su: SlotUnit) -> int:
    """BM25 색인의 문장 키 끝 — 호 목록 꼴의 정답 문장은 도입 줄 + 항목들이라, 색인에는 도입 줄(첫 줄)만 문장으로 있음."""
    s = su.slot
    if s.kind != "list":
        return s.sent_end
    t = su.chunk.text
    e = t.find("\n", s.sent_start)
    return len(t[: e if e != -1 else s.sent_end].rstrip())


_LISTHEAD = r"^\s*(?:[-*+]|\d{1,3}[.)]|[①-⑳㉑-㉟]|[가-하][.)]|\(\d{1,2}\))\s*"


def c1_of(env: Any, su: SlotUnit, g: G.GenAttempt, text: str) -> G.C1Result:
    checks = dict.fromkeys(C1_IDS, "skip")
    failed: list[dict[str, Any]] = []

    def fail(cid: str, detail: str) -> None:
        checks[cid] = "fail"
        failed.append({"check": cid, "detail": detail})

    for cid in BASE_C1:
        checks[cid] = "pass"
    if g.form_error:
        fail(
            g.form_error,
            "구조 출력 해석 실패"
            if g.form_error == "c1.form_parse"
            else "생성 칸 모델 호출 상한 도달",
        )
    if g.truncated:
        fail("c1.truncated", "finish_reason = length")
    if g.think:
        fail("c1.think_leak", g.think)
    if g.text is not None:
        if G.is_refusal(text):
            fail("c1.refusal", text[:40])
        elif G.is_empty_form(text):
            fail("c1.empty_form", "정리 뒤 비었거나 빈 양식")
    hard = {f["check"] for f in failed}
    info: dict[str, Any] = {}
    if text and not hard & {
        "c1.form_parse",
        "c1.refusal",
        "c1.empty_form",
        "c1.call_limit",
        "c1.truncated",
    }:
        ch, fl, info = text_checks(env.ctx, su, text)
        for k, v in ch.items():
            if k == "c1.form_parse" and v == "pass":
                continue
            checks[k] = v
        failed += fl
        if checks["qg.dedup"] == "skip":
            checks["qg.dedup"] = (
                "pass"  # 실행 안 근접 중복은 뒤 묶음 단계가 가림(탈락이면 fail 로 바꿈)
            )
    res = G.C1Result(checks, failed)
    res.info = info  # type: ignore[attr-defined]
    return res


def dedup_pass(
    outcomes: Sequence[G.UnitOutcome], units: Mapping[str, SlotUnit]
) -> dict[str, dict[str, Any]]:
    """같은 실행 안 질문 근접 중복(qagen.md §5 `qg.dedup`) — 8-그램 자카드 ≥ 0.8. 같은 조각 안은 질문만, 다른 조각끼리는 질문 + 정답. 슬롯 id 순으로 먼저 온 쪽을 남기고
    나중 쪽을 `check_failed{c1, qg.dedup}` 로 내림(재시도하지 않음 — 다시 써도 같은 자리). 반환 = {탈락 슬롯 id: {of, jaccard}}."""
    # 판정은 「남긴 것 가운데 슬롯 id 순으로 처음 문턱을 넘는 것」 — 옛 코드는 남긴 것 전부와 짝을 지어 자리 수의 제곱(논문 전체 채택 약 9만이면
    # 수십억 짝·한 코어 몇 시간)이었다. 결과가 같게 후보만 셈: 같은 조각은 그 조각의 남긴 것만(질문끼리), 다른 조각은 질문 + 정답 8-그램 역색인에서
    # 접두 거름(자카드 ≥ t 이면 두 집합이 한 집합의 「드문 낱말 순 앞 ⌊(1−t)|A|⌋+1 개」 안에서 반드시 겹침)으로 고른 것만 옛 식 그대로 잰다.
    entries: list[tuple[G.UnitOutcome, SlotUnit, set[str], set[str]]] = []
    df: Counter[str] = Counter()
    for o in sorted(outcomes, key=lambda x: x.unit_id):
        if o.status != "generated" or not o.text:
            continue
        su = units[o.unit_id]
        q = final_text(su, o.text)
        sqa = K.shingles(q + " ⟂ " + su.expected_answer)
        entries.append((o, su, K.shingles(q), sqa))
        df.update(sqa)
    kept: list[tuple[str, str, set[str], set[str], str]] = []
    by_chunk: dict[str, list[int]] = {}
    inv: dict[str, list[int]] = {}
    dropped: dict[str, dict[str, Any]] = {}
    for o, su, sq, sqa in entries:
        cid, fid = su.chunk.id, su.fact_id
        hit_i, hit = len(kept), None

        def consider(i: int, a: set[str], b: set[str], kid: str) -> None:
            nonlocal hit_i, hit
            if i < hit_i:
                j = K.jaccard(a, b)
                if j >= K.DEDUP_JACCARD:
                    hit_i, hit = i, (kid, round(j, 3))

        for i in by_chunk.get(cid, ()):
            kid, _kc, kq, _kqa, kfact = kept[i]
            # 같은 사실의 다른 꼴(역방향·참거짓·응용)은 일부러 같은 사실을 다시 말하므로 중복으로 보지 않음(D2-0464)
            if kfact != fid:
                consider(i, sq, kq, kid)
        # 크기 거름(자카드 ≥ 0.8 이면 크기 비 ≥ 0.8 — 여유를 둠)
        lo, hi = 0.75 * len(sqa), len(sqa) / 0.75
        pre = sorted(sqa, key=lambda t: (df[t], t))[: int(len(sqa) * 0.25) + 2]
        seen: set[int] = set()
        for t in pre:
            for i in inv.get(t, ()):
                if i in seen or i >= hit_i:
                    continue
                seen.add(i)
                kid, kc, _kq, kqa, kfact = kept[i]
                if kc != cid and kfact != fid and lo <= len(kqa) <= hi:
                    consider(i, sqa, kqa, kid)
        if hit:
            dropped[o.unit_id] = {"of": hit[0], "jaccard": hit[1]}
            o.status, o.stage, o.reasons = "check_failed", "c1", ["qg.dedup"]
            o.text = None
            o.piece_ids, o.records = (
                [],
                [],
            )  # 엔진 흐름이 미리 지어 둔 레코드는 버림 — 근접 중복으로 내려간 문항은 산출에 안 들어감
            if o.attempts:
                o.attempts[-1]["c1"]["qg.dedup"] = "fail"
            o.extra["dedup"] = dropped[o.unit_id]
        else:
            k = len(kept)
            kept.append((o.unit_id, cid, sq, sqa, fid))
            by_chunk.setdefault(cid, []).append(k)
            for t in sqa:
                inv.setdefault(t, []).append(k)
    return dropped


def answer_shape_pass(
    outcomes: Sequence[G.UnitOutcome], units: Mapping[str, SlotUnit]
) -> dict[str, dict[str, Any]]:
    """사후 정답 검사 `qg.answer_shape`(판 3.7 — D2-0513, `qgpost`) — 근접 중복(`dedup_pass`) **뒤에** 채택된 문항만 다시 보고, 걸리면 `check_failed{c1, qg.answer_shape}` 로 내림.
    재시도하지 않는다(정답은 코드가 고른 원문 구간이라 다시 써도 같은 자리). 생성·판정 요청을 하나도 바꾸지 않으므로 장부 재생으로 지난 산출을 다시 거를 수 있다.
    중복 판정 뒤에 돌리므로 이 검사가 중복 판정을 바꾸지 않는다(중복으로 내려간 문항이 되살아나지 않음). 반환 = {탈락 자리 id: {rules, detail}}."""
    dropped: dict[str, dict[str, Any]] = {}
    for o in sorted(outcomes, key=lambda x: x.unit_id):
        if o.status != "generated" or not o.text:
            continue
        su = units[o.unit_id]
        found = QP.answer_shape(
            form=su.form,
            question=final_text(su, o.text),
            span=su.span,
            chunk=su.chunk.text,
            start=su.slot.start,
            end=su.slot.end,
            legal=su.legal,
        )
        if not found:
            continue
        dropped[o.unit_id] = {"rules": QP.rule_names(found), "detail": found[0][1]}
        o.status, o.stage, o.reasons = "check_failed", "c1", [QP.CHECK_ID]
        o.text = None
        o.piece_ids, o.records = [], []  # 엔진 흐름이 미리 지어 둔 레코드는 버림
        o.extra["answer_shape"] = dropped[o.unit_id]
    return dropped


def after_run(outcomes: Sequence[G.UnitOutcome], units: Mapping[str, SlotUnit]) -> None:
    """run 끝 도구 훅(`GenTool.after_run`) — 근접 중복 → 사후 정답 검사 순(판 3.7)."""
    dedup_pass(outcomes, units)
    answer_shape_pass(outcomes, units)


def probe_order(seed: int, ids: Iterable[str]) -> list[str]:
    return sorted(ids, key=lambda i: (G.sha_hex(f"probe:{seed}:{i}"), i))


def break_candidate(su: SlotUnit, final: str, terms: Iterable[str]) -> tuple[str, str] | None:
    """판정 망침 표본 — 질문(진술)의 사실 하나를 코드로 바꿈(숫자·경계어·극성: `FC.break_fact`), 바꿀 자리가 없으면 정답을 오답 보기로 바꿈. 바꿀 수 없으면 None."""
    br = FC.break_fact(final, terms)
    if br is not None:
        return candidate_text(su, br[0]), br[1]
    s = su.slot
    wrong = next((o["text"] for o in s.options if o["text"] != su.span), None)
    if wrong:
        return candidate_text(su, final).replace(
            f"정답 구절: {su.span}", f"정답 구절: {wrong}"
        ), "answer"
    return None


def build_cpt_record(
    env: Any,
    su: SlotUnit,
    o: G.UnitOutcome,
    *,
    served_model: str,
    engine: G.Engine,
    flags: list[str],
    tool_version: str,
) -> dict[str, Any]:
    """채택된 문항 자리 하나 → 문항 레코드(synthetic_jsonl, is_a training_jsonl — qagen.md §3). 대화 틀(채팅 템플릿)이 아니라 질문·정답 구조 칸이고, CPT 글 렌더는 mix 몫."""
    p = env.p
    assert p.model is not None and o.text is not None
    att = o.attempts[-1]
    s = su.slot
    final = final_text(su, o.text)
    sampling = p.sampling[p.model.name].model_dump() if p.sampling else None
    rt = (o.c2 or {}).get("roundtrip") or {}
    gen: dict[str, Any] = {
        "purpose": p.purpose,
        "unit_id": su.chunk.id,
        "slot_id": su.id,
        "unit_key": att["unit_key"],
        "source_doc_id": su.chunk.doc_id,
        "chunk_sha256": su.chunk.sha256,
        "form": s.form,
        "slot_rule": s.kind,
        "template": s.template,
        "fact_id": su.fact_id,
        "bundle": {"index": s.bundle, "size": s.bundle_size},
        "use": "pilot_only" if p.scope == "pilot" else "train",
        "attempt": att["attempt"],
        "answer": {
            "span": su.span,
            "start": s.start,
            "end": s.end,
            "sentence": su.sentence,
            "sentence_start": s.sent_start,
            "sentence_end": s.sent_end,
        },
        "generator": {
            "name": p.model.name,
            "family": p.model.family,
            "repo": p.model.repo,
            "revision": p.model.revision,
            "revision_verified": False,
            "served_model": served_model,
        },
        "engine": {"name": engine.name, "version": engine.version},
        "harness": env.harness_identity(),
        "skills": env.gen_skill_descriptors(su),
        "tools": env.gen_tool_descriptors(su),
        "prompt": env.gen_prompt_descriptor(),
        "pack": env.pack_identity(),
        "gencore": env.gencore_identity(),
        "sampling": sampling,
        "checks": {k: v for k, v in att["c1"].items() if v in ("pass", "skip")},
        "roundtrip": {"answer": rt.get("answer"), "match": rt.get("match")},
        "judge": {
            "verdict": (o.c2 or {}).get("verdict"),
            "reasons": (o.c2 or {}).get("reasons", []),
            "quotes_ok": (o.c2 or {}).get("quotes_ok"),
            "calls": o.judge_calls,
            "ambiguous": (o.c2 or {}).get("ambiguous"),
        },
        "bm25": o.extra.get("bm25") or {"rank": None, "k": p.bm25_k},
        "cleanup": att["cleanup"],
        "flags": flags,
        "eval_refs": [],
    }
    if s.options:
        gen["options"] = [dict(x) for x in s.options]
    if o.extra.get("recorded"):
        gen["recorded"] = list(
            o.extra["recorded"]
        )  # 판 3.4 — 탈락시키지 않고 기록만 한 규칙(사건 수치 바꿈·질문-답 종류·주제 이름 없음)
    if s.extra.get("ambiguous_value"):
        gen["ambiguous_value"] = (
            True  # 같은 문장에 같은 꼴의 값이 나란히 있음(D2-0464 — 거르지 않고 기록만)
        )
    if s.extra.get("anchor"):
        gen["anchor"] = dict(s.extra["anchor"])  # 역방향(할 일) — 정방향 정답 구간(핵심어)
    if su.app:
        gen["application"] = dict(
            su.app
        )  # 응용(판 3.2) — 규칙의 기준·코드가 정한 상황 값·예/아니오 라벨
    if s.form == "truefalse":
        gen["truth"] = bool(s.truth)
        if s.truth is False:
            gen["swap"] = {"from": su.span, "to": s.swap_to}
    return {
        "id": f"{s.form}:{su.chunk.doc_id}:{su.chunk.id}@{s.start}-{s.end}",
        "task_name": f"qagen.{s.form}",
        "messages": [
            {"role": "user", "content": user_content(su, final)},
            {"role": "assistant", "content": assistant_content(su)},
        ],
        "meta": {
            "source": su.chunk.source,
            "source_doc_id": su.chunk.doc_id,
            "unit_key": su.id,
            "group_id": f"doc:{su.chunk.doc_id}",
            "split": "train",
            "rule_version": RULE_VERSION,
            "qa": {"question": final, "answer": assistant_content(su)},
            "gen": gen,
        },
    }


# ───────────────────────────── 엔진 플러그인 꼴(PluginCtx 첫 인자 — 엔진 설계 §E5.1) ─────────────────────────────
# 아래 함수들은 엔진 흐름(`packflow`)이 이름으로 골라 부른다. 구현은 위의 같은 코드이고, 여기서는 엔진 호출 꼴로 감싸기만 한다.


def _text(ctx: Any, text: str) -> tuple[dict[str, str], list[dict[str, Any]], dict[str, Any]]:
    """결정 검사 묶음(`text_checks`)은 한 번에 돌리는 것이 규칙이라 같은 단위·같은 글 안에서는 한 번만 돌려 두고(상태 `memo`) 이름으로 골라 준다. 마지막으로 잰 측정값(bm25·겹침·기록만)도 남김."""
    key = ("qg.text", text)
    memo = ctx.state.memo
    if key not in memo:
        memo[key] = text_checks(ctx.shared.ctx, ctx.unit, text)
    memo["qg.last_info"] = memo[key][2]
    return memo[key]


def check_by_name(name: str) -> Any:
    """검사 하나를 이름으로 — `text_checks` 가 낸 검사 표·탈락 목록에서 그 이름 것을 낸 순서대로 돌려준다(같은 이름이 여러 번 지적할 수 있음)."""

    def fn(ctx: Any, draft: Any, args: Mapping[str, Any]) -> list[CheckOne]:
        del args
        checks, failed, _info = _text(ctx, draft.text)
        mine = [f for f in failed if f["check"] == name]
        if mine:
            return [CheckOne(name, False, f["detail"]) for f in mine]
        if name == "qg.dedup":  # 실행 안 근접 중복은 뒤 묶음 단계가 가림(탈락이면 fail 로 바꿈)
            return [CheckOne(name, True)]
        st = checks.get(name, "skip")
        return [CheckOne(name, True if st == "pass" else None)]

    fn.__name__ = "check_" + name.replace("qg.", "").replace("c1.", "")
    return fn


#: 검사 이름 → 검사 함수 — 플러그인 등록(plugins_check)이 읽음. `c1.form_parse` 는 엔진 내장 항목과 같은 이름의 **글 꼴 검사**(빈칸 표시·참거짓 진술 꼴 — 옛 `text_checks` 가 내던 것)
#: 검사 지적이 쌓이는 순서(옛 `text_checks` 가 내던 순서) — 묶음 `checks.yaml` 의 목록 순서가 이것과 같아야 탈락 이유 순서가 옛 장부와 같다(시험이 대조)
CHECK_ORDER = (
    "c1.form_parse",
    "qg.span_in_source",
    "qg.answer_not_in_question",
    "qg.no_context_attribution",
    "qg.self_contained",
    "qg.key_named",
    "qg.no_metadata_question",
    "qg.fact_preserve",
    "qg.no_new_entities",
    "qg.language_purity",
    "qg.application_ok",
    "qg.bm25_retrieve",
    "qg.eval_match",
    "qg.dedup",
)
CHECKS = {n: check_by_name(n) for n in CHECK_ORDER}


def break_plugin(ctx: Any, text: str, per_kind: Mapping[str, int]) -> tuple[str, str] | None:
    """`breaker` 플러그인 `qg.break_candidate` — (갈래, 망친 후보 글). 망친 후보는 이미 판정 칸이 보는 꼴(`candidate_text`)로 지어 돌려줌."""
    del per_kind
    br = break_candidate(ctx.unit, final_text(ctx.unit, text), ctx.shared.ctx.boundary_terms)
    return None if br is None else (br[1], br[0])


def record_unit(ctx: Any, o: G.UnitOutcome) -> list[dict[str, Any]]:
    """`record` 플러그인 `qg.cpt_record` — 모든 문항 자리의 장부 부가 칸(`o.extra`)을 채우고, 채택된 자리는 문항 레코드를 돌려준다.
    측정값(bm25·겹침·기록만)은 **마지막 C1 이 묶음 검사까지 돈 경우에만** — 내장 항목에 걸려 안 돈 시도는 값 없음."""
    env, su, st = ctx.shared, ctx.unit, ctx.state
    info = (st.memo.get("qg.last_info") or {}) if st.checked else {}
    o.extra = {
        "split": su.chunk.split,
        "stratum": su.stratum,
        "form": su.form,
        "template": su.slot.template,
        "ukey": o.attempts[-1]["unit_key"] if o.attempts else None,
        "final_attempt": max(st.attempt, 0),
        "bm25": info.get("bm25"),
        "overlap": info.get("overlap"),
        "recorded": recorded_tags(su, info.get("recorded")),
    }
    if o.status != "generated":
        return []
    flags = ["covered_overlap"] if su.slot.covered_overlap else []
    rt = ctx.rt
    rec = build_cpt_record(
        env,
        su,
        o,
        served_model=rt.ledger.served_model,
        engine=rt.engine,
        flags=flags,
        tool_version=rt.tool_version,
    )
    o.piece_ids = [rec["id"]]
    return [rec]
