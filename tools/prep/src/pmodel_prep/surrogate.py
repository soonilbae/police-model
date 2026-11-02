# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 모듈 한 글자 별칭·필요한 자리의 늦은 import·사람용 출력
"""가림 표지 → 가상 값(위생 6a, 규칙 판 `surr-2`, docs/tools/prep.md §17.3.4).

결정성: 열쇠 `k` 의 바이트열 = sha256("surr-2" 0x00 seed 0x00 원천 id 0x00 출력 문서 id 0x00 k 0x00 i) 를 i = 0, 1, … 이어 붙인 것 —
`random`·Faker 수열에 기대지 않음. 바이트는 앞에서부터 차례로 쓴다(목록 고르기 = 다음 8바이트 빅 엔디언 mod 길이, 숫자 한 자리 = 다음 1바이트 mod 10 …).
꼴 문자열 자리 표시 열둘과 검증 숫자(luhn·resreg — 맞는 값을 계산한 뒤 일부러 밀어 씀)·날짜 기준일+간격·금액·주소의 바이트 쓰임은 §17.3.4 표 그대로.
이 파일은 stdlib 와 같은 패키지의 `params`(꼴 해석)·`tables` 만 쓴다. 알고리즘을 바꾸면 `RULE` 을 올리고 계약 판도 올린다.
"""

from __future__ import annotations

import bisect
import datetime as _dt
import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .params import MaskSurrogate, placeholders_in
from .tables import TableSet

