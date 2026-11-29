# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(C·E·EP·F·M·T·TC·VP·XC) · 한글 문장부호
"""`exam_pool` 명령 — 원천 하나 → 기출꼴 참 후보 문장 풀 `exam_pool_jsonl`(docs/tools/trainset.md §22.22.1 — 계약 판 4).

시작 전 검사: exam 과 같음(examcmd.precheck — 원천 넷 · 판례 run 의 statute · 출제 법령 목록 sha · 경계 재검사 · 철회 · 권리).
사후 검사: 타입 checks(pool.*) + 도구 고유(`trainset.exam_pool_rederive` 다시 지어 바이트 대조 · 표시 겹 · 장부 · 절대경로) — 통과해야 manifest(D2-0048).
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from . import _frame as F
from . import checks as C
from . import exam as E
from . import examcmd as XC
from . import exampool as EP
from . import examrules as X
from . import prepview as VP
from . import typechecks as TC
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, ExamPoolParams

ROLE = "exam_pool"
OUT_TYPE = "exam_pool_jsonl"
POOL_MEASURES = (
    "trainset.exam_pool.counts",
    "trainset.exam_pool.ledger",
    "trainset.exam_pool.neighbors",
    "trainset.exam_pool.filter",
    "trainset.rule_version",
)
POOL_CHECKS = (
    "layout.records_shards",
    "jsonl.parse_utf8",
    "record.required_fields",
    "record.id_unique",
    "record.order_by_id",
    "text.nfc",
)
META_KEYS = (
    "source",
    "source_doc_id",
    "unit_key",
    "topic_key",
    "topic_label",
    "subject",
    "family",
    "split",
    "exposure_key",
    "doc_sha256",
)


def build_of(ctx: XC.ExamCtx) -> EP.PoolBuilt:
    return EP.build(
        ctx.ein,
        ctx.bd,
        seed=ctx.p.seed,
        limit=ctx.p.limit,
        input_is_sample=ctx.input_is_sample,
        subjects=XC.subjects_of(ctx),
        in_force_on=ctx.p.in_force_on,
    )


def parents_of(ld: XC.ExamLoaded) -> list[dict[str, str]]:
    return XC.parents_of(ld)


def run_exam_pool(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    """exam_pool — 원천 하나 → 참 후보 풀 하나(계약 §22.22.1)."""
    p = ExamPoolParams.model_validate(raw)
    params = p.model_dump(mode="json")
    ctx = XC.build_ctx(p, out)  # type: ignore[arg-type]
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    ld = ctx.ld
    parents = parents_of(ld)
    src = ctx.source or "empty"
    body = F.resolved_body(role=ROLE, command="exam_pool", params=params, cache_ignore=CACHE_IGNORE)
    key = F.derivation_key(body, parents)
    name = str(
        (bundle.get("outputs") or {}).get(ROLE) or f"{src.replace('_', '-')}-trainset-exam-pool"
    )
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    pb = build_of(ctx)
    ctx.built = pb  # type: ignore[assignment]
    names = [*C.MEASURE_NAMES, *POOL_MEASURES]
    m: dict[str, Any] = dict.fromkeys(names)
    m.update(EP.measures(pb))
    m.update(
        F.sample_measures(
            prefix="trainset", sample=pb.mat.sample if pb.mat else None, inputs=[ld.clean], by="단위",
            memory_rule="holds_units", t0=t0, fixed_seconds=round(t_read - t0, 3), fixed_rss_mb=rss_read,
            by_from_upstream=True,
        )
    )  # fmt: skip
    rights = F.rights_min([x.manifest for x in (ld.clean, ld.statute) if x is not None])

    def write(d: Path) -> None:
        F.write_sharded(d / "records", pb.records)
        (d / M.LOGS_DIR).mkdir(parents=True, exist_ok=True)
        (d / M.LOGS_DIR / "dropped.jsonl").write_text(
            "".join(
                F.dumps({"stage": "sentences", "name": n, "count": int(pb.dropped.get(n, 0))})
                + "\n"
                for n in EP.POOL_DROPS
            ),
            encoding="utf-8",
        )
        XC.write_overruled(d, pb.mat.o.overruled if pb.mat else None)

    def post(d: Path) -> list[F.Finding]:
        return post_pool(d, out, ctx, pb)

    oc = F.Outcome(ROLE, OUT_TYPE, name, body, parents, rights, write, post, key=key,
                   extra_logs={"prep_view.json": VP.diagnostics(ctx.ein.docs)})  # fmt: skip
    final = F.commit(out, oc, measures=m, meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command="exam_pool",
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


# ───────────────────────────── 사후 검사 ─────────────────────────────


def views_of(ctx: XC.ExamCtx) -> dict[str, str]:
    """문서 id → 학습 뷰 글(정제 문서 + 판례 run 의 statute)."""
    v = {str(x["id"]): str(x.get("text") or "") for x in ctx.ein.statute_docs}
    v.update({str(x["id"]): str(x.get("text") or "") for x in ctx.ein.docs})
    return v


def parse_key(k: Any) -> tuple[str, int, int] | None:
    if not isinstance(k, str) or "#" not in k:
        return None
    did, span = k.rsplit("#", 1)
    a, _, b = span.partition("-")
    if not (a.isdigit() and b.isdigit()):
        return None
    return did, int(a), int(b)


def shape_problems(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """record.required_fields — 계약 record 꼴(§22.22.1 ⑥)."""
    out = []
    for r in rows:
        rid = r.get("id")
        meta, an, cx = r.get("meta"), r.get("anchor"), r.get("context")
        nb, ru = r.get("neighbors"), r.get("rules")
        ok = (
            isinstance(rid, str)
            and isinstance(meta, Mapping)
            and set(META_KEYS) <= set(meta)
            and isinstance(an, Mapping)
            and {"doc_id", "start", "end", "text"} <= set(an)
            and isinstance(cx, Mapping)
            and {"prev", "next"} <= set(cx)
            and isinstance(nb, list)
            and all(isinstance(x, Mapping) and set(x) == {"key", "text"} for x in nb)
            and isinstance(ru, Mapping)
            and {"true", "pool"} <= set(ru)
        )
        if not ok:
            out.append(f"{rid!r}: 레코드 꼴이 계약 record 와 다름")
            continue
        if (
            meta["family"] not in ("norm", "case", "text")
            or meta["subject"] not in EP.EG_SUBJECTS_V1
        ):
            out.append(f"{rid}: family·subject 가 닫힌 목록 밖")
        if (
            rid != f"{an['doc_id']}#{an['start']}-{an['end']}"
            or meta["source_doc_id"] != an["doc_id"]
        ):
            out.append(f"{rid}: id 가 닻 열쇠 「<doc_id>#<start>-<end>」 와 다름")
    return out


def anchor_problems(rows: Sequence[Mapping[str, Any]], view: Mapping[str, str]) -> list[str]:
    """pool.anchor_text — anchor.text = 부모 정제 문서 학습 뷰 글 [start, end) · ★ meta.doc_sha256 = 그 문서 학습 뷰 글 sha256(examgen.md §16.2 ②)."""
    out = []
    for r in rows:
        an = r.get("anchor") or {}
        t = view.get(str(an.get("doc_id")))
        s, e = an.get("start"), an.get("end")
        if (
            t is None
            or not (type(s) is int and type(e) is int and 0 <= s < e <= len(t))
            or t[s:e] != an.get("text")
        ):
            out.append(f"{r.get('id')}: 닻 글이 부모 정제 문서 [{s}, {e}) 글과 다름")
        elif (r.get("meta") or {}).get("doc_sha256") != hashlib.sha256(
            t.encode("utf-8")
        ).hexdigest():
            out.append(
                f"{r.get('id')}: meta.doc_sha256 이 부모 정제 문서 학습 뷰 글 sha256 과 다름"
            )
    return out


def neighbor_problems(
    rows: Sequence[Mapping[str, Any]],
    view: Mapping[str, str],
    scope_of: Mapping[str, str],
    scopes: Mapping[str, Sequence[tuple[str, str]]],
) -> list[str]:
    """pool.neighbors_scope — 이웃 ≤ 8 · 같은 범위 안 · 자기 문장·같은 글 아님 · 글 = 부모 원문 구간 · 열쇠 겹침 없음."""
    sets = {sc: {k for k, _t in v} for sc, v in scopes.items()}
    out = []
    for r in rows:
        rid = r.get("id")
        sc = scope_of.get(str(rid))
        nb = r.get("neighbors") or []
        me = X.nz(str((r.get("anchor") or {}).get("text") or ""))
        keys = [x.get("key") for x in nb]
        if len(nb) > EP.NEIGHBORS or len(set(keys)) != len(keys):
            out.append(f"{rid}: 이웃이 {EP.NEIGHBORS} 넘거나 열쇠가 겹침")
            continue
        for x in nb:
            pk = parse_key(x.get("key"))
            t = view.get(pk[0]) if pk else None
            if pk is None or t is None or t[pk[1] : pk[2]] != x.get("text"):
                out.append(f"{rid}: 이웃 {x.get('key')} 글이 부모 원문 구간과 다름")
                break
            if sc is None or x["key"] not in sets.get(sc, set()):
                out.append(f"{rid}: 이웃 {x['key']} 가 닻의 범위({sc}) 밖")
                break
            if x["key"] == rid or X.nz(str(x["text"])) == me:
                out.append(f"{rid}: 이웃이 자기 문장이거나 같은 글")
                break
    return out


def held_problems(rows: Sequence[Mapping[str, Any]], bd: Any) -> list[str]:
    """pool.unregistered — 닻 출처 (문서, 단위)가 보존 목록(v0·v0.1)·차단목록 id 층에 없음(exam.origins_unregistered 와 같은 셈)."""
    views = [bd.held, bd.held_final, bd.block_ids] + (
        [bd.gen_ids] if bd.gen_ids is not None else []
    )
    out = []
    for r in rows:
        an, meta = r.get("anchor") or {}, r.get("meta") or {}
        if any(v.unit_held(str(an.get("doc_id")), meta.get("unit_key")) for v in views):
            out.append(
                f"{r.get('id')}: 닻 출처 ({an.get('doc_id')}, {meta.get('unit_key')}) 가 보존·차단 단위"
            )
    return out


def marks_problems(rows: Sequence[Mapping[str, Any]], ctx: XC.ExamCtx) -> list[str]:
    out_view = {
        str(x["id"])
        for x in ctx.ein.docs
        if (x.get("labels") or {}).get("exclude_reason") is not None
    }
    out = []
    for r in rows:
        an = r.get("anchor") or {}
        did = str(an.get("doc_id"))
        if did in out_view:
            out.append(f"{r.get('id')}: 학습 뷰에서 빠진 문서 {did} 의 문장")
        elif any(an.get("start", 0) < p < an.get("end", 0) for p in ctx.ein.cuts.get(did) or []):
            out.append(f"{r.get('id')}: 닻 구간이 학습 뷰가 지운 자리에 걸침")
    return out


def post_pool(d: Path, out: Path, ctx: XC.ExamCtx, pb: EP.PoolBuilt | None) -> list[F.Finding]:
    d = Path(d)
    f: list[F.Finding] = []

    def add(name: str, msgs: list[str], error: str = "postcheck_failed") -> None:
        if msgs:
            more = f" …그 밖 {len(msgs) - 5}건" if len(msgs) > 5 else ""
            f.append(F.Finding(name, error, "; ".join(msgs[:5]) + more))

    rep = TC.Report(POOL_CHECKS)
    for x in TC.layout_problems(d, [], ["records"]):
        rep.add("layout.records_shards", x)
    rows = TC.read_shard_records(d, "records", rep)
    TC.order_checks(rows, "id", rep, "record.id_unique", "record.order_by_id")
    for r in rows:
        if not TC.nfc_ok(r):
            rep.add("text.nfc", f"{r.get('id')}: NFC 가 아닌 문자열")
    for k, v in rep.problems().items():
        add(k, v)
    add("record.required_fields", shape_problems(rows))
    rebuilt = build_of(ctx)
    view = views_of(ctx)
    add("pool.anchor_text", anchor_problems(rows, view))
    m = rebuilt.mat
    scope_of = {c.origin.key: c.scope for c in (m.cands if m else [])}
    add("pool.neighbors_scope", neighbor_problems(rows, view, scope_of, m.scopes if m else {}))
    add("pool.unregistered", held_problems(rows, ctx.bd))
    if rows != rebuilt.records or (pb is not None and rows != pb.records):
        add(
            "trainset.exam_pool_rederive",
            [
                f"입력에서 다시 지은 레코드가 산출과 다릅니다(산출 {len(rows)} · 다시 지음 {len(rebuilt.records)})"
            ],
        )
    add("trainset.marks_recheck", marks_problems(rows, ctx))
    meas = F.read_json(d / M.MEASURES_NAME)
    add("trainset.ledger_closure", F.ledger_closure_problems(meas.get("trainset.ledger")))
    add("trainset.no_absolute_paths", F.no_absolute_paths_problems(d, out))
    return f + F.common_postcheck(d, [*C.MEASURE_NAMES, *POOL_MEASURES])


def postcheck_dir(d: Path, out: Path, body: Mapping[str, Any]) -> list[F.Finding]:
    """개발 명령 postcheck — 기존 산출물 단독 재검사."""
    p = ExamPoolParams.model_validate(body["params"])
    ctx = XC.build_ctx(p, out)  # type: ignore[arg-type]
    return post_pool(d, out, ctx, None)


__all__ = ["E", "run_exam_pool"]
