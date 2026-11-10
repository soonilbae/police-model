# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, PLC0415, SIM115 — 모듈 한 글자 별칭
"""`cross` — 원천을 가로지르는 표시 겹(docs/tools/prep.md §17.6~§17.8·§17.2). 정확·근접 중복, 평가 문항 겹침, 학습 QA 위생을 **표시만** 낸다
(원천별 정제 산출을 다시 쓰지 않음). 단계: A 문서 훑기(서명·평가 대조) → Q QA 훑기(위생·평가 대조) → D 중복(정확→후보→검증) → E 평가 겹침 판정 → 쓰기.
메모리: 밴드 열쇠·평가 대조 행은 조각 파일(`_partial/<key>/cross/`)에 쓰고 분할마다 읽음 — 문서 수에 비례해 늘지 않는다(근접 후보로 올라온 문서의
상태만 올림). ★ 평가 쪽 글은 메모리에만 — 어느 파일·measure·로그에도 평가 쪽 글자를 쓰지 않는다(`evalmatch.py`).
병렬: 입력을 압축 푼 바이트 기준 작업 조각으로 나눠 fork 작업자에게 주고(`cross_par.py`), 조각 결과는 입력 순서대로 이어 읽는다. 일꾼 수가 달라도
산출은 같다 — 순서가 결과를 바꾸는 근접 합치기(union·guard)는 정확 Jaccard·guard 판정(순수 함수)만 일꾼이 계산하고 적용은 부모가 같은 순서로(`_simulate`).
"""

from __future__ import annotations

import hashlib
import heapq
import json
import os
import re
import shutil
import zlib
from array import array
from bisect import bisect_left, bisect_right
from collections import Counter, OrderedDict
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import zstandard

from . import cross_par as PAR
from . import dedup as DD
from . import evalmatch as EM
from . import hygiene as H
from . import outread
from . import qahygiene as QH
from . import srules as SR
from .checks import Ctx, InputArt
from .params import PrepParams, SourceRule
from .shards import read_jsonl_zst
from .surrogate import Surrogator
from .tables import TableSet

P_PART = 32
STORE_LEVEL = 3  # 근접 검증용 정규화 글 저장소의 zstd 수준(압축 속도 우선 — 임시 작업 파일)
GATE_QA = QH.MINOR + QH.UNUSABLE
_MASK = re.compile(r"<([A-Z][A-Z0-9_]*)>")
PRIORITY_DEFAULT = 99


def part_of(key: str | int, n: int = P_PART) -> int:
    if isinstance(key, int):
        return key % n
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16) % n


