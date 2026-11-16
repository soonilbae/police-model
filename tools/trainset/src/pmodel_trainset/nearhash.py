# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N806 — 길이 L(계약 문안의 기호)
"""경계 B3(차단목록 파생 층 열쇠)·B4(봉인 문항 근접 색인) — 근접 색인(`overlap_index`, 글 없음)·차단목록 열쇠로 과제가 봉인 문항과 가까운지 가름
(docs/tools/trainset.md §7 B3·B4 〔GE152〕).

**출처(사본 — 도구 사이 import 금지, 계약 §7 「B4 의 해시 사본과 시험」)**:
- 정규화 `norm`·차단목록 열쇠 `key_question`·`key_question_answer`·`key_title_answer`·자리표 `SEP` = `tools/pbench/src/pmodel_pbench/norm.py`(`norm-1`)
- 글자 5-그램 crc32 조각·밴드 열쇠·완전 일치 열쇠·대조 글 잇기 `compose`·짧은 글 규칙 `skip_reason`(보기 포함) = `tools/pbench/src/pmodel_pbench/near.py`
  (규칙 판 `ovl-1`: `SHINGLE_N = 5`·`BANDS = 16`·`ROWS = 4`·`GEN_MIN_BAND_HITS = 3`·`GEN_LEN_RATIO = 0.5`), 자리표 `Q_SEP`·`OPT_SEP` = `qaunits.py`
- 한 번 훑기 MinHash·밴드 묶기 = `tools/pbench/src/pmodel_pbench/mhash.py`
- 판정 `near_human`(보기 포함 대조 글·틀 조각 해시 떼기·S1 열쇠 `final.compare_key`) = `tools/pbench/src/pmodel_pbench/gen.py`·`final.py`
  — 단, `near_human` 안의 차단목록 열쇠 대조는 이 도구에서 B3 이 따로 맡는다(빠진 이름을 가르려고).
sftgen `nearhash.py` 와 같은 출처·같은 규칙이되 sftgen 은 보기 없는 질문만 대조하고, 이 도구는 4지 과제(T9 지시학습)가 있어 보기 포함 꼴까지 옮겼다.
함수 몸은 출처와 같은 동작이어야 한다 — 시험(`tests/test_trainset_build.py` 의 근접 해시 대조 — TS-14)이 pbench 함수 결과와 대조한다(시험에서만 pbench 를 import).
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
SEP = "␞"  # pbench norm.SEP — 질문과 정답을 잇는 자리표
Q_SEP = "\x1e"  # pbench qaunits.Q_SEP — 줄기와 보기를 잇는 자리표
OPT_SEP = "\x1f"  # pbench qaunits.OPT_SEP — 보기끼리 잇는 자리표
_FULL = (1 << 32) - 1
_DIGITS = re.compile(r"\d")


# ───────────── norm-1(pbench norm.py) ─────────────
def norm(s: str) -> str:
    t = unicodedata.normalize("NFC", s).casefold()
    return "".join(
        ch for ch in t if not ch.isspace() and not unicodedata.category(ch).startswith("P")
    )


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def key_question(question: str) -> str:
    return "sha256:" + sha(norm(question))


def key_question_answer(question: str, answer: str) -> str:
    return "sha256:" + sha(norm(question) + SEP + norm(answer))


def key_title_answer(title: str, answer: str) -> str:
    return "sha256:" + sha("title_answer" + SEP + norm(title) + SEP + norm(answer))


def derived_keys(question: str, answer: str, title: str | None) -> list[str]:
    """차단목록 파생 층 열쇠(pbench gen.derived_keys 와 같은 셋) — 질문 · 질문 + 정답 · (제목이 있으면) 제목 + 정답."""
    keys = [key_question(question), key_question_answer(question, answer)]
    if isinstance(title, str) and title.strip():
        keys.append(key_title_answer(title, answer))
    return keys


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


# ───────────── 조각·열쇠·대조 글(pbench near.py) ─────────────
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


def compose(stem: str, opts_norm: Sequence[str]) -> tuple[str, int, str]:
    """(대조 글, 길이 L, kind). 보기가 있으면 정렬해 잇는다(pbench near.compose)."""
    if opts_norm:
        text = stem + Q_SEP + OPT_SEP.join(sorted(opts_norm))
        return text, len(stem) + sum(len(o) for o in opts_norm), "mc"
    return stem, len(stem), "q"


def compare_key(question: str, options: Sequence[str], *, exam: bool) -> str:
    """S1 열쇠(pbench final.compare_key) — exam = 줄기 + 정렬한 보기, 아니면 질문."""
    if exam:
        text = norm(question) + Q_SEP + OPT_SEP.join(sorted(norm(o) for o in options))
    else:
        text = norm(question)
    return "sha256:" + sha(text)


def skip_reason(
    raw_q: str, raw_opts: Sequence[str], short_min_words: int, answer_token_vocab: Sequence[str]
) -> str | None:
    """짧은 글 규칙(pbench near.skip_reason — **정규화 전** 글로, 질문 + 보기 어절)."""
    words = " ".join([raw_q, *raw_opts]).split()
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
    #: 항목 번호 → 완전 일치 열쇠(판정에는 쓰지 않음 — 근접 적중을 「어느 봉인 항목에 걸렸나」로 나눠 세는 measure 만, 구현 회차 3)
    keys: list[str] = field(default_factory=list)
    _by_key: dict[str, list[int]] | None = field(default=None, repr=False)

    @classmethod
    def from_rows(
        cls, rows: Iterable[Mapping[str, Any]], rules: Mapping[str, Any] | None
    ) -> NearIndex:
        idx = cls()
        for i, r in enumerate(rows):
            idx.exact.add(str(r["exact_key"]))
            idx.keys.append(str(r["exact_key"]))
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

    def entries_of_key(self) -> dict[str, list[int]]:
        """완전 일치 열쇠 → 항목 번호들(measure 용 — 처음 부를 때 한 번 지음)."""
        if self._by_key is None:
            m: dict[str, list[int]] = {}
            for i, k in enumerate(self.keys):
                m.setdefault(k, []).append(i)
            self._by_key = m
        return self._by_key

    @property
    def has_bands(self) -> bool:
        return bool(self.by_band)


def variants(
    question: str, options: Sequence[str], idx: NearIndex
) -> list[tuple[str, int, list[int] | None]]:
    """대조 글 후보(pbench gen.gen_variants) — 틀을 안 뗀 글과 색인의 틀 조각마다 뗀 글, 각각 보기 포함(mc)·질문만(q). (글, L, 밴드 열쇠)."""
    opts = [norm(o) for o in options]
    stem0 = norm(question)
    stems = [stem0]
    for head, tail in idx.affixes:
        s2 = strip_by_hash(stem0, head, tail)
        if s2 is not None and s2 not in stems:
            stems.append(s2)
    out: list[tuple[str, int, list[int] | None]] = []
    for st in stems:
        for o in (opts, []):
            text, L, _kind = compose(st, o)
            out.append((text, L, bands_of(text)))
    return out


@dataclass(frozen=True)
class NearResult:
    near: bool
    how: str | None  # exact | exact_variant | band | None
    skipped: str | None = None  # 짧은 글 규칙 이유(밴드 대조 안 함)


def near_check(
    question: str,
    options: Sequence[str],
    idx: NearIndex,
    *,
    short_min_words: int,
    answer_token_vocab: Sequence[str],
) -> NearResult:
    """과제(질문 + 보기)가 봉인 문항 근접 색인의 어느 항목과 근접인가(pbench gen.near_human 의 색인 대조 부분)."""
    opts = list(options)
    if (
        compare_key(question, opts, exam=True) in idx.exact
        or compare_key(question, opts, exam=False) in idx.exact
    ):
        return NearResult(True, "exact")
    why = skip_reason(question, opts, short_min_words, answer_token_vocab)
    if why is not None or not idx.has_bands:
        return NearResult(False, None, why)
    for text, L, bands in variants(question, opts, idx):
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


def near_entries(question: str, options: Sequence[str], idx: NearIndex) -> set[int]:
    """근접으로 걸린 색인 항목 번호 전부(판정이 아니라 measure 용 — 구현 회차 3). near_check 가 참인 과제에만 부른다.
    완전 일치(틀 안 뗀 S1 열쇠·변형 글)와 밴드 규칙(같은 상수)을 모든 변형에서 모아 돌려줌 — near_check 는 첫 적중에서 멈춤."""
    opts = list(options)
    want = {
        compare_key(question, opts, exam=True),
        compare_key(question, opts, exam=False),
    }
    out: set[int] = set()
    for text, L, bands in variants(question, opts, idx):
        want.add(exact_key(text))
        hits: dict[int, int] = {}
        for b in bands or ():
            for e in idx.by_band.get(b, ()):
                hits[e] = hits.get(e, 0) + 1
        for e, n in hits.items():
            le = idx.lens[e]
            if n >= GEN_MIN_BAND_HITS and min(L, le) >= GEN_LEN_RATIO * max(L, le, 1):
                out.add(e)
    for k in want:
        out.update(idx.entries_of_key().get(k, ()))
    return out


def rules_problems(rules: Mapping[str, Any] | None) -> list[str]:
    """색인 `index.json` 의 rules 가 이 파일이 구현한 판과 같은가(precheck `inputs.near_rules_known`)."""
    r = dict(rules or {})
    probs = []
    for k, want in RULES.items():
        if r.get(k) != want:
            probs.append(f"근접 색인 규칙 {k} = {r.get(k)!r} ≠ 이 도구가 구현한 {want!r}")
    return probs
