# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803 — 모듈 한 글자 별칭(F·M·I·LK·QP), 읽은 묶음을 L 로
"""명령 `inspect-sheet` · `inspect-import`(respgen.md §35.26 — 구현 회차 R-qg-insp · 규칙 `qg-insp-1` · CPU · 결정적).

- inspect-sheet: qverify 산출(+ SFT 면 qanswer 산출)·그 qv_report·후보 산출·청크·(근거)·지문 목록 → 판정 시트 `qgen_inspect_sheet`
  (`sheet.json` · `key.json`(원 id ↔ 숨긴 번호 — 판정자 묶음 밖) · `inputs/`(숨긴 번호별 보이는 칸) · `sessions/<세션>.md`(판정자 지시서)).
- inspect-import: 판정 시트 + 판정 파일(제어 입력 — 경로·sha) → `qgen_inspection`(`inspection.json` · `items/`(문항 줄 — 글 아님) · `judgements/`(반입한 판정 파일 바이트 사본)).
- 운영 경로(mix·sft·rl·평가)는 두 타입을 받지 않음(§35.26 ① — 받는 역할 없음).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from . import _frame as F
from . import insp as I
from . import insp2 as I2
from . import qvleak as LK
from . import qvprompt as QP
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import COMMAND_FIELDS, InspectImportParams, InspectSheetParams, body_params

CMD_SHEET = "inspect-sheet"
CMD_IMPORT = "inspect-import"
ROLE_SHEET, TYPE_SHEET = "insp_sheet", "qgen_inspect_sheet"
ROLE_INSP, TYPE_INSP = "inspection", "qgen_inspection"
SHEET_FILES = ("sheet.json", "key.json", "inputs", "sessions")
INSP_FILES = ("inspection.json", "items", "judgements")
SHEET_POSTCHECKS = (
    "insp.sheet_shape",
    "insp.blind",
    "insp.sheet_rebuild",
    "respgen.no_absolute_paths",
)
INSP_POSTCHECKS = ("insp.inspection_shape", "insp.metrics_recheck", "respgen.no_absolute_paths")
COMMON_MEASURES = (
    "respgen.wall_seconds",
    "respgen.peak_rss_mb",
    "respgen.sample",
    "respgen.extrapolated_full",
)
SHEET_MEASURES = ("respgen.inspect.sheet", *COMMON_MEASURES)
INSP_MEASURES = ("respgen.inspect.import", *COMMON_MEASURES)
MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
CACHE_IGNORE = ("log_level",)
#: 판정 시트 지시서·보이는 칸에 나오면 안 되는 검증·생성 표지(§35.26 ③ 맹검 — 원 id 등은 문항마다 따로 모음)
BLIND_TOKENS_V1 = (
    "pass_split",
    "verify_missing",
    "report_only:",
    "dedup:",
    "ndb:",
    "blind_split",
    "gpt-oss",
    "qv-1",
    "qg-gen-1",
)


def _fail(item: str, msg: str, err: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, err, msg)


def validate(command: str, raw: Mapping[str, Any]) -> tuple[BaseModel | None, list[F.Finding]]:
    model = InspectSheetParams if command == CMD_SHEET else InspectImportParams
    other = sorted(set(raw) - COMMAND_FIELDS[command])
    if other:
        return None, [
            F.Finding(
                "params.command_fit",
                "param_invalid",
                f"명령 {command} 은 파라미터 {other} 를 받지 않습니다",
            )
        ]
    try:
        return model.model_validate(dict(raw)), []
    except ValidationError as e:
        msgs = "; ".join(
            f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)
        )
        return None, [
            F.Finding(
                "params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {msgs}"
            )
        ]


def _one(out: Path, role: str, ref: Any, want: str, found: list[F.Finding]) -> F.Input | None:
    if ref is None:
        return None
    try:
        return F.load_input(out, role, ref.model_dump(), expect_type=want, consumer_is_sample=False)
    except F.Fail as e:
        found.extend(e.findings)
        return None


# ═════════════════════════════ inspect-sheet ═════════════════════════════


@dataclass
class SheetLoaded:
    p: InspectSheetParams
    target: F.Input
    verify_report: F.Input
    cands: F.Input
    chunks: list[F.Input]
    leak: F.Input
    answers: F.Input | None = None
    evidence: list[F.Input] = field(default_factory=list)
    qv_hdr: dict[str, Any] = field(default_factory=dict)
    qhdr: dict[str, Any] = field(default_factory=dict)
    rep: dict[str, Any] = field(default_factory=dict)
    records: list[dict[str, Any]] = field(default_factory=list)
    outcomes: list[dict[str, Any]] = field(default_factory=list)
    cand_rows: list[dict[str, Any]] = field(default_factory=list)
    ans_rows: list[dict[str, Any]] | None = None
    ans_hdr: dict[str, Any] | None = None


def sheet_load(p: InspectSheetParams, out: Path) -> tuple[SheetLoaded | None, list[F.Finding]]:
    """inputs.manifest · inputs.not_sample · inputs.types — 모든 입력을 한 번에 보고 실패를 모두 모음."""
    f: list[F.Finding] = []
    tgt = _one(out, "target", p.target, "qgen_verified_jsonl", f)
    ans = _one(out, "answers", p.answers, "qgen_sft_jsonl", f)
    rep = _one(out, "verify_report", p.verify_report, "qgen_report", f)
    cands = _one(out, "cands", p.cands, "qgen_candidates", f)
    chunks = [_one(out, f"chunks[{i}]", r, "source_chunks", f) for i, r in enumerate(p.chunks)]
    evid = [
        _one(out, f"evidence[{i}]", r, "clean_text_jsonl", f)
        for i, r in enumerate(p.evidence or [])
    ]
    leak = _one(out, "leak_list", p.leak_list, LK.LEAK_TYPE, f)
    if f or None in (tgt, rep, cands, leak) or None in chunks or None in evid:
        return None, f
    assert tgt and rep and cands and leak
    L = SheetLoaded(p, tgt, rep, cands, [c for c in chunks if c], leak, ans, [e for e in evid if e])
    try:
        L.qv_hdr = F.read_json(tgt.dir / "qverify.json")
        L.records = list(F.iter_shards(tgt.dir / "records"))
        L.rep = F.read_json(rep.dir / "report.json")
        L.outcomes = list(F.iter_shards(rep.dir / "outcomes"))
        L.qhdr = F.read_json(cands.dir / "qgen.json")
        L.cand_rows = list(F.iter_shards(cands.dir / "candidates"))
        if ans is not None:
            L.ans_hdr = F.read_json(ans.dir / "qanswer.json")
            L.ans_rows = list(F.iter_shards(ans.dir / "records"))
    except (OSError, ValueError) as e:
        f.append(
            F.Finding(
                "inputs.types", "input_invalid", f"입력 산출물의 내용 파일을 읽지 못합니다: {e}"
            )
        )
    return (None if f else L), f


def evidence_dirs(L: SheetLoaded, out: Path) -> tuple[list[Path], list[str]]:
    """근거 글 — 파라미터 evidence 가 있으면 그것, 없으면 후보 산출 머리(qgen.json inputs role evidence)를 content_id 로 찾음(qverify 와 같은 길)."""
    if L.evidence:
        return [e.dir for e in L.evidence], []
    dirs, missing = [], []
    for x in L.qhdr.get("inputs") or []:
        if x.get("role") == "evidence":
            d = F.find_artifact(Path(out), str(x["content_id"]))
            (dirs.append(d) if d is not None else missing.append(str(x["content_id"])))
    return dirs, missing


def sheet_link_findings(L: SheetLoaded, out: Path) -> list[F.Finding]:
    """inputs.target_link(같은 qverify 실행의 보고·후보 · SFT 응답의 부모) · inputs.chunks_same · inputs.evidence_found · 지문 목록 셋 · upstream.revoked."""
    f: list[F.Finding] = []

    def bad(msg: str) -> None:
        f.append(F.Finding("inputs.target_link", "input_invalid", msg))

    mode = L.qv_hdr.get("mode")
    if mode not in ("cpt", "sft", "rl"):
        bad(f"qverify 머리 mode = {mode!r} — cpt | sft | rl 이어야 합니다")
    if (L.qv_hdr.get("cands") or {}).get("content_id") != L.cands.content_id:
        bad(
            "target(qverify)의 머리 cands.content_id 가 이 run 의 cands 와 다릅니다 — 그 qverify 가 읽은 후보 산출을 겁니다"
        )
    if (
        L.qv_hdr.get("method") != "blind2"
        or (L.qv_hdr.get("verifier") or {}).get("name") == "teacher_vote"
    ):
        bad(
            "target 이 대조 전용(teacher_vote) 산출입니다 — 검증자 대비 지표는 gpt-oss 검증(blind2) 산출만"
        )
    if (
        L.rep.get("command") != "qverify"
        or L.rep.get("records_content_id") != L.target.content_id
        or L.rep.get("parent_content_id") != L.cands.content_id
    ):
        bad(
            "report 가 target 을 낸 같은 qverify 실행의 qv_report 가 아닙니다(report.json command·records_content_id·parent_content_id)"
        )
    cand = {str(r["id"]): r for r in L.cand_rows}
    live = {i for i, r in cand.items() if r.get("status") == "candidate"}
    acc = {str(o["id"]) for o in L.outcomes if o.get("status") in ("pass", "pass_split")}
    rec_ids = {str(r["id"]) for r in L.records}
    if rec_ids != acc:
        bad(f"qverify 채택 기록 {len(rec_ids)} 과 보고 처분 줄 채택 {len(acc)} 이 다릅니다")
    out_ids = {str(o["id"]) for o in L.outcomes}
    if not out_ids <= live:
        bad(f"보고 처분 줄 id {len(out_ids - live)} 개가 후보 산출의 candidate 가 아닙니다")
    wrong = []
    for r in L.records:
        c = cand.get(str(r["id"]))
        if c is None:
            continue
        want = (
            (QP.cpt_visible(c), QP.cpt_answer(c))
            if mode == "cpt"
            else (QP.user_turn(c), QP.answer_line(c))
        )
        got = (r["messages"][0]["content"], r["messages"][-1]["content"])
        if want != got:
            wrong.append(str(r["id"]))
    if wrong:
        bad(
            f"qverify 기록 {len(wrong)} 개의 턴이 후보에서 다시 지은 글과 다릅니다(예 {wrong[:2]}) — 시트는 후보 칸에서 렌더함"
        )
    if L.answers is not None:
        par = {p["role"]: p["content_id"] for p in L.answers.manifest.get("parents") or []}
        if mode != "sft":
            bad("answers(qanswer)는 SFT 용도에서만 받습니다")
        if par.get("items") != L.target.content_id:
            bad(
                "answers(qanswer)의 부모 items 가 target(qverify)과 다릅니다 — 같은 계보의 응답 산출을 겁니다"
            )
        extra = sorted({str(r["id"]) for r in L.ans_rows or []} - rec_ids)
        if extra:
            bad(f"응답 기록 {len(extra)} 개가 qverify 채택 기록에 없습니다(예 {extra[:2]})")
    want = sorted(
        str(x["content_id"]) for x in L.qhdr.get("inputs") or [] if x.get("role") == "chunks"
    )
    if want != sorted(c.content_id for c in L.chunks):
        f.append(F.Finding("inputs.chunks_same", "input_invalid",
                           f"후보 산출 머리의 청크 입력 {len(want)}개와 이 run 의 chunks {len(L.chunks)}개가 다릅니다 — qgen 에 준 청크 산출을 그대로 겁니다"))  # fmt: skip
    if any(r.get("evidence_attached") for r in L.cand_rows):
        if L.evidence:
            ev_want = sorted(
                str(x["content_id"])
                for x in L.qhdr.get("inputs") or []
                if x.get("role") == "evidence"
            )
            if ev_want != sorted(e.content_id for e in L.evidence):
                f.append(
                    F.Finding(
                        "inputs.evidence_found",
                        "input_invalid",
                        "evidence 가 후보 산출 머리의 근거 입력과 다릅니다 — 같은 근거 산출을 겁니다",
                    )
                )
        else:
            _d, miss = evidence_dirs(L, out)
            if miss:
                f.append(F.Finding("inputs.evidence_found", "input_invalid",
                                   f"후보 산출 머리가 가리키는 근거 입력 {len(miss)}개를 출력 루트에서 찾지 못합니다(예 {miss[0]}) — evidence 를 겁니다"))  # fmt: skip
    _lst, lf = LK.load_leak_list(L.leak)
    f += lf
    why = LK.rule_problem()
    if why:
        f.append(F.Finding("inputs.leak_rule", "input_invalid", why))
    cids = [
        x.content_id
        for x in (L.target, L.answers, L.verify_report, L.cands, *L.chunks, *L.evidence, L.leak)
        if x
    ]
    for why in F.revoked_problems(Path(out), cids):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    return f


def sheet_precheck(raw: Mapping[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(CMD_SHEET, raw)
    if p is None:
        return f
    assert isinstance(p, InspectSheetParams)
    L, lf = sheet_load(p, out)
    f += lf
    if L is not None:
        f += sheet_link_findings(L, out)
    why = F.output_writable_problem(out)
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def sheet_inputs(
    L: SheetLoaded, out: Path, chunk_source: dict[str, str] | None = None
) -> I.SheetInputs:
    want = {str(r["unit"]["chunk_id"]) for r in L.cand_rows}
    if L.p.v2:  # 판 2 청크 층 ⓚ — 후보가 없는 청크(0건 청크)도 판독 대상(§35.26 ②′ — 후보 산출 머리 chunk_status 의 청크 전수)
        want |= set(L.qhdr.get("chunk_status") or {})
    chunks: dict[str, str] = {}
    for c in L.chunks:
        for r in F.iter_shards(c.dir / "documents"):
            if str(r["id"]) in want and str(r["id"]) not in chunks:
                chunks[str(r["id"])] = str(r["text"])
                if chunk_source is not None:
                    chunk_source[str(r["id"])] = str(r.get("source") or "_no_source")
    ev_want = {str(a["doc_id"]) for r in L.cand_rows for a in r.get("evidence_attached") or []}
    evidence: dict[str, str] = {}
    if ev_want:
        for d in evidence_dirs(L, out)[0]:
            for r in F.iter_shards(d / "documents"):
                if r.get("id") in ev_want and r["id"] not in evidence:
                    evidence[str(r["id"])] = str(r.get("text") or "")
    lst = LK.load_leak_list(L.leak)[0]
    fac = LK.rule_factory()
    assert lst is not None and fac is not None
    rule = fac(lst)
    head = {
        "target_content_id": L.target.content_id,
        "answers_content_id": L.answers.content_id if L.answers is not None else None,
        "report_content_id": L.verify_report.content_id,
        "cands_content_id": L.cands.content_id,
        "leak": {"list_content_id": L.leak.content_id, "rule": rule.name},
    }
    p = L.p
    return I.SheetInputs(
        mode=str(L.qv_hdr["mode"]), seed=p.insp_seed, accepted_share=p.accepted_share, dropped_share=p.dropped_share,
        min_per_stratum=p.min_per_stratum, repeat_share=p.repeat_share, strata_by=p.strata_by,
        records=L.records, outcomes=L.outcomes, cands=L.cand_rows, chunks=chunks, evidence=evidence, answers=L.ans_rows,
        leak_hit=rule.hit, compare_text=LK.compare_text, head=head,
    )  # fmt: skip


def build_any(L: SheetLoaded, out: Path) -> dict[str, Any]:
    """판정 시트 — 판 1(insp.build_sheet — 바이트 그대로) 또는 판 2(insp2.build_sheet — axes_rule = qg-insp-2)."""
    if not L.p.v2:
        return I.build_sheet(sheet_inputs(L, out))
    src: dict[str, str] = {}
    S = sheet_inputs(L, out, src)
    return I2.build_sheet(S, L.qhdr.get("chunk_status"), src)


def write_sheet(d: Path, built: Mapping[str, Any]) -> None:
    F.write_json(d / "sheet.json", built["sheet"])
    F.write_json(d / "key.json", built["key"])
    F.write_sharded(d / "inputs", list(built["inputs"]))
    sd = d / "sessions"
    sd.mkdir(parents=True, exist_ok=True)
    for name, text in sorted(built["sessions"].items()):
        (sd / f"{name}.md").write_text(text, encoding="utf-8")


def sheet_parents(p: InspectSheetParams) -> list[dict[str, str]]:
    xs = (
        [("target", p.target)]
        + ([("answers", p.answers)] if p.answers else [])
        + [("verify_report", p.verify_report), ("cands", p.cands)]
    )
    xs += [("chunks", c) for c in p.chunks]
    return [{"role": r, "content_id": x.content_id} for r, x in xs]


def _body(command: str, role: str, p: BaseModel) -> dict[str, Any]:
    return F.resolved_body(
        role=role, command=command, params=body_params(p), cache_ignore=CACHE_IGNORE
    )


def _measures(own: Mapping[str, Any], t0: float) -> dict[str, Any]:
    meas: dict[str, Any] = dict.fromkeys(MEASURE_NAMES)
    meas.update(own)
    meas.update(
        F.sample_measures(
            prefix="respgen", sample=None, inputs=[], by="문항", memory_rule="streaming", t0=t0
        )
    )
    return meas


def run_inspect_sheet(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = InspectSheetParams.model_validate(raw)
    L, found = sheet_load(p, out)
    if L is None:  # pragma: no cover — precheck 가 먼저 막음
        raise F.Fail(found[0].error, found[0].message, findings=found)
    names = {ROLE_SHEET: None, **(bundle.get("outputs") or {})}
    name = str(names.get(ROLE_SHEET) or f"{L.target.name}-insp-sheet")
    body = _body(CMD_SHEET, ROLE_SHEET, p)
    parents = sheet_parents(p)
    key = F.derivation_key(body, parents)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE_SHEET: hit.relative_to(out).as_posix(), "cached": {ROLE_SHEET: True}}
    built = build_any(L, out)
    sh = built["sheet"]
    own = {"respgen.inspect.sheet": {"rule": sh["rule"], "mode": sh["mode"], "counts": sh["counts"], "not_sampled": sh["not_sampled"],
                                     "strata": {k: {x: v[x] for x in ("layer", "population", "drawn", "confusion")} for k, v in sh["strata"].items()}}}  # fmt: skip
    oc = F.Outcome(
        role=ROLE_SHEET, type_=TYPE_SHEET, name=name, body=body, parents=parents,
        rights=F.rights_min([L.target.manifest, L.cands.manifest, *[c.manifest for c in L.chunks]]),
        write=lambda d: write_sheet(d, built), postcheck=lambda d: sheet_postcheck_dir(d, Path(out)), key=key,
    )  # fmt: skip
    final = F.commit(out, oc, measures=_measures(own, t0), meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command=CMD_SHEET,
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {ROLE_SHEET: final.relative_to(out).as_posix(), "cached": {ROLE_SHEET: False}}


def _read_sheet(d: Path) -> dict[str, Any]:
    return {
        "sheet": F.read_json(d / "sheet.json"),
        "key": F.read_json(d / "key.json"),
        "inputs": list(F.iter_shards(d / "inputs")),
        "sessions": {
            x.stem: x.read_text(encoding="utf-8") for x in sorted((d / "sessions").glob("*.md"))
        },
    }


def sheet_postcheck_dir(d: Path, out: Path | None) -> list[F.Finding]:
    """qgen_inspect_sheet 사후 검사 — insp.sheet_shape · insp.blind(맹검 — 지시서·보이는 칸에 원 id·검증·생성 표지 없음) · insp.sheet_rebuild(입력에서 다시 지은 바이트와 같음)."""
    d = Path(d)
    out = Path(out) if out is not None else d.parents[2]
    f: list[F.Finding] = []
    known = (
        *SHEET_FILES,
        M.MANIFEST_NAME,
        M.RESOLVED_CONFIG_NAME,
        M.MEASURES_NAME,
        M.LOGS_DIR,
        M.RUN_CONTEXT_NAME,
    )
    extra = sorted(x.name for x in d.iterdir() if x.name not in known)
    if extra:
        f.append(_fail("insp.sheet_shape", f"계약 밖 파일 {extra}"))
    try:
        got = _read_sheet(d)
    except (OSError, ValueError) as e:
        return [_fail("insp.sheet_shape", f"내용 파일을 읽지 못합니다: {e}")] + F.common_postcheck(
            d, SHEET_MEASURES
        )
    sh, key = got["sheet"], got["key"]
    f += sheet_shape(sh, key, got["inputs"], got["sessions"])
    try:
        p = InspectSheetParams.model_validate(
            M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        )
        L, lf = sheet_load(p, out)
        if L is None:
            f.append(
                _fail(
                    "insp.sheet_rebuild",
                    f"입력을 다시 읽지 못합니다: {[x.message for x in lf][:2]}",
                )
            )
        else:
            f += blind_findings(L, got)
            again = build_any(L, out)
            for k in ("sheet", "key", "inputs", "sessions"):
                if I.canon(again[k]) != I.canon(got[k]):
                    f.append(
                        _fail("insp.sheet_rebuild", f"입력에서 다시 지은 {k} 가 산출과 다릅니다")
                    )
    except (OSError, ValueError, M.ManifestError, ValidationError) as e:
        f.append(_fail("insp.sheet_rebuild", f"resolved_config 의 파라미터를 읽지 못합니다: {e}"))
    return f + F.common_postcheck(d, SHEET_MEASURES) + _paths(d, out)


def sheet_shape(
    sh: Mapping[str, Any],
    key: Mapping[str, Any],
    inputs: Sequence[Mapping[str, Any]],
    sessions: Mapping[str, str],
) -> list[F.Finding]:
    f: list[F.Finding] = []

    def bad(msg: str) -> None:
        f.append(_fail("insp.sheet_shape", msg))

    need = (
        "rule",
        "mode",
        "params",
        "axes",
        "strata",
        "not_sampled",
        "items",
        "sessions",
        "counts",
        "schema_sha256",
        "sessions_sha256",
    )
    miss = [k for k in need if k not in sh]
    if miss:
        bad(f"sheet.json 에 없는 칸 {miss}")
        return f
    iids = [x["insp_id"] for x in sh["items"]]
    if (
        len(set(iids)) != len(iids)
        or {x["insp_id"] for x in key.get("items") or []} != set(iids)
        or {x["insp_id"] for x in inputs} != set(iids)
    ):
        bad("숨긴 번호가 sheet·key·inputs 사이에서 다르거나 겹칩니다")
    if any("id" in x for x in sh["items"]):
        bad("sheet.json 항목에 원 id 가 있습니다 — 원 id 는 key.json 에만")
    firsts: dict[str, str] = {}
    reps: dict[str, str] = {}
    for s in sh["sessions"]:
        if len(s["items"]) > I.SESSION_MAX_V1:
            bad(f"세션 {s['session']} 문항 {len(s['items'])} > {I.SESSION_MAX_V1}")
        tgt = firsts if s["read"] == "first" else reps
        for i in s["items"]:
            if i in tgt:
                bad(f"숨긴 번호 {i} 의 {s['read']} 판독이 두 세션에 있습니다")
            tgt[i] = s["session"]
        if s["session"] not in sessions:
            bad(f"세션 {s['session']} 의 지시서 sessions/{s['session']}.md 가 없습니다")
    if set(firsts) != set(iids):
        bad("표본마다 첫 판독이 정확히 한 번이어야 합니다")
    same = sorted(i for i in reps if firsts.get(i) == reps[i])
    if same:
        bad(f"반복 판독이 첫 판독과 같은 세션입니다 {same[:3]}")
    if set(sessions) != {s["session"] for s in sh["sessions"]}:
        bad("sessions/ 의 지시서가 sheet.json 의 세션 목록과 다릅니다")
    if {k: I.sha(v) for k, v in sessions.items()} != sh["sessions_sha256"]:
        bad("지시서 sha256 이 sheet.json 의 sessions_sha256 과 다릅니다")
    for sk, st in sh["strata"].items():
        n = sum(1 for x in sh["items"] if x["stratum"] == sk)
        if n != st["drawn"] or st["drawn"] > st["population"]:
            bad(
                f"층 {sk}: 추출 수 {st['drawn']}·모집단 {st['population']}·실제 표본 {n} 이 맞지 않습니다"
            )
    return f


def blind_findings(L: SheetLoaded, got: Mapping[str, Any]) -> list[F.Finding]:
    """insp.blind — 판정자에게 가는 글(지시서·보이는 칸)에 원 id·자리 id·청크 id·사실 id·생성 모델·검증자 이름·처분·사유·꼬리표가 없음."""
    toks: set[str] = set(BLIND_TOKENS_V1)
    cand = {str(r["id"]): r for r in L.cand_rows}
    for k in got["key"]["items"]:
        for kid in (
            [k["id"]] if "id" in k else list(k.get("ids") or [])
        ):  # 판 2 쌍 = ids 둘 · 청크 = 청크 id
            c = cand.get(str(kid)) or {}
            toks |= {
                str(kid),
                str(c.get("slot_id") or kid),
                str((c.get("unit") or {}).get("chunk_id") or kid),
                str(c.get("fact_id") or kid),
            }
            toks |= {str(t) for t in c.get("tags") or []}
        for kid in k.get("items") or []:  # 판 2 청크 — 대응 세션에 보인 채택 문항의 원 id
            toks.add(str(kid))
    gen = L.qhdr.get("generator") or {}
    toks |= {str(gen.get(x)) for x in ("name", "repo") if gen.get(x)}
    ver = L.qv_hdr.get("verifier") or {}
    toks |= {str(ver.get(x)) for x in ("name", "served_model") if ver.get(x)}
    toks |= {str(o.get("reason")) for o in L.outcomes if o.get("reason")}
    toks |= {str(r.get("reason")) for r in L.cand_rows if r.get("reason")}
    toks = {t for t in toks if len(t) >= 4}
    texts = list(got["sessions"].values()) + [I.canon(r) for r in got["inputs"]]
    hits = sorted({t for t in toks for x in texts if t in x})
    return (
        [_fail("insp.blind", f"판정자에게 가는 글에 가려야 할 표지가 있습니다 {hits[:5]}")]
        if hits
        else []
    )


# ═════════════════════════════ inspect-import ═════════════════════════════


@dataclass
class ImportLoaded:
    p: InspectImportParams
    sheet: F.Input
    got: dict[str, Any]
    files: list[tuple[str, str, bytes]]  # (경로, sha256, 바이트)


def _sha_of(b: bytes) -> str:
    import hashlib  # noqa: PLC0415

    return hashlib.sha256(b).hexdigest()


def import_load(
    p: InspectImportParams, out: Path, base: Path | None = None
) -> tuple[ImportLoaded | None, list[F.Finding]]:
    f: list[F.Finding] = []
    sh = _one(out, "sheet", p.sheet, TYPE_SHEET, f)
    files: list[tuple[str, str, bytes]] = []
    root = Path.cwd() if base is None else base
    for jf in p.judgements:
        want = jf.sha256.split(":")[-1]
        fp = root / jf.path
        try:
            b = fp.read_bytes()
        except OSError as e:
            f.append(
                F.Finding(
                    "insp.files_found",
                    "input_invalid",
                    f"판정 파일 {jf.path} 을 읽지 못합니다: {e}",
                )
            )
            continue
        if _sha_of(b) != want:
            f.append(
                F.Finding(
                    "insp.files_found",
                    "input_invalid",
                    f"판정 파일 {jf.path} 의 sha256 {_sha_of(b)[:12]} ≠ 파라미터 {want[:12]} — 설정의 sha 를 새 파일에 맞춤",
                )
            )
            continue
        files.append((jf.path, want, b))
    names = [x[0] for x in files]
    if len(set(names)) != len(names):
        f.append(F.Finding("insp.files_found", "input_invalid", "같은 판정 파일이 두 번 있습니다"))
    if sh is None:
        return None, f
    try:
        got = _read_sheet(sh.dir)
    except (OSError, ValueError) as e:
        return None, [
            *f,
            F.Finding(
                "inputs.types", "input_invalid", f"판정 시트의 내용 파일을 읽지 못합니다: {e}"
            ),
        ]
    # 시작 전 전수 조사(D2-0048) — 읽힌 파일만으로도 묶음을 돌려 나머지 검사(형식·배정·축)를 이어 함. 실행은 실패가 하나라도 있으면 멈춤
    return ImportLoaded(p, sh, got, files), f


def parse_files(L: ImportLoaded) -> tuple[list[tuple[str, dict[str, Any]]], list[F.Finding]]:
    docs: list[tuple[str, dict[str, Any]]] = []
    f: list[F.Finding] = []
    for path, _sha, b in L.files:
        try:
            docs.append((path, I.parse_file(b.decode("utf-8"))))
        except UnicodeDecodeError as e:
            f.append(
                F.Finding(
                    "insp.files_parse",
                    "input_invalid",
                    f"판정 파일 {path}: UTF-8 이 아닙니다 — {e}",
                )
            )
        except I.JudgementError as e:
            f.append(
                F.Finding(
                    e.item,
                    "input_invalid",
                    f"판정 파일 {path}: {e} — 그 세션을 다시 돌리거나 목록에서 빼면(그 세션 = 미검토) 받습니다",
                )
            )
    return docs, f


def import_precheck(raw: Mapping[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(CMD_IMPORT, raw)
    if p is None:
        return f
    assert isinstance(p, InspectImportParams)
    L, lf = import_load(p, out)
    f += lf
    if L is not None:
        docs, pf = parse_files(L)
        f += pf
        rule = L.got["sheet"].get("rule")
        if (rule == I2.RULE) != p.v2:
            f.append(F.Finding("insp.rule_match", "input_invalid",
                               f"판정 시트 규칙 {rule} 과 반입 axes_rule {p.axes_rule or 'qg-insp-1'} 이 다릅니다 — 시트와 같은 판으로 반입합니다(§35.29 ②)"))  # fmt: skip
        for why in (I2.admit if rule == I2.RULE else I.admit)(docs, L.got["sheet"]):
            item = why[1 : why.index("]")]
            f.append(F.Finding(item, "input_invalid", why[why.index("]") + 2 :]))
        for why in F.revoked_problems(Path(out), [L.sheet.content_id]):
            f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.output_writable_problem(out)
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def build_inspection(
    p: InspectImportParams,
    sheet_cid: str,
    got: Mapping[str, Any],
    files: Sequence[tuple[str, str, bytes]],
) -> dict[str, Any]:
    """→ {doc(inspection.json), items(문항 줄 — 글 아님), copies{파일 이름: 바이트}}. 순수 — 같은 입력이면 같은 바이트.
    판 2 시트(rule qg-insp-2)는 insp2.build_inspection(판 1 칸 + 판 2 칸)."""
    if got["sheet"].get("rule") == I2.RULE:
        return I2.build_inspection(p.judge.model_dump(mode="json"), sheet_cid, got, files)
    sh, key = got["sheet"], got["key"]
    shown = {r["insp_id"]: r for r in got["inputs"]}
    kitem = {k["insp_id"]: k for k in key["items"]}
    sess = {s["session"]: s for s in sh["sessions"]}
    reads: dict[tuple[str, str], dict[str, Any]] = {}
    where: dict[tuple[str, str], str] = {}
    flist = []
    copies: dict[str, bytes] = {}
    for path, sha, b in files:
        doc = I.parse_file(b.decode("utf-8"))
        sid, read = I.file_session(doc)
        kind = str(sess[sid]["kind"])
        judged, ro = I.axes_for(str(sh["mode"]), kind)
        for it in doc["items"]:
            iid = str(it["insp_id"])
            reads[(iid, read)] = I.judge_item(it, judged, ro, shown[iid])
            where[(iid, read)] = sid
        cname = f"{sid}.json"
        copies[cname] = b
        flist.append(
            {
                "name": path,
                "copy": f"judgements/{cname}",
                "sha256": sha,
                "session": sid,
                "read": read,
                "items": len(doc["items"]),
            }
        )
    met = I.metrics(sh, key, reads)
    items = []
    for s in sh["sessions"]:
        for iid in s["items"]:
            k = kitem[iid]
            r = reads.get((iid, s["read"]))
            row: dict[str, Any] = {"insp_id": iid, "id": k["id"], "kind": k["kind"], "layer": k["layer"], "stratum": k["stratum"],
                                   "session": s["session"], "read": s["read"], "status": "judged" if r else "unreviewed"}  # fmt: skip
            if r:
                row["result"] = r["result"]
                row["axes"] = r["axes"]
                row["reason"] = r["reason"]
            items.append(row)
    items.sort(key=lambda x: (x["insp_id"], x["read"]))
    doc = {
        "rule": I.RULE,
        "grade": "UNDECIDED",
        "grade_why": "판정 품질 미정 — 자기 일치·심은 결함 탐지를 재기 전에는 사람 판단을 대신하지 않음(§35.26 ①) · 운영 경로는 이 산출을 읽지 않음",
        "mode": sh["mode"],
        "sheet_content_id": sheet_cid,
        "target_content_id": sh.get("target_content_id"),
        "answers_content_id": sh.get("answers_content_id"),
        "judge": p.judge.model_dump(mode="json"),
        "files": sorted(flist, key=lambda x: (x["session"], x["name"])),
        **met,
    }
    return {"doc": doc, "items": items, "copies": copies}


def write_inspection(d: Path, built: Mapping[str, Any]) -> None:
    F.write_json(d / "inspection.json", built["doc"])
    F.write_sharded(d / "items", list(built["items"]))
    jd = d / "judgements"
    jd.mkdir(parents=True, exist_ok=True)
    for name, b in sorted(built["copies"].items()):
        (jd / name).write_bytes(b)


def run_inspect_import(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = InspectImportParams.model_validate(raw)
    L, found = import_load(p, out)
    if L is None or found:  # pragma: no cover — precheck 가 먼저 막음
        raise F.Fail(found[0].error, found[0].message, findings=found)
    names = {ROLE_INSP: None, **(bundle.get("outputs") or {})}
    name = str(names.get(ROLE_INSP) or f"{L.sheet.name}-inspection")
    body = _body(CMD_IMPORT, ROLE_INSP, p)
    parents = [{"role": "sheet", "content_id": L.sheet.content_id}]
    key = F.derivation_key(body, parents)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE_INSP: hit.relative_to(out).as_posix(), "cached": {ROLE_INSP: True}}
    built = build_inspection(p, L.sheet.content_id, L.got, L.files)
    doc = built["doc"]
    if doc["rule"] == I2.RULE:  # 판 2 칸 요약(§35.26 ⑥ 〔CR9〕)
        own_v2 = {
            k: doc.get(k)
            for k in (
                "lang_codes",
                "named_codes",
                "easy_codes",
                "question_determinate",
                "pairs",
                "coverage",
                "probes",
                "sessions",
                "map_reread",
            )
        }
    else:
        own_v2 = {}
    vs = doc["vs_verifier"]
    own = {"respgen.inspect.import": {
        "rule": I.RULE, "grade": doc["grade"], "files": len(doc["files"]), "counts": doc["counts"], "overall": doc["overall"],
        "self_agreement": doc["self_agreement"]["overall"],
        "vs_verifier": {k: {x: vs[k][x] for x in ("n", "precision", "recall", "kappa", "over_pass", "over_hold")} for k in ("weighted", "sample")},
        **own_v2,
    }}  # fmt: skip
    oc = F.Outcome(
        role=ROLE_INSP, type_=TYPE_INSP, name=name, body=body, parents=parents, rights=F.rights_min([L.sheet.manifest]),
        write=lambda d: write_inspection(d, built), postcheck=lambda d: inspection_postcheck_dir(d, Path(out)), key=key,
    )  # fmt: skip
    final = F.commit(out, oc, measures=_measures(own, t0), meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command=CMD_IMPORT,
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {ROLE_INSP: final.relative_to(out).as_posix(), "cached": {ROLE_INSP: False}}


def inspection_postcheck_dir(d: Path, out: Path | None) -> list[F.Finding]:
    """qgen_inspection 사후 검사 — insp.inspection_shape · insp.metrics_recheck(반입 사본 바이트 sha = 머리 files · 시트 + 사본으로 다시 셈 = 산출)."""
    d = Path(d)
    out = Path(out) if out is not None else d.parents[2]
    f: list[F.Finding] = []
    known = (
        *INSP_FILES,
        M.MANIFEST_NAME,
        M.RESOLVED_CONFIG_NAME,
        M.MEASURES_NAME,
        M.LOGS_DIR,
        M.RUN_CONTEXT_NAME,
    )
    extra = sorted(x.name for x in d.iterdir() if x.name not in known)
    if extra:
        f.append(_fail("insp.inspection_shape", f"계약 밖 파일 {extra}"))
    try:
        doc = F.read_json(d / "inspection.json")
        items = list(F.iter_shards(d / "items"))
        copies = {x.name: x.read_bytes() for x in sorted((d / "judgements").glob("*.json"))}
    except (OSError, ValueError) as e:
        return [
            _fail("insp.inspection_shape", f"내용 파일을 읽지 못합니다: {e}")
        ] + F.common_postcheck(d, INSP_MEASURES)
    need = ("rule", "grade", "sheet_content_id", "target_content_id", "judge", "files", "counts", "by_axis", "overall", "self_agreement", "vs_verifier",
            "gen_filter", "non_quality", "qanswer_quality", "axis_skew", "interpretation")  # fmt: skip
    if (
        doc.get("rule") == I2.RULE
    ):  # 판 2 반입이 더하는 칸(§35.26 ⑥ 〔CR9〕 — 판 1 칸 이름·뜻 그대로)
        need = (
            *need,
            "lang_codes",
            "named_codes",
            "easy_codes",
            "question_determinate",
            "pairs",
            "coverage",
            "probes",
            "sessions",
            "map_reread",
        )
    miss = [k for k in need if k not in doc]
    if miss:
        f.append(_fail("insp.inspection_shape", f"inspection.json 에 없는 칸 {miss}"))
        return f + F.common_postcheck(d, INSP_MEASURES)
    if doc["grade"] != "UNDECIDED":
        f.append(_fail("insp.inspection_shape", "판정 품질 등급은 UNDECIDED 여야 합니다(§35.26 ①)"))
    for r in items:
        for c in (r.get("axes") or {}).values():
            if set(c) != {"label", "missing", "quote_at"}:
                f.append(
                    _fail(
                        "insp.inspection_shape",
                        f"문항 줄 {r.get('insp_id')} 의 축 칸이 {{label, missing, quote_at}} 이 아닙니다(인용 글을 싣지 않음)",
                    )
                )
                break
    try:
        p = InspectImportParams.model_validate(
            M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        )
        sd = F.art_dir(out, p.sheet.path)
        got = _read_sheet(sd)
        by_sha = {_sha_of(b): (n, b) for n, b in copies.items()}
        files = []
        for jf in p.judgements:
            want = jf.sha256.split(":")[-1]
            if want not in by_sha:
                f.append(
                    _fail(
                        "insp.metrics_recheck",
                        f"판정 파일 {jf.path} 의 반입 사본(sha {want[:12]})이 judgements/ 에 없습니다",
                    )
                )
                continue
            files.append((jf.path, want, by_sha[want][1]))
        if len(copies) != len(p.judgements):
            f.append(
                _fail(
                    "insp.metrics_recheck",
                    f"반입 사본 {len(copies)} 개 ≠ 파라미터 판정 파일 {len(p.judgements)} 개",
                )
            )
        again = build_inspection(p, str(M.read_manifest(sd)["content_id"]), got, files)
        if I.canon(again["doc"]) != I.canon(doc):
            diff = sorted(k for k in doc if I.canon(doc.get(k)) != I.canon(again["doc"].get(k)))
            f.append(
                _fail(
                    "insp.metrics_recheck",
                    f"시트·반입 사본으로 다시 셈한 inspection.json 이 산출과 다릅니다(칸 {diff})",
                )
            )
        if I.canon(again["items"]) != I.canon(items):
            f.append(_fail("insp.metrics_recheck", "다시 지은 문항 줄이 산출과 다릅니다"))
    except (OSError, ValueError, KeyError, M.ManifestError, ValidationError, I.JudgementError) as e:
        f.append(_fail("insp.metrics_recheck", f"다시 셈하지 못합니다: {e}"))
    return f + F.common_postcheck(d, INSP_MEASURES) + _paths(d, out)


def _paths(d: Path, out: Path) -> list[F.Finding]:
    bad = F.no_absolute_paths_problems(d, out)
    return [_fail("respgen.no_absolute_paths", "; ".join(bad[:3]))] if bad else []


def precheck(command: str, raw: Mapping[str, Any], out: Path) -> list[F.Finding]:
    return sheet_precheck(raw, out) if command == CMD_SHEET else import_precheck(raw, out)
