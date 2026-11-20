# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N806 — 길이 L(계약 문안의 기호)
"""봉인 문항 근접 대조 — 근접 색인(`overlap_index`, 글 없음)의 열쇠로 질문이 봉인 문항과 가까운지 가름(docs/tools/casegen.md §5.2 cg.eval_match·cg.eval_near — sftgen sg.eval_match·sg.eval_near 와 같은 규칙, 계약 §5.2 「함수는 이 도구에서 다시 짓고 시험으로 고정, 다른 도구 import 금지」).

**출처(사본 — 도구 사이 import 금지; sftgen nearhash.py 와 같은 몸)**: 정규화 `norm` = `tools/pbench/src/pmodel_pbench/norm.py`(`norm-1`) · 글자 5-그램 crc32 조각·밴드 열쇠·완전 일치 열쇠·짧은 글 규칙·
틀 조각 해시 떼기·판정 = `tools/pbench/src/pmodel_pbench/near.py`(규칙 판 `ovl-1`: `SHINGLE_N = 5`·`BANDS = 16`·`ROWS = 4`·`GEN_MIN_BAND_HITS = 3`·`GEN_LEN_RATIO = 0.5`)와
`gen.py`(`gen_variants`·`near_human`·`_strip_by_hash` — final_gen 이 생성 문항을 봉인 문항과 대는 규칙) · 한 번 훑기 MinHash·밴드 묶기 = `tools/pbench/src/pmodel_pbench/mhash.py`
(prep `dedup.py` 의 소스 같은 사본 — 그러나 prep 의 문서 단위 조각은 20-그램이라 근접 색인과 규칙이 달라 이 도구는 pbench 쪽을 출처로 씀, GE131).
함수 몸은 출처와 같은 동작이어야 한다 — 시험(`tests/test_casegen_nearhash.py`)이 pbench 함수 결과와 대조한다(시험에서만 pbench 를 import).

판정(final_gen `near_human` 의 질문만 꼴 — 이 도구의 질문은 보기가 없어 kind `q`):
① 정규화 질문의 완전 일치 열쇠가 색인에 있음 → 근접
② 짧은 글 규칙(어절 0 · 어절 < short_min_words · 어절이 전부 답 토큰 어휘)에 걸리면 근접 대조를 하지 않고 셈
③ 대조 글 = 정규화 질문 + 색인의 틀 조각(머리·꼬리 글자 수·sha256)마다 맞는 머리·꼬리를 뗀 글 — 각각 완전 일치 열쇠가 색인에 있거나,
   밴드 열쇠가 `GEN_MIN_BAND_HITS` 개 이상 같은 항목이 있고 두 글 길이 비(짧은 ÷ 긴)가 `GEN_LEN_RATIO` 이상이면 근접.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
import zlib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

#: 이 파일이 구현한 규칙 판 — precheck `inputs.near_rules_known` 이 색인 `index.json` 의 rules 와 대조(다르면 input_invalid)
NORM_VERSION = "norm-1"
SHINGLE_N = 5
BANDS = 16
ROWS = 4
SLOTS = BANDS * ROWS
GEN_MIN_BAND_HITS = 3
GEN_LEN_RATIO = 0.5
RULES = {
    "norm": NORM_VERSION,
    "shingle": {"n": SHINGLE_N, "unit": "char"},
    "bands": BANDS,
    "rows": ROWS,
}
_FULL = (1 << 32) - 1
_DIGITS = re.compile(r"\d")


# ───────────── norm-1(pbench norm.py) ─────────────
def norm(s: str) -> str:
    t = unicodedata.normalize("NFC", s).casefold()
    return "".join(
        ch for ch in t if not ch.isspace() and not unicodedata.category(ch).startswith("P")
    )


def key_question(question: str) -> str:
    """차단목록 파생 층 열쇠 `sha256(norm(question))`(pbench norm.key_question)."""
    return "sha256:" + hashlib.sha256(norm(question).encode("utf-8")).hexdigest()


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ───────────── MinHash(pbench mhash.py = prep dedup 사본) ─────────────
def oph_signature(hs: set[int], slots: int) -> list[int] | None:
    if not hs or slots < 1:
        return None
    sig = [_FULL + 1] * slots
    for h in hs:
        b = h % slots
        v = h // slots
        if v < sig[b]:
            sig[b] = v
    if min(sig) > _FULL:
        return None
    for b in range(slots):
        if sig[b] > _FULL:
            k = 1
            while sig[(b + k) % slots] > _FULL:
                k += 1
            sig[b] = sig[(b + k) % slots] + k * 0x9E3779B1
    return sig


def band_keys(sig: list[int], bands: int, rows: int) -> list[int]:
    out = []
    for b in range(bands):
        h = hashlib.blake2b(digest_size=8)
        h.update(b.to_bytes(2, "big"))
        for v in sig[b * rows : (b + 1) * rows]:
            h.update(int(v).to_bytes(8, "big"))
        out.append(int.from_bytes(h.digest(), "big"))
    return out


# ───────────── 조각·열쇠(pbench near.py) ─────────────
def shingle_hashes(text: str) -> set[int]:
    n = SHINGLE_N
    if len(text) < n:
        return {zlib.crc32(text.encode("utf-8"))} if text else set()
    crc = zlib.crc32
    return {crc(text[i : i + n].encode("utf-8")) for i in range(len(text) - n + 1)}


def bands_of(text: str) -> list[int] | None:
    sig = oph_signature(shingle_hashes(text), SLOTS)
    return None if sig is None else band_keys(sig, BANDS, ROWS)


def exact_key(text: str) -> str:
    return "sha256:" + sha(text)


def skip_reason(raw_q: str, short_min_words: int, answer_token_vocab: Sequence[str]) -> str | None:
    """짧은 글 규칙(pbench near.skip_reason — 정규화 전 글로, 보기 없음)."""
    words = raw_q.split()
    if not words:
        return "no_text"
    if len(words) < short_min_words:
        return "too_few_words"
    vocab = set(answer_token_vocab)
    if vocab and all(_DIGITS.sub("", w) in vocab for w in words):
        return "answer_token_only"
    return None


def strip_by_hash(
    stem: str, head: Mapping[str, Any] | None, tail: Mapping[str, Any] | None
) -> str | None:
    """색인의 틀 조각 해시(글자 수 + sha256)와 맞는 머리·꼬리를 떼서 돌려줌(pbench gen._strip_by_hash) — 맞는 것이 없거나 다 지워지면 None."""
    s = stem
    cut = False
    if head and len(s) >= head["chars"] and sha(s[: head["chars"]]) == head["sha256"]:
        s = s[head["chars"] :]
        cut = True
    if tail and len(s) >= tail["chars"] and sha(s[len(s) - tail["chars"] :]) == tail["sha256"]:
        s = s[: len(s) - tail["chars"]]
        cut = True
    return s if cut and s else None


@dataclass
class NearIndex:
    """근접 색인(글 없음) — 완전 일치 열쇠 집합·밴드 열쇠 → 항목·틀 조각(pbench gen.NearIdx 와 같은 꼴)."""

    exact: set[str] = field(default_factory=set)
    by_band: dict[int, list[int]] = field(default_factory=dict)
    lens: list[int] = field(default_factory=list)
    affixes: list[tuple[Mapping[str, Any] | None, Mapping[str, Any] | None]] = field(
        default_factory=list
    )

    @classmethod
    def from_rows(
        cls, rows: Iterable[Mapping[str, Any]], rules: Mapping[str, Any] | None
    ) -> NearIndex:
        idx = cls()
        for i, r in enumerate(rows):
            idx.exact.add(str(r["exact_key"]))
            idx.lens.append(int(r.get("len_norm") or 0))
            for b in r.get("bands") or []:
                idx.by_band.setdefault(int(b), []).append(i)
        tm = (rules or {}).get("tmpl") if isinstance(rules, Mapping) else None
        seen: set[str] = set()
        if isinstance(tm, Mapping):
            for a in (tm.get("affixes") or {}).values():
                key = f"{a.get('head')}|{a.get('tail')}"
                if key not in seen and (a.get("head") or a.get("tail")):
                    seen.add(key)
                    idx.affixes.append((a.get("head"), a.get("tail")))
        return idx

    @property
    def has_bands(self) -> bool:
        return bool(self.by_band)


def variants(question: str, idx: NearIndex) -> list[tuple[str, int, list[int] | None]]:
    """대조 글 후보 — 틀을 안 뗀 정규화 질문과 색인의 틀 조각마다 뗀 글(pbench gen.gen_variants 의 보기 없는 꼴). (글, 길이, 밴드 열쇠)."""
    stem0 = norm(question)
    stems = [stem0]
    for head, tail in idx.affixes:
        s2 = strip_by_hash(stem0, head, tail)
        if s2 is not None and s2 not in stems:
            stems.append(s2)
    return [(st, len(st), bands_of(st)) for st in stems]


@dataclass(frozen=True)
class NearResult:
    near: bool
    how: str | None  # exact | exact_variant | band | None
    skipped: str | None = None  # 짧은 글 규칙 이유(대조 안 함)


def near_check(
    question: str, idx: NearIndex, *, short_min_words: int, answer_token_vocab: Sequence[str]
) -> NearResult:
    """질문이 봉인 문항 근접 색인의 어느 항목과 근접인가(pbench gen.near_human 의 질문 대조 부분)."""
    if exact_key(norm(question)) in idx.exact:
        return NearResult(True, "exact")
    why = skip_reason(question, short_min_words, answer_token_vocab)
    if why is not None or not idx.has_bands:
        return NearResult(False, None, why)
    for text, L, bands in variants(question, idx):
        if exact_key(text) in idx.exact:
            return NearResult(True, "exact_variant")
        hits: dict[int, int] = {}
        for b in bands or ():
            for e in idx.by_band.get(b, ()):
                hits[e] = hits.get(e, 0) + 1
        for e, n in hits.items():
            le = idx.lens[e]
            if n >= GEN_MIN_BAND_HITS and min(L, le) >= GEN_LEN_RATIO * max(L, le, 1):
                return NearResult(True, "band")
    return NearResult(False, None)


def rules_problems(rules: Mapping[str, Any] | None) -> list[str]:
    """색인 `index.json` 의 rules 가 이 파일이 구현한 판과 같은가(precheck `inputs.near_rules_known`)."""
    r = dict(rules or {})
    probs = []
    for k, want in RULES.items():
        if r.get(k) != want:
            probs.append(f"근접 색인 규칙 {k} = {r.get(k)!r} ≠ 이 도구가 구현한 {want!r}")
    return probs
