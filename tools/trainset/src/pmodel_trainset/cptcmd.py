# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·C·CF·CP·NH·QT·T·TC·V)
"""`cpt` 명령 — 원천 하나 → 그 원천의 CPT 규칙 문답 `cpt_qa_jsonl`(docs/tools/trainset.md §19 — 계약 판 2, 구현 회차 7: 법령·행정규칙 꼴 · 회차 8: 판례·구조 적은 원천 꼴).

시작 전 검사(전수): 파라미터(꼴 목록 — 원천 칸 안·비지 않음) · 입력 manifest·표본 · 입력 경계 재검사(build 와 같음) · 조각 산출이 정제 문서의 자손이고
같은 학습 뷰(표시 겹)로 잘렸으며 조각 글이 뷰 글의 그 구간과 같음(`inputs.chunks_of_clean`) · 원천 용도(B6) · 철회 · 권리.
사후 검사: 타입 checks·requires 전부 + 도구 고유(`trainset.cpt_rederive`·`trainset.cpt_flags`·근접·표시 겹·장부·절대경로) — 통과해야 manifest(D2-0048).
"""

from __future__ import annotations

import time
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import _frame as F
from . import boundary as BD
from . import checks as C
from . import cpt as CP
from . import cptforms as CF
from . import nearhash as NH
from . import prepview as VP
from . import qatasks as QT
from . import trainchecks as T
from . import typechecks as TC
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, CptParams

ROLE = "cptqa"
OUT_TYPE = "cpt_qa_jsonl"
#: 레코드 필수 칸(타입 record — record.required_fields)
QA_KEYS = ("form", "question", "answer", "evidence")
META_KEYS = (
    "source", "source_doc_id", "unit_key", "group_id", "split", "rule_version", "exposure_key", "fact_key", "qa",
)  # fmt: skip


@dataclass
class CptLoaded:
    """cpt 입력 전부 — build 의 Loaded 와 같은 칸 이름(경계 재료 함수를 같이 씀)."""

    clean: F.Input
    chunks: F.Input
    marks: F.Input
    registry: F.Input
    registry_final: F.Input
    blocklist: F.Input
    near_index: F.Input
    blocklist_gen: F.Input | None
    statute: F.Input | None
    units: list[dict[str, Any]]
    units_final: list[dict[str, Any]]

    def all(self) -> list[F.Input]:
        xs = [self.clean, self.chunks, self.marks, self.registry, self.registry_final]
        xs += [self.blocklist, self.near_index]
        return xs + [x for x in (self.blocklist_gen, self.statute) if x is not None]


def load(p: CptParams, out: Path) -> tuple[CptLoaded | None, list[F.Finding]]:
    s = p.limit is not None
    want = {
        "clean": "clean_text_jsonl",
        "chunks": "source_chunks",
        "marks": "clean_marks",
        "registry": "id_registry",
        "registry_final": "id_registry",
        "blocklist": "blocklist",
        "near_index": "overlap_index",
        "blocklist_gen": "blocklist",
        "statute": "clean_text_jsonl",
    }
    got: dict[str, F.Input | None] = {}
    f: list[F.Finding] = []
    for role, typ in want.items():
        ref = getattr(p, role)
        if ref is None:
            got[role] = None
            continue
        try:
            got[role] = F.load_input(
                out, role, ref.model_dump(), expect_type=typ, consumer_is_sample=s
            )
        except F.Fail as e:
            f += e.findings
    if f:
        return None, f
    reg, regf = got["registry"], got["registry_final"]
    assert reg is not None and regf is not None
    return (
        CptLoaded(
            clean=got["clean"],  # type: ignore[arg-type]
            chunks=got["chunks"],  # type: ignore[arg-type]
            marks=got["marks"],  # type: ignore[arg-type]
            registry=reg,
            registry_final=regf,
            blocklist=got["blocklist"],  # type: ignore[arg-type]
            near_index=got["near_index"],  # type: ignore[arg-type]
            blocklist_gen=got["blocklist_gen"],
            statute=got["statute"],
            units=list(F.iter_shards(reg.dir / "units")),
            units_final=list(F.iter_shards(regf.dir / "units")),
        ),
        [],
    )


