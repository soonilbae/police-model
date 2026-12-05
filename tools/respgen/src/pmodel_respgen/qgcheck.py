# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, C901, PLR0912, PLR0915 — 모듈 한 글자 별칭(K·G·P·FC·R), 검사 이름마다 갈래가 많은 한 함수(검사 목록을 한눈에)
"""코드 검사 `qg-check-1`(respgen.md §35.10) — 후보 전수. 실패 = 후보 탈락(사유 = 처음 걸린 탈락 권한 검사) · 「보고만」 검사는 적중만 셈.

거름 권한(§35.10 표): 구조 검사·운영된 사본 규칙은 처음부터 탈락. 「새 의미 검사」(qg.scope_kept·qg.distractor_rules·qg.option_len_cv·
qg.scenario_decides·qg.seed_copy)는 설정 `qa.gen.checks_report_only` 에 이름이 있는 동안 **보고만**(적중을 세고 후보를 버리지 않음) —
정밀도 ≥ 0.5 + 장부 사전등록 뒤 그 목록에서 빠지면 탈락에 씀. 그 밖의 이름을 목록에 넣으면 시작 전 검사 params.profile 이 거부(qgforms.REPORT_ONLY_ALLOWED).
용도별: qg.option_len_cv 는 CPT 에서 기록만(탈락 없음) · qg.distractor_rules 는 CPT 에서 「정답 일부」·「~이내」 두 규칙만.
"""

from __future__ import annotations

import re
import statistics
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import consts as KC
from . import qgforms as G
from . import qgkey as QK
from . import qgplan as P
from . import rewrite as R
from ._qagen import qakit as K
from ._qagen._vendor.pmodel_gen import factcheck as FC

#: 검사 id(§35.10 표 순서 — 후보 기록 checks 의 칸 전부)
QG_CHECK_IDS = (
    "qg.form_parse",
    "qg.think_leak",
    "qg.truncated",
    "qg.empty",
    "qg.span_in_chunk",
    "qg.answer_not_in_question",
    "qg.self_contained",
    "qg.key_named",
    "qg.scope_kept",
    "qg.modality_kept",
    "qg.no_new_entities",
    "qg.options_distinct",
    "qg.option_len_cv",
    "qg.distractor_rules",
    "qg.order_dependent",
    "qg.no_context_attribution",
    "qg.no_metadata_question",
    "qg.lang",
    "qg.held_out",
    "qg.seed_copy",
    "qg.scenario_decides",
)
#: 검사 id → 탈락 사유(§35.9 ④ 「사유 order_dependent」 · §35.14 닫힌 목록의 seed_copy — 나머지는 검사 id 그대로)
REASON_OF = {c: c for c in QG_CHECK_IDS} | {
    "qg.order_dependent": "order_dependent",
    "qg.seed_copy": "seed_copy",
}
#: 다시 생성 1회를 부르는 실패(§35.10 머리 「재시도 1회는 생성 실패·형식 실패만」)
RETRY_ON = ("qg.form_parse", "qg.think_leak", "qg.truncated", "qg.empty")
#: 판 2 더함(§35.27 ① · §35.29 ⑤ 〔CR1〕 — 판 1 QG_CHECK_IDS 는 불변: 판 1 후보 checks 칸 집합·사후 검사 대조 그대로). 판 2 run 의 checks 칸 = QG_CHECK_IDS + 이것
QG_CHECK_IDS_V2_ADD = ("qg.source_attributed",)
REASON_OF["qg.source_attributed"] = "qg.source_attributed"


#: 판 3 더함(§35.32 ④ — 판 1·판 2 튜플 불변). 판 3 run 의 checks 칸 = QG_CHECK_IDS + V2_ADD + 이것
QG_CHECK_IDS_V3_ADD = ("qg.source_specific",)
REASON_OF["qg.source_specific"] = "qg.source_specific"


