# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(FM·PK·T·V)
"""요청 쪽 플러그인의 몸 — assign·context·feedback·llm_tool(docs/tools/casegen.md §6). 결정적(시각·난수·파일·네트워크 없음).

- `cg.context` 는 칸마다 자리를 준다: 서류 칸(`gen.render`) = 뼈대 요약·가상화 표·꼴 계획이 기록에 요구하는 재료·범죄사실 글 /
  문항 칸(`gen.questions`) = 꼴 계획(코드가 정한 정답 포함)·번호 붙인 원천(판결의 법령의 적용·판단 절·현행 조문)·번호 붙인 기록 /
  판정·망침 칸 = 범죄사실(번호 없음 — 바꾼 사실 대조용)·번호 붙인 원천·기록·문항(근거 번호를 도구가 자른 글로 풀어 보임)·바꾼 사실 목록. 판정·망침 칸의 기록은 앞 단계 글(`steps["render"]`).
  〔CG4 · 사람 결정 D2-0602〕 범죄사실 절 문장에는 번호를 주지 않는다(`cgtypes.judgment_sents`) — 문항 칸은 범죄사실을 보지 않고 기록 R 번호로 사실을 인용한다.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping
from typing import Any

from . import casecheck as CC
from . import cgview as V
from . import forms as FM
from . import packdata as PK
from . import skeleton as SK
from ._vendor.pmodel_gen.cells.tool_loop import ToolSpec
from ._vendor.pmodel_gen.pack import compose
from ._vendor.pmodel_gen.quotes import snap_quote, verify_quote
from .cgtypes import CaseUnit, law_heads, numbered

VICTIM_LABEL = {
    "individual": "개인",
    "org": "법인·단체",
    "state": "국가·지방자치단체(공무)",
    "none": "없음(피해자 없는 죄)",
}
#: 판정 이유 가운데 서류 쪽(문항을 고쳐도 안 풀림 — 고쳐 쓰지 않음, 계약 §6)
RECORD_SIDE_REASONS = frozenset({"record_invalid", "fact_change_affects", "statement_missing"})


def gen_skill_names(u: CaseUnit) -> list[str]:
    return [
        sk.name
        for cell in ("gen.render", "gen.questions")
        for sk in compose(PK.pack(), cell, u.axes)
    ]


def judge_skill_names(u: CaseUnit) -> list[str]:
    return [sk.name for sk in compose(PK.pack(), "judge", u.axes)]


def assign_axes(ctx: Any) -> dict[str, str]:
    """`cg.assign` — 축 값(층 하나). 꼴 배정·가상화는 자리 계획 때 코드가 정해 단위 assignment 글에 들어 있음(엔진은 그 글을 배정 글로 씀)."""
    return dict(ctx.unit.axes)


def _cast(u: CaseUnit) -> str:
    """등장인물 줄 — 범죄사실이 「피해자 공소외 N」 으로 적은 역할에는 「(피해자)」 를 붙임(따로 「피해자」 인물이 없음 — 〔cg-skeleton-2〕)."""
    assert u.sk is not None
    victims = set(SK.victim_aliases(u.facts or ""))
    return "\n".join(
        f"- {role}{'(피해자)' if role in victims else ''}: {name}" for role, name in u.sk.cast
    )


def _brief(u: CaseUnit) -> str:
    sk = u.sk
    assert sk is not None
    shift = sk.year_shift
    # 〔cg-check-3 시범 실생성 뒤〕 범죄사실 글의 날짜는 도구가 이미 옮겨 보임(V.shifted_facts) — 옮기기 전 날짜를 다시 보이지 않음(모델이 원래 날짜를 기록에 남긴 결함 5/35 시도)
    dates = ", ".join(dict.fromkeys(sk.shifted_dates)) or "(없음)"
    lines = [
        f"판결 죄명: {', '.join(sk.offenses)}",
        f"피해자 종류: {VICTIM_LABEL.get(sk.victim_kind, sk.victim_kind)}"
        + (" · 피해자 사망" if sk.victim_dead else ""),
        f"재산범죄: {'예 — 피해금액을 적을 수 있음' if sk.property else '아니오 — 피해금액 칸을 쓰지 마십시오'}",
        f"고소장: {'쓸 수 있음(살아 있는 개인·법인 피해자)' if sk.victim_kind in ('individual', 'org') and not sk.victim_dead else '쓰지 마십시오'}",
        "긴급체포: "
        + (
            "기록에 긴급체포를 쓸 수 있음(법정형 장기 3년 이상)"
            if sk.max_years is not None and sk.max_years >= 3
            else "기록에 긴급체포를 쓰지 마십시오(장기 3년 미만이거나 현행 조문으로 확인되지 않음)"
        ),
        f"장소: {' '.join(x for x in sk.region if x)} — 업종 일반명만(도로명·번지·실제 상호 금지), 기관은 이름 없이 「관할 경찰서」·「관할 법원」·「○○은행」처럼. 범죄사실 글의 「{V.PLACE_MASK}」 는 도구가 가린 원래 지명·기관 이름입니다 — 정해 준 장소나 이름 없는 말로 쓰십시오",
        f"날짜: 범죄사실 글의 날짜는 도구가 이미 {shift:+d}년 옮겨 적었습니다 — 그 날짜를 그대로 쓰십시오(범죄사실의 날짜: {dates})",
        _record_dates_line(u),
        f"범죄사실의 금액(그대로 씀 — 이 밖의 금액·합계·총액·나눈 금액은 쓰지 않음): {', '.join(f'{a:,}원' for a in sk.fact_amounts) or '(없음)'}",
    ]
    if "amount_calc" in u.forms and sk.amount_total is not None:
        lines.append(f"합계 금액(기록에 적지 않음 — 금액 계산 문항의 정답): {sk.amount_total:,}원")
    if sk.repeat is not None:
        lines.append(
            f"전과(누범 재료 — 기록의 전과 조회·진술에 넣음): 앞선 형의 집행 종료일 {sk.repeat['prior_end_shifted']}(옮긴 날짜)"
        )
    if sk.not_guilty:
        lines.append(f"쓰지 않을 사실: 판결이 인정하지 않은 부분({', '.join(sk.not_guilty)} 절)")
    return "\n".join(lines)


def _record_dates_line(u: CaseUnit) -> str:
    """기록 작성 날짜 줄(도구가 정함 — `cgview.record_dates`, cg-check-5)."""
    rd = V.record_dates(u)
    if not rd:
        return "기록 작성 날짜: 신고·조사 날짜를 쓰면 그 날짜를 additions 에도 적습니다"
    a, b, c = (V.korean_date(x) for x in rd)
    return (
        f"기록 작성 날짜(도구가 정함): 신고 {a} · 조사 {b} · 회보·보고 {c} — 신고·조사·회보 날짜는 이 셋만 씁니다. "
        "그 밖의 날짜(범죄사실에 없는 배경 날짜)는 쓰지 않습니다 — 꼭 써야 하면 additions 에 그 날짜와 함께 적습니다"
    )


_NEEDS = {
    "amount_calc": "금액 계산 문항이 있음 — 범죄사실의 개별 금액은 기록(피해 진술·피해 내역)에 그대로 적되, 합계 금액은 기록에 적지 마십시오(문항의 정답)",
    "amount_lookup": "금액 찾기 문항이 있음 — 범죄사실의 금액을 기록에 그대로 적으십시오",
    "amount_meaning": "금액의 뜻 문항이 있음 — 피해금액과 성격이 다른 금액(범죄사실에 있는 것)도 기록에 적으십시오",
    "repeat_date": "누범 날짜 문항이 있음 — 전과 조회 회보나 진술에 앞선 형의 집행 종료일을 적으십시오",
    "claim_judgment": "주장에 대한 판단 문항이 있음 — 피의자 신문조서에 피의자의 주장(판결의 「판단」 절에 나온 주장)을 적으십시오",
    "evidence_eval": "증거 평가 문항이 있음 — 진술·증거 서류가 둘 이상 있게 쓰십시오",
    "victim_identify": "피해자 특정 문항이 있음 — 피해자가 누구인지(누구의 재산·법익인지) 기록에서 드러나게 쓰십시오",
    "co_principal": "공동정범 문항이 있음 — 공범의 역할 분담이 기록에서 드러나게 쓰십시오",
    "attempt": "미수 문항이 있음 — 범행이 어디까지 진행됐는지 기록에서 드러나게 쓰십시오",
    "post_accident": "사고 후 조치 문항이 있음 — 사고 뒤 운전자의 행동이 기록에서 드러나게 쓰십시오",
    "causation": "인과 문항이 있음 — 행위와 결과(상해·사망)의 경과가 기록에서 드러나게 쓰십시오",
    "confession": "자백 감면 문항이 있음 — 자백한 때와 경위가 기록에서 드러나게 쓰십시오",
    "element_fact": "구성요건 문항이 있음 — 범죄사실의 행위가 기록(진술·서류)에 구체적으로 드러나게 쓰십시오",
}


def _needs(u: CaseUnit) -> str:
    lines = [_NEEDS[f] for f in u.forms if f in _NEEDS]
    cores = V.answer_cores(u)
    if cores:
        # 〔cg-check-5〕 법 적용 꼴 정답이 기록에 새면 문항 재시도로 못 고침(기록이 이미 정해짐) — 서류에서 미리 막음(서류 단계 cg.k6_leak 가 잡음)
        lines.append(
            "법 적용 문항이 있음 — 기록 어디에도(서류 이름·진단서·수사보고 의견 포함) "
            + "·".join(f"「{c}」" for c in cores)
            + " 글자를 쓰지 마십시오(정답이 드러남). 그 사실은 행위·결과로 적으십시오(예: 다친 부위와 치료 기간, 「진단서」)"
        )
    return "\n".join(f"- {x}" for x in lines) or "- (따로 없음)"


#: 객관식 꼴 정답 보기를 기록 글 그대로 옮기면 「정답 글이 기록에 그대로 있음」(cg.k6_leak) — 사실을 보기로 쓰는 판단 꼴(cg-check-5 · 묶음 판 6)
_PARAPHRASE_FORMS = frozenset(
    {
        "element_fact",
        "evidence_eval",
        "causation",
        "claim_judgment",
        "co_principal",
        "attempt",
        "post_accident",
        "confession",
        "amount_meaning",
    }
)
_KIND_HOW = {
    "choice": "객관식 — options 에 보기 4개(보기 글 앞에 ①·1) 같은 번호를 붙이지 않음), answer 는 정답 보기 번호 「1」~「4」",
    "short": "단답 — options 는 빈 목록 [], answer 는 짧은 답 글",
    "set": "단답 — options 는 빈 목록 [], answer 는 조문 「법령 이름 제N조」(여럿이면 쉼표로)",
    "date": "단답 — options 는 빈 목록 [], answer 는 날짜 「YYYY. M. D.」",
    "amount": "단답 — options 는 빈 목록 [], answer 는 금액 「N원」(예: 12,000,000원)",
}

#: 긴급체포 꼴 오답 보기(정답 표지 「할 수 있」·「가능」 / 「할 수 없」·「불가」 를 담지 않음 — 법으로 분명히 틀린 이유). 사건마다 sha256 순으로 둘을 고름
_ARREST_NO = (
    "할 수 없다 — 현행범인이 아니면 영장 없이 사람을 체포하지 못하므로",
    "할 수 없다 — 긴급체포는 검사만 하며 사법경찰관에게는 그 권한이 없으므로",
    "할 수 없다 — 피의자가 범행을 부인하는 동안에는 영장 없이 체포하지 못하므로",
    "할 수 없다 — 범행한 날부터 하루가 지나면 영장 없는 체포가 모두 금지되므로",
)
_ARREST_YES = (
    "할 수 있다 — 도망할 염려만 있으면 죄의 무게와 관계없이 허용되므로",
    "할 수 있다 — 피해자가 수사기관에 피의자의 처벌을 원한다는 뜻을 밝혔으므로",
    "할 수 있다 — 사법경찰관은 검사의 지휘만 받으면 언제든 영장 없이 체포하므로",
    "할 수 있다 — 범행한 날부터 아직 1년이 지나지 않아 수사가 급한 사건이므로",
)


def _pick2(pool: tuple[str, ...], seed: str) -> list[str]:
    return sorted(pool, key=lambda x: hashlib.sha256(f"{seed}:{x}".encode()).hexdigest())[:2]


def arrest_options(u: CaseUnit) -> tuple[list[str], int] | None:
    """긴급체포 꼴 보기 넷과 정답 번호(1~) — **도구가 씀**(cg-check-5 · 묶음 판 6: 모델이 쓴 오답이 정답 표지 「할 수 있」·「가능」 을 담거나 정답이 표지를 빠뜨려
    `cg.answer_from_skeleton` 탈락 4/4 시도). 정답 = 뼈대 법정형 장기(현행 조문 구절)로 가능·불가, 오답 = 장기 반대 하나 + 법으로 분명히 틀린 이유 둘(사건마다 고름).
    정답 위치는 레코드를 지을 때 도구가 다시 섞음(계약 §5.2) — 여기 순서는 뜻 없음."""
    g = u.gold.get("arrest")
    if not g:
        return None
    ok = g.get("any") == ["할 수 있", "가능"]
    # 법정형 구절은 징역 쪽만(「… 또는 …원 이하의 벌금」 꼬리를 떼어 정답 보기가 늘 가장 긴 보기가 되지 않게)
    phrase = str((g.get("phrase") or {}).get("phrase") or "").split(" 또는")[0].strip()
    law = f"법정형({phrase})의 " if phrase else "법정형의 "
    if ok:
        right = f"할 수 있다 — {law}장기가 3년 이상이므로"
        wrong = ["할 수 없다 — 법정형의 장기가 3년 미만이므로", *_pick2(_ARREST_NO, u.id)]
    else:
        right = f"할 수 없다 — {law}장기가 3년 미만이므로"
        wrong = ["할 수 있다 — 법정형의 장기가 3년 이상이므로", *_pick2(_ARREST_YES, u.id)]
    return [right, *wrong], 1


def _quote_list(xs: list[str]) -> str:
    return " / ".join(f"「{x}」" for x in xs)


def _plan(u: CaseUnit) -> str:
    """문항 칸의 꼴 계획 — 순서·꼴 id·이름·답 꼴(객관식·단답을 칸 글로)·기록 근거 필요 여부·코드가 정한 정답(〔cg-check-5〕 긴급체포 보기 넷·죄명 정답 보기 글은 도구가 씀)."""
    out = []
    for i, f in enumerate(u.forms, 1):
        meta = FM.FORMS[f]
        kind = str(meta["answer_kind"])
        line = (
            f"Q{i}. 꼴 {f}({meta['label']}) · 답 꼴 {kind}: {_KIND_HOW[kind]}"
            + (" · 근거에 기록 문장(R…) 필수" if meta["record_needed"] else "")
            + (" · 기록 한 줄 찾기" if meta["lookup"] else "")
        )
        g = u.gold.get(f)
        ar = arrest_options(u) if f == "arrest" else None
        ans = V.apply_answer(u) if f == "apply_offense" else None
        if ar is not None:
            opts, k = ar
            line += (
                f" · 정답 보기는 「{' / '.join(g['any'])}」 가운데 하나를 담고 다른 보기는 담지 않음"
                f" · 보기 넷은 이 글 그대로(바꾸지 말고, 순서는 아무렇게나): {_quote_list(opts)} — 정답은 「{opts[k - 1]}」"
                " · 질문은 「피의자가 도망하거나 증거를 없앨 염려가 있고 체포영장을 받을 시간적 여유가 없는 경우」를 전제로 적고, 사법경찰관이 영장 없이 긴급체포할 수 있는지 묻습니다"
                " · basis 에 현행 조문(L…) 번호"
            )
        elif ans is not None and g:
            avoid = sorted(
                {*g["any"], *(CC.offense_core(o) for o in u.sk.offenses if u.sk is not None)} - {""}
            )
            line += (
                f" · 정답 보기 글: 「{ans}」(이 글 그대로) · 질문은 그 죄에 해당하는 행위를 들어 묻습니다"
                f" · 다른 보기 셋은 {_quote_list(avoid)} 글자를 담지 않는 다른 죄명(이 사건의 다른 죄명도 보기로 두지 않음 — 정답이 둘이 됨)"
            )
        elif g:
            if g["kind"] == "tokens":
                line += f" · 정답 보기는 「{' / '.join(g['any'])}」 가운데 하나를 담고 다른 보기는 담지 않음"
            elif g["kind"] == "articles":
                line += f" · 정답 조문(이것만): {', '.join(k.replace('|', ' ') for k in g['keys'])}"
            elif g["kind"] == "date":
                line += f" · 정답 값: {g['value']} · 답 글: 「{V.korean_date(str(g['value']))}」"
                if f == "repeat_date":
                    line += " · 질문은 앞선 형의 집행을 마친 날부터 3년이 되는 날(누범 기간이 끝나는 날)을 묻습니다 — 집행 종료일 자체를 묻지 않음"
            elif g["kind"] == "amount":
                line += f" · 정답 값: {g['value']} · 답 글: 「{int(g['value']):,}원」"
        if f == "victim_identify":
            line += " · 보기 넷은 기록에 나오는 인물·기관 이름을 글자 그대로(직함·설명·괄호를 붙이지 않음)"
        if f in _PARAPHRASE_FORMS and kind == "choice":
            line += " · 정답 보기는 기록 문장을 그대로 옮기지 말고 짧게 바꿔 씀(기록 글이 그대로 이어지면 탈락)"
        if f == "evidence_eval":
            line += " · 「가장 적절한 것」을 묻고 「적절하지 않은 것」은 묻지 않음"
        if kind == "choice" and ar is None:
            line += " · 오답 가운데 하나 이상을 정답 보기보다 길게 씀"
        out.append(line)
    return "\n".join(out)


def source_block(u: CaseUnit, hide: set[str] | frozenset[str] = frozenset()) -> str:
    """번호 붙인 원천 — `hide` 번호의 문장은 싣지 않음(문항 칸에서 원천 사실을 다시 적은 판결 문장 — `cgview.leaky_judgment_labels`). 남은 번호는 그대로(번호 → 좌표 대조 불변)."""
    sents = [s for s in u.sents if s.label not in hide]
    return numbered(sents, law_heads(u.sents))


def questions_view(u: CaseUnit, render_text: str | None, text: str | None) -> str:
    """판정 칸에 보이는 문항 — 보기·정답·근거(번호를 도구가 자른 글로)·풀이."""
    r = V.parse_render(render_text)
    raw, err = V.parse_questions(text)
    if err:
        return f"(문항 글을 읽지 못함 — {err})"
    idx = V.sents_index(u, r.documents)
    lines: list[str] = []
    for i, q in enumerate(raw, 1):
        cq, bad = V.to_question(i, q, idx)
        lines.append(
            f"Q{i} [{cq.form}]" + (" (기록 필요)" if cq.record_needed else "") + f" {cq.question}"
        )
        for k, o in enumerate(cq.options, 1):
            lines.append(f"  {'①②③④'[k - 1] if k <= 4 else k} {o}")
        lines.append(f"  정답: {cq.answer}")
        for e in cq.evidence:
            lines.append(f"  근거({e.source}): 「{e.quote}」")
        if bad:
            lines.append(f"  (풀지 못한 근거 번호: {', '.join(bad)})")
        lines.append(f"  풀이: {cq.rationale}")
    return "\n".join(lines)


def tool_changes_text(u: CaseUnit) -> str:
    """도구가 정한 바꿈(가상 이름·지명·날짜 이동 — 계약 §5.3 「도구가 목록에 넣는다」). 판정 칸이 범죄사실과 기록의 이름·지명·날짜 차이를 모델 몫 바꿈으로 오인하지 않게."""
    sk = u.sk
    assert sk is not None
    lines = [
        "도구가 정한 바꿈(모델 몫 아님): 이름 — " + ", ".join(f"{r} → {n}" for r, n in sk.cast)
    ]
    if sk.region[0]:
        lines.append(
            f"도구가 정한 바꿈: 장소 → {' '.join(x for x in sk.region if x)}(도로명·번지·상호 없이)"
        )
    if sk.year_shift:
        lines.append(f"도구가 정한 바꿈: 모든 날짜 {sk.year_shift:+d}년(간격 그대로)")
    return "\n".join(lines)


def changes_view(render_text: str | None, u: CaseUnit | None = None) -> str:
    r = V.parse_render(render_text)
    if r.error:
        return "(읽지 못함)"
    fc = json.dumps(list(r.facts_changed or []), ensure_ascii=False)
    ad = json.dumps(list(r.additions or []), ensure_ascii=False)
    head = tool_changes_text(u) + "\n" if u is not None and u.sk is not None else ""
    return f"{head}모델이 바꾼 사실: {fc}\n더한 서술: {ad}"


def context_slots(ctx: Any, cell: str, text: str | None) -> dict[str, Any]:
    """`cg.context` — 칸별 프롬프트 자리."""
    u: CaseUnit = ctx.unit
    steps = (ctx.state.steps or {}) if ctx.state is not None else {}
    if cell == "gen.render":
        return {
            "case_brief": _brief(u),
            "cast": _cast(u),
            "record_needs": _needs(u),
            "facts": V.shown_facts(u, ctx.shared.tables.regions),
        }
    if cell == "gen.questions":
        r = V.parse_render(steps.get("render"))
        return {
            "plan": _plan(u),
            "source_numbered": source_block(u, V.leaky_judgment_labels(u, ctx.shared)),
            "record_numbered": V.numbered_record(r.documents)
            if not r.error
            else "(기록을 읽지 못함)",
            "n_questions": str(len(u.forms)),
            "record_min": str(
                FM.needed_of(
                    len(u.forms),
                    ctx.params.record_evidence_min.min,
                    ctx.params.record_evidence_min.of,
                )
            ),
        }
    if cell in ("judge", "probe"):
        r = V.parse_render(steps.get("render"))
        return {
            "facts": u.facts or "(범죄사실 절 없음)",
            "source_numbered": source_block(u),
            "record_numbered": V.numbered_record(r.documents)
            if not r.error
            else "(기록을 읽지 못함)",
            "questions_view": questions_view(u, steps.get("render"), text),
            "changes_view": changes_view(steps.get("render"), u),
        }
    return {}


# ───────────────────────────── 피드백 ─────────────────────────────

#: 검사 id → (쉬운 이름, 고치는 법)
FIX = {
    "c1.form_parse": ("구조 출력이 깨졌습니다", "정해진 구조 출력 칸에만 답하십시오"),
    "c1.refusal": ("답을 거절했습니다", "주어진 판결만 근거로 쓰십시오"),
    "c1.empty_form": ("글이 비었습니다", "서류·문항을 채워 쓰십시오"),
    "c1.think_leak": ("생각 과정이 글에 섞였습니다", "생각은 쓰지 말고 결과만 쓰십시오"),
    "c1.truncated": ("글이 잘렸습니다", "서류를 더 짧게 쓰십시오"),
    "cg.k0_shape": (
        "서류 꼴이 틀렸습니다",
        "서류 3~5개, 서류마다 이름과 본문, 「적용법조」·「죄명:」 칸 없이, 「미기재」만 있는 빈 서식 없이 쓰십시오",
    ),
    "cg.k1_names": (
        "정해 준 이름 밖 이름이 있습니다",
        "사람 이름은 <등장인물> 의 이름만 쓰십시오(판사·검사·변호인·실존 인물 이름 금지)",
    ),
    "cg.k2_source_ids": (
        "원천 지명·상호·사건번호가 기록에 있습니다",
        "정해 준 장소만, 도로명·번지·실제 상호 없이 쓰십시오",
    ),
    "cg.k2_copy": (
        "판결 문장을 길게 옮겼습니다",
        "범죄사실 문장을 그대로 베끼지 말고 서류 말투로 새로 쓰십시오",
    ),
    "cg.k3_consistency": (
        "죄명과 기록이 맞지 않습니다",
        "<사건 요약> 의 피해금액·고소장·긴급체포 지시를 지키십시오",
    ),
    "cg.k8_changes": (
        "바꾼 사실 목록이 없거나 결론에 닿습니다",
        "판결과 다르게 쓴 사실(도구가 정한 이름·장소·날짜 이동은 빼고)은 facts_changed 에 모두 적고, 결론(죄명·죄수·소추조건·체포 요건)을 바꾸는 사실은 바꾸지 마십시오",
    ),
    "cg.no_meta_phrase": (
        "꾸밈 표지가 있습니다",
        "「가상의」·「예시」·「(가명)」 같은 말을 빼십시오",
    ),
    "cg.k5_basis": (
        "근거 번호가 틀렸습니다",
        "basis 에는 실제 문장 번호(J…·L…·R…)만 쓰고, 정답 근거를 하나 이상 고르십시오. 사건의 사실은 기록 문장(R…)으로만 가리키십시오(판결 범죄사실은 번호가 없고 근거로 쓸 수 없음). 사건의 날짜·지명·기관 이름을 다시 적은 판결 문장(J)은 근거로 고르지 마십시오",
    ),
    "cg.k5_old_law": (
        "구법·개정 뒤 조문을 근거로 썼습니다",
        "현행 조문 문장(L…)만 법정형·소추조건의 근거로 쓰십시오",
    ),
    "cg.k5_held_article": (
        "쓰면 안 되는 조문을 근거로 썼습니다",
        "주어진 원천의 조문만 근거로 쓰십시오",
    ),
    "cg.k6_leak": (
        "정답이 기록·질문에 그대로 있습니다",
        "정답(죄명·조문 번호·답 글)이 기록이나 질문에 드러나지 않게 쓰십시오",
    ),
    "cg.options": (
        "보기가 규칙에 어긋납니다",
        "보기 4개를 서로 다르게, 포함 관계 없이, 「모두 옳다」·부정 발문 없이 쓰고 정답은 보기 번호(1~4)로",
    ),
    "cg.record_needed": (
        "기록 근거 문항이 모자랍니다",
        "기록이 있어야 풀리는 꼴은 basis 에 기록 문장(R…)을 넣으십시오",
    ),
    "cg.forms_distinct": ("꼴이 계획과 다릅니다", "<꼴 계획> 의 꼴을 그 순서대로 하나씩 쓰십시오"),
    "cg.k9_law_time": (
        "법정형·소추조건 근거가 현행 조문이 아닙니다",
        "현행 조문 문장(L…)을 근거에 넣으십시오",
    ),
    "cg.answer_from_skeleton": (
        "정답이 코드가 정한 값과 다릅니다",
        "<꼴 계획> 의 정답대로 쓰십시오",
    ),
    "cg.a_no_new_values": (
        "풀이에 근거에 없는 값이 있습니다",
        "풀이의 날짜·금액·조문은 근거·기록에 있는 것만 쓰십시오",
    ),
    "cg.a_no_new_names": (
        "풀이에 근거에 없는 이름이 있습니다",
        "풀이의 법령·사람 이름은 근거·기록에 있는 것만 쓰십시오",
    ),
    "cg.eval_match": ("평가 문항과 같은 질문입니다", "다른 관점에서 질문을 새로 쓰십시오"),
    "cg.eval_near": ("평가 문항과 아주 비슷한 질문입니다", "다른 관점에서 질문을 새로 쓰십시오"),
}


def _cut(s: Any, n: int = 80) -> str:
    t = " ".join(str(s).split())
    return t if len(t) <= n else t[: n - 1] + "…"


#: 같은 검사 안 지적 갈래(detail 머리) → 고치는 법(FIX 보다 앞섬 — 〔cg-check-3〕 시범 실생성에서 일반 안내가 같은 결함을 되풀이시킴:
#: 「판결과 다르게 쓴 사실은 모두 적으라」 → 이름·날짜 이동을 다시 relation·time_of_day 로 적음)
FIX_DETAIL = {
    ("cg.k8_changes", "fact_change_sensitive"): (
        "이름·장소·날짜 이동은 도구가 정한 것이라 facts_changed 에 적지 마십시오. 그 밖에 결론 민감 칸(금액·관계·신분·시각·상해·흉기·횟수)의 사실은 판결대로 두고 바꾸지 마십시오"
    ),
    ("cg.k8_changes", "undeclared_change"): (
        "<범죄사실> 에 적힌(옮긴) 날짜·금액만 쓰십시오 — 옮기기 전 원래 연도를 쓰지 말고, 범죄사실에 없는 합계 금액을 새로 만들지 마십시오. 신고·조사 경위에 더한 날짜는 additions 에도 적으십시오"
    ),
    ("cg.k2_source_ids", "원천 지명·상호·사건번호"): (
        "<범죄사실> 의 지명(시·군·구·동)·은행·회사·법원·경찰서 이름을 쓰지 말고, 정해 준 시·군·구와 「○○은행」·「관할 법원」·「관할 경찰서」처럼 이름 없는 말로 쓰십시오"
    ),
    # 〔cg-check-4〕 피해자 특정 꼴은 보기 넷이 모두 기록 속 인물·기관일 때만 정답이 기록에 있어도 됨(D2-0617)
    ("cg.k6_leak", "피해자 특정 꼴"): (
        "보기 넷을 모두 기록에 나오는 인물·기관 이름 그대로(직함·설명 덧붙임 없이) 쓰십시오 — 정답만 기록에 있으면 정답이 드러납니다"
    ),
    # 〔cg-check-5〕 문항 단계 집중 고침 — 갈래별 안내(일반 안내만으로는 같은 결함을 되풀이: 부정 발문 2/2·객관식 꼴을 단답으로 2 시도)
    ("cg.k6_leak", "서류 단계 — 법 적용 정답"): (
        "기록 어디에도(서류 이름·진단서·수사보고 의견 포함) 지적의 「」 글자를 쓰지 말고, 그 사실을 행위·결과로 적으십시오(예: 다친 부위와 치료 기간·「진단서」)"
    ),
    ("cg.k6_leak", "정답 글이 기록에 그대로"): (
        "정답 보기를 기록 문장 그대로 옮기지 말고 짧게 바꿔 쓰십시오(오답 보기와 같은 말투로)"
    ),
    ("cg.options", "부정 발문"): (
        "질문을 「옳은 것」·「가장 적절한 것」을 묻는 꼴로 바꾸십시오 — 「옳지 않은 것」·「적절하지 않은 것」·「틀린 것」·「아닌 것」은 쓰지 않습니다"
    ),
    ("cg.options", "보기 \\d+개"): (
        "<꼴 계획> 에서 「객관식」인 꼴은 보기 4개를 options 에 쓰고 answer 에 정답 보기 번호(1~4)만 쓰십시오(단답으로 쓰지 않음)"
    ),
    ("cg.options", "정답 번호"): (
        "<꼴 계획> 에서 「객관식」인 꼴은 보기 4개를 options 에 쓰고 answer 에 정답 보기 번호(1~4)만 쓰십시오(단답으로 쓰지 않음)"
    ),
    ("cg.options", "보기 \\d+ 이 보기 \\d+ 에 포함됨"): (
        "한 보기의 글이 다른 보기 안에 낱말째 들어 있지 않게 쓰십시오(예: 「할 수 있다」와 「검사의 승인 없이 할 수 있다」를 함께 두지 않음)"
    ),
    ("cg.answer_from_skeleton", ""): (
        "<꼴 계획> 에 적힌 정답(보기 글·정답 값)을 그대로 쓰고, 다른 보기에는 정답 표지 글을 넣지 마십시오"
    ),
    ("cg.k2_copy", ""): (
        "범죄사실 문장을 30자 넘게 그대로 이어 쓰지 말고 서류 말투로 바꿔 쓰십시오. 여러 번의 날짜·금액은 표(순번 | 일시 | 금액)로 쓰고, 「공소외 N」 처럼 나열된 사람이 많으면 수(「피해자 ○명」)로 줄여 씁니다"
    ),
}

_QPREFIX = re.compile(r"^Q\d+:\s*")


def _fix_how(cid: str, detail: str) -> tuple[str, str]:
    """지적 → (쉬운 이름, 고치는 법). 갈래(FIX_DETAIL 머리 — 정규식, 문항 번호 「Q3: 」를 떼고 대 봄)가 맞으면 그 안내, 아니면 검사 공통 안내.
    〔cg-check-5〕 문항 검사의 지적은 「Q3: …」 꼴이라 cg-check-4 의 피해자 특정 꼴 갈래가 맞지 않던 것을 고침."""
    name, how = FIX.get(cid, (cid, "지시에 맞게 고치십시오"))
    d = _QPREFIX.sub("", detail)
    for (c, head), h in FIX_DETAIL.items():
        if c == cid and re.match(head, d):
            how = h
            break
    piece = _COPIED.search(d) if cid == "cg.k2_copy" else None
    if piece:
        # 옮긴 구절을 그대로 보임(지적 글은 60자에서 잘려 보이므로 — 같은 64자 옮김을 재시도에서 되풀이한 사례)
        how = f"옮긴 구절 「{piece.group(1)}」 을 바꿔 쓰십시오 — " + how
    return name, how


_COPIED = re.compile(r"옮긴 구절 「(.*)」$")


def c1_feedback(ctx: Any, report: Any, g: Any) -> str:
    """`cg.c1_feedback` — C1 탈락 → 쉬운 한국어 고칠 점(이유·고치는 법 — 지적 갈래별, FIX_DETAIL)."""
    lines = ["[재시도 피드백]", "다음을 고쳐 다시 쓰십시오:"]
    seen: set[str] = set()
    for f in report.failed:
        cid = f["check"]
        key = f"{cid}:{_cut(f.get('detail', ''), 60)}"
        if key in seen:
            continue
        seen.add(key)
        name, how = _fix_how(cid, str(f.get("detail", "")))
        lines.append(f"- {name}({_cut(f.get('detail', ''), 60)}) → {how}")
    return "\n".join(lines)


def c2_feedback(ctx: Any, jo: Any, text: str) -> str | None:
    """`cg.c2_feedback` — 판정 탈락 → 문항 고칠 점. 서류 쪽 이유가 하나라도 있으면 None(문항을 고쳐도 안 풀림 — 고쳐 쓰지 않음, 계약 §6)."""
    r = jo.result
    if set(r.reasons or []) & RECORD_SIDE_REASONS:
        return None
    bad = [it.get("item") for it in (r.checklist or []) if it.get("ok") is False]
    lines = [
        "[재시도 피드백]",
        "검수자가 다음 이유로 탈락시켰습니다 — 문항만 고쳐 다시 쓰십시오(기록은 그대로):",
    ]
    if bad:
        lines.append("- 어긋난 점검 항목: " + ", ".join(str(b) for b in bad))
    if r.reasons:
        lines.append("- 이유: " + ", ".join(str(x) for x in r.reasons))
    for q in (r.quotes or [])[:3]:
        lines.append(f"- 원천 근거: 「{_cut(q.get('quote', ''), 80)}」")
    return "\n".join(lines)


# ───────────────────────────── LLM 도구(판정 칸) ─────────────────────────────


def _spec(name: str, fn: Callable[[Mapping[str, Any]], Any]) -> ToolSpec:
    d = PK.pack().tool_def(name)
    return ToolSpec(d["name"], d["description"], d["parameters"], fn)


def judge_tools(env: Any, u: CaseUnit, c1: Any) -> list[ToolSpec]:
    text = u.text

    def read_source(a: Mapping[str, Any]) -> Any:
        s, e = a.get("start"), a.get("end")
        s = s if isinstance(s, int) and s >= 0 else 0
        e = e if isinstance(e, int) and e > s else len(text)
        return {"text": text[s:e], "start": s, "end": min(e, len(text)), "length": len(text)}

    def get_c1(a: Mapping[str, Any]) -> Any:
        if c1 is None:
            return {"status": "not_available"}
        return {"checks": c1.checks, "failed": c1.failed}

    def vq(a: Mapping[str, Any]) -> Any:
        quote = str(a.get("quote") or "")
        r = verify_quote(quote, text)
        if r["found"]:
            return r
        real = snap_quote(quote, text)
        if real is not None:
            return {
                **r,
                "close_match": {
                    "quote_to_use": real,
                    "note": "공백·따옴표·부호만 달라 정확히 일치하지 않습니다 — quote_to_use 를 그대로 복사해 인용하십시오",
                },
            }
        return {
            **r,
            "hint": "원천에 없는 글입니다 — 판결 절·현행 조문 문장을 글자 그대로 복사해 다시 인용하십시오(기록 문장은 인용 재대조 원천이 아님)",
        }

    return [
        _spec("read_source", read_source),
        _spec("verify_quote", vq),
        _spec("get_c1_results", get_c1),
    ]


def gen_tools(env: Any, u: CaseUnit) -> list[ToolSpec]:
    """생성 칸 도구 — 없음(생성 두 단계는 단일 호출, 계약 §6)."""
    return []


def _judge_tool(name: str) -> Any:
    def build(ctx: Any) -> ToolSpec:
        return next(t for t in judge_tools(ctx.shared, ctx.unit, ctx.state.c1) if t.name == name)

    build.__name__ = f"tool_{name}"
    return build


tool_read_source = _judge_tool("read_source")
tool_verify_quote = _judge_tool("verify_quote")
tool_get_c1_results = _judge_tool("get_c1_results")
