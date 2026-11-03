# SPDX-License-Identifier: Apache-2.0
"""평가 문항 겹침(docs/tools/prep.md §17.7) — 정본 대조 스크립트(`scripts/ops/eval_overlap/overlap.py`)의 창 정규화 `norm_win` 과 같은 정의를
이 도구 안에 직접 둔다(스크립트를 가져다 쓰지 않음 — 운영 스크립트와 도구의 소스 지문을 묶지 않게). 같은 정의임은 시험이 같은 글에 두 함수를 돌려 바이트로 봄.

norm_win(s) = NFC → 소문자 → 파이썬 `re` 의 `[\\W_]+` 를 모두 지움(문장부호·기호·공백·밑줄이 빠지고 글자·숫자만 남음). 정규화 글의 위치는
원래 글 위치로 되돌리는 대응(코드포인트 색인)을 함께 든다 — 평가 좌표·학습 좌표를 원래 글로 적음.

★ 평가 쪽 글은 메모리에만(이 모듈은 어디에도 평가 쪽 글자를 쓰지 않음 — 표시 겹·measures·logs·status·오류 메시지·진행 줄 어디에도).
"""

from __future__ import annotations

import bisect
import hashlib
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .shards import iter_shards

M64 = (1 << 64) - 1
_B = 0x100000001B3 | 1
_KEEP = re.compile(r"[^\W_]+")
STEM_N = 5  # 줄기 Jaccard 의 글자 5-그램(prior-art §5.5 (가))
ANSWER_MIN = 3  # 정규화 뒤 2자 이하인 보기 번호 꼴 답은 쓰지 않음


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def norm_win(s: str) -> str:
    """정본 스크립트와 같은 창 정규화(스크립트 한 줄 `re.sub(r"[\\W_]+", "", nfc(s).lower())`)."""
    return re.sub(r"[\W_]+", "", nfc(s).lower())


class NormMap:
    """정규화 글 위치 → 원래 글 위치. 조각(run)마다 (정규화 시작, 원래 시작, 길이)."""

    __slots__ = ("lens", "norm_starts", "orig_starts", "text")

    def __init__(
        self, norm_starts: list[int], orig_starts: list[int], lens: list[int], text: str
    ) -> None:
        self.norm_starts, self.orig_starts, self.lens, self.text = (
            norm_starts,
            orig_starts,
            lens,
            text,
        )

    def orig(self, npos: int, *, end: bool = False) -> int:
        """정규화 위치 → 원래 위치(구간의 끝이면 그 글자 바로 뒤)."""
        if not self.norm_starts:
            return 0
        q = npos - 1 if end else npos
        i = bisect.bisect_right(self.norm_starts, q) - 1
        i = max(i, 0)
        off = q - self.norm_starts[i]
        return self.orig_starts[i] + off + (1 if end else 0)


def norm_with_map(s: str) -> tuple[str, NormMap]:
    """norm_win(s) 와 같은 글 + 원래 위치 대응. s 는 NFC 라고 가정(출력·입력이 이미 NFC — 아니면 NFC 로 바꾼 글 기준 좌표가 됨)."""
    s = nfc(s)
    low = s.lower()
    if len(low) != len(s):  # 소문자로 길이가 바뀌는 드문 글자 — 글자 단위로
        parts: list[str] = []
        ns: list[int] = []
        os_: list[int] = []
        ls: list[int] = []
        npos = 0
        for i, ch in enumerate(s):
            kept = re.sub(r"[\W_]+", "", ch.lower())
            if kept:
                ns.append(npos)
                os_.append(i)
                ls.append(1)
                parts.append(kept[0])
                npos += 1
        return "".join(parts), NormMap(ns, os_, ls, s)
    ns, os_, ls, parts = [], [], [], []
    npos = 0
    for m in _KEEP.finditer(low):
        ns.append(npos)
        os_.append(m.start())
        ls.append(m.end() - m.start())
        parts.append(m.group())
        npos += m.end() - m.start()
    return "".join(parts), NormMap(ns, os_, ls, s)


def window_hashes(norm: str, w: int) -> list[int]:
    """모든 길이 w 창의 64비트 롤링 해시(다항식 mod 2^64) — 글이 w 보다 짧으면 빈 목록."""
    n = len(norm)
    if n < w:
        return []
    pw = pow(_B, w - 1, 1 << 64)
    h = 0
    codes = [ord(c) for c in norm]
    for c in codes[:w]:
        h = (h * _B + c) & M64
    out = [h]
    for j in range(w, n):
        h = ((h - codes[j - w] * pw) * _B + codes[j]) & M64
        out.append(h)
    return out


def ngram_set(norm: str, n: int = STEM_N) -> set[str]:
    return {norm[i : i + n] for i in range(len(norm) - n + 1)} if len(norm) >= n else set()