RULE = "surr-2"
KINDS = ("NAME", "PHONE", "ADDRESS", "DATE", "CHARGE", "PASSWORD", "NUMBER")
_MARK = re.compile(r"<([A-Z][A-Z0-9_]*)>")
_PH_SPLIT = re.compile(r"(\{[A-Za-z]+\d*\})")
_HANJA_PAREN = re.compile(r"\([㐀-䶿一-鿿豈-\ufaff]+\)")
_JOSA_TOKENS = "이에요|예요|이랑|이요|으로|이|가|은|는|을|를|과|와|로|랑|요"
_JOSA = re.compile(rf"(?:{_JOSA_TOKENS})")
_JOSA_AFTER_OK = (
    "의",
    "도",
    "만",
    "에게",
    "께서",
    "께",
    "까지",
    "부터",
    "처럼",
    "보다",
    "한테",
    "에서",
)
_NEED = {
    "이에요": "b", "이랑": "b", "이요": "b", "이": "b", "은": "b", "을": "b", "과": "b", "으로": "bn",
    "예요": "n", "가": "n", "는": "n", "를": "n", "와": "n", "랑": "n", "요": "n", "로": "nl",
}  # fmt: skip
_TITLE_JOSA = (*_JOSA_TOKENS.split("|"), "의", "에게", "께", "께서", "도", "만", "님")
_PUNCT_TRAIL = ".,!?;:)]}」』'\"…"
_HANGUL_NUM = {"한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8}
_PW_CTX = re.compile(r"(\d+)\s?자리|(한|두|세|네|다섯|여섯|일곱|여덟)\s?자리")


class KeyBytes:
    """열쇠의 바이트열 — 앞에서부터 차례로 씀."""

    def __init__(self, seed: int, source: str, doc_id: str, key: str) -> None:
        self._head = b"\x00".join(
            [b"surr-2", str(seed).encode(), source.encode(), doc_id.encode(), key.encode()]
        )
        self._buf = b""
        self._i = 0
        self._pos = 0

    def take(self, n: int) -> bytes:
        while len(self._buf) - self._pos < n:
            self._buf += hashlib.sha256(self._head + b"\x00" + str(self._i).encode()).digest()
            self._i += 1
        out = self._buf[self._pos : self._pos + n]
        self._pos += n
        return out

    def byte(self) -> int:
        return self.take(1)[0]

    def u64(self) -> int:
        return int.from_bytes(self.take(8), "big")

    def pick(self, n: int) -> int:
        return self.u64() % n

    def pick_weighted(self, items: list[tuple[str, int]]) -> str:
        total = sum(w for _v, w in items)
        r = self.u64() % total
        for v, w in items:
            if r < w:
                return v
            r -= w
        return items[-1][0]  # 닿지 않음


def batchim(ch: str) -> int | None:
    """한글 음절의 받침 번호(0 = 없음, 8 = ㄹ). 음절이 아니면 None."""
    return (ord(ch) - 0xAC00) % 28 if "가" <= ch <= "힣" else None


def josa_ok(name: str, need: str) -> bool:
    b = batchim(name[-1])
    if b is None:
        return True
    return {"b": b != 0, "bn": b not in (0, 8), "n": b == 0, "nl": b in (0, 8)}[need]


def luhn_check_digit(digits: str) -> int:
    s = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        s += n
    return (10 - s % 10) % 10


def resreg_check_digit(digits12: str) -> int:
    w = (2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5)
    s = sum(int(c) * k for c, k in zip(digits12[:12], w, strict=True))
    return (11 - s % 11) % 10


def luhn_valid(num: str) -> bool:
    d = re.sub(r"\D", "", num)
    return luhn_check_digit(d[:-1]) == int(d[-1])


def resreg_valid(num: str) -> bool:
    d = re.sub(r"\D", "", num)
    return len(d) == 13 and resreg_check_digit(d[:12]) == int(d[12])


def _date(s: str) -> _dt.date:
    return _dt.date.fromisoformat(s)


@dataclass
class _Ctx:
    birth_year: int | None = None
    broken: int = 0


def render_pattern(
    pattern: str,
    kb: KeyBytes,
    *,
    area_codes: list[str] | None = None,
    check: str | None = None,
    birth_range: tuple[str, str] | None = None,
    surnames: list[tuple[str, int]] | None = None,
    month_day: tuple[int, int] | None = None,
    won: Callable[[KeyBytes], str] | None = None,
    man: Callable[[KeyBytes], str] | None = None,
    ctx: _Ctx | None = None,
) -> str:
    """꼴 문자열을 바이트 쓰임 규칙대로 채움."""
    ctx = ctx or _Ctx()
    out: list[str] = []
    for tok in _PH_SPLIT.split(pattern):
        if not tok:
            continue
        if not tok.startswith("{"):
            out.append(tok)
            continue
        ((name, num),) = placeholders_in(tok)
        if name == "d":
            out.append("".join(str(kb.byte() % 10) for _ in range(num or 0)))
        elif name == "n":
            first = 2 + kb.byte() % 8
            out.append(str(first) + "".join(str(kb.byte() % 10) for _ in range((num or 1) - 1)))
        elif name == "a":
            out.append("".join(chr(97 + kb.byte() % 26) for _ in range(num or 0)))
        elif name == "area":
            out.append((area_codes or [""])[kb.pick(len(area_codes or [""]))])
        elif name == "birth":
            lo, hi = _date(birth_range[0]), _date(birth_range[1])  # type: ignore[index]
            d = lo + _dt.timedelta(days=kb.u64() % ((hi - lo).days + 1))
            ctx.birth_year = d.year
            out.append(f"{d.year % 100:02d}{d.month:02d}{d.day:02d}")
        elif name == "sex":
            b = kb.byte() % 2
            out.append(str(b + (1 if (ctx.birth_year or 1900) < 2000 else 3)))
        elif name == "c":
            digits = re.sub(r"\D", "", "".join(out))
            k = luhn_check_digit(digits) if check == "luhn" else resreg_check_digit(digits)
            out.append(str((k + 1 + kb.byte() % 9) % 10))
            ctx.broken += 1
        elif name == "month":
            out.append(str((month_day or (0, 0))[0]))
        elif name == "day":
            out.append(str((month_day or (0, 0))[1]))
        elif name == "won":
            out.append((won or (lambda _k: ""))(kb))
        elif name == "man":
            out.append((man or (lambda _k: ""))(kb))
        elif name == "surname":
            out.append(kb.pick_weighted(surnames or []))
        else:  # pragma: no cover — params.template_problems 가 precheck 에서 막음
            raise ValueError(f"모르는 자리 표시 {tok}")
    return "".join(out)


def doc_dates(cfg: Any, seed: int, source: str, doc_id: str, n: int) -> list[_dt.date]:
    """한 문서의 날짜 표지 n 개가 받는 날짜(등장 순서) — 시험이 값을 직접 보는 자리(§17.22 PR-43)."""
    lo, hi = _date(cfg.range[0]), _date(cfg.range[1])
    out: list[_dt.date] = []
    cur: _dt.date | None = None
    smin, smax = cfg.step_days
    for i in range(1, n + 1):
        if i == 1:
            cur = lo + _dt.timedelta(
                days=KeyBytes(seed, source, doc_id, "DATE").u64() % ((hi - lo).days + 1)
            )
        else:
            step = smin + KeyBytes(seed, source, doc_id, f"DATE#{i}").u64() % (smax - smin + 1)
            cur = cur + _dt.timedelta(days=step)  # type: ignore[operator]
        out.append(cur)
    return out


# ───────────────────────────── 문서 하나의 표지 찾기·바꾸기 ─────────────────────────────


@dataclass
class Item:
    s: int
    e: int
    tag: str
    kind: str
    form: str
    # 계산 결과
    key: str = ""
    cond: str | None = None
    repl: str = ""
    attr: str | None = None  # "surrogate" | "court_masked" | None(지움)
    end_ext: int = 0  # 한자 괄호·조사까지 지운 글자 수


@dataclass
class Result:
    edits: list[tuple[int, int, str]] = field(default_factory=list)
    spans: list[tuple[str, int, int]] = field(
        default_factory=list
    )  # (속성, 새 시작, 새 끝) — 바꾼 뒤 좌표
    places: dict[str, int] = field(default_factory=dict)
    seen: dict[str, int] = field(default_factory=dict)


def _title_of(text: str, it: Item, titles: tuple[str, ...]) -> str | None:
    """호칭 열쇠(§17.3.4 같은 값 규칙): 뒤쪽 호칭이 먼저, 없으면 앞쪽."""
    n = len(text)
    j = it.e
    if j < n and text[j] == " ":
        j += 1
    k = j
    while k < n and not text[k].isspace():
        k += 1
    word = text[j:k].rstrip(_PUNCT_TRAIL)
    if word:
        for t in titles:
            if word.startswith(t):
                rest = word[len(t) :]
                if rest == "" or _josa_chain(rest):
                    return t
    i = it.s
    if i > 0 and text[i - 1] == " ":
        i -= 1
    h = i
    while h > 0 and not text[h - 1].isspace():
        h -= 1
    prev = text[h:i].lstrip("([「『'\"")
    if prev:
        for t in titles:
            if prev.endswith(t):
                return t
    return None


def _josa_chain(rest: str) -> bool:
    for a in _TITLE_JOSA:
        if rest == a:
            return True
        if rest.startswith(a) and rest[len(a) :] in _TITLE_JOSA:
            return True
    return False


def _josa_need(text: str, e: int) -> str | None:
    """표지 바로 뒤의 받침을 정하는 조사(없으면 None)."""
    m = _JOSA.match(text, e)
    if not m:
        return None
    tok = m.group(0)
    after = text[e + len(tok) : e + len(tok) + 3]
    if not after or not ("가" <= after[0] <= "힣") or after.startswith(_JOSA_AFTER_OK):
        return _NEED[tok]
    return None


class Surrogator:
    """한 원천의 가상 값 대체기 — 표(`TableSet`)·설정(`MaskSurrogate`)이 정본, 코드에 원천 이름 없음."""

    def __init__(self, ms: MaskSurrogate, ts: TableSet, source: str, style: str | None) -> None:
        self.ms, self.ts, self.source = ms, ts, source
        self.court = style == "court"
        self.same_value = ms.same_value
        self.tags = ts.mask_marking  # kind = keep 은 6a 가 건너뜀(원천 글 — 아래 run 이 셈만)
        self.keep_tags = frozenset(t for t, kf in ts.mask_tag_map.items() if kf[0] == "keep")

    # ── 공개 ──
    def find(self, text: str, zones: list[tuple[int, int]]) -> tuple[list[Item], int]:
        """(보호 구간 밖 표지 목록, 보호 구간 안이라 건너뛴 수)."""
        import bisect

        starts = [z[0] for z in zones]
        items: list[Item] = []
        skipped = 0
        for m in _MARK.finditer(text):
            tag = m.group(1)
            if tag not in self.tags:
                continue
            i = bisect.bisect_right(starts, m.start()) - 1
            if i >= 0 and zones[i][0] <= m.start() < zones[i][1]:
                skipped += 1
                continue
            kind, form = self.tags[tag]
            items.append(Item(m.start(), m.end(), tag, kind, form))
        return items, skipped

    def run(self, doc_id: str, text: str, zones: list[tuple[int, int]]) -> tuple[Result, int]:
        items, skipped = self.find(text, zones)
        res = Result(places={k: 0 for k in KINDS}, seen={})
        if self.keep_tags:  # keep 표지: 바꾸지 않고 셈만(mask_tag_items — 보호 구간 밖)
            starts = [z[0] for z in zones]
            for m in _MARK.finditer(text):
                if m.group(1) in self.keep_tags:
                    i = bisect.bisect_right(starts, m.start()) - 1
                    if not (i >= 0 and zones[i][0] <= m.start() < zones[i][1]):
                        res.seen[m.group(1)] = res.seen.get(m.group(1), 0) + 1
        res.places.update(
            deleted=0,
            josa_mismatch=0,
            hanja_paren_removed=0,
            check_digit_broken=0,
            skipped_protected=skipped,
        )
        if not items:
            return res, skipped
        for it in items:
            res.seen[it.tag] = res.seen.get(it.tag, 0) + 1
        ordinal = 0
        for it in items:
            if it.kind == "NAME":
                ordinal += 1
                if self.same_value == "per_occurrence":
                    it.key = f"NAME#{ordinal}"
                elif self.same_value == "kind_per_doc":
                    it.key = "NAME"
                else:
                    t = _title_of(text, it, self.ts.titles)
                    it.key = f"NAME@{t}" if t else f"NAME#{ordinal}"
            elif it.kind == "DATE" and it.form == "date":
                it.key = "DATE"
            elif it.kind != "UNK":
                it.key = f"{it.kind}/{it.form}:{it.tag}"
            if self.ms.synthetic.NAME.josa_match and (
                (it.kind == "NAME" and not self.court) or it.kind == "CHARGE"
            ):
                it.cond = _josa_need(text, it.e)
        # 날짜(등장 순서 — 같은 값 열쇠를 쓰지 않음)
        dates = [it for it in items if it.kind == "DATE" and it.form == "date"]
        if dates:
            dvals = doc_dates(self.ms.synthetic.DATE, self.ms.seed, self.source, doc_id, len(dates))
            for it, d in zip(dates, dvals, strict=True):
                it.repl = self.ms.synthetic.DATE.format.replace("{month}", str(d.month)).replace(
                    "{day}", str(d.day)
                )
                it.attr = "surrogate"
        # 열쇠별 값 — 그 열쇠를 쓰는 모든 등장의 받침 조건을 함께 만족하는 후보에서(어긋나면 첫 조건), 남은 어긋남은 josa_mismatch
        by_key: dict[str, list[Item]] = {}
        for it in items:
            if it.key and not (it.kind == "DATE" and it.form == "date"):
                by_key.setdefault(it.key, []).append(it)
        values: dict[str, tuple[str, str | None]] = {}
        for key, group in by_key.items():
            conds = [g.cond for g in group if g.cond]
            val, attr, broken = self._value(doc_id, key, group[0], conds, text)
            values[key] = (val, attr)
            res.places["check_digit_broken"] += broken * len(group)
            res.places["josa_mismatch"] += sum(
                1 for g in group if g.cond and not josa_ok(val, g.cond)
            )
        # 바꿀 글·지움·한자 괄호
        for it in items:
            if it.kind == "UNK":
                it.repl, it.attr = "", None
                it.end_ext = self._unk_josa(text, it)
                res.places["deleted"] += 1
                continue
            if not (it.kind == "DATE" and it.form == "date"):
                it.repl, it.attr = values[it.key]
            if it.kind == "NAME" and not self.court and self.ms.synthetic.NAME.drop_hanja_paren:
                m = _HANJA_PAREN.match(text, it.e)
                if m:
                    it.end_ext = m.end() - it.e
                    res.places["hanja_paren_removed"] += 1
            res.places[it.kind] += 1
        # 편집·좌표(바꾼 뒤 좌표)
        cum = 0
        for it in items:
            e = it.e + it.end_ext
            res.edits.append((it.s, e, it.repl))
            ns = it.s + cum
            if it.attr is not None and it.repl:
                res.spans.append((it.attr, ns, ns + len(it.repl)))
            cum += len(it.repl) - (e - it.s)
        return res, skipped

    # ── 안쪽 ──
    def _unk_josa(self, text: str, it: Item) -> int:
        i = it.s
        lead = text[:i].rstrip(" ")
        line_start = i == 0 or text[i - 1] == "\n"
        after_colon = bool(lead) and lead.endswith(":") and (i - len(lead)) <= 1
        if not (line_start or after_colon):
            return 0
        m = _JOSA.match(text, it.e)
        if m:
            tok = m.group(0)
            after = text[it.e + len(tok) : it.e + len(tok) + 1]
            if not after or not ("가" <= after <= "힣"):
                return len(tok)
        return 0

    def _value(
        self, doc_id: str, key: str, head: Item, conds: list[str], text: str
    ) -> tuple[str, str | None, int]:
        """한 열쇠의 값 → (글, 속성, 검증 숫자를 틀리게 만든 수)."""
        sy, cu = self.ms.synthetic, self.ms.court
        kb = KeyBytes(self.ms.seed, self.source, doc_id, key)
        kind, form = head.kind, head.form
        ctx = _Ctx()
        if kind == "NAME":
            if self.court:
                return render_pattern(cu.NAME, kb, surnames=self.ts.surnames), "court_masked", 0
            surname = kb.pick_weighted(self.ts.surnames)
            ok = [(g, w) for g, w in self.ts.givens if all(josa_ok(g, c) for c in conds)]
            if not ok and conds:
                ok = [(g, w) for g, w in self.ts.givens if josa_ok(g, conds[0])]
            if not ok:
                ok = self.ts.givens
            return surname + kb.pick_weighted(ok), "surrogate", 0
        if kind == "DATE":  # birth
            if self.court:
                return cu.DATE.birth, "court_masked", 0
            val = render_pattern(
                sy.DATE.birth_format,
                kb,
                birth_range=(sy.DATE.birth_range[0], sy.DATE.birth_range[1]),
                ctx=ctx,
            )
            return val, "surrogate", 0
        if self.court and kind in ("PHONE", "ADDRESS", "NUMBER"):
            fixed = {"PHONE": cu.PHONE, "ADDRESS": cu.ADDRESS}.get(kind) or getattr(cu.NUMBER, form)
            return fixed, "court_masked", 0
        if kind == "PHONE":
            sub = getattr(sy.PHONE, form)
            pats = sub.patterns
            pat = pats[kb.pick(len(pats))] if len(pats) > 1 else pats[0]
            return (
                render_pattern(pat, kb, area_codes=sy.PHONE.landline.area_codes, ctx=ctx),
                "surrogate",
                0,
            )
        if kind == "ADDRESS":
            if form == "region":
                return self.ts.regions[kb.pick(len(self.ts.regions))], "surrogate", 0
            tpl = sy.ADDRESS.email if form == "email" else sy.ADDRESS.url
            return render_pattern(tpl, kb, ctx=ctx), "surrogate", 0
        if kind == "CHARGE":
            ch = sy.CHARGE
            lo, hi = ch.n_range
            man_lo, man_hi = -(-lo // 10000), hi // 10000

            def won(k: KeyBytes) -> str:
                return f"{lo + (k.u64() % ((hi - lo) // ch.n_step + 1)) * ch.n_step:,}"

            def man(k: KeyBytes) -> str:
                return str(man_lo + k.u64() % (man_hi - man_lo + 1))

            forms = [f for f in ch.forms if "{man}" not in f or man_lo <= man_hi]
            f = forms[kb.pick(len(forms))] if len(forms) > 1 else forms[0]
            return render_pattern(f, kb, won=won, man=man, ctx=ctx), "surrogate", 0
        if kind == "PASSWORD":
            pw = sy.PASSWORD
            n = self._pw_digits(text, head) if pw.context_digits else None
            if n is not None:
                val = "".join(str(kb.byte() % 10) for _ in range(n))
            else:
                pat = (
                    pw.patterns[kb.pick(len(pw.patterns))]
                    if len(pw.patterns) > 1
                    else pw.patterns[0]
                )
                val = render_pattern(pat, kb, ctx=ctx)
            return val, "surrogate", 0
        if kind == "NUMBER":
            sub = getattr(sy.NUMBER, form)
            pat = (
                sub.patterns[kb.pick(len(sub.patterns))]
                if len(sub.patterns) > 1
                else sub.patterns[0]
            )
            val = render_pattern(
                pat,
                kb,
                check=sub.check,
                birth_range=(sy.DATE.birth_range[0], sy.DATE.birth_range[1]),
                ctx=ctx,
            )
            return val, "surrogate", ctx.broken
        raise ValueError(f"모르는 종류 {kind}")  # pragma: no cover

    def _pw_digits(self, text: str, it: Item) -> int | None:
        ls = text.rfind("\n", 0, it.s) + 1
        prefix = text[ls : it.s]
        best: int | None = None
        for m in _PW_CTX.finditer(prefix):
            if m.start() < len(prefix) - 20:
                continue
            if m.group(1) is not None:
                v = int(m.group(1))
                best = v if 1 <= v <= 8 else None
            else:
                best = _HANGUL_NUM[m.group(2)]
        return best
