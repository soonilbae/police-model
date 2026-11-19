# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(C)
"""꼴 맞춤·잘린 조각 규칙(docs/tools/sftgen.md §25 — 묶음 1.2, D2-0539 대량 시범 감사 고침). 결정적(글 모양·조각 메타데이터만).

- **자리 거름**(`unfit`): 핵심 후보가 그 꼴에 맞지 않거나(절차 순서 꼴인데 순서 표지 없는 병렬 목록) 잘린 조각에 기대면(목록이 열린 조각 끝까지 감,
  정의·규칙 문장이 본문을 「다음 각 호」로 밖에 둠, 설명형·두 곳 비교가 열린 조각 끝·처음에 걸침) 자리를 짓지 않는다. 이유는 `UNFIT_REASONS`.
- **1차 검사 재료**: 사례 적용 질문의 상황 유무(`situation_in`), 원문에 없는 순서 틀(`invented_order`), 응답의 순서 열거가 핵심 원소보다 많음(`ordinal_overcount`).

낱말 목록은 `form_rules.yaml`(검사 정의 — 사람 값 아님). 그 파일은 import 닫힘 밖이라 지문을 `RULES_SHA256` 에 박는다 — 파일을 고치고 지문을 안 고치면 import 때 멈춘다.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import core as C

RULES_PATH = Path(__file__).with_name("form_rules.yaml")
RULES_SHA256 = "c42ac4990c178415be2236166c0ef50b0d56aa4244bcadfe52c4ec709466688e"
#: 자리 거름 이유(닫힌 목록 — measure sftgen.form_fit 의 칸)
UNFIT_REASONS = (
    "parallel_list",  # 절차 순서 꼴인데 순서 표지 없는 목록
    "list_cut_tail",  # 목록이 열린 조각 끝까지 감(다음 조각에 항목이 더 있을 수 있음)
    "list_glued",  # 번호 목록 원소 안에 다음 번호 항목이 붙어 핵심 원소가 원문보다 적게 잡힘
    "dangling_body",  # 정의·규칙 문장이 본문을 「다음 각 호」 따위로 핵심 밖에 둠
    "span_cut_tail",  # 설명형·두 곳 비교 구간이 열린 조각 끝에 닿음(문장·목록 중간에서 끊김)
    "span_cut_head",  # 설명형 구간이 열린 조각 처음(목록 중간)에서 시작
)


@dataclass(frozen=True)
class Rules:
    version: str
    lead_order: tuple[str, ...]
    lead_order_strong: tuple[str, ...]
    element_order: tuple[str, ...]
    element_order_min: int
    element_arrows: tuple[str, ...]
    element_arrows_min: int
    lead_parallel: tuple[str, ...]
    closed_boundaries: tuple[str, ...]
    sentence_end: tuple[str, ...]
    continuation_end: tuple[str, ...]
    dangling: tuple[str, ...]
    sit_markers: tuple[str, ...]
    sit_apply_ask: tuple[str, ...]
    sit_ask_explain: tuple[str, ...]
    sit_ask_window: int
    order_frame: tuple[str, ...]
    order_source: tuple[str, ...]


@lru_cache(maxsize=1)
def rules() -> Rules:
    import yaml  # noqa: PLC0415

    raw = RULES_PATH.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != RULES_SHA256:
        raise RuntimeError(
            f"{RULES_PATH.name} 지문 {sha} 가 formfit.RULES_SHA256 과 다릅니다 — 규칙 파일을 고쳤으면 지문도 고치십시오(검사 쪽 지문이 따라 바뀌어야 함)"
        )
    d = yaml.safe_load(raw.decode("utf-8"))
    po, tr, st, io = (
        d["procedure_order"],
        d["truncation"],
        d["situation_to_rule"],
        d["invented_order"],
    )
    t = lambda xs: tuple(str(x) for x in xs)  # noqa: E731
    return Rules(
        version=str(d["version"]),
        lead_order=t(po["lead_order"]),
        lead_order_strong=t(po["lead_order_strong"]),
        element_order=t(po["element_order"]),
        element_order_min=int(po["element_order_min"]),
        element_arrows=t(po["element_arrows"]),
        element_arrows_min=int(po["element_arrows_min"]),
        lead_parallel=t(po["lead_parallel"]),
        closed_boundaries=t(tr["closed_boundaries"]),
        sentence_end=t(tr["sentence_end"]),
        continuation_end=t(tr["continuation_end"]),
        dangling=t(tr["dangling"]),
        sit_markers=t(st["markers"]),
        sit_apply_ask=t(st["apply_ask"]),
        sit_ask_explain=t(st["ask_explain"]),
        sit_ask_window=int(st["ask_window"]),
        order_frame=t(io["frame"]),
        order_source=t(io["source_order"]),
    )


def _nows(s: str) -> str:
    return "".join(str(s).split())


def _has_any(text: str, words: Sequence[str]) -> list[str]:
    t = _nows(text)
    return [w for w in words if _nows(w) in t]


# ───────────────────────────── 절차 순서 ─────────────────────────────


def order_evidence(text: str, core: C.Core) -> tuple[bool, dict[str, Any]]:
    """번호 목록 핵심에 실제 순서 표지가 있나 — (있음, 근거). 원소 머리 표지·화살표가 먼저, 다음이 앞 머리(병렬 말이 있으면 아님)."""
    r = rules()
    els = core.elements
    head_hits = [e for e in els if any(_nows(w) in _nows(e[:12]) for w in r.element_order)]
    if len(head_hits) >= r.element_order_min:
        return True, {"element_order": len(head_hits)}
    arrows = [e for e in els if any(a in e for a in r.element_arrows)]
    if len(arrows) >= r.element_arrows_min:
        return True, {"element_arrows": len(arrows)}
    lead = str(core.extra.get("lead") or "")
    head = C.heading_at(text, core.start) or ""
    strong = _has_any(lead + " " + head, r.lead_order_strong)
    if strong:
        return True, {"lead_order_strong": strong}
    par = _has_any(lead + " " + head, r.lead_parallel)
    order = _has_any(lead + " " + head, r.lead_order)
    if order and not par:
        return True, {"lead_order": order}
    return False, {"lead_order": order, "lead_parallel": par}


# ───────────────────────────── 잘린 조각 ─────────────────────────────

_LIST_HEAD = re.compile(
    r"^\s*(?:[-*]\s+)?(?:(?P<num>\d{1,2})(?:의\d+)?[.)]|(?P<circ>[①-⑳])|(?P<han>[가나다라마바사아자차카타파하])[.)]|\d{1,2}\))\s*\S"
)
_TRAIL = " \t\n)]」』”’\"'>》〉"
_HEADING_LINE = re.compile(r"^#{1,6}\s")
_BULLET_LINE = re.compile(r"^(?:[-*•·‣○◦▶▷►□■◎◇◆※ㅇ➢>]|\|)")


@dataclass(frozen=True)
class Edges:
    """이웃 조각 글 끝자락(같은 문서에서 바로 앞·뒤에 붙은 조각 — 앞 조각 끝 = 이 조각 처음). None = 입력에 그 이웃이 없어 모름."""

    prev_last: str | None = None  # 앞 조각의 마지막 내용 줄
    next_first: str | None = None  # 뒤 조각의 첫 내용 줄


def _meta(row: Mapping[str, Any]) -> Mapping[str, Any]:
    return (row.get("metadata") or {}).get("chunk") or {}


def _last_content_line(text: str) -> str:
    """끝의 빈 줄·마크다운 머리 줄(몸이 다음 조각에 있는 제목)을 떼고 남은 마지막 줄."""
    for ln in reversed(text.split("\n")):
        t = ln.strip()
        if t and not _HEADING_LINE.match(t):
            return t
    return ""


def _first_line(text: str) -> str:
    """처음의 빈 줄을 떼고 남은 첫 줄(머리 줄도 그대로 — 머리로 시작하면 앞 목록·문장이 이어지지 않는 것)."""
    for ln in text.split("\n"):
        if ln.strip():
            return ln.strip()
    return ""


def edges_of(rows: Sequence[Mapping[str, Any]], texts: Sequence[str]) -> list[Edges]:
    """입력 조각마다 이웃 끝자락 — 같은 문서 안 위치 메타데이터(`metadata.chunk.doc_id·start·end`)로만 잇는다."""
    by_start: dict[tuple[Any, Any], int] = {}
    by_end: dict[tuple[Any, Any], int] = {}
    for i, r in enumerate(rows):
        m = _meta(r)
        if m.get("start") is not None and m.get("end") is not None:
            by_start[(m.get("doc_id"), m["start"])] = i
            by_end[(m.get("doc_id"), m["end"])] = i
    out = []
    for r in rows:
        m = _meta(r)
        nx = by_start.get((m.get("doc_id"), m.get("end")))
        pv = by_end.get((m.get("doc_id"), m.get("start")))
        out.append(
            Edges(
                _last_content_line(texts[pv]) if pv is not None else None,
                _first_line(texts[nx]) if nx is not None else None,
            )
        )
    return out


def _list_val(line: str) -> tuple[str, int] | None:
    m = _LIST_HEAD.match(line)
    if not m:
        return None
    if m.group("num"):
        return "num", int(m.group("num"))
    if m.group("circ"):
        return "circ", ord(m.group("circ")) - ord("①") + 1
    if m.group("han"):
        return "han", "가나다라마바사아자차카타파하".index(m.group("han")) + 1
    return "paren", 0


def tail_cut(text: str, row: Mapping[str, Any], edges: Edges | None = None) -> str | None:
    """조각 끝이 어떻게 열렸나 — None(닫힘) · `list`(목록이 다음 조각으로 이어짐) · `sentence`(문장 중간에서 끊김 — 「… 그 취지」).

    - 문서 끝·조 끝에서 자른 조각(`metadata.chunk.boundary` ∈ closed_boundaries)은 닫힘. 끝의 마크다운 머리 줄은 떼고 본다.
    - `list`: 끝 줄이 「다음 각 호 … 한다.」(항목이 모두 다음 조각) 이거나, 끝 줄이 목록 항목인데 뒤 조각이 1 이 아닌 목록 항목으로 시작
      (뒤 조각을 모르면 이어진다고 봄 — 보수적).
    - `sentence`: 끝 줄이 문장 끝 글자로 끝나지 않고 글머리표·표 줄이 아니며, 조각기가 문단 안에서 잘랐거나(boundary line·sentence)
      끝 글자가 이어짐 표지(조사·접두 — 「… 형사소송법 제」「… 참여는」)이고 뒤 조각이 머리·목록·글머리표가 아닌 글로 바로 이어짐.
      명사로 끝나는 개조식 줄(「… 귀가조치」)은 끊김으로 보지 않는다(매뉴얼에 흔해 거짓 양성이 큼)."""
    r = rules()
    b = _meta(row).get("boundary")
    if b in r.closed_boundaries:
        return None
    last = _last_content_line(text)
    if not last:
        return None
    end = last.rstrip(_TRAIL)
    nf = edges.next_first if edges is not None else None
    if dangling(last) and (end.endswith("다") or last.endswith(":")):
        return "list"  # 「… 다음 각 호의 사항을 준수하여야 한다.」로 끝남 — 항목은 다음 조각
    if _list_val(last) is not None:
        if nf is None:
            return "list"
        nv = _list_val(nf)
        return "list" if nv is not None and nv[1] != 1 else None
    if _BULLET_LINE.match(last) or end.endswith(r.sentence_end):
        return None
    if b in ("line", "sentence"):
        return "sentence"
    if (
        nf
        and end.endswith(r.continuation_end)
        and not (_HEADING_LINE.match(nf) or _BULLET_LINE.match(nf) or _list_val(nf))
    ):
        return "sentence"
    return None


def head_open(text: str, row: Mapping[str, Any], edges: Edges | None = None) -> bool:
    """조각 처음이 열렸나 — 문서 처음이 아닌 조각이 1 이 아닌 목록 항목(「② …」「4. …」「나. …」)으로 시작하고
    앞 조각이 목록 항목으로 끝남(앞 조각을 모르면 열렸다고 봄)."""
    if not _meta(row).get("start"):
        return False
    v = _list_val(_first_line(text))
    if v is None or v[1] == 1 or v[0] == "paren":
        return False
    pl = edges.prev_last if edges is not None else None
    return pl is None or _list_val(pl) is not None


def _reaches_end(text: str, end: int) -> bool:
    return not text[end:].strip()


def dangling(sentence: str) -> list[str]:
    return _has_any(sentence, rules().dangling)


def glued_items(core: C.Core) -> list[int]:
    """번호 목록 원소 글 안에 다음 번호 항목이 붙어 있나(「… 입건한 사건 3. 사건관계인의 …」 — 변환이 줄을 합침) — 붙은 원소 번호 목록.
    핵심 원소가 원문 목록보다 적게 잡혀 「요건 전부」가 틀리므로 자리를 짓지 않는다."""
    if core.extra.get("style") not in ("num", "inline"):
        return []
    out = []
    for i, e in enumerate(core.elements, 1):
        if re.search(rf"(?<![\d.])(?:{i + 1}|{len(core.elements) + 1})\.\s?(?=[가-힣「“\"(])", e):
            out.append(i)
    return out


def unfit(
    text: str, row: Mapping[str, Any], form: str, core: C.Core, edges: Edges | None = None
) -> str | None:
    """이 핵심으로 자리를 지으면 안 되는 이유(`UNFIT_REASONS`) — 없으면 None. `edges` = 이웃 조각 끝자락(`edges_of`)."""
    if core.kind == "steps":
        ok, _why = order_evidence(text, core)
        if not ok:
            return "parallel_list"
    if core.kind in ("steps", "set") and glued_items(core):
        return "list_glued"
    if core.kind in ("term", "rule") and core.elements and dangling(core.elements[0]):
        return "dangling_body"
    if _reaches_end(text, core.end) and tail_cut(text, row, edges) is not None:
        if core.kind in ("steps", "set"):
            return "list_cut_tail"
        if core.kind in ("pair", "none"):
            return "span_cut_tail"
    if core.kind == "none" and head_open(text, row, edges):
        return "span_cut_head"
    return None


# ───────────────────────────── 1차 검사 재료 ─────────────────────────────

_SENT_SPLIT = re.compile(r"(?<=[.?!])\s+")
_DECL_END = re.compile(r"(?:다|요|음)\.\s*$")
_COND_WORD = re.compile(r"(?P<w>[가-힣]+)\s+(?P<c>경우|때|채)(?=에는|에도|에|라도|이면|로|,|\s|$)")


def _final(ch: str) -> int:
    """한글 음절의 받침 번호(없으면 0, 한글이 아니면 -1) — ㄴ = 4, ㄹ = 8, ㅄ = 18, ㅆ = 20."""
    o = ord(ch) - 0xAC00
    return o % 28 if 0 <= o < 11172 else -1


def _fact_condition(qs: str) -> list[str]:
    """사실·상태를 적은 조건절(「… 받은 경우」「… 있을 때」「… 하지 않은 채」) — 앞 낱말이 ㄴ 받침(한·은·는·된·던·인)이거나
    「있을·없을·했을·받았을」(ㅆ·ㅄ 받침 + 을)이면 사실 조건. 「설치할 때」「집행할 경우」처럼 ㄹ 받침(앞으로·일반)은 상황이 아니라 규칙을 묻는 말."""
    out = []
    for m in _COND_WORD.finditer(qs):
        w = m.group("w")
        last = w[-1]
        if _final(last) == 4 or (last == "을" and len(w) >= 2 and _final(w[-2]) in (18, 20)):
            out.append(m.group(0))
    return out


def situation_in(q: str) -> tuple[bool, dict[str, Any]]:
    """사례 적용 질문에 구체 상황이 있나 — (있음, 근거).

    있음 = ① 묻는 문장 앞에 서술문(「…했습니다.」)이 있거나 ② 사실 조건절(「… 받은 경우,」「… 있을 때」 — `_fact_condition`)·상황 표지
    (「… 상태에서」「… 사안에서」)가 있거나 ③ 들어맞는지를 묻는 꼴(「… 해당하는지 판단하십시오」「… 할 수 있는지」).
    단 묻는 말(질문 끝 ask_window 글자)이 배경·의미·성격·원인이면 설명 질문이라 없음."""
    r = rules()
    qs = " ".join(str(q).split())
    explain = [w for w in r.sit_ask_explain if w in qs[-r.sit_ask_window :]]
    if explain:
        return False, {"ask_explain": explain}
    sents = [s for s in _SENT_SPLIT.split(qs) if s.strip()]
    if len(sents) >= 2 and any(_DECL_END.search(s) for s in sents[:-1]):
        return True, {"narrative": True}
    cond = _fact_condition(qs)
    if cond:
        return True, {"condition": cond}
    hits = [m for m in r.sit_markers if m in qs]
    if hits:
        return True, {"markers": hits}
    asks = [a for a in r.sit_apply_ask if a in qs]
    if asks:
        return True, {"apply_ask": asks}
    return False, {"markers": []}


_PROVISO_HEAD = re.compile(r"^[.。]?\s*(?:\n\s*)?(?:[-*]\s+)?(?:다만|단)\s*,?\s*")
_PROVISO_BODY = re.compile(r"[^.\n]{4,300}")


def proviso_after(text: str, end: int) -> str | None:
    """원문 `end` 자리(근거 인용 끝) 바로 뒤에 붙은 단서 문장(「다만, …」「단, …」 — 같은 문단이나 바로 다음 줄)의 몸 — 없으면 None."""
    m = _PROVISO_HEAD.match(text[end : end + 40])
    if not m:
        return None
    b = _PROVISO_BODY.match(text, end + m.end())
    return b.group(0) if b else None


_LEGAL_PROVISO = ("경우", "그러하지", "제외", "예외")


def proviso_dropped(text: str, end: int, ans: str, quote: str = "") -> str | None:
    """근거 뒤 규범 단서가 응답에 빠졌나 — 빠졌으면 그 단서 몸(앞 40 글자), 아니면 None.

    규범 단서 = 몸에 「경우·그러하지·제외·예외」가 있는 「다만, …」(교재의 「다만, … 고려할 부분이 있다」 같은 말 잇기는 아님).
    빠짐 = 몸의 내용 낱말 가운데 근거 문장(`quote`)에 없는 것(단서만의 말 — 최대 여섯, 없으면 몸 앞 낱말)의 절반 넘게가 응답에 없음
    (낱말은 끝 두 글자를 빼고 앞부분으로 찾음 — 활용·조사 차이 흡수)."""
    body = proviso_after(text, end)
    if body is None or not any(w in body for w in _LEGAL_PROVISO):
        return None
    main = _nows(quote)
    allw = C.key_phrase(body, 10).split()
    words = [w for w in allw if w[: max(2, len(w) - 2)] not in main][:6] or allw[:6]
    if not words:
        return None
    a = _nows(ans)
    hit = sum(1 for w in words if w[: max(2, len(w) - 2)] in a)
    if hit * 2 >= len(words):
        return None
    return body[:40]


def order_source_text(text: str, core: C.Core) -> str:
    """순서 틀이 원문에 있나 볼 범위 — 핵심 구간 글 + 목록 앞 머리 + 가장 가까운 마크다운 머리(설명형은 조각 전체)."""
    body = "\n".join(text[a:b] for a, b in core.spans)
    return (
        body
        + "\n"
        + str(core.extra.get("lead") or "")
        + "\n"
        + (C.heading_at(text, core.start) or "")
    )


def invented_order(out: str, text: str, core: C.Core) -> list[str]:
    """절차 순서 꼴이 아닌 문항이 원문(핵심 범위)에 없는 순서 틀(「단계별」「순서대로」)을 씌웠나 — 씌운 말 목록(없으면 빈 목록)."""
    r = rules()
    frame = _has_any(out, r.order_frame)
    if not frame:
        return []
    if _has_any(order_source_text(text, core), r.order_source):
        return []
    return frame


_ORDINALS = (
    "첫째",
    "둘째",
    "셋째",
    "넷째",
    "다섯째",
    "여섯째",
    "일곱째",
    "여덟째",
    "아홉째",
    "열째",
    "열한째",
    "열두째",
)


def ordinal_overcount(ans: str, core: C.Core) -> dict[str, int] | None:
    """목록 핵심(절차·요건)에 응답의 순서 열거(첫째·둘째…)가 핵심 원소보다 많나 — 많으면 {said, elements}."""
    if core.kind not in ("steps", "set") or not core.elements:
        return None
    said = 0
    for i, w in enumerate(_ORDINALS, 1):
        if re.search(rf"(?<![가-힣]){w}(?=[,\s(으로는은])", ans):
            said = i
    if said > len(core.elements):
        return {"said": said, "elements": len(core.elements)}
    return None


__all__ = [
    "RULES_SHA256",
    "Edges",
    "edges_of",
    "glued_items",
    "UNFIT_REASONS",
    "head_open",
    "invented_order",
    "order_evidence",
    "proviso_after",
    "proviso_dropped",
    "ordinal_overcount",
    "rules",
    "situation_in",
    "tail_cut",
    "unfit",
]