def check_ids(v2: bool, v3: bool = False) -> tuple[str, ...]:
    if v3:
        return QG_CHECK_IDS + QG_CHECK_IDS_V2_ADD + QG_CHECK_IDS_V3_ADD
    return QG_CHECK_IDS + QG_CHECK_IDS_V2_ADD if v2 else QG_CHECK_IDS


#: 후보 탈락 사유 닫힌 목록(types.toml [types.qgen_candidates.enums] qg_drop_reason 의 사본 — 순서까지 같게) —
#: 검사 사유 · 계획 사실 사유(qgplan.PLAN_REASONS) · 생성 전 사유(prompt_too_long) · 검증(qverify)·응답(qanswer) 사유(§35.14 — 다음 회차가 씀)
QG_DROP_REASONS_V1 = (
    *(REASON_OF[c] for c in QG_CHECK_IDS),
    *P.PLAN_REASONS,
    "prompt_too_long",
    "blocklist",
    "unscannable",
    "dedup",
    "blind_mismatch",
    "uniqueness_failed",
    "scope_narrow",
    "modality_changed",
    "not_general",
    "claim_contradicted",
    "claim_unsupported",
    "answer_failed",
)
#: 판 2 탈락 사유 더함(§35.29 ⑤ — 계획 지정 구절 다섯 · 출처 표지). 닫힌 목록 qg_drop_reason(types.toml) = V1 + 이것의 합집합(판 1 기록도 판 2 기록도 통과)
QG_DROP_REASONS_V2_ADD = (*P.PLAN_REASONS_V2_ADD, "qg.source_attributed")
#: 판 3 탈락 사유 더함(§35.32 ④ — 출처 특정). 닫힌 목록 qg_drop_reason = V1 + V2_ADD + V3_ADD 의 합집합(이은 순서 그대로)
QG_DROP_REASONS_V3_ADD = ("qg.source_specific",)
QG_DROP_REASONS_V2 = (*QG_DROP_REASONS_V1, *QG_DROP_REASONS_V2_ADD)
QG_DROP_REASONS_ALL = (*QG_DROP_REASONS_V2, *QG_DROP_REASONS_V3_ADD)


def drop_reasons(v2: bool, v3: bool = False) -> tuple[str, ...]:
    """사후 검사 허용 집합 — 판 1 run 은 V1(그대로), 판 2 run 은 V1 + 판 2 더함, 판 3 run 은 + 판 3 더함."""
    if v3:
        return QG_DROP_REASONS_ALL
    return QG_DROP_REASONS_V2 if v2 else QG_DROP_REASONS_V1


_THINK_MARKS = (
    "<think>",
    "</think>",
    "<|channel>",
    "<channel|>",
    "<|think|>",
    "<|turn>",
    "<turn|>",
)
_ORDER_DEP = re.compile(
    r"[①-⑳]|모두\s?(?:옳|맞|틀|정답|해당)|(?:위|아래|앞|다른)\s?보기|보기\s?[A-D가-라](?![가-힣])|(?<![A-Za-z])[A-D]\s?(?:와|과|및|,)\s?[A-D](?![A-Za-z])"
)
_ASSERT_ONLY_CORRECT = ("종합", "신중", "확인")
_ASSERT_ONLY_WRONG = ("만으로", "관계없이", "반드시")


@dataclass
class Gen:
    """한 후보의 생성 결과(호출 장부 한 줄에서) — 모델이 쓴 칸과 엔진 셈."""

    raw: str
    think: list[str] | None
    truncated: bool
    visible_tokens: int | None
    parsed: dict[str, Any] | None
    fields: dict[str, Any] = field(default_factory=dict)


