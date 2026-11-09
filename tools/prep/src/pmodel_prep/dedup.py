# SPDX-License-Identifier: Apache-2.0
"""정확·근접 중복(docs/tools/prep.md §17.6, D2-0323 ⑦⑧).

비교 글: 정제 산출 본문에서 가상 값·법원식 자리(속성 `surrogate`·`court_masked`)를 고정 글자 U+FFFC 하나로 되돌린 글 — 같은 원문의 두 사본이
가상 값만 달라 갈리지 않게. 정확 중복 = 비교 글의 정규화(NFC·공백 제거) sha256 이 같은 문서끼리. 근접 중복 = 조각(정규화 NFC·공백·문장부호 제거한 글자
20-그램)의 MinHash → LSH 밴드 후보 → **정확 Jaccard ≥ 문턱인 쌍만 간선** → 연결 성분.

MinHash 는 한 번 훑기(one-permutation hashing, 칸 수 = 설정 `bands × rows` — 칸 = 해시 mod 칸 수, 빈 칸은 다음 칸 값을 빌려 채움: 규칙 판 `oph-rot-1`)로
만든다: 조각마다 해시 함수를 칸 수만큼 돌리는 것은 순수 파이썬으로 문서당 수십 ms 라 큰 원천에 맞지 않아서다(밴드 `bands × rows` 와 후보 확률 식은 그대로 — 명목값).
조각 해시는 `zlib.crc32`(결정적 — 파이썬 `hash()` 는 실행마다 달라 쓰지 않음), 정확 Jaccard 는 64비트 blake2b 조각 집합으로 잼.
"""

from __future__ import annotations

import difflib
import hashlib
import heapq
import re
import unicodedata
import zlib
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

PLACEHOLDER = "￼"
SHINGLE_N = 20
_NONWORD = re.compile(r"[\W_]+")
_FULL = (1 << 32) - 1


def compare_text(text: str, spans: Iterable[Iterable[Any]]) -> str:
    """가상 값·법원식 자리를 U+FFFC 하나로 되돌린 글 — 겹치는 구간은 합쳐서 하나로."""
    zs = merge_spans(spans)
    if not zs:
        return text
    out: list[str] = []
    cur = 0
    for s, e in zs:
        out.append(text[cur:s])
        out.append(PLACEHOLDER)
        cur = e
    out.append(text[cur:])
    return "".join(out)


def merge_spans(spans: Iterable[Iterable[Any]]) -> list[tuple[int, int]]:
    out: list[list[int]] = []
    for s, e, *_ in sorted((int(x[0]), int(x[1])) for x in map(list, spans)):
        if e <= s:
            continue
        if out and s < out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(a, b) for a, b in out]


def to_output_coord(spans: Iterable[Iterable[Any]], p: int) -> int:
    """비교 글 위치 → 출력 본문 위치(바꾼 자리가 U+FFFC 한 글자로 줄어든 만큼 되돌림). 자리 하나 = 비교 글에서 한 글자."""
    shift = 0
    for s, e in merge_spans(spans):
        c = s - shift  # 이 자리의 U+FFFC 가 비교 글에서 놓인 위치
        if c < p:
            shift += (e - s) - 1
        else:
            break
    return p + shift


def exact_hash(cmp_text: str) -> str:
    s = "".join(unicodedata.normalize("NFC", cmp_text).split())
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def shingle_text(cmp_text: str) -> str:
    return _NONWORD.sub("", unicodedata.normalize("NFC", cmp_text))


def shingle_crc(norm: str) -> set[int]:
    n = SHINGLE_N
    if len(norm) < n:
        return {zlib.crc32(norm.encode("utf-8"))} if norm else set()
    crc = zlib.crc32
    return {crc(norm[i : i + n].encode("utf-8")) for i in range(len(norm) - n + 1)}


SIGNATURE_NAME = "oph-rot-1"  # 규칙 판 이름 — 한 번 훑기 + 회전 채우기(prep.md §17.6, marks.json.rules.near_dup.signature)
SHINGLE_HASH_NAME = "crc32"

_CASE = re.compile(r"\d{2,4}\s*[가-힣]{1,5}\s*\d+(?:\s*[,·]\s*\d+)*")


