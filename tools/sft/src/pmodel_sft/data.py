# SPDX-License-Identifier: Apache-2.0
"""학습 자료 — 기록 읽기 · 몫 표집 · 렌더·가림 전수(토큰 캐시) · 바퀴 순서 · 걸음 · 장 안 패킹(docs/tools/sft.md §5 — 구현 회차 S1).

- 몫 표집 `records_share`: `sha256("<seed>:pick:<id>")` 오름차순 앞 ⌈share × N⌉ 개(같은 seed 면 작은 몫 ⊂ 큰 몫).
- 길이 초과(토큰 수 > seq_len)는 빼고 셈 — 몫(분모 = 표집한 기록)이 TOO_LONG_MAX_V1 을 넘으면 records_too_long.
- 바퀴 e 의 순서 = `sha256("<seed>:<e>:<id>")` 오름차순(규칙 sft-order-1). 바퀴마다 앞에서 R 개씩 걸음, 끝의 R 미만 나머지는 그 바퀴에서 버림.
  T = E × ⌊N′ ÷ R⌋. 걸음 s 의 기록 = 바퀴 (s−1)÷spe 의 순서에서 ((s−1) mod spe)·R … +R.
- 장 r(장 수 G)은 그 걸음 기록의 r·R/G … (r+1)·R/G 를 순서대로 seq_len 까지 이어 붙임(넘으면 새 시퀀스) — 묶음 꼴은 계산 효율일 뿐 수식에 들지 않음.

토큰 캐시(부분 산출 폴더 `tok/`): ids.i32(int32 LE) · mask.u8(0/1) · index.json — 표집 안·길이 안 기록만, id 순. 완료 표지 done.json(서명 대조).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
from array import array
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .runtime import iter_jsonl_zst, shard_files

ORDER_RULE = "sft-order-1"
PICK_RULE = "sft-pick-1"
#: 길이 초과 몫 상한(계약 상수 — sft.md §5)
TOO_LONG_MAX_V1 = 0.005
#: 문제 기록 id 를 메시지·logs 에 싣는 최대 수(글은 싣지 않음)
REPORT_IDS = 20
BUCKETS = ("domain", "general", "safety")
TOK_DONE = "done.json"


def iter_records(records_dir: Path) -> Iterator[dict[str, Any]]:
    files, _ = shard_files(records_dir, "records")
    for f in files:
        yield from iter_jsonl_zst(f)


def _h(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def pick_ids(ids: list[str], share: float, seed: int) -> set[str]:
    if share >= 1.0:
        return set(ids)
    n = math.ceil(share * len(ids))
    return set(sorted(ids, key=lambda i: (_h(f"{seed}:pick:{i}"), i))[:n])


def epoch_order(ids: list[str], seed: int, epoch: int) -> list[str]:
    return sorted(ids, key=lambda i: (_h(f"{seed}:{epoch}:{i}"), i))


def order_sha(order: list[str]) -> str:
    return _h("\n".join(order))


#: 〔S-full — §42.31 판 1.1〕 학습·검증 공통 분할 규칙(split 명령 — 토크나이저를 쓰지 않아 방식·모델과 독립)
VAL_RULE = "sft-val-1"


def val_count(share: float, n: int) -> int:
    """⌈val_share × N⌉ — 십진 값 그대로 셈(부동소수 곱 0.07 × 100 = 7.000…01 이 8 로 올라가지 않게)."""
    from fractions import Fraction  # noqa: PLC0415

    return math.ceil(Fraction(repr(float(share))) * n)


def val_split(picked: list[str], share: float) -> tuple[list[str], list[str]]:
    """규칙 sft-val-1: 표집한 기록을 sha256("pmodel-sft-val-1|<id>") 오름차순(같으면 id)으로 세워 끝 ⌈share × N⌉ 개 = 검증. 반환 (학습 몫, 검증 몫) — 각각 그 순서."""
    order = sorted(picked, key=lambda i: (_h(f"pmodel-{VAL_RULE}|{i}"), i))
    k = val_count(share, len(order))
    return order[: len(order) - k], order[len(order) - k :]


def ids_sha(ids: list[str] | set[str]) -> str:
    """식별자 집합 해시(§42.31·§42.32) — 정렬(코드포인트 순) id 를 \n 으로 이은 UTF-8 의 sha256 16진."""
    return _h("\n".join(sorted(ids)))


@dataclass
class Survey:
    """기록 전수 조사 결과(시작 전 검사 — 렌더·가림·길이). 문제 기록은 (검사 이름, 오류 이름) 별로 id 를 모음."""

    n_in: int = 0
    ids: list[str] = field(default_factory=list)
    problems: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    picked: list[str] = field(default_factory=list)
    too_long: list[str] = field(default_factory=list)
    #: 쓰는 기록(표집 안·길이 안·문제 없음) — id 순 · 토큰 수 · 손실 토큰 수 · 갈래
    used: list[str] = field(default_factory=list)
    lengths: dict[str, int] = field(default_factory=dict)
    n_loss: dict[str, int] = field(default_factory=dict)
    bucket: dict[str, str | None] = field(default_factory=dict)
    straddle: int = 0
    trimmed: int = 0
    duplicate_ids: list[str] = field(default_factory=list)
    unreadable: str | None = None
    #: 〔판 2 — sft.md §42.19〕 표집 안 기록(쓴 기록 + 길이 초과)의 원천 meta.source(없으면 None — 보고에서 「none」 줄)
    source: dict[str, str | None] = field(default_factory=dict)
    #: 〔§42.4 ㉳-나 (ⅱ)〕 렌더러에 출발 토크나이저가 있을 때만: 대조한 쓴 기록 수 · id 열이 다른 기록 (id, 다른 첫 자리). 없으면 None(대조 안 함)
    alt_checked: int | None = None
    alt_differ: list[tuple[str, int]] = field(default_factory=list)
    #: 〔S-full — §42.31 판 1.1〕 분할(split)을 받은 run: 표집 안 검증 기록(분할의 val) — 학습에서 뺌. 길이 안(잴 기록 — id 순)·길이 초과(셈에서 빼고 수만)
    #:   분할을 받지 않으면 모두 비고 val_given = False(기존 run 의 셈·캐시 그대로)
    val_given: bool = False
    val: list[str] = field(default_factory=list)
    val_used: list[str] = field(default_factory=list)
    val_too_long: list[str] = field(default_factory=list)
    val_lengths: dict[str, int] = field(default_factory=dict)
    val_n_loss: dict[str, int] = field(default_factory=dict)

    def problem(self, key: tuple[str, str], rid: str) -> None:
        self.problems.setdefault(key, []).append(rid)


def survey(
    records_dir: Path,
    renderer: Any,
    *,
    seq_len: int,
    share: float,
    seed: int,
    sink: Path | None = None,
    sink_sig: str | None = None,
    progress: Callable[[int], None] | None = None,
    exclude: set[str] | None = None,
    buckets_raw: dict[str, str] | None = None,
) -> Survey:
    """두 번 읽음: ① id 만(유일성·표집) ② 전수 렌더·가림(문제 기록은 모음) — 표집 안·길이 안 기록은 sink(토큰 캐시 폴더)에 씀.
    sink 에 같은 서명의 완료 캐시가 있으면 ② 의 토큰 쓰기를 건너뛰지 않고(전수 검사는 언제나 함) 쓰기만 생략.
    〔S-full — §42.31 판 1.1〕 exclude(분할의 검증 id)가 있으면 표집 안의 그 기록은 학습에서 빼고 검증 몫으로(길이 안이면 캐시의 val 목록에 씀 —
    학습 걸음 계획 밖). 길이 초과 빼기는 학습 몫(분할의 train)에서 지금대로. buckets_raw(사전)를 주면 기록 id → meta.mix.bucket 원값(없으면 none)을 채움
    (trained-ids 의 by_bucket — 학습 캐시의 갈래 칸 bucket 은 셋 밖 값을 None 으로 접음)."""
    sv = Survey()
    sv.val_given = exclude is not None
    seen: set[str] = set()
    try:
        for rec in iter_records(records_dir):
            rid = str(rec.get("id"))
            if rid in seen:
                sv.duplicate_ids.append(rid)
            seen.add(rid)
            sv.ids.append(rid)
    except Exception as e:  # noqa: BLE001 — 읽기 실패는 input_invalid 로(메시지에 예외 이름)
        sv.unreadable = f"{type(e).__name__}: {e}"
        return sv
    sv.n_in = len(sv.ids)
    pick = pick_ids(sv.ids, share, seed)
    sv.picked = [i for i in sv.ids if i in pick]
    reuse = sink is not None and cache_ok(sink, sink_sig)
    w = None if (sink is None or reuse) else _TokWriter(sink)
    alt = getattr(renderer, "alt_tok", None) is not None
    if alt:
        sv.alt_checked = 0
    try:
        for n, rec in enumerate(iter_records(records_dir), 1):
            rid = str(rec.get("id"))
            a = renderer.analyze(rec)
            if progress is not None and n % 10000 == 0:
                progress(n)
            if a.problem is not None:
                sv.problem(a.problem, rid)
                continue
            if rid not in pick:
                continue
            if buckets_raw is not None:
                bk = ((rec.get("meta") or {}).get("mix") or {}).get("bucket")
                buckets_raw[rid] = str(bk) if bk is not None else NO_SOURCE
            if exclude is not None and rid in exclude:  # 〔§42.31〕 검증 몫 — 학습 밖
                sv.val.append(rid)
                if a.n_tokens > seq_len:
                    sv.val_too_long.append(rid)
                    continue
                sv.val_used.append(rid)
                sv.val_lengths[rid] = a.n_tokens
                sv.val_n_loss[rid] = a.n_loss
                if w is not None:
                    w.add_val(rid, a.ids, a.mask, a.n_loss)
                continue
            src = (rec.get("meta") or {}).get("source")
            sv.source[rid] = str(src) if src is not None else None
            if a.n_tokens > seq_len:
                sv.too_long.append(rid)
                continue
            if alt:  # ㉳-나 (ⅱ) — 그 run 이 쓰는 기록 전부(표집 뒤 · 길이 초과 제외)
                sv.alt_checked = (sv.alt_checked or 0) + 1
                d = renderer.alt_first_diff(a)
                if d is not None:
                    sv.alt_differ.append((rid, d))
            sv.used.append(rid)
            sv.lengths[rid] = a.n_tokens
            sv.n_loss[rid] = a.n_loss
            sv.straddle += a.straddle
            sv.trimmed += int(a.trimmed)
            mx = ((rec.get("meta") or {}).get("mix") or {}).get("bucket")
            sv.bucket[rid] = mx if mx in BUCKETS else None
            if w is not None:
                w.add(rid, a.ids, a.mask, a.n_loss)
        if w is not None and not sv.problems and not sv.duplicate_ids and not sv.alt_differ:
            w.finish(sink_sig)
            w = None
    finally:
        if w is not None:
            w.abort()
    return sv


class _TokWriter:
    def __init__(self, d: Path) -> None:
        self.final = d
        self.tmp = d.parent / (d.name + ".tmp")
        shutil.rmtree(self.tmp, ignore_errors=True)
        shutil.rmtree(d, ignore_errors=True)
        self.tmp.mkdir(parents=True)
        self.fi = open(self.tmp / "ids.i32", "wb")  # noqa: SIM115
        self.fm = open(self.tmp / "mask.u8", "wb")  # noqa: SIM115
        self.index: list[list[Any]] = []
        self.val_index: list[list[Any]] = []
        self.pos = 0

    def add(self, rid: str, ids: list[int], mask: list[int], n_loss: int) -> None:
        array("i", ids).tofile(self.fi)
        self.fm.write(bytes(mask))
        self.index.append([rid, self.pos, len(ids), n_loss])
        self.pos += len(ids)

    def add_val(self, rid: str, ids: list[int], mask: list[int], n_loss: int) -> None:
        """〔§42.31〕 검증 기록 — 같은 파일에 잇되 색인은 따로(index.json val — 학습 걸음 계획은 records 만 읽음)."""
        array("i", ids).tofile(self.fi)
        self.fm.write(bytes(mask))
        self.val_index.append([rid, self.pos, len(ids), n_loss])
        self.pos += len(ids)

    def finish(self, sig: str | None) -> None:
        for f in (self.fi, self.fm):
            f.flush()
            os.fsync(f.fileno())
            f.close()
        doc: dict[str, Any] = {"records": self.index}
        if self.val_index:  # 분할을 받지 않은 run 의 색인 꼴 그대로(칸 없음)
            doc["val"] = self.val_index
        (self.tmp / "index.json").write_text(json.dumps(doc), encoding="utf-8")
        (self.tmp / TOK_DONE).write_text(
            json.dumps({"sig": sig, "records": len(self.index)}), encoding="utf-8"
        )
        os.replace(self.tmp, self.final)

    def abort(self) -> None:
        for f in (self.fi, self.fm):
            f.close()
        shutil.rmtree(self.tmp, ignore_errors=True)


def cache_ok(d: Path, sig: str | None) -> bool:
    try:
        return json.loads((d / TOK_DONE).read_text(encoding="utf-8")).get("sig") == sig
    except (OSError, ValueError):
        return False


class TokCache:
    """토큰 캐시 읽기 — 기록 id → (ids, mask). 파일은 mmap 으로(순위마다 캐시 전체를 메모리에 올리지 않음 — 실규모 수십억 토큰)."""

    def __init__(self, d: Path) -> None:
        import mmap  # noqa: PLC0415
        import sys  # noqa: PLC0415

        if sys.byteorder != "little":  # pragma: no cover — 캐시는 int32 LE
            raise RuntimeError("토큰 캐시는 little-endian 기계에서만 읽음")
        doc = json.loads((d / "index.json").read_text(encoding="utf-8"))
        idx = doc["records"]
        self.where = {r[0]: (int(r[1]), int(r[2]), int(r[3])) for r in idx}
        #: 〔§42.31〕 검증 기록(분할을 받은 run 만 — 학습 걸음 계획 밖, 바퀴 끝 검증 손실의 재료)
        self.val_where = {r[0]: (int(r[1]), int(r[2]), int(r[3])) for r in doc.get("val") or []}
        self._maps = []
        views = []
        for name in ("ids.i32", "mask.u8"):
            with open(d / name, "rb") as f:
                if os.fstat(f.fileno()).st_size == 0:
                    views.append(memoryview(b""))
                    continue
                mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
                self._maps.append(mm)
                views.append(memoryview(mm))
        self.ids = views[0].cast("i") if len(views[0]) else array("i")
        self.mask = views[1]

    def get(self, rid: str) -> tuple[list[int], list[int]]:
        s, n, _ = self.where[rid] if rid in self.where else self.val_where[rid]
        return list(self.ids[s : s + n]), list(self.mask[s : s + n])


@dataclass
class StepPlan:
    """걸음 계획(sft.md §5) — 결정적. orders[e] = 바퀴 e 의 기록 순서, spe = 바퀴당 걸음."""

    used: list[str]
    epochs: int
    per_step: int
    seed: int
    orders: list[list[str]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.orders = [epoch_order(self.used, self.seed, e) for e in range(self.epochs)]

    @property
    def spe(self) -> int:
        return len(self.used) // self.per_step

    @property
    def total(self) -> int:
        return self.epochs * self.spe

    @property
    def dropped_tail(self) -> list[int]:
        return [len(self.used) - self.spe * self.per_step for _ in range(self.epochs)]

    def epoch_of(self, s: int) -> int:
        return (s - 1) // self.spe

    def step_records(self, s: int) -> list[str]:
        e, k = divmod(s - 1, self.spe)
        return self.orders[e][k * self.per_step : (k + 1) * self.per_step]


def pack(rids: list[str], lengths: dict[str, int], seq_len: int) -> list[list[str]]:
    """순서대로 seq_len 까지 이어 붙임(넘으면 새 시퀀스). 기록 하나는 언제나 seq_len 이하(길이 초과는 미리 뺌)."""
    seqs: list[list[str]] = []
    cur: list[str] = []
    n = 0
    for r in rids:
        ln = lengths[r]
        if cur and n + ln > seq_len:
            seqs.append(cur)
            cur, n = [], 0
        cur.append(r)
        n += ln
    if cur:
        seqs.append(cur)
    return seqs


def rank_slice(rids: list[str], rank: int, world: int) -> list[str]:
    k = len(rids) // world
    return rids[rank * k : (rank + 1) * k]


def pack_stats(
    sp: StepPlan, lengths: dict[str, int], seq_len: int, world: int, steps: int
) -> dict[str, Any]:
    """걸음 1…steps 의 토큰·시퀀스 수(채움률 = 토큰 ÷ (시퀀스 × seq_len))."""
    toks = 0
    nseq = 0
    for s in range(1, steps + 1):
        recs = sp.step_records(s)
        toks += sum(lengths[r] for r in recs)
        for g in range(world):
            nseq += len(pack(rank_slice(recs, g, world), lengths, seq_len))
    return {
        "tokens": toks,
        "sequences": nseq,
        "fill": round(toks / (nseq * seq_len), 6) if nseq else None,
    }


def percentile(vals: list[int], q: float) -> int | None:
    if not vals:
        return None
    s = sorted(vals)
    return s[min(len(s) - 1, max(0, math.ceil(q * len(s)) - 1))]


def bucket_share(sv: Survey) -> dict[str, float | None]:
    c = Counter(sv.bucket.get(r) for r in sv.used)
    n = len(sv.used)
    return {b: (round(c[b] / n, 6) if n else None) for b in BUCKETS}


#: 원천 칸이 없는 기록의 줄 이름(sft.md §42.19 — 빠지지 않고 따로 셈)
NO_SOURCE = "none"


def _dist(vals: list[int]) -> dict[str, int | None]:
    return {
        "p50": percentile(vals, 0.5),
        "p90": percentile(vals, 0.9),
        "max": max(vals) if vals else None,
    }


def by_source(sv: Survey) -> dict[str, dict[str, Any]]:
    """출처별 길이·응답 토큰 계획 보고(sft.md §42.19 — 점검 plan.json by_source): 원천(meta.source — 없으면 「none」)마다 쓴 기록 수 · 토큰 분포 ·
    프롬프트 토큰 분포(토큰 − 응답) · 응답 토큰(= 손실 토큰 — 기록별 n_loss) 합·분포 · 응답 몫 · 길이 초과로 뺀 수. 학습 토크나이저(틀 출처) 기준 · 표집 뒤 기록."""
    groups: dict[str, list[str]] = {}
    for r in sv.used:
        groups.setdefault(sv.source.get(r) or NO_SOURCE, []).append(r)
    long_c = Counter(sv.source.get(r) or NO_SOURCE for r in sv.too_long)
    out: dict[str, dict[str, Any]] = {}
    for s in sorted(set(groups) | set(long_c)):
        rs = groups.get(s, [])
        toks = [sv.lengths[r] for r in rs]
        resp = [sv.n_loss[r] for r in rs]
        prompt = [sv.lengths[r] - sv.n_loss[r] for r in rs]
        out[s] = {
            "records": len(rs),
            "tokens": _dist(toks),
            "prompt_tokens": _dist(prompt),
            "response_tokens": {"sum": sum(resp), **_dist(resp)},
            "response_share": round(sum(resp) / sum(toks), 6) if sum(toks) else None,
            "dropped_long": long_c.get(s, 0),
        }
    return out
