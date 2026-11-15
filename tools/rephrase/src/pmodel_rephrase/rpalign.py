# SPDX-License-Identifier: Apache-2.0
"""문장 맞대기(판정 갈래 `aligned` — 엔진 설계 §E9.10 (나), D2-0468 ④) — 원문과 다르게쓴 글을 문장으로 나눠 순서를 지키며 짝 표를 짓는다(결정적).

`context` 플러그인 `rp.align` 이 이 표를 판정·망침 칸 프롬프트 자리 `aligned_pairs` 로 준다. 판정 방식 비교(회차 3) 때는 판정 변형 `judge_variants/aligned` 만 썼고,
판 2.14(D2-0486 ① 채택 — 회차 4)부터 묶음 `plugins.context` 에 올라 `generate` 판정 칸이 쓴다(변형 폴더는 `prompts/judge.user.txt`·`schemas/judge.schema.json` 으로 옮김).
등록은 새 모듈(`plugins_judge`)에 그대로 둔다 — 요청 쪽 모듈(`plugins_request`·`rpreq`)의 import 닫힘 지문이 흔들리지 않게(GE68).

- 문장 나누기: 엔진 사실 검사기의 문장 조각(`factcheck._sentences` — 코드·표 줄 제외, 마침표류 뒤 공백·줄바꿈에서 자름; 다르게쓰기 C1 검사 `sentcheck`·`rpcheck` 가 쓰는 같은 자)
- 맞대기: 순서를 지키는 동적 계획(1:1·2:1·1:2 짝, 1:0 = 후보에 없음, 0:1 = 원문에 없음). 짝 점수 = 공백 뺀 글자 2-그램 자카드, 문턱 `MIN_SIM` 미만은 짝으로 안 봄.
  같은 점수면 이동 순서(1:1 → 2:1 → 1:2 → 1:0 → 0:1)로 정해 결과가 언제나 같다.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ._vendor.pmodel_gen import factcheck as FC  # noqa: N812 — 모듈 별칭

RPALIGN_VERSION = "ra-1"
MIN_SIM = 0.15
#: 표에 싣는 문장 길이 상한(글자) — 프롬프트가 지나치게 길어지지 않게(원문·후보 전문은 따로 실림)
CLIP = 300
MOVES = ((1, 1), (2, 1), (1, 2), (1, 0), (0, 1))


def sentences(text: str) -> list[str]:
    return FC._sentences(text or "", strip_quotes=False)


def _grams(s: str) -> set[str]:
    t = "".join(s.split())
    return {t[i : i + 2] for i in range(len(t) - 1)} if len(t) > 1 else ({t} if t else set())


def sim(a: str, b: str) -> float:
    x, y = _grams(a), _grams(b)
    return len(x & y) / len(x | y) if x | y else 0.0


def align(src: Sequence[str], out: Sequence[str]) -> list[tuple[list[int], list[int], float]]:
    """원문 문장 번호 목록 ↔ 후보 문장 번호 목록 짝(순서대로). 빠진 쪽은 빈 목록, 점수는 짝의 2-그램 자카드(빈 쪽이면 0)."""
    n, m = len(src), len(out)
    neg = float("-inf")
    best = [[neg] * (m + 1) for _ in range(n + 1)]
    back: list[list[tuple[int, int] | None]] = [[None] * (m + 1) for _ in range(n + 1)]
    best[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            if best[i][j] == neg:
                continue
            for di, dj in MOVES:
                a, b = i + di, j + dj
                if a > n or b > m:
                    continue
                if di and dj:
                    s = sim(" ".join(src[i:a]), " ".join(out[j:b]))
                    if s < MIN_SIM:
                        continue
                    gain = s
                else:
                    gain = 0.0
                v = best[i][j] + gain
                if v > best[a][b] + 1e-12:
                    best[a][b] = v
                    back[a][b] = (di, dj)
    pairs: list[tuple[list[int], list[int], float]] = []
    i, j = n, m
    while i or j:
        step = back[i][j]
        assert step is not None
        di, dj = step
        si, sj = list(range(i - di, i)), list(range(j - dj, j))
        score = (
            sim(" ".join(src[k] for k in si), " ".join(out[k] for k in sj)) if si and sj else 0.0
        )
        pairs.append((si, sj, round(score, 4)))
        i, j = i - di, j - dj
    pairs.reverse()
    return pairs


def _clip(s: str) -> str:
    s = " ".join(s.split())
    return s if len(s) <= CLIP else s[: CLIP - 1] + "…"


def pair_table(source: str, candidate: str) -> tuple[str, int]:
    """판정 프롬프트에 싣는 짝 표 글과 짝 수."""
    src, out = sentences(source), sentences(candidate)
    lines: list[str] = []
    for k, (si, sj, _s) in enumerate(align(src, out), start=1):
        a = " ".join(src[x] for x in si)
        b = " ".join(out[x] for x in sj)
        left = f"원문[{','.join(str(x + 1) for x in si)}] 「{_clip(a)}」" if si else "(원문에 없음)"
        right = (
            f"후보[{','.join(str(x + 1) for x in sj)}] 「{_clip(b)}」" if sj else "(후보에 없음)"
        )
        lines.append(f"짝 {k}: {left} ↔ {right}")
    return "\n".join(lines), len(lines)


def align_context(ctx: Any, cell: str, text: str | None) -> dict[str, Any]:
    """`context` 플러그인 `rp.align` — 판정·망침 칸의 자리 `aligned_pairs`(짝 표)·`pair_count`(짝 수). 그 밖 칸은 자리 없음."""
    if cell not in ("judge", "probe") or text is None:
        return {}
    table, n = pair_table(ctx.unit.text, text)
    return {"aligned_pairs": table, "pair_count": str(n)}


__all__ = ["MIN_SIM", "RPALIGN_VERSION", "align", "align_context", "pair_table", "sentences", "sim"]