def parse_fields(shape: str, raw: str) -> dict[str, Any] | None:
    """보이는 답 글 → 꼴 모양의 칸(SHAPE_KEYS 의 칸이 모두 있고 꼴이 맞을 때만 — 아니면 None = qg.form_parse 실패)."""
    v = P.parse_json(raw)
    if not isinstance(v, Mapping):
        return None
    keys = G.SHAPE_KEYS[shape]
    out: dict[str, Any] = {}
    for k in keys:
        x = v.get(k)
        if k == "wrong":
            if not (isinstance(x, list) and all(isinstance(w, str) for w in x)):
                return None
            out[k] = [unicodedata.normalize("NFC", w.strip()) for w in x]
        else:
            if not isinstance(x, str):
                return None
            out[k] = unicodedata.normalize("NFC", x.strip())
    return out


def _norm(s: str) -> str:
    return P.fold(s)


def _cv(xs: Sequence[int]) -> float | None:
    if len(xs) < 2:
        return None
    m = statistics.fmean(xs)
    return statistics.pstdev(xs) / m if m else None


def option_len_cv(options: Sequence[str]) -> float | None:
    return _cv([len(_norm(o)) for o in options])


def distractor_problems(correct: str, wrong: Sequence[str], *, cpt: bool) -> list[str]:
    """§35.9 ③ 금지 꼴 다섯(문자열 규칙으로 잡히는 것만) — CPT 는 「정답 일부」·「~이내」만."""
    out: list[str] = []
    c = K.norm1(correct)
    for w in wrong:
        wn = K.norm1(w)
        if wn and wn != c and wn in c:
            out.append("answer_part")  # 정답 일부만
        if not cpt and c and wn != c and c in wn:
            out.append("adds_to_answer")  # 조건·단계 덧붙이기
        if QK.time_inclusive(correct, w):
            out.append("time_inclusive")  # 정답 시점을 포함하는 「~이내」
    if not cpt:
        if any(x in correct for x in _ASSERT_ONLY_CORRECT) and not any(
            x in w for w in wrong for x in _ASSERT_ONLY_CORRECT
        ):
            out.append("assert_word_correct")
        if any(x in w for w in wrong for x in _ASSERT_ONLY_WRONG) and not any(
            x in correct for x in _ASSERT_ONLY_WRONG
        ):
            out.append("assert_word_wrong")
        toks = [set(t for t in _norm(w).split() if len(t) >= 2) for w in wrong]
        if len(toks) == 3:
            common = toks[0] & toks[1] & toks[2]
            if common - set(_norm(correct).split()):
                out.append("wrong_common_word")
    return sorted(set(out))


@dataclass
class View:
    """검사가 보는 후보 글 — 모양별 칸을 한곳에(question = 사용자에게 보일 물음 줄)."""

    question: str = ""
    scene: str = ""
    statement: str = ""  # 진술 꼴(모델이 쓴 참 진술 — 바꾸기 전)
    correct: str = ""
    wrong: list[str] = field(default_factory=list)
    statement_false: str = ""
    options: list[str] = field(default_factory=list)  # 4지 보기 넷(정답 + 오답 셋, 섞기 전)
    code_options: bool = False  # 보기를 코드가 만듦(mcq4_v — 원문 값) — 모델이 쓴 글이 아님

    def asserted(self) -> list[str]:
        """원문의 사실을 주장하는 글(양태·범위 대조 대상) — 질문·사안·참 진술·정답 보기."""
        return [x for x in (self.question, self.scene, self.statement, self.correct) if x]

    def written(self) -> list[str]:
        """모델이 쓴 글 전부(지시어·새 실체·언어 대조 대상) — 코드가 만든 보기(mcq4_v 의 문서 풀 값)는 빼고."""
        opts = () if self.code_options else (self.correct, *self.wrong)
        return [
            x for x in (self.question, self.scene, self.statement, *opts, self.statement_false) if x
        ]


