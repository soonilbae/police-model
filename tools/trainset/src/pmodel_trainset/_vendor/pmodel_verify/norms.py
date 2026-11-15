# vendored from: packages/pmodel-verify/src/pmodel_verify/norms.py
# sha256: ab0047cfe5e7acd0d82730e66c4c1f777882e0f53bf9d072c459a1d5de31f8d2
# SPDX-License-Identifier: Apache-2.0
"""공용 정규화(판 vf-2 에서 듦) — 검증기들이 상대 import 로 함께 쓰는 정규화 규칙(trainset 계약 §5.5·§6.1·§6.2).

규칙 이름(계약 상수 — 바꾸면 이 모듈에 기대는 검증기의 지문이 모두 바뀜, 동작을 바꾸면 검증기 **새 이름**):
- `text`       : NFC · 공백 접기 · 앞뒤 문장부호(유니코드 P 갈래)와 감싸는 따옴표·괄호 떼기.
- `numnorm-1`  : NFKC(전각 숫자·전각 쉼표) · 숫자 사이 쉼표 빼기 · 한글 수 단위 「조·억·만」 풀기 → `<십진 값><단위 글>`.
- `article-1`  : `<법령 이름> 제N조(의M)` → `"<법령 이름 NFC, 공백 제거>|제N조[의M]"` — 항·호는 뗌, 「동법」「같은 법」은 앞 법령 이름을 이어받음.
- `datenorm-1` : 「2024-03-05」·「2024. 3. 5.」·「2024년 3월 5일」·「2024/3/5」·전각 숫자 → ISO 날짜. 연도 없는 날짜·있지 않은 날짜·날짜 밖 글은 None.
- `abstain-1`  : 「답 없음」 고정 문구(MRC 답 없음·선호 쌍의 기권 답 — trainset 계약 §5.10).
표준 라이브러리만.
"""

from __future__ import annotations

import datetime as _dt
import re
import unicodedata
from collections.abc import Iterable, Sequence
from decimal import Decimal, InvalidOperation

#: 「답 없음」 고정 문구(계약 상수 abstain-1)
ABSTAIN_1 = "답 없음"

_WS = re.compile(r"\s+")
_WRAP = "\"'`“”‘’「」『』《》〈〉<>()[]{}（）［］"


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _is_edge(c: str) -> bool:
    return unicodedata.category(c).startswith("P") or c in _WRAP or c.isspace()


def text_norm(s: str) -> str:
    """`text` — NFC·공백 하나로 접기·앞뒤 문장부호·감싸는 따옴표 떼기. 빈 글이면 빈 글."""
    s = _WS.sub(" ", nfc(s)).strip()
    a, b = 0, len(s)
    while a < b and _is_edge(s[a]):
        a += 1
    while b > a and _is_edge(s[b - 1]):
        b -= 1
    return s[a:b]


def key_norm(s: str) -> str:
    """항목 열쇠(라벨·죄명) — `text` 뒤 공백을 모두 뺌."""
    return _WS.sub("", text_norm(s))


def is_abstain(s: str) -> bool:
    return key_norm(s) == key_norm(ABSTAIN_1)


# ───────────────────────────── numnorm-1 ─────────────────────────────

_BIG = {"조": Decimal(10) ** 12, "억": Decimal(10) ** 8, "만": Decimal(10) ** 4}
_NUM_GROUP = re.compile(r"(\d+(?:\.\d+)?)(조|억|만)?")


def num_norm(s: str) -> str | None:
    """`numnorm-1` — 앞머리 수(「1억 2,000만」·「３０」·「1.5만」)를 십진 값으로 풀고 뒤 단위 글(공백 뺌)을 붙임. 수로 시작하지 않으면 None."""
    t = unicodedata.normalize("NFKC", s)
    t = _WS.sub("", t)
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    t = t.rstrip(".。")
    pos, total, last_unit = 0, Decimal(0), None
    seen_plain = False
    while pos < len(t):
        m = _NUM_GROUP.match(t, pos)
        if not m or seen_plain:
            break
        unit = m.group(2)
        if unit is None:
            seen_plain = True
            # 단위 없는 수 뒤에 같은 수 무리가 더 오면(「3 5」) 수가 둘 — 앞에서 공백을 뺐으므로 이어진 숫자로만 남음
        elif last_unit is not None and _BIG[unit] >= _BIG[last_unit]:
            break  # 「3만 2억」처럼 단위가 줄지 않음 — 앞까지만 수
        try:
            v = Decimal(m.group(1))
        except InvalidOperation:  # pragma: no cover — 정규식이 막음
            return None
        total += v * (_BIG[unit] if unit else 1)
        last_unit = unit or last_unit
        pos = m.end()
    if pos == 0:
        return None
    rest = text_norm(t[pos:])
    rest = _WS.sub("", rest)
    val = total.normalize()
    num = format(val, "f")
    if "." in num:
        num = num.rstrip("0").rstrip(".")
    return f"{num}{rest}"


# ───────────────────────────── article-1 ─────────────────────────────