def legal_identity(
    text: str, metadata: dict[str, Any]
) -> tuple[tuple[str, ...], str | None, str | None]:
    """인용 목록이 아닌 원천의 주 사건번호/제목. 알 수 없는 법원·일자는 None."""
    src = metadata.get("src") or {}
    value = (
        src.get("사건번호")
        or src.get("file_stem")
        or metadata.get("case_number")
        or text.split("\n\n", 1)[0]
    )
    cases = tuple(sorted({re.sub(r"\s+", "", m.group()) for m in _CASE.finditer(str(value))}))
    court = src.get("법원명") or metadata.get("court")
    date = src.get("선고일자") or metadata.get("judgment_date")
    return cases, str(court) if court else None, str(date) if date else None


def unmatched_max(a: str, b: str) -> int:
    """고정 순서 SequenceMatcher의 한쪽에만 있는 최장 구간. 반복 횟수도 남긴다."""
    a, b = sorted((a, b))  # 대칭 판정: 호출 방향에 따른 greedy 정렬 차이를 없앰.
    pa = pb = largest = 0
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=True).get_matching_blocks():
        largest = max(largest, i - pa, j - pb)
        pa, pb = i + n, j + n
    return largest


def unmatched_exceeds(a: str, b: str, limit: int) -> bool:
    """정확히 `unmatched_max(a, b) > limit` 와 같은 불리언 — 다만 끝까지 구하지 않고 답이 정해지면 멈춘다.

    왜 같은가: `get_matching_blocks` 는 구간 (alo, ahi, blo, bhi) 에서 `find_longest_match` 로 최장 일치 하나를 찾아 양옆 구간으로 재귀한다
    (양쪽이 비지 않은 옆 구간만 쌓음). 일치 블록 사이의 빈틈(= `unmatched_max` 가 재는 `i - pa`, `j - pb`; 맞닿은 블록의 병합은 틈 0 이라 무관, 끝 sentinel 포함)은
    재귀 나무의 「잎」 구간과 일대일이다 — 잎 = 일치가 없는(k == 0) 구간이거나 한쪽이 빈 채 남은 구간이고, 틈의 크기는 그 구간의 max(a쪽 길이, b쪽 길이).
    그러므로 (1) 구간의 두 길이가 모두 limit 이하이면 그 안의 어떤 틈도 limit 이하라 더 볼 필요가 없고, (2) 한쪽이 빈 구간이나 k == 0 인 구간의 긴 쪽이 limit 초과이면 곧 True.
    같은 SequenceMatcher(같은 b2j·autojunk)에 같은 `find_longest_match(alo, ahi, blo, bhi)` 만 부르므로 찾는 블록은 difflib 과 같고, 구간은 서로 독립이라 보는 순서는 결과와 무관."""
    if limit < 0:
        return True  # unmatched_max 는 0 이상
    if max(len(a), len(b)) <= limit:
        return False  # 어떤 틈도 더 긴 글의 길이를 넘을 수 없음
    a, b = sorted((a, b))
    sm = difflib.SequenceMatcher(None, a, b, autojunk=True)
    # 작은 구간부터(비용이 작은 구간에서 먼저 True 를 찾음) — 순서는 결과와 무관
    heap: list[tuple[int, int, int, int, int]] = [(len(a) * len(b), 0, len(a), 0, len(b))]
    while heap:
        _area, alo, ahi, blo, bhi = heapq.heappop(heap)
        # 힙에는 두 길이 중 하나가 limit 초과인 구간만 들어 있다(뿌리는 위 길이 검사, 나머지는 아래 쌓을 때 거름)
        if alo == ahi or blo == bhi:
            return True
        i, j, k = sm.find_longest_match(alo, ahi, blo, bhi)
        if k == 0:
            return True
        for sub in ((alo, i, blo, j), (i + k, ahi, j + k, bhi)):
            if max(sub[1] - sub[0], sub[3] - sub[2]) > limit:
                heapq.heappush(heap, ((sub[1] - sub[0]) * (sub[3] - sub[2]), *sub))
    return False


def guard_pair(a: str, b: str, ia: Any, ib: Any, sa: str, sb: str, guard: Any) -> bool:
    return guard_decide(a, b, ia, ib, sa, sb, guard)[0]


