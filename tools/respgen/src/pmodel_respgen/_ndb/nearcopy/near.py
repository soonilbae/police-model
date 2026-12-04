# SPDX-License-Identifier: Apache-2.0
# ruff: noqa — 출처 파일(pbench)의 별칭·기호·서식을 바이트 그대로 둠(생성된 사본)
"""pbench `near.py` 의 공용 사본(mix ndb-1 — docs/tools/mix.md §54.1). 생성된 파일 — 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/near.py 의 TMPL_RULE, SHINGLE_N, BANDS, ROWS, SLOTS, GEN_MIN_BAND_HITS, GEN_LEN_RATIO, _DIGITS, sha, skip_reason, compose, shingle_hashes, bands_of, exact_key.
다시 만들기 `python -m pmodel_mix toolspec --sync-copies` · 대조 `toolspec --check` · 시험 tests/test_mix_ndb.py(소스 sha256).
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
GEN_MIN_BAND_HITS = 3  # final_gen — 색인(글 없음)과 밴드 열쇠가 이만큼 겹치면 근접으로 봄(정확 Jaccard 를 낼 글이 없어 밴드 적중 수로 갈음)
GEN_LEN_RATIO = 0.5  # …그리고 두 글 길이 비(짧은 ÷ 긴)가 이 이상
_DIGITS = re.compile(r"\d")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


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
