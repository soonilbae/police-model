"""어댑터 공통 — 정규화·원천 이스케이프·인라인 HTML·개정 꼬리표·방언 v1 조각 만들기.

모든 함수는 **순수 함수**다(파일·전역 상태 없음). 문서 하나를 만드는 동안 센 것은 `DocCtx` 에 쌓는다.

방언 v1(설계 §6.8, docs/tools/ingest.md §4.1): ATX 헤딩 `#`~`###`, 목록, GFM 표(셀 안 줄바꿈 금지),
코드 블록만. 원천의 줄바꿈은 문단 경계(빈 줄 하나)로 옮긴다. 원천 줄이 헤딩·코드 울타리·HTML 주석으로
읽힐 모양이면 줄머리에 역슬래시 하나를 붙인다. offset 단위는 코드포인트(= 파이썬 str 인덱스).
"""
from __future__ import annotations

import html.entities
import html.parser
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

RENDER_VERSION = "4"  # 4 = 계약 판 7(admrul VML·Office 태그 지움, 016 공백 접기 대조, 115 근거 공백 무시). 3 = 계약 판 5·6. 2 = 계약 판 4
DIALECT = "md-v1"


#: 계약 판 9(ingest.md §14.2 ⑤) — 렌더하지 않고 원천 문자열의 NFC 그대로 내는 어댑터(방언 raw, version "1"). hfdata.RAW_DOC_ADAPTERS 와 같은 목록
RAW_DOC_ADAPTERS = ("replay", "hf_sft_pairs", "json_records", "json_qa_records", "dialogue_records")   # json_records = 계약 판 14(ingest.md §19.2) — 문서 모양 셋 모두 방언 raw
RAW_DIALECT = "raw"
RAW_VERSION = "1"


def render_meta(adapter: str) -> dict[str, str]:
    if adapter in RAW_DOC_ADAPTERS:
        return {"dialect": RAW_DIALECT, "renderer": f"ingest.{adapter}", "version": RAW_VERSION}
    return {"dialect": DIALECT, "renderer": f"ingest.{adapter}", "version": RENDER_VERSION}


# ── 문서 하나를 만드는 동안의 기록 ─────────────────────────────────────────
@dataclass
class DocCtx:
    """문서 하나의 렌더 기록. `stats` 는 logs/render_stats.json 과 measures 의 재료."""

    stats: Counter = field(default_factory=Counter)
    nfc_classes: set[str] = field(default_factory=set)
    source_chars: int = 0
    tables: list[list[list[str]]] = field(default_factory=list)  # strip_inline_html 이 떼어 둔 GFM 표(행·칸)
    amend_tags: list[dict[str, str]] = field(default_factory=list)
    annex_table_fallback: bool = False
    amend_mode: str | None = None  # law·admrul = params.amend_tags, 판례 = None(꼬리표 규칙 없음)
    gfm_count: int = 0             # 이 문서에서 낸 GFM 표 수 — 표 칸 꼬리표 anchor `표<n>:<행>:<열>` 의 n


# ── 정규화 ────────────────────────────────────────────────────────────
def _is_cjk_compat(ch: str) -> bool:
    cp = ord(ch)
    return 0xF900 <= cp <= 0xFAFF or 0x2F800 <= cp <= 0x2FA1F


_NFD_SYLLABLE = re.compile("[\u1100-\u115f\ua960-\ua97f][\u1160-\u11a7\ud7b0-\ud7c6]")


def nfd_syllable_runs(s: str) -> int:
    """NFD(분해형) 한글 음절 = 초성(U+1100–115F·A960–A97F) 바로 뒤에 중성(U+1160–11A7·D7B0–D7C6)이 이어지는 연쇄의 수
    (계약 판 7 — ingest.md §11.6 항목 4·§12.10 4b). 단독 초성 글머리(줄머리 ᄋ 등)는 NFD 가 아니다 — NFC 도 그대로 둠."""
    return len(_NFD_SYLLABLE.findall(s))


def nfc_classes(s: str) -> set[str]:
    """NFC 가 바꾸는 글자의 부류 — `cjk_compat_ideograph`(U+F900–FAFF, U+2F800–2FA1F) / `other`."""
    out: set[str] = set()
    for ch in s:
        if unicodedata.normalize("NFC", ch) != ch:
            out.add("cjk_compat_ideograph" if _is_cjk_compat(ch) else "other")
    if not out and unicodedata.normalize("NFC", s) != s:
        out.add("other")  # 결합 순서 등 글자 하나로는 안 보이는 변화
    return out