def view_of(slot: QK.Slot, fields: Mapping[str, Any]) -> View:
    shape = slot.spec["shape"]
    v = View()
    if shape == "question":
        v.question = str(fields.get("question") or "")
    elif shape == "statement":
        v.statement = str(fields.get("statement") or "")
    elif shape in ("mcq_prop", "mcq_scene"):
        v.question = str(fields.get("question") or "")
        v.scene = str(fields.get("scene") or "")
        v.correct = str(fields.get("correct") or "")
        v.wrong = list(fields.get("wrong") or [])
    elif shape == "ox_scene":
        v.scene = str(fields.get("scene") or "")
        v.statement = str(fields.get("statement_true") or "")
        v.statement_false = str(fields.get("statement_false") or "")
    if slot.form == "mcq4_v":
        v.correct = slot.answer_text()
        v.wrong = list(slot.distractors)
        v.code_options = True
    if v.correct and len(v.wrong) == 3:
        v.options = [v.correct, *v.wrong]
    return v


def run_checks(
    slot: QK.Slot,
    gen: Gen,
    *,
    max_new: int,
    held: bool,
    src_extra: str = "",
    v2: bool = False,
    notes: dict[str, bool] | None = None,
    v3: bool = False,
    source: Any = None,
) -> dict[str, str]:
    """후보 하나의 검사 결과 {검사 id: pass|fail|skip}(판 1 = QG_CHECK_IDS 전부 · 판 2 = + QG_CHECK_IDS_V2_ADD). gen.fields 는 parse_fields 의 결과.
    v2(qg-check-2 §35.27 ①②): 자기 문서 정식 명칭 조각·조문 인정(qg.no_new_entities) · 이름 구간을 가린 답 노출(qg.answer_not_in_question) ·
    출처 표지 qg.source_attributed. notes(판 2 깔때기 셈 재료 — 부르는 쪽이 줌): name_fragment · article(판 1 규칙이면 실패였을 새 개체를 판 2 가 인정) ·
    answer_masked(이름 구간을 가려 답 노출을 통과).
    v3(qg-check-3 §35.32 ④): 판 2 전부 + qg.source_specific — source = 부르는 쪽이 준 dict(material = qgsource.Material) 에 검사 결과
    result·path·skip 을 채움(형식 실패로 검사를 못 하면 result None)."""
    res = dict.fromkeys(check_ids(v2, v3), "skip")
    ch, form, spec = slot.chunk, slot.form, slot.spec
    text = ch.text
    res["qg.held_out"] = "fail" if held else "pass"
    res["qg.form_parse"] = "pass" if gen.parsed is not None else "fail"
    vis = gen.raw
    res["qg.think_leak"] = (
        "fail" if (any(m in vis for m in _THINK_MARKS) or len(gen.think or []) > 1) else "pass"
    )
    res["qg.truncated"] = (
        "fail"
        if gen.truncated or (gen.visible_tokens is not None and gen.visible_tokens > max_new)
        else "pass"
    )
    if gen.parsed is None:
        return res
    f = gen.parsed
    empty = any(not f[k] for k in G.SHAPE_KEYS[spec["shape"]] if k != "wrong")
    if "wrong" in f and (len(f["wrong"]) != 3 or any(not w for w in f["wrong"])):
        empty = True
    res["qg.empty"] = "fail" if empty else "pass"
    v = view_of(slot, f)
    sent = slot.sentence_text()
    # 좌표 — 코드 정답(·앵커)·근거 문장이 청크 글 그대로 · 진술 꼴은 앵커가 진술에 글자 그대로 한 번
    ok = text[slot.sentence[0] : slot.sentence[1]] == sent and bool(sent)
    if slot.answer is not None:
        a0, a1 = slot.answer
        ok = ok and 0 <= a0 < a1 <= len(text) and slot.sentence[0] <= a0 and a1 <= slot.sentence[1]
    if spec["shape"] == "statement":
        ok = ok and bool(v.statement) and v.statement.count(slot.answer_text()) == 1
    res["qg.span_in_chunk"] = "pass" if ok else "fail"
    # 정답이 물음에 없음
    if spec["shape"] == "statement" or form == "ox_a":
        res["qg.answer_not_in_question"] = "skip"
    else:
        gold = v.correct if spec["key"] == "model" else slot.answer_text()
        shown = " ".join(x for x in (v.question, v.scene) if x)
        hit = bool(gold) and K.answer_in_question(gold, shown)
        if v2 and hit and not K.answer_in_question(gold, mask_names(shown, own_names(ch))):
            hit = False  # 정답이 자기 문서 정식 명칭 안에만 나옴(§35.27 ②) — 통과, 자리 고르기에서는 답 노출로 셈
            if notes is not None:
                notes["answer_masked"] = True
        res["qg.answer_not_in_question"] = "fail" if hit else "pass"
    titles = ch.titles()
    written = v.written()
    bad = [x for x in written if K.unresolved_deixis(x) or K.article_without_law(x, titles)]
    res["qg.self_contained"] = "fail" if bad else "pass"
    # 지식 이름(qagen qg.key_named 와 같은 뜻 — 법령·행정규칙은 법령 이름과 조문, 역방향은 핵심어)
    main = " ".join(x for x in (v.question, v.scene, v.statement) if x)
    kn = "skip"
    if ch.legal and ch.title:
        flat = K.norm1(main)
        if not any(K.norm1(n) in flat for n in titles):
            kn = "fail"
        else:
            art = K.article_key(text, slot.sentence[0])
            kn = "fail" if art and not K.article_named(main, art) else "pass"
    if kn != "fail" and form == "reverse_q" and slot.fact.cand is not None:
        anchor = slot.fact.cand.span(text)
        kn = "pass" if K.norm1(anchor) in K.norm1(main) else "fail"
    res["qg.key_named"] = kn
    # 범위 — 계획 scope 가 질문(SFT·RL 은 질문 또는 사안 · 진술 꼴은 진술)에 그대로
    hay = [v.question, v.statement] + ([v.scene] if slot.mode != "cpt" else [])
    res["qg.scope_kept"] = (
        "pass" if any(P.contains(h, slot.fact.scope) for h in hay if h) else "fail"
    )
    # 양태·경계어·부정·단서 — 근거 문장에 없는 것을 더하지 않음(qagen qg.fact_preserve 의 factcheck·numnorm-1 사본)
    probs = [
        p
        for x in v.asserted()
        for p in K.statement_fact_problems(
            x, sent, enabled=("polarity", "boundary_pairs", "modality", "proviso")
        )
    ]
    res["qg.modality_kept"] = "fail" if probs else "pass"
    # 새 실체 — 원문(+붙인 근거)에 없는 수·조문·법령 이름·사람 이름
    src = text + ("\n" + src_extra if src_extra else "")
    if (
        v3 and source is not None
    ):  # 판 3 — 지시문에 준 출처 표지(메타 재료: 사건번호·선고일·논문 제목·저자)는 새 실체가 아님
        from . import qgsource as QS  # noqa: PLC0415

        mk = QS.mark_text(source["material"])
        src += "\n" + mk if mk else ""
    out = "\n".join(written)
    ent = FC.check_no_new_entities(src, out, known_names=titles)
    sv = FC.value_counter(src)
    new_vals = [k for k in FC.value_counter(out) if k not in sv]
    ent_fail = ent.status == "fail"
    if v2 and ent_fail:
        ent_fail = new_entities_v2(src, out, ch, titles, notes)
    res["qg.no_new_entities"] = "fail" if ent_fail or new_vals else "pass"
    # 보기
    if spec["options"] == 4 and v.options:
        res["qg.options_distinct"] = "pass" if len({_norm(o) for o in v.options}) == 4 else "fail"
        cv = option_len_cv(v.options)
        res["qg.option_len_cv"] = "pass" if cv is not None and cv <= G.OPTION_LEN_CV_MAX else "fail"
        dp = distractor_problems(v.correct, v.wrong, cpt=slot.mode == "cpt")
        res["qg.distractor_rules"] = "fail" if dp else "pass"
        res["qg.order_dependent"] = (
            "fail" if any(_ORDER_DEP.search(o) for o in v.options) else "pass"
        )
    elif form == "ox_pair":
        res["qg.order_dependent"] = "fail" if _ORDER_DEP.search(v.statement) else "pass"
    res["qg.no_context_attribution"] = (
        "fail" if any(K.has_context_phrase(x) for x in written) else "pass"
    )
    res["qg.no_metadata_question"] = "fail" if K.metadata_question(main) else "pass"
    share = R.hangul_share("\n".join(written))
    res["qg.lang"] = (
        "skip" if share is None else ("pass" if share >= KC.RW_MIN_HANGUL_V1 else "fail")
    )
    if form in ("ox_a", "mcq4_a"):
        sc = v.scene
        ok = (
            bool(sc)
            and P.contains(sc, slot.fact.a_point)
            and not any(b in sc for b in G.QG_SCENE_BAN_V1)
        )
        res["qg.scenario_decides"] = "pass" if ok else "fail"
    if v2:
        res["qg.source_attributed"] = source_attributed(slot, main)
    if v3 and source is not None:
        from . import qgsource as QS  # noqa: PLC0415

        r, path, skip = QS.source_specific(source["material"], main)
        res["qg.source_specific"] = r
        source.update(result=r, path=path, skip=skip)
    return res