_ART = re.compile(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?")
_SAME_LAW = re.compile(r"^(?:동법|같은법|본법|이법)(시행령|시행규칙)?$")
_ANNEX = re.compile(r"별표|부칙")
_LAW_SEP = re.compile(r"[,，、;；/:：]|\s(?:및|또는|와|과)\s")
_LEAD_JOIN = re.compile(r"^\s*(?:와|과|및|또는|내지)(?=\s|$)")


def _law_name(seg: str) -> str:
    """조 앞 글에서 법령 이름 — 따옴표·괄호·문장부호·공백을 뗀 마지막 낱말 무리."""
    seg = nfc(seg)
    # 앞 조의 항·호 꼬리(「제1항」「제2호」「제3목」)와 구분자를 뗌
    seg = re.sub(r"제\s*\d+\s*(?:항|호|목)", " ", seg)
    seg = _LAW_SEP.split(seg)[-1]
    seg = _LEAD_JOIN.sub("", seg)  # 앞 조에 붙은 이음말(「제250조와 제251조」의 「와」)
    s = "".join(c for c in seg if not c.isspace())
    a, b = 0, len(s)
    while a < b and _is_edge(s[a]):
        a += 1
    while b > a and _is_edge(s[b - 1]):
        b -= 1
    return s[a:b]


def article_keys(s: str, *, inherit: str = "") -> list[str]:
    """글 안의 조 언급 → `article-1` 열쇠 목록(나온 순서, 중복 포함). 법령 이름이 없으면 바로 앞 언급의 이름을 이어받음
    (첫 언급은 `inherit`). 「동법」「같은 법」은 앞 이름, 「동법 시행령」은 앞 이름 + 「시행령」. 별표·부칙 인용은 열쇠를 만들지 않음."""
    out: list[str] = []
    prev = inherit
    pos = 0
    text = nfc(s)
    for m in _ART.finditer(text):
        seg = text[pos : m.start()]
        pos = m.end()
        if _ANNEX.search(seg[-6:] if len(seg) > 6 else seg):
            continue
        name = _law_name(seg)
        sm = _SAME_LAW.match(name)
        if sm:
            name = prev + (sm.group(1) or "")
        elif not name:
            name = prev
        art = f"제{int(m.group(1))}조" + (f"의{int(m.group(2))}" if m.group(2) else "")
        out.append(f"{name}|{art}")
        prev = name
    return out


def article_norm(s: str) -> str | None:
    """조 언급이 **정확히 하나**인 글 → 열쇠. 없거나 둘 이상이면 None."""
    keys = article_keys(s)
    return keys[0] if len(keys) == 1 else None


def article_equal(got: str | None, want: str | None) -> bool:
    """열쇠 대조 — 기대 열쇠에 법령 이름이 없으면(「|제5조」 — 법령이 질문에 주어진 과제) 조 부분만 대조."""
    if got is None or want is None:
        return False
    if want.startswith("|"):
        return got.split("|", 1)[1] == want[1:]
    return got == want


# ───────────────────────────── datenorm-1 ─────────────────────────────

_DATE_FORMS = (
    re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$"),
    re.compile(r"^(\d{4})/(\d{1,2})/(\d{1,2})$"),
    re.compile(r"^(\d{4})\.(\d{1,2})\.(\d{1,2})\.?$"),
    re.compile(r"^(\d{4})년(\d{1,2})월(\d{1,2})일$"),
)
_WEEKDAY = re.compile(r"\((?:월|화|수|목|금|토|일)(?:요일)?\)$")


def date_norm(s: str) -> str | None:
    """`datenorm-1` — 글 전체가 날짜 하나일 때만 ISO 날짜(뒤 요일 괄호·마침표는 허용). 그 밖은 None."""
    t = unicodedata.normalize("NFKC", s)
    t = _WS.sub("", t).rstrip("。.")
    t = _WEEKDAY.sub("", t).rstrip(".")
    for rx in _DATE_FORMS:
        m = rx.match(t)
        if m:
            y, mo, d = (int(x) for x in m.groups())
            try:
                return _dt.date(y, mo, d).isoformat()
            except ValueError:
                return None
    return None


# ───────────────────────────── 집합 항목 ─────────────────────────────

_ITEM_SPLIT = re.compile(r"[,，、;；\n]")


def split_items(s: str) -> list[str]:
    """라벨·죄명 항목 — 쉼표·읽점·쌍반점으로 가름, 빈 항목 버림."""
    return [x for x in (key_norm(p) for p in _ITEM_SPLIT.split(nfc(s))) if x]


def item_keys(value: str | Sequence[str], item: str) -> set[str]:
    """집합 항목 열쇠 — item ∈ {article, label, charge}. 값이 목록이면 항목마다, 글이면 가른 뒤."""
    if item == "article":
        if isinstance(value, str):
            return set(article_keys(value))
        out: list[str] = []
        prev = ""
        for v in value:
            ks = article_keys(v, inherit=prev)
            out += ks
            if ks:
                prev = ks[-1].split("|", 1)[0]
        return set(out)
    if item in ("label", "charge"):
        parts: Iterable[str] = split_items(value) if isinstance(value, str) else value
        return {k for k in (key_norm(p) for p in parts) if k}
    raise ValueError(f"모르는 항목 갈래 {item!r} — article | label | charge")


def f1(got: set[str], want: set[str]) -> float:
    """집합 F1 — 둘 다 비면 1, 한쪽만 비면 0."""
    if not got and not want:
        return 1.0
    if not got or not want:
        return 0.0
    tp = len(got & want)
    return 2 * tp / (len(got) + len(want))