def nfc(s: Any, ctx: DocCtx | None = None, *, count_source: bool = True) -> str:
    """제목·라벨 같은 짧은 원천 필드의 정규화 — clean 과 같은 순서(ctx 가 없으면 NFC 만, 기록 없음)."""
    if s is None:
        return ""
    if ctx is None:
        return unicodedata.normalize("NFC", str(s))
    return clean(s, ctx, count_source=count_source)


def nfc_class(classes: set[str]) -> str | None:
    """배타 분류(§2.6): 바뀐 글자가 전부 한자 호환 글자면 cjk_compat_ideograph, 하나라도 다른 글자가 섞이면 other."""
    if not classes:
        return None
    return "other" if "other" in classes else "cjk_compat_ideograph"


def deep_nfc(x: Any) -> Any:
    """metadata 의 모든 문자열을 NFC 로(types.toml text.nfc 가 metadata 까지 본다)."""
    if isinstance(x, str):
        return unicodedata.normalize("NFC", x)
    if isinstance(x, dict):
        return {deep_nfc(k): deep_nfc(v) for k, v in x.items()}
    if isinstance(x, list):
        return [deep_nfc(v) for v in x]
    return x


def texts(x: Any) -> list[str]:
    """문자열 또는 (중첩) 리스트로 오는 내용 필드를 줄 목록으로 편다(법제처 XML→JSON 변환의 모양)."""
    if x is None:
        return []
    if isinstance(x, str):
        return [x]
    if isinstance(x, list):
        return [t for i in x for t in texts(i)]
    return []


def as_list(x: Any) -> list:
    """단위가 하나면 객체로, 여럿이면 목록으로 오는 필드를 목록으로."""
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def scalar_fields(d: dict[str, Any]) -> dict[str, Any]:
    """`기본정보` 류의 스칼라 값. `{content, …코드}` 객체는 `<키>`=content, `<키>코드`=코드로 펼친다."""
    out: dict[str, Any] = {}
    for k, v in d.items():
        if isinstance(v, (str, int, float, bool)) or v is None:
            out[k] = v
        elif isinstance(v, dict) and "content" in v and all(
            isinstance(x, (str, int, float)) or x is None for x in v.values()
        ):
            out[k] = v.get("content")
            for kk, vv in v.items():
                if kk != "content":
                    out[kk if kk.startswith(k) else f"{k}{kk}"] = vv
    return out


# ── 정규화 1·2: CDATA 표지 제거 · HTML 엔티티 풀기 (docs/tools/ingest.md §4.1) ─────────────
_CDATA_RE = re.compile(r"<!\[CDATA\[|\]\]>")
_ENTITY_RE = re.compile(r"&(#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});")


def remove_cdata(s: str, ctx: DocCtx) -> str:
    """정규화 1 — `<![CDATA[`·`]]>` 표지만 지우고 안의 내용은 둔다(XML 파서의 일이 문자열로 새어 들어온 흔적)."""
    if "<![CDATA[" not in s and "]]>" not in s:
        return s
    n = len(_CDATA_RE.findall(s))
    ctx.stats["cdata_markers_removed"] += n
    return _CDATA_RE.sub("", s)


def unescape_once(s: str, ctx: DocCtx) -> str:
    """정규화 2 — HTML5 이름·숫자 엔티티를 **한 번** 푼다(`&amp;lt;` → `&lt;` 에서 멈춤, re.sub 은 한 번 훑는다).

    서로게이트(U+D800–DFFF)·0·범위 밖 숫자 참조와 모르는 이름은 풀지 않는다 — 그대로 두고
    dialect_foreign_syntax.html_entity 로 센다(v1 2026-08-31 ①: 쌍으로 U+F012B 사용자 정의 영역 — 풀면 뜻 없는 글자).
    """
    if "&" not in s:
        return s

    def sub(m: re.Match[str]) -> str:
        body = m.group(1)
        if body[0] == "#":
            cp = int(body[2:], 16) if body[1:2] in ("x", "X") else int(body[1:])
            if 0xD800 <= cp <= 0xDFFF or cp == 0 or cp > 0x10FFFF:
                return m.group(0)
            ctx.stats["html_entities_unescaped"] += 1
            return chr(cp)
        ch = html.entities.html5.get(body + ";")
        if ch is None:
            return m.group(0)
        ctx.stats["html_entities_unescaped"] += 1
        return ch

    return _ENTITY_RE.sub(sub, s)


