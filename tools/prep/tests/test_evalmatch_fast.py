# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101, S311, E501 — 시험: 결정적 가짜 글을 위한 random·긴 줄
"""평가 대조의 가속 경로(numpy 창 해시·걸러내기 비트맵·지연 위치표)가 순수 파이썬 기준과 **같은 값**을 내는지 — 가짜 글만.

기준 = 가속 전 구현을 그대로 옮긴 함수(아래 `_ref_*`). 가속을 끈 경로(`EM.np = None`)와 켠 경로 둘 다 기준과 같아야 한다."""

from __future__ import annotations

import random
import re
from collections import defaultdict
from pathlib import Path

import pytest
from pmodel_prep import evalmatch as EM
from pmodel_prep.shards import write_sharded

SYL = [chr(0xAC00 + 11 * i) for i in range(300)]


def _ref_norm_with_map(s: str) -> tuple[str, EM.NormMap]:
    s = EM.nfc(s)
    low = s.lower()
    if len(low) != len(s):
        parts, ns, os_, ls, npos = [], [], [], [], 0
        for i, ch in enumerate(s):
            kept = re.sub(r"[\W_]+", "", ch.lower())
            if kept:
                ns.append(npos)
                os_.append(i)
                ls.append(1)
                parts.append(kept[0])
                npos += 1
        return "".join(parts), EM.NormMap(ns, os_, ls, s)
    ns, os_, ls, parts = [], [], [], []
    npos = 0
    for m in EM._KEEP.finditer(low):
        ns.append(npos)
        os_.append(m.start())
        ls.append(m.end() - m.start())
        parts.append(m.group())
        npos += m.end() - m.start()
    return "".join(parts), EM.NormMap(ns, os_, ls, s)


def _ref_find(ix: EM.EvalIndex, norm: str, nmap: EM.NormMap) -> list[EM.Match]:
    w = ix.w
    if len(norm) < w or not ix.win:
        return []
    out: list[EM.Match] = []
    covered: dict[int, int] = defaultdict(int)
    for j, h in enumerate(EM._window_hashes_py(norm, w)):
        hits = ix.win.get(h)
        if not hits:
            continue
        for packed in hits:
            sid, pe = packed >> 24, packed & 0xFFFFFF
            if j < covered[sid]:
                continue
            seg = ix.segs[sid]
            if seg.norm[pe : pe + w] != norm[j : j + w]:
                continue
            a, b = pe, pe + w
            c, d = j, j + w
            while a > 0 and c > 0 and seg.norm[a - 1] == norm[c - 1]:
                a -= 1
                c -= 1
            while b < len(seg.norm) and d < len(norm) and seg.norm[b] == norm[d]:
                b += 1
                d += 1
            covered[sid] = d
            out.append(
                EM.Match(
                    seg.eval_idx,
                    seg.kind,
                    seg.nmap.orig(a),
                    seg.nmap.orig(b, end=True),
                    nmap.orig(c),
                    nmap.orig(d, end=True),
                    d - c,
                    segment_id=sid,
                )
            )
    return out


def _text(r: random.Random, n_words: int, extra: str = "") -> str:
    pool = SYL + list("abcDEF123İÅé") + list(extra)
    words = ["".join(r.choice(pool) for _ in range(r.randint(1, 5))) for _ in range(n_words)]
    sep = [" ", "  ", "\n", ", ", ". ", "_", "ㅡ"]
    return "".join(w + r.choice(sep) for w in words)


def test_window_hashes_numpy_equals_python_for_every_length_and_width() -> None:
    if EM.np is None:
        pytest.skip("numpy 없음")
    r = random.Random(5)
    for length in (1, 2, 11, 12, 13, 50, 127, 128, 129, 400, 5000):
        s = "".join(r.choice(SYL + list("aZ9\U0001f600߿ࠀ￿")) for _ in range(length))
        for w in (1, 2, 12, 40, 50, 128):
            if length < w:
                assert EM.window_hashes(s, w) == []
                continue
            assert EM._window_hashes_np(s, w).tolist() == EM._window_hashes_py(s, w), (length, w)
            assert EM.window_hashes(s, w) == EM._window_hashes_py(s, w)


def test_lazy_norm_map_equals_eager_table_including_length_changing_lowercase() -> None:
    r = random.Random(6)
    for i in range(300):
        s = _text(r, r.randint(0, 60), extra="İ" if i % 5 == 0 else "")
        n1, m1 = EM.norm_with_map(s)
        n2, m2 = _ref_norm_with_map(s)
        assert n1 == n2
        if "İ" not in s:  # İ(소문자로 길이가 변하는 글자)가 없으면 norm_win 과도 같다
            assert n1 == EM.norm_win(s)
        for p in range(0, len(n2) + 1, max(1, len(n2) // 17)):
            assert m1.orig(p) == m2.orig(p) and m1.orig(p, end=True) == m2.orig(p, end=True), (i, p)
        m1.orig(0)
        assert (m1.norm_starts, m1.orig_starts, m1.lens) == (
            m2.norm_starts,
            m2.orig_starts,
            m2.lens,
        )


@pytest.mark.parametrize("use_numpy", [True, False])
def test_find_matches_equals_reference_with_and_without_acceleration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, use_numpy: bool
) -> None:
    if use_numpy and EM.np is None:
        pytest.skip("numpy 없음")
    if not use_numpy:
        monkeypatch.setattr(EM, "np", None)
    r = random.Random(8)
    recs = []
    segs: list[str] = []
    for i in range(60):
        stem = _text(r, r.randint(4, 12))
        passage = _text(r, r.randint(20, 80))
        segs += [stem, passage]
        recs.append(
            {
                "id": f"qa:e:{i}",
                "source": "e",
                "prompt": {
                    "question": stem,
                    "instruction": None,
                    "options": [{"text": _text(r, 3), "src_pos": 0}],
                    "context_mode": "none",
                },
                "answer": {"text": None, "choice_index": 0},
                "evidence": [{"text": passage}],
                "metadata": {},
            }
        )
    d = tmp_path / "qa"
    write_sharded(d / "records", recs, 100)
    for w in (12, 30):
        ix = EM.build_index([d], {x["id"] for x in recs}, w)
        assert ix.win
        hits = 0
        for k in range(120):
            base = _text(r, r.randint(2, 200))
            if k % 3 == 0:  # 평가 구간을 심은 학습 글
                seg = r.choice(segs)
                cut = r.randint(0, max(0, len(seg) - 1))
                base = (
                    base[: len(base) // 2]
                    + seg[cut : cut + r.randint(10, 400)]
                    + base[len(base) // 2 :]
                )
            if k % 7 == 0:
                base = base.upper()
            norm, nmap = EM.norm_with_map(base)
            got = EM.find_matches(ix, norm, nmap)
            norm2, nmap2 = _ref_norm_with_map(base)
            assert norm == norm2
            want = _ref_find(ix, norm2, nmap2)
            assert got == want, (w, k)
            hits += bool(want)
        assert hits >= 10, "시험 글에 일치가 실제로 있어야 뜻이 있음"