# ───────────────────────────── 판 2 qg-check-2(§35.27 ①②) ─────────────────────────────

_NAME_STRIP = re.compile(r"[\s·ㆍ・]")


def _strip(s: str) -> str:
    return _NAME_STRIP.sub("", unicodedata.normalize("NFC", s))


def _src_meta(ch: P.Chunk) -> Mapping[str, Any]:
    src = (ch.row.get("metadata") or {}).get("src")
    return src if isinstance(src, Mapping) else {}


def own_names(ch: P.Chunk) -> tuple[str, ...]:
    """그 문서 자기 메타의 정식 명칭(§35.27 ② — 법령 법령명_한글·법령명약칭 · 행정규칙 행정규칙명 · 판례 사건명·법원명·참조조문의 법령 이름) + 판 1 titles."""
    m = _src_meta(ch)
    out: list[str] = list(ch.titles())
    for k in (
        "법령명_한글",
        "법령명한글",
        "법령명약칭",
        "법령약칭명",
        "행정규칙명",
        "사건명",
        "법원명",
    ):
        v = m.get(k)
        if isinstance(v, str) and v.strip():
            out.append(unicodedata.normalize("NFC", v.strip()))
    ref = m.get("참조조문")
    if isinstance(ref, str) and ref.strip():
        out += sorted(FC.law_names(ref))
    seen: set[str] = set()
    return tuple(x for x in out if len(_strip(x)) >= 2 and not (x in seen or seen.add(x)))


