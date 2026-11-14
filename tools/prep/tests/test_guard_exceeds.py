# SPDX-License-Identifier: Apache-2.0
"""`dedup.unmatched_exceeds` 는 `unmatched_max(a, b) > limit` 와 정확히 같은 불리언이어야 한다 — 무작위 쌍 성질 시험 + 변이 음성 대조.

가짜 글만 쓴다. 쌍 종류: 짧은 글·긴 글·거의 같은 글(여러 크기의 수정)·한글 비슷한 문자 집합·반복 글(difflib 의 autojunk 가 인기 글자를 버려 일치가 안 잡히는 경우)·한쪽이 빈 글.
"""

from __future__ import annotations

import inspect
import random
import textwrap
from collections.abc import Callable
from types import SimpleNamespace

from pmodel_prep import cross as CX
from pmodel_prep import cross_par as PAR
from pmodel_prep import dedup as DD

LIMITS = (0, 1, 5, 20, 80, 300)

HANGUL = [chr(c) for c in range(0xAC00, 0xAC00 + 60)]
LATIN = list("abcdefghij")
DIGITS = list("0123456789 ")


def _rand_text(rng: random.Random, n: int, alpha: list[str]) -> str:
    return "".join(rng.choice(alpha) for _ in range(n))


def _edit(rng: random.Random, s: str, edits: int, size: int, alpha: list[str]) -> str:
    for _ in range(edits):
        if not s:
            break
        p = rng.randrange(len(s))
        kind = rng.choice("rid")
        chunk = _rand_text(rng, rng.randint(1, size), alpha)
        if kind == "r":
            s = s[:p] + chunk + s[p + len(chunk) :]
        elif kind == "i":
            s = s[:p] + chunk + s[p:]
        else:
            s = s[:p] + s[p + len(chunk) :]
    return s


def make_pairs(seed: int, n: int) -> list[tuple[str, str]]:
    rng = random.Random(seed)
    pairs: list[tuple[str, str]] = []
    for _ in range(n):
        alpha = rng.choice([HANGUL, LATIN, DIGITS, HANGUL + LATIN])
        kind = rng.choice(
            ["short", "long", "near", "near", "near", "rep", "empty", "diss", "block"]
        )
        if kind == "short":
            a = _rand_text(rng, rng.randint(0, 40), alpha)
            b = _rand_text(rng, rng.randint(0, 40), alpha)
        elif kind == "long":
            a = _rand_text(rng, rng.randint(150, 900), alpha)
            b = _rand_text(rng, rng.randint(150, 900), alpha)
        elif kind == "near":
            a = _rand_text(rng, rng.randint(150, 2500), alpha)
            b = _edit(rng, a, rng.randint(0, 12), rng.choice([2, 10, 40, 100, 250]), alpha)
        elif kind == "rep":
            unit = _rand_text(rng, rng.randint(1, 6), alpha)
            a = unit * rng.randint(30, 300)
            b = _edit(rng, a, rng.randint(0, 4), 30, alpha) if rng.random() < 0.7 else a
        elif kind == "empty":
            a = _rand_text(rng, rng.randint(0, 200), alpha)
            b = ""
        elif kind == "diss":  # 길이는 같고 내용은 다른 글(길이 비율 문턱은 통과하는 모양)
            n_ = rng.randint(200, 1500)
            a, b = _rand_text(rng, n_, alpha), _rand_text(rng, n_, alpha)
        else:  # 큰 덩어리 둘을 서로 다른 순서로 이은 글 — 재귀가 깊어지는 모양
            x = _rand_text(rng, rng.randint(60, 400), alpha)
            y = _rand_text(rng, rng.randint(60, 400), alpha)
            z = _rand_text(rng, rng.randint(0, 150), alpha)
            a, b = x + z + y, y + z + x
        if rng.random() < 0.5:
            a, b = b, a
        pairs.append((a, b))
    return pairs


_TRUTH: dict[int, int] = {}  # 쌍 번호 → unmatched_max (기준값은 비싸므로 한 번만)


def _mismatches(
    fn: Callable[[str, str, int], bool], pairs: list[tuple[str, str]], first_only: bool = False
) -> list[tuple[int, int]]:
    bad: list[tuple[int, int]] = []
    for idx, (a, b) in enumerate(pairs):
        key = hash((a, b))
        if key not in _TRUTH:
            _TRUTH[key] = DD.unmatched_max(a, b)
        m = _TRUTH[key]
        for t in LIMITS:
            if fn(a, b, t) != (m > t):
                bad.append((idx, t))
                if first_only:
                    return bad
    return bad


def test_exceeds_equals_unmatched_max_greater_than_limit_on_random_pairs() -> None:
    pairs = make_pairs(20261109, 3000)
    assert _mismatches(DD.unmatched_exceeds, pairs) == []
    # 시험이 자기 자를 의심: 두 판정이 모두 나오는 문턱이 실제로 섞여 있어야 한다(한쪽으로 쏠린 표본이면 아무것도 못 잡음)
    flags = [DD.unmatched_exceeds(a, b, 80) for a, b in pairs]
    assert 0.1 < sum(flags) / len(flags) < 0.9