# ── 인라인 HTML 조각 — 허용 목록 태그만 마크업으로 본다 ─────────────────────
# ★ ASCII 꺾쇠가 모두 태그는 아니다 — ㉠ 법령 본문의 `<NOTE>`·`<RW>` 는 영문 규격 인용, 한글 꺾쇠
#   (`<개정 …>`·`<과세표준>`)는 본문 표기다. 허용 목록 밖은 손대지 않는다(v1 inventory §3: 태그 제거
#   정규식이 본문 꺾쇠를 지워 16배 과소계상).
_IMG_PAIR = re.compile(r"<img\b[^<>]*>((?:(?!<img\b).)*?)</img\s*>", re.I | re.S)  # 안에 다른 <img 가 끼면 짝이 아님
_IMG_LONE = re.compile(r"<img\b[^<>]*/?>", re.I)
_ALT = re.compile(r"""\balt\s*=\s*(["'])(.*?)\1""", re.I | re.S)
_TABLE = re.compile(r"<table\b[^<>]*>.*?</table\s*>", re.I | re.S)
_BREAK_TAGS = re.compile(r"<\s*(?:br|/p|p)\b[^<>]*/?>", re.I)
_DROP_TAGS = re.compile(
    r"</?(?:span|font|b|i|u|sub|sup|strong|em|div|o:p|a|tbody|thead|tfoot|tr|td|th|col|colgroup"
    r"|center|table|caption|[vw]:[A-Za-z][\w.-]*)(?:\s[^<>]*)?/?>",   # [vw]:* = MS Word VML·Office 태그(계약 판 7, D2-0069 ⑫)
    re.I,
)
TABLE_SENTINEL = "\x00T{}\x00"
_SENTINEL_RE = re.compile("\x00T(\\d+)\x00")


