# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, C901, PLR0911, PLR0912 — 모듈 한 글자 별칭(P·QP), 축별 갈래를 한 함수에서
"""판 3 검증 축 넷의 코드 판정(respgen.md §35.36 ③ — `verify_rule = qv-3` run 만 · 구현 회차 R-qv3).

「모델은 원문·질문 구절을 그대로 인용, 판정은 코드」(§35.36 ①2): gpt-oss 구조 출력(인용·닫힌 값) → 이 모듈이 인용 대조·분류로
결함 신호(True) · 결함 아님(False) · 해당 없음(None) · 결측(인용 불일치 — 「quote」)을 셈. 라벨과 이유가 모순되는 꼴이 없는 대신
**인용이 원문·질문에 그대로 없으면 결측**(§35.11 ⑤ 그대로 — 다음 씨앗으로 다시 부름).

- `QV_MODALITY_CLASS_V1`(계약 상수 — 가능·의무·금지·재량 어미 사전): 인용 두 개를 분류해 **둘 다 있고 부류가 다를 때만** 결함 신호 ·
  질문 쪽이 비면 `n_a`(묻는 꼴에 양태가 없는 것은 결함 아님).
- 범위 `scope_terms`: 한정 문구 인용이 근거 원문에 그대로(아니면 결측) · 대응 질문 인용이 비었거나 질문에 없으면 그 문구는 「빠짐」 → 결함 신호.
- 출처 `source_identifiable`: 질문 인용이 비면 결함 신호 · 있으면 질문에 그대로(아니면 결측) · 근거 인용은 원문 + 문서 정보 칸에 그대로(아니면 결측).
  `qg.source_specific = pass` 인 문항은 판정에 쓰지 않음(처분 줄 checks = skip — 호출 결과는 꼬리표에 보조 기록).
- 결정성 `question_determinate`: 답 구절 인용이 원문에 그대로(아니면 결측) · 정답 구간과 겹치지 않는 답 구절이 있으면 결함 신호 ·
  답의 종류가 정답 구간의 수·날짜 표지 종류와 다르면 결함 신호(대조 가능한 것만) · 진술·보기 꼴(정답이 글자·참거짓)은 해당 없음.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from . import qgplan as P

#: 판 3 새 호출 넷(호출 종류 · 처분 줄 검사 이름) — 판 1·2 의 scope_narrow·modality_same 을 대신하는 둘 + 새 둘(§35.36 ③ 표)
V3_AXES = ("scope_terms", "modality_quote", "source_identifiable", "question_determinate")
V3_KIND = {a: f"axis.{a}" for a in V3_AXES}
V3_CHECK = {a: f"qv.axis.{a}" for a in V3_AXES}
#: 판 3 의 일반 지식 축(판 1 호출 그대로 · CPT 만)
GK_CHECK = "qv.axis.general_knowledge"
#: 권한 표에서 탈락 권한을 줄 수 있는 축 → 처분 줄 탈락 사유(닫힌 목록 qv_drop_reason 안의 이름). 출처 특정·질문 결정성은 닫힌 목록에 자리가 없어
#: 보고만으로만 받음(〔R-qv3 보고〕 계약 보완 전 — 시작 전 검사 params.filter_table)
PROMOTABLE_V3 = {
    "qv.axis.scope_terms": "scope_narrow",
    "qv.axis.modality_quote": "modality_changed",
    GK_CHECK: "not_general",
}
#: 가능·의무·금지·재량 어미 사전(QV_MODALITY_CLASS_V1 — 계약 상수 §35.36 ③). 분류 차례 = 금지 → 의무 → 재량 → 가능(「할 수 없다」가 가능보다 먼저)
QV_MODALITY_CLASS_V1: tuple[tuple[str, str], ...] = (
    (
        "prohibition",
        r"아니\s*된다|아니\s*되|안\s*된다|안\s*됩|(?:하여서는|해서는)\s*(?:아니|안|못)|할\s*수\s*없|하지\s*못|금지",
    ),
    ("obligation", r"(?:하여야|해야)(?!\s*(?:할|하는)\s*지)|의무"),
    ("discretion", r"재량|필요하다고\s*인정"),
    ("permission", r"할\s*수\s*있|수\s*있(?:다|으며|는|습니다)|하여도\s*된다|해도\s*된다|허용"),
)
_MOD_RX = tuple((k, re.compile(rx)) for k, rx in QV_MODALITY_CLASS_V1)
#: 정답 구간 종류 표지(질문 결정성 — 수·날짜 표지 대조 가능한 것만)
_KIND_RX = (
    ("날짜", re.compile(r"\d{2,4}\s*[.년]\s*\d{1,2}\s*[.월]\s*\d{1,2}")),
    ("금액", re.compile(r"\d[\d,]*\s*(?:만|억|천)?\s*원")),
    ("횟수", re.compile(r"\d+\s*(?:회|번|차례)")),
    ("기간", re.compile(r"\d+\s*(?:일|개월|월|년|시간|주)(?:\s*이내|\s*이상|\s*동안|\s*간)?")),
)
QUOTE_MIN = 2  # 인용 최소 글자(공백 접은 뒤)
STATEMENT_FORMS = ("tf_fix", "ox_k", "ox_a", "ox_pair")
LETTER_FORMS = ("mcq4_v", "mcq4_p", "mcq4_a")


def modality_class(text: str) -> str | None:
    t = re.sub(r"\s+", " ", text or "").strip()
    if not t:
        return None
    for k, rx in _MOD_RX:
        if rx.search(t):
            return k
    return None


def _in(hay: str, q: str) -> bool:
    return len(P.fold(q)) >= QUOTE_MIN and P.contains(hay, q)


def answer_kind_of(text: str) -> str | None:
    t = text or ""
    for k, rx in _KIND_RX:
        if rx.search(t):
            return k
    return None


def gold_span(rec: Mapping[str, Any], source: str) -> tuple[int, int] | None:
    """정답 구간의 원문 위치(코드 정답 = 후보 좌표 · 모델 정답 = 원문에서 접은 대조로 찾음 · 못 찾으면 None)."""
    a = rec.get("answer") or {}
    txt = str(a.get("text") or "")
    if (
        a.get("start") is not None
        and a.get("end") is not None
        and source[a["start"] : a["end"]] == txt
    ):
        return int(a["start"]), int(a["end"])
    if txt:
        loc = P.locate(source, txt)
        if loc is not None:
            return loc
    return None


def judge(
    axis: str,
    v: Mapping[str, Any],
    *,
    rec: Mapping[str, Any],
    visible: str,
    source: str,
    meta: str = "",
) -> tuple[bool | None, str | None]:
    """→ (결함 신호 True | 결함 아님 False | 해당 없음 None, 결측 꼴 | None). 결측이면 첫 값은 None."""
    if axis == "scope_terms":
        terms = v.get("terms")
        if not isinstance(terms, list):
            return None, "form"
        signal = False
        for t in terms:
            if not isinstance(t, Mapping):
                return None, "form"
            sq, qq = str(t.get("source_quote") or ""), str(t.get("question_quote") or "")
            if not _in(source, sq):
                return None, "quote"
            if not qq.strip() or not _in(visible, qq):
                signal = True
        return signal, None
    if axis == "modality_quote":
        sq, qq = str(v.get("source_quote") or ""), str(v.get("question_quote") or "")
        if sq.strip() and not _in(source, sq):
            return None, "quote"
        if qq.strip() and not _in(visible, qq):
            return None, "quote"
        if not qq.strip() or not sq.strip():
            return None, None
        a, b = modality_class(sq), modality_class(qq)
        if a is None or b is None:
            return None, None
        return a != b, None
    if axis == "source_identifiable":
        qm, st = str(v.get("question_marker") or ""), str(v.get("source_target") or "")
        if not qm.strip():
            return True, None
        if not _in(visible, qm):
            return None, "quote"
        if st.strip() and not _in(source + meta, st):
            return None, "quote"
        return False, None
    if axis == "question_determinate":
        kind = str(v.get("answer_kind") or "")
        bq = str(v.get("basis_quote") or "")
        ans = v.get("answers")
        if not isinstance(ans, list):
            return None, "form"
        if bq.strip() and not _in(visible, bq):
            return None, "quote"
        locs: list[tuple[int, int]] = []
        for x in ans:
            q = str(x or "")
            if not q.strip():
                continue
            loc = P.locate(source, q) if len(P.fold(q)) >= QUOTE_MIN else None
            if loc is None:
                return None, "quote"
            locs.append(loc)
        form = str(rec.get("form") or "")
        if form in STATEMENT_FORMS or form in LETTER_FORMS:
            return (
                None,
                None,
            )  # 정답이 글자·참거짓 — 답 구절 대조 해당 없음(호출 결과는 꼬리표에 보조 기록)
        g = gold_span(rec, source)
        gold = str((rec.get("answer") or {}).get("text") or "")
        other = False
        for a0, a1 in locs:
            if g is not None:
                if a1 <= g[0] or g[1] <= a0:
                    other = True
            elif P.fold(gold) not in P.fold(source[a0:a1]) and P.fold(source[a0:a1]) not in P.fold(
                gold
            ):
                other = True
        gk = answer_kind_of(gold)
        kind_bad = gk is not None and kind in ("기간", "횟수", "금액", "날짜") and kind != gk
        return (other or kind_bad), None
    raise ValueError(f"모르는 판 3 축 {axis!r}")
