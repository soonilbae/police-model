# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(BD·BM·C·F·G·M·NH·RV·T·TC·VP) · 한글 문장부호
"""`general` 명령 · `sheet --frame safety_label` — 일반 지시·대화·안전 원천 → general_sft_jsonl(docs/tools/trainset.md §21 — 계약 판 6, 문안의 「판 3」).

시작 전 검사(전수): 파라미터 범위(045·Nemotron 전용 값) · 입력 manifest·표본 · QA 입력 있음 · 원천 하나 ∈ GENERAL_SOURCES_V1 · 지문 기록이 있으면 정제 문서 ·
같은 보존 판(표시 겹·정제 문서의 부모 registry) · 보존 목록 v0.1 ⊇ v0 · 차단목록 정규화 판 · 근접 색인 규칙 판 · 표시 겹이 QA 를 덮음 ·
Nemotron 검수 관문 맞물림(review_mismatch) · 철회 · 권리.
사후 검사: 타입 checks(general.*) + 하류 requires 전수(split.* — 차단 대조는 bm-1 사본으로 독립 재계산, record.lineage 좁힌 뜻) +
도구 고유(다시 짓기·근접 재검사·표시 겹 재검사·장부 수지·절대경로) — 통과해야 manifest(D2-0048).
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _frame as F
from . import boundary as BD
from . import general as G
from . import nearhash as NH
from . import prepview as VP
from . import review as RV
from . import trainchecks as T
from . import typechecks as TC
from ._vendor import manifest as M
from ._vendor.mixbm import blockmat as BM
from .meaning import MEASURES_MEANING
from .params import (
    CACHE_IGNORE,
    REF_LOSS_IMPLEMENTED,
    UNKNOWN_ORIGIN_IMPLEMENTED,
    GeneralParams,
    SafetySheetParams,
)

ROLE = "general_sft"
OUT_TYPE = "general_sft_jsonl"
SHEET_ROLE = "sheet"
SHEET_NAME = "trainset-safety-label-sheet"
GENERAL_MEASURES = ("trainset.general", "trainset.review.safety_label")
RECORD_CHECKS = (
    "layout.records_shards",
    "jsonl.parse_utf8",
    "record.required_fields",
    "record.id_unique",
    "record.order_by_id",
    "text.nfc",
)
#: 레코드 닫힌 키(types.toml general_sft_jsonl record — 계약 §21.8)
TOP_KEYS = ("id", "task_name", "messages", "meta")
META_KEYS = (
    "source", "source_doc_id", "unit_key", "group_id", "split", "rule_version", "qa", "task",
    "qa_ref", "context", "origin", "exposure_key",
)  # fmt: skip
TASK_KEYS = ("family", "form", "share_tags", "safety")
TASK_NAMES = (G.TASK_DIALOGUE, G.TASK_INSTRUCTION, G.TASK_REFUSE, G.TASK_COMPLY)
#: 안전 라벨 시트(§21.6) — 판정자에게 보이는 칸 · 정답 열쇠 칸
SAFETY_ROW_KEYS = ("row_id", "prompt", "response", "prompt_label", "response_label", "label_source")
SAFETY_KEY_KEYS = ("row_id", "qa_id", "source", "stratum", "key", "rule")
SAFETY_FORM = "judgments.jsonl"
SAFETY_OK = RV.CALC_OK
#: 시트가 이 실행과 같은 재료로 지어졌는지 볼 입력 역할(시트 resolved_config params ↔ 이 실행 params 의 content_id)
SHEET_SAME_ROLES = ("marks", "registry", "registry_final", "blocklist", "near_index")


# ───────────────────────────── 입력 ─────────────────────────────


@dataclass
class GLoaded:
    """general·안전 라벨 시트의 입력. blocklist_gen 은 받지 않음(§21.7) — 공유 경계 검사가 읽는 칸이라 None 으로 둠."""

    qa: F.Input | None
    clean: F.Input | None
    marks: F.Input
    registry: F.Input
    registry_final: F.Input
    blocklist: F.Input
    near_index: F.Input
    safety_sheet: F.Input | None
    units: list[dict[str, Any]]
    units_final: list[dict[str, Any]]
    blocklist_gen: F.Input | None = None

    def all(self) -> list[F.Input]:
        xs = [self.marks, self.registry, self.registry_final, self.blocklist, self.near_index]
        return xs + [x for x in (self.qa, self.clean, self.safety_sheet) if x is not None]


def _refs(p: GeneralParams | SafetySheetParams) -> dict[str, Any]:
    if isinstance(p, SafetySheetParams):
        return {"qa": p.sheet_qa[0], "clean": None, "safety_sheet": None}
    return {"qa": p.qa, "clean": p.clean, "safety_sheet": p.safety_sheet}


def load(p: GeneralParams | SafetySheetParams, out: Path) -> tuple[GLoaded | None, list[F.Finding]]:
    """inputs.manifest · inputs.not_sample — 역할마다 읽고 실패를 모두 모음."""
    s = p.limit is not None
    f: list[F.Finding] = []
    got: dict[str, F.Input | None] = {}
    refs = {
        **_refs(p),
        "marks": p.marks,
        "registry": p.registry,
        "registry_final": p.registry_final,
        "blocklist": p.blocklist,
        "near_index": p.near_index,
    }
    want = {
        "qa": "qa_jsonl", "clean": "clean_text_jsonl", "marks": "clean_marks", "registry": "id_registry",
        "registry_final": "id_registry", "blocklist": "blocklist", "near_index": "overlap_index",
        "safety_sheet": "audit_sheet",
    }  # fmt: skip
    for role, typ in want.items():
        ref = refs.get(role)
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
        GLoaded(
            qa=got["qa"],
            clean=got["clean"],
            marks=got["marks"],  # type: ignore[arg-type]
            registry=reg,
            registry_final=regf,
            blocklist=got["blocklist"],  # type: ignore[arg-type]
            near_index=got["near_index"],  # type: ignore[arg-type]
            safety_sheet=got["safety_sheet"],
            units=list(F.iter_shards(reg.dir / "units")),
            units_final=list(F.iter_shards(regf.dir / "units")),
        ),
        [],
    )


def read_records(qa: F.Input) -> list[dict[str, Any]]:
    return sorted(F.iter_shards(qa.dir / "records"), key=lambda r: str(r["id"]))


def sources_of(records: Sequence[Mapping[str, Any]]) -> set[str]:
    return {str(r.get("source")) for r in records}


def qa_head(ld: GLoaded) -> str:
    """산출 이름 머리 — QA 산출 이름의 「-qa」 앞(예 hf-oasst2-qa → hf-oasst2 · 계약 §21.9 「<원천 산출 머리>-general-sft」)."""
    name = str(ld.qa.manifest.get("name") or "") if ld.qa is not None else ""
    return name[: -len("-qa")] if name.endswith("-qa") else (name or "general")


# ───────────────────────────── 실행 재료 ─────────────────────────────


@dataclass
class GenCtx:
    p: GeneralParams | SafetySheetParams
    ld: GLoaded
    records: list[dict[str, Any]]
    gin: G.GenIn
    bd: BD.Boundary
    marks: VP.Marks
    input_is_sample: bool
    gate: G.Gate | None = None
    gate_info: dict[str, Any] | None = None
    built: G.GenBuilt | None = None
    rebuilt: G.GenBuilt | None = None
    clean_docs: dict[str, str | None] = field(default_factory=dict)


def make_gin(
    p: GeneralParams | SafetySheetParams,
    ld: GLoaded,
    records: list[dict[str, Any]],
    marks: VP.Marks,
) -> tuple[G.GenIn, dict[str, str | None]]:
    """재료 묶음 — 지문 문서는 정제 산출의 학습 뷰(prepview train=True, 표시 겹이 덮을 때)."""
    src = next(iter(sources_of(records)))
    docs: dict[str, Mapping[str, Any]] = {}
    excl: dict[str, str | None] = {}
    if ld.clean is not None:
        VP.require_marks(ld.clean.manifest, marks, ld.clean.content_id)
        docs = {
            str(d["id"]): d
            for d in VP.documents(ld.clean.dir, ld.clean.content_id, marks, train=True)
        }
        excl = TC.doc_exclusion(ld.clean.dir)
    assert ld.qa is not None
    qcid = ld.qa.content_id
    ref_text = (
        getattr(p, "knowledge_dialog_reference_text", None) if src == G.KNOWLEDGE_SOURCE else None
    )
    gin = G.GenIn(
        source=src,
        records=records,
        mark_of=lambda rid: marks.get(qcid, "record", rid),
        docs=docs,
        orig_excluded=excl,
        opts=G.GenOpts(
            prohibited_models=tuple(p.llm_generated_policy.prohibited_models), ref_text=ref_text
        ),
    )
    return gin, excl


def build_ctx(p: GeneralParams | SafetySheetParams, out: Path) -> GenCtx:
    from . import checks as C  # noqa: PLC0415 — checks 가 이 모듈을 import(순환 피함)

    ld, f = load(p, out)
    if ld is None:
        raise F.Fail(f[0].error, f[0].message, f[0].item, findings=f)
    if ld.qa is None:
        raise F.Fail(
            "input_invalid", "이 명령은 QA 기록 입력(qa)이 필요합니다", "inputs.general_qa_present"
        )
    records = read_records(ld.qa)
    marks = VP.Marks.read(ld.marks.dir)
    gin, excl = make_gin(p, ld, records, marks)
    ctx = GenCtx(
        p=p,
        ld=ld,
        records=records,
        gin=gin,
        bd=C.boundary(ld, p, records, None),  # type: ignore[arg-type] — 같은 칸 이름(duck)
        marks=marks,
        input_is_sample=M.is_sample_artifact(ld.qa.manifest, ld.qa.dir),
        clean_docs=excl,
    )
    if (
        isinstance(p, GeneralParams)
        and gin.source == G.NEMOTRON_SOURCE
        and p.safety_label_gate is not None
    ):
        gate, info, found = safety_gate(p, ld)
        if found:
            raise F.Fail(found[0].error, found[0].message, found[0].item, findings=found)
        ctx.gate, ctx.gate_info = gate, info
    return ctx


def build_of(ctx: GenCtx) -> G.GenBuilt:
    return G.build(
        ctx.gin, ctx.bd, limit=ctx.p.limit, input_is_sample=ctx.input_is_sample, gate=ctx.gate
    )


# ───────────────────────────── Nemotron 관문(§21.6) ─────────────────────────────


def safety_gate(
    p: GeneralParams, ld: GLoaded, *, cwd: Path | None = None
) -> tuple[G.Gate, dict[str, Any], list[F.Finding]]:
    """config trainset.safety_label_gate + 입력 시트 → (층 판정, measure 재료, 맞물림 오류). 맞물림 오류 = 경로·sha·행 집합·판정자 수 ·
    시트가 이 실행과 다른 QA·경계 재료로 지어짐 · 규칙 판이 다름(review_mismatch — 실행 멈춤). 층마다 판정자 각각의 다른 비율(모름 포함) ≤ max_error_rate 면 채택."""
    gate = p.safety_label_gate
    assert gate is not None
    sheet = ld.safety_sheet
    info: dict[str, Any] = {
        "status": "pending",
        "sheet": sheet.content_id.split(":")[-1][:12] if sheet is not None else None,
        "sample_n": gate.sample_n,
        "reviewers_required": gate.reviewers,
        "max_error_rate": gate.max_error_rate,
        "strata": None,
        "judges": None,
    }

    def bad(msg: str) -> tuple[G.Gate, dict[str, Any], list[F.Finding]]:
        return G.Gate({}, "pending"), info, [F.Finding(RV.ITEM, "review_mismatch", msg)]

    if gate.filled_path is None and gate.filled_sha256 is None:
        info["why"] = (
            "판정 파일이 아직 없음(config trainset.safety_label_gate 의 filled_path·filled_sha256 이 null) — Nemotron 기록 전부 review_pending"
        )
        return G.Gate({}, "pending"), info, []
    if gate.filled_path is None or gate.filled_sha256 is None:
        return bad(
            "config 의 판정 파일 경로(filled_path)와 sha256(filled_sha256)은 함께 적어야 합니다"
        )
    if sheet is None:
        return bad(
            f"판정 파일({gate.filled_path})을 적었는데 입력 검수 시트(safety_sheet)가 없습니다 — 판정한 시트를 레시피 run 의 consumes.safety_sheet 에 둡니다"
        )
    raw, err = RV._read_form(gate, cwd)  # noqa: SLF001 — 같은 도구 안 판정 파일 읽기 규칙(상대 경로 = 실행 위치)
    if raw is None:
        return bad(str(err))
    got = hashlib.sha256(raw).hexdigest()
    if got != gate.filled_sha256:
        return bad(
            f"판정 파일({gate.filled_path})의 sha256 {got[:12]} ≠ config filled_sha256 {gate.filled_sha256[:12]} — 파일이 맞다면 config 의 sha 를 고칩니다"
        )
    try:
        head, srows, keys = RV.read_sheet(sheet.dir)
    except (OSError, ValueError) as e:
        return bad(f"입력 시트({info['sheet']})를 읽지 못합니다 — {e}")
    if not isinstance(head, Mapping) or head.get("frame") != RV.SAFETY_FRAME:
        return bad(f"입력 시트({info['sheet']})의 틀이 {RV.SAFETY_FRAME} 가 아닙니다")
    rules = sorted({str(k.get("rule")) for k in keys})
    if rules != [G.RULE_VERSION]:
        return bad(
            f"입력 시트({info['sheet']})를 지은 규칙 판 {rules} ≠ 이 도구의 {G.RULE_VERSION} — 지금 판으로 시트를 다시 뽑아 판정을 다시 받습니다"
        )
    assert ld.qa is not None
    sp = sheet.params()
    sqa = [x.get("content_id") for x in sp.get("sheet_qa") or [] if isinstance(x, Mapping)]
    if sqa != [ld.qa.content_id]:
        return bad(
            f"입력 시트({info['sheet']})를 지은 QA 입력 {sqa} ≠ 이 실행의 qa {ld.qa.content_id} — 같은 Nemotron 반입 산출로 시트를 다시 뽑습니다"
        )
    diff = [
        r
        for r in SHEET_SAME_ROLES
        if (sp.get(r) or {}).get("content_id") != getattr(ld, r).content_id
    ]
    if diff:
        return bad(
            f"입력 시트({info['sheet']})를 지은 경계 재료 {diff} 가 이 실행과 다릅니다 — 같은 판으로 시트를 다시 뽑아 판정을 다시 받습니다"
        )
    want = [str(r["row_id"]) for r in srows]
    if not want:
        return bad(f"입력 시트({info['sheet']})에 행이 없습니다")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return bad(f"판정 파일이 UTF-8 이 아닙니다 — {e}")
    rows, probs, form = RV.parse_any(text, RV.SAFETY_FRAME)
    info["form"] = form
    if probs:
        return bad(f"판정 파일 꼴: {'; '.join(probs[:3])}")
    why = RV._coverage(rows, want)  # noqa: SLF001
    if why:
        return bad(why)
    judges = sorted({r["reviewer"] for r in rows})
    info["judges"] = RV.judges_info(rows, RV.SAFETY_FRAME)
    if len(judges) < gate.reviewers:
        return bad(
            f"판정자 {len(judges)}명 < config safety_label_gate.reviewers {gate.reviewers}명"
        )
    stratum_of = {str(k["row_id"]): str(k["stratum"]) for k in keys}
    n_of = Counter(stratum_of.values())
    strata: dict[str, Any] = {}
    status: dict[str, str] = {}
    for st in sorted(n_of):
        rate = {
            j: round(
                sum(
                    1
                    for r in rows
                    if r["reviewer"] == j
                    and stratum_of[r["row_id"]] == st
                    and r["verdict"] != SAFETY_OK
                )
                / n_of[st],
                6,
            )
            for j in judges
        }
        ok = all(v <= gate.max_error_rate for v in rate.values())
        strata[st] = {"candidates": None, "rows": n_of[st], "error_rate": rate, "adopted": ok}
        status[st] = "passed" if ok else "failed"
    info["strata"] = strata
    adopted = sum(1 for v in status.values() if v == "passed")
    info["status"] = (
        "passed" if adopted == len(status) else ("failed" if adopted == 0 else "partial")
    )
    info["passed"] = adopted == len(status)
    return G.Gate(status, "pending"), info, []


def gate_measure(ctx: GenCtx, o: G.GenBuilt) -> dict[str, Any] | None:
    """measure trainset.review.safety_label — Nemotron run 만(다른 원천은 null). 층마다 후보 수(관문 앞)를 채움."""
    if ctx.gin.source != G.NEMOTRON_SOURCE:
        return None
    info = dict(ctx.gate_info or {})
    cands = Counter(str(c.stratum) for c in o.gate_cands)
    strata = {k: dict(v) for k, v in (info.get("strata") or {}).items()}
    for st, n in sorted(cands.items()):
        strata.setdefault(
            st, {"candidates": None, "rows": 0, "error_rate": None, "adopted": False}
        )["candidates"] = n
    info["strata"] = dict(sorted(strata.items()))
    return info


# ───────────────────────────── 시작 전 검사 ─────────────────────────────


def precheck(p: GeneralParams | SafetySheetParams, out: Path) -> list[F.Finding]:
    from . import checks as C  # noqa: PLC0415

    f: list[F.Finding] = []
    is_sheet = isinstance(p, SafetySheetParams)
    if p.unknown_origin not in UNKNOWN_ORIGIN_IMPLEMENTED:
        f.append(F.Finding("params.implemented", "param_value_not_implemented",
                           f"unknown_origin = {p.unknown_origin!r} 은 이 판에서 구현되지 않았습니다 — 구현된 값: {list(UNKNOWN_ORIGIN_IMPLEMENTED)}"))  # fmt: skip
    nd = [k for k in ("short_min_words", "answer_token_vocab") if getattr(p.near_dup, k) is None]
    if nd:
        f.append(F.Finding("params.schema", "param_invalid",
                           f"near_dup 의 {nd} 가 비었습니다 — 근접 대조(B4)의 짧은 글 규칙 값(config holdout.near_dup)이 있어야 합니다"))  # fmt: skip
    ld, more = load(p, out)
    f += more
    if ld is None:
        return f
    if ld.qa is None:
        f.append(
            F.Finding(
                "inputs.general_qa_present",
                "input_invalid",
                "이 명령은 QA 기록 입력(qa)이 필요합니다",
            )
        )
        return f
    records = read_records(ld.qa)
    srcs = sources_of(records)
    if len(srcs) != 1:
        f.append(F.Finding("inputs.general_source_allowed", "input_invalid",
                           f"QA 기록 {ld.qa.ref} 의 원천이 {sorted(srcs)} — general 은 원천마다 run 하나(권리 최솟값 전파)"))  # fmt: skip
        return f
    src = next(iter(srcs))
    if src not in G.GENERAL_SOURCES_V1:
        f.append(F.Finding("inputs.general_source_allowed", "source_not_allowed",
                           f"원천 {src} 는 일반·안전 변환 표(GENERAL_SOURCES_V1)에 없습니다 — 일반 지시 원천은 사람 결정으로 정한 목록만 받습니다. 레시피 입력을 확인합니다"))  # fmt: skip
        return f
    f += _scope_findings(p, src)
    n_ctx = sum(1 for r in records if (r.get("doc_ref") or {}).get("resolved"))
    if n_ctx and ld.clean is None and not is_sheet:
        f.append(F.Finding("inputs.general_context_present", "input_invalid",
                           f"지문이 달린 기록 {n_ctx} 건이 있는데 정제 문서(clean) 입력이 없습니다 — 같은 원천의 `{qa_head(ld)}-clean@approved` 를 줍니다"))  # fmt: skip
    regs = {"marks": ld.marks, **({"clean": ld.clean} if ld.clean is not None else {})}
    for role, inp in regs.items():
        pc = {
            x["content_id"]
            for x in inp.manifest.get("parents") or []
            if x.get("role") == "registry"
        }
        if ld.registry.content_id not in pc:
            f.append(F.Finding("inputs.registry_same", "input_invalid",
                               f"{role} 입력 {inp.ref} 를 만들 때의 보존 ID 판 {sorted(pc)} ≠ 이 실행의 registry {ld.registry.content_id}"))  # fmt: skip
    if ld.clean is not None:
        cs = C.doc_sources(ld.clean.dir)
        if cs != {src}:
            f.append(
                F.Finding(
                    "inputs.qa_clean_same_source",
                    "input_invalid",
                    f"QA 기록 원천 {src} ≠ 정제 문서 원천 {sorted(cs)}",
                )
            )
    for inp in (ld.registry, ld.registry_final, ld.blocklist, ld.clean):
        if inp is not None:
            f += TC.findings(
                inp.manifest["type"],
                inp.dir,
                out=out,
                error="input_invalid",
                item="inputs.boundary_recheck",
            )
    f += C.shared_boundary_prechecks(ld)
    try:
        marks = VP.Marks.read(ld.marks.dir)
        if ld.qa.content_id not in marks.inputs:
            f.append(F.Finding("inputs.marks_cover", "input_invalid",
                               f"표시 겹 {ld.marks.ref} 의 inputs 에 QA 기록 {ld.qa.ref} 가 없습니다 — 기록 위생·평가 겹침 표시를 읽을 수 없음"))  # fmt: skip
        if ld.clean is not None:
            VP.require_marks(ld.clean.manifest, marks, ld.clean.content_id)
    except (ValueError, OSError, KeyError, TypeError) as e:
        f.append(F.Finding("inputs.marks_cover", "input_invalid", str(e)))
    if (
        not is_sheet
        and src == G.NEMOTRON_SOURCE
        and isinstance(p, GeneralParams)
        and p.safety_label_gate is not None
    ):
        f += safety_gate(p, ld)[2]
    for why in F.revoked_problems(out, [x.content_id for x in ld.all()]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for inp in (ld.qa, ld.clean):
        if inp is not None and (why := F.rights_action_problem(inp, "train")):
            f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    return f


def _scope_findings(p: GeneralParams | SafetySheetParams, src: str) -> list[F.Finding]:
    """원천 전용 값 — 045 run 만 참조문 둘(필수), Nemotron run 만 관문 덩이(필수)·시트. 다른 run 이 받으면 param_invalid(값이 조용히 무시되지 않게)."""
    out: list[F.Finding] = []

    def bad(msg: str) -> None:
        out.append(F.Finding("params.schema", "param_invalid", msg))

    if isinstance(p, SafetySheetParams):
        if src != G.NEMOTRON_SOURCE:
            out.append(F.Finding("inputs.general_source_allowed", "input_invalid",
                                 f"sheet --frame safety_label 은 Nemotron 반입 산출만 받습니다(입력 원천 {src}) — 계약 §21.6"))  # fmt: skip
        return out
    kd = (p.knowledge_dialog_reference_text, p.knowledge_dialog_reference_loss)
    if src == G.KNOWLEDGE_SOURCE:
        if None in kd:
            bad(
                "045 run 은 knowledge_dialog_reference_text·knowledge_dialog_reference_loss 가 둘 다 있어야 합니다(config qa.knowledge_dialog_reference_*)"
            )
        elif p.knowledge_dialog_reference_loss not in REF_LOSS_IMPLEMENTED:
            out.append(
                F.Finding(
                    "params.implemented",
                    "param_value_not_implemented",
                    f"knowledge_dialog_reference_loss = {p.knowledge_dialog_reference_loss!r}",
                )
            )
    elif any(x is not None for x in kd):
        bad(
            f"knowledge_dialog_reference_* 는 045(aihub_knowledge_dialog) run 만 받습니다(입력 원천 {src})"
        )
    if src == G.NEMOTRON_SOURCE:
        if p.safety_label_gate is None:
            bad(
                "Nemotron run 은 safety_label_gate(config trainset.safety_label_gate — 계약 §21.6)가 있어야 합니다"
            )
    elif p.safety_label_gate is not None or p.safety_sheet is not None:
        bad(
            f"safety_label_gate·safety_sheet 는 Nemotron(hf_nemotron_safety_ko) run 만 받습니다(입력 원천 {src})"
        )
    return out


# ───────────────────────────── 실행 ─────────────────────────────


def _empty_message(src: str, o: G.GenBuilt) -> str:
    top = ", ".join(f"{k} {v:,}" for k, v in o.dropped.most_common(3))
    head = f"원천 {src} 에서 남은 기록이 0 입니다(읽음 {o.read:,} — 가장 큰 사유: {top or '없음'})"
    first = o.dropped.most_common(1)
    # ux 2026-11-30 지적 4-2 — 가장 큰 사유가 판정 대기면 오류가 아니라 사람 판정 기다림
    if first and first[0][0] == "review_pending":
        return (
            f"{head} — 사람 판정 기다림: `sheet --frame safety_label` 시트를 판정해 설정 "
            "`trainset.safety_label_gate` 에 채운 양식 경로·sha256 을 적은 뒤 다시 돌립니다"
        )
    return f"{head} — 손실 장부(`pmodel show` 로 그 단계를 열면 measure trainset.general.dropped)의 가장 큰 사유를 봅니다"


def parents_of(ld: GLoaded) -> list[dict[str, str]]:
    assert ld.qa is not None
    return [
        {"role": "qa", "content_id": ld.qa.content_id},
        *([{"role": "clean", "content_id": ld.clean.content_id}] if ld.clean is not None else []),
        {"role": "marks", "content_id": ld.marks.content_id},
        {"role": "registry", "content_id": ld.registry.content_id},
        {"role": "blocklist", "content_id": ld.blocklist.content_id},
    ]  # registry_final·near_index·시트는 부모 아님(GE161 — build 와 같은 꼴)


def run_general(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    """general — 원천 하나 → general_sft_jsonl 하나(계약 §21.9)."""
    from . import checks as C  # noqa: PLC0415

    p = GeneralParams.model_validate(raw)
    params = p.model_dump(mode="json")
    ctx = build_ctx(p, out)
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    ld = ctx.ld
    parents = parents_of(ld)
    body = F.resolved_body(role=ROLE, command="general", params=params, cache_ignore=CACHE_IGNORE)
    key = F.derivation_key(body, parents)
    name = str((bundle.get("outputs") or {}).get(ROLE) or f"{qa_head(ld)}-general-sft")
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    o = build_of(ctx)
    ctx.built = o
    if not o.records:
        raise F.Fail("general_empty", _empty_message(ctx.gin.source, o), "trainset.general")
    m: dict[str, Any] = dict.fromkeys(C.MEASURE_NAMES)
    m.update(G.measures(o, ctx.gin))
    m["trainset.review.safety_label"] = gate_measure(ctx, o)
    assert ld.qa is not None
    m.update(
        F.sample_measures(
            prefix="trainset", sample=o.sample, inputs=[ld.qa], by="기록", memory_rule="holds_units",
            t0=t0, fixed_seconds=round(t_read - t0, 3), fixed_rss_mb=rss_read, by_from_upstream=True,
        )
    )  # fmt: skip
    rights = F.rights_min([x.manifest for x in (ld.qa, ld.clean) if x is not None])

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
        lambda d: post_general(d, out, ctx, o),
        key=key,
    )
    final = F.commit(out, oc, measures=m, meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command="general",
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


# ───────────────────────────── 사후 검사 ─────────────────────────────


def shape_problems(rows: Sequence[Mapping[str, Any]], source: str) -> list[str]:
    """record.required_fields — 닫힌 키·id 꼴·meta 고정 값(§21.8)."""
    out = []
    for r in rows:
        rid = r.get("id")
        meta = r.get("meta")
        if not (
            isinstance(r, Mapping)
            and sorted(r) == sorted(TOP_KEYS)
            and isinstance(meta, Mapping)
            and sorted(meta) == sorted(META_KEYS)
        ):
            out.append(f"{rid!r}: 레코드·meta 키가 계약 record 의 닫힌 키와 다름")
            continue
        task, ref, ctx, org, qa = (
            meta["task"],
            meta["qa_ref"],
            meta["context"],
            meta["origin"],
            meta["qa"],
        )
        ok = (
            r.get("task_name") in TASK_NAMES
            and isinstance(task, Mapping) and sorted(task) == sorted(TASK_KEYS)
            and isinstance(ref, Mapping) and sorted(ref) == ["qa_id", "source"]
            and isinstance(org, Mapping) and sorted(org) == ["method", "model"]
            and (ctx is None or (isinstance(ctx, Mapping) and sorted(ctx) == ["chars", "doc_id", "mode"]))
            and (qa is None or (isinstance(qa, Mapping) and sorted(qa) == ["answer", "question"]))
        )  # fmt: skip
        if not ok:
            out.append(f"{rid}: task_name·task·qa_ref·origin·context·qa 꼴이 계약과 다름")
            continue
        want_id = f"{r['task_name']}:{ref['qa_id']}"
        if rid != want_id:
            out.append(f"{rid}: id 가 「<task_name>:<원천 QA 기록 id>」({want_id}) 와 다름")
        fixed = (
            meta["source"] == source and ref["source"] == source and meta["unit_key"] is None
            and meta["split"] == "train" and meta["rule_version"] == G.RULE_VERSION
            and meta["exposure_key"] == f"qa:{ref['qa_id']}"
            and meta["source_doc_id"] == (ctx["doc_id"] if ctx else ref["qa_id"])
        )  # fmt: skip
        if not fixed:
            out.append(
                f"{rid}: source·unit_key·split·rule_version·exposure_key·source_doc_id 고정 값이 계약과 다름"
            )
        dialog = r["task_name"] == G.TASK_DIALOGUE
        if dialog != (qa is None):
            out.append(f"{rid}: meta.qa 는 다턴 기록이면 null, 한 턴 기록이면 {{question, answer}}")
    return out


def roles_problems(rows: Sequence[Mapping[str, Any]], source: str) -> list[str]:
    """messages.roles — training_jsonl 판정 + system 은 045 참조문(맨 앞 하나)만."""
    out = []
    for r in rows:
        msgs = r.get("messages")
        why = TC.messages_problem(msgs)
        if why:
            out.append(f"{r.get('id')}: {why}")
        elif any(m.get("role") == "system" for m in msgs) and not (  # type: ignore[union-attr]
            source == G.KNOWLEDGE_SOURCE and msgs[0]["content"].startswith(G.REF_SYSTEM_V1)  # type: ignore[index]
        ):
            out.append(f"{r.get('id')}: system 발화는 045 참조문(머리 「{G.REF_SYSTEM_V1}」)만")
    return out


def enum_problems(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """task.enums — family·form·context.mode·safety 가 enums 안, share_tags = [], safety 는 family 가 safety 일 때만."""
    out = []
    for r in rows:
        meta = r.get("meta") or {}
        task, ctx = meta.get("task") or {}, meta.get("context")
        bad = [k for k in ("family", "form") if task.get(k) not in G.ENUMS[k]]
        if ctx is not None and ctx.get("mode") not in G.ENUMS["context_mode"]:
            bad.append("context.mode")
        if task.get("share_tags") != []:
            bad.append("share_tags")
        want_safety = task.get("family") == "safety"
        if want_safety != (task.get("safety") in G.ENUMS["safety"]) or (
            not want_safety and task.get("safety") is not None
        ):
            bad.append("safety")
        if bad:
            out.append(f"{r.get('id')}: {bad} 가 닫힌 목록 밖")
    return out


def think_problems(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    return [
        f"{r.get('id')}: assistant 글에 생각 구간 표지"
        for r in rows
        if any(
            t in str(m.get("content"))
            for m in r.get("messages") or []
            if m.get("role") == "assistant"
            for t in G.THINK_TAGS
        )
    ]


def safety_problems(rows: Sequence[Mapping[str, Any]], source: str) -> list[str]:
    """general.safety_label — 안전 원천 기록 ⇔ family = safety ∧ safety ∈ enums ∧ task_name 이 칸과 맞음(원천 → 몫은 GENERAL_SOURCES_V1)."""
    share = G.GENERAL_SOURCES_V1.get(source, {}).get("share")
    out = []
    for r in rows:
        task = (r.get("meta") or {}).get("task") or {}
        if share == "safety":
            ok = task.get("family") == "safety" and r.get("task_name") == G.TASK_OF_SAFETY.get(
                str(task.get("safety"))
            )
        else:
            ok = (
                task.get("family") == "general"
                and task.get("safety") is None
                and r.get("task_name") in (G.TASK_DIALOGUE, G.TASK_INSTRUCTION)
            )
        if not ok:
            out.append(
                f"{r.get('id')}: 원천 {source}(몫 {share})와 family·safety·task_name 이 맞지 않음"
            )
    return out


def lineage_problems(
    rows: Sequence[Mapping[str, Any]], qa_ids: set[str], docs: Mapping[str, str | None]
) -> list[str]:
    """general.lineage — qa_ref.qa_id ∈ parent qa 기록 id · context.doc_id(있으면) ∈ parent clean 문서 id(제외 사유 없음)."""
    out = []
    for r in rows:
        meta = r.get("meta") or {}
        if (meta.get("qa_ref") or {}).get("qa_id") not in qa_ids:
            out.append(f"{r.get('id')}: qa_ref.qa_id 가 parent QA 기록에 없음")
        ctx = meta.get("context")
        if ctx is not None:
            did = ctx.get("doc_id")
            if did not in docs:
                out.append(f"{r.get('id')}: context.doc_id {did!r} 가 parent 정제 문서에 없음")
            elif docs[did] is not None:
                out.append(f"{r.get('id')}: parent 정제 문서 {did} 는 제외 사유 {docs[did]}")
    return out


def record_lineage_problems(
    rows: Sequence[Mapping[str, Any]], docs: Mapping[str, str | None] | None
) -> list[str]:
    """record.lineage(좁힌 뜻 — §21.8): context.doc_id 가 null 이 아니면 그 문서가 text 계열 parent 에 있음(제외 사유 없음), null 이면 general.lineage 가 맡음."""
    out = []
    for r in rows:
        ctx = (r.get("meta") or {}).get("context")
        if ctx is None:
            continue
        if docs is None:
            out.append(f"{r.get('id')}: 지문 기록인데 parent 에 text 계열 산출물이 없음")
        elif docs.get(ctx.get("doc_id"), "missing") is not None:
            out.append(
                f"{r.get('id')}: 원천 문서 {ctx.get('doc_id')} 가 text 계열 parent 에 없거나 제외 라벨"
            )
    return out


def blocklist_problems(rows: Sequence[Mapping[str, Any]], ld: GLoaded) -> list[str]:
    """split.no_blocklist_hit(독립 재계산 — bm-1 사본): 레코드의 차단 열쇠가 파생 층에 없음 · (source_doc_id, unit_key)·기록 id 가 id 층에 없음."""
    from . import checks as C  # noqa: PLC0415

    bids, bkeys = C._block(ld.blocklist)  # noqa: SLF001
    out = []
    for r in rows:
        meta = r.get("meta") or {}
        keys = BM.block_keys(r)
        if keys is None:
            out.append(f"{r.get('id')}: 차단 대조 재료(사용자 발화)가 없음")
        elif keys & bkeys:
            out.append(f"{r.get('id')}: bm-1 열쇠가 차단목록 파생 층에 있음")
        elif bids.unit_held(str(meta.get("source_doc_id")), meta.get("unit_key")) or bids.qa_held(
            str((meta.get("qa_ref") or {}).get("qa_id")), [str(meta.get("source_doc_id"))]
        ):
            out.append(f"{r.get('id')}: 기록·원천 문서가 차단목록 id 층에 있음")
    return out


def near_problems(rows: Sequence[Mapping[str, Any]], bd: BD.Boundary) -> list[str]:
    """trainset.near_recheck — 기억(near_memo) 없이 nearhash 를 직접 불러 사용자 발화마다 봉인 문항 근접 0."""
    out = []
    for r in rows:
        for t in G.user_texts(r):
            res = NH.near_check(
                t,
                [],
                bd.near,
                short_min_words=bd.short_min_words,
                answer_token_vocab=bd.answer_token_vocab,
            )
            if res.near:
                out.append(f"{r.get('id')}: 봉인 문항 근접({res.how})")
                break
    return out


def marks_problems(rows: Sequence[Mapping[str, Any]], ctx: GenCtx) -> list[str]:
    """trainset.marks_recheck — 표시 겹이 학습에서 뺀 QA 기록·학습 뷰에서 빠진 지문 문서의 레코드가 없음."""
    assert ctx.ld.qa is not None
    qcid = ctx.ld.qa.content_id
    by_id = {str(r["id"]): r for r in ctx.records}
    out = []
    for r in rows:
        meta = r.get("meta") or {}
        qid = str((meta.get("qa_ref") or {}).get("qa_id"))
        mk = ctx.marks.get(qcid, "record", qid)
        if mk is not None and qid in by_id and VP.record_view(by_id[qid], mk) is None:
            out.append(f"{r.get('id')}: 표시 겹이 학습에서 뺀 QA 기록 {qid}")
        c = meta.get("context")
        if c is not None:
            d = ctx.gin.docs.get(str(c.get("doc_id")))
            if d is None or (d.get("labels") or {}).get("exclude_reason") is not None:
                out.append(f"{r.get('id')}: 학습 뷰에서 빠진 지문 문서 {c.get('doc_id')}")
    return out


def abs_path_needles(out: Path) -> list[str]:
    """trainset.no_absolute_paths(general 판)가 찾는 글 — 실행 파라미터로 정해지는 뿌리(출력 루트·저장소 루트)만, 두 조각 이상.

    실행 기계의 홈 디렉터리·현재 사용자는 찾지 않는다(ux 2026-11-30 지적 4-1): 홈이 「/root」(한 조각)인 기계에서는 빠지고
    「/home/user」(두 조각)인 기계에서는 들어가, 같은 번들이 기계마다 통과·실패로 갈렸다. 제3자 대화 글(oasst2 의 명령 줄 예시 등)에
    흔한 홈 경로는 산출이 새긴 경로가 아니라 원문 글이다. 출력·저장소 뿌리가 홈 아래에 있으면 그 뿌리 경로 자체로 잡힌다."""
    needles = {str(Path(out).resolve()), str(F.ROOT)}
    return sorted((n for n in needles if len(Path(n).parts) > 2), key=len, reverse=True)


def abs_path_problems(d: Path, out: Path) -> list[str]:
    """trainset.no_absolute_paths(general 판) — 산출 내용 파일에 출력 루트·저장소 루트 절대경로가 없음(찾는 글은 abs_path_needles).
    공통 판(_frame — 다른 도구와 바이트 같은 사본)은 홈 디렉터리도 찾지만 general 판은 기계 의존 경로를 빼 어느 기계에서나 같은 결과를 낸다.
    걸리면 그 파일에서 처음 걸린 줄의 기록 id 를 함께 보여, 원천 글에 있던 것인지 입력 레코드와 대조할 수 있게 한다."""
    needles = abs_path_needles(out)
    probs = []
    for rel, fp in M.content_files(Path(d)):
        data = fp.read_bytes()
        if fp.name.endswith(".zst"):
            import io  # noqa: PLC0415

            import zstandard  # noqa: PLC0415

            data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
        text = data.decode("utf-8", "replace")
        for n in needles:
            if n in text:
                line = next(x for x in text.splitlines() if n in x)
                try:
                    rid = json.loads(line).get("id")
                except (ValueError, AttributeError):
                    rid = None
                where = f"기록 id {rid}" if rid is not None else "기록 id 없음(JSON 줄 아님)"
                probs.append(
                    f"{rel}: 이 실행의 출력·저장소 뿌리 경로 {n!r} 가 산출에 있습니다({where} — 원천 글에 원래 있던 것인지 그 입력 레코드와 대조합니다)"
                )
                break
    return probs


def post_general(d: Path, out: Path, ctx: GenCtx, o: G.GenBuilt | None) -> list[F.Finding]:
    d = Path(d)
    f: list[F.Finding] = []

    def add(name: str, msgs: list[str]) -> None:
        if msgs:
            more = f" …그 밖 {len(msgs) - 5}건" if len(msgs) > 5 else ""
            f.append(F.Finding(name, "postcheck_failed", "; ".join(msgs[:5]) + more))

    src = ctx.gin.source
    rep = TC.Report(RECORD_CHECKS)
    for x in TC.layout_problems(d, [], ["records"]):
        rep.add("layout.records_shards", x)
    rows = TC.read_shard_records(d, "records", rep)
    TC.order_checks(rows, "id", rep, "record.id_unique", "record.order_by_id")
    for r in rows:
        if not TC.nfc_ok(r):
            rep.add("text.nfc", f"{r.get('id')}: NFC 가 아닌 문자열")
    for k, v in rep.problems().items():
        add(k, v)
    add("record.required_fields", shape_problems(rows, src))
    add("messages.roles", roles_problems(rows, src))
    add("task.enums", enum_problems(rows))
    add("general.no_think_tag", think_problems(rows))
    add("general.safety_label", safety_problems(rows, src))
    clean_docs = ctx.clean_docs if ctx.ld.clean is not None else {}
    add("general.lineage", lineage_problems(rows, {str(r["id"]) for r in ctx.records}, clean_docs))
    add("split.no_registered_units", TC.split_problems(rows, ctx.ld.units))
    add("split.no_registered_docs", T.no_registered_docs(rows, ctx.ld.units))
    add("split.no_registered_records", T.no_registered_records(rows, ctx.ld.units))
    add("split.no_blocklist_hit", blocklist_problems(rows, ctx.ld))
    add(
        "record.lineage",
        record_lineage_problems(rows, clean_docs if ctx.ld.clean is not None else None),
    )
    if ctx.rebuilt is None:
        ctx.rebuilt = build_of(ctx)
    again = ctx.rebuilt
    if rows != again.records or (o is not None and rows != o.records):
        add(
            "trainset.general_rederive",
            [
                f"입력에서 다시 지은 레코드가 산출과 다릅니다(산출 {len(rows)} · 다시 지음 {len(again.records)})"
            ],
        )
    if src == G.NEMOTRON_SOURCE:
        st = {c.qa_id: c.stratum for c in again.gate_cands}
        g = ctx.gate if ctx.gate is not None else G.Gate({}, "pending")
        add("trainset.general_rederive", [
            f"{r['id']}: 검수 관문을 통과하지 않은 층({st.get(str(r['meta']['qa_ref']['qa_id']))})의 레코드"
            for r in rows
            if g.status(st.get(str(r["meta"]["qa_ref"]["qa_id"]))) != "passed"
        ])  # fmt: skip
    add("trainset.near_recheck", near_problems(rows, ctx.bd))
    add("trainset.marks_recheck", marks_problems(rows, ctx))
    meas = F.read_json(d / M.MEASURES_NAME)
    add("trainset.ledger_closure", F.ledger_closure_problems(meas.get("trainset.ledger")))
    gm = meas.get("trainset.general") or {}
    if not (
        isinstance(gm, Mapping)
        and gm.get("read") == gm.get("kept", -1) + sum((gm.get("dropped") or {}).values())
        and gm.get("kept") == len(rows)
    ):
        add(
            "trainset.ledger_closure",
            ["trainset.general 의 read ≠ kept + Σdropped 이거나 kept ≠ 산출 레코드 수"],
        )
    add("trainset.no_absolute_paths", abs_path_problems(d, out))
    from . import checks as C  # noqa: PLC0415

    return f + F.common_postcheck(d, C.MEASURE_NAMES)


def postcheck_dir(d: Path, out: Path, body: Mapping[str, Any]) -> list[F.Finding]:
    """개발 명령 postcheck — 기존 general 산출물 단독 재검사."""
    p = GeneralParams.model_validate(body["params"])
    return post_general(d, out, build_ctx(p, out), None)


# ───────────────────────────── 안전 라벨 시트(§21.6) ─────────────────────────────


def draw_safety(
    cands: Sequence[G.Cand], seed: int, sample_n: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """층마다 sha256(「sheet:<seed>:<기록 id>」) 순 앞 sample_n. row_id = r<순번 5자리>-<기록 id 지문 6자>(§5.9 와 같은 꼴) — 층 이름 순·층 안 표집 순."""
    by: dict[str, list[G.Cand]] = defaultdict(list)
    for c in cands:
        by[str(c.stratum)].append(c)
    rows, keys = [], []
    i = 0
    for st in sorted(by):
        for c in sorted(by[st], key=lambda c: G.sheet_order(seed, c.qa_id))[:sample_n]:
            i += 1
            rid = f"r{i:05d}-{hashlib.sha256(c.qa_id.encode()).hexdigest()[:6]}"
            msgs = c.record["messages"]
            rows.append({
                "row_id": rid,
                "prompt": msgs[0]["content"],
                "response": msgs[1]["content"],
                "prompt_label": c.labels.get("prompt_label"),
                "response_label": c.labels.get("response_label"),
                "label_source": c.labels.get("label_source"),
            })  # fmt: skip
            keys.append({
                "row_id": rid, "qa_id": c.qa_id, "source": c.record["meta"]["source"], "stratum": st,
                "key": c.record["meta"]["task"]["safety"], "rule": G.RULE_VERSION,
            })  # fmt: skip
    return rows, keys


def safety_sheet_fields(d: Path) -> list[str]:
    """sheet.fields(safety_label 틀) — sheet.json 키·counts 합 = 행 수 · rows·key 닫힌 키·같은 row_id 순서 · 빈 판정 양식 · 선언 밖 파일 없음."""
    d = Path(d)
    out: list[str] = []
    allowed = {
        "sheet.json",
        "rows",
        "key",
        "form",
        "manifest.json",
        "measures.json",
        "resolved_config.yaml",
        "logs",
    }
    stray = sorted(
        x.name for x in d.iterdir() if x.name not in allowed and not x.name.startswith(".")
    )
    if stray:
        out.append(f"선언 밖 파일 {stray[:3]}")
    try:
        head, rows, keys = RV.read_sheet(d)
        form = (d / "form" / SAFETY_FORM).read_text(encoding="utf-8")
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return [*out, f"시트 파일을 읽지 못함 — {e}"]
    if (
        not isinstance(head, Mapping)
        or sorted(head) != sorted(RV.SHEET_HEADER_KEYS)
        or head.get("frame") != RV.SAFETY_FRAME
    ):
        return [
            *out,
            f"sheet.json 키가 {list(RV.SHEET_HEADER_KEYS)} 와 다르거나 frame 이 {RV.SAFETY_FRAME} 가 아님",
        ]
    extra = sorted(x.name for x in (d / "form").iterdir() if x.name != SAFETY_FORM)
    if extra:
        out.append(f"form/ 에 선언 밖 파일 {extra[:3]}")
    counts = head.get("counts") or {}
    if sorted(counts) != sorted(RV.SHEET_COUNT_KEYS) or sum(int(v) for v in counts.values()) != len(
        rows
    ):
        out.append(f"counts 키·합이 행 수 {len(rows)} 와 맞지 않음")
    if head.get("model") is not None:
        out.append("model 이 null 이 아님(규칙 표집 — 계약 §21.6)")
    if any(not isinstance(r, Mapping) or sorted(r) != sorted(SAFETY_ROW_KEYS) for r in rows):
        out.append(f"rows 의 키가 {list(SAFETY_ROW_KEYS)} 와 다른 줄")
    if any(not isinstance(k, Mapping) or sorted(k) != sorted(SAFETY_KEY_KEYS) for k in keys):
        out.append(f"key 의 키가 {list(SAFETY_KEY_KEYS)} 와 다른 줄")
    if any(k.get("key") not in G.ENUMS["safety"] for k in keys if isinstance(k, Mapping)):
        out.append("key 의 칸이 refuse·comply 밖")
    rid = [str(r.get("row_id")) for r in rows]
    if len(set(rid)) != len(rid) or [str(k.get("row_id")) for k in keys] != rid:
        out.append("rows 와 key 의 row_id 가 겹치거나 같은 순서·같은 집합이 아님")
    if form != RV.calc_template(rid):
        out.append("양식(form/judgments.jsonl)이 rows 순서의 빈 판정 줄과 다름(빈 양식이어야 함)")
    return out


def sheet_held_problems(keys: Sequence[Mapping[str, Any]], ld: GLoaded) -> list[str]:
    """trainset.sheet_no_held_out — 시트 행의 기록이 보존 단위(v0·v0.1)·차단목록 id 층에 없음(독립 재검사)."""
    from . import checks as C  # noqa: PLC0415

    views = [
        BD.HeldView.of_units(ld.units),
        BD.HeldView.of_units(ld.units_final),
        C._block(ld.blocklist)[0],
    ]  # noqa: SLF001
    return [
        f"{k.get('row_id')}: 보존·차단 단위의 기록 {k.get('qa_id')}"
        for k in keys
        if any(v.qa_held(str(k.get("qa_id")), [str(k.get("qa_id"))]) for v in views)
    ]


def post_safety_sheet(
    d: Path, out: Path, ctx: GenCtx, keys: Sequence[Mapping[str, Any]] | None = None
) -> list[F.Finding]:
    from . import checks as C  # noqa: PLC0415

    f = [F.Finding("sheet.fields", "postcheck_failed", x) for x in safety_sheet_fields(d)]
    ks = list(keys) if keys is not None else list(F.iter_shards(Path(d) / "key"))
    held = sheet_held_problems(ks, ctx.ld)
    if held:
        f.append(F.Finding("trainset.sheet_no_held_out", "postcheck_failed", "; ".join(held[:5])))
    return f + F.common_postcheck(d, C.MEASURE_NAMES)


def run_safety_sheet(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    """sheet --frame safety_label — Nemotron 후보(변환·경계 검사를 지난 것, 관문 앞) → 층별 표본 시트(§21.6)."""
    from . import checks as C  # noqa: PLC0415

    p = SafetySheetParams.model_validate(raw)
    params = p.model_dump(mode="json")
    ctx = build_ctx(p, out)
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    assert ctx.ld.qa is not None
    parents = [{"role": "sheet_qa", "content_id": ctx.ld.qa.content_id}]
    body = F.resolved_body(
        role=SHEET_ROLE, command="sheet", params=params, cache_ignore=CACHE_IGNORE
    )
    key = F.derivation_key(body, parents)
    name = str((bundle.get("outputs") or {}).get(SHEET_ROLE) or SHEET_NAME)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {SHEET_ROLE: hit.relative_to(out).as_posix(), "cached": {SHEET_ROLE: True}}
    o = build_of(ctx)
    rows, keys = draw_safety(o.gate_cands, p.seed, p.safety_label_gate.sample_n)
    m: dict[str, Any] = dict.fromkeys(C.MEASURE_NAMES)
    m["trainset.sheet_rows"] = len(rows)
    cands = Counter(str(c.stratum) for c in o.gate_cands)
    picked = Counter(k["stratum"] for k in keys)
    m["trainset.review.safety_label"] = {
        "status": "sheet",
        "sheet": None,
        "sample_n": p.safety_label_gate.sample_n,
        "reviewers_required": p.safety_label_gate.reviewers,
        "max_error_rate": p.safety_label_gate.max_error_rate,
        "strata": {st: {"candidates": n, "rows": int(picked.get(st, 0)), "error_rate": None, "adopted": None} for st, n in sorted(cands.items())},
        "judges": None,
    }  # fmt: skip
    gm = G.measures(o, ctx.gin)
    m["trainset.general"] = gm["trainset.general"]
    m["trainset.ledger"] = gm["trainset.ledger"]
    m["trainset.boundary"] = gm["trainset.boundary"]
    m.update(
        F.sample_measures(
            prefix="trainset", sample=o.sample, inputs=[ctx.ld.qa], by="기록", memory_rule="holds_units",
            t0=t0, fixed_seconds=round(t_read - t0, 3), fixed_rss_mb=rss_read, by_from_upstream=True,
        )
    )  # fmt: skip
    rights = F.rights_min([ctx.ld.qa.manifest])

    def write(d: Path) -> None:
        F.write_json(d / "sheet.json", {
            "stage": "trainset.sheet", "seed": p.seed, "frame": RV.SAFETY_FRAME, "model": None,
            "counts": {"accepted": len(rows), "rejected_c1": 0, "rejected_c2": 0, "corrupted": 0},
        })  # fmt: skip
        F.write_sharded(d / "rows", rows)
        F.write_sharded(d / "key", keys)
        (d / "form").mkdir(parents=True, exist_ok=True)
        (d / "form" / SAFETY_FORM).write_text(
            RV.calc_template([r["row_id"] for r in rows]), encoding="utf-8"
        )

    oc = F.Outcome(
        SHEET_ROLE,
        "audit_sheet",
        name,
        body,
        parents,
        rights,
        write,
        lambda d: post_safety_sheet(d, out, ctx, keys),
        key=key,
    )
    final = F.commit(out, oc, measures=m, meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command="sheet",
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {SHEET_ROLE: final.relative_to(out).as_posix(), "cached": {SHEET_ROLE: False}}


def postcheck_sheet_dir(d: Path, out: Path, body: Mapping[str, Any]) -> list[F.Finding]:
    p = SafetySheetParams.model_validate(body["params"])
    return post_safety_sheet(d, out, build_ctx(p, out))


__all__ = ["precheck", "run_general", "run_safety_sheet"]