def jl(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class Writers:
    """조각 파일 여럿에 줄을 이어 쓰는 틀(열린 파일 수 제한 없이 — 파일마다 한 번만 열어 두고 닫을 때 flush)."""

    def __init__(self, d: Path, prefix: str, n: int = P_PART) -> None:
        d.mkdir(parents=True, exist_ok=True)
        self.fs = [open(d / f"{prefix}_{i:03d}.jsonl", "w", encoding="utf-8") for i in range(n)]

    def write(self, i: int, row: Any) -> None:
        self.fs[i].write(jl(row) + "\n")

    def close(self) -> None:
        for f in self.fs:
            f.close()


def read_rows(path: Path) -> Iterator[Any]:
    if not path.is_file():
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


# ───────────────────────────── 준비 ─────────────────────────────


@dataclass
class CrossPrep:
    ctx: Ctx
    p: PrepParams
    ts: TableSet
    cleans: list[InputArt]
    sources: list[str]
    qas: list[InputArt]
    ix: EvalIndex | None
    doc_units: set[str]
    excl_doc_units: set[str]
    rank: dict[str, int]
    canonical: set[str]
    qa_source: dict[str, str] = field(default_factory=dict)
    _cx: dict[str, H.Ctx] = field(default_factory=dict)

    def gate_ctx(self, source: str) -> H.Ctx:
        c = self._cx.get(source)
        if c is None:
            rule = (self.p.source_rules or {}).get(source) or SourceRule()
            assert self.p.hygiene is not None
            c = H.Ctx(
                hy=self.p.hygiene,
                ts=self.ts,
                rule=rule,
                source=source,
                surrogator=Surrogator(
                    self.p.hygiene.mask_surrogate, self.ts, source, rule.mask_style
                ),
                pii_mask=[],
                pii_keep=[],
                restore_jamo=bool(rule.restore_jamo),
                math=rule.math == "latex",
                form_field=frozenset(rule.form_field_tags or []),
                mask_tags=bool(rule.mask_tags),
            )
            self._cx[source] = c
        return c


EvalIndex = EM.EvalIndex


def prepare(ctx: Ctx) -> CrossPrep:
    p = ctx.params
    assert p is not None and p.eval_overlap is not None and p.near_dup is not None
    order = sorted(
        range(len(ctx.clean_ins)),
        key=lambda i: (ctx.clean_sources[i], ctx.clean_ins[i].m["content_id"]),
    )
    cleans = [ctx.clean_ins[i] for i in order]
    sources = [ctx.clean_sources[i] for i in order]
    eval_ids = {u["doc_id"] for u in _eval_units(ctx) if u["kind"] == "record"}
    ix = (
        EM.build_index([a.dir for a in ctx.eval_qa_ins], eval_ids, int(p.min_chars or 1))
        if eval_ids
        else None
    )
    prio = {e: i for i, e in enumerate(p.dedup_priority or [])}
    rank = {
        s: prio.get(((p.source_rules or {}).get(s) or SourceRule()).edition or "", PRIORITY_DEFAULT)
        for s in {*sources}
    }
    eds = set(p.eval_overlap.citation_editions)
    canonical = {
        s for s in sources if ((p.source_rules or {}).get(s) or SourceRule()).edition in eds
    }
    assert ctx.ts is not None
    return CrossPrep(
        ctx,
        p,
        ctx.ts,
        cleans,
        sources,
        list(ctx.qa_ins),
        ix,
        {u["doc_id"] for u in ctx.reg_units if u["kind"] == "doc"},
        {
            u["doc_id"]
            for u in ctx.reg_units
            if u["kind"] == "doc" and u["train_policy"] == "exclude_doc"
        },
        rank,
        canonical,
    )


def _eval_units(ctx: Ctx) -> list[dict[str, Any]]:
    from .typechecks import registry_problems

    assert ctx.eval_reg is not None
    _p, _h, units = registry_problems(ctx.eval_reg.dir)
    return units


# ───────────────────────────── 학습 QA 글 칸 ─────────────────────────────


def qa_fields(rec: dict[str, Any]) -> list[tuple[str, str]]:
    """기록의 글 칸 [(칸 경로, 글)] — 질문·지시·보기·답·근거·대화 글·해설."""
    out: list[tuple[str, str]] = []

    def add(path: str, v: Any) -> None:
        if isinstance(v, str) and v:
            out.append((path, v))

    pr = rec.get("prompt") or {}
    add("prompt.question", pr.get("question"))
    add("prompt.instruction", pr.get("instruction"))
    for i, o in enumerate(pr.get("options") or []):
        add(f"prompt.options[{i}].text", o.get("text") if isinstance(o, dict) else None)
    an = rec.get("answer") or {}
    add("answer.text", an.get("text"))
    for i, ev in enumerate(rec.get("evidence") or []):
        add(f"evidence[{i}].text", ev.get("text") if isinstance(ev, dict) else None)
    dlg = rec.get("dialogue")
    if isinstance(dlg, dict):
        for i, m in enumerate(dlg.get("messages") or []):
            add(f"dialogue.messages[{i}].text", m.get("text") if isinstance(m, dict) else None)
            for j, rf in enumerate(m.get("refs") or []):
                add(
                    f"dialogue.messages[{i}].refs[{j}].text",
                    rf.get("text") if isinstance(rf, dict) else None,
                )
    add("metadata.src.commentary", SR.get_path(rec.get("metadata") or {}, "src.commentary"))
    return out


# ───────────────────────────── 병렬 실행의 공유 상태 ─────────────────────────────

#: 일꾼이 읽는 큰 상태(입력 정보·평가 색인·쌍 배열 …). 부모가 작업자 풀을 만들기 **전에** 채우면 fork 가 그대로 물려준다.
_CTX: dict[str, Any] = {}

AD_LINES_CAP = (
    3_000_000  # 광고 반복 줄 셈의 서로 다른 줄 상한(원천마다) — 넘으면 그 뒤 문서는 줄을 세지 않음
)
GUARD_ROUNDS = 12  # guard 판정을 모아 돌리는 최대 회차(그 뒤는 부모가 필요한 만큼만 직접 계산)
JAC_CHUNK = 16384  # Jaccard 일꾼 조각 하나가 맡는 쌍 수의 상한(조각마다 receipt 가 남으므로 너무 잘게 하지 않음). 쌍이 적으면 전체의 1/256 로(작은 입력도 일꾼에 고루 — 쌍 수만의 함수라 일꾼 수와 무관)
JAC_CHUNK_MIN = 256
GUARD_CHUNK = 256  # guard 일꾼 조각 하나가 맡는 (문서, 문서) 쌍 수
GUARD_DIRECT_BELOW = 512  # 한 회차에 모르는 판정이 이보다 적으면 일꾼에게 나누지 않고 부모가 필요한 만큼만 직접 계산(꼬리 회차를 줄임)


# ───────────────────────────── 서명·행 쓰기(단계 A) ─────────────────────────────


@dataclass
class DocLoc:
    starts: list[int] = field(default_factory=list)  # 샤드가 시작하는 문서 번호
    where: list[tuple[int, str]] = field(default_factory=list)  # (clean 입력 번호, 샤드 이름)

    def locate(self, idx: int) -> tuple[int, str, int]:
        i = bisect_right(self.starts, idx) - 1
        return self.where[i][0], self.where[i][1], idx - self.starts[i]


def _iter_out_range(
    d: Path, sn: str, i0: int, i1: int
) -> Iterator[tuple[dict[str, Any], dict[str, Any]]]:
    """정제 산출 샤드 `sn` 의 [i0, i1) 번째 문서와 속성 — `outread.iter_out_shard` 와 같은 맞춤(샤드 사이드카를 이름 순으로 덮어 씀)."""
    side: dict[str, dict[str, Any]] = {}
    for nm in outread.attr_names(d):
        sp = d / "attributes" / nm / sn
        if sp.is_file():
            side[nm] = {r["id"]: r["attributes"] for r in read_jsonl_zst(sp)}
    for rec in PAR.iter_range(d / "documents" / sn, i0, i1):
        attrs: dict[str, Any] = {}
        for mp in side.values():
            attrs.update(mp.get(rec["id"]) or {})
        yield rec, attrs


def _a_task(item: dict[str, Any]) -> dict[str, Any]:
    """문서 훑기 한 조각 — 조각 안 문서마다 정확 해시·밴드 열쇠·평가 대조 행을 조각 파일에 쓰고, 근접 검증용 정규화 글을 압축해 저장한다.
    순수 함수: 입력(조각 범위)과 읽기 전용 상태(`_CTX`)만으로 결과가 정해진다."""
    cp: CrossPrep = _CTX["cp"]
    wd: Path = _CTX["wd"]
    limit_units: set[str] | None = _CTX["limit_docs"]
    t: int = item["t"]
    p = cp.p
    nd = p.near_dup
    assert nd is not None
    adir = wd / "A"
    docinfo = PAR.LazyWriters(adir, "docinfo", t, P_PART, wd)
    bands = PAR.LazyWriters(adir, "bands", t, P_PART, wd)
    matches = PAR.LazyWriters(adir, "matches", t, P_PART, wd)
    st: Counter[str] = Counter()
    ad_n: array[int] = array("I")  # 광고 원천 문서마다 (원천 번호, 줄 수)
    ad_crc: array[int] = array("I")
    ad_srcs: list[str] = []
    store_idx: array[int] = array("Q")
    store_off: array[int] = array("Q")
    store_len: array[int] = array("Q")
    ident_rows: list[str] = []
    cctx = zstandard.ZstdCompressor(level=STORE_LEVEL)
    store_f = None
    store_pos = 0
    slots = nd.bands * nd.rows
    try:
        for ci, sn, i0, i1, start in item["pieces"]:
            a = cp.cleans[ci]
            src = cp.sources[ci]
            canon = src in cp.canonical
            web = bool(((p.source_rules or {}).get(src) or SourceRule()).ad)
            if web and src not in ad_srcs:
                ad_srcs.append(src)
            idx = start + i0 - 1
            for rec, attrs in _iter_out_range(a.dir, sn, i0, i1):
                idx += 1  # 위치표는 모든 문서를 셈(표본 실행도 같은 번호 규칙)
                if limit_units is not None and rec["id"] not in limit_units:
                    continue
                st[f"in_docs.{src}"] += 1
                spans = [
                    x
                    for k in ("pmodel__prep__surrogate", "pmodel__prep__court_masked")
                    for x in attrs.get(k, [])
                ]
                cmp = DD.compare_text(rec["text"], spans)
                excluded = (rec.get("labels") or {}).get("exclude_reason") is not None
                if web:
                    ad_n.append(ad_srcs.index(src))
                    lines = {x.strip() for x in rec["text"].split("\n") if len(x.strip()) >= 10}
                    ad_n.append(len(lines))
                    ad_crc.extend(zlib.crc32(ln.encode("utf-8")) for ln in lines)
                ehash = DD.exact_hash(cmp)
                docinfo.write(
                    part_of(ehash),
                    jl([idx, ci, rec["id"], src, len(cmp), 1 if excluded else 0, ehash]) + "\n",
                )
                if not excluded:
                    norm = DD.shingle_text(cmp)
                    sig = DD.oph_signature(DD.shingle_crc(norm), slots)
                    if sig is not None:
                        for k in DD.band_keys(sig, nd.bands, nd.rows):
                            bands.write(k % P_PART, f"[{k},{idx}]\n")
                    # 근접 검증(단계 D)이 다시 읽을 정규화 글·서지 정체성 — 정제 산출을 다시 풀지 않게 여기서 한 번만 만든다
                    frame = cctx.compress(norm.encode("utf-8"))
                    if store_f is None:
                        adir.mkdir(parents=True, exist_ok=True)
                        store_f = open(adir / f"store_{t:05d}.bin", "wb")
                    store_f.write(frame)
                    store_idx.append(idx)
                    store_off.append(store_pos)
                    store_len.append(len(frame))
                    store_pos += len(frame)
                    if nd.guard is not None:
                        ident = DD.legal_identity(rec["text"], rec.get("metadata") or {})
                        rsrc = rec["source"]
                        if ident != ((), None, None) or rsrc != src:
                            ident_rows.append(
                                jl(
                                    [
                                        idx,
                                        list(ident[0]),
                                        ident[1],
                                        ident[2],
                                        rsrc if rsrc != src else None,
                                    ]
                                )
                                + "\n"
                            )
                if cp.ix is not None:
                    norm_e, nmap = EM.norm_with_map(cmp)
                    for m in EM.find_matches(cp.ix, norm_e, nmap):
                        ts_ = DD.to_output_coord(spans, m.t_start)
                        te_ = DD.to_output_coord(spans, m.t_end)
                        ans = m.kind == "stem" and EM.answers_in(cp.ix, m.eval_idx, norm_e)
                        matches.write(
                            m.eval_idx % P_PART,
                            jl([m.eval_idx, m.kind, m.e_start, m.e_end, rec["id"], "doc", src, 1 if canon else 0,
                                1 if rec["id"] in cp.doc_units else 0, None, ts_, te_, m.length, 1 if ans else 0, ci, m.segment_id])
                            + "\n",
                        )  # fmt: skip
    finally:
        files = docinfo.close() + bands.close() + matches.close()
        if store_f is not None:
            store_f.flush()
            os.fsync(store_f.fileno())
            store_f.close()
    rel = lambda name: (adir / name).relative_to(wd).as_posix()  # noqa: E731
    if store_f is not None:
        files.append(rel(f"store_{t:05d}.bin"))
        hdr = array("Q", [len(store_idx)])
        with open(adir / f"store_{t:05d}.idx", "wb") as f:
            for arr in (hdr, store_idx, store_off, store_len):
                arr.tofile(f)
            f.flush()
            os.fsync(f.fileno())
        files.append(rel(f"store_{t:05d}.idx"))
    if ident_rows:
        PAR.write_synced(adir / f"ident_{t:05d}.jsonl", "".join(ident_rows).encode("utf-8"))
        files.append(rel(f"ident_{t:05d}.jsonl"))
    if len(ad_n):
        PAR.write_synced(adir / f"ad_{t:05d}.n", ad_n.tobytes())
        PAR.write_synced(adir / f"ad_{t:05d}.crc", ad_crc.tobytes())
        files += [rel(f"ad_{t:05d}.n"), rel(f"ad_{t:05d}.crc")]
    return {"st": dict(st), "files": sorted(files), "ad_srcs": ad_srcs, "ad": bool(len(ad_n))}


def _count_stage(
    ctl: PAR.Control, pool: PAR.Workers, paths: list[Path], label: str
) -> list[dict[str, Any]]:
    sizes = [float(p.stat().st_size) for p in paths]
    return pool.map(
        PAR.count_shard, [str(p) for p in paths], label=label, weights=sizes, unit="bytes"
    )


def phase_docs(
    cp: CrossPrep, wd: Path, limit_units: set[str] | None, ctl: PAR.Control | None = None
) -> tuple[dict[str, int], DocLoc, int]:
    """모든 정제 산출 문서를 한 번 훑어 정확 해시·밴드 열쇠·평가 대조 행을 조각 파일에 씀. 반환: (셈, 문서 위치표, 문서 수).
    입력을 압축 푼 바이트 기준 작업 조각으로 나눠 일꾼에게 주고, 조각 결과는 입력 순서대로 모은다(문서 번호는 줄 수를 먼저 세어 조각마다 미리 정함)."""
    ctl = ctl or PAR.Control()
    nd = cp.p.near_dup
    assert nd is not None
    shard_list: list[tuple[int, str, Path]] = []
    for ci, a in enumerate(cp.cleans):
        for sp in sorted((a.dir / "documents").glob("shard_*.jsonl.zst")):
            shard_list.append((ci, sp.name, sp))
    _CTX.update(cp=cp, wd=wd, limit_docs=limit_units)
    with PAR.Workers(ctl) as pool:
        counts = _count_stage(ctl, pool, [x[2] for x in shard_list], "A 문서 훑기 — 줄 수 세기")
        loc = DocLoc()
        base = 0
        pieces: list[tuple[Any, ...]] = []
        for (ci, sn, _p), c in zip(shard_list, counts, strict=True):
            loc.starts.append(base)
            loc.where.append((ci, sn))
            pieces += [(ci, sn, i0, i1, base, nb) for i0, i1, nb in c["pieces"]]
            base += c["n"]
        groups = PAR.group_pieces(pieces, lambda pc: pc[5])
        items = [{"t": t, "pieces": [list(pc[:5]) for pc in g]} for t, g in enumerate(groups)]
        resume = PAR.Resume(ctl.part, ctl.key, "A", items) if ctl.part is not None else None
        if ctl.part is not None:
            # 앞선 중단 실행이 남긴, receipt 없는 조각 파일이 이번 읽기에 섞이지 않게 — 끝난 조각(receipt 로 확인된) 것만 남긴다
            keep: set[str] = set()
            for i in range(len(items)):
                got = resume.load(i) if resume else None
                if got is not None:
                    keep.update(got["files"])
            PAR.sweep_stale(wd / "A", keep, wd)
        results = pool.map(
            _a_task,
            items,
            label="A 문서 훑기 — 서명·평가 대조",
            weights=[float(sum(pc[5] for pc in g)) for g in groups],
            unit="bytes",
            resume=resume,
        )
    st: Counter[str] = Counter()
    for r in results:
        st.update(r["st"])
    # 광고 반복 줄: 원천마다 「처음 AD_LINES_CAP 개 서로 다른 줄까지만」이라 문서 순서에 의존 — 조각이 남긴 문서별 줄 해시를 문서 순서대로 다시 센다
    ad_lines: dict[str, Counter[int]] = {}
    for t, r in enumerate(results):
        if not r["ad"]:
            continue
        n_arr: array[int] = array("I")
        crc: array[int] = array("I")
        with open(wd / "A" / f"ad_{t:05d}.n", "rb") as f:
            n_arr.frombytes(f.read())
        with open(wd / "A" / f"ad_{t:05d}.crc", "rb") as f:
            crc.frombytes(f.read())
        pos = 0
        for i in range(0, len(n_arr), 2):
            c = ad_lines.setdefault(r["ad_srcs"][n_arr[i]], Counter())
            k = n_arr[i + 1]
            if len(c) < AD_LINES_CAP:
                c.update(crc[pos : pos + k])
            pos += k
    for src, c in ad_lines.items():
        st[f"ad_lines_seen.{src}"] = len(c)
        st[f"ad_lines_repeated.{src}"] = sum(1 for v in c.values() if v >= 2)
        st[f"ad_lines_capped.{src}"] = 1 if len(c) >= AD_LINES_CAP else 0
    return dict(st), loc, base


# ───────────────────────────── QA 훑기(단계 Q) ─────────────────────────────


def _q_task(item: dict[str, Any]) -> dict[str, Any]:
    """QA 훑기 한 조각 — 위생 표시·가림 표지·라벨러 지시·평가 대조. 표시 행은 조각 안에서 정렬한 run 파일 하나로(줄 순서는 합쳐 쓰기가 다시 맞춤)."""
    cp: CrossPrep = _CTX["cp"]
    wd: Path = _CTX["wd"]
    limit_ids: set[str] | None = _CTX["limit_recs"]
    t: int = item["t"]
    p = cp.p
    ea = p.eval_overlap
    assert ea is not None
    st: Counter[str] = Counter()
    hist: Counter[str] = Counter()
    matches = PAR.LazyWriters(wd / "Q", "matches", t, P_PART, wd)
    rows: list[dict[str, Any]] = []
    mask_tags = cp.ts.mask_marking
    try:
        for qi, sn, i0, i1 in item["pieces"]:
            a = cp.qas[qi]
            for rec in PAR.iter_range(a.dir / "records" / sn, i0, i1):
                if limit_ids is not None and rec["id"] not in limit_ids:
                    continue
                src = str(rec.get("source") or "")
                st[f"in_records.{src}"] += 1
                cx = cp.gate_ctx(src)
                rule = cx.rule
                fields = qa_fields(rec)
                hy = QH.counts(rec, fields, cx, p.qa_policy)
                mask = False
                for _path, text in fields:
                    if not mask:
                        mask = any(m.group(1) in mask_tags for m in _MASK.finditer(text))
                flags = QH.flags(hy, p.qa_policy)
                fail = "hygiene_fail" in flags
                if mask:
                    flags.append("mask_tag")
                    st["mask_tag"] += 1
                    st[f"by_source.{src}.mask_tag"] += 1
                if (
                    rule.labeler_instructions == "mark"
                    and isinstance((rec.get("prompt") or {}).get("instruction"), str)
                    and rec["prompt"]["instruction"].strip()
                ):
                    flags.append("labeler_instruction")
                    st["labeler_instruction"] += 1
                for cls in GATE_QA:
                    if hy[cls]:
                        st[f"hygiene.{cls}"] += 1
                        st[f"by_source.{src}.{cls}"] += 1
                if fail:
                    st["hygiene_fail"] += 1
                    st[f"by_source.{src}.hygiene_fail"] += 1
                # 평가 대조(학습 쪽 qa 기록)
                if cp.ix is not None:
                    unit_norm = EM.norm_win(" ".join(t_ for _p, t_ in fields))
                    for path, text in fields:
                        norm, nmap = EM.norm_with_map(text)
                        for m in EM.find_matches(cp.ix, norm, nmap):
                            ans = m.kind == "stem" and EM.answers_in(cp.ix, m.eval_idx, unit_norm)
                            matches.write(
                                m.eval_idx % P_PART,
                                jl([m.eval_idx, m.kind, m.e_start, m.e_end, rec["id"], "record", src, 0, 0, path, m.t_start, m.t_end, m.length, 1 if ans else 0, qi, m.segment_id])
                                + "\n",
                            )  # fmt: skip
                    q = (rec.get("prompt") or {}).get("question")
                    if isinstance(q, str) and q.strip():
                        hits, best = EM.stem_jaccard(cp.ix, q, ea.stem_jaccard_min)
                        if best is not None:
                            hist[str(min(int(best * 10), 10))] += 1
                        for ei in hits:
                            ans = EM.answers_in(cp.ix, ei, unit_norm)
                            matches.write(
                                ei % P_PART,
                                jl([ei, "stem", 0, 0, rec["id"], "record", src, 0, 0, "prompt.question", 0, len(q), len(EM.norm_win(q)), 1 if ans else 0, qi, None])
                                + "\n",
                            )  # fmt: skip
                if flags:
                    rows.append(
                        {
                            "id": rec["id"],
                            "unit": "record",
                            "source": src,
                            "input": a.m["content_id"],
                            "dup": None,
                            "eval": None,
                            "flags": sorted(flags),
                            "hygiene": {k: v for k, v in sorted(hy.items()) if v} or None,
                        }
                    )
    finally:
        files = matches.close()
    if rows:
        rows.sort(key=lambda r: (r["id"], r["unit"]))
        (wd / "Q").mkdir(parents=True, exist_ok=True)
        run = wd / "Q" / f"run_{t:05d}.jsonl"
        PAR.write_synced(run, "".join(jl(r) + "\n" for r in rows).encode("utf-8"))
        files.append(run.relative_to(wd).as_posix())
    return {"st": dict(st), "hist": dict(hist), "files": sorted(files)}


def phase_qa(
    cp: CrossPrep, wd: Path, limit_ids: set[str] | None, ctl: PAR.Control | None = None
) -> dict[str, Any]:
    """학습 쪽 QA 기록: 위생 표시(문서와 같은 게이트 함수 — 글은 고치지 않음)·가림 표지·라벨러 지시·평가 대조. 표시 행은 조각마다 정렬된 run 으로."""
    ctl = ctl or PAR.Control()
    shard_list: list[tuple[int, str, Path]] = []
    for qi, a in enumerate(cp.qas):
        for sp in sorted((a.dir / "records").glob("shard_*.jsonl.zst")):
            shard_list.append((qi, sp.name, sp))
    _CTX.update(cp=cp, wd=wd, limit_recs=limit_ids)
    with PAR.Workers(ctl) as pool:
        counts = _count_stage(ctl, pool, [x[2] for x in shard_list], "Q QA 훑기 — 줄 수 세기")
        pieces: list[tuple[Any, ...]] = []
        for (qi, sn, _p), c in zip(shard_list, counts, strict=True):
            pieces += [(qi, sn, i0, i1, nb) for i0, i1, nb in c["pieces"]]
        groups = PAR.group_pieces(pieces, lambda pc: pc[4])
        items = [{"t": t, "pieces": [list(pc[:4]) for pc in g]} for t, g in enumerate(groups)]
        resume = PAR.Resume(ctl.part, ctl.key, "Q", items) if ctl.part is not None else None
        if ctl.part is not None:
            keep: set[str] = set()
            for i in range(len(items)):
                got = resume.load(i) if resume else None
                if got is not None:
                    keep.update(got["files"])
            PAR.sweep_stale(wd / "Q", keep, wd)
        results = pool.map(
            _q_task,
            items,
            label="Q QA 훑기 — 위생·평가 대조",
            weights=[float(sum(pc[4] for pc in g)) for g in groups],
            unit="bytes",
            resume=resume,
        )
    st: Counter[str] = Counter()
    hist: Counter[str] = Counter()
    runs = 0
    for r in results:
        st.update(r["st"])
        hist.update(r["hist"])
        runs += sum(1 for f in r["files"] if "/run_" in f)
    return {"st": dict(st), "stem_hist": dict(hist), "runs": runs}


# ───────────────────────────── 문서 저장소(근접 검증용 — 정규화 글 저장소 + 작은 LRU) ─────────────────────────────


class DocStore:
    """문서 번호 → 정규화 글·조각 집합. 단계 A 가 문서마다 압축해 둔 정규화 글(`A/store_<조각>.bin`)을 문서 번호로 바로 읽어(pread) 쓴다 —
    샤드를 다시 풀거나 조각을 다시 정규화하지 않는다. 일꾼 프로세스마다 자기 LRU(글 글자 수·조각 수 상한)를 가짐."""

    TEXT_BUDGET = 4_000_000  # LRU 에 두는 정규화 글의 글자 수 합(일꾼마다)
    SET_BUDGET = 300_000  # LRU 에 두는 조각 집합의 원소 수 합(원소 = 20글자 조각 글, 일꾼마다 ≈ 40 MB — 쌍은 번호 순이라 직전 문서 몇 개만 다시 쓰임)
    FD_MAX = 128

    def __init__(self, cp: CrossPrep, loc: DocLoc, wd: Path, need: Any = None) -> None:
        self.cp, self.loc, self.wd = cp, loc, wd
        self.tasks: list[int] = []
        self.bases: list[int] = []
        self.cols: list[tuple[array[int], array[int], array[int]]] = []
        for f in sorted((wd / "A").glob("store_*.idx")):
            raw: array[int] = array("Q")
            raw.frombytes(f.read_bytes())
            n = raw[0]
            if not n:
                continue
            self.tasks.append(int(f.stem.split("_")[1]))
            self.cols.append((raw[1 : 1 + n], raw[1 + n : 1 + 2 * n], raw[1 + 2 * n : 1 + 3 * n]))
            self.bases.append(raw[1])
        self.ident: dict[int, tuple[tuple[str, ...], str | None, str | None, str | None]] = {}
        for f in sorted((wd / "A").glob("ident_*.jsonl")):
            for line in f.read_text(encoding="utf-8").splitlines():
                i, cases, court, date, rsrc = json.loads(line)
                if need is None or need[i]:
                    self.ident[i] = (tuple(cases), court, date, rsrc)
        self.dec = zstandard.ZstdDecompressor()
        self.fds: OrderedDict[int, int] = OrderedDict()
        self.texts: OrderedDict[int, str] = OrderedDict()
        self.text_n = 0
        self.sets: OrderedDict[int, frozenset[str]] = OrderedDict()
        self.set_n = 0

    def _fd(self, t: int) -> int:
        fd = self.fds.get(t)
        if fd is None:
            fd = os.open(self.wd / "A" / f"store_{t:05d}.bin", os.O_RDONLY)
            self.fds[t] = fd
            while len(self.fds) > self.FD_MAX:
                os.close(self.fds.popitem(last=False)[1])
        else:
            self.fds.move_to_end(t)
        return fd

    def size(self, idx: int) -> int:
        """저장된 압축 글 크기(바이트) — 글자 수에 비례하는 일의 크기 어림(guard 조각을 비용으로 나누는 데 씀)."""
        ti = bisect_right(self.bases, idx) - 1
        idxs, _offs, lens = self.cols[ti]
        j = bisect_left(idxs, idx)
        return int(lens[j]) if ti >= 0 and j < len(idxs) and idxs[j] == idx else 1

    def norm(self, idx: int) -> str:
        s = self.texts.get(idx)
        if s is not None:
            self.texts.move_to_end(idx)
            return s
        ti = bisect_right(self.bases, idx) - 1
        idxs, offs, lens = self.cols[ti]
        j = bisect_left(idxs, idx)
        if ti < 0 or j >= len(idxs) or idxs[j] != idx:
            raise KeyError(f"정규화 글 저장소에 문서 {idx} 가 없음")
        frame = os.pread(self._fd(self.tasks[ti]), lens[j], offs[j])
        s = self.dec.decompress(frame).decode("utf-8")
        self.texts[idx] = s
        self.text_n += len(s)
        while self.text_n > self.TEXT_BUDGET and len(self.texts) > 1:
            self.text_n -= len(self.texts.popitem(last=False)[1])
        return s

    def shingles(self, idx: int) -> frozenset[str]:
        s = self.sets.get(idx)
        if s is not None:
            self.sets.move_to_end(idx)
            return s
        s = DD.shingle_set_text(self.norm(idx))
        self.sets[idx] = s
        self.set_n += len(s)
        while self.set_n > self.SET_BUDGET and len(self.sets) > 1:
            self.set_n -= len(self.sets.popitem(last=False)[1])
        return s

    def _row(self, idx: int) -> tuple[str, Any, str]:
        ident = self.ident.get(idx)
        src = (ident[3] if ident else None) or self.cp.sources[self.loc.locate(idx)[0]]
        return self.norm(idx), ident[:3] if ident else ((), None, None), src

    too_long = 0  # 길이 상한(max_compare_chars)으로 대조 없이 합치지 않은 판정 수 — 이 프로세스에서

    def guarded(self, a: int, b: int) -> bool:
        x, y = self._row(a), self._row(b)
        ok, why = DD.guard_decide(x[0], y[0], x[1], y[1], x[2], y[2], self.cp.p.near_dup.guard)
        if why == "too_long":
            self.too_long += 1
        return ok


# ───────────────────────────── 중복(단계 D) ─────────────────────────────


def _rep_key(info: dict[int, list[Any]], cp: CrossPrep, idx: int) -> tuple[Any, ...]:
    _i, _ci, did, src, ln, flags, _h = info[idx]
    return (cp.rank.get(src, PRIORITY_DEFAULT), -ln, src, did)


def _d1_task(k: int) -> dict[str, Any]:
    """정확 중복 — 분할 k 의 docinfo 에서 같은 해시 묶음(제외 문서는 후보가 아님)."""
    wd: Path = _CTX["wd"]
    by: dict[str, list[list[Any]]] = {}
    n_rows = 0
    for r in PAR.read_rows_of(PAR.part_files(wd / "A", "docinfo", k)):
        n_rows += 1
        if r[5]:
            continue
        by.setdefault(r[6], []).append(r)
    groups: list[list[int]] = []
    rows: list[list[Any]] = []
    for rs in by.values():
        if len(rs) >= 2:
            groups.append([r[0] for r in rs])
            rows += rs
    return {"files": [], "n": n_rows, "groups": groups, "rows": rows}


def _d2_task(k: int) -> dict[str, Any]:
    """근접 후보 — 밴드 분할 k 에서 같은 열쇠를 가진 문서 묶음의 쌍(정확 중복은 대표로 접음). 쌍은 쌍 열쇠 해시 분할(j)별 조각 파일로."""
    wd: Path = _CTX["wd"]
    exact_rep: dict[int, int] = _CTX["exact_rep"]
    keys: array[int] = array("Q")
    idxs: array[int] = array("q")
    for kk, idx in PAR.read_rows_of(PAR.part_files(wd / "A", "bands", k)):
        keys.append(kk)
        idxs.append(idx)
    n_rows = len(keys)
    order = sorted(range(n_rows), key=keys.__getitem__)
    pw = PAR.LazyWriters(wd / "D", "pairs", k, P_PART, wd)
    i = 0
    while i < n_rows:
        j = i
        key = keys[order[i]]
        while j < n_rows and keys[order[j]] == key:
            j += 1
        if j - i >= 2:
            ids = {exact_rep.get(idxs[o], idxs[o]) for o in order[i:j]}
            if len(ids) >= 2:
                s = sorted(ids)
                if len(s) <= 30:
                    ps = [(a, b) for ii, a in enumerate(s) for b in s[ii + 1 :]]
                else:  # 큰 묶음(양식 문서) — 별 모양 + 이웃 사슬(간선은 어차피 정확 Jaccard 로 검증)
                    ps = [(s[0], b) for b in s[1:]] + list(zip(s[1:], s[2:], strict=False))
                for a, b in ps:
                    pw.write(part_of(f"{a}:{b}"), f"[{a},{b}]\n")
        i = j
    return {"files": pw.close(), "n": n_rows}


def _s_task(j: int) -> dict[str, Any]:
    """쌍 분할 j — 중복 쌍을 지우고 (샤드 위치, 번호) 순으로 정렬한 쌍 배열. 이 순서가 근접 합치기의 적용 순서."""
    wd: Path = _CTX["wd"]
    loc: DocLoc = _CTX["loc"]
    seen: set[tuple[int, int]] = set()
    for a, b in PAR.read_rows_of(PAR.part_files(wd / "D", "pairs", j)):
        seen.add((a, b))
    order = sorted(seen, key=lambda ab: (loc.locate(ab[0])[:2], loc.locate(ab[1])[:2], ab))
    aa: array[int] = array("q")
    bb: array[int] = array("q")
    for a, b in order:
        aa.append(a)
        bb.append(b)
    return {"files": [], "cand": len(seen), "a": aa.tobytes(), "b": bb.tobytes()}


def _jac_task(item: list[int]) -> dict[str, Any]:
    """쌍 배열 [lo, hi) 의 정확 Jaccard — 문턱 이상인 위치와 값만(순수 함수; 적용 순서는 부모가 정함)."""
    lo, hi = item
    pa: array[int] = _CTX["pa_all"]
    pb: array[int] = _CTX["pb_all"]
    store = _CTX["store"]
    th = _CTX["nd"].threshold
    ver: list[list[Any]] = []
    for pos in sorted(
        range(lo, hi), key=lambda q: (pa[q], pb[q])
    ):  # 같은 문서의 집합을 이어서 쓰려고 번호 순으로
        jac = DD.jaccard(store.shingles(pa[pos]), store.shingles(pb[pos]))
        if jac >= th:
            ver.append([pos, jac])
    ver.sort()
    return {"files": [], "ver": ver}


def _guard_task(item: list[list[int]]) -> dict[str, Any]:
    store = _CTX["store"]
    before = getattr(store, "too_long", 0)
    ok = [bool(store.guarded(x, y)) for x, y in item]
    return {"files": [], "ok": ok, "too_long": getattr(store, "too_long", 0) - before}


def _w_task(k: int) -> dict[str, Any]:
    wd: Path = _CTX["wd"]
    want: set[int] = _CTX["want"]
    return {
        "files": [],
        "rows": [
            r for r in PAR.read_rows_of(PAR.part_files(wd / "A", "docinfo", k)) if r[0] in want
        ],
    }


def _evaluate_guards(
    pool: PAR.Workers, ctl: PAR.Control, qs: list[tuple[int, int]], rnd: int
) -> list[bool]:
    """모르는 guard 판정을 일꾼에게 나눠 계산한다. 판정 하나의 비용은 두 글 길이의 **곱**에 가깝게 늘어나므로(difflib 의 최장 일치 탐색이 글자 위치 쌍을 훑음 —
    선형으로 어림하면 가장 비싼 쌍들이 한 조각·한 일꾼에 몰려 몇 시간 꼬리가 생김) 곱 비용이 큰 것부터, 조각 하나의 비용 합이 상한을 넘지 않게 묶는다 —
    매우 긴 글 쌍은 혼자 한 조각이 되어 맨 먼저 나간다. 결과는 질의 순서대로(조각 나누기·보내는 순서는 값에 영향이 없음)."""
    store = _CTX["store"]
    size = getattr(store, "size", None)
    lens = [(size(x), size(y)) if size else (1, 1) for x, y in qs]
    costs = [lx * ly for lx, ly in lens]  # 곱 — 가장 비싼 쌍이 자기 조각을 차지
    order = sorted(range(len(qs)), key=lambda i: (-costs[i], qs[i]))
    want = max(ctl.workers * 8, 1)
    cap = max(sum(costs) // want, 1)
    per = max(
        1, min(GUARD_CHUNK, -(-len(qs) // want))
    )  # 한 조각 쌍 수 상한 — 곱 비용 하나가 합을 지배해도 조각이 일꾼 수의 8배 이상 나오게
    chunks: list[list[int]] = []
    cur: list[int] = []
    acc = 0
    for i in order:
        if (
            cur and acc + costs[i] > cap
        ):  # 이 쌍을 더하면 상한을 넘음 — 앞 조각을 닫음(큰 쌍은 혼자 조각)
            chunks.append(cur)
            cur, acc = [], 0
        cur.append(i)
        acc += costs[i]
        if len(cur) >= per or acc >= cap:
            chunks.append(cur)
            cur, acc = [], 0
    if cur:
        chunks.append(cur)
    res = pool.map(
        _guard_task,
        [[list(qs[i]) for i in c] for c in chunks],
        label=f"D3 guard 판정 {rnd}회차",
        weights=[float(sum(sum(lens[i]) for i in c)) for c in chunks],
        unit="bytes",
    )
    ok = [False] * len(qs)
    _CTX["guard_too_long"] = _CTX.get("guard_too_long", 0) + sum(r.get("too_long", 0) for r in res)
    for c, r in zip(chunks, res, strict=True):
        for i, v in zip(c, r["ok"], strict=True):
            ok[i] = v
    return ok


def _simulate(
    nd: Any,
    pa: Sequence[int],
    pb: Sequence[int],
    ver: Sequence[Sequence[Any]],
    guarded: Callable[[int, int], bool],
) -> tuple[DD.UnionFind, dict[int, float], list[tuple[int, int, float]], set[int], int]:
    """검증을 통과한 쌍(= 적용 순서대로)에 union·guard 를 순차 적용한다 — 병렬 판 이전의 D3 루프와 같은 글(처리 순서가 결과를 바꿈).
    반환: (union-find, 문서별 최대 Jaccard, 받아들인 쌍 [(a, b, jac)], 정보가 필요한 문서, guard 거부 수)."""
    uf = DD.UnionFind()
    best_j: dict[int, float] = {}
    accepted: list[tuple[int, int, float]] = []
    need_info: set[int] = set()
    components: dict[int, set[int]] = {}
    rejected = 0
    guard = nd.guard
    for pos, jac in ver:
        a, b = pa[pos], pb[pos]
        if guard is not None:
            ra = uf.find(a) if a in uf.p else a
            rb = uf.find(b) if b in uf.p else b
            ga = components.get(ra, {a})
            gb = components.get(rb, {b})
            if ga != gb and (
                len(ga | gb) > guard.component_max_docs
                or any(not guarded(x, y) for x in ga for y in gb)
            ):
                rejected += 1
                continue
            combined = ga | gb
        uf.union(a, b)
        if guard is not None:
            components.pop(ra, None)
            components.pop(rb, None)
            components[uf.find(a)] = combined
        for x in (a, b):
            best_j[x] = max(best_j.get(x, 0.0), jac)
            need_info.add(x)
        accepted.append((a, b, jac))
    return uf, best_j, accepted, need_info, rejected


def _apply_with_guard(
    nd: Any,
    pa: Sequence[int],
    pb: Sequence[int],
    ver: Sequence[Sequence[Any]],
    evaluate: Callable[[list[tuple[int, int]], int], list[bool]],
    direct: Callable[[int, int], bool],
    rounds: int | None = None,
    cache: dict[tuple[int, int], bool] | None = None,
) -> tuple[DD.UnionFind, dict[int, float], list[tuple[int, int, float]], set[int], int]:
    """guard 판정(순수 함수)을 일꾼이 모아 계산하게 하면서도 적용은 순차 규칙 그대로인 결과를 낸다.
    아직 모르는 판정은 「통과」로 두고 한 번 적용해 모르는 판정 목록을 모으고(→ `evaluate` 가 한꺼번에 계산) 알게 된 값으로 처음부터 다시 적용한다.
    한 번 적용할 때 모르는 판정이 하나도 없으면 그 결과는 판정을 하나씩 직접 부른 순차 적용과 같다(적용 중 쓰인 판정이 모두 진짜 값이므로).
    회차 상한을 넘거나 모르는 판정이 몇 개 안 남으면 남은 판정은 `direct` 로 필요한 것만 하나씩 계산한다(결과는 같고 느릴 뿐).
    guard 판정은 두 글에 대칭(`guard_pair(x, y) == guard_pair(y, x)` — 시험이 확인)이라 열쇠는 (작은 번호, 큰 번호)."""
    cache = {} if cache is None else cache
    for rnd in range(1, (GUARD_ROUNDS if rounds is None else rounds) + 1):
        misses: set[tuple[int, int]] = set()

        def guarded(x: int, y: int, _m: set[tuple[int, int]] = misses) -> bool:
            k = (x, y) if x < y else (y, x)
            v = cache.get(k)
            if v is None:
                _m.add(k)  # 아직 모르는 판정 — 낙관적으로 통과로 두고 모아서 한꺼번에 계산
                return True
            return v

        got = _simulate(nd, pa, pb, ver, guarded)
        if not misses:
            return got
        if len(misses) < GUARD_DIRECT_BELOW:
            break
        qs = sorted(misses)
        for q, ok in zip(qs, evaluate(qs, rnd), strict=True):
            cache[q] = ok

    def guarded_lazy(x: int, y: int) -> bool:
        k = (x, y) if x < y else (y, x)
        v = cache.get(k)
        if v is None:
            v = cache[k] = bool(direct(*k))
        return v

    return _simulate(nd, pa, pb, ver, guarded_lazy)


def _apply_by_component(
    nd: Any,
    pa: Sequence[int],
    pb: Sequence[int],
    ver: Sequence[Sequence[Any]],
    evaluate: Callable[[list[tuple[int, int]], int], list[bool]],
    direct: Callable[[int, int], bool],
    rounds: int | None = None,
) -> tuple[DD.UnionFind, dict[int, float], list[tuple[int, int, float]], set[int], int]:
    """guard 가 있는 근접 합치기의 적용 — 검증된 간선의 **연결 성분(guard 를 무시한 것)은 서로 영향이 없으므로** 성분별로 나눠 적용한다.
    성분이 `component_max_docs` 이하면 적용 중 물어볼 수 있는 모든 판정이 성분 안의 문서 쌍이라, 쌍 전부를 처음에 한꺼번에 계산해 두고 한 번에 적용한다
    (회차가 필요 없음 — 순차 적용도 이 성분에서는 거의 모든 쌍을 어차피 물음). 더 큰 성분만 `_apply_with_guard` 의 모아 돌리기 회차를 쓰고, 회차마다 큰 성분의
    간선만 다시 적용하므로 비용이 작다. 두 갈래의 결과는 성분이 겹치지 않아 그대로 합쳐진다."""
    from itertools import combinations

    guard = nd.guard
    uf0 = DD.UnionFind()
    for pos, _jac in ver:
        uf0.union(pa[pos], pb[pos])
    comps = uf0.groups()
    small_root = {r for r, m in comps.items() if len(m) <= guard.component_max_docs}
    small = [e for e in ver if uf0.find(pa[e[0]]) in small_root]
    big = [e for e in ver if uf0.find(pa[e[0]]) not in small_root]
    cache: dict[tuple[int, int], bool] = {}
    qs = sorted({q for r in small_root for q in combinations(sorted(comps[r]), 2)})
    if qs:
        for q, ok in zip(qs, evaluate(qs, 0), strict=True):
            cache[q] = ok

    def lookup(x: int, y: int) -> bool:
        k = (x, y) if x < y else (y, x)
        v = cache.get(k)
        if v is None:  # 성분 안 쌍은 모두 계산했으므로 여기 오지 않음 — 오면 직접 계산(결과는 같음)
            v = cache[k] = bool(direct(*k))
        return v

    uf1, best1, acc1, need1, rej1 = _simulate(nd, pa, pb, small, lookup)
    uf2, best2, acc2, need2, rej2 = _apply_with_guard(
        nd, pa, pb, big, evaluate, direct, rounds, cache
    )
    uf1.p.update(uf2.p)
    best1.update(best2)
    return uf1, best1, acc1 + acc2, need1 | need2, rej1 + rej2


def phase_dedup(
    cp: CrossPrep, wd: Path, loc: DocLoc, n_docs: int, ctl: PAR.Control | None = None
) -> dict[str, Any]:
    """정확 중복 묶음 → 근접 후보(밴드) → 정확 Jaccard 검증 → 연결 성분 → 대표·표시 행. 반환: 셈과 표본 쌍 목록.
    분할(32)·쌍 조각은 일꾼이 나눠 읽고, 순서가 결과를 바꾸는 union·guard 적용만 부모가 순차로 한다."""
    ctl = ctl or PAR.Control()
    nd = cp.p.near_dup
    assert nd is not None
    st: Counter[str] = Counter()
    info: dict[int, list[Any]] = {}  # 근접·정확 중복에 든 문서만(위로 올림)
    excl_doc = cp.excl_doc_units
    all_doc_units = cp.doc_units
    shutil.rmtree(wd / "D", ignore_errors=True)  # 앞선 중단 실행의 쌍 조각이 섞이지 않게
    _CTX.update(cp=cp, wd=wd, loc=loc, nd=nd)
    # D1 정확 중복
    exact_groups: list[list[int]] = []
    biggest = 0
    with PAR.Workers(ctl) as pool:
        res1 = pool.map(_d1_task, list(range(P_PART)), label="D1 정확 중복")
    for r in res1:
        biggest = max(biggest, r["n"])
        exact_groups += r["groups"]
        for row in r["rows"]:
            info[row[0]] = row
    del res1
    st["exact_groups"] = len(exact_groups)
    exact_rep: dict[int, int] = {}
    for g in exact_groups:
        elig = [i for i in g if info[i][2] not in all_doc_units] or g
        rep = min(elig, key=lambda i: _rep_key(info, cp, i))
        for i in g:
            exact_rep[i] = rep
        st["exact_docs_members"] += len(g)
        st["exact_docs_non_rep"] += len(g) - 1
    # D2 근접 후보 — 밴드 분할마다 같은 키를 가진 문서 묶음에서 쌍을 만듦(정확 중복은 대표로 접음)
    _CTX["exact_rep"] = exact_rep
    with PAR.Workers(ctl) as pool:
        res2 = pool.map(_d2_task, list(range(P_PART)), label="D2 근접 후보(밴드)")
    biggest = max([biggest, *[r["n"] for r in res2]])
    # D3 검증 — 쌍 배열(적용 순서) → 정확 Jaccard(일꾼) → union·guard(부모, 같은 순서)
    with PAR.Workers(ctl) as pool:
        res3 = pool.map(_s_task, list(range(P_PART)), label="D3 후보 쌍 모으기")
    cand = sum(r["cand"] for r in res3)
    pa_all: array[int] = array("q")
    pb_all: array[int] = array("q")
    for r in res3:
        pa_all.frombytes(r["a"])
        pb_all.frombytes(r["b"])
    del res3
    n_pairs = len(pa_all)
    need = bytearray(max(n_docs, 1) + 1)
    for x in pa_all:
        need[x] = 1
    for x in pb_all:
        need[x] = 1
    store = DocStore(cp, loc, wd, need)
    del need
    _CTX.update(pa_all=pa_all, pb_all=pb_all, store=store)
    chunk = min(JAC_CHUNK, max(JAC_CHUNK_MIN, -(-n_pairs // 256)))
    items = [[lo, min(lo + chunk, n_pairs)] for lo in range(0, n_pairs, chunk)]
    resume = PAR.Resume(ctl.part, ctl.key, "J", items) if ctl.part is not None else None
    with PAR.Workers(ctl) as pool:
        resj = pool.map(
            _jac_task,
            items,
            label="D3 정확 Jaccard",
            weights=[float(b - a) for a, b in items],
            resume=resume,
        )
        ver = [x for r in resj for x in r["ver"]]
        del resj
        if nd.guard is None:
            applied = _simulate(nd, pa_all, pb_all, ver, lambda x, y: True)
        else:

            def evaluate(qs: list[tuple[int, int]], rnd: int) -> list[bool]:
                return _evaluate_guards(pool, ctl, qs, rnd)

            applied = _apply_by_component(
                nd, pa_all, pb_all, ver, evaluate, lambda x, y: bool(_CTX["store"].guarded(x, y))
            )
    uf, best_j, accepted, need_info, rejected = applied
    if rejected:
        st["near_guard_rejected"] = rejected
    too_long = _CTX.pop("guard_too_long", 0) + (
        getattr(store, "too_long", 0) if nd.guard is not None else 0
    )
    if too_long:
        st["near_guard_too_long"] = (
            too_long  # 그 가운데 길이 상한으로 대조 없이 합치지 않은 판정 수
        )
    if accepted:
        st["near_verified"] = len(accepted)
    sample_pairs = [
        (hashlib.sha256(f"{a}:{b}".encode()).hexdigest(), a, b, jac) for a, b, jac in accepted
    ]
    st["near_candidate"] = cand
    del ver, pa_all, pb_all, store
    for key in ("pa_all", "pb_all", "store"):
        _CTX.pop(key, None)
    # 정보가 필요한 문서(근접 성분에 든 대표)의 행을 다시 읽어 올림
    want = need_info - set(info)
    if want:
        _CTX["want"] = want
        with PAR.Workers(ctl) as pool:
            resw = pool.map(_w_task, list(range(P_PART)), label="D 근접 묶음 문서 정보")
        for r in resw:
            for row in r["rows"]:
                info[row[0]] = row
        _CTX.pop("want", None)
    _CTX.pop("exact_rep", None)
    # D4 묶음·대표·표시 행
    clusters: dict[int, set[int]] = {}
    for root, members in uf.groups().items():
        full: set[int] = set()
        for m in members:
            full.add(m)
        clusters[root] = full
    in_near = set().union(*clusters.values()) if clusters else set()
    for g in exact_groups:
        rep = exact_rep[g[0]]
        if rep in in_near:
            continue  # 근접 묶음이 흡수
        clusters.setdefault(rep, set()).add(rep)
    # 정확 중복 구성원을 대표가 속한 묶음에 붙임
    members_of: dict[int, list[int]] = {}
    for i, rep in exact_rep.items():
        members_of.setdefault(rep, []).append(i)
    out_rows: list[dict[str, Any]] = []
    n_near_groups = 0
    n_near_members = 0
    reps_log: dict[int, int] = {}
    for nodes in clusters.values():
        full = set()
        for n_ in nodes:
            full.update(members_of.get(n_, [n_]))
        if len(full) < 2:
            continue
        near = len(nodes) >= 2
        elig = [i for i in full if info[i][2] not in all_doc_units] or sorted(full)
        rep = min(elig, key=lambda i: _rep_key(info, cp, i))
        if near:
            n_near_groups += 1
            n_near_members += len(full)
        of_res = any(info[i][2] in excl_doc for i in full)
        cluster = "dup:" + hashlib.sha256(info[rep][2].encode("utf-8")).hexdigest()[:12]
        rep_id = info[rep][2]
        for i in sorted(full):
            row = info[i]
            exact_member = i in exact_rep and exact_rep[i] != i
            kind = "exact" if exact_member or (not near) else "near"
            jac = (
                1.0
                if kind == "exact"
                else round(best_j.get(i, best_j.get(exact_rep.get(i, i), 1.0)), 4)
            )
            reserved_self = row[2] in all_doc_units
            if i != rep:
                st["dup_non_rep_docs"] += 1
            if of_res and not reserved_self:
                st["dup_of_reserved_docs"] += 1
            reps_log[i] = rep
            out_rows.append(
                {
                    "id": row[2],
                    "unit": "doc",
                    "source": row[3],
                    "input": cp.cleans[row[1]].m["content_id"],
                    "dup": {
                        "kind": kind,
                        "cluster": cluster,
                        "rep_id": rep_id,
                        "jaccard": jac,
                        "of_reserved": bool(of_res and not reserved_self),
                    },
                    "eval": None,
                    "flags": [],
                    "hygiene": None,
                }
            )
    st["near_groups"] = n_near_groups
    st["near_docs_members"] = n_near_members
    st["near_docs_non_rep"] = n_near_members - n_near_groups
    out_rows.sort(key=lambda r: (r["id"], r["unit"]))
    (wd / "D").mkdir(parents=True, exist_ok=True)
    (wd / "D" / "run_00000.jsonl").write_text(
        "".join(jl(r) + "\n" for r in out_rows), encoding="utf-8"
    )
    # 표본 쌍(판결 표본 — 서로 다른 원천의 정본 ↔ 가공본 쌍을 쌍 열쇠 해시 순으로)
    sample_pairs.sort()
    spairs = []
    for _h, a, b, jac in sample_pairs:
        ia, ib = info.get(a), info.get(b)
        if ia is None or ib is None or ia[3] == ib[3]:
            continue  # 표본 쌍은 서로 다른 원천의 쌍(판례 ↔ AI Hub 판결 같은 정본 ↔ 가공본)
        spairs.append(
            {"a": ia[2], "a_source": ia[3], "b": ib[2], "b_source": ib[3], "jaccard": round(jac, 4)}
        )
        if len(spairs) >= (cp.p.near_dup.precision_sample_pairs or 0):
            break
    return {"st": dict(st), "biggest_partition_rows": biggest, "sample_pairs": spairs, "runs": 1}


# ───────────────────────────── 평가 겹침 판정(단계 E) ─────────────────────────────


# D2-0421: 비정본 문서의 질문 줄기 일치에도 원천 인용 판정을 적용할 때, 줄기의 이 비율 이상이 정본 어디에도 없는 구간이면
# 인용으로 설명되지 않는 것(문항 재게시 의심)이라 `item` 을 유지한다. 사람 결정 「줄기의 절반 이상」 — 값을 바꾸려면 새 결정(꼴 D5 의 80자처럼 규칙 상수).
STEM_OUTSIDE_SHARE_MAX = 0.5


def _merge_intervals(iv: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """겹치거나 맞닿은 반열린 구간 [a, b) 들을 합쳐 정렬한 목록."""
    out: list[tuple[int, int]] = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]:
            if b > out[-1][1]:
                out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


def stem_outside_share(
    own: list[tuple[int, int]], canonical: list[tuple[int, int]], seg_len: int
) -> float:
    """한 학습 문서가 질문 줄기에서 일치한 구간(own) 가운데 정본 문서의 일치 구간 어디에도 안 덮인 글자 수 / 줄기 길이(원래 글 좌표).
    줄기 길이를 0 으로 나누지 않음(seg_len < 1 이면 1)."""
    canon = _merge_intervals(canonical)
    outside = 0
    for a, b in _merge_intervals(own):
        cur = a
        for ca, cb in canon:
            if cb <= cur or ca >= b:
                continue
            if ca > cur:
                outside += ca - cur
            cur = max(cur, cb)
            if cur >= b:
                break
        if cur < b:
            outside += b - cur
    return outside / max(seg_len, 1)


def stem_doc_class(
    *,
    contained_in_canonical: bool,
    n_distinct_docs_covering: int,
    citation_doc_count_over: int,
    outside_share: float,
    outside_share_max: float = STEM_OUTSIDE_SHARE_MAX,
) -> str:
    """비정본 **문서**의 질문 줄기 일치 하나 → `citation`(표시 없이 셈만) | `item`(문서 표시). D2-0421 — 정본 문서 자체(D2-0370)는 이 함수 전에 처리하고,
    QA 기록의 줄기는 이 함수를 거치지 않고 언제나 `item`.
    줄기의 절반 이상이 정본 밖이면 인용으로 설명되지 않아 `item`. 아니면 §17.7 갈래 2 와 같은 인용 판정(정본 일치 구간이 평가 구간을 통째 포함하거나,
    서로 다른 학습 문서가 문턱 개수 넘게 덮음)."""
    if outside_share >= outside_share_max:
        return "item"
    if contained_in_canonical or n_distinct_docs_covering > citation_doc_count_over:
        return "citation"
    return "item"


def _segment_length(ix: Any, sid: int | None, rows: list[list[Any]]) -> int:
    """평가 줄기 구간의 길이(원래 글 좌표). 색인이 있으면 그 글 길이, 없으면(내부 행/합성 probe) 그 구간의 가장 먼 일치 끝."""
    segs = getattr(ix, "segs", None)
    if sid is not None and segs is not None and 0 <= sid < len(segs):
        return len(segs[sid].nmap.text)
    return max((int(x[3]) for x in rows), default=0)


def _count_citation_stem(
    acc: dict[str, dict[str, Any]], src: str, ei: int, unit_id: str, *, noncanon: bool
) -> None:
    """질문 줄기 갈래가 원천 인용으로 판정된 일치를 평가 원천별로 모음(「법조문 인용 문항」 셈 — D2-0370·D2-0421). 평가 글자는 쓰지 않음(번호·id 만)."""
    a = acc.setdefault(
        src, {"spans": 0, "eval_items": set(), "docs": set(), "docs_noncanonical": set()}
    )
    a["spans"] += 1
    a["eval_items"].add(ei)
    a["docs"].add(unit_id)
    if noncanon:
        a["docs_noncanonical"].add(unit_id)


def _e_task(k: int) -> dict[str, Any]:
    """평가 겹침 분할 k — 대조 행(문서 쪽 A 조각 → QA 쪽 Q 조각 순)을 읽어 갈래를 판정하고 표시 행을 run 파일 하나로."""
    cp: CrossPrep = _CTX["cp"]
    wd: Path = _CTX["wd"]
    ea = cp.p.eval_overlap
    ix = cp.ix
    assert ea is not None and ix is not None
    st: Counter[str] = Counter()
    by_eval_source: Counter[str] = Counter()
    cite_stem: dict[str, dict[str, Any]] = {}  # 평가 원천 → 줄기 인용 셈(D2-0421)
    over = ea.citation_doc_count_over
    rows: list[list[Any]] = []
    rows += list(PAR.read_rows_of(PAR.part_files(wd / "A", "matches", k)))
    rows += list(PAR.read_rows_of(PAR.part_files(wd / "Q", "matches", k)))
    out_rows: list[dict[str, Any]] = []
    if rows:
        # 평가 구간별로 학습 문서가 몇 개나 덮나(보존 문서 제외)
        by_seg: dict[tuple[int, str, int | None], list[list[Any]]] = {}
        for r in rows:
            # 마지막 칸이 없는 예전 내부 행/합성 probe 는 None 으로 호환.
            by_seg.setdefault((r[0], r[1], r[15] if len(r) > 15 else None), []).append(r)
        per_unit: dict[tuple[str, str], dict[str, Any]] = {}
        for (ei, kind, segment_id), rs in by_seg.items():
            docs_rows = [r for r in rs if r[5] == "doc" and not r[8]]
            canonical_rows = [r for r in rs if r[5] == "doc" and r[7]]
            canon_iv = [(d[2], d[3]) for d in canonical_rows] if kind == "stem" else []
            seg_len: int | None = None
            share_of: dict[
                str, float
            ] = {}  # 문서 하나가 이 줄기에서 정본 밖으로 일치한 비율(문서마다 한 번)
            for r in rs:
                ea_, eb_ = r[2], r[3]
                klass: str
                if r[5] == "doc" and r[7]:
                    # D2-0370: 정본 원천 문서 자체는 줄기 일치도 원천 인용.
                    st["citation_80_plus" if r[12] >= 80 else "citation_under_80"] += 1
                    if kind == "stem":
                        _count_citation_stem(cite_stem, ix.sources[ei], ei, r[4], noncanon=False)
                    continue
                if kind == "stem" and r[5] != "doc":
                    # QA 기록의 줄기는 인용 예외 없음(D2-0370·D2-0421 — 문서에만 적용).
                    klass = "item"
                elif kind == "stem":
                    # D2-0421: 비정본 문서의 줄기 일치에도 원천 인용 판정(§17.7 갈래 2)을 적용.
                    if r[4] not in share_of:
                        if seg_len is None:
                            seg_len = _segment_length(ix, segment_id, rs)
                        own = [(x[2], x[3]) for x in rs if x[5] == "doc" and x[4] == r[4]]
                        share_of[r[4]] = stem_outside_share(own, canon_iv, seg_len)
                    cited = any(d[2] <= ea_ and d[3] >= eb_ for d in canonical_rows)
                    cover = (
                        set() if cited else {d[4] for d in docs_rows if d[2] <= ea_ and d[3] >= eb_}
                    )
                    klass = stem_doc_class(
                        contained_in_canonical=cited,
                        n_distinct_docs_covering=len(cover),
                        citation_doc_count_over=over,
                        outside_share=share_of[r[4]],
                    )
                    if klass == "citation":
                        st["citation_80_plus" if r[12] >= 80 else "citation_under_80"] += 1
                        _count_citation_stem(cite_stem, ix.sources[ei], ei, r[4], noncanon=True)
                        continue
                else:
                    cited = bool(r[7])
                    if not cited:
                        # 자기 정본 행은 위에서 처리. 다른 정본 문서가 같은
                        # 평가 segment 의 [a,b)를 덮으면 processed/QA 도 인용.
                        cited = any(
                            d is not r and d[2] <= ea_ and d[3] >= eb_ for d in canonical_rows
                        )
                    if not cited:
                        cover = {d[4] for d in docs_rows if d[2] <= ea_ and d[3] >= eb_}
                        cited = len(cover) > over
                    if cited:
                        st["citation_80_plus" if r[12] >= 80 else "citation_under_80"] += 1
                        continue
                    klass = "passage"
                if klass == "passage":
                    st["passage"] += 1
                u = per_unit.setdefault(
                    (r[4], r[5]),
                    {
                        "src": r[6],
                        "inp": r[14],
                        "kind": None,
                        "spans": [],
                        "refs": set(),
                        "ans": False,
                    },
                )
                strength = {"passage": 1, "item": 2}
                if u["kind"] is None or strength[klass] > strength.get(u["kind"], 0):
                    u["kind"] = klass
                if klass == "item" and r[13]:
                    u["ans"] = True
                u["refs"].add(ix.refs[ei])
                u["spans"].append((r[9], r[10], r[11]))
                by_eval_source[ix.sources[ei]] += 1
        for (uid, ut), u in per_unit.items():
            kind = "item_answer" if u["kind"] == "item" and u["ans"] else u["kind"]
            spans = sorted({(f or "", s, e) for f, s, e in u["spans"]})
            out_rows.append(
                {
                    "id": uid,
                    "unit": ut,
                    "source": u["src"],
                    "input": cp.cleans[u["inp"]].m["content_id"]
                    if ut == "doc"
                    else cp.qas[u["inp"]].m["content_id"],
                    "dup": None,
                    "eval": {
                        "kind": kind,
                        "spans": [
                            ({"field": f, "start": s, "end": e} if f else {"start": s, "end": e})
                            for f, s, e in spans
                        ],
                        "eval_refs": sorted(u["refs"]),
                    },
                    "flags": [],
                    "hygiene": None,
                }
            )
    files: list[str] = []
    if out_rows:
        out_rows.sort(key=lambda r: (r["id"], r["unit"]))
        (wd / "E").mkdir(parents=True, exist_ok=True)
        run = wd / "E" / f"run_{k:05d}.jsonl"
        run.write_text("".join(jl(r) + "\n" for r in out_rows), encoding="utf-8")
        files.append(run.relative_to(wd).as_posix())
    return {
        "files": files,
        "st": dict(st),
        "by_eval_source": dict(by_eval_source),
        "citation_stem": {
            src: {
                "spans": a["spans"],
                "eval_items": sorted(a["eval_items"]),
                "docs": sorted(a["docs"]),
                "docs_noncanonical": sorted(a["docs_noncanonical"]),
            }
            for src, a in cite_stem.items()
        },
    }


def phase_eval(cp: CrossPrep, wd: Path, ctl: PAR.Control | None = None) -> dict[str, Any]:
    """대조 행(분할마다)을 읽어 갈래(item·item_answer·passage / 원천 인용은 셈만)를 판정하고 표시 행을 분할마다 run 으로 냄.
    같은 단위의 행이 여러 분할에 흩어질 수 있어 분할별 부분 결과를 run 으로 내고 합쳐 쓰기가 분할 번호 순으로 합침(한 일꾼이 분할을 차례로 돈 것과 같은 순서)."""
    ctl = ctl or PAR.Control()
    ea = cp.p.eval_overlap
    assert ea is not None
    if cp.ix is None:
        return {"st": {}, "runs": 0, "unit_kinds": {}}
    shutil.rmtree(wd / "E", ignore_errors=True)
    _CTX.update(cp=cp, wd=wd)
    with PAR.Workers(ctl) as pool:
        res = pool.map(_e_task, list(range(P_PART)), label="E 평가 겹침 판정")
    st: Counter[str] = Counter()
    by_eval_source: Counter[str] = Counter()
    cite: dict[str, dict[str, Any]] = {}
    runs = 0
    for r in res:
        st.update(r["st"])
        by_eval_source.update(r["by_eval_source"])
        runs += len(r["files"])
        for src, a in (r.get("citation_stem") or {}).items():
            c = cite.setdefault(
                src, {"spans": 0, "eval_items": set(), "docs": set(), "docs_noncanonical": set()}
            )
            c["spans"] += a["spans"]
            for key in ("eval_items", "docs", "docs_noncanonical"):
                c[key].update(a[key])
    # 평가 문항은 분할(eval_idx % P_PART)로 갈려 겹치지 않지만, 문서는 여러 분할에 걸칠 수 있어 합집합으로 센다.
    citation_stem = {
        src: {
            "spans": c["spans"],
            "eval_items": len(c["eval_items"]),
            "docs": len(c["docs"]),
            "docs_noncanonical": len(c["docs_noncanonical"]),
        }
        for src, c in sorted(cite.items())
    }
    return {
        "st": dict(st),
        "runs": runs,
        "by_eval_source": dict(by_eval_source),
        "citation_stem_by_eval_source": citation_stem,
    }


# ───────────────────────────── 합쳐 쓰기 ─────────────────────────────

_STRENGTH = {"passage": 1, "item": 2, "item_answer": 3}


def _merge(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """같은 단위의 부분 행 둘을 합침 — dup·hygiene 은 있는 쪽, eval 은 강한 갈래·구간 합집합, flags 는 합집합."""
    out = dict(a)
    for k in ("dup", "hygiene"):
        if out.get(k) is None:
            out[k] = b.get(k)
    ea, eb = a.get("eval"), b.get("eval")
    if ea and eb:
        kind = max((ea["kind"], eb["kind"]), key=lambda x: _STRENGTH[x])
        seen = {jl(s) for s in ea["spans"]}
        spans = ea["spans"] + [s for s in eb["spans"] if jl(s) not in seen]
        out["eval"] = {
            "kind": kind,
            "spans": spans,
            "eval_refs": sorted(set(ea["eval_refs"]) | set(eb["eval_refs"])),
        }
    else:
        out["eval"] = ea or eb
    out["flags"] = sorted(set(a.get("flags") or []) | set(b.get("flags") or []))
    return out


def merged_rows(wd: Path) -> Iterator[dict[str, Any]]:
    files = sorted(
        list((wd / "D").glob("run_*.jsonl"))
        + list((wd / "E").glob("run_*.jsonl"))
        + list((wd / "Q").glob("run_*.jsonl"))
    )
    streams = [(((r["id"], r["unit"]), i, r) for r in read_rows(f)) for i, f in enumerate(files)]
    cur: dict[str, Any] | None = None
    for _k, _i, r in heapq.merge(*streams, key=lambda t: (t[0], t[1])):
        if cur is not None and (cur["id"], cur["unit"]) == (r["id"], r["unit"]):
            cur = _merge(cur, r)
        else:
            if cur is not None:
                yield cur
            cur = r
    if cur is not None:
        yield cur
