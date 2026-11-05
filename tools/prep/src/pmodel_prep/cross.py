# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, PLC0415, SIM115 — 모듈 한 글자 별칭
"""`cross` — 원천을 가로지르는 표시 겹(docs/tools/prep.md §17.6~§17.8·§17.2). 정확·근접 중복, 평가 문항 겹침, 학습 QA 위생을 **표시만** 낸다
(원천별 정제 산출을 다시 쓰지 않음). 단계: A 문서 훑기(서명·평가 대조) → Q QA 훑기(위생·평가 대조) → D 중복(정확→후보→검증) → E 평가 겹침 판정 → 쓰기.
메모리: 밴드 열쇠·평가 대조 행은 조각 파일(`_partial/<key>/cross/`)에 쓰고 조각마다 읽음 — 문서 수에 비례해 늘지 않는다(근접 후보로 올라온 문서의
상태만 올림). ★ 평가 쪽 글은 메모리에만 — 어느 파일·measure·로그에도 평가 쪽 글자를 쓰지 않는다(`evalmatch.py`).
"""

from __future__ import annotations

import hashlib
import heapq
import json
import re
import zlib
from bisect import bisect_right
from collections import Counter, OrderedDict
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import dedup as DD
from . import evalmatch as EM
from . import hygiene as H
from . import outread
from . import qahygiene as QH
from . import srules as SR
from .checks import Ctx, InputArt
from .params import PrepParams, SourceRule
from .shards import iter_shards
from .surrogate import Surrogator
from .tables import TableSet

P_PART = 32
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


# ───────────────────────────── 서명·행 쓰기(단계 A) ─────────────────────────────


@dataclass
class DocLoc:
    starts: list[int] = field(default_factory=list)  # 샤드가 시작하는 문서 번호
    where: list[tuple[int, str]] = field(default_factory=list)  # (clean 입력 번호, 샤드 이름)

    def locate(self, idx: int) -> tuple[int, str, int]:
        i = bisect_right(self.starts, idx) - 1
        return self.where[i][0], self.where[i][1], idx - self.starts[i]


def phase_docs(
    cp: CrossPrep, wd: Path, limit_units: set[str] | None
) -> tuple[dict[str, int], DocLoc, int]:
    """모든 정제 산출 문서를 한 번 훑어 정확 해시·밴드 열쇠·평가 대조 행을 조각 파일에 씀. 반환: (셈, 문서 위치표, 문서 수)."""
    p = cp.p
    nd = p.near_dup
    assert nd is not None
    st: Counter[str] = Counter()
    docinfo = Writers(wd / "A", "docinfo")
    bands = Writers(wd / "A", "bands")
    matches = Writers(wd / "A", "matches")
    loc = DocLoc()
    idx = -1
    ad_lines: dict[str, Counter[int]] = {}
    try:
        for ci, a in enumerate(cp.cleans):
            src = cp.sources[ci]
            canon = src in cp.canonical
            web = bool(((p.source_rules or {}).get(src) or SourceRule()).ad)
            shard_names = [
                sp.name for sp in sorted((a.dir / "documents").glob("shard_*.jsonl.zst"))
            ]
            for sn in shard_names:
                loc.starts.append(idx + 1)
                loc.where.append((ci, sn))
                for rec, attrs in outread.iter_out_shard(a.dir, sn):
                    if limit_units is not None and rec["id"] not in limit_units:
                        idx += 1  # 위치표는 모든 문서를 셈(표본 실행도 같은 번호 규칙)
                        continue
                    idx += 1
                    st[f"in_docs.{src}"] += 1
                    spans = [
                        x
                        for k in ("pmodel__prep__surrogate", "pmodel__prep__court_masked")
                        for x in attrs.get(k, [])
                    ]
                    cmp = DD.compare_text(rec["text"], spans)
                    excluded = (rec.get("labels") or {}).get("exclude_reason") is not None
                    if web:
                        c = ad_lines.setdefault(src, Counter())
                        if len(c) < 3_000_000:
                            for ln in {
                                x.strip() for x in rec["text"].split("\n") if len(x.strip()) >= 10
                            }:
                                c[zlib.crc32(ln.encode("utf-8"))] += 1
                    ehash = DD.exact_hash(cmp)
                    docinfo.write(
                        part_of(ehash),
                        [idx, ci, rec["id"], src, len(cmp), 1 if excluded else 0, ehash],
                    )
                    if not excluded:
                        sig = DD.oph_signature(
                            DD.shingle_crc(DD.shingle_text(cmp)), nd.bands * nd.rows
                        )
                        if sig is not None:
                            for k in DD.band_keys(sig, nd.bands, nd.rows):
                                bands.write(k % P_PART, [k, idx])
                    if cp.ix is not None:
                        norm, nmap = EM.norm_with_map(cmp)
                        for m in EM.find_matches(cp.ix, norm, nmap):
                            ts_ = DD.to_output_coord(spans, m.t_start)
                            te_ = DD.to_output_coord(spans, m.t_end)
                            ans = m.kind == "stem" and EM.answers_in(cp.ix, m.eval_idx, norm)
                            matches.write(
                                m.eval_idx % P_PART,
                                [m.eval_idx, m.kind, m.e_start, m.e_end, rec["id"], "doc", src, 1 if canon else 0,
                                 1 if rec["id"] in cp.doc_units else 0, None, ts_, te_, m.length, 1 if ans else 0, ci, m.segment_id],
                            )  # fmt: skip
    finally:
        docinfo.close()
        bands.close()
        matches.close()
    for src, c in ad_lines.items():
        st[f"ad_lines_seen.{src}"] = len(c)
        st[f"ad_lines_repeated.{src}"] = sum(1 for v in c.values() if v >= 2)
        st[f"ad_lines_capped.{src}"] = 1 if len(c) >= 3_000_000 else 0
    return dict(st), loc, idx + 1