def test_exceeds_edge_cases() -> None:
    assert DD.unmatched_exceeds("", "", -1) is True  # unmatched_max 는 0 이상
    assert DD.unmatched_exceeds("", "", 0) is False
    assert DD.unmatched_exceeds("abc", "", 2) is True
    assert DD.unmatched_exceeds("abc", "", 3) is False
    # 반복 글: 인기 글자는 b2j 에서 빠지지만 최장 일치를 양쪽으로 넓히는 단계가 이어 붙이므로 같은 글은 0 이어야 하고, 사이에 낀 수정은 그 값 그대로 반영
    rep = "ab" * 300
    edited = rep[:500] + "xyz" + rep[500:]
    assert DD.unmatched_max(rep, rep) == 0
    assert DD.unmatched_exceeds(rep, rep, 0) is False
    m = DD.unmatched_max(rep, edited)
    assert DD.unmatched_exceeds(rep, edited, m) is False
    assert DD.unmatched_exceeds(rep, edited, m - 1) is True
    for a, b in make_pairs(7, 200):  # 호출 방향 대칭
        assert DD.unmatched_exceeds(a, b, 80) == DD.unmatched_exceeds(b, a, 80)


def test_guard_pair_uses_exact_predicate() -> None:
    guard = SimpleNamespace(length_ratio_min=0.95, max_unmatched_chars=80, legal_sources=())
    ident = ((), None, None)
    for a, b in make_pairs(11, 600):
        ratio_ok = min(len(a), len(b)) / max(len(a), len(b), 1) >= 0.95
        want = ratio_ok and DD.unmatched_max(a, b) <= 80
        assert DD.guard_pair(a, b, ident, ident, "x", "y", guard) == want


def _mutant(old: str, new: str) -> Callable[[str, str, int], bool]:
    src = textwrap.dedent(inspect.getsource(DD.unmatched_exceeds))
    assert src.count(old) == 1, old
    ns: dict[str, object] = {}
    exec(src.replace(old, new), vars(DD), ns)  # noqa: S102 — 제품 소스의 한 글자를 바꾼 변이(시험 전용)
    return ns["unmatched_exceeds"]  # type: ignore[return-value]


def test_negative_control_broken_pruning_is_caught() -> None:
    pairs = make_pairs(20261109, 3000)
    # 옆 구간을 쌓는 문턱을 한 칸 어긋나게(> → >=): limit 와 정확히 같은 틈을 가진 구간을 잘못 센다
    m1 = _mutant("sub[3] - sub[2]) > limit:", "sub[3] - sub[2]) >= limit:")
    assert _mismatches(m1, pairs, first_only=True)
    m1b = _mutant("sub[3] - sub[2]) > limit:", "sub[3] - sub[2]) > limit + 1:")
    assert _mismatches(m1b, pairs, first_only=True)
    # 잎 판정을 건너뜀: 일치가 없는 구간을 True 로 보지 않음
    m2 = _mutant("if k == 0:\n            return True", "if k == 0:\n            continue")
    assert _mismatches(m2, pairs, first_only=True)
    # 처음 자르기를 느슨하게
    m3 = _mutant("max(len(a), len(b)) <= limit", "max(len(a), len(b)) <= limit + 1")
    assert _mismatches(m3, pairs, first_only=True)

    # 길이 차이가 limit 를 넘으면 True 라는 그럴듯한 지름길(틈 하나가 아니라 합이 차이이므로 틀림)
    def shortcut(a: str, b: str, t: int) -> bool:
        return True if abs(len(a) - len(b)) > t else DD.unmatched_exceeds(a, b, t)

    assert _mismatches(shortcut, pairs, first_only=True)


class _FakePool:
    """pool.map 대역 — 조각 나누기를 기록하고 조각 안 판정은 짝수 합이면 True 로 정해 돌려준다(순서 확인용)."""

    def __init__(self) -> None:
        self.items: list[list[list[int]]] = []

    def map(
        self, fn: Callable[..., object], items: list[list[list[int]]], **_kw: object
    ) -> list[dict[str, object]]:
        self.items = items
        return [{"ok": [(x + y) % 2 == 0 for x, y in item]} for item in items]


def test_evaluate_guards_isolates_heaviest_pair_and_keeps_order(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    sizes = {i: 1000 for i in range(400)} | {
        400: 5_000_000,
        401: 4_000_000,
    }  # 곱 비용이 한 쌍에 쏠리는 모양
    store = SimpleNamespace(size=lambda i: sizes[i])
    monkeypatch.setitem(CX._CTX, "store", store)
    qs = sorted({(i, i + 1) for i in range(0, 399)} | {(400, 401), (3, 400)})
    pool = _FakePool()
    got = CX._evaluate_guards(pool, PAR.Control(workers=4), qs, 1)  # type: ignore[arg-type]
    assert got == [(x + y) % 2 == 0 for x, y in qs]  # 질의 순서대로
    flat = [tuple(q) for chunk in pool.items for q in chunk]
    assert sorted(flat) == qs  # 빠짐·중복 없음
    assert pool.items[0] == [[400, 401]]  # 가장 비싼 쌍이 혼자 맨 앞 조각
    assert len(pool.items) >= 4 * 8  # 일꾼 수의 8배 이상 조각(한 쌍이 합을 지배해도)


def test_max_compare_chars_skips_huge_pairs_without_merging() -> None:
    """D2-0409: 둘 중 하나라도 상한을 넘으면 글자 대조 없이 합치지 않음(이유 too_long) — 상한이 없거나 넘지 않으면 옛 판정 그대로."""
    a = "가나다라마바사" * 40
    b = a[:-1] + "아"
    g = SimpleNamespace(length_ratio_min=0.95, max_unmatched_chars=80, legal_sources=())
    assert DD.guard_decide(a, b, None, None, "x", "y", g) == (True, "")
    g_cap = SimpleNamespace(**vars(g), max_compare_chars=len(a))
    assert DD.guard_decide(a, b, None, None, "x", "y", g_cap) == (True, "")
    g_low = SimpleNamespace(**vars(g), max_compare_chars=len(a) - 1)
    assert DD.guard_decide(a, b, None, None, "x", "y", g_low) == (False, "too_long")
    assert DD.guard_pair(a, b, None, None, "x", "y", g_low) is False