def mask_names(text: str, names: Sequence[str]) -> str:
    """알려진 이름이 나온 구간을 가림(글자 수 그대로 「□」 — 낱말 경계·부호 무시 대조에 끼지 않음)."""
    t = unicodedata.normalize("NFC", text)
    spans = sorted({h for n in names for h in P.locate_all(t, n)})
    chars = list(t)
    for a, b in spans:
        for i in range(a, b):
            chars[i] = "□"
    return "".join(chars)


def new_entities_v2(
    src: str, out: str, ch: P.Chunk, titles: Sequence[str], notes: dict[str, bool] | None
) -> bool:
    """qg.no_new_entities 판 2 — 판 1 규칙에서 실패한 출력만 다시 봄: 법령 이름 후보가 자기 문서 정식 명칭(공백·가운뎃점 지움)의 2자 이상
    부분 문자열이면 새 개체 아님 · 조문이 메타 참조조문 표기에 있으면 새 조문 아님. 다른 문서 이름·사람 이름은 판 1 그대로. → 실패 여부."""
    s = FC.norm_ws(src)
    full = [_strip(x) for x in own_names(ch)]
    new_art = sorted(FC.article_tokens(out) - FC.article_tokens(src))
    ref = _src_meta(ch).get("참조조문")
    ref_art = FC.article_tokens(ref) if isinstance(ref, str) else set()
    arts_left = [a for a in new_art if a not in ref_art]
    ok_names = set(titles)
    new_law = sorted(
        n
        for n in FC.law_names(out) - FC.law_names(src)
        if n not in ok_names and FC.norm_ws(n) not in s
    )
    law_left = [
        n for n in new_law if not (len(_strip(n)) >= 2 and any(_strip(n) in f for f in full))
    ]
    new_person = sorted(n for n in FC.person_names(out) - FC.person_names(src) if n not in s)
    if notes is not None:
        if len(law_left) < len(new_law):
            notes["name_fragment"] = True
        if len(arts_left) < len(new_art):
            notes["article"] = True
    return bool(arts_left or law_left or new_person)


