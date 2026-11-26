# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(C·E·EF·EP·EPC·F·G·M·NH·T·TC·VP·X·XC) · 한글 문장부호
"""`exam_gen` 명령과 `sheet --frame exam_gen_item` — 원천 하나 + 참 후보 풀 + 채택된 거짓 문장 → 기출꼴 문항 `exam_gen_sft_jsonl` ·
갈래(= 원천) 검수 시트(docs/tools/trainset.md §22.22.2 — 계약 판 4).

시작 전 검사(전수): exam 의 것(원천 넷 · 판례 run 의 statute · 출제 법령 목록 sha · 경계 재검사 · 철회 · 권리 · 경찰 몫 이름) +
`inputs.pool_same`(풀의 부모 정제 문서·법령 = 이 run 의 입력) · `inputs.gen_false_source`(거짓 산출 원천 = 이 run 원천 · 그 부모 풀 = 이 run 의 pool) ·
`inputs.review_matches`(틀 exam_gen_item · 규칙 판 · examgen 묶음 판).
사후 검사: 타입 checks(exam.* · exam.gen_lineage · 상속 sftrec.* · training_jsonl) + requires(response.answer_line_gold · split.* · record.lineage · gen.* ·
sftrec.evidence_rechecked) + 도구 고유(`trainset.exam_gen_rederive` · 근접 · 표시 겹 · 장부 · 절대경로) — 통과해야 manifest(D2-0048).
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from . import _frame as F
from . import checks as C
from . import exam as E
from . import examcmd as XC
from . import examfalse as EF
from . import examgate as G
from . import exampool as EP
from . import exampoolcmd as EPC
from . import examrules as X
from . import nearhash as NH
from . import prepview as VP
from . import trainchecks as T
from . import typechecks as TC
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, ExamGenParams, ExamGenSheetParams

ROLE = "exam_gen"
OUT_TYPE = "exam_gen_sft_jsonl"
FRAME = "exam_gen_item"
#: 생성 몫 검수 결함 항목 — 규칙판 (가)~(라) + examgen.md §10 ② (마)(바)(사)
DEFECTS = ("가", "나", "다", "라", "마", "바", "사")
KEY_KEYS = (*G.KEY_KEYS, "gens", "packs")
GEN_MEASURES = (
    "trainset.exam_gen.counts",
    "trainset.exam_gen.ledger",
    "trainset.exam_gen.choice_key_positions",
    "trainset.exam_gen.cue",
    "trainset.exam_gen.option_chars",
    "trainset.exam_gen.subjects",
    "trainset.exam_gen.reuse",
    "trainset.exam_gen.review",
    "trainset.exam_gen.false_use",
    "trainset.rule_version",
)
GEN_META = (
    "source", "source_doc_id", "unit_key", "group_id", "split", "rule_version", "qa", "task", "context", "exposure_key", "gen", "exam",
)  # fmt: skip
GEN_KEYS = (
    "unit_id", "unit_key", "chunk_sha256", "use", "pack", "generator", "judge", "form", "stratum", "asker", "core", "evidence", "attempts", "flags",
)  # fmt: skip


# ───────────────────────────── 입력 ─────────────────────────────


def false_rows(ld: XC.ExamLoaded) -> list[dict[str, Any]]:
    assert ld.gen_false is not None
    return list(F.iter_shards(ld.gen_false.dir / "records"))


def pool_rows(ld: XC.ExamLoaded) -> list[dict[str, Any]]:
    assert ld.pool is not None
    return list(F.iter_shards(ld.pool.dir / "records"))


def packs_of(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """거짓 산출의 묶음 판 집합 — 「<id>@<version>」."""
    return sorted(
        {
            f"{(r.get('gen') or {}).get('pack', {}).get('id')}@{(r.get('gen') or {}).get('pack', {}).get('version')}"
            for r in rows
        }
    )


def input_problems(ld: XC.ExamLoaded, src: str | None) -> list[F.Finding]:
    """inputs.pool_same · inputs.gen_false_source."""
    f: list[F.Finding] = []
    assert ld.pool is not None and ld.gen_false is not None
    pp = {(x.get("role"), x.get("content_id")) for x in ld.pool.manifest.get("parents") or []}
    want = {("clean", ld.clean.content_id)} | (
        {("statute", ld.statute.content_id)} if ld.statute else set()
    )
    if not want <= pp or (ld.statute is None and any(r == "statute" for r, _c in pp)):
        f.append(
            F.Finding(
                "inputs.pool_same",
                "input_invalid",
                f"참 후보 풀 {ld.pool.ref} 의 부모(정제 문서·법령)가 이 실행의 입력과 다릅니다 — 같은 입력으로 지은 풀(trainset exam_pool)을 줍니다(계약 §22.22.2)",
            )
        )
    for r in F.iter_shards(ld.pool.dir / "records"):
        if (r.get("meta") or {}).get("source") != src:
            f.append(
                F.Finding(
                    "inputs.pool_same",
                    "input_invalid",
                    f"풀 {ld.pool.ref} 의 원천 {(r.get('meta') or {}).get('source')!r} ≠ 이 실행 원천 {src!r}",
                )
            )
        break
    gp = {
        x.get("content_id")
        for x in ld.gen_false.manifest.get("parents") or []
        if x.get("role") == "pool"
    }
    if ld.pool.content_id not in gp:
        f.append(
            F.Finding(
                "inputs.gen_false_source",
                "input_invalid",
                f"거짓 문장 산출 {ld.gen_false.ref} 의 부모 풀 {sorted(map(str, gp))} ≠ 이 실행의 pool {ld.pool.content_id} — 같은 풀로 생성한 거짓 문장을 줍니다",
            )
        )
    frows = list(F.iter_shards(ld.gen_false.dir / "records"))
    has_vet = [EF.vet_passed(r) is not None for r in frows]
    if (src in EF.VET_REQUIRED and not all(has_vet)) or (any(has_vet) and not all(has_vet)):
        f.append(
            F.Finding(
                "inputs.gen_false_vetted",
                "input_invalid",
                f"거짓 문장 산출 {ld.gen_false.ref} 의 레코드 {len(has_vet) - sum(has_vet)}/{len(has_vet)} 개에 참 보기 판정(judges.vet)이 없습니다 — "
                + (
                    f"{src} 는 참 보기 판정을 켠 examgen 산출(true_vet = true)만 받습니다(D2-0703 ①). examgen 을 true_vet 으로 다시 돌린 뒤 이 단계를 다시"
                    if src in EF.VET_REQUIRED
                    else "한 산출 안에서 판정 유무가 섞였습니다 — examgen 한 run 의 산출을 그대로 줍니다"
                ),
            )
        )
    bad = sorted({str((r.get("meta") or {}).get("source")) for r in frows} - {str(src)})
    if bad:
        f.append(
            F.Finding(
                "inputs.gen_false_source",
                "input_invalid",
                f"거짓 문장 산출의 원천 {bad} ≠ 이 실행 원천 {src!r}",
            )
        )
    return f


def gate_of(
    p: ExamGenParams, ld: XC.ExamLoaded, src: str | None
) -> tuple[E.Review, list[F.Finding], dict[str, Any]]:
    fam = EP.POOL_SOURCES.get(src or "", "")
    want_packs = packs_of(false_rows(ld))

    def key_check(keys: Sequence[Mapping[str, Any]]) -> str | None:
        got = sorted({x for k in keys for x in (k.get("packs") or [])})
        if not set(got) <= set(want_packs):
            return f"판정한 시트의 examgen 묶음 판 {got} ⊄ 이 실행 거짓 산출의 묶음 판 {want_packs} — 다른 묶음 판의 시범으로 지은 시트입니다. 지금 거짓 산출로 시트를 다시 뽑아 판정을 다시 받습니다"
        return None

    return G.gate(
        p.review_filled_path, p.review_filled_sha256, ld.exam_gen_review, src, EF.KINDS, p.review_sample_n, p.review_max_upper,
        frame=FRAME, rules=EF.rules_of(fam), defects=DEFECTS, key_check=key_check,
        config_keys="trainset.exam_gen_gate.filled_path·filled_sha256", sheet_role="exam_gen_review",
    )  # fmt: skip


def precheck(p: ExamGenParams | ExamGenSheetParams, out: Path) -> list[F.Finding]:
    f = XC.precheck(p, out)  # type: ignore[arg-type]
    if isinstance(p, ExamGenParams) and X.SHARE_TAG not in p.share_tags_known:
        f.append(
            F.Finding(
                "params.share_tags_known",
                "share_tag_unknown",
                f"exam_gen 이 쓰는 경찰 몫 이름 {X.SHARE_TAG!r} 이 share_tags_known 에 없습니다 — 그 목록에 더하는 것은 사람 값입니다(계약 §22.3)",
            )
        )
    if f:
        return f
    ld, more = XC.load(p, out)  # type: ignore[arg-type]
    if ld is None:
        return more
    srcs = C.doc_sources(ld.clean.dir)
    src = next(iter(srcs)) if len(srcs) == 1 else None
    f += input_problems(ld, src)
    if isinstance(p, ExamGenParams):
        f += gate_of(p, ld, src)[1]
    for inp in (ld.pool, ld.gen_false):
        if inp is None:
            continue
        w = F.rights_action_problem(inp, "train")
        if w:
            f.append(F.Finding("rights.train_allowed", "rights_action_denied", w))
    return f


# ───────────────────────────── 실행 ─────────────────────────────


def ctx_of(
    p: ExamGenParams | ExamGenSheetParams, out: Path
) -> tuple[XC.ExamCtx, list[dict[str, Any]], list[dict[str, Any]]]:
    ctx = XC.build_ctx(p, out)  # type: ignore[arg-type]
    if isinstance(p, ExamGenParams):
        review, bad, keys = gate_of(p, ctx.ld, ctx.source)
        if bad:
            raise F.Fail(bad[0].error, bad[0].message, bad[0].item, findings=bad)
        ctx.review, ctx.review_keys = review, keys
    return ctx, pool_rows(ctx.ld), false_rows(ctx.ld)


def build_of(
    ctx: XC.ExamCtx, prow: list[dict[str, Any]], frow: list[dict[str, Any]]
) -> EF.GenBuilt:
    gb = EF.build(
        ctx.ein, ctx.bd, ctx.review, seed=ctx.p.seed, limit=ctx.p.limit, max_items=getattr(ctx.p, "max_items", None),
        subjects=XC.subjects_of(ctx), in_force_on=ctx.p.in_force_on, pool_rows=prow, false_rows=frow,
    )  # fmt: skip
    if gb.pool_missing:
        raise F.Fail(
            "input_invalid",
            f"참 후보 풀의 문장 {len(gb.pool_missing)} 개가 이 실행 입력으로 다시 지은 후보에 없습니다(예: {gb.pool_missing[:3]}) — 풀을 지금 입력·규칙 판으로 다시 짓습니다",
            "inputs.pool_same",
        )
    if ctx.review_keys:
        now = {it.id: it for it in gb.o.pre_gate}
        stale = []
        for k in ctx.review_keys.values():
            it = now.get(str(k.get("item_id")))
            mine = (
                None
                if it is None
                else [
                    X.LETTERS[it.key],
                    EF.render_assistant(it, gb.doc_text),
                    [op.edit.as_json() if op.edit is not None else None for op in it.options],
                ]
            )
            if mine != [k.get("key"), k.get("response"), k.get("edits")]:
                stale.append(str(k.get("row_id")))
        if stale:
            raise F.Fail(
                "review_mismatch",
                f"검수 시트의 행 {len(stale)} 개가 지금 입력·규칙으로 다시 지은 문항과 다릅니다 — {stale[:3]}. 지금 입력으로 시트(sheet --frame exam_gen_item)를 다시 뽑아 판정을 다시 받습니다",
                G.ITEM,
            )
    return gb


def parents_of(ld: XC.ExamLoaded) -> list[dict[str, str]]:
    assert ld.pool is not None and ld.gen_false is not None
    return [
        *XC.parents_of(ld),
        {"role": "pool", "content_id": ld.pool.content_id},
        {"role": "gen_false", "content_id": ld.gen_false.content_id},
    ]


def run_exam_gen(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    """exam_gen — 원천 하나 → 생성 몫 기출꼴 문항 산출 하나(계약 §22.22.2)."""
    p = ExamGenParams.model_validate(raw)
    params = p.model_dump(mode="json")
    ctx, prow, frow = ctx_of(p, out)
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    ld = ctx.ld
    parents = parents_of(ld)
    src = ctx.source or "empty"
    body = F.resolved_body(role=ROLE, command="exam_gen", params=params, cache_ignore=CACHE_IGNORE)
    key = F.derivation_key(body, parents)
    name = str(
        (bundle.get("outputs") or {}).get(ROLE) or f"{src.replace('_', '-')}-trainset-exam-gen"
    )
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    gb = build_of(ctx, prow, frow)
    names = [*C.MEASURE_NAMES, *GEN_MEASURES]
    m: dict[str, Any] = dict.fromkeys(names)
    m.update(EF.measures(gb, ctx.review))
    sample = (
        {"limit": p.limit, "units_in": gb.received, "units_taken": min(gb.received, p.limit)}
        if p.limit
        else None
    )
    m.update(
        F.sample_measures(prefix="trainset", sample=sample, inputs=[ld.clean], by="단위", memory_rule="holds_units",
                          t0=t0, fixed_seconds=round(t_read - t0, 3), fixed_rss_mb=rss_read, by_from_upstream=True)
    )  # fmt: skip
    rights = F.rights_min(
        [x.manifest for x in (ld.clean, ld.statute, ld.pool, ld.gen_false) if x is not None]
    )

    def write(d: Path) -> None:
        F.write_sharded(d / "records", gb.records)
        (d / M.LOGS_DIR).mkdir(parents=True, exist_ok=True)
        (d / M.LOGS_DIR / "dropped.jsonl").write_text(
            "".join(
                F.dumps(x) + "\n"
                for x in [
                    *XC.dropped_log(gb.o),
                    *({"stage": "false", **y} for y in gb.dropped_false),
                ]
            ),
            encoding="utf-8",
        )
        XC.write_overruled(d, gb.o.overruled)

    def post(d: Path) -> list[F.Finding]:
        fs = post_gen(d, out, ctx, prow, frow, gb)
        if fs and all(x.error == "cue_imbalance" for x in fs):
            raise F.Fail(
                "cue_imbalance", "; ".join(f"{x.item}: {x.message}" for x in fs), findings=fs
            )
        return fs

    oc = F.Outcome(ROLE, OUT_TYPE, name, body, parents, rights, write, post, key=key,
                   extra_logs={"prep_view.json": VP.diagnostics(ctx.ein.docs)})  # fmt: skip
    final = F.commit(out, oc, measures=m, meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command="exam_gen",
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


# ───────────────────────────── 사후 검사 ─────────────────────────────


def shape_problems(rows: Sequence[Mapping[str, Any]], src: str) -> dict[str, list[str]]:
    """record.required_fields(계약 record 꼴) · sftrec.shape · sftrec.enums(상속 — 이 타입의 읽기, 계약 질문 참조)."""
    req, shape, enums = [], [], []
    for r in rows:
        rid = r.get("id")
        meta = r.get("meta") or {}
        if (
            not set(GEN_META) <= set(meta)
            or not isinstance(meta.get("gen"), Mapping)
            or set(meta["gen"]) != set(GEN_KEYS)
        ):
            req.append(f"{rid}: meta 칸(gen 포함)이 계약 record 와 다름")
            continue
        g, task, ctxm = meta["gen"], meta.get("task") or {}, meta.get("context") or {}
        msgs = r.get("messages") or []
        if (
            len(msgs) != 2
            or [x.get("role") for x in msgs] != ["user", "assistant"]
            or msgs[0].get("content") != (meta.get("qa") or {}).get("question", "") + E.D.RL_TAIL
            or r.get("task_name") != EF.TASK_NAME
            or g.get("form") != EF.GEN_FORM
            or task.get("form") != "mcq"
        ):
            shape.append(
                f"{rid}: messages(user → assistant)·meta.qa·task_name·form 이 서로 맞지 않음"
            )
        if (
            task.get("family") != "exam"
            or ctxm != {"doc_id": None, "chunk_id": None, "mode": "none", "chars": 0}
            or (g.get("core") or {}) != {"kind": "none", "spans": []}
            or g.get("use") not in ("pilot_only", "train")
            or (g.get("judge") or {}).get("outcome") != "pass"
            or g.get("stratum") != src
            or g.get("asker") is not None
            or task.get("share_tags") != [X.SHARE_TAG]
        ):
            enums.append(
                f"{rid}: family·form·context·core.kind·use·judge.outcome·stratum 이 닫힌 값 밖"
            )
    return {"record.required_fields": req, "sftrec.shape": shape, "sftrec.enums": enums}


def lineage_problems(
    rows: Sequence[Mapping[str, Any]],
    frow: Sequence[Mapping[str, Any]],
    view: Mapping[str, str],
    held: Any,
) -> dict[str, list[str]]:
    """exam.gen_lineage · gen.unit_lineage · gen.no_held_out · gen.single_model · sftrec.evidence_rechecked · exam.edit_single_site(egf 재셈)."""
    by_id = {str(r.get("id")): r for r in frow}
    lin, unit, nh, ev, site = [], [], [], [], []
    models: set[str] = set()
    for r in rows:
        rid = r.get("id")
        meta = r["meta"]
        ex = meta["exam"]
        first = None
        for o in ex["options"]:
            ed = o.get("edit")
            if ed is None:
                continue
            fr = by_id.get(str(ed.get("false_id")))
            g = o["origin"]
            if fr is None:
                lin.append(
                    f"{rid}: 거짓 보기 {o['letter']} 의 false_id {ed.get('false_id')!r} 가 입력 거짓 산출에 없음"
                )
                continue
            an = fr.get("anchor") or {}
            fe = fr.get("edit") or {}
            at = fe.get("at") or [None, None]
            ok = (
                o["text"] == fr.get("statement")
                and (an.get("doc_id"), an.get("start"), an.get("end"))
                == (g["doc_id"], g["start"], g["end"])
                and ed.get("gen_kind") == fe.get("gen_kind")
                and (ed.get("from"), ed.get("to")) == (fe.get("from"), fe.get("to"))
                and type(at[0]) is int
                and ed.get("at") == [g["start"] + at[0], g["start"] + int(at[1])]
                and ed.get("judges") == fr.get("judges")
            )
            if not ok:
                lin.append(
                    f"{rid}: 거짓 보기 {o['letter']} 의 진술·원 구간·바꾼 곳이 입력 레코드 {ed.get('false_id')} 와 다름"
                )
            t = view.get(str(g["doc_id"]))
            anchor = t[g["start"] : g["end"]] if t is not None else ""
            why = EF.site_reason(
                anchor,
                str(o["text"]),
                [ed["at"][0] - g["start"], ed["at"][1] - g["start"]],
                str(ed.get("from")),
                str(ed.get("to")),
            )
            if why is not None:
                site.append(f"{rid}: 보기 {o['letter']} 가 원문 한 자리 바꿈이 아님({why})")
            if first is None:
                first = fr
        if first is None:
            lin.append(f"{rid}: 생성 거짓 보기가 없음")
            continue
        g0 = first.get("gen") or {}
        mg = meta["gen"]
        if any(
            mg.get(k) != g0.get(k)
            for k in ("unit_id", "unit_key", "chunk_sha256", "use", "pack", "generator", "attempts")
        ):
            lin.append(f"{rid}: meta.gen 이 첫 생성 거짓 보기(A~D 차례)의 레코드 gen 과 다름")
        # 문서 단위 계보(계약 §22.22.2 ⑧ 주석) — gen.unit_id = 닻 열쇠 · chunk_sha256 = 원문 문서 학습 뷰 글 sha256
        an0 = first.get("anchor") or {}
        t0 = view.get(str(an0.get("doc_id")))
        if (
            t0 is None
            or mg.get("unit_id") != an0.get("key")
            or mg.get("chunk_sha256") != hashlib.sha256(t0.encode("utf-8")).hexdigest()
        ):
            unit.append(
                f"{rid}: gen.unit_id·chunk_sha256 이 원문 문서(학습 뷰 글 sha256)·닻 열쇠와 다름"
            )
        models.add(str((mg.get("generator") or {}).get("name")))
        if any(
            v.unit_held(str(o["origin"]["doc_id"]), o["origin"].get("unit_key"))
            for o in ex["options"]
            for v in held
        ):
            nh.append(f"{rid}: 보존 목록 단위의 문장")
        if mg.get("evidence") != []:
            ev.append(
                f"{rid}: family = exam 은 meta.gen.evidence 가 빈 목록이어야 함(근거는 options[].origin)"
            )
    return {
        "exam.gen_lineage": lin,
        "gen.unit_lineage": unit,
        "gen.no_held_out": nh,
        "gen.single_model": [f"생성 모델이 하나가 아님 {sorted(models)}"]
        if len(models) > 1
        else [],
        "sftrec.evidence_rechecked": ev,
        "exam.edit_single_site": site,
    }


def vet_problems(
    rows: Sequence[Mapping[str, Any]], frow: Sequence[Mapping[str, Any]], src: str
) -> list[str]:
    """`trainset.exam_gen_true_vetted`(EG2b — D2-0703 ①): 참 보기 판정을 쓰는 실행이면 보기 넷의 원 문장(참 보기 원문·거짓 보기 닻)이 모두 두 판정을 통과한 문장."""
    if not EF.vetted_mode(src, frow):
        return []
    vk = EF.vetted_keys(frow)
    return [
        f"{r['id']}: 보기 {o['letter']} 의 원 문장 {EPC_key(o['origin'])} 이 참 보기 판정을 통과한 문장이 아님"
        for r in rows
        for o in r["meta"]["exam"]["options"]
        if EPC_key(o["origin"]) not in vk
    ]


def post_gen(
    d: Path,
    out: Path,
    ctx: XC.ExamCtx,
    prow: list[dict[str, Any]],
    frow: list[dict[str, Any]],
    gb: EF.GenBuilt | None,
) -> list[F.Finding]:
    d = Path(d)
    f: list[F.Finding] = []

    def add(name: str, msgs: list[str], error: str = "postcheck_failed") -> None:
        if msgs:
            more = f" …그 밖 {len(msgs) - 5}건" if len(msgs) > 5 else ""
            f.append(F.Finding(name, error, "; ".join(msgs[:5]) + more))

    ld = ctx.ld
    texts = [ld.clean.dir] + ([ld.statute.dir] if ld.statute else [])
    rep = TC.Report(TC.BOUNDARY["training_jsonl"])
    TC._check_training(d, rep, out, {"id_registry": [ld.registry.dir], "clean_text_jsonl": texts})  # noqa: SLF001
    for k, v in rep.problems().items():
        add(k, v)
    rows = [
        r
        for r in F.iter_shards(d / "records")
        if isinstance((r.get("meta") or {}).get("exam"), Mapping)
    ]
    src = ctx.source or ""
    for k, v in shape_problems(rows, src).items():
        add(k, v)
    for k, v in XC.options_problems(rows).items():
        add(k, v)
    view = EPC.views_of(ctx)
    op = XC.origin_problems(rows, view, {}, kinds=EF.KINDS)
    # 주제 하나 — 네 출처가 풀에서 같은 topic_key(교재·매뉴얼은 문서 안 주제가 여럿이라 문서 → 주제 지도로는 못 셈)
    topic_of = {str(r["id"]): (r.get("meta") or {}).get("topic_key") for r in prow}
    for r in rows:
        ks = {topic_of.get(EPC_key(o["origin"])) for o in r["meta"]["exam"]["options"]}
        if ks != {r["meta"]["exam"]["topic_key"]}:
            op["exam.topic_single"].append(
                f"{r['id']}: 네 출처의 풀 주제 {sorted(map(str, ks))} ≠ topic_key"
            )
    for k, v in op.items():
        add(k, v)
    held = [ctx.bd.held, ctx.bd.held_final, ctx.bd.block_ids] + (
        [ctx.bd.gen_ids] if ctx.bd.gen_ids is not None else []
    )
    reg = [
        f"{r['id']}: 보기 {o['letter']} 의 출처가 보존·차단 단위"
        for r in rows
        for o in r["meta"]["exam"]["options"]
        if any(v.unit_held(str(o["origin"]["doc_id"]), o["origin"].get("unit_key")) for v in held)
    ]
    add("exam.origins_unregistered", reg)
    add("exam.cue_balance", E.cue_problems(E.cue_stats(rows)), error="cue_imbalance")
    for k, v in lineage_problems(rows, frow, view, held).items():
        add(k, v)
    add("trainset.exam_gen_true_vetted", vet_problems(rows, frow, src))
    bids, bkeys = C._block(ld.blocklist)  # noqa: SLF001
    add("split.no_blocklist_hit", T.no_blocklist_hit(rows, bkeys, bids, NH.derived_keys))
    if ld.blocklist_gen is not None:
        gids, gkeys = C._block(ld.blocklist_gen)  # noqa: SLF001
        add("split.no_blocklist_hit", T.no_blocklist_hit(rows, gkeys, gids, NH.derived_keys))
    rebuilt = build_of(ctx, prow, frow)
    if rows != rebuilt.records or (gb is not None and rows != gb.records):
        add(
            "trainset.exam_gen_rederive",
            [
                f"입력에서 다시 지은 레코드가 산출과 다릅니다(산출 {len(rows)} · 다시 지음 {len(rebuilt.records)})"
            ],
        )
    adopted = set(ctx.review.adopted)
    add(
        "trainset.exam_gen_rederive",
        [f"{r['id']}: 검수에서 채택되지 않은 갈래의 거짓 보기" for r in rows if {"gen"} - adopted],
    )
    fam = EP.POOL_SOURCES.get(src, "")
    near = []
    for r in rows:
        stem = E.near_question(fam, r["meta"]["qa"]["question"].split("\n\n", 1)[0])
        opts = [o["text"] for o in r["meta"]["exam"]["options"]]
        if NH.near_check(
            stem,
            opts,
            ctx.bd.near,
            short_min_words=ctx.bd.short_min_words,
            answer_token_vocab=ctx.bd.answer_token_vocab,
        ).near:
            near.append(f"{r['id']}: 봉인 문항 근접")
    add("trainset.near_recheck", near)
    out_view = {
        str(x["id"])
        for x in ctx.ein.docs
        if (x.get("labels") or {}).get("exclude_reason") is not None
    }
    marked = []
    for r in rows:
        for o in r["meta"]["exam"]["options"]:
            g = o["origin"]
            did = str(g["doc_id"])
            if did in out_view:
                marked.append(f"{r['id']}: 학습 뷰에서 빠진 문서 {did} 의 문장")
            elif any(g["start"] < q < g["end"] for q in ctx.ein.cuts.get(did) or []):
                marked.append(f"{r['id']}: 출처 구간이 학습 뷰가 지운 자리에 걸침")
    add("trainset.marks_recheck", marked)
    meas = F.read_json(d / M.MEASURES_NAME)
    add("trainset.ledger_closure", F.ledger_closure_problems(meas.get("trainset.ledger")))
    fu = meas.get("trainset.exam_gen.false_use") or {}
    if fu and fu.get("received") != sum(int(fu.get(n, 0)) for n in EF.FALSE_USE):
        add(
            "trainset.ledger_closure",
            [f"거짓 문장 쓰임 장부 received {fu.get('received')} ≠ Σ 쓰임 이름"],
        )
    add("trainset.no_absolute_paths", F.no_absolute_paths_problems(d, out))
    return f + F.common_postcheck(d, [*C.MEASURE_NAMES, *GEN_MEASURES])


def EPC_key(g: Mapping[str, Any]) -> str:  # noqa: N802 — 풀 열쇠 꼴
    return f"{g['doc_id']}#{g['start']}-{g['end']}"


def postcheck_dir(d: Path, out: Path, body: Mapping[str, Any]) -> list[F.Finding]:
    p = ExamGenParams.model_validate(body["params"])
    ctx, prow, frow = ctx_of(p, out)
    return post_gen(d, out, ctx, prow, frow, None)


# ───────────────────────────── sheet --frame exam_gen_item ─────────────────────────────

SHEET_ROLE = "sheet"


def rows_of(
    picks: Sequence[tuple[str, E.Item]],
    seed: int,
    gb: EF.GenBuilt,
    frow: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """exam_item 틀의 행·열쇠 + 열쇠 칸 gens(거짓 보기마다 {false_id, 원 문장, 진술, 바꾼 곳, 두 판정}) · packs(묶음 판)."""
    by_id = {str(r.get("id")): r for r in frow}
    rows, keys = G.rows_of(picks, seed)
    fam = gb.family
    for (k, it), key in zip(picks, keys, strict=True):
        key["response"] = EF.render_assistant(it, gb.doc_text)
        key["rules"] = EF.rules_of(fam)
        gens = []
        packs = set()
        for op in it.options:
            e = op.edit
            if e is None:
                gens.append(None)
                continue
            fr = by_id.get(getattr(e, "false_id", ""), {})
            pk = (fr.get("gen") or {}).get("pack") or {}
            packs.add(f"{pk.get('id')}@{pk.get('version')}")
            gens.append(
                {
                    "false_id": getattr(e, "false_id", ""),
                    "anchor": op.sent.text,
                    "statement": op.text,
                    "gen_kind": getattr(e, "gen_kind", ""),
                    "from": e.frm,
                    "to": e.to,
                    "judges": dict(getattr(e, "judges", {}) or {}),
                }
            )
        key["gens"] = gens
        key["packs"] = sorted(packs)
        _ = k
    return rows, keys


def run_exam_gen_sheet(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    """sheet --frame exam_gen_item — 관문 앞 생성 몫 문항에서 갈래(= 원천) 표본(계약 §22.22.2 ⑦)."""
    p = ExamGenSheetParams.model_validate(raw)
    params = p.model_dump(mode="json")
    ctx, prow, frow = ctx_of(p, out)
    ld = ctx.ld
    assert ld.pool is not None and ld.gen_false is not None
    parents = [
        {"role": "sheet_clean", "content_id": ld.clean.content_id},
        *([{"role": "statute", "content_id": ld.statute.content_id}] if ld.statute else []),
        {"role": "pool", "content_id": ld.pool.content_id},
        {"role": "gen_false", "content_id": ld.gen_false.content_id},
    ]
    body = F.resolved_body(
        role=SHEET_ROLE, command="sheet", params=params, cache_ignore=CACHE_IGNORE
    )
    key = F.derivation_key(body, parents)
    src = ctx.source or "empty"
    name = str(
        (bundle.get("outputs") or {}).get(SHEET_ROLE)
        or f"{src.replace('_', '-')}-trainset-exam-gen-sheet"
    )
    hit = F.cached(out, key, name)
    if hit is not None:
        return {SHEET_ROLE: hit.relative_to(out).as_posix(), "cached": {SHEET_ROLE: True}}
    gb = build_of(ctx, prow, frow)
    picks = G.sample(gb.o.pre_gate, EF.KINDS, p.review_sample_n, p.seed)
    rows, keys = rows_of(picks, p.seed, gb, frow)
    m: dict[str, Any] = dict.fromkeys([*C.MEASURE_NAMES, *GEN_MEASURES])
    m["trainset.sheet_rows"] = len(rows)
    m["trainset.exam_gen.review"] = {
        "frame": FRAME,
        "sample_n": p.review_sample_n,
        "rows_by_kind": {"gen": len(rows)},
        "available_by_kind": {"gen": len(gb.o.pre_gate)},
        "packs": packs_of(frow),
    }
    m["trainset.rule_version"] = EF.rules_of(gb.family)
    m["trainset.wall_seconds"] = round(time.monotonic() - t0, 3)
    m["trainset.peak_rss_mb"] = F.peak_rss_mb()

    def write(d: Path) -> None:
        F.write_json(d / "sheet.json", {"stage": "trainset_exam_gen", "seed": p.seed, "frame": FRAME, "model": None,
                                         "counts": {"accepted": len(rows), "rejected_c1": 0, "rejected_c2": 0, "corrupted": 0}})  # fmt: skip
        F.write_sharded(d / "rows", rows)
        F.write_sharded(d / "key", keys)
        (d / "form").mkdir(parents=True, exist_ok=True)
        (d / "form" / "judgments.jsonl").write_text(
            G.agent_template([r["row_id"] for r in rows]), encoding="utf-8"
        )
        (d / "form" / "judgments.tsv").write_text(G.human_template(rows, keys), encoding="utf-8")

    def post(d: Path) -> list[F.Finding]:
        return post_sheet(d, out, ctx)

    rights = F.rights_min(
        [x.manifest for x in (ld.clean, ld.statute, ld.pool, ld.gen_false) if x is not None]
    )
    oc = F.Outcome(SHEET_ROLE, "audit_sheet", name, body, parents, rights, write, post, key=key)
    final = F.commit(out, oc, measures=m, meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command="sheet",
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {SHEET_ROLE: final.relative_to(out).as_posix(), "cached": {SHEET_ROLE: False}}


def post_sheet(d: Path, out: Path, ctx: XC.ExamCtx) -> list[F.Finding]:
    fs = [
        F.Finding("sheet.fields", "postcheck_failed", x) for x in G.sheet_fields(Path(d), KEY_KEYS)
    ]
    held = []
    views = [ctx.bd.held, ctx.bd.held_final, ctx.bd.block_ids]
    for k in F.iter_shards(Path(d) / "key"):
        for g in k["origins"]:
            if any(v.unit_held(str(g["doc_id"]), g.get("unit_key")) for v in views):
                held.append(
                    f"{k['row_id']}: 출처 ({g['doc_id']}, {g.get('unit_key')}) 가 보존·차단 단위"
                )
    if held:
        fs.append(F.Finding("trainset.sheet_no_held_out", "postcheck_failed", "; ".join(held[:5])))
    fs += [
        F.Finding("trainset.no_absolute_paths", "postcheck_failed", x)
        for x in F.no_absolute_paths_problems(d, out)
    ]
    return fs + F.common_postcheck(d, [*C.MEASURE_NAMES, *GEN_MEASURES])


def postcheck_sheet_dir(d: Path, out: Path, body: Mapping[str, Any]) -> list[F.Finding]:
    p = ExamGenSheetParams.model_validate(body["params"])
    ctx = XC.build_ctx(p, out)  # type: ignore[arg-type]
    return post_sheet(d, out, ctx)


__all__ = ["json", "run_exam_gen", "run_exam_gen_sheet"]
