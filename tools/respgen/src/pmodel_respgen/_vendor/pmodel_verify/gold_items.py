# vendored from: packages/pmodel-verify/src/pmodel_verify/gold_items.py
# sha256: 164a16b0552fa5ddf77fb5731455810c77321e2619d46ea26fa9cf692aea5ea2
# SPDX-License-Identifier: Apache-2.0
"""`gold-items-1` — 항목 목록 정답(기대 값)을 조각으로 갈라 조각마다 열쇠를 읽는다(판 vf-4, D2-0588 ③).

쓰는 곳(정의는 이 한 곳 — docs/tools/respgen.md §6 1b · docs/tools/trainset.md §20):
- respgen 정답 확인(`gold-items-1`): 꼴 `set` 세 과제와 `issue-1` 의 참조조문 부분 — 열쇠를 못 내는 조각이 하나라도 있으면
  그 기록을 재작성에서 빼고 셈(`gold_unverifiable` — `unparsed` = 조각 전부 못 읽음 · `partial_items` = 일부만 못 읽음).
- trainset 새 검증기 판(`set-f1-2`·`issue-2` — 회차 T-vf)이 같은 함수를 쓴다.

가름: 값이 목록이면 원소 하나가 조각 하나, 글이면 쉼표·읽점·쌍반점·줄바꿈(`norms._ITEM_SPLIT` 의 글자)으로. 빈 조각은 버림.
조 표기(item = article)에는 두 가지를 더한다 — 항목 경계가 아닌 쉼표를 항목 경계로 읽어 멀쩡한 정답을 빼지 않게(설계 범위, 실데이터 ㉠):
- 괄호(`()`·`[]`·`「」`·`『』`·`〈〉`·`《》`·전각 괄호) 안의 가름 글자는 가르지 않는다 — 「구 청소년의 성보호에 관한 법률(2009. 6. 9. 법률 제9765호
  아동,청소년의 … 개정되기 전의 것) 제33조」는 한 조각.
- 앞뒤가 한글이고 뒤에 공백이 없는 쉼표(`,`·`，`)는 가운뎃점 자리로 보고 가르지 않는다 — 「아동,청소년의 성보호에 관한 법률 제49조」·「초,중등교육법」.
조각마다 앞 조각에서 읽은 마지막 법 이름을 이어받아 읽는다(`norms.article_keys(inherit=…)`) — 「형법 제250조, 제251조」의 둘째 조각은 「형법|제251조」.
항·호·목만 적힌 조각(「제2항」·「제3호 (가)목」·「제1호의2」·「제1의2호」·「2항」·나열의 「3」·「6호」·「a항」·「(3)목」 — 「참조」·「본문」·「단서」·「전단」·
「후단」·괄호 덧말 허용, 덧말·문장부호만 남는 「(현행 삭제)」·「/」 포함)은 앞 조각이 읽혔으면 그 조의
이어짐으로 읽힌 것으로 센다(`article-1` 열쇠는 항·호를 떼므로 채점기가 그 항목을 앞 조의 열쇠로 이미 셈). 앞 조각이 못 읽혔으면 못 읽힘.
그 밖에 열쇠를 못 내는 조각(「시행령 61조」·법 이름만·별표·부칙 인용)은 못 읽힘.
라벨·죄명(item = label · charge)은 빈 조각을 버린 뒤 모든 조각이 열쇠를 내므로 못 읽는 조각이 생기지 않는다.

`set_f1.py`·`issue.py` 는 고치지 않는다(그 sha 는 승인된 vf-3 묶음과 respgen `VERIFIERS_V1` 에 고정).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from . import norms as _n

DEPS = ("norms.py",)
#: 규칙 이름(계약 상수 — 동작을 바꾸면 새 이름)
RULE_ID = "gold-items-1"
ITEMS = ("article", "label", "charge")


@dataclass(frozen=True)
class ItemsRead:
    """조각 읽기 결과 — pieces 는 빈 조각을 버린 조각(NFC), keys 는 조각마다 읽은 열쇠(못 읽으면 빈 튜플)."""

    pieces: tuple[str, ...]
    keys: tuple[tuple[str, ...], ...]

    @property
    def n_pieces(self) -> int:
        return len(self.pieces)

    @property
    def n_unread(self) -> int:
        return sum(1 for k in self.keys if not k)

    @property
    def status(self) -> str:
        """`ok`(모든 조각 읽힘 — 조각 0 포함) · `unparsed`(조각이 있는데 전부 못 읽음) · `partial_items`(일부만 못 읽음)."""
        if self.n_unread == 0:
            return "ok"
        return "unparsed" if self.n_unread == self.n_pieces else "partial_items"

    @property
    def unread(self) -> tuple[str, ...]:
        return tuple(p for p, k in zip(self.pieces, self.keys, strict=True) if not k)


_SEP = frozenset(",，、;；\n")
_OPEN = "([「『〈《（［"
_CLOSE = ")]」』〉》）］"
_COMMA = frozenset(",，")
#: 항·호·목만 적힌 조각(앞 조의 이어짐) — 「제2항」「제3호 (가)목」「2항」「제2항 참조)」「가목」
_MARK = "가나다라마바사아자차카타파하거너더러머버서어저처커터퍼허"  # 목 표지 글자(14 다음은 거·너·더…)(유니코드 범위 [가-하] 는 한글 음절 거의 전부라 쓰지 않음)
_CONT = re.compile(
    rf"^(?:\s*(?:제\s*\d+\s*(?:의\s*\d+\s*)?(?:항|호|목)(?:\s*의\s*\d+)?|\d+\s*(?:의\s*\d+\s*)?(?:항|호|목)?(?:\s*의\s*\d+)?"
    rf"|[{_MARK}]\s*(?:목|항)|[a-z]\s*항"
    r"|본문|단서|전단|후단|참조)\s*)+$"
)
_BARE = re.compile(rf"^(?:[{_MARK}]|[a-z])$")  # 조각 전체가 표지 한 글자(「(마)」·「a」)
_LETTER_PAREN = re.compile(rf"[(（]\s*([{_MARK}]|\d+)\s*[)）]")
_OTHER_PAREN = re.compile(r"[(（][^()（）]*[)）]")
_EDGE_PUNCT = "()[]（）［］.,。·ㆍ/"


def _is_hangul(c: str) -> bool:
    return 0xAC00 <= ord(c) <= 0xD7A3


def _split_text(s: str, *, article: bool) -> list[str]:
    if not article:
        return _n._ITEM_SPLIT.split(s)
    out: list[str] = []
    buf: list[str] = []
    depth = 0
    for i, c in enumerate(s):
        if c in _OPEN:
            depth += 1
        elif c in _CLOSE:
            depth = max(depth - 1, 0)
        elif c in _SEP and depth == 0:
            mid_dot = (
                c in _COMMA and 0 < i < len(s) - 1 and _is_hangul(s[i - 1]) and _is_hangul(s[i + 1])
            )
            if not mid_dot:
                out.append("".join(buf))
                buf = []
                continue
        buf.append(c)
    out.append("".join(buf))
    return out


def pieces(value: str | Sequence[str], item: str = "label") -> list[str]:
    """값 → 조각(목록이면 원소 하나가 조각 하나, 글이면 가름 글자로 — item = article 이면 괄호 안·가운뎃점 쉼표는 가르지 않음).
    앞뒤 공백을 떼고 빈 조각은 버림."""
    if isinstance(value, str):
        parts = _split_text(_n.nfc(value), article=item == "article")
    else:
        parts = [_n.nfc(str(v)) for v in value]
    return [p.strip() for p in parts if p.strip()]


def is_continuation(piece: str) -> bool:
    """항·호·목만 적힌 조각인가(앞 조의 이어짐 — 괄호·마침표는 떼고 봄). 숫자·한 글자 나열(「제1, 3, 6호」의 「3」·「6호」, 「a항」,
    「(마)」·「(3)목」)과 덧말·문장부호만 남는 조각(「(현행 삭제)」·「/」)도 이어짐."""
    t = _LETTER_PAREN.sub(r"\1", piece)  # 「(가)목」 → 「가목」
    t = _OTHER_PAREN.sub(" ", t)  # 「(현행 삭제)」 같은 덧말
    t = t.strip().strip(_EDGE_PUNCT).strip()
    return not t or bool(_CONT.match(t) or _BARE.match(t))  # 빈 글(덧말·문장부호뿐)도 이어짐


def read_items(value: str | Sequence[str], item: str) -> ItemsRead:
    """값 → 조각마다 열쇠. item ∈ {article, label, charge}."""
    if item not in ITEMS:
        raise ValueError(f"{RULE_ID}: 인수 item = {item!r} — {' | '.join(ITEMS)} 가운데 하나")
    ps = pieces(value, item)
    keys: list[tuple[str, ...]] = []
    if item == "article":
        prev = ""
        last: tuple[str, ...] = ()
        for p in ps:
            ks = tuple(_n.article_keys(p, inherit=prev))
            if not ks and last and is_continuation(p):
                ks = last[-1:]  # 앞 조의 이어짐 — 채점기 열쇠는 앞 조와 같음
            keys.append(ks)
            last = ks
            if ks:
                prev = ks[-1].split("|", 1)[0]
    else:
        for p in ps:
            k = _n.key_norm(p)
            keys.append((k,) if k else ())
    return ItemsRead(tuple(ps), tuple(keys))
