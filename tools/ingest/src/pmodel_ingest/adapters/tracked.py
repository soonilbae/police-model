# ruff: noqa: N812 — C = common 관례
"""위치 대응표가 붙은 렌더 — QA 지문 오프셋 재계산(docs/tools/ingest.md §4.5 ②·③).

QA 의 스팬·근거 오프셋은 원천 문자열 S 기준인데 지문 문서의 `text` 는 §4.1 정규화·NFC·방언 v1 렌더를 거친다.
여기서는 `common.clean` → `common.paragraphs` 와 **같은 규칙**을 글자마다 원천 위치를 들고 다시 따라가 (text, pos) 를 낸다.
pos[i] = 출력 i 번째 코드포인트의 S 안 위치, 렌더러가 넣은 글자(헤딩 `#`·표 구분자 `|`·역슬래시·넣은 줄바꿈)는 None,
NFC 로 합쳐진 글자는 묶음의 첫 위치.

★ 문서 text 의 정본은 언제나 `common` 의 렌더 결과다. 이 모듈의 출력이 그것과 한 글자라도 다르면 위치 대응표를 쓰지
  않고(None) 오프셋은 ③ 다시 찾기로만 옮긴다 — 위치 대응은 가속기이지 text 를 정하는 길이 아니다(register·postcheck 가 같은
  함수로 같은 판정). 그래서 이 모듈은 측정값(ctx.stats)을 세지 않는다.
"""
from __future__ import annotations

import bisect
import html.entities
import html.parser
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

from . import common as C

Pos = int | None


@dataclass
class T:
    """글자열 + 글자마다의 원천 위치."""

    s: str
    p: list[Pos]

    @staticmethod
    def of(s: str, base: int = 0) -> T:
        return T(s, list(range(base, base + len(s))))

    @staticmethod
    def lit(s: str) -> T:
        return T(s, [None] * len(s))

    def __add__(self, o: T) -> T:
        return T(self.s + o.s, self.p + o.p)

    def cut(self, a: int, b: int) -> T:
        return T(self.s[a:b], self.p[a:b])


def tjoin(parts: list[T], sep: str = "") -> T:
    s: list[str] = []
    p: list[Pos] = []
    for i, x in enumerate(parts):
        if i and sep:
            s.append(sep)
            p.extend([None] * len(sep))
        s.append(x.s)
        p.extend(x.p)
    return T("".join(s), p)


def tsub(t: T, rx: re.Pattern[str], fn: Callable[[re.Match[str], T], T]) -> T:
    """정규식 치환 — fn(match, 그 구간의 T) 가 바꿀 T 를 돌려준다."""
    out: list[T] = []
    last = 0
    for m in rx.finditer(t.s):
        out.append(t.cut(last, m.start()))
        out.append(fn(m, t.cut(m.start(), m.end())))
        last = m.end()
    if not out:
        return t
    out.append(t.cut(last, len(t.s)))
    return tjoin(out)


def tsplit_ws(t: T) -> list[T]:
    """str.split() 과 같은 공백 가르기."""
    return [t.cut(m.start(), m.end()) for m in re.finditer(r"\S+", t.s)]


def tcollapse(t: T) -> T:
    """" ".join(s.split()) — 넣은 공백은 원천 위치 없음."""
    return tjoin(tsplit_ws(t), " ")


def tstrip(t: T) -> T:
    a, b = 0, len(t.s)
    while a < b and t.s[a].isspace():
        a += 1
    while b > a and t.s[b - 1].isspace():
        b -= 1
    return t.cut(a, b)


def tnfc(t: T) -> T:
    """NFC — 정규화 묶음(합쳐질 수 있는 글자 무리)마다 바꾸고, 바뀐 묶음의 출력 글자는 묶음의 첫 위치."""
    if unicodedata.is_normalized("NFC", t.s):
        return t
    out_s: list[str] = []
    out_p: list[Pos] = []
    seg_start = 0
    n = len(t.s)
    i = 1

    def flush(a: int, b: int) -> None:
        seg = t.s[a:b]
        norm = unicodedata.normalize("NFC", seg)
        out_s.append(norm)
        if norm == seg:
            out_p.extend(t.p[a:b])
        else:
            first = next((x for x in t.p[a:b] if x is not None), None)
            out_p.extend([first] * len(norm))

    while i <= n:
        if i == n:
            flush(seg_start, n)
            break
        seg = t.s[seg_start:i]
        ch = t.s[i]
        if unicodedata.combining(ch) == 0 and unicodedata.normalize("NFC", seg + ch) == \
                unicodedata.normalize("NFC", seg) + unicodedata.normalize("NFC", ch):
            flush(seg_start, i)
            seg_start = i
        i += 1
    res = T("".join(out_s), out_p)
    if res.s != unicodedata.normalize("NFC", t.s):  # 묶음 가르기가 틀린 드문 경우 — 통째로 한 묶음
        norm = unicodedata.normalize("NFC", t.s)
        first = next((x for x in t.p if x is not None), None)
        return T(norm, [first] * len(norm))
    return res