def guard_decide(
    a: str, b: str, ia: Any, ib: Any, sa: str, sb: str, guard: Any
) -> tuple[bool, str]:
    """(합쳐도 되나, 이유) — 이유 "too_long" 은 설정 `max_compare_chars` 를 넘어 글자 대조 없이 합치지 않은 쌍(셈을 따로 남김)."""
    ok = _guard_rules(a, b, ia, ib, sa, sb, guard)
    return (ok, "") if isinstance(ok, bool) else (False, ok)


def _guard_rules(a: str, b: str, ia: Any, ib: Any, sa: str, sb: str, guard: Any) -> bool | str:
    if guard is None:
        return True
    if min(len(a), len(b)) / max(len(a), len(b), 1) < guard.length_ratio_min:
        return False
    if sa in guard.legal_sources or sb in guard.legal_sources:
        if not ia[0] or ia[0] != ib[0]:
            return False
        if any(x and y and x != y for x, y in zip(ia[1:], ib[1:], strict=True)):
            return False
    cap = getattr(guard, "max_compare_chars", None)
    if cap is not None and max(len(a), len(b)) > cap:
        return "too_long"  # 거대 문서 쌍 — 대조가 몇 시간씩 걸려 보수적으로 둘 다 남김(D2-0409)
    return not unmatched_exceeds(a, b, guard.max_unmatched_chars)


def oph_signature(hs: set[int], slots: int) -> list[int] | None:
    """한 번 훑기 MinHash — `slots` 칸(= 설정 `near_dup.bands × near_dup.rows`, 코드 상수가 아님). 빈 칸은 다음 칸(원형) 값에 칸 거리를 더해 채움(회전 densification)."""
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
    """밴드마다 `rows` 개 값을 묶은 64비트 키(밴드 번호를 섞어 서로 다른 밴드 키가 겹치지 않게)."""
    out = []
    for b in range(bands):
        h = hashlib.blake2b(digest_size=8)
        h.update(b.to_bytes(2, "big"))
        for v in sig[b * rows : (b + 1) * rows]:
            h.update(int(v).to_bytes(8, "big"))
        out.append(int.from_bytes(h.digest(), "big"))
    return out


def shingle_set64(norm: str) -> frozenset[int]:
    """정확 Jaccard 용 64비트 조각 집합."""
    n = SHINGLE_N
    if len(norm) < n:
        return frozenset(
            {int.from_bytes(hashlib.blake2b(norm.encode("utf-8"), digest_size=8).digest(), "big")}
            if norm
            else ()
        )
    return frozenset(
        int.from_bytes(
            hashlib.blake2b(norm[i : i + n].encode("utf-8"), digest_size=8).digest(), "big"
        )
        for i in range(len(norm) - n + 1)
    )


def shingle_set_text(norm: str) -> frozenset[str]:
    """정확 Jaccard 용 조각 집합 — 조각(글자 20-그램) **글 자체**의 집합. `shingle_set64`(조각마다 blake2b 64비트 값)와 Jaccard 가 같다(두 서로 다른 조각이
    같은 64비트 값이 되는 충돌이 없는 한 — 쌍마다 확률 ≈ 조각 수² / 2⁶⁴ ≈ 1e-13). 값을 만들 때 해시 호출이 없어 10배 남짓 빠르다 — 근접 검증(cross D3)이 씀."""
    n = SHINGLE_N
    if len(norm) < n:
        return frozenset((norm,)) if norm else frozenset()
    return frozenset({norm[i : i + n] for i in range(len(norm) - n + 1)})


def jaccard(a: frozenset[Any], b: frozenset[Any]) -> float:
    if not a and not b:
        return 1.0
    k = len(a & b)
    return k / (len(a) + len(b) - k)


def candidate_prob(j: float, bands: int, rows: int) -> float:
    """Jaccard j 인 쌍이 LSH 후보가 될 확률 1 − (1 − j^rows)^bands."""
    return 1 - (1 - j**rows) ** bands


class UnionFind:
    def __init__(self) -> None:
        self.p: dict[int, int] = {}

    def find(self, x: int) -> int:
        p = self.p
        p.setdefault(x, x)
        r = x
        while p[r] != r:
            r = p[r]
        while p[x] != r:
            p[x], x = r, p[x]
        return r

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)

    def groups(self) -> dict[int, list[int]]:
        g: dict[int, list[int]] = defaultdict(list)
        for x in list(self.p):
            g[self.find(x)].append(x)
        return g
