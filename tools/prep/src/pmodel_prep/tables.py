# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 모듈 한 글자 별칭·필요한 자리의 늦은 import·사람용 출력
"""대응표 파일 읽기·검사(docs/tools/prep.md §17.3.1) — 파일 경로·sha256 은 파라미터(`tables.<이름>.{path, sha256}`), 내용은 선언.

코드에는 원천 이름도 글자 목록도 없다: 모든 글자 대응은 이 파일들에서 읽는다. 해시가 실행 키에 들어가므로 표를 고치면
그 표를 쓰는 정제 실행이 다시 돈다. 파일이 없거나·해시가 다르거나·`sha256: null` 이거나·형식이 틀리면 모두 `table_file_invalid`
(까닭 문구가 넷을 가름 — 호출자가 그 문구를 오류 메시지에 싣는다).

공통 형식: UTF-8·LF, `#` 주석, `.tsv` 는 첫 비주석 줄이 머리, 글자는 `U+XXXX`(여러 글자 = 공백으로 이음, 범위 = `U+XXXX..U+YYYY`),
`from` 은 코드포인트 오름차순·겹침 없음.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CHAR_MAP_CLASSES = ("fullwidth", "bracket", "middle_dot", "space", "compat_symbol", "other")
PUA_MEANINGS = (
    "bullet",
    "quote_open",
    "quote_close",
    "ligature",
    "formula",
    "decoration",
    "unknown",
)
MASK_KINDS = (
    "NAME",
    "PHONE",
    "ADDRESS",
    "DATE",
    "CHARGE",
    "PASSWORD",
    "NUMBER",
    "UNK",
    "delete",
    "keep",
)
MASK_FORMS = {
    "PHONE": ("mobile", "landline"),
    "ADDRESS": ("region", "email", "url"),
    "DATE": ("date", "birth"),
    "NUMBER": ("plain", "card", "account", "resreg"),
}
SYMBOL_CATEGORIES = ("math", "clause_number", "quote_bracket", "mask_symbol", "unit", "currency")
_CP = re.compile(r"^U\+([0-9A-F]{4,6})$")
_HEX_SHA = re.compile(r"^sha256:[0-9a-f]{64}$")


class TableError(Exception):
    """`reason` ∈ missing · digest · null · format — `table_file_invalid` 의 까닭 넷."""

    def __init__(self, name: str, reason: str, detail: str) -> None:
        super().__init__(f"{name}: {detail}")
        self.name, self.reason, self.detail = name, reason, detail


def file_sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def parse_cp(tok: str) -> int:
    m = _CP.match(tok)
    if not m:
        raise ValueError(f"글자는 U+XXXX 꼴이어야 함: {tok!r}")
    cp = int(m.group(1), 16)
    if cp > 0x10FFFF:
        raise ValueError(f"코드포인트 범위 밖: {tok!r}")
    return cp


def parse_seq(cell: str) -> str:
    cell = cell.strip()
    return "".join(chr(parse_cp(t)) for t in cell.split()) if cell else ""


def parse_range(cell: str) -> tuple[int, int]:
    cell = cell.strip()
    if ".." in cell:
        a, b = cell.split("..", 1)
        lo, hi = parse_cp(a.strip()), parse_cp(b.strip())
    else:
        lo = hi = parse_cp(cell)
    if lo > hi:
        raise ValueError(f"범위가 거꾸로: {cell!r}")
    return lo, hi


def _lines(path: Path) -> list[tuple[int, str]]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ValueError(f"UTF-8 이 아님: {e}") from e
    if "\r" in text:
        raise ValueError("줄바꿈이 LF 가 아님(CR 있음)")
    out = []
    for i, ln in enumerate(text.split("\n"), 1):
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        out.append((i, ln))
    return out


def read_tsv(
    path: Path, columns: tuple[str, ...], optional: tuple[str, ...] = ()
) -> list[tuple[int, dict[str, str]]]:
    rows = _lines(path)
    if not rows:
        raise ValueError("머리 줄이 없음")
    head = rows[0][1].split("\t")
    missing = [c for c in columns if c not in head]
    if missing:
        raise ValueError(f"줄 {rows[0][0]}: 머리에 열 {missing} 이(가) 없음(머리 = {head})")
    unknown = [c for c in head if c not in columns and c not in optional]
    if unknown:
        raise ValueError(f"줄 {rows[0][0]}: 모르는 열 {unknown}")
    out = []
    for n, ln in rows[1:]:
        cells = ln.split("\t")
        if len(cells) != len(head):
            raise ValueError(f"줄 {n}: 칸 수 {len(cells)} ≠ 머리 {len(head)}")
        out.append((n, dict(zip(head, cells, strict=True))))
    return out


def read_list(path: Path) -> list[tuple[int, str]]:
    return [(n, ln.strip()) for n, ln in _lines(path)]


def _ascending(cps: list[tuple[int, int, int]], what: str) -> None:
    """(줄, lo, hi) 가 오름차순·겹침 없음."""
    prev_hi = -1
    for n, lo, hi in cps:
        if lo <= prev_hi:
            raise ValueError(f"줄 {n}: {what} 가 오름차순·겹침 없음이 아님(U+{lo:04X})")
        prev_hi = hi


def is_target_char(ch: str, extra: frozenset[str]) -> bool:
    """§17.3.2 지울 수 있는 글자(대상): U+0080 이상의 So·Sk·No ∪ 추가 대상."""
    if ch in extra:
        return True
    return ord(ch) >= 0x80 and unicodedata.category(ch) in ("So", "Sk", "No")


# ───────────────────────────── 읽은 표 ─────────────────────────────


@dataclass
class TableSet:
    char_map: dict[str, tuple[str, str]] = field(default_factory=dict)  # from → (to, class)
    symbol_extra: frozenset[str] = frozenset()
    symbol_keep: list[tuple[int, int, str]] = field(default_factory=list)  # (lo, hi, category)
    jamo_restore: dict[str, str] = field(default_factory=dict)
    html_elements: tuple[str, ...] = ()
    mask_tag_map: dict[str, tuple[str, str]] = field(
        default_factory=dict
    )  # tag → (kind, form); keep 은 ("keep", "")
    entity_keep: frozenset[str] = frozenset()  # 그대로 둘 엔터티 이름(`&` `;` 없이)
    surnames: list[tuple[str, int]] = field(default_factory=list)
    givens: list[tuple[str, int]] = field(default_factory=list)
    regions: list[str] = field(default_factory=list)
    titles: tuple[str, ...] = ()
    latex_commands: frozenset[str] = frozenset()
    context_phrases: tuple[str, ...] = ()
    ad_keywords: tuple[str, ...] = ()
    pua: dict[str, dict[str, tuple[str, str]]] = field(
        default_factory=dict
    )  # 계통 → code → (to, meaning)
    digests: dict[str, str] = field(default_factory=dict)  # 표 이름 → sha256(경고·기록용)

    @property
    def mask_marking(self) -> dict[str, tuple[str, str]]:
        """가림 표지로 다루는 표지(keep 줄 제외 — 원천 글이라 바꾸지도 표시하지도 않음, §17.3.4)."""
        m = getattr(self, "_mm", None)
        if m is None:
            m = {t: kf for t, kf in self.mask_tag_map.items() if kf[0] != "keep"}
            object.__setattr__(self, "_mm", m)
        return m  # type: ignore[no-any-return]

    def keep_category(self, ch: str) -> str | None:
        import bisect

        cp = ord(ch)
        i = bisect.bisect_right(self._keep_starts, cp) - 1
        if i >= 0 and self.symbol_keep[i][0] <= cp <= self.symbol_keep[i][1]:
            return self.symbol_keep[i][2]
        return None

    @property
    def _keep_starts(self) -> list[int]:
        s = getattr(self, "_ks", None)
        if s is None:
            s = [lo for lo, _hi, _c in self.symbol_keep]
            object.__setattr__(self, "_ks", s)
        return s  # type: ignore[no-any-return]


# ───────────────────────────── 종류별 읽기 ─────────────────────────────


def _load_char_map(path: Path, ts: TableSet) -> None:
    rows = read_tsv(path, ("from", "to", "class", "basis"))
    seen: list[tuple[int, int, int]] = []
    for n, r in rows:
        cp = parse_cp(r["from"].strip())
        if r["class"] not in CHAR_MAP_CLASSES:
            raise ValueError(f"줄 {n}: class {r['class']!r} 가 {CHAR_MAP_CLASSES} 밖")
        to = parse_seq(r["to"])
        if not unicodedata.is_normalized("NFC", to):
            raise ValueError(f"줄 {n}: to 가 NFC 가 아님")
        if not r["basis"].strip():
            raise ValueError(f"줄 {n}: basis 가 비어 있음")
        seen.append((n, cp, cp))
        ts.char_map[chr(cp)] = (to, r["class"])
    _ascending(seen, "from")


def _load_symbol_extra(path: Path, ts: TableSet) -> None:
    chars = []
    seen = []
    for n, ln in read_list(path):
        cp = parse_cp(ln.split("#", 1)[0].strip())
        chars.append(chr(cp))
        seen.append((n, cp, cp))
    _ascending(seen, "글자")
    ts.symbol_extra = frozenset(chars)


def _load_symbol_keep(path: Path, ts: TableSet, categories: tuple[str, ...]) -> None:
    rows = read_tsv(path, ("range", "category", "basis"))
    seen: list[tuple[int, int, int]] = []
    for n, r in rows:
        lo, hi = parse_range(r["range"])
        cat = r["category"].strip()
        if cat not in categories:
            raise ValueError(
                f"줄 {n}: category {cat!r} 가 설정 symbol_keep_categories {list(categories)} 밖"
            )
        for cp in range(lo, hi + 1):
            if not is_target_char(chr(cp), ts.symbol_extra):
                raise ValueError(
                    f"줄 {n}: U+{cp:04X} 는 지울 대상이 아님(범주 {unicodedata.category(chr(cp))}) — 남길 필요가 없는 줄"
                )
        seen.append((n, lo, hi))
        ts.symbol_keep.append((lo, hi, cat))
    _ascending(seen, "range")


def _load_jamo(path: Path, ts: TableSet) -> None:
    rows = read_tsv(path, ("from", "to"), optional=("basis",))
    seen = []
    for n, r in rows:
        a, b = parse_cp(r["from"].strip()), parse_cp(r["to"].strip())
        if not (0x1100 <= a <= 0x11FF or 0xA960 <= a <= 0xA97F or 0xD7B0 <= a <= 0xD7FF):
            raise ValueError(f"줄 {n}: from U+{a:04X} 가 결합 자모가 아님")
        if not 0x3130 <= b <= 0x318F:
            raise ValueError(f"줄 {n}: to U+{b:04X} 가 호환 자모가 아님")
        seen.append((n, a, a))
        ts.jamo_restore[chr(a)] = chr(b)
    _ascending(seen, "from")


def _load_pua(path: Path, family: str, ts: TableSet) -> None:
    rows = read_tsv(path, ("from", "to", "meaning", "confirmed", "basis"))
    seen = []
    tbl: dict[str, tuple[str, str]] = {}
    for n, r in rows:
        cp = parse_cp(r["from"].strip())
        if unicodedata.category(chr(cp)) != "Co":
            raise ValueError(f"줄 {n}: U+{cp:04X} 는 사설영역 글자가 아님")
        to = parse_seq(r["to"])
        if r["meaning"] not in PUA_MEANINGS:
            raise ValueError(f"줄 {n}: meaning {r['meaning']!r} 가 {PUA_MEANINGS} 밖")
        if r["confirmed"] not in ("true", "false"):
            raise ValueError(f"줄 {n}: confirmed 는 true·false")
        if r["confirmed"] == "false" and to:
            raise ValueError(
                f"줄 {n}: confirmed = false 인 줄은 to 가 빈칸이어야 함(확인 안 된 뜻으로 글자를 바꾸지 않음)"
            )
        if not unicodedata.is_normalized("NFC", to):
            raise ValueError(f"줄 {n}: to 가 NFC 가 아님")
        seen.append((n, cp, cp))
        tbl[chr(cp)] = (to, r["meaning"])
    _ascending(seen, "from")
    ts.pua[family] = tbl


def _load_html_elements(path: Path, ts: TableSet) -> None:
    names = []
    for n, ln in read_list(path):
        if not re.fullmatch(r"[a-z][a-z0-9]*", ln):
            raise ValueError(f"줄 {n}: 요소 이름은 소문자 영숫자: {ln!r}")
        names.append(ln)
    if len(set(names)) != len(names):
        raise ValueError("요소 이름이 겹침")
    ts.html_elements = tuple(names)


def _load_mask_map(path: Path, ts: TableSet) -> None:
    rows = read_tsv(path, ("tag", "kind", "form", "basis"))
    for n, r in rows:
        tag, kind, form = r["tag"].strip(), r["kind"].strip(), r["form"].strip()
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", tag):
            raise ValueError(f"줄 {n}: tag {tag!r} 는 대문자·숫자·밑줄(꺾쇠 없이)")
        if tag in ts.mask_tag_map:
            raise ValueError(f"줄 {n}: tag {tag!r} 가 겹침")
        if kind not in MASK_KINDS:
            raise ValueError(f"줄 {n}: kind {kind!r} 가 {MASK_KINDS} 밖")
        if kind in MASK_FORMS:
            if form not in MASK_FORMS[kind]:
                raise ValueError(
                    f"줄 {n}: {kind} 의 form 은 {MASK_FORMS[kind]} 가운데 하나(받은 값 {form!r})"
                )
        elif form:
            raise ValueError(f"줄 {n}: {kind} 는 form 이 빈칸이어야 함")
        if not r["basis"].strip():
            raise ValueError(f"줄 {n}: basis 가 비어 있음")
        ts.mask_tag_map[tag] = (
            "UNK" if kind == "delete" else kind,
            "delete" if kind == "delete" else form,
        )


_ENTITY_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*")


def _load_entity_keep(path: Path, ts: TableSet) -> None:
    import html.entities

    rows = read_tsv(path, ("name", "basis"))
    names: list[str] = []
    for n, r in rows:
        name = r["name"].strip()
        if name.startswith("#") or name.startswith("&") or name.endswith(";"):
            raise ValueError(
                f"줄 {n}: name {name!r} 는 `&`·`;` 없는 이름이어야 하고 숫자 엔터티(`&#…;`)는 적을 수 없음"
            )
        if not _ENTITY_NAME.fullmatch(name):
            raise ValueError(f"줄 {n}: name {name!r} 는 영문자로 시작하는 영문자·숫자")
        if f"{name};" in html.entities.html5:
            raise ValueError(
                f"줄 {n}: name {name!r} 는 HTML5 엔터티 이름 — 풀리는 이름을 「그대로 둠」에 적을 수 없음"
            )
        if name in names:
            raise ValueError(f"줄 {n}: name {name!r} 가 겹침")
        if not r["basis"].strip():
            raise ValueError(f"줄 {n}: basis 가 비어 있음")
        names.append(name)
    ts.entity_keep = frozenset(names)


def _load_names(path: Path, ts: TableSet) -> None:
    rows = read_tsv(path, ("kind", "value", "weight", "basis"))
    seen: set[tuple[str, str]] = set()
    for n, r in rows:
        kind, val = r["kind"].strip(), r["value"].strip()
        if kind not in ("surname", "given"):
            raise ValueError(f"줄 {n}: kind {kind!r} 는 surname·given")
        if not val or not all("가" <= c <= "힣" for c in val):
            raise ValueError(f"줄 {n}: value 는 한글 음절만: {val!r}")
        lo, hi = (1, 2) if kind == "surname" else (1, 3)
        if not lo <= len(val) <= hi:
            raise ValueError(f"줄 {n}: {kind} 길이 {len(val)} 가 {lo}~{hi} 밖")
        try:
            w = int(r["weight"])
        except ValueError:
            raise ValueError(f"줄 {n}: weight 는 양의 정수: {r['weight']!r}") from None
        if w < 1:
            raise ValueError(f"줄 {n}: weight 는 1 이상: {w}")
        if (kind, val) in seen:
            raise ValueError(f"줄 {n}: {kind} {val!r} 가 겹침")
        seen.add((kind, val))
        (ts.surnames if kind == "surname" else ts.givens).append((val, w))
    if not ts.surnames or not ts.givens:
        raise ValueError("surname 과 given 이 모두 있어야 함")


def _load_regions(path: Path, ts: TableSet) -> None:
    """§17.3.1·§17.3.4 「주소」: `sigungu` 가 빈 줄 = 시·군·구 없는 시·도(세종) — 시·도 이름 하나만 쓰고
    뒤 공백을 붙이지 않음. 그 시·도에는 다른 줄을 두지 않음(형식 검사)."""
    rows = read_tsv(path, ("sido", "sigungu", "basis"))
    singles: dict[str, int] = {}
    by_sido: dict[str, list[int]] = {}
    for n, r in rows:
        sido, sg = r["sido"].strip(), r["sigungu"].strip()
        if not sido:
            raise ValueError(f"줄 {n}: sido 가 비어 있음")
        by_sido.setdefault(sido, []).append(n)
        if sg:
            ts.regions.append(f"{sido} {sg}")
        else:
            singles.setdefault(sido, n)
            ts.regions.append(sido)
    for sido, n in singles.items():
        if len(by_sido[sido]) > 1:
            others = [m for m in by_sido[sido] if m != n]
            raise ValueError(
                f"줄 {n}: {sido!r} 는 sigungu 가 빈 줄(시·군·구 없는 시·도)인데 같은 시·도의 다른 줄 {others} 이 있음"
            )
    if not ts.regions:
        raise ValueError("행이 없음")
    if len(set(ts.regions)) != len(ts.regions):
        raise ValueError("행정 구역이 겹침")


def _plain_list(path: Path, pattern: str | None = None) -> tuple[str, ...]:
    out = []
    for n, ln in read_list(path):
        if pattern and not re.fullmatch(pattern, ln):
            raise ValueError(f"줄 {n}: 형식이 틀림: {ln!r}")
        out.append(ln)
    if len(set(out)) != len(out):
        raise ValueError("줄이 겹침")
    return tuple(out)


def _load_simple(name: str, path: Path, ts: TableSet) -> None:
    if name == "surrogate_titles":
        ts.titles = tuple(sorted(_plain_list(path), key=lambda s: (-len(s), s)))
    elif name == "latex_commands":
        ts.latex_commands = frozenset(_plain_list(path, r"[A-Za-z]+"))
    elif name == "context_dependent_phrases":
        ts.context_phrases = _plain_list(path)
    elif name == "ad_keywords":
        ts.ad_keywords = _plain_list(path)


# ───────────────────────────── 진입 ─────────────────────────────

#: 표 이름 → 파일 확장(설정 `tables.<이름>`), 읽는 순서(앞 표가 뒤 표의 검증에 쓰임: symbol_extra → symbol_keep)
TABLE_ORDER = (
    "char_map",
    "symbol_extra_targets",
    "symbol_keep",
    "jamo_restore",
    "html_elements",
    "entity_keep",
    "mask_tag_map",
    "surrogate_names",
    "surrogate_regions",
    "surrogate_titles",
    "latex_commands",
    "context_dependent_phrases",
    "ad_keywords",
)


def check_one(name: str, ref: Any, root: Path) -> Path:
    """파일이 있고 설정 해시와 같은지 — 어긋나면 TableError(missing·null·digest)."""
    sha = getattr(ref, "sha256", None)
    path = getattr(ref, "path", None)
    if sha is None:
        raise TableError(name, "null", "설정의 sha256 이 비어 있음")
    if not isinstance(path, str) or not path or path.startswith("/") or ".." in Path(path).parts:
        raise TableError(name, "missing", f"경로는 저장소 뿌리 기준 상대경로여야 함: {path!r}")
    if not _HEX_SHA.match(sha):
        raise TableError(
            name, "format", f"sha256 꼴이 `sha256:<소문자 16진 64자>` 가 아님: {sha!r}"
        )
    p = Path(root) / path
    if not p.is_file():
        raise TableError(name, "missing", f"파일이 없음: {path}")
    got = file_sha256(p)
    if got != sha:
        raise TableError(
            name, "digest", f"sha256 이 설정과 다름(파일 {got[:19]}… ≠ 설정 {sha[:19]}…)"
        )
    return p


def load_all(
    tables: Any,
    root: Path,
    *,
    symbol_keep_categories: tuple[str, ...] = SYMBOL_CATEGORIES,
    only: tuple[str, ...] | None = None,
) -> tuple[TableSet, list[TableError]]:
    """모든(또는 only) 표를 검사해 읽는다. 문제는 모두 모아 돌려줌(전수 조사 — D2-0048)."""
    ts = TableSet()
    errs: list[TableError] = []
    refs: dict[str, Any] = {n: getattr(tables, n) for n in TABLE_ORDER}
    pua = getattr(tables, "pua", None) or {}
    jobs: list[tuple[str, Any, str | None]] = [(n, refs[n], None) for n in TABLE_ORDER]
    for fam in sorted(pua):
        jobs.append((f"pua.{fam}", pua[fam], fam))
    for name, ref, fam in jobs:
        if only is not None and name not in only and not (fam and "pua" in only):
            continue
        try:
            p = check_one(name, ref, root)
        except TableError as e:
            errs.append(e)
            continue
        ts.digests[name] = ref.sha256
        try:
            if fam:
                _load_pua(p, fam, ts)
            elif name == "char_map":
                _load_char_map(p, ts)
            elif name == "symbol_extra_targets":
                _load_symbol_extra(p, ts)
            elif name == "symbol_keep":
                _load_symbol_keep(p, ts, symbol_keep_categories)
            elif name == "jamo_restore":
                _load_jamo(p, ts)
            elif name == "html_elements":
                _load_html_elements(p, ts)
            elif name == "entity_keep":
                _load_entity_keep(p, ts)
            elif name == "mask_tag_map":
                _load_mask_map(p, ts)
            elif name == "surrogate_names":
                _load_names(p, ts)
            elif name == "surrogate_regions":
                _load_regions(p, ts)
            else:
                _load_simple(name, p, ts)
        except ValueError as e:
            errs.append(TableError(name, "format", f"형식이 틀림({e})"))
    return ts, errs