# ── 정규화 1·3·4 ─────────────────────────────────────────────────────────
def tremove_cdata(t: T) -> T:
    if "<![CDATA[" not in t.s and "]]>" not in t.s:
        return t
    return tsub(t, C._CDATA_RE, lambda m, x: T.lit(""))


def tunescape_once(t: T) -> T:
    if "&" not in t.s:
        return t

    def sub(m: re.Match[str], x: T) -> T:
        body = m.group(1)
        if body[0] == "#":
            cp = int(body[2:], 16) if body[1:2] in ("x", "X") else int(body[1:])
            if 0xD800 <= cp <= 0xDFFF or cp == 0 or cp > 0x10FFFF:
                return x
            return T(chr(cp), [x.p[0]])
        ch = html.entities.html5.get(body + ";")
        if ch is None:
            return x
        return T(ch, [x.p[0]] * len(ch))

    return tsub(t, C._ENTITY_RE, sub)


def tnbsp(t: T) -> T:
    return T(t.s.replace(" ", " "), t.p) if " " in t.s else t


# ── 표 조각 파서(common._TableParser·_TextParser 와 같은 규칙, 글자마다 위치) ─────────────
class _Base(html.parser.HTMLParser):
    def __init__(self, frag: T) -> None:
        super().__init__(convert_charrefs=False)
        self.frag = frag
        self.line_starts = [0] + [m.end() for m in re.finditer("\n", frag.s)]

    def here(self) -> int:
        ln, col = self.getpos()
        return self.line_starts[ln - 1] + col

    def data_t(self, data: str) -> T:
        a = self.here()
        if self.frag.s[a:a + len(data)] == data:
            return self.frag.cut(a, a + len(data))
        return T.lit(data)

    def raw_start_t(self) -> T:
        raw = self.get_starttag_text() or ""
        a = self.here()
        return self.frag.cut(a, a + len(raw)) if self.frag.s[a:a + len(raw)] == raw else T.lit(raw)

    def raw_end_t(self) -> T:
        a = self.here()
        b = self.frag.s.find(">", a)
        return self.frag.cut(a, b + 1 if b != -1 else len(self.frag.s))

    def ref_t(self, text: str) -> T:
        """`&name;`·`&#n;` 를 원문 글자로(원천에 `;` 가 없었으면 그 `;` 는 위치 없음)."""
        a = self.here()
        src = self.frag.s[a:a + len(text)]
        if src == text:
            return self.frag.cut(a, a + len(text))
        k = len(text) - 1  # 원천에 끝 `;` 가 없던 참조 — common._RawRefParser 와 같게 원천 글자만
        if self.frag.s[a:a + k] == text[:k]:
            return self.frag.cut(a, a + k)
        return T.lit(text)