# ───────────────────────────── QA 훑기(단계 Q) ─────────────────────────────


def phase_qa(cp: CrossPrep, wd: Path, limit_ids: set[str] | None) -> dict[str, Any]:
    """학습 쪽 QA 기록: 위생 표시(문서와 같은 게이트 함수 — 글은 고치지 않음)·가림 표지·라벨러 지시·평가 대조. 표시 행은 정렬된 조각(run)으로."""
    p = cp.p
    ea = p.eval_overlap
    assert ea is not None
    st: Counter[str] = Counter()
    hist: Counter[str] = Counter()
    matches = Writers(wd / "Q", "matches")
    rows: list[dict[str, Any]] = []
    runs = 0
    mask_tags = cp.ts.mask_marking

    def flush() -> None:
        nonlocal rows, runs
        if rows:
            rows.sort(key=lambda r: (r["id"], r["unit"]))
            (wd / "Q").mkdir(parents=True, exist_ok=True)
            (wd / "Q" / f"run_{runs:05d}.jsonl").write_text(
                "".join(jl(r) + "\n" for r in rows), encoding="utf-8"
            )
            runs += 1
            rows = []

    try:
        for qi, a in enumerate(cp.qas):
            for rec in iter_shards(a.dir / "records"):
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
                    unit_norm = EM.norm_win(" ".join(t for _p, t in fields))
                    for path, text in fields:
                        norm, nmap = EM.norm_with_map(text)
                        for m in EM.find_matches(cp.ix, norm, nmap):
                            ans = m.kind == "stem" and EM.answers_in(cp.ix, m.eval_idx, unit_norm)
                            matches.write(
                                m.eval_idx % P_PART,
                                [m.eval_idx, m.kind, m.e_start, m.e_end, rec["id"], "record", src, 0, 0, path, m.t_start, m.t_end, m.length, 1 if ans else 0, qi, m.segment_id],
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
                                [ei, "stem", 0, 0, rec["id"], "record", src, 0, 0, "prompt.question", 0, len(q), len(EM.norm_win(q)), 1 if ans else 0, qi, None],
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
                    if len(rows) >= 50000:
                        flush()
    finally:
        matches.close()
    flush()
    return {"st": dict(st), "stem_hist": dict(hist), "runs": runs}


# ───────────────────────────── 문서 저장소(근접 검증용 — 작은 LRU) ─────────────────────────────


class DocStore:
    """문서 번호 → 조각 집합. 샤드를 통째로 풀어 LRU(샤드 4개)에 둠 — 후보 쌍을 샤드 순으로 정렬해 들어오면 같은 샤드를 다시 풀지 않음."""

    def __init__(self, cp: CrossPrep, loc: DocLoc, shards: int = 4) -> None:
        self.cp, self.loc = cp, loc
        self.cache: OrderedDict[tuple[int, str], list[tuple[Any, ...]]] = OrderedDict()
        self.max = shards
        self.sets: OrderedDict[int, frozenset[int]] = OrderedDict()

    def _shard(self, ci: int, sn: str) -> list[tuple[Any, ...]]:
        k = (ci, sn)
        if k in self.cache:
            self.cache.move_to_end(k)
            return self.cache[k]
        out = []
        for rec, attrs in outread.iter_out_shard(self.cp.cleans[ci].dir, sn):
            spans = [
                x
                for kk in ("pmodel__prep__surrogate", "pmodel__prep__court_masked")
                for x in attrs.get(kk, [])
            ]
            out.append(
                (
                    rec["id"],
                    DD.shingle_text(DD.compare_text(rec["text"], spans)),
                    DD.legal_identity(rec["text"], rec.get("metadata") or {}),
                    rec["source"],
                )
            )
        self.cache[k] = out
        while len(self.cache) > self.max:
            self.cache.popitem(last=False)
        return out

    def norm(self, idx: int) -> str:
        ci, sn, ln = self.loc.locate(idx)
        return self._shard(ci, sn)[ln][1]

    def guarded(self, a: int, b: int) -> bool:
        rows = []
        for idx in (a, b):
            ci, sn, ln = self.loc.locate(idx)
            rows.append(self._shard(ci, sn)[ln])
        x, y = rows
        return DD.guard_pair(x[1], y[1], x[2], y[2], x[3], y[3], self.cp.p.near_dup.guard)

    def shingles(self, idx: int) -> frozenset[int]:
        s = self.sets.get(idx)
        if s is None:
            s = DD.shingle_set64(self.norm(idx))
            self.sets[idx] = s
            while len(self.sets) > 2000:
                self.sets.popitem(last=False)
        else:
            self.sets.move_to_end(idx)
        return s

    def doc_id(self, idx: int) -> str:
        ci, sn, ln = self.loc.locate(idx)
        return self._shard(ci, sn)[ln][0]


# ───────────────────────────── 중복(단계 D) ─────────────────────────────


def _rep_key(info: dict[int, list[Any]], cp: CrossPrep, idx: int) -> tuple[Any, ...]:
    _i, _ci, did, src, ln, flags, _h = info[idx]
    return (cp.rank.get(src, PRIORITY_DEFAULT), -ln, src, did)


def phase_dedup(cp: CrossPrep, wd: Path, loc: DocLoc, n_docs: int) -> dict[str, Any]:
    """정확 중복 묶음 → 근접 후보(밴드) → 정확 Jaccard 검증 → 연결 성분 → 대표·표시 행. 반환: 셈과 표본 쌍 목록."""
    nd = cp.p.near_dup
    assert nd is not None
    st: Counter[str] = Counter()
    info: dict[int, list[Any]] = {}  # 근접·정확 중복에 든 문서만(위로 올림)
    excl_doc = cp.excl_doc_units
    all_doc_units = cp.doc_units
    # D1 정확 중복
    exact_groups: list[list[int]] = []
    biggest = 0
    for k in range(P_PART):
        by: dict[str, list[list[Any]]] = {}
        n_rows = 0
        for r in read_rows(wd / "A" / f"docinfo_{k:03d}.jsonl"):
            n_rows += 1
            if r[5]:  # 제외 문서는 후보가 아님
                continue
            by.setdefault(r[6], []).append(r)
        biggest = max(biggest, n_rows)
        for rows in by.values():
            if len(rows) >= 2:
                exact_groups.append([r[0] for r in rows])
                for r in rows:
                    info[r[0]] = r
    st["exact_groups"] = len(exact_groups)
    exact_rep: dict[int, int] = {}
    for g in exact_groups:
        elig = [i for i in g if info[i][2] not in all_doc_units] or g
        rep = min(elig, key=lambda i: _rep_key(info, cp, i))
        for i in g:
            exact_rep[i] = rep
        st["exact_docs_members"] += len(g)
        st["exact_docs_non_rep"] += len(g) - 1
    # D2 근접 후보 — 밴드 조각마다 같은 키를 가진 문서 묶음에서 쌍을 만듦(정확 중복은 대표로 접음)
    pairs_w = Writers(wd / "D", "pairs")
    cand = 0
    try:
        for k in range(P_PART):
            groups: dict[int, set[int]] = {}
            n_rows = 0
            for key, idx in read_rows(wd / "A" / f"bands_{k:03d}.jsonl"):
                n_rows += 1
                groups.setdefault(key, set()).add(exact_rep.get(idx, idx))
            biggest = max(biggest, n_rows)
            for ids in groups.values():
                if len(ids) < 2:
                    continue
                s = sorted(ids)
                if len(s) <= 30:
                    ps = [(a, b) for i, a in enumerate(s) for b in s[i + 1 :]]
                else:  # 큰 묶음(양식 문서) — 별 모양 + 이웃 사슬(간선은 어차피 정확 Jaccard 로 검증)
                    ps = [(s[0], b) for b in s[1:]] + list(zip(s[1:], s[2:], strict=False))
                for a, b in ps:
                    pairs_w.write(part_of(f"{a}:{b}"), [a, b])
    finally:
        pairs_w.close()
    # D3 검증
    store = DocStore(cp, loc)
    uf = DD.UnionFind()
    best_j: dict[int, float] = {}
    sample_pairs: list[tuple[str, int, int, float]] = []
    need_info: set[int] = set()
    components: dict[int, set[int]] = {}
    for k in range(P_PART):
        seen: set[tuple[int, int]] = set()
        for a, b in read_rows(wd / "D" / f"pairs_{k:03d}.jsonl"):
            seen.add((a, b))
        cand += len(seen)
        for a, b in sorted(seen, key=lambda ab: (loc.locate(ab[0])[:2], loc.locate(ab[1])[:2], ab)):
            jac = DD.jaccard(store.shingles(a), store.shingles(b))
            if jac >= nd.threshold:
                if nd.guard is not None:
                    ra = uf.find(a) if a in uf.p else a
                    rb = uf.find(b) if b in uf.p else b
                    ga = components.get(ra, {a})
                    gb = components.get(rb, {b})
                    if ga != gb and (
                        len(ga | gb) > nd.guard.component_max_docs
                        or any(not store.guarded(x, y) for x in ga for y in gb)
                    ):
                        st["near_guard_rejected"] += 1
                        continue
                    combined = ga | gb
                uf.union(a, b)
                if nd.guard is not None:
                    components.pop(ra, None)
                    components.pop(rb, None)
                    components[uf.find(a)] = combined
                st["near_verified"] += 1
                for x in (a, b):
                    best_j[x] = max(best_j.get(x, 0.0), jac)
                    need_info.add(x)
                sample_pairs.append((hashlib.sha256(f"{a}:{b}".encode()).hexdigest(), a, b, jac))
    st["near_candidate"] = cand
    # 정보가 필요한 문서(근접 성분에 든 대표)의 행을 다시 읽어 올림
    want = need_info - set(info)
    if want:
        for k in range(P_PART):
            for r in read_rows(wd / "A" / f"docinfo_{k:03d}.jsonl"):
                if r[0] in want:
                    info[r[0]] = r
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


def phase_eval(cp: CrossPrep, wd: Path) -> dict[str, Any]:
    """대조 행(조각마다)을 읽어 갈래(item·item_answer·passage / 원천 인용은 셈만)를 판정하고 표시 행을 조각으로 냄."""
    ea = cp.p.eval_overlap
    ix = cp.ix
    assert ea is not None
    st: Counter[str] = Counter()
    if ix is None:
        return {"st": {}, "runs": 0, "unit_kinds": {}}
    over = ea.citation_doc_count_over
    # 단위 → {kind, spans[], refs} — 같은 단위의 행이 여러 조각에 흩어질 수 있어 조각별 부분 결과를 정렬된 run 으로 내고 쓰기에서 합침
    out_rows: list[dict[str, Any]] = []
    runs = 0
    by_eval_source: Counter[str] = Counter()

    def flush() -> None:
        nonlocal out_rows, runs
        if out_rows:
            out_rows.sort(key=lambda r: (r["id"], r["unit"]))
            (wd / "E").mkdir(parents=True, exist_ok=True)
            (wd / "E" / f"run_{runs:05d}.jsonl").write_text(
                "".join(jl(r) + "\n" for r in out_rows), encoding="utf-8"
            )
            runs += 1
            out_rows = []

    for k in range(P_PART):
        rows: list[list[Any]] = []
        for pth in (wd / "A" / f"matches_{k:03d}.jsonl", wd / "Q" / f"matches_{k:03d}.jsonl"):
            rows += list(read_rows(pth))
        if not rows:
            continue
        # 평가 구간별로 학습 문서가 몇 개나 덮나(보존 문서 제외)
        by_seg: dict[tuple[int, str, int | None], list[list[Any]]] = {}
        for r in rows:
            # 마지막 칸이 없는 예전 내부 행/합성 probe 는 None 으로 호환.
            by_seg.setdefault((r[0], r[1], r[15] if len(r) > 15 else None), []).append(r)
        per_unit: dict[tuple[str, str], dict[str, Any]] = {}
        for (ei, kind, _segment_id), rs in by_seg.items():
            docs_rows = [r for r in rs if r[5] == "doc" and not r[8]]
            canonical_rows = [r for r in rs if r[5] == "doc" and r[7]]
            for r in rs:
                ea_, eb_ = r[2], r[3]
                klass: str
                if r[5] == "doc" and r[7]:
                    # D2-0370: 정본 원천 문서 자체는 줄기 일치도 원천 인용.
                    # 비정본 문서/QA의 줄기에는 이 예외를 전파하지 않는다.
                    st["citation_80_plus" if r[12] >= 80 else "citation_under_80"] += 1
                    continue
                if kind == "stem":
                    klass = "item"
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
        if len(out_rows) >= 50000:
            flush()
    flush()
    return {"st": dict(st), "runs": runs, "by_eval_source": dict(by_eval_source)}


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
