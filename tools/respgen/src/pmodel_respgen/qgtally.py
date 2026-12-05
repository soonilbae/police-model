# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N803, N806, C901, PLR0912, PLR0913, PLR0915 — 모듈 한 글자 별칭(F·M·I), 묶음 셈을 한 함수에서
"""명령 `qg-tally`(respgen.md §35.35 ⑥ 5 · §35.36 ⑦ 4 · §35.37 ④ — 구현 회차 R-qg-mass-b · CPU · 결정적 · 읽기만).

샤드 검증 산출(`qgen_verified_jsonl` — `mode: cpt`) 여럿 + 목록(`source_chunks` — 제어 입력 `list`) + 판정 반입(`qgen_inspection` — 선택) →
`tally.json` 한 표: 샤드마다 생성 수 · 코드 검사 통과 수 · 검증 채택 수 · 판정자 추정 유효 채택 수 · 유효 채택 단가 · `cpt_len` · 변경점,
합계(청크 · 채택 · `cpt_len` 합과 칸 합 · 원천별 · 31B GPU 초 누계 · 남은 청크 · 남은 일수 어림)와
「파생 없이 목표 점검」 `noderiv{amount, coverage, diversity, quality, cause}`(qg-noderiv-1 — 보고만 · 문턱은 양 범위 하나).

읽는 것: 입력 산출의 manifest · measures.json · qverify.json, 그 계보(manifest.parents 의 cands · chunks — content_id 로 찾음)의 qgen.json · resolved params ·
청크 줄의 `metadata.chunk.select.shard`. 글(질문·답·청크 글)은 읽지 않는다 — 셈·id·칸만.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import insp as I
from . import qglen as QL
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import COMMAND_FIELDS, QgTallyParams, body_params

CMD = "qg-tally"
ROLE, TYPE = "qg_tally", "qgen_tally"
RULE = "qg-tally-1"
NODERIV_RULE = "qg-noderiv-1"
FILES = ("tally.json",)
POSTCHECKS = ("tally.sums", "tally.partition", "respgen.no_absolute_paths")
MEASURES = (
    "respgen.qg_tally",
    "respgen.wall_seconds",
    "respgen.peak_rss_mb",
    "respgen.sample",
    "respgen.extrapolated_full",
)
CACHE_IGNORE = ("log_level",)
DAY = 86_400
#: 서빙 변경점 칸(qgen resolved params — §35.33 ② 손잡이 + 엔진 수 · 동시 수)
SERVE_KEYS = ("engine_fill", "engine_tp", "batch", "num_engines", "engine_mem_util", "engine_prefix_cache",
              "engine_max_batched_tokens", "engine_batch_invariant", "group_rule", "group_requests")  # fmt: skip
#: 판 2 판정 축 가운데 ⓠ3 묶음(§35.35 ④ — closed_book_named 는 보고만)
Q3_AXES = ("question_determinate", "scope_kept", "language")


def _fail(item: str, msg: str, err: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, err, msg)


def validate(raw: Mapping[str, Any]) -> tuple[QgTallyParams | None, list[F.Finding]]:
    other = sorted(set(raw) - COMMAND_FIELDS[CMD])
    if other:
        return None, [
            F.Finding(
                "params.command_fit",
                "param_invalid",
                f"명령 {CMD} 은 파라미터 {other} 를 받지 않습니다",
            )
        ]
    try:
        return QgTallyParams.model_validate(dict(raw)), []
    except ValidationError as e:
        msgs = "; ".join(
            f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)
        )
        return None, [
            F.Finding(
                "params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {msgs}"
            )
        ]


class Loaded:
    """입력 셋(검증 산출 여럿 · 목록 · 반입 여럿)과 계보에서 읽은 것."""

    def __init__(self) -> None:
        self.verified: list[
            dict[str, Any]
        ] = []  # {inp, head, meas, cands{cid, head, params}, chunk_ids, shard}
        self.list_inp: F.Input | None = None
        self.list_ids: list[str] = []
        self.list_source: dict[str, str] = {}
        self.inspections: list[tuple[F.Input, dict[str, Any], list[dict[str, Any]]]] = []


def _chunk_meta(d: Path) -> tuple[list[str], dict[str, str], list[Any]]:
    """청크 산출 → (id 목록, id → 원천, 샤드 표지 목록(레코드마다 select.shard — 없으면 None))."""
    ids: list[str] = []
    src: dict[str, str] = {}
    shards: list[Any] = []
    for r in F.iter_shards(d / "documents"):
        cid = str(r["id"])
        ids.append(cid)
        src[cid] = str(r.get("source") or "_no_source")
        ch = (r.get("metadata") or {}).get("chunk") or {}
        shards.append((ch.get("select") or {}).get("shard"))
    return ids, src, shards


def load(p: QgTallyParams, out: Path) -> tuple[Loaded | None, list[F.Finding]]:
    f: list[F.Finding] = []
    L = Loaded()
    seen: set[str] = set()
    for i, ref in enumerate(p.verified):
        try:
            inp = F.load_input(
                out,
                f"verified[{i}]",
                ref.model_dump(),
                expect_type="qgen_verified_jsonl",
                consumer_is_sample=False,
            )
        except F.Fail as e:
            f.extend(e.findings)
            continue
        if inp.content_id in seen:
            f.append(
                F.Finding(
                    "inputs.tally_unique",
                    "input_invalid",
                    f"같은 검증 산출 {inp.content_id[:24]}… 이 두 번 있습니다",
                )
            )
            continue
        seen.add(inp.content_id)
        try:
            head = F.read_json(inp.dir / "qverify.json")
            meas = inp.measures()
        except (OSError, ValueError) as e:
            f.append(
                F.Finding(
                    "inputs.types",
                    "input_invalid",
                    f"검증 산출 {inp.name} 의 qverify.json·measures.json 을 읽지 못합니다: {e}",
                )
            )
            continue
        if head.get("mode") != "cpt":
            f.append(F.Finding("inputs.tally_mode", "input_invalid",
                               f"검증 산출 {inp.name} 의 용도 {head.get('mode')!r} — qg-tally 는 담금질(cpt) 검증 산출만 묶습니다(양 지표 cpt_len 이 cpt 에만)"))  # fmt: skip
            continue
        ins = {
            str(x["role"]): str(x["content_id"])
            for x in head.get("inputs") or []
            if x.get("role") in ("cands",)
        }
        chunk_cids = [
            str(x["content_id"]) for x in head.get("inputs") or [] if x.get("role") == "chunks"
        ]
        cd = F.find_artifact(out, ins.get("cands", "")) if ins.get("cands") else None
        if cd is None:
            f.append(
                F.Finding(
                    "inputs.tally_lineage",
                    "input_invalid",
                    f"검증 산출 {inp.name} 의 부모 후보 산출(qgen_candidates)을 출력 루트에서 찾지 못합니다",
                )
            )
            continue
        try:
            chead = F.read_json(cd / "qgen.json")
            cparams = M.read_resolved_config(cd / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        except (OSError, ValueError, KeyError, M.ManifestError) as e:
            f.append(
                F.Finding(
                    "inputs.tally_lineage",
                    "input_invalid",
                    f"검증 산출 {inp.name} 의 부모 후보 산출 머리를 읽지 못합니다: {e}",
                )
            )
            continue
        shard_marks: list[Any] = []
        for cc in chunk_cids:
            dd = F.find_artifact(out, cc)
            if dd is None:
                f.append(
                    F.Finding(
                        "inputs.tally_lineage",
                        "input_invalid",
                        f"검증 산출 {inp.name} 의 청크 입력 {cc[:24]}… 를 출력 루트에서 찾지 못합니다",
                    )
                )
                continue
            shard_marks += _chunk_meta(dd)[2]
        cs = chead.get("chunk_status") or {}
        marks = {canon_shard(x) for x in shard_marks}
        L.verified.append({"inp": inp, "head": head, "meas": meas, "cands": {"content_id": ins["cands"], "head": chead, "params": cparams},
                           "chunk_ids": sorted(cs), "chunk_status": cs,
                           "shard": (dict(next(iter(marks))) if len(marks) == 1 and None not in marks else None),
                           "shard_marks": len(marks)})  # fmt: skip
    try:
        L.list_inp = F.load_input(
            out, "list", p.list.model_dump(), expect_type="source_chunks", consumer_is_sample=False
        )
        L.list_ids, L.list_source, _sh = _chunk_meta(L.list_inp.dir)
    except F.Fail as e:
        f.extend(e.findings)
    except (OSError, ValueError) as e:
        f.append(
            F.Finding("inputs.types", "input_invalid", f"목록 산출의 청크 줄을 읽지 못합니다: {e}")
        )
    for i, ref in enumerate(p.inspections or []):
        try:
            inp = F.load_input(
                out,
                f"inspections[{i}]",
                ref.model_dump(),
                expect_type="qgen_inspection",
                consumer_is_sample=False,
            )
            doc = F.read_json(inp.dir / "inspection.json")
            items = list(F.iter_shards(inp.dir / "items")) if (inp.dir / "items").is_dir() else []
        except F.Fail as e:
            f.extend(e.findings)
            continue
        except (OSError, ValueError) as e:
            f.append(F.Finding("inputs.types", "input_invalid", f"반입 산출을 읽지 못합니다: {e}"))
            continue
        L.inspections.append((inp, doc, items))
    return (None if f else L), f


def canon_shard(x: Any) -> Any:
    return (
        None
        if not isinstance(x, Mapping)
        else tuple(sorted((str(k), x[k]) for k in ("rule", "index", "size", "of") if k in x))
    )


def precheck(raw: Mapping[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(raw)
    if p is None:
        return f
    _L, lf = load(p, Path(out))
    f += lf
    refs = [r.content_id for r in [*p.verified, p.list, *(p.inspections or [])]]
    for why in F.revoked_problems(Path(out), refs):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ═════════════════════════════ 셈 ═════════════════════════════


def _r(x: float | None) -> float | None:
    return None if x is None else round(float(x), 6)


def _div(a: float | None, b: float | None) -> float | None:
    return None if a is None or not b else round(float(a) / float(b), 9)


def _sum_known(xs: Sequence[float | int | None]) -> float | int | None:
    """모두 알면 합 · 하나라도 모르면 null(모르는 값을 0 으로 세지 않음)."""
    return None if not xs or any(x is None for x in xs) else sum(xs)  # type: ignore[arg-type]


def _insp_for(L: Loaded, cid: str) -> list[tuple[F.Input, dict[str, Any], list[dict[str, Any]]]]:
    return [x for x in L.inspections if x[1].get("target_content_id") == cid]


def _precision(doc: Mapping[str, Any]) -> float | None:
    """출고 정밀도 = 1 − 잔존 결함률(판정자 기준 — 가중 · §35.36 ⑦ 1). 판 1·2 반입(filter_quality 없음)은 null."""
    vv = ((doc.get("filter_quality") or {}).get("weighted") or {}).get("valid_view") or {}
    rd = vv.get("residual_defect")
    return None if rd is None else round(1.0 - float(rd), 6)


def shard_row(v: Mapping[str, Any], L: Loaded) -> dict[str, Any]:
    inp, head, meas = v["inp"], v["head"], v["meas"]
    ch = v["cands"]["head"]
    cnt = ch.get("counts") or {}
    vc = meas.get("respgen.qverify.counts") or {}
    disp = vc.get("dispositions") or {}
    acc = int(disp.get("pass") or 0) + int(disp.get("pass_split") or 0)
    cost = meas.get("respgen.qverify.cost") or {}
    gpu = (cost.get("parent_qgen_own") or {}).get("gpu_seconds")
    own = cost.get("own") or {}
    vt = own.get("verify_tokens") or {}
    stok = (cost.get("accepted") or {}).get("student_tokens")
    ins = _insp_for(L, inp.content_id)
    prec = _precision(ins[0][1]) if len(ins) == 1 else None
    eff = None if prec is None else round(acc * prec, 6)
    cl = meas.get("respgen.qverify.cpt_len")
    params = v["cands"]["params"]
    ver = head.get("verifier") or {}
    return {
        "content_id": inp.content_id, "name": inp.name, "cands_content_id": v["cands"]["content_id"], "shard": v["shard"],
        "chunks": len(v["chunk_ids"]),
        "generated": cnt.get("candidates"), "code_pass": cnt.get("kept"), "accepted": acc,
        "effective_accepted": {"value": eff, "precision": prec,
                               "basis": "shard" if prec is not None else None,
                               "why": None if prec is not None else ("이 샤드를 대상으로 한 판 3 반입이 하나가 아님(없음 또는 여럿) — 같은 판 누적 값은 insp-tally 몫이라 여기서 섞지 않음(null)")},
        "gpu_seconds": gpu,
        "verify": {"calls": own.get("verify_calls"), "tokens_in": vt.get("in"), "tokens_out": vt.get("out")},
        "student_tokens": stok,
        "unit_cost": {"gpu_seconds": _div(gpu, eff), "verify_calls": _div(own.get("verify_calls"), eff),
                      "verify_tokens": _div((vt.get("in") or 0) + (vt.get("out") or 0) if vt else None, eff),
                      "per_student_token_gpu_seconds": _div(gpu, stok),
                      "basis": "판정자 추정 유효 채택 수(effective_accepted.value)로 나눔 — 그 값이 없으면 null"},
        "cpt_len": cl,
        "changes": {"serve": {k: params.get(k) for k in SERVE_KEYS},
                    "verify_pack": head.get("judge_pack") or {"rule_versions": head.get("rule_versions"), "prompt_pack_sha256": head.get("prompt_pack_sha256")},
                    "endpoint": {"verifier": ver.get("name"), "endpoint_model": (ver.get("served") or {}).get("endpoint_model")}},
    }  # fmt: skip


def _add_cpt_len(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    known = [
        r["cpt_len"]
        for r in rows
        if isinstance(r.get("cpt_len"), Mapping) and "qa_tokens" in r["cpt_len"]
    ]
    nc = sum(
        1
        for r in rows
        if not (isinstance(r.get("cpt_len"), Mapping) and "qa_tokens" in r["cpt_len"])
    )
    qa = sum(int(x["qa_tokens"]) for x in known)
    src = sum(int(x["src_tokens"]) for x in known)
    qne = _sum_known([x.get("qa_tokens_no_evidence") for x in known])
    bins = dict.fromkeys(QL.BIN_NAMES, 0)
    for x in known:
        for k, n in (x.get("bins") or {}).items():
            bins[k] = bins.get(k, 0) + int(n)
    by: dict[str, dict[str, Any]] = {}
    for x in known:
        for s, y in (x.get("by_source") or {}).items():
            z = by.setdefault(s, {"chunks": 0, "qa_tokens": 0, "src_tokens": 0, "zero_chunks": 0})
            z["chunks"] += int(y["chunks"])
            z["qa_tokens"] += int(y["qa_tokens"])
            z["src_tokens"] += int(y["src_tokens"])
            z["zero_chunks"] += round(float(y.get("zero_share") or 0) * int(y["chunks"]))
    for z in by.values():
        z["ratio"] = _r(z["qa_tokens"] / z["src_tokens"]) if z["src_tokens"] else None
        z["zero_share"] = _r(z.pop("zero_chunks") / z["chunks"]) if z["chunks"] else None
    return {"shards_measured": len(known), "shards_not_computable": nc, "chunks": sum(int(x["chunks"]) for x in known),
            "qa_tokens": qa, "src_tokens": src, "ratio": _r(qa / src) if src else None,
            "qa_tokens_no_evidence": qne, "ratio_no_evidence": _r(qne / src) if (qne is not None and src) else None,
            "bins": bins, "by_source": dict(sorted(by.items()))}  # fmt: skip


def _axis_shares(items: Sequence[Mapping[str, Any]], pick: Any) -> dict[str, Any]:
    """반입 문항 줄(첫 판독 · 판정됨)에서 축별 {judged, fail, fail_share} — pick(줄) 이 참인 줄만."""
    c: dict[str, Counter[str]] = {}
    n = 0
    for it in items:
        if (
            it.get("read") != "first"
            or it.get("status") != "judged"
            or it.get("kind") != "verify"
            or not pick(it)
        ):
            continue
        n += 1
        for ax, cell in (it.get("axes") or {}).items():
            lab = (cell or {}).get("label")
            if lab in ("pass", "fail"):
                c.setdefault(ax, Counter())[lab] += 1
    return {"items": n, "by_axis": {ax: {"judged": v["pass"] + v["fail"], "fail": v["fail"], "fail_share": _r(v["fail"] / (v["pass"] + v["fail"])) if (v["pass"] + v["fail"]) else None}
                                    for ax, v in sorted(c.items())}}  # fmt: skip


def noderiv(rows: Sequence[Mapping[str, Any]], L: Loaded, cl: Mapping[str, Any], band: Sequence[float] | None,
            band_sources: Sequence[str] | None) -> dict[str, Any]:  # fmt: skip
    """§35.37 ④ qg-noderiv-1 — 양 · 포괄 · 다양성 · 품질 · 원인 재료(보고만 · 문턱 = 양 범위 하나)."""
    lo, hi = (float(band[0]), float(band[1])) if band else (None, None)

    def where(r: float | None) -> str | None:
        if r is None or lo is None or hi is None:
            return None
        return "below" if r < lo else ("above" if r > hi else "in")

    by = cl.get("by_source") or {}
    if band_sources:
        qa = sum(int((by.get(s) or {}).get("qa_tokens") or 0) for s in band_sources)
        src = sum(int((by.get(s) or {}).get("src_tokens") or 0) for s in band_sources)
        band_ratio = _r(qa / src) if src else None
    else:
        band_ratio = cl.get("ratio")
    amount = {"ratio": cl.get("ratio"), "ratio_no_evidence": cl.get("ratio_no_evidence"), "band": [lo, hi] if lo is not None else None,
              "band_sources": list(band_sources) if band_sources else None, "band_ratio": band_ratio, "band_place": where(band_ratio),
              "by_source": {s: {"ratio": y.get("ratio"), "place": where(y.get("ratio"))} for s, y in by.items()},
              "status": None if cl.get("shards_measured") else "not_computable"}  # fmt: skip
    # 포괄 — 판정자 분모(반입 coverage) · 보조 = 계획 분모(qverify coverage.touched_share)
    covs = [d.get("coverage") for _i, d, _it in L.inspections if d.get("coverage")]
    cov_all = None
    if covs:
        tot = Counter()
        for c in covs:
            for k in ("chunks", "chunks_missing", "eligible", "covered", "items_unmapped"):
                tot[k] += int((c.get("all") or {}).get(k) or 0)
        cov_all = {
            **dict(tot),
            "share": _r(tot["covered"] / tot["eligible"]) if tot["eligible"] else None,
        }
    planned = sum(
        int(((r["meas"].get("respgen.qverify.coverage") or {}).get("facts_planned")) or 0)
        for r in L.verified
    )
    touched = sum(
        int(((r["meas"].get("respgen.qverify.coverage") or {}).get("facts_touched")) or 0)
        for r in L.verified
    )
    coverage = {"judge": cov_all, "judge_why": None if cov_all else "판 3 반입(inspections)을 받지 않음 — 판정자 분모 포괄은 재지 않음(0 이 아님)",
                "plan": {"facts_planned": planned, "facts_touched": touched, "touched_share": _r(touched / planned) if planned else None}}  # fmt: skip
    # 다양성
    f1 = f2 = d_in = d_drop = 0
    fm: Counter[str] = Counter()
    acc_all = 0
    for v, row in zip(L.verified, rows, strict=True):
        m = v["meas"]
        fpf = (m.get("respgen.qverify.coverage") or {}).get("forms_per_fact") or {}
        f1 += int(fpf.get("1") or 0)
        f2 += int(fpf.get("2") or 0)
        vc = m.get("respgen.qverify.counts") or {}
        d_in += int(vc.get("in") or 0)
        d_drop += int((vc.get("dropped") or {}).get("dedup") or 0)
        for k, sh in ((m.get("respgen.qverify.chunk_forms") or {}).get("form_mix") or {}).items():
            fm[k] += float(sh) * row["accepted"]
        acc_all += row["accepted"]
    single = (
        L.verified[0]["meas"].get("respgen.qverify.chunk_forms") if len(L.verified) == 1 else None
    )
    diversity = {"forms_per_fact": {"1": f1, "2": f2}, "two_form_share": _r(f2 / (f1 + f2)) if (f1 + f2) else None,
                 "dedup": {"in": d_in, "dropped": d_drop, "share": _r(d_drop / d_in) if d_in else None},
                 "form_mix": {k: _r(x / acc_all) for k, x in sorted(fm.items())} if acc_all else {},
                 "distinct_forms": (single or {}).get("distinct_forms"),
                 "distinct_forms_why": None if single else "샤드가 여럿이면 청크별 꼴 수 분위는 더할 수 없음 — 샤드 measure respgen.qverify.chunk_forms 를 봄"}  # fmt: skip
    # 품질 — 반입(판정자) · qgen 출처 특정 셈
    qual_ins = []
    for inp, d, its in L.inspections:
        qb = d.get("quality_base")
        qual_ins.append({"content_id": inp.content_id, "target_content_id": d.get("target_content_id"), "rule": d.get("rule"),
                         "residual_defect": (((d.get("filter_quality") or {}).get("weighted") or {}).get("valid_view") or {}).get("residual_defect"),
                         "named_codes": d.get("named_codes"),
                         "accepted_layer": _axis_shares(its, lambda it: it.get("layer") == "a"),
                         "quality_base": qb})  # fmt: skip
    ss: dict[str, Counter[str]] = {}
    for v in L.verified:
        for s, y in (
            ((v["cands"]["head"].get("funnel") or {}).get("source_specific") or {}).get("by_source")
            or {}
        ).items():
            for k, n in (y or {}).items():
                if isinstance(n, int):
                    ss.setdefault(s, Counter())[k] += n
    quality = {"inspections": qual_ins, "inspections_why": None if qual_ins else "판정 반입을 받지 않음 — 판정자 품질은 재지 않음(0 이 아님)",
               "source_specific": {s: dict(sorted(c.items())) for s, c in sorted(ss.items())},
               "note": "ⓠ1·ⓠ3 = quality_base(판 2 채택 표본 — 반입이 quality_from base 시트일 때) 또는 accepted_layer(대상 판 통과층) · closed_book_named 하위 코드 A2 는 출처 규칙 몫(보고만)"}  # fmt: skip
    # 원인 재료(문턱 없음 — 양이 범위 밖일 때 사람이 읽음)
    nf = nc = kept = elig_chunks = plan_chunks = 0
    for v in L.verified:
        fu = v["cands"]["head"].get("funnel") or {}
        nf += int(fu.get("facts_no_form") or 0)
        nc += int((fu.get("facts") or {}).get("cand_null") or 0)
        kept += int((fu.get("facts") or {}).get("kept") or 0)
        plan_chunks += sum(
            1
            for s in v["chunk_status"].values()
            if str(s.get("status")) in ("planned", "empty_plan")
        )
    if cov_all:
        elig_chunks = int(cov_all.get("chunks") or 0) - int(cov_all.get("chunks_missing") or 0)
    cause = {
        "status": amount["band_place"],
        "facts_short": {"judge_eligible_per_chunk": _r(cov_all["eligible"] / elig_chunks) if cov_all and elig_chunks else None,
                        "plan_kept_per_chunk": _r(kept / plan_chunks) if plan_chunks else None,
                        "rule": "판독자 출제 가능 사실 수(ⓚ1)가 적고 계획 사실이 그와 비슷하면 「사실이 모자람」"},
        "forms_short": {"one_form_share": _r(f1 / (f1 + f2)) if (f1 + f2) else None, "facts_no_form": nf, "facts_cand_null": nc, "facts_kept": kept,
                        "rule": "forms_per_fact{1} 몫이 크고 facts_no_form · 코드 후보 없는 사실이 많으면 「사실당 꼴 모자람」"},
        "diversity_short": {"two_form_share": diversity["two_form_share"], "distinct_forms": diversity["distinct_forms"], "dedup_share": diversity["dedup"]["share"],
                            "rule": "forms_per_fact{2} · distinct_forms 가 낮거나 dedup 이 크면 「다양성 부족」 → CPT 파생(다른 조건·요소) 도입을 사람에게 제안(D2-1278)"},
        "note": "문턱은 새로 두지 않음(§35.37 ④) — 양 범위 밖일 때 세 재료를 사람이 읽고 원인을 고름",
    }  # fmt: skip
    return {
        "rule": NODERIV_RULE,
        "amount": amount,
        "coverage": coverage,
        "diversity": diversity,
        "quality": quality,
        "cause": cause,
    }


def tally(L: Loaded, p: QgTallyParams) -> dict[str, Any]:
    rows = [shard_row(v, L) for v in L.verified]
    rows_sorted = sorted(rows, key=lambda r: ((r["shard"] or {}).get("index", -1), r["content_id"]))
    cl = _add_cpt_len(rows)
    done = sum(r["chunks"] for r in rows)
    remaining = len(L.list_ids) - done
    gpu = _sum_known([r["gpu_seconds"] for r in rows])
    per_chunk = _div(gpu, done)
    days = (
        None
        if (per_chunk is None or p.gpus is None)
        else round(per_chunk * max(remaining, 0) / (p.gpus * DAY), 3)
    )
    eff = _sum_known([r["effective_accepted"]["value"] for r in rows])
    changes = []
    prev: dict[str, Any] | None = None
    for i, r in enumerate(rows_sorted):
        cur = r["changes"]
        if prev is not None:
            diff = [
                k
                for k in ("serve", "verify_pack", "endpoint")
                if I.canon(cur[k]) != I.canon(prev[k])
            ]
            if diff:
                changes.append({"index": i, "content_id": r["content_id"], "changed": diff})
        prev = cur
    by_src: dict[str, dict[str, int]] = {}
    for v in L.verified:
        for cid in v["chunk_ids"]:
            s = L.list_source.get(
                cid, str((v["chunk_status"].get(cid) or {}).get("source") or "_no_source")
            )
            by_src.setdefault(s, {"chunks": 0})["chunks"] += 1
    for s, n in Counter(L.list_source.values()).items():
        by_src.setdefault(s, {"chunks": 0})["list_chunks"] = n
    for x in by_src.values():
        x.setdefault("list_chunks", 0)
    return {
        "rule": RULE, "scope": p.scope,
        "inputs": [r["content_id"] for r in rows_sorted],
        "list": {"content_id": L.list_inp.content_id if L.list_inp else None, "chunks": len(L.list_ids)},
        "shards": rows_sorted,
        "totals": {"shards": len(rows), "chunks": {"list": len(L.list_ids), "done": done, "remaining": remaining},
                   "generated": _sum_known([r["generated"] for r in rows]), "code_pass": _sum_known([r["code_pass"] for r in rows]),
                   "accepted": sum(r["accepted"] for r in rows), "effective_accepted": eff,
                   "gpu_seconds": gpu, "gpu_seconds_per_chunk": per_chunk, "gpus": p.gpus, "days_left": days,
                   "days_rule": "31B GPU 초 누계 ÷ 다룬 청크 × 남은 청크 ÷ (gpus × 86,400) — 어림(샤드 단가가 섞임) · 누계를 모르면 null",
                   "cpt_len": cl},
        "by_source": dict(sorted(by_src.items())),
        "noderiv": noderiv(rows, L, cl, p.ratio_band, p.band_sources),
        "change_points": changes,
        "inspections": [inp.content_id for inp, _d, _i in L.inspections],
    }  # fmt: skip


def _measure(doc: Mapping[str, Any]) -> dict[str, Any]:
    t = doc["totals"]
    c = t["cpt_len"]
    return {"rule": RULE, "scope": doc["scope"], "shards": t["shards"], "chunks": dict(t["chunks"]), "accepted": t["accepted"],
            "cpt_len": {k: c[k] for k in ("qa_tokens", "src_tokens", "ratio", "ratio_no_evidence", "bins", "shards_not_computable")},
            "gpu_seconds": t["gpu_seconds"], "days_left": t["days_left"], "noderiv_place": doc["noderiv"]["amount"]["band_place"]}  # fmt: skip


def run_qg_tally(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = QgTallyParams.model_validate(raw)
    L, found = load(p, out)
    if L is None:  # pragma: no cover — precheck 가 먼저 막음
        raise F.Fail(found[0].error, found[0].message, findings=found)
    names = {ROLE: None, **(bundle.get("outputs") or {})}
    name = str(names.get(ROLE) or f"{L.verified[0]['inp'].name}-qg-tally")
    body = F.resolved_body(role=ROLE, command=CMD, params=body_params(p), cache_ignore=CACHE_IGNORE)
    parents = [{"role": "verified", "content_id": v["inp"].content_id} for v in L.verified]
    key = F.derivation_key(body, parents)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    doc = tally(L, p)
    meas: dict[str, Any] = dict.fromkeys(list(MEASURES_MEANING.get("names", {})))
    meas["respgen.qg_tally"] = _measure(doc)
    meas.update(
        F.sample_measures(
            prefix="respgen", sample=None, inputs=[], by="검증 산출", memory_rule="streaming", t0=t0
        )
    )
    oc = F.Outcome(
        role=ROLE, type_=TYPE, name=name, body=body, parents=parents, rights=F.rights_min([v["inp"].manifest for v in L.verified]),
        write=lambda d: F.write_json(d / "tally.json", doc), postcheck=lambda d: postcheck_dir(d, Path(out)), key=key,
    )  # fmt: skip
    final = F.commit(out, oc, measures=meas, meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command=CMD,
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def partition_problems(doc: Mapping[str, Any], L: Loaded) -> list[str]:
    """tally.partition(scope = all 만) — 샤드 번호 0..K−1 이 하나씩 · 샤드 청크가 서로 겹치지 않고 합집합 = 목록 청크."""
    out: list[str] = []
    shards = [r.get("shard") for r in doc.get("shards") or []]
    if any(s is None for s in shards):
        out.append(
            "샤드 표지(select.shard)가 없거나 하나로 모이지 않는 검증 산출이 있음 — 샤드 산출만 all 로 묶음"
        )
    else:
        idx = sorted(int(s["index"]) for s in shards)
        k = {int(s["of"]) for s in shards}
        if idx != list(range(len(idx))) or k != {len(idx)}:
            out.append(f"샤드 번호 {idx} 가 0..K−1 하나씩이 아님(of = {sorted(k)})")
    seen: Counter[str] = Counter(c for v in L.verified for c in v["chunk_ids"])
    dup = sorted(c for c, n in seen.items() if n > 1)
    if dup:
        out.append(f"두 샤드에 겹친 청크 {len(dup)}(예 {dup[:3]})")
    lst = set(L.list_ids)
    if set(seen) != lst:
        out.append(
            f"샤드 청크 합집합 ≠ 목록 청크(빠짐 {len(lst - set(seen))} · 목록 밖 {len(set(seen) - lst)})"
        )
    return out


def postcheck_dir(d: Path, out: Path | None) -> list[F.Finding]:
    """qgen_tally — tally.sums(입력을 다시 읽어 같은 표 · 합계 = 샤드 줄 합) · tally.partition(scope all 만)."""
    d = Path(d)
    out = Path(out) if out is not None else d.parents[2]
    f: list[F.Finding] = []
    known = (
        *FILES,
        M.MANIFEST_NAME,
        M.RESOLVED_CONFIG_NAME,
        M.MEASURES_NAME,
        M.LOGS_DIR,
        M.RUN_CONTEXT_NAME,
    )
    extra = sorted(x.name for x in d.iterdir() if x.name not in known)
    if extra:
        f.append(_fail("tally.sums", f"계약 밖 파일 {extra}"))
    try:
        doc = F.read_json(d / "tally.json")
    except (OSError, ValueError) as e:
        return [_fail("tally.sums", f"tally.json 을 읽지 못합니다: {e}")] + F.common_postcheck(
            d, MEASURES
        )
    miss = [
        k
        for k in ("rule", "scope", "inputs", "list", "shards", "totals", "noderiv", "change_points")
        if k not in doc
    ]
    if miss:
        return [_fail("tally.sums", f"tally.json 에 없는 칸 {miss}")] + F.common_postcheck(
            d, MEASURES
        )
    rows = doc["shards"]
    t = doc["totals"]
    if t.get("accepted") != sum(int(r.get("accepted") or 0) for r in rows) or t["chunks"].get(
        "done"
    ) != sum(int(r.get("chunks") or 0) for r in rows):
        f.append(_fail("tally.sums", "합계(채택·다룬 청크)가 샤드 줄 합과 다릅니다"))
    if t["chunks"].get("remaining") != t["chunks"].get("list", 0) - t["chunks"].get("done", 0):
        f.append(_fail("tally.sums", "남은 청크 ≠ 목록 청크 − 다룬 청크"))
    if I.canon(_add_cpt_len(rows)) != I.canon(t.get("cpt_len")):
        f.append(_fail("tally.sums", "cpt_len 합(토큰·칸·원천별)이 샤드 줄 합과 다릅니다"))
    try:
        p = QgTallyParams.model_validate(
            M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        )
        L, lf = load(p, out)
        if L is None:
            f.append(
                _fail(
                    "tally.sums",
                    "입력을 다시 읽지 못합니다: " + "; ".join(x.message for x in lf[:3]),
                )
            )
        else:
            if I.canon(tally(L, p)) != I.canon(doc):
                f.append(_fail("tally.sums", "입력을 다시 읽어 셈한 tally.json 이 산출과 다릅니다"))
            if p.scope == "all":
                for why in partition_problems(doc, L):
                    f.append(_fail("tally.partition", why))
    except (OSError, ValueError, KeyError, M.ManifestError, ValidationError) as e:
        f.append(_fail("tally.sums", f"다시 셈하지 못합니다: {e}"))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_fail("respgen.no_absolute_paths", x))
    return f + F.common_postcheck(d, MEASURES)