def source_attributed(slot: QK.Slot, main: str) -> str:
    """qg.source_attributed(§35.27 ①) — holding·claim 사실의 후보만: holding = 법원 이름(메타 법원명 — 없으면 「법원」)과 「판례·판결·판시」 가운데 하나 ·
    claim = 출처 표지 닫힌 목록 QG_ATTRIB_V1 가운데 하나. 그 밖 사실은 skip."""
    kind = slot.fact.kind
    if kind not in G.ATTRIB_FACT_KINDS:
        return "skip"
    t = unicodedata.normalize("NFC", main)
    if kind == "holding":
        court = _src_meta(slot.chunk).get("법원명")
        court_ok = (
            (str(court).strip() in t) if isinstance(court, str) and court.strip() else ("법원" in t)
        )
        return "pass" if court_ok and any(m in t for m in G.QG_HOLDING_MARKS_V1) else "fail"
    return "pass" if any(re.search(x, t) for x in G.QG_ATTRIB_V1) else "fail"


def drops(
    res: Mapping[str, str],
    *,
    mode: str,
    report_only: Sequence[str],
    v2: bool = False,
    plan_span: bool = False,
    v3: bool = False,
    ss_report_only: bool = False,
) -> list[str]:
    """탈락 권한이 있는 실패 검사(검사 id 순) — 「보고만」·CPT 의 qg.option_len_cv 는 빠짐.
    판 2 qg.source_attributed(§35.27 ① 〔CR4〕 경로별 권한): 코드 후보 종류 plan_span 인 후보만 탈락 · 그 밖은 보고만(계약 규칙 — 설정 목록 밖).
    판 3 qg.source_specific(§35.32 ⑤): 경로 구분 없이 처음부터 탈락 — 단 원천 행이 source_specific_report_only 안이면(ss_report_only) 보고만."""
    ro = set(report_only)
    out = []
    for c in check_ids(v2, v3):
        if res.get(c) != "fail" or c in ro:
            continue
        if c == "qg.option_len_cv" and mode == "cpt":
            continue
        if c == "qg.source_attributed" and not plan_span:
            continue
        if c == "qg.source_specific" and ss_report_only:
            continue
        out.append(c)
    return out


def report_hits(
    res: Mapping[str, str],
    report_only: Sequence[str],
    *,
    v2: bool = False,
    plan_span: bool = False,
    ss_report_only: bool = False,
) -> list[str]:
    hits = [c for c in report_only if res.get(c) == "fail"]
    if v2 and not plan_span and res.get("qg.source_attributed") == "fail":
        hits.append(
            "qg.source_attributed"
        )  # 기존 경로 — 보고만(꼬리표 report_only:qg.source_attributed)
    if ss_report_only and res.get("qg.source_specific") == "fail":
        hits.append(
            "qg.source_specific"
        )  # 판 3 — 원천 행이 source_specific_report_only 안(꼬리표 report_only:qg.source_specific)
    return hits
