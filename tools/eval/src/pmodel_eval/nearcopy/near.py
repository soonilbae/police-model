# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N803, N806, SIM300 — 출처 파일의 별칭·기호를 바이트 그대로 둠
"""pbench `near.py` 의 공용 사본(eval leakprint — docs/tools/eval.md §48.2 ①). 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/near.py 의 TMPL_RULE, SHINGLE_N, BANDS, ROWS, SLOTS, _DIGITS, sha, material, skip_reason, stem_norm, compose, shingle_hashes, bands_of, exact_key.
상수 줄·함수 소스가 출처와 한 글자도 다르지 않아야 한다 — 시험 tests/test_leakprint.py::test_copies_equal_pbench_source(sha256 대조).
"""

from __future__ import annotations

import hashlib
import re
import zlib
from typing import Any

from . import mhash as MH
from . import norm as N
from . import qaunits as Q

TMPL_RULE = "tmpl-1"  # 틀 문구 제거 규칙 판 — 규칙 상수
SHINGLE_N = 5  # 글자 5-그램(prep 의 문서 단위 20 이 아님 — §18.11)
BANDS = 16
ROWS = 4
SLOTS = BANDS * ROWS
_DIGITS = re.compile(r"\d")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def material(rec: dict[str, Any], *, with_options: bool = True) -> tuple[str, list[str]] | None:
    """(질문 또는 지시 원문, 보기 원문들). 질문·지시가 모두 비면 None(= 글 없음)."""
    p = rec.get("prompt") or {}
    q = p.get("question")
    if not (isinstance(q, str) and q.strip()):
        q = p.get("instruction")
    if not (isinstance(q, str) and q.strip()):
        return None
    opts: list[str] = []
    if with_options:
        opts = [str(o.get("text") or "") for o in p.get("options") or [] if isinstance(o, dict)]
    return q, opts


def skip_reason(raw_q: str, raw_opts: list[str], nd: Any | None) -> str | None:
    """짧은 글 규칙(§18.11 3-2 — **정규화 전** 글로): `no_text`(어절 0)·`too_few_words`(어절 < short_min_words)·`answer_token_only`(어절이 전부 답 토큰 어휘 — v1 처럼 숫자를 뺀 뒤 대조).
    nd 가 없으면(overlap) `no_text` 만 가름."""
    words = " ".join([raw_q, *raw_opts]).split()
    if not words:
        return "no_text"
    if nd is None:
        return None
    if len(words) < nd.short_min_words:
        return "too_few_words"
    vocab = set(nd.answer_token_vocab)
    if vocab and all(_DIGITS.sub("", w) in vocab for w in words):
        return "answer_token_only"
    return None


def stem_norm(raw_q: str) -> str:
    return N.norm(raw_q)


def compose(stem: str, opts_norm: list[str]) -> tuple[str, int, str]:
    """(대조 글, 길이 L, kind). 보기가 있으면 정렬해 잇는다."""
    if opts_norm:
        text = stem + Q.Q_SEP + Q.OPT_SEP.join(sorted(opts_norm))
        return text, len(stem) + sum(len(o) for o in opts_norm), "mc"
    return stem, len(stem), "q"


def shingle_hashes(text: str) -> set[int]:
    """MinHash 입력 — 글자 5-그램 crc32(결정적). 5자 미만이면 글 전체 하나."""
    n = SHINGLE_N
    if len(text) < n:
        return {zlib.crc32(text.encode("utf-8"))} if text else set()
    crc = zlib.crc32
    return {crc(text[i : i + n].encode("utf-8")) for i in range(len(text) - n + 1)}


def bands_of(text: str) -> list[int] | None:
    sig = MH.oph_signature(shingle_hashes(text), SLOTS)
    return None if sig is None else MH.band_keys(sig, BANDS, ROWS)


def exact_key(text: str) -> str:
    return "sha256:" + sha(text)