class _RawRefParser(html.parser.HTMLParser):
    """엔티티·문자 참조를 **원천 글자 그대로** 돌려주는 바탕(풀기는 정규화 3 이 한 번만 한다).

    html.parser 는 `&D투자` 처럼 `;` 없는 참조도 handle_entityref("D") 로 넘긴다 — 그것을 `&D;` 로 다시 지으면 원천에 없던
    `;` 가 생긴다(2026-10-16 ㉠ 016 표 칸 「R&D투자」→「R&D;투자」). 그래서 조각 안 위치(getpos)로 원천 글자를 잘라 쓴다.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self._frag = ""
        self._starts = [0]

    def feed_fragment(self, frag: str) -> None:
        self._frag = frag
        self._starts = [0] + [m.end() for m in re.finditer("\n", frag)]
        self.feed(frag)
        self.close()

    def raw_endtag(self) -> str:
        """지금 닫는 태그의 원천 글자 그대로(`</X>`) — html.parser 는 이름을 소문자로만 넘긴다."""
        ln, col = self.getpos()
        a = self._starts[ln - 1] + col
        b = self._frag.find(">", a)
        return self._frag[a:b + 1] if b != -1 else self._frag[a:]

    def raw_ref(self, text: str) -> str:
        ln, col = self.getpos()
        a = self._starts[ln - 1] + col
        if self._frag[a:a + len(text)] == text:
            return text
        k = len(text) - 1  # 원천에 끝 `;` 가 없던 참조
        return self._frag[a:a + k] if self._frag[a:a + k] == text[:k] else text


#: 표 조각 안에서 마크업으로 보는 태그(§4.1 허용 목록 — 표·표 부속·서식·줄바꿈·그림). 이 밖의 `<…>`(본문 꺾쇠, 예 `<IEKC :국제관계 …>`)는
#: html.parser 가 태그로 읽어도 **본문 글자로 칸에 둔다** — 2026-10-16 ㉠ 016 표 칸에서 꺾쇠 안 글자가 사라지던 결함(독립 자가 잡음).
TABLE_MARKUP_TAGS = frozenset({
    "table", "tr", "td", "th", "tbody", "thead", "tfoot", "col", "colgroup", "caption", "br", "p", "img",
    "span", "font", "b", "i", "u", "sub", "sup", "strong", "em", "div", "o:p", "a", "center",
})


def is_markup(tag: str) -> bool:
    """표 조각 안에서 마크업(태그만 지움)인가 — 허용 목록 + MS Word VML·Office 네임스페이스 `v:*`·`w:*`(계약 판 7)."""
    return tag in TABLE_MARKUP_TAGS or tag.startswith(("v:", "w:"))


class _TableParser(_RawRefParser):
    """`<table>` 조각 하나 → 행·셀 목록. rowspan/colspan(병합)이 있으면 표시한다."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self.cell: list[str] | None = None
        self.merged = False
        self.depth = 0

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not is_markup(tag):
            if self.cell is not None:
                self.cell.append(self.get_starttag_text() or "")
            return
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not is_markup(tag):  # 본문 꺾쇠 — 글자로
            if self.cell is not None:
                self.cell.append(self.get_starttag_text() or "")
            return
        if tag == "table":
            self.depth += 1
            if self.depth > 1:
                self.merged = True  # 표 안의 표 — 격자로 옮길 수 없다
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
            self.cell.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if not is_markup(tag):
            if self.cell is not None:
                self.cell.append(self.raw_endtag())
            return
        if tag in ("td", "th") and self.cell is not None:
            self.rows[-1].append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "table":
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.cell is not None:
            self.cell.append(data)

    def handle_entityref(self, name: str) -> None:  # 원천 글자 그대로 — 풀기는 정규화 3(한 번)
        if self.cell is not None:
            self.cell.append(self.raw_ref(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if self.cell is not None:
            self.cell.append(self.raw_ref(f"&#{name};"))


def gfm_cell(s: str) -> str:
    """GFM 셀: 줄바꿈 금지, `|` 는 `\\|`."""
    return " ".join(s.split()).replace("|", "\\|")


def gfm_table(rows: list[list[str]]) -> list[str]:
    width = max(len(r) for r in rows)
    norm = [[gfm_cell(c) for c in r] + [""] * (width - len(r)) for r in rows]
    out = ["| " + " | ".join(norm[0]) + " |", "|" + "|".join([" --- "] * width) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in norm[1:]]
    return out


def html_table_to_md(fragment: str, ctx: DocCtx) -> tuple[str, bool]:
    """HTML 표 → (방언 조각, 표인가). 병합 셀·1열·1행이면 셀 글자를 줄로(열을 지어내지 않음)."""
    p = _TableParser()
    try:
        p.feed_fragment(fragment)
    except Exception:  # noqa: BLE001 — 깨진 조각은 글자만 건진다
        ctx.stats["html_table_parse_error"] += 1
        return " ".join(_DROP_TAGS.sub(" ", fragment).split()), False
    rows = [r for r in p.rows if any(c.strip() for c in r)]
    if not rows:
        ctx.stats["html_table_empty"] += 1
        return "", False
    width = max(len(r) for r in rows)
    if p.merged or width < 2 or len(rows) < 2:
        ctx.stats["html_table_as_lines"] += 1
        return table_text_lines(fragment), False
    ctx.stats["html_table_gfm"] += 1
    def cell(c: str) -> str:
        raw = " ".join(unescape_once(c, ctx).replace("\u00a0", " ").split())
        n = unicodedata.normalize("NFC", raw)
        if n != raw:  # 표 칸의 NFC 변화도 metadata.nfc·nfc_changed_* 에 든다(칸은 clean 의 NFC 단계 전에 떼어 둠)
            ctx.nfc_classes |= nfc_classes(raw)
        return n

    rows = [[cell(c) for c in r] for r in rows]
    ctx.tables.append(rows)
    return "", True


_TABLE_TAG = re.compile(r"<(/?)table\b[^<>]*>", re.I)


def table_spans(s: str) -> list[tuple[int, int]]:
    """균형 맞춘 최상위 `<table>…</table>` 구간들. 표 안의 표(㉠ admrul 서식)를 첫 `</table>` 에서 끊지 않는다.

    여닫음을 스택으로 짝짓는다. **짝 없는 여는·닫는 태그는 구간을 열지 않는다**(§4.1 정규화 2) — 그 태그는 뒤의
    `_DROP_TAGS` 가 태그만 지우고 뒤의 글자는 문단으로 남는다. 닫히지 않은 `<Table 00>` 을 「문자열 끝까지 표」로
    보면 뒤 문장이 칸 밖 글자로 버려졌다(계약 판 3 결함 A, ㉠ 행정규칙 2레코드).
    """
    pairs: list[tuple[int, int]] = []
    stack: list[int] = []
    for m in _TABLE_TAG.finditer(s):
        if not m.group(1):
            stack.append(m.start())
        elif stack:
            pairs.append((stack.pop(), m.end()))
        # 짝 없는 닫는 태그 — 구간 없음
    # 남은 stack = 짝 없는 여는 태그 — 구간 없음. 최상위 구간만(다른 짝 안에 든 짝은 그 구간의 일부)
    spans: list[tuple[int, int]] = []
    for a, b in sorted(pairs):
        if spans and a < spans[-1][1]:
            continue
        spans.append((a, b))
    return spans


class _TextParser(_RawRefParser):
    """표 조각의 글자를 문서 순서대로 전부 건진다(격자로 못 옮길 때). 행·문단 = 줄바꿈, 칸 = 공백."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not is_markup(tag):
            self.parts.append(self.get_starttag_text() or "")
            return
        self.handle_starttag(tag, attrs)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not is_markup(tag):  # 본문 꺾쇠 — 글자로
            self.parts.append(self.get_starttag_text() or "")
        elif tag in ("tr", "p", "br", "table", "div"):
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if not is_markup(tag):
            self.parts.append(self.raw_endtag())

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_entityref(self, name: str) -> None:
        self.parts.append(self.raw_ref(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        self.parts.append(self.raw_ref(f"&#{name};"))


def table_text_lines(fragment: str) -> str:
    p = _TextParser()
    p.feed_fragment(fragment)
    lines = [" ".join(ln.split()) for ln in "".join(p.parts).split("\n")]
    return "\n".join(ln for ln in lines if ln)


def strip_inline_html(s: str, ctx: DocCtx, *, flatten_tables: bool = False) -> str:
    """허용 목록 HTML 조각을 방언 v1 로. GFM 으로 옮긴 표는 자리표(TABLE_SENTINEL)로 남기고 ctx.tables 에.

    - `<img …>대체글자</img>` → 대체 글자(㉠ 법령 `영유아(<img …>幼兒</img>)`: 글꼴에 없는 글자를 그림으로
      주고 글자를 안에 담음). 비었으면 `[그림]`(설계 §6.8 「이미지는 [그림]」).
    - `<br>`·`<p>` → 줄바꿈, `span`·`font`·`o:p` 등 → 태그만 지움.
    """
    if "<" not in s:
        return s

    def table(m: re.Match[str]) -> str:
        if flatten_tables:  # metadata.src: GFM 표를 만들지 않고 칸 글자 줄로(§4.1 정규화 2)
            return "\n" + table_text_lines(m.group(0)) + "\n"
        md, is_table = html_table_to_md(m.group(0), ctx)
        if not is_table:
            return "\n" + md + "\n"
        return "\n" + TABLE_SENTINEL.format(len(ctx.tables) - 1) + "\n"

    if "<table" in s.lower():
        out, last = [], 0
        for a0, b0 in table_spans(s):
            out.append(s[last:a0])
            frag = s[a0:b0]
            if len(_TABLE_TAG.findall(frag)) > 2:  # 표 안의 표 — 격자로 옮기지 않고 글자를 순서대로 전부
                if not flatten_tables:
                    ctx.stats["html_table_nested_as_lines"] += 1
                out.append("\n" + table_text_lines(frag) + "\n")
            else:
                out.append(table(re.match(r"(?s).*", frag)))  # type: ignore[arg-type]
            last = b0
        out.append(s[last:])
        s = "".join(out)

    def placeholder(tag: str) -> str:
        m = _ALT.search(tag)
        alt = " ".join(m.group(2).split()) if m else ""
        ctx.stats["img_placeholder"] += 1
        return f"[그림: {alt}]" if alt else "[그림]"

    def img(m: re.Match[str]) -> str:
        inner = " ".join(m.group(1).split())
        if inner:
            ctx.stats["img_alt_text"] += 1
            return inner
        return placeholder(m.group(0)[: m.group(0).find(">") + 1])

    s = _IMG_PAIR.sub(img, s)

    def lone(m: re.Match[str]) -> str:
        return placeholder(m.group(0))

    s = _IMG_LONE.sub(lone, s)
    s = re.sub(r"</img\s*>", "", s, flags=re.I)
    s = _BREAK_TAGS.sub("\n", s)

    def drop(m: re.Match[str]) -> str:
        ctx.stats["html_tag_dropped"] += 1
        return ""

    return _DROP_TAGS.sub(drop, s)


def clean(s: Any, ctx: DocCtx, *, count_source: bool = True, html_fragments: bool = True,
          flatten_tables: bool = False) -> str:
    """원천 문자열 한 조각의 정규화(순서 고정): CDATA 표지 제거 → [허용 목록 HTML 조각] → HTML 엔티티 풀기 → NFC.

    ★ HTML 조각(`<img>`·`<table>` 등)은 엔티티보다 **먼저** 처리한다 — 먼저 풀면 `&lt;img&gt;` 라는 본문 글자가 태그가 된다.
    줄 단위 공백(정규화 4)은 문단·목록을 만들 때(paragraphs·list_item) 한다.
    """
    if s is None:
        return ""
    t = remove_cdata(str(s), ctx)
    if html_fragments:
        t = strip_inline_html(t, ctx, flatten_tables=flatten_tables)
    t = unescape_once(t, ctx)
    t = t.replace("\u00a0", " ")  # 정규화 4: 줄 바꿈 없는 공백 → 공백(&nbsp; 를 푼 것 포함)
    n = unicodedata.normalize("NFC", t)
    if n != t:
        ctx.nfc_classes |= nfc_classes(t)
        k = nfd_syllable_runs(t)
        if k:
            ctx.stats["nfd_syllable_runs"] += k
    if count_source:
        ctx.source_chars += len(n)
    return n


def norm_src(src: dict[str, Any], ctx: DocCtx) -> dict[str, Any]:
    """metadata.src 의 문자열 값에도 같은 정규화(§4.1: text 로 가는 것과 src 로 가는 것 모두에 같게) + 줄 단위 공백."""
    side = DocCtx()  # NFC 분류는 렌더에 들어간 텍스트 기준(§2.6)이라 src 의 변화는 metadata.nfc 에 넣지 않는다
    out: dict[str, Any] = {}
    for k, v in src.items():
        if isinstance(v, str):
            v = "\n".join(ln.strip() for ln in clean(v, side, count_source=False, flatten_tables=True).split("\n")).strip()
        out[k] = v
    for key in ("cdata_markers_removed", "html_entities_unescaped"):  # 정규화 1·2 의 수는 모든 원천 문자열에서 센다
        ctx.stats[key] += side.stats[key]
    return out


# ── 개정 꼬리표 (docs/tools/ingest.md §4.1) ─────────────────────────────
# 모양: `<`(선택 키워드) + 날짜·쉼표·공백 + `>`. 번호가 든 꺾쇠(`<제506호, 2021. 12. 20.>`)·본문 꺾쇠
# (`<별표1>`·`<과세표준>`)는 꼬리표가 아니다. 대괄호 안(`[종전 … 이동 <2023. 12. 26.>]`)의 꺾쇠는 건드리지 않는다.
_DATE = r"['‘’]?\s*(?:\d{4}|\d{2})\s*[.ㆍ·]\s*\d{1,2}\s*[.ㆍ·]\s*\d{1,2}\s*[.ㆍ·]?"
_KW = r"(?:전문개정|본조신설|타법개정|제목개정|일부개정|개정|신설|삭제)"
#: `<` + [키워드] + 날짜 + ((`,`|공백) + [키워드] + 날짜)* + `>` — 날짜 사이 쉼표 없이 공백만인 것도(㉠ admrul 2079900)
AMEND_TAG = re.compile(rf"<[ \t]*(?:{_KW}[ \t]*)?{_DATE}(?:[ \t]*,?[ \t]*(?:{_KW}[ \t]*)?{_DATE})*[ \t]*,?[ \t]*>")
_AMEND_WITH_SPACE = re.compile(r"[ \t]*(" + AMEND_TAG.pattern + ")")
_SQUARE_SPAN = re.compile(r"\[[^\[\]\n]*\]")


def split_amend_tags(s: str, anchor: str, ctx: DocCtx, mode: str) -> str:
    """본문의 개정 꼬리표를 떼어 ctx.amend_tags 에 `{anchor, tag}` 로 옮긴다(mode = metadata 일 때만).

    꼬리표와 그 **앞** 가로 공백만 지운다 — 줄 안의 다른 공백은 그대로 두고(§4.1 ④), 생긴 줄끝 공백만 턴다.
    """
    if mode != "metadata" or "<" not in s:
        return s
    protected = [(m.start(), m.end()) for m in _SQUARE_SPAN.finditer(s)]
    moved = False

    def sub(m: re.Match[str]) -> str:
        nonlocal moved
        tag_start = m.start(1)
        if any(a <= tag_start < b for a, b in protected):
            return m.group(0)
        ctx.amend_tags.append({"anchor": anchor, "tag": m.group(1), "kind": "inline_tag"})
        moved = True
        return ""

    out = _AMEND_WITH_SPACE.sub(sub, s)
    if moved:
        out = "\n".join(ln.rstrip() for ln in out.split("\n"))
    return out


def split_amend_self(s: str, ctx: DocCtx, mode: str | None) -> str:
    """편·장·절 줄과 조가 아닌 헤딩(별표 제목·부칙 머리): anchor = 꼬리표를 뺀 그 줄 글자(§4.1)."""
    if mode != "metadata" or "<" not in s:
        return s
    mark = len(ctx.amend_tags)
    out = split_amend_tags(s, "", ctx, mode)
    anchor = " ".join(out.split())
    for t in ctx.amend_tags[mark:]:
        t["anchor"] = anchor
    return out


def add_reference_field(ctx: DocCtx, anchor: str, tag: str) -> None:
    """법령 조문참고자료 — 원래 별도 필드라 amend_tags 값과 무관하게 언제나 metadata 로(kind = reference_field)."""
    ctx.amend_tags.append({"anchor": anchor, "tag": tag, "kind": "reference_field"})


def emit_table(rows: list[list[str]], ctx: DocCtx) -> list[str]:
    """GFM 표 하나를 낸다 — 칸마다 꼬리표를 anchor `표<n>:<행>:<열>`(n·행·열 0부터, 머리 행 = 0)로 뗀다."""
    n = ctx.gfm_count
    ctx.gfm_count += 1
    out = [[split_amend_tags(c, f"표{n}:{i}:{j}", ctx, ctx.amend_mode or "") for j, c in enumerate(r)]
           for i, r in enumerate(rows)]
    return gfm_table(out)


# ── 줄·문단·목록·코드 블록 ──────────────────────────────────────────────
# 구조로 읽힐 모양(§4.1 무력화, 닫힌 목록): ATX 헤딩 · 울타리 · setext 밑줄/수평선 · 표 구분 줄의 줄머리 `|` · 줄 어디서든 `<!--`
_ESCAPE_HEAD = re.compile(
    r"^(#{1,6}(?:[ \t]|$)"                                   # ATX 헤딩
    r"|```|~~~"                                               # 울타리
    r"|=+$|-+$"                                               # setext 밑줄(1개부터 — 목록 이어 쓰기 줄 자리에서도)
    r"|(?:\*[ \t]*){3,}$|(?:_[ \t]*){3,}$|(?:-[ \t]*){3,}$"  # 수평선(한 종류만 3개 이상)
    r"|\|(?:\s*:?-+:?\s*\|)+\s*$)"                            # 표 구분 줄의 줄머리 |
)
_FOREIGN = (
    ("emphasis", re.compile(r"\*\*|__|(?<![*\w])\*[^\s*][^*]*\*(?![*\w])")),
    ("link", re.compile(r"\]\(|<https?://|https?://")),
    ("image", re.compile(r"!\[")),
    ("footnote_ref", re.compile(r"\[\^")),
    ("inline_code", re.compile(r"`")),
    ("blockquote", re.compile(r"^>")),
    ("html_tag", re.compile(r"</?[A-Za-z][A-Za-z0-9:-]*(?:\s[^<>]*)?/?>")),
    ("html_entity", re.compile(r"&(?:#[0-9]+|#[xX][0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);")),
    ("cdata_marker", re.compile(r"<!\[CDATA\[|\]\]>")),
    ("pipe_line", re.compile(r"^\|")),
)
FOREIGN_KEYS = tuple(k for k, _ in _FOREIGN)


def count_foreign(ln: str, ctx: DocCtx) -> None:
    """허용 외 문법 모양을 센다(고치지 않음 — 서식 밑줄 같은 원문 보존, §4.1)."""
    for name, rx in _FOREIGN:
        if rx.search(ln):
            ctx.stats[f"foreign:{name}"] += 1


def source_line(ln: str, ctx: DocCtx) -> str:
    """원천 줄 하나(앞뒤 공백 제거 후)를 방언 안에 둔다 — 헤딩·울타리·HTML 주석 모양이면 역슬래시."""
    count_foreign(ln, ctx)
    if "<!--" in ln:  # 줄 어디서든 HTML 주석 모양 → `<\!--`
        ctx.stats["escaped_lines"] += 1
        ln = ln.replace("<!--", "<\\!--")
    if _ESCAPE_HEAD.match(ln):
        ctx.stats["escaped_lines"] += 1
        return "\\" + ln
    return ln


def _lines(s: str) -> list[str]:
    return [ln.strip() for ln in s.replace("\r\n", "\n").replace("\r", "\n").split("\n")]


def paragraphs(s: str, ctx: DocCtx) -> str:
    """원천 문자열 → 문단들. 원천 줄바꿈 = 문단 경계(빈 줄 하나), 빈 줄은 접는다. 자리표 표는 표 블록으로."""
    out: list[str] = []
    for ln in _lines(s):
        if not ln:
            continue
        m = _SENTINEL_RE.fullmatch(ln)
        if m:
            out.append("\n".join(emit_table(ctx.tables[int(m.group(1))], ctx)))
            continue
        out.append(source_line(ln, ctx))
    return "\n\n".join(out)


def trim_blank(s: str) -> str:
    """앞뒤의 빈 줄(공백만 있는 줄 포함)과 끝 공백만 지운다 — 첫 줄의 줄머리 공백은 남긴다(괘선 줄 판정이 쓰므로)."""
    lines = s.replace("\r\n", "\n").split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines).rstrip()


def head(s: str) -> str:
    """헤딩 한 줄 — 줄마다 앞뒤 공백을 털고 줄을 공백 하나로 잇는다(줄 안 공백은 그대로, §4.1 ④). `<!--` 는 무력화."""
    t = " ".join(ln.strip() for ln in s.replace("\x00", " ").split("\n") if ln.strip())
    return t.replace("<!--", "<\\!--")


def fold_blanks(s: str) -> str:
    """코드 블록 안 — 줄 사이 연속 빈 줄만 하나로, 줄 안 공백(열 위치)은 보존(v1 _xp_fold_blanks)."""
    out: list[str] = []
    blank = 0
    for ln in s.replace("\r\n", "\n").split("\n"):
        ln = ln.rstrip()
        if ln.strip():
            blank = 0
            out.append(ln)
        else:
            blank += 1
            if blank == 1 and out:
                out.append("")
    while out and not out[-1]:
        out.pop()
    return "\n".join(out)


def fence(body: str, info: str = "text") -> str:
    """코드 블록. 울타리는 본문 최장 백틱 연속 + 1(최소 3) — 본문이 울타리를 깨지 못하게."""
    longest = max((len(m.group(0)) for m in re.finditer(r"`+", body)), default=0)
    f = "`" * max(3, longest + 1)
    return f"{f}{info}\n{body}\n{f}"


def has_body(text: str) -> bool:
    """헤딩 줄을 뺀 본문이 있나(§5 empty_body 의 「렌더 결과에서 헤딩 줄을 뺀 본문」)."""
    return any(ln.strip() and not re.match(r"^#{1,6}\s", ln) for ln in text.split("\n"))


def join_blocks(blocks: list[str]) -> str:
    return "\n\n".join(b for b in blocks if b)


@dataclass
class DocOut:
    """어댑터가 내는 문서 하나. register 가 raw_file_id·triage(dup_group 등)를 채워 text_jsonl 줄로 만든다."""

    id: str
    doc_kind: str
    text: str
    src: dict[str, Any]
    ctx: DocCtx
    is_main: bool = False
    has_amend: bool = False          # metadata.amend_tags 를 싣는 어댑터인가(law·admrul)
    exclude_reason: str | None = None
    flags: list[str] = field(default_factory=list)
    body_text: str = ""              # 제목 줄을 뺀 본문 — dup_group 의 재료
    merge: dict[str, Any] = field(default_factory=dict)  # 전역 판정용(행정규칙 판 등)
    doc_role: str = "corpus"         # metadata.doc_role(계약 판 5): corpus | qa_context — 배정 규칙 ingest.md §2.3
    render: dict[str, str] | None = None   # 문서마다 방언이 다른 어댑터(bench_items — 열 하나 raw·둘 이상 md-v1, 판 13 §18.3 ⑦)의 metadata.render. None 이면 render_meta(어댑터)