def form_problems(p: CptParams, srcs: set[str]) -> list[F.Finding]:
    """params — 꼴 목록이 비지 않고(param_value_missing) 원천의 꼴 칸 안(param_invalid)이고 이 판에 구현된 원천인가(param_value_not_implemented)."""
    f: list[F.Finding] = []
    if not p.forms:
        f.append(
            F.Finding(
                "params.schema",
                "param_value_missing",
                "forms(이 원천에서 낼 CPT 규칙 문답 꼴 목록 — config trainset.cpt.forms.<원천>)가 비었습니다. 기본값으로 모든 꼴을 내지 않습니다(계약 §19.9)",
            )
        )
    for s in sorted(srcs):
        if s in CF.SOURCE_FORMS:
            bad = [x for x in p.forms or [] if x not in CF.SOURCE_FORMS[s]]
            if bad:
                f.append(
                    F.Finding(
                        "params.schema",
                        "param_invalid",
                        f"꼴 {bad} 는 원천 {s} 의 꼴 칸 밖입니다 — 받는 꼴: {list(CF.SOURCE_FORMS[s])}(계약 §19.4)",
                    )
                )
        elif s in CF.SOURCES_NEXT:
            f.append(
                F.Finding(
                    "params.implemented",
                    "param_value_not_implemented",
                    f"원천 {s} 의 CPT 규칙 문답 꼴은 이 판(구현 회차 7 — 법령·행정규칙)에서 구현되지 않았습니다 — 구현 회차 8",
                )
            )
        else:
            f.append(
                F.Finding(
                    "inputs.sources_allowed",
                    "source_not_allowed",
                    f"원천 {s} 은 CPT 규칙 문답의 원천 표에 없습니다(계약 §19.4 — 구현된 원천 {sorted(CF.SOURCE_FORMS)})",
                )
            )
    return f


def chunk_index(d: Path) -> tuple[dict[str, list[CP.Chunk]], dict[str, list[dict[str, Any]]]]:
    """조각 산출 → 문서 id → 조각(시작 순) · 문서 id → 조각 원 레코드(글 대조용)."""
    by_doc: dict[str, list[CP.Chunk]] = {}
    raw: dict[str, list[dict[str, Any]]] = {}
    for r in F.iter_shards(d / "documents"):
        ch = (r.get("metadata") or {}).get("chunk") or {}
        did = str(ch.get("doc_id"))
        by_doc.setdefault(did, []).append(
            CP.Chunk(int(ch["start"]), int(ch["end"]), str(r["id"]), str(ch["sha256"]))
        )
        raw.setdefault(did, []).append(r)
    for v in by_doc.values():
        v.sort(key=lambda c: c.start)
    return by_doc, raw


def chunk_problems(ld: CptLoaded, docs: Sequence[Mapping[str, Any]]) -> list[str]:
    """inputs.chunks_of_clean — 조각 산출의 부모 정제 문서 = clean · 같은 표시 겹으로 자른 학습 뷰 · 조각마다 글 = 뷰 글[start, end) 이고 sha 같음."""
    out = []
    pc = {x.get("content_id") for x in ld.chunks.manifest.get("parents") or []}
    if ld.clean.content_id not in pc:
        out.append(
            f"조각 산출 {ld.chunks.ref} 의 부모에 정제 문서 {ld.clean.ref}({ld.clean.content_id}) 가 없습니다 — 다른 정제 판의 조각"
        )
        return out
    try:
        head = F.read_json(ld.chunks.dir / "chunks.json")
    except (OSError, ValueError) as e:
        return [f"조각 산출의 chunks.json 을 읽지 못함: {e}"]
    mc = ((head.get("view") or {}) if isinstance(head, Mapping) else {}).get("marks_content_id")
    if mc != ld.marks.content_id:
        out.append(
            f"조각 산출의 학습 뷰 표시 겹 {mc} ≠ 이 실행의 marks {ld.marks.content_id} — 조각 좌표가 다른 뷰 글 기준"
        )
        return out
    view = {str(d["id"]): str(d.get("text") or "") for d in docs}
    _idx, raw = chunk_index(ld.chunks.dir)
    for did, rows in sorted(raw.items()):
        t = view.get(did)
        if t is None:
            out.append(f"조각의 문서 {did} 가 정제 문서에 없습니다")
            continue
        for r in rows:
            ch = r["metadata"]["chunk"]
            s, e = int(ch["start"]), int(ch["end"])
            body = str(r.get("text") or "")
            if t[s:e] != body:
                out.append(f"조각 {r['id']}: 글이 학습 뷰 글 [{s}, {e}) 와 다릅니다")
            elif NH.sha(unicodedata.normalize("NFC", body)) != ch.get("sha256"):
                out.append(f"조각 {r['id']}: sha256 이 조각 글과 다릅니다")
        if len(out) > 50:
            break
    return out