class _TTable(_Base):
    def __init__(self, frag: T) -> None:
        super().__init__(frag)
        self.rows: list[list[T]] = []
        self.cell: list[T] | None = None
        self.merged = False
        self.depth = 0

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not C.is_markup(tag):
            if self.cell is not None:
                self.cell.append(self.raw_start_t())
            return
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not C.is_markup(tag):
            if self.cell is not None:
                self.cell.append(self.raw_start_t())
            return
        if tag == "table":
            self.depth += 1
            if self.depth > 1:
                self.merged = True
        elif tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            if not self.rows:
                self.rows.append([])
            self.cell = []
            for k, v in attrs:
                if k in ("rowspan", "colspan") and v and v.strip() not in ("", "1"):
                    self.merged = True
        elif tag == "br" and self.cell is not None:
            self.cell.append(T.lit(" "))

    def handle_endtag(self, tag: str) -> None:
        if not C.is_markup(tag):
            if self.cell is not None:
                self.cell.append(self.raw_end_t())
            return
        if tag in ("td", "th") and self.cell is not None:
            self.rows[-1].append(tcollapse(tjoin(self.cell)))
            self.cell = None
        elif tag == "table":
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.cell is not None:
            self.cell.append(self.data_t(data))

    def handle_entityref(self, name: str) -> None:
        if self.cell is not None:
            self.cell.append(self.ref_t(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if self.cell is not None:
            self.cell.append(self.ref_t(f"&#{name};"))


class _TText(_Base):
    def __init__(self, frag: T) -> None:
        super().__init__(frag)
        self.parts: list[T] = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not C.is_markup(tag):
            self.parts.append(self.raw_start_t())
            return
        self.handle_starttag(tag, attrs)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not C.is_markup(tag):
            self.parts.append(self.raw_start_t())
        elif tag in ("tr", "p", "br", "table", "div"):
            self.parts.append(T.lit("\n"))
        elif tag in ("td", "th"):
            self.parts.append(T.lit(" "))

    def handle_endtag(self, tag: str) -> None:
        if not C.is_markup(tag):
            self.parts.append(self.raw_end_t())

    def handle_data(self, data: str) -> None:
        self.parts.append(self.data_t(data))

    def handle_entityref(self, name: str) -> None:
        self.parts.append(self.ref_t(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        self.parts.append(self.ref_t(f"&#{name};"))


def ttable_text_lines(frag: T) -> T:
    p = _TText(frag)
    p.feed(frag.s)
    p.close()
    whole = tjoin(p.parts)
    lines: list[T] = []
    last = 0
    for m in re.finditer("\n", whole.s + "\n"):
        lines.append(tcollapse(whole.cut(last, m.start())))
        last = m.end()
    return tjoin([ln for ln in lines if ln.s], "\n")


def thtml_table(frag: T, tables: list[list[list[T]]]) -> tuple[T, bool]:
    p = _TTable(frag)
    try:
        p.feed(frag.s)
        p.close()
    except Exception:  # noqa: BLE001 — common 과 같은 분기(그 경우 text 가 다르면 대응표를 버림)
        return tcollapse(tsub(frag, C._DROP_TAGS, lambda m, x: T.lit(" "))), False
    rows = [r for r in p.rows if any(c.s.strip() for c in r)]
    if not rows:
        return T.lit(""), False
    width = max(len(r) for r in rows)
    if p.merged or width < 2 or len(rows) < 2:
        return ttable_text_lines(frag), False
    rows = [[tnfc(tcollapse(tnbsp(tunescape_once(c)))) for c in r] for r in rows]
    tables.append(rows)
    return T.lit(""), True


def tstrip_inline_html(t: T, tables: list[list[list[T]]]) -> T:
    if "<" not in t.s:
        return t
    if "<table" in t.s.lower():
        out: list[T] = []
        last = 0
        for a0, b0 in C.table_spans(t.s):
            out.append(t.cut(last, a0))
            frag = t.cut(a0, b0)
            if len(C._TABLE_TAG.findall(frag.s)) > 2:
                out.append(T.lit("\n") + ttable_text_lines(frag) + T.lit("\n"))
            else:
                md, is_table = thtml_table(frag, tables)
                if is_table:
                    out.append(T.lit("\n" + C.TABLE_SENTINEL.format(len(tables) - 1) + "\n"))
                else:
                    out.append(T.lit("\n") + md + T.lit("\n"))
            last = b0
        out.append(t.cut(last, len(t.s)))
        t = tjoin(out)

    def placeholder(tag: str) -> T:
        m = C._ALT.search(tag)
        alt = " ".join(m.group(2).split()) if m else ""
        return T.lit(f"[그림: {alt}]" if alt else "[그림]")

    def img(m: re.Match[str], x: T) -> T:
        a, b = m.start(1) - m.start(), m.end(1) - m.start()
        inner = tcollapse(x.cut(a, b))
        if inner.s:
            return inner
        return placeholder(m.group(0)[: m.group(0).find(">") + 1])

    t = tsub(t, C._IMG_PAIR, img)
    t = tsub(t, C._IMG_LONE, lambda m, x: placeholder(m.group(0)))
    t = tsub(t, re.compile(r"</img\s*>", re.I), lambda m, x: T.lit(""))
    t = tsub(t, C._BREAK_TAGS, lambda m, x: T.lit("\n"))
    return tsub(t, C._DROP_TAGS, lambda m, x: T.lit(""))


def tgfm_table(rows: list[list[T]]) -> T:
    width = max(len(r) for r in rows)

    def cell(c: T) -> T:
        c = tcollapse(c)
        return tsub(c, re.compile(r"\|"), lambda m, x: T.lit("\\") + x)

    norm = [[cell(c) for c in r] + [T.lit("")] * (width - len(r)) for r in rows]

    def row(r: list[T]) -> T:
        return T.lit("| ") + tjoin(r, " | ") + T.lit(" |")

    lines = [row(norm[0]), T.lit("|" + "|".join([" --- "] * width) + "|")] + [row(r) for r in norm[1:]]
    return tjoin(lines, "\n")


def tsource_line(ln: T) -> T:
    if "<!--" in ln.s:
        ln = tsub(ln, re.compile("<!--"), lambda m, x: x.cut(0, 1) + T.lit("\\") + x.cut(1, 4))
    if C._ESCAPE_HEAD.match(ln.s):
        return T.lit("\\") + ln
    return ln


def tparagraphs(t: T, tables: list[list[list[T]]]) -> T:
    t = tsub(t, re.compile(r"\r\n|\r"), lambda m, x: T.lit("\n"))
    out: list[T] = []
    last = 0
    for m in re.finditer("\n", t.s + "\n"):
        ln = tstrip(t.cut(last, min(m.start(), len(t.s))))
        last = m.end()
        if not ln.s:
            continue
        mm = C._SENTINEL_RE.fullmatch(ln.s)
        if mm:
            out.append(tgfm_table(tables[int(mm.group(1))]))
            continue
        out.append(tsource_line(ln))
    return tjoin(out, "\n\n")


def render_tracked(src: str) -> T:
    """원천 문자열 하나 → `common.paragraphs(common.clean(src))` 와 같은 글자열 + 원천 위치(같지 않을 수 있음 — 호출자가 대조)."""
    t = T.of(src)
    t = tremove_cdata(t)
    tables: list[list[list[T]]] = []
    t = tstrip_inline_html(t, tables)
    t = tunescape_once(t)
    t = tnbsp(t)
    t = tnfc(t)
    return tparagraphs(t, tables)


# ── 오프셋 재계산(§4.5 ①~④) ───────────────────────────────────────────────
@dataclass
class Located:
    start: int | None
    end: int | None
    method: str | None          # mapped | searched | None(못 찾음)
    source_invalid: bool        # ① 원천 오프셋이 원천 문자열에서 이미 맞지 않음(원천 오프셋이 있을 때만)


class PosIndex:
    """위치 대응표의 역색인 — 원천 위치 구간 → 출력 위치들(문서마다 한 번 짓고 문항마다 씀)."""

    def __init__(self, pos: list[Pos]) -> None:
        pairs = sorted((x, i) for i, x in enumerate(pos) if x is not None)
        self.keys = [x for x, _ in pairs]
        self.idx = [i for _, i in pairs]
        self.pos = pos

    def out_range(self, s: int, e: int) -> tuple[int, int] | None:
        a = bisect.bisect_left(self.keys, s)
        b = bisect.bisect_left(self.keys, e)
        if a >= b:
            return None
        sel = self.idx[a:b]
        return min(sel), max(sel) + 1

    def src_at(self, i: int, n: int) -> int | None:
        for k in range(i, min(i + n, len(self.pos))):
            if self.pos[k] is not None:
                return self.pos[k]
        return None


def occurrences(text: str, want: str) -> list[int]:
    out: list[int] = []
    i = text.find(want)
    while i != -1:
        out.append(i)
        i = text.find(want, i + 1)
    return out


_BR = re.compile(r"<\s*br\s*/?\s*>", re.I)


def _ws_pattern(want: str, ws: str) -> re.Pattern[str] | None:
    """공백 접기(fold — 연속 공백·줄바꿈·`<br>` 를 공백 하나로 본 비교: 낱말 사이 공백 한 칸 이상) / 공백 무시(ignore — 글자 사이
    공백이 있든 없든) 대조의 정규식. 낱말·글자는 그대로(가운뎃점 등 글자 동일시는 하지 않음 — D2-0069 ⑭)."""
    if ws == "fold":
        toks = _BR.sub(" ", want).split()
        return re.compile(r"\s+".join(map(re.escape, toks))) if toks else None
    chars = [c for c in _BR.sub(" ", want) if not c.isspace()]
    return re.compile(r"\s*".join(map(re.escape, chars))) if chars else None


def _ws_occurrences(text: str, pat: re.Pattern[str]) -> list[tuple[int, int]]:
    """겹침 포함 모든 출현(시작마다 가장 긴 일치) — 시작 글자가 공백이 아닌 자리만."""
    out: list[tuple[int, int]] = []
    pos = 0
    while True:
        m = pat.search(text, pos)
        if m is None:
            return out
        out.append((m.start(), m.end()))
        pos = m.start() + 1


def relocate(src: str | None, s: int | None, target: str, text: str, index: PosIndex | None, *, ws: str = "exact"
             ) -> Located:
    """원천 답·발췌 문자열 target(원천 그대로)을 렌더 text 로 옮긴다(§4.5).

    ① 원천 검증: src[s:s+len(target)] == target  ② 위치 대응(대응표가 있고 ① 이 맞을 때) — 원천 위치가 [s, s+len) 에 드는 출력
    위치의 최소 ~ 최대+1, text[a:b] == 정규화(target) 이면 mapped  ③ 다시 찾기 — text 에서 정규화(target) 의 모든 출현(겹침 포함) 중
    시작의 원천 위치가 s 에 가장 가까운 것(같으면 앞의 것). 원천 오프셋이 없거나 대응표가 없으면 첫 출현  ④ 출현 없음 → 못 찾음.
    계약 판 7(D2-0069 ⑬⑭): ws = "fold"(016 답·근거 — 공백 접기) · "ignore"(115 근거 — 공백 무시) 면 ②·③ 의 「같음」을 그
    비교로 보고, 찾은 자리는 렌더 text 의 그 구간(span.text = 그 구간 글자 — 원천 값은 metadata.src, D2-0113 ②). 순서는 원천
    오프셋 자리가 먼저: ② 정확 → ② 앞뒤 공백 뗀 구간의 fold/ignore 전체 일치 → ③ 정확 출현 → (없으면) ③ fold/ignore 출현. 그래서
    원천 자리의 공백 접기 일치가 다른 자리의 정확 일치보다 앞선다. 정규화 = target_like_render(렌더와 같은 엔티티 풀기·NBSP·NFC —
    D2-0113 ③), 그것으로 ②·③ 을 다 해도 못 찾으면 NFC(target) 로 한 번 더."""
    invalid = valid = False
    if s is not None and src is not None:
        valid = isinstance(s, int) and not isinstance(s, bool) and s >= 0 and src[s:s + len(target)] == target
        invalid = not valid
    raw = unicodedata.normalize("NFC", target)
    want = target_like_render(target)
    loc = Located(None, None, None, invalid)
    for w in dict.fromkeys((want, raw)):   # 렌더와 같은 엔티티 풀기·정규화가 먼저(D2-0113 ③), 못 찾으면 원천 글자 그대로
        if w:
            loc = _relocate(s, target, w, text, index, ws=ws, valid=valid, invalid=invalid)
            if loc.method:
                return loc
    return loc


def target_like_render(target: str) -> str:
    """답·근거 문자열에 렌더와 같은 글자 정규화(엔티티 한 번 풀기·NBSP → 공백·NFC)를 적용 — 태그·줄 규칙은 적용하지 않음."""
    return tnfc(tnbsp(tunescape_once(T.of(target)))).s


def _relocate(s: int | None, target: str, want: str, text: str, index: PosIndex | None, *, ws: str, valid: bool,
              invalid: bool) -> Located:
    pat = _ws_pattern(want, ws) if ws != "exact" else None
    if valid and index is not None:
        r = index.out_range(s, s + len(target))  # type: ignore[operator]
        if r is not None and text[r[0]:r[1]] == want:
            return Located(r[0], r[1], "mapped", invalid)
        if r is not None and pat is not None:
            seg = text[r[0]:r[1]]
            a0, b0 = r[0] + len(seg) - len(seg.lstrip()), r[1] - (len(seg) - len(seg.rstrip()))
            if a0 < b0 and pat.fullmatch(text, a0, b0):
                return Located(a0, b0, "mapped", invalid)
    spans = [(i, i + len(want)) for i in occurrences(text, want)]
    if not spans and pat is not None:
        spans = _ws_occurrences(text, pat)
    if not spans:
        return Located(None, None, None, invalid)
    if s is None or index is None or isinstance(s, bool) or not isinstance(s, int):
        a, b = spans[0]
    else:
        def dist(ab: tuple[int, int]) -> float:
            x = index.src_at(ab[0], ab[1] - ab[0])
            return abs(x - s) if x is not None else float("inf")
        a, b = min(spans, key=lambda ab: (dist(ab), ab[0]))
    return Located(a, b, "searched", invalid)