def h12(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


# ───────────────────────────── 평가 쪽 색인(메모리에만) ─────────────────────────────


@dataclass
class Seg:
    eval_idx: int
    kind: str  # stem | answer | passage
    norm: str
    nmap: NormMap


@dataclass
class EvalIndex:
    w: int
    refs: list[str] = field(default_factory=list)  # eval_idx → eval_ref(sha256(unit_id) 앞 12자)
    sources: list[str] = field(default_factory=list)
    segs: list[Seg] = field(default_factory=list)
    win: dict[int, list[int]] = field(default_factory=dict)  # 창 해시 → [seg_id << 24 | 위치]
    stems: dict[int, set[str]] = field(default_factory=dict)  # eval_idx → 줄기 5-그램
    stem_inv: dict[str, list[int]] = field(default_factory=dict)  # 5-그램 → [eval_idx]
    answers: dict[int, list[str]] = field(
        default_factory=dict
    )  # eval_idx → 정규화 정답들(길이 ≥ ANSWER_MIN)
    n_items: int = 0


def eval_segments(rec: dict[str, Any]) -> list[tuple[str, str]]:
    """평가 문항 기록 → [(구간 종류, 글)] — 질문 줄기·정답(정답 보기 글·answer.text)·지문(evidence)."""
    out: list[tuple[str, str]] = []
    prompt = rec.get("prompt") or {}
    q = prompt.get("question")
    if isinstance(q, str) and q.strip():
        out.append(("stem", q))
    ans = rec.get("answer") or {}
    t = ans.get("text")
    if isinstance(t, str) and t.strip():
        out.append(("answer", t))
    ci = ans.get("choice_index")
    opts = prompt.get("options") or []
    if isinstance(ci, int) and 0 <= ci < len(opts) and isinstance(opts[ci], dict):
        ot = opts[ci].get("text")
        if isinstance(ot, str) and ot.strip():
            out.append(("answer", ot))
    for ev in rec.get("evidence") or []:
        et = ev.get("text") if isinstance(ev, dict) else None
        if isinstance(et, str) and et.strip():
            out.append(("passage", et))
    return out


def build_index(eval_qa_dirs: list[Path], eval_ids: set[str], w: int) -> EvalIndex:
    ix = EvalIndex(w=w)
    for d in eval_qa_dirs:
        for rec in iter_shards(Path(d) / "records"):
            if rec["id"] not in eval_ids:
                continue
            ei = len(ix.refs)
            ix.refs.append(h12(f"record:{rec['id']}"))
            ix.sources.append(str(rec.get("source") or ""))
            ix.n_items += 1
            for kind, text in eval_segments(rec):
                norm, nmap = norm_with_map(text)
                sid = len(ix.segs)
                ix.segs.append(Seg(ei, kind, norm, nmap))
                for pos, h in enumerate(window_hashes(norm, w)):
                    ix.win.setdefault(h, []).append((sid << 24) | pos)
                if kind == "stem":
                    ng = ngram_set(norm)
                    ix.stems[ei] = ng
                    for g in ng:
                        ix.stem_inv.setdefault(g, []).append(ei)
                elif kind == "answer" and len(norm) >= ANSWER_MIN:
                    ix.answers.setdefault(ei, []).append(norm)
    return ix


@dataclass
class Match:
    eval_idx: int
    kind: str
    e_start: int  # 평가 쪽 원래 글 좌표(질문 줄기·정답·지문 안)
    e_end: int
    t_start: int  # 학습 쪽 원래 글 좌표
    t_end: int
    length: int  # 정규화 글자 수
    segment_id: int | None = None  # 같은 문항·종류의 복수 정답/지문 좌표를 구분


def find_matches(ix: EvalIndex, norm: str, nmap: NormMap) -> list[Match]:
    """학습 글(정규화 `norm`)에서 평가 구간과 하한 w 이상 연속 일치한 가장 긴 구간 — (평가 구간, 학습 글 안 위치) 쌍마다 하나."""
    w = ix.w
    if len(norm) < w or not ix.win:
        return []
    out: list[Match] = []
    covered: dict[int, int] = defaultdict(int)  # seg_id → 이 위치 앞까지는 이미 본 일치의 끝
    for j, h in enumerate(window_hashes(norm, w)):
        hits = ix.win.get(h)
        if not hits:
            continue
        for packed in hits:
            sid, pe = packed >> 24, packed & 0xFFFFFF
            if j < covered[sid]:
                continue
            seg = ix.segs[sid]
            if seg.norm[pe : pe + w] != norm[j : j + w]:
                continue  # 해시 충돌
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
                Match(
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


def stem_jaccard(
    ix: EvalIndex, question: str, min_j: float | None
) -> tuple[list[int], float | None]:
    """학습 질문 칸과 평가 줄기의 5-그램 Jaccard — (min_j 이상인 평가 문항 index 들, 가장 큰 값 | None)."""
    norm = norm_win(question)
    g = ngram_set(norm)
    if not g or not ix.stem_inv:
        return [], None
    shared: dict[int, int] = defaultdict(int)
    for x in g:
        for ei in ix.stem_inv.get(x, ()):
            shared[ei] += 1
    best: float | None = None
    hits: list[int] = []
    for ei, k in shared.items():
        sg = ix.stems[ei]
        jac = k / (len(g) + len(sg) - k)
        if best is None or jac > best:
            best = jac
        if min_j is not None and jac >= min_j:
            hits.append(ei)
    return sorted(hits), best


def answers_in(ix: EvalIndex, ei: int, norm_unit: str) -> bool:
    return any(a in norm_unit for a in ix.answers.get(ei, ()))