def precheck(p: CptParams, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    nd = [k for k in ("short_min_words", "answer_token_vocab") if getattr(p.near_dup, k) is None]
    if nd:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"near_dup 의 {nd} 가 비었습니다 — 근접 대조(B4)의 짧은 글 규칙 값(config holdout.near_dup)이 있어야 합니다",
            )
        )
    ld, more = load(p, out)
    f += more
    if ld is None:
        return f + form_problems(p, set())
    srcs = C.doc_sources(ld.clean.dir)
    f += form_problems(p, srcs)
    if len(srcs) > 1:
        f.append(
            F.Finding(
                "inputs.sources_allowed",
                "input_invalid",
                f"정제 문서 {ld.clean.ref} 에 원천이 여럿 {sorted(srcs)} — cpt 는 원천마다 run 하나(권리 최솟값 전파)",
            )
        )
    if ld.statute is not None and srcs and srcs != {"precedent"}:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"statute(법령 정제 문서)는 판례 원천의 참조조문 참거짓 꼴만 읽습니다 — 원천 {sorted(srcs)} 에는 주지 않습니다(계약 §19.1)",
            )
        )
    for inp in (
        ld.clean,
        ld.registry,
        ld.registry_final,
        ld.blocklist,
        ld.blocklist_gen,
        ld.statute,
    ):
        if inp is None:
            continue
        f += TC.findings(
            inp.manifest["type"],
            inp.dir,
            out=out,
            error="input_invalid",
            item="inputs.boundary_recheck",
        )
    pc = {
        x["content_id"]
        for x in ld.clean.manifest.get("parents") or []
        if x.get("role") == "registry"
    }
    if ld.registry.content_id not in pc:
        f.append(
            F.Finding(
                "inputs.registry_same",
                "input_invalid",
                f"정제 문서 {ld.clean.ref} 를 만들 때의 보존 ID 판 {sorted(pc)} ≠ 이 실행의 registry {ld.registry.content_id}",
            )
        )
    f += C.shared_boundary_prechecks(ld)
    try:
        marks = VP.Marks.read(ld.marks.dir)
        docs = C.view_docs(ld, marks)  # type: ignore[arg-type]
        f += [
            F.Finding("inputs.chunks_of_clean", "input_invalid", x)
            for x in chunk_problems(ld, docs)
        ]
    except (ValueError, OSError, KeyError, TypeError) as e:
        f.append(F.Finding("inputs.marks_cover", "input_invalid", str(e)))
    for why in F.revoked_problems(out, [x.content_id for x in ld.all()]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for inp in (ld.clean, ld.statute):
        if inp is None:
            continue
        why2 = F.rights_action_problem(inp, "train")
        if why2:
            f.append(F.Finding("rights.train_allowed", "rights_action_denied", why2))
    return f


# ───────────────────────────── 실행 재료 ─────────────────────────────


@dataclass
class CptCtx:
    p: CptParams
    ld: CptLoaded
    cin: CP.CptIn
    bd: BD.Boundary
    input_is_sample: bool
    built: CP.CptBuilt | None = None
    rebuilt: CP.CptBuilt | None = None


def drop_spans(
    rec: Mapping[str, Any],
    side: Mapping[str, Mapping[str, Any]],
    mark: Mapping[str, Any] | None,
    roles: set[str],
    modern: bool,
) -> list[tuple[int, int]]:
    """학습 뷰(prepview train=True)가 이 문서에서 지우는 구간 — prepview.documents 와 같은 모음(속성 DROP_ATTRS · 쪽 역할 · 평가 지문 표시).
    같은지는 호출자가 `cut_spans(원문, 구간) == 뷰 글` 로 바이트 대조한다(다르면 원문·뷰 글 차이로 셈)."""
    n = len(str(rec.get("text") or ""))
    attrs: dict[str, list[Any]] = {k: list(v) for k, v in (rec.get("attributes") or {}).items()}
    for one in side.values():
        for k, v in (one.get(str(rec["id"])) or {}).items():
            attrs.setdefault(k, []).extend(v)
    out: list[tuple[int, int]] = []
    for name, values in attrs.items():
        if not name.startswith(VP.PREFIX):
            continue
        short = name.removeprefix(VP.PREFIX)
        if short in VP.DROP_ATTRS and not (modern and short in {"form_table", "table_excluded"}):
            out += [VP.interval(v[0], v[1], n) for v in values if v[0] != v[1]]
    for page in rec.get("page_spans") or []:
        if page.get("page_role") in roles and page["start"] != page["end"]:
            out.append(VP.interval(page["start"], page["end"], n))
    ev = (mark or {}).get("eval")
    if ev and ev.get("kind") == "passage":
        out += [VP.interval(x["start"], x["end"], n) for x in ev["spans"]]
    return out


def seams(spans: Sequence[tuple[int, int]]) -> list[int]:
    """지운 구간(원문 좌표) → 뷰 글의 이음매 자리(prepview cut_spans 와 같은 합침 — 시작이 앞 구간 끝 이하면 합침)."""
    merged: list[list[int]] = []
    for s, e in sorted(spans):
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    out, removed = [], 0
    for s, e in merged:
        out.append(s - removed)
        removed += e - s
    return sorted(set(out))


def cuts_of(ld: CptLoaded, docs: Sequence[Mapping[str, Any]]) -> tuple[dict[str, list[int]], int]:
    """학습 뷰가 구간을 잘라 낸 문서(prep 사건 attribute:·page_role:·eval_passage)의 이음매 자리(뷰 좌표) — B5 「근거가 지운 구간에 걸침」.
    지운 구간을 다시 모아 `cut_spans(원문, 구간) == 뷰 글` 이면 그 구간의 이음매, 아니면(모음 규칙이 prepview 와 갈림) 원문·뷰 글 차이(difflib — 느림)로 셈.
    돌려줌 = (문서 → 이음매, 차이로 센 문서 수)."""
    need = {
        str(d["id"])
        for d in docs
        if (d.get("labels") or {}).get("exclude_reason") is None
        and any(
            k.startswith(("attribute:", "page_role:", "eval_passage"))
            for k in (d.get("_prep_events") or {})
        )
    }
    if not need:
        return {}, 0
    view = {str(d["id"]): str(d.get("text") or "") for d in docs if str(d["id"]) in need}
    params = (
        M.read_resolved_config(ld.clean.dir / M.RESOLVED_CONFIG_NAME)["body"].get("params") or {}
    )
    roles = set(params.get("page_roles_mark") or [])
    modern = (params.get("table_rules") or {}).get("cpt_by_outcome") is not None
    marks = VP.Marks.read(ld.marks.dir)
    adir = ld.clean.dir / "attributes"
    names = sorted(x.name for x in adir.iterdir() if x.is_dir()) if adir.exists() else []
    out: dict[str, list[int]] = {}
    fallback = 0
    for shard in sorted((ld.clean.dir / "documents").glob("shard_*.jsonl.zst")):
        recs = [r for r in VP.rows(shard) if str(r["id"]) in need]
        if not recs:
            continue
        side = {
            n: {str(r["id"]): r.get("attributes") or {} for r in VP.rows(adir / n / shard.name)}
            for n in names
        }
        for r in recs:
            did, orig = str(r["id"]), str(r.get("text") or "")
            sp = drop_spans(r, side, marks.get(ld.clean.content_id, "doc", did), roles, modern)
            if VP.cut_spans(orig, sp) == view[did]:
                out[did] = seams(sp)
            else:
                fallback += 1
                out[did] = CP.cut_points(orig, view[did])
    return out, fallback


def build_ctx(p: CptParams, out: Path) -> CptCtx:
    ld, f = load(p, out)
    if ld is None:
        raise F.Fail(f[0].error, f[0].message, f[0].item, findings=f)
    marks = VP.Marks.read(ld.marks.dir)
    docs = C.view_docs(ld, marks)  # type: ignore[arg-type]
    chunks, _raw = chunk_index(ld.chunks.dir)
    law_docs = [d for d in docs if (d.get("metadata") or {}).get("doc_kind") == "law_main"]
    cuts, fallback = cuts_of(ld, docs)
    sdocs = C.statute_docs(ld, marks) if ld.statute is not None else []  # type: ignore[arg-type]
    cin = CP.CptIn(
        docs=docs,
        orig_excluded=TC.doc_exclusion(ld.clean.dir),
        chunks=chunks,
        cuts=cuts,
        cut_fallback_docs=fallback,
        statute=QT.StatuteIndex.of_docs(sdocs) if sdocs else None,
    )
    return CptCtx(
        p=p,
        ld=ld,
        cin=cin,
        bd=C.boundary(ld, p, None, law_docs),  # type: ignore[arg-type]
        input_is_sample=M.is_sample_artifact(ld.clean.manifest, ld.clean.dir),
    )


def build_of(ctx: CptCtx) -> CP.CptBuilt:
    return CP.build(
        ctx.cin,
        ctx.bd,
        list(ctx.p.forms or []),
        seed=ctx.p.seed,
        limit=ctx.p.limit,
        input_is_sample=ctx.input_is_sample,
    )


def _name(bundle: Mapping[str, Any], src: str) -> str:
    return str((bundle.get("outputs") or {}).get(ROLE) or f"{src.replace('_', '-')}-trainset-cptqa")


def run_cpt(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    """cpt — 원천 하나 → CPT 규칙 문답 산출 하나(계약 §19.1). 계약 판 2 를 적음(판 1 명령과 달리 frozen 으로 감싸지 않음)."""
    p = CptParams.model_validate(raw)
    params = p.model_dump(mode="json")
    ctx = build_ctx(p, out)
    # 외삽의 고정 몫 = 입력 적재(표본이어도 정제 문서·조각 전부를 읽음 — 비율을 곱하지 않음, D2-0231)
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    ld = ctx.ld
    parents = [
        {"role": "clean", "content_id": ld.clean.content_id},
        *([{"role": "statute", "content_id": ld.statute.content_id}] if ld.statute else []),
        {"role": "chunks", "content_id": ld.chunks.content_id},
        {"role": "marks", "content_id": ld.marks.content_id},
        {"role": "registry", "content_id": ld.registry.content_id},
        {"role": "blocklist", "content_id": ld.blocklist.content_id},
    ]
    srcs = sorted(C.doc_sources(ld.clean.dir))
    src = srcs[0] if srcs else "empty"
    body = F.resolved_body(role=ROLE, command="cpt", params=params, cache_ignore=CACHE_IGNORE)
    key = F.derivation_key(body, parents)
    name = _name(bundle, src)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    ctx.built = build_of(ctx)
    o = ctx.built
    m: dict[str, Any] = dict.fromkeys(C.MEASURE_NAMES)
    m.update(CP.measures(o, list(p.forms or [])))
    m.update(
        F.sample_measures(
            prefix="trainset",
            sample=o.sample,
            inputs=[ld.clean],
            by="단위",
            memory_rule="holds_units",
            t0=t0,
            fixed_seconds=round(t_read - t0, 3),
            fixed_rss_mb=rss_read,
            by_from_upstream=True,
        )
    )
    rights = F.rights_min([x.manifest for x in (ld.clean, ld.statute) if x is not None])

    def write(d: Path) -> None:
        F.write_sharded(d / "records", o.records)

    oc = F.Outcome(
        ROLE,
        OUT_TYPE,
        name,
        body,
        parents,
        rights,
        write,
        lambda d: post_cpt(d, out, ctx),
        key=key,
        extra_logs={"prep_view.json": VP.diagnostics(ctx.cin.docs)},
    )
    final = F.commit(
        out,
        oc,
        measures=m,
        meaning=MEASURES_MEANING,
        argv=argv,
        bundle=bundle,
        command="cpt",
        ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


# ───────────────────────────── 사후 검사 ─────────────────────────────


def fields_problems(rows: Sequence[Mapping[str, Any]]) -> dict[str, list[str]]:
    """record.required_fields · cptqa.fields(타입 checks) — 칸이 다 있음 · flags 세 칸 불리언·model_generated 거짓 · options·key 짝 ·
    evidence·target 구간이 비지 않고 target ⊆ evidence · attach.at = evidence.end."""
    req: list[str] = []
    fld: list[str] = []
    for r in rows:
        rid = r.get("id")
        qa, meta, fl, at = r.get("qa"), r.get("meta"), r.get("flags"), r.get("attach")
        if not (
            isinstance(rid, str)
            and isinstance(qa, Mapping)
            and all(k in qa for k in QA_KEYS)
            and isinstance(meta, Mapping)
            and all(k in meta for k in META_KEYS)
            and isinstance(fl, Mapping)
            and isinstance(at, Mapping)
            and all(k in at for k in ("doc_id", "chunk_id", "chunk_sha256", "at"))
            and isinstance(meta.get("qa"), Mapping)
            and all(k in meta["qa"] for k in ("question", "answer"))
        ):
            req.append(
                f"{rid!r}: id·qa{{form, question, answer, evidence}}·flags·attach·meta 칸이 다 있지 않음"
            )
            continue
        if not all(
            isinstance(fl.get(k), bool)
            for k in ("judged_task_like", "structural_2hop", "model_generated")
        ):
            fld.append(f"{rid}: flags 세 칸이 불리언이 아님")
        elif fl["model_generated"] is not False:
            fld.append(f"{rid}: model_generated 가 거짓이 아님")
        if ("options" in qa) != ("key" in qa):
            fld.append(f"{rid}: options·key 가 짝이 아님")
        elif "options" in qa and (not isinstance(qa["options"], list) or len(qa["options"]) < 2):
            fld.append(f"{rid}: options 가 보기 2 개 이상 목록이 아님")
        ev = qa.get("evidence") or {}
        s, e = ev.get("start"), ev.get("end")
        if not (
            type(s) is int
            and type(e) is int
            and 0 <= s < e
            and isinstance(ev.get("text"), str)
            and len(ev["text"]) == e - s
        ):
            fld.append(f"{rid}: evidence 구간이 비었거나 글 길이와 맞지 않음")
            continue
        tg = qa.get("target")
        if tg is not None and not (
            type(tg.get("start")) is int
            and type(tg.get("end")) is int
            and s <= tg["start"] < tg["end"] <= e
        ):
            fld.append(f"{rid}: target 이 evidence 안의 비지 않은 구간이 아님")
        if at.get("at") != e:
            fld.append(f"{rid}: attach.at {at.get('at')} ≠ evidence.end {e}")
        if not (
            isinstance(qa.get("question"), str)
            and qa["question"]
            and isinstance(qa.get("answer"), str)
            and qa["answer"]
        ):
            req.append(f"{rid}: question·answer 가 비지 않은 글이 아님")
        if meta["qa"].get("question") != qa.get("question") or meta["qa"].get("answer") != qa.get(
            "answer"
        ):
            fld.append(f"{rid}: meta.qa 가 qa 의 질문·정답과 다름")
    return {"record.required_fields": req, "cptqa.fields": fld}


def flags_problems(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """trainset.cpt_flags — 꼴 id ∈ CPT_FORMS_V1 이고 flags 가 꼴 표와 같음(TS-22)."""
    out = []
    for r in rows:
        form = (r.get("qa") or {}).get("form")
        want = CF.CPT_FORMS_V1.get(str(form))
        fl = r.get("flags") or {}
        if want is None:
            out.append(f"{r.get('id')}: 꼴 {form!r} 가 꼴 표(CPT_FORMS_V1)에 없음")
        elif (fl.get("judged_task_like"), fl.get("structural_2hop")) != want:
            out.append(f"{r.get('id')}: flags {fl} ≠ 꼴 표 {form} {want}")
    return out


def attach_problems(rows: Sequence[Mapping[str, Any]], chunks_dir: Path) -> list[str]:
    """cptqa.attach_lineage — attach.chunk_id 가 parent source_chunks 의 레코드 · chunk_sha256 같음 · 그 조각이 근거 끝자리(at − 1 글자)를 담음(start < at ≤ end) ·
    조각의 문서 = attach.doc_id = source_doc_id. 조각 산출을 이 검사가 따로 읽음(실행 재료를 쓰지 않음)."""
    idx = {}
    for r in F.iter_shards(Path(chunks_dir) / "documents"):
        ch = (r.get("metadata") or {}).get("chunk") or {}
        idx[str(r["id"])] = (
            str(ch.get("doc_id")),
            int(ch.get("start", -1)),
            int(ch.get("end", -1)),
            ch.get("sha256"),
        )
    out = []
    for r in rows:
        at = r.get("attach") or {}
        got = idx.get(str(at.get("chunk_id")))
        if got is None:
            out.append(f"{r.get('id')}: 조각 {at.get('chunk_id')} 가 parent 조각 산출에 없음")
            continue
        did, s, e, sh = got
        if sh != at.get("chunk_sha256"):
            out.append(f"{r.get('id')}: chunk_sha256 이 조각과 다름")
        if not (did == at.get("doc_id") == (r.get("meta") or {}).get("source_doc_id")):
            out.append(
                f"{r.get('id')}: 조각 문서 {did} · attach.doc_id · source_doc_id 가 같지 않음"
            )
        a = at.get("at")
        if not (type(a) is int and s < a <= e):
            out.append(f"{r.get('id')}: 조각 [{s}, {e}) 가 근거 끝자리 at={a} 를 담지 않음")
    return out


def evidence_problems(
    rows: Sequence[Mapping[str, Any]], docs: Sequence[Mapping[str, Any]]
) -> list[str]:
    """cptqa.evidence_in_parent — evidence.text = parent 정제 문서 학습 뷰 글[start, end)(구간 대조만)."""
    view = {str(d["id"]): str(d.get("text") or "") for d in docs}
    out = []
    for r in rows:
        ev = (r.get("qa") or {}).get("evidence") or {}
        t = view.get(str((r.get("meta") or {}).get("source_doc_id")))
        if t is None or t[ev.get("start", 0) : ev.get("end", 0)] != ev.get("text"):
            out.append(f"{r.get('id')}: 근거 글이 parent 학습 뷰 글의 그 구간과 다름")
    return out


def post_cpt(d: Path, out: Path, ctx: CptCtx) -> list[F.Finding]:
    """cpt 산출 사후 검사 — 타입 checks·requires 전부 + 도구 고유(§19.6 끝 목록)."""
    d = Path(d)
    f: list[F.Finding] = []

    def add(name: str, msgs: list[str]) -> None:
        if msgs:
            more = f" …그 밖 {len(msgs) - 5}건" if len(msgs) > 5 else ""
            f.append(F.Finding(name, "postcheck_failed", "; ".join(msgs[:5]) + more))

    rep = TC.Report(
        [
            "layout.records_shards",
            "jsonl.parse_utf8",
            "record.id_unique",
            "record.order_by_id",
            "text.nfc",
        ]
    )
    for x in TC.layout_problems(d, [], ["records"]):
        rep.add("layout.records_shards", x)
    rows = TC.read_shard_records(d, "records", rep)
    for r in rows:
        if not TC.nfc_ok(r):
            rep.add("text.nfc", f"{r.get('id')}: NFC 가 아닌 문자열")
    TC.order_checks(rows, "id", rep, "record.id_unique", "record.order_by_id")
    for k, v in rep.problems().items():
        add(k, v)
    for k, v in fields_problems(rows).items():
        add(k, v)
    ld = ctx.ld
    add("split.no_registered_units", TC.split_problems(rows, ld.units))
    add("split.no_registered_docs", T.no_registered_docs(rows, ld.units))
    bids, bkeys = C._block(ld.blocklist)  # noqa: SLF001 — 같은 도구의 차단목록 읽기
    hits = []
    for r in rows:
        meta = r.get("meta") or {}
        if any(k in bkeys for k in CP.record_block_keys(r)):
            hits.append(f"{r.get('id')}: meta.qa 의 norm-1 열쇠가 차단목록 파생 층에 있음")
        elif bids.unit_held(str(meta.get("source_doc_id")), meta.get("unit_key")):
            hits.append(f"{r.get('id')}: (source_doc_id, unit_key) 가 차단목록 id 층에 있음")
    if ld.blocklist_gen is not None:
        gids, gkeys = C._block(ld.blocklist_gen)  # noqa: SLF001
        for r in rows:
            meta = r.get("meta") or {}
            if any(k in gkeys for k in CP.record_block_keys(r)) or gids.unit_held(
                str(meta.get("source_doc_id")), meta.get("unit_key")
            ):
                hits.append(f"{r.get('id')}: 생성 갈래 차단목록에 걸림")
    add("split.no_blocklist_hit", hits)
    excl = TC.doc_exclusion(ld.clean.dir)
    add("record.lineage", TC.lineage_problems(rows, excl))
    add("cptqa.attach_lineage", attach_problems(rows, ld.chunks.dir))
    add("cptqa.evidence_in_parent", evidence_problems(rows, ctx.cin.docs))
    # 도구 고유 — 다시 짓기(입력에서 처음부터)·꼴 표지·근접 전수·표시 겹·장부·절대경로
    if ctx.rebuilt is None:
        ctx.rebuilt = build_of(ctx)
    want = ctx.built.records if ctx.built is not None else None
    if rows != ctx.rebuilt.records or (want is not None and rows != want):
        add(
            "trainset.cpt_rederive",
            [
                f"입력에서 다시 지은 레코드가 산출과 다릅니다(산출 {len(rows)} · 다시 지음 {len(ctx.rebuilt.records)})"
            ],
        )
    add("trainset.cpt_flags", flags_problems(rows))
    near = []
    for r in rows:
        qa = r.get("qa") or {}
        opts = CP.near_options(r)
        res = NH.near_check(
            str(qa.get("question") or ""),
            opts,
            ctx.bd.near,
            short_min_words=ctx.bd.short_min_words,
            answer_token_vocab=ctx.bd.answer_token_vocab,
        )
        relaxed = ctx.bd.near_relaxed(
            str(qa.get("form")),
            str(qa.get("question") or ""),
            opts,
            str((r.get("meta") or {}).get("source_doc_id")),
        )
        if res.near and relaxed is None:
            near.append(f"{r.get('id')}: 봉인 문항 근접({res.how})")
    add("trainset.near_recheck", near)
    out_view = {
        str(x["id"])
        for x in ctx.cin.docs
        if (x.get("labels") or {}).get("exclude_reason") is not None
    }
    marked = []
    for r in rows:
        did = str((r.get("meta") or {}).get("source_doc_id"))
        ev = (r.get("qa") or {}).get("evidence") or {}
        if did in out_view:
            marked.append(f"{r.get('id')}: 학습 뷰에서 빠진 문서 {did} 의 문답")
        elif any(ev.get("start", 0) < p < ev.get("end", 0) for p in ctx.cin.cuts.get(did) or []):
            marked.append(f"{r.get('id')}: 근거 구간이 학습 뷰가 지운 자리에 걸침")
    add("trainset.marks_recheck", marked)
    meas = F.read_json(d / M.MEASURES_NAME)
    add("trainset.ledger_closure", F.ledger_closure_problems(meas.get("trainset.ledger")))
    add("trainset.no_absolute_paths", F.no_absolute_paths_problems(d, out))
    return f + F.common_postcheck(d, C.MEASURE_NAMES)
