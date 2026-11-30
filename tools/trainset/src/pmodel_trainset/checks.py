# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·B·T·TC·BD·BL·D·NH·V·VP)
"""trainset 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/trainset.md §7·§8, 공통 §A5.

구현 회차 2·3: `verifiers`·`build`(문서 과제 T6·T7·T8 판례·T9·T10 · QA 과제 T1·T2·T3·T11·T13 · 선호 쌍 T3′ + 경계 B1~B7 + 강화학습 문턱·답 없음 몫).
구현 회차 4: 019 T4·T5·T8 · 해석례 극성 T12 · 사람 검수 관문(inputs.review_passed — review.py) · `sheet`(interp_polarity 틀 — sheetcmd.py).
build 의 시작 전 검사는 전수(입력 재검사 포함)이고, 사후 검사는 자기 checks + 하류 requires 전수(D2-0048) — 통과해야 manifest 를 쓴다.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import boundary as BD
from . import build as BL
from . import bundle as B
from . import calctasks as CT
from . import disposal as DP
from . import doctasks as D
from . import nearhash as NH
from . import prepview as VP
from . import qatasks as QT
from . import review as RV
from . import sheetcmd as SC
from . import trainchecks as T
from . import typechecks as TC
from ._vendor import manifest as M
from ._vendor import pmodel_verify as V
from .meaning import MEASURES_MEANING
from .params import (
    COMMAND_KEYS,
    COMMANDS_IMPLEMENTED,
    LAW_QA_CONTEXT_IMPLEMENTED,
    MODELS,
    OUTDATED,
    POLARITY_BALANCE_IMPLEMENTED,
    QA_TASK_NAMES,
    QUALITY_IMPLEMENTED,
    SHARE_TAGS_OF_TASK,
    SOURCES_ALLOWED,
    TASK_SOURCES,
    TASKS_IMPLEMENTED,
    UNKNOWN_ORIGIN_IMPLEMENTED,
    BuildParams,
    CptParams,
    ExamGenParams,
    ExamGenSheetParams,
    ExamParams,
    ExamPoolParams,
    ExamSheetParams,
    GeneralParams,
    SafetySheetParams,
    SheetParams,
)

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
OUT_TYPE = {
    "build": "sft_jsonl",
    "verifiers": "verifier",
    "sheet": "audit_sheet",
    "cpt": "cpt_qa_jsonl",
    "exam": "exam_sft_jsonl",
    "exam_pool": "exam_pool_jsonl",
    "exam_gen": "exam_gen_sft_jsonl",
    "general": "general_sft_jsonl",
}
BUILD_TYPES = {"sft": "sft_jsonl", "rl": "rl_tasks", "pref": "preference_jsonl"}
NOT_YET: dict[str, str] = {}
#: 이 도구가 강화학습 보상에 쓰는 검증기(입력 묶음의 sha 가 도구 안 사본과 같아야 함 — inputs.verifiers_match)
USED_VERIFIERS = ("exact-1", "set-f1-1", "issue-1", "mrc-1")


def validate(command: str, raw: dict[str, Any]) -> tuple[Any | None, list[F.Finding]]:
    """params.outdated · params.schema — (명령별 모델 | None, 실패)."""
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    mine = set(COMMAND_KEYS[command])
    others = {c: set(ks) for c, ks in COMMAND_KEYS.items() if c != command}
    wrong = sorted(k for k in raw if k not in mine and any(k in ks for ks in others.values()))
    if wrong:
        owners = sorted({c for k in wrong for c, ks in others.items() if k in ks})
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"{command} 명령은 키 {wrong} 를 받지 않습니다(그 키는 {', '.join(owners)} 명령의 것)",
            )
        )
    model = MODELS[command]
    if command == "sheet" and raw.get("frame") == "exam_item":
        model = ExamSheetParams  # 판 3 의 새 틀(판 1 SheetParams 는 그대로 — 끝난 시트 run 의 params 바이트 불변)
    if command == "sheet" and raw.get("frame") == "exam_gen_item":
        model = ExamGenSheetParams  # 판 4 의 새 틀(★ EG1 — 생성 몫 검수 시트)
    if command == "sheet" and raw.get("frame") == "safety_label":
        model = SafetySheetParams  # 판 6 의 새 틀(general — Nemotron 안전 라벨 표본 검수, §21.6)
    try:
        return model.model_validate(raw), f
    except ValidationError as e:
        msgs = "; ".join(
            f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)
        )
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"파라미터가 {command} 명령의 스키마에 맞지 않습니다 — {msgs}",
            )
        )
        return None, f


# ───────────────────────────── build 입력 ─────────────────────────────


@dataclass
class Loaded:
    """build 입력 전부 — 산출물 디렉터리와 읽은 재료."""

    clean: F.Input
    marks: F.Input
    registry: F.Input
    registry_final: F.Input
    blocklist: F.Input
    near_index: F.Input
    verifiers: F.Input
    blocklist_gen: F.Input | None
    qa: F.Input | None
    statute: F.Input | None
    interp_sheet: F.Input | None
    calc_sheet: F.Input | None
    units: list[dict[str, Any]]
    units_final: list[dict[str, Any]]
    bundle: dict[str, Any]

    def all(self) -> list[F.Input]:
        xs = [self.clean, self.marks, self.registry, self.registry_final, self.blocklist]
        xs += [self.near_index, self.verifiers]
        return xs + [
            x
            for x in (self.blocklist_gen, self.qa, self.statute, self.interp_sheet, self.calc_sheet)
            if x is not None
        ]


def load(p: BuildParams, out: Path) -> tuple[Loaded | None, list[F.Finding]]:
    """inputs.manifest · inputs.not_sample — 역할마다 읽고 실패를 모두 모음."""
    s = p.limit is not None
    f: list[F.Finding] = []
    got: dict[str, F.Input | None] = {}
    want = {
        "clean": "clean_text_jsonl",
        "marks": "clean_marks",
        "registry": "id_registry",
        "registry_final": "id_registry",
        "blocklist": "blocklist",
        "near_index": "overlap_index",
        "verifiers": "verifier",
        "blocklist_gen": "blocklist",
        "qa": "qa_jsonl",
        "statute": "clean_text_jsonl",
        "interp_sheet": "audit_sheet",
        "calc_sheet": "audit_sheet",
    }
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
    reg, regf, ver = got["registry"], got["registry_final"], got["verifiers"]
    assert reg is not None and regf is not None and ver is not None
    try:
        bundle = F.read_json(ver.dir / B.FILE)
    except (OSError, ValueError) as e:
        return None, [
            F.Finding("inputs.manifest", "input_missing", f"검증기 묶음을 읽지 못합니다: {e}")
        ]
    return (
        Loaded(
            clean=got["clean"],  # type: ignore[arg-type]
            marks=got["marks"],  # type: ignore[arg-type]
            registry=reg,
            registry_final=regf,
            blocklist=got["blocklist"],  # type: ignore[arg-type]
            near_index=got["near_index"],  # type: ignore[arg-type]
            verifiers=ver,
            blocklist_gen=got["blocklist_gen"],
            qa=got["qa"],
            statute=got["statute"],
            interp_sheet=got["interp_sheet"],
            calc_sheet=got["calc_sheet"],
            units=list(F.iter_shards(reg.dir / "units")),
            units_final=list(F.iter_shards(regf.dir / "units")),
            bundle=bundle,
        ),
        [],
    )


def _block(inp: F.Input) -> tuple[BD.HeldView, set[str]]:
    ids = list(F.iter_shards(inp.dir / "ids"))
    keys = {str(r["key"]) for r in F.iter_shards(inp.dir / "derived")}
    return BD.HeldView.of_blocklist_ids(ids), keys


def near_index(inp: F.Input) -> tuple[NH.NearIndex, Mapping[str, Any]]:
    head = F.read_json(inp.dir / "index.json")
    rules = head.get("rules") if isinstance(head, Mapping) else None
    return NH.NearIndex.from_rows(F.iter_shards(inp.dir / "items"), rules), rules or {}


def boundary(
    ld: Loaded,
    p: BuildParams,
    records: list[dict[str, Any]] | None = None,
    law_docs: list[dict[str, Any]] | None = None,
) -> BD.Boundary:
    """경계 재료. records = QA 기록(exclude_doc 기록 단위의 지문 문서를 문서째로 — GE151), law_docs = 법령 문서(근접 적중 주인 나눔 measure)."""
    bids, bkeys = _block(ld.blocklist)
    gids, gkeys = _block(ld.blocklist_gen) if ld.blocklist_gen is not None else (None, None)
    idx, _rules = near_index(ld.near_index)
    doc_of = {
        str(r["id"]): (r.get("doc_ref") or {}).get("doc_id")
        for r in records or []
        if (r.get("doc_ref") or {}).get("resolved")
    }
    held = BD.HeldView.of_units(ld.units).with_record_docs(doc_of)
    held_final = BD.HeldView.of_units(ld.units_final).with_record_docs(doc_of)
    bids = bids.with_record_docs(doc_of)
    gids = gids.with_record_docs(doc_of) if gids is not None else None
    law_rows = [(str(d["id"]), D.law_name(d), str(d.get("text") or "")) for d in law_docs or []]
    owners = BD.near_owners(idx, law_rows, [held, held_final])
    # 주인을 되짚지 못한 항목 가운데 같은 법령 보존 조와 밴드가 크게 겹치는 것(D2-0510 ③)
    suspect = {
        e: frozenset(d for d, n in m.items() if n >= BD.SUSPECT_BAND_OVERLAP)
        for e, m in BD.near_overlaps(
            idx, law_rows, [held, held_final], owners.keys(), BD.SUSPECT_BAND_OVERLAP
        ).items()
    }
    return BD.Boundary(
        held=held,
        held_final=held_final,
        block_ids=bids,
        block_keys=bkeys,
        gen_ids=gids,
        gen_keys=gkeys,
        near=idx,
        short_min_words=int(p.near_dup.short_min_words or 0),
        answer_token_vocab=list(p.near_dup.answer_token_vocab or []),
        near_owner=owners,
        near_suspect=suspect,
        owners_ready=bool(law_docs),
    )


def read_marks(ld: Loaded) -> VP.Marks:
    return VP.Marks.read(ld.marks.dir)


def view_docs(ld: Loaded, marks: VP.Marks | None = None) -> list[dict[str, Any]]:
    """학습 뷰(prepview, train=True) — 표시 겹이 가리킨 문서·구간을 뺀 글. 빠진 문서는 labels.exclude_reason 이 참."""
    marks = marks if marks is not None else read_marks(ld)
    VP.require_marks(ld.clean.manifest, marks, ld.clean.content_id)
    return list(VP.documents(ld.clean.dir, ld.clean.content_id, marks, train=True))


def statute_docs(ld: Loaded, marks: VP.Marks) -> list[dict[str, Any]]:
    """법령 입력(statute)의 학습 뷰 — 법령 문답의 근거 조 글·민사 인용 조 실재 대조."""
    if ld.statute is None:
        return []
    VP.require_marks(ld.statute.manifest, marks, ld.statute.content_id)
    return list(VP.documents(ld.statute.dir, ld.statute.content_id, marks, train=True))


def qa_marks_cover(ld: Loaded, marks: VP.Marks) -> str | None:
    """QA 입력이 표시 겹 머리의 inputs 에 있나(기록 표시를 읽을 수 있나 — inputs.marks_cover)."""
    if ld.qa is not None and ld.qa.content_id not in marks.inputs:
        return f"표시 겹 {ld.marks.ref} 의 inputs 에 QA 기록 {ld.qa.ref} 가 없습니다 — 기록 위생·평가 겹침 표시를 읽을 수 없음"
    return None


def doc_sources(d: Path) -> set[str]:
    return {str(r.get("source")) for r in F.iter_shards(d / "documents")}


def first_source(d: Path, sub: str) -> str | None:
    for r in F.iter_shards(d / sub):
        return str(r.get("source"))
    return None


def _build_precheck(p: BuildParams, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    bad = [t for t in p.tasks if t not in TASKS_IMPLEMENTED]
    if bad:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"tasks = {', '.join(bad)} 은 이 판에서 구현되지 않았습니다 — 구현된 값: {', '.join(TASKS_IMPLEMENTED)}",
            )
        )
    for key, val, ok in (
        ("law_qa_context", p.law_qa_context, LAW_QA_CONTEXT_IMPLEMENTED),
        ("polarity_balance", p.polarity_balance, POLARITY_BALANCE_IMPLEMENTED),
        ("unknown_origin", p.unknown_origin, UNKNOWN_ORIGIN_IMPLEMENTED),
        *(
            (f"qa_quality.{k}", getattr(p.qa_quality, k), v)
            for k, v in QUALITY_IMPLEMENTED.items()
            if any(t in QA_TASK_NAMES for t in p.tasks)  # QA 품질 기준은 QA 과제가 있을 때만 읽음
        ),
    ):
        if val not in ok:
            f.append(
                F.Finding(
                    "params.implemented",
                    "param_value_not_implemented",
                    f"{key} = {val!r} 은 이 판에서 구현되지 않았습니다 — 구현된 값: {list(ok)}",
                )
            )
    tags = sorted({n for t in p.tasks for n in SHARE_TAGS_OF_TASK.get(t, ())})
    miss = [n for n in tags if n not in p.share_tags_known]
    if miss:
        f.append(
            F.Finding(
                "params.share_tags_known",
                "share_tag_unknown",
                f"이 실행의 과제가 쓰는 경찰 몫 이름 {miss} 가 share_tags_known(config sft.mix.police_share_targets)에 없습니다",
            )
        )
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
        return f
    for inp in (
        ld.clean,
        ld.registry,
        ld.registry_final,
        ld.blocklist,
        ld.blocklist_gen,
        ld.qa,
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
    for x in T.verifier_header(ld.bundle) + T.probes_all_pass(ld.bundle):
        f.append(F.Finding("inputs.boundary_recheck", "input_invalid", f"검증기 묶음: {x}"))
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
    f += shared_boundary_prechecks(ld)
    if "interp_polarity" in p.tasks:
        if ld.interp_sheet is not None:
            for x in RV.sheet_fields(ld.interp_sheet.dir):
                f.append(F.Finding("inputs.boundary_recheck", "input_invalid", f"검수 시트: {x}"))
        f += RV.interp_gate(p.interp_polarity_gate, ld.interp_sheet).findings
    if CT.TASK in p.tasks:
        f += calc_prechecks(p, ld)
    try:
        marks = read_marks(ld)
        view_docs(ld, marks)
        statute_docs(ld, marks)
        why = qa_marks_cover(ld, marks)
        if why:
            f.append(F.Finding("inputs.marks_cover", "input_invalid", why))
    except (ValueError, OSError, KeyError, TypeError) as e:
        f.append(F.Finding("inputs.marks_cover", "input_invalid", str(e)))
    qa_tasks = [t for t in p.tasks if t in QA_TASK_NAMES]
    if qa_tasks and ld.qa is None:
        f.append(
            F.Finding(
                "inputs.manifest",
                "input_missing",
                f"QA 과제 {qa_tasks} 에 QA 기록 입력(qa)이 없습니다 — 레시피 run 의 consumes.qa 에 같은 원천의 반입 QA 산출물을 둡니다",
            )
        )
    need_statute = [t for t in p.tasks if t in ("criminal_statute_qa", "admin_statute_qa")]
    if "civil_judgment_qa" in p.tasks and p.civil_prec_qa == "cited_article_must_exist_in_statute":
        need_statute.append("civil_judgment_qa")
    if need_statute and ld.statute is None:
        f.append(
            F.Finding(
                "inputs.manifest",
                "input_missing",
                f"과제 {need_statute} 는 법령 정제 문서 입력(statute — law-clean)이 있어야 합니다(근거 조 찾기·인용 조 실재 대조 — 계약 §3.1)",
            )
        )
    if "civil_judgment_qa" in p.tasks and "sft" not in p.civil_qa_uses:
        f.append(
            F.Finding(
                "inputs.sources_allowed",
                "source_not_allowed",
                f"원천 aihub_civil 은 설정의 용도 규칙에서 지시학습이 허용되지 않습니다(qa.civil_qa_uses = {list(p.civil_qa_uses)})",
            )
        )
    srcs = doc_sources(ld.clean.dir)
    if len(srcs) > 1:
        f.append(
            F.Finding(
                "inputs.sources_allowed",
                "input_invalid",
                f"정제 문서 {ld.clean.ref} 에 원천이 여럿 {sorted(srcs)} — build 는 원천마다 run 하나(권리 최솟값 전파)",
            )
        )
    for s in sorted(srcs - set(SOURCES_ALLOWED)):
        f.append(
            F.Finding(
                "inputs.sources_allowed",
                "source_not_allowed",
                f"원천 {s} 은 이 도구의 과제 재료로 허용되지 않습니다(계약 §5 「넣지 않는 원천」 — 허용 원천 {list(SOURCES_ALLOWED)})",
            )
        )
    misfit = [t for t in p.tasks if srcs and not srcs <= set(TASK_SOURCES.get(t, ()))]
    if misfit:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"과제 {misfit} 는 원천 {sorted(srcs)} 에 맞지 않습니다(과제 → 원천 표 — 계약 §10 trainset.tasks)",
            )
        )
    if ld.qa is not None:
        qs = first_source(ld.qa.dir, "records")
        if qs is not None and srcs and qs not in srcs:
            f.append(
                F.Finding(
                    "inputs.qa_clean_same_source",
                    "input_invalid",
                    f"QA 기록 원천 {qs} ≠ 정제 문서 원천 {sorted(srcs)}",
                )
            )
    if ld.statute is not None:
        ss = first_source(ld.statute.dir, "documents")
        if ss not in (None, "law"):
            f.append(
                F.Finding(
                    "inputs.statute_is_law",
                    "input_invalid",
                    f"statute 입력의 원천 {ss} — 법령 정제 문서(law)가 아닙니다",
                )
            )
    have = {(v.get("ref"), v.get("sha256")) for v in ld.bundle.get("verifiers") or []}
    for ref in USED_VERIFIERS:
        info = V.REGISTRY[ref]
        if (ref, info.source_sha256) not in have:
            f.append(
                F.Finding(
                    "inputs.verifiers_match",
                    "verifier_mismatch",
                    f"입력 검증기 묶음({ld.verifiers.content_id.split(':')[-1][:12]})의 {ref} sha 가 이 도구 안 사본과 다릅니다",
                )
            )
    for why in F.revoked_problems(out, [x.content_id for x in ld.all()]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for inp in (ld.clean, ld.qa, ld.statute):
        if inp is None:
            continue
        why = F.rights_action_problem(inp, "train")
        if why:
            f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    return f


def calc_prechecks(p: BuildParams, ld: Loaded) -> list[F.Finding]:
    """규칙 계산 과제(T14)의 시작 전 검사 — 규칙당 상한 값 · 계약 상수(규칙표·공휴일 표·계산기) · 규칙표 조가 입력 법령 문서에 있고 글 sha 가 같음
    (inputs.rule_articles_present — 다르면 rule_article_changed) · 검수 시트 꼴 · 관문(review_mismatch)."""
    f: list[F.Finding] = []
    if p.rule_calc.per_rule_max is None:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                "deadline_calc 은 rule_calc.per_rule_max(규칙 하나당 과제 상한 — 강화학습 소량 파일럿의 크기, config trainset.rule_calc)가 있어야 합니다",
            )
        )
    f += [
        F.Finding("inputs.rule_articles_present", "input_invalid", x)
        for x in SC.constant_problems()
    ]
    try:
        marks = read_marks(ld)
        law = CT.LawDocs.of_docs(view_docs(ld, marks) + statute_docs(ld, marks))
        f += [
            F.Finding("inputs.rule_articles_present", "input_invalid", x)
            for x in CT.article_problems(law)
        ]
    except (ValueError, OSError, KeyError, TypeError) as e:
        f.append(F.Finding("inputs.marks_cover", "input_invalid", str(e)))
    if ld.calc_sheet is not None:
        for x in RV.sheet_fields(ld.calc_sheet.dir):
            f.append(
                F.Finding("inputs.boundary_recheck", "input_invalid", f"규칙표 검수 시트: {x}")
            )
    f += RV.calc_gate(p.rule_calc, ld.calc_sheet).findings
    return f


def shared_boundary_prechecks(ld: Any) -> list[F.Finding]:
    """build·sheet 가 같이 쓰는 경계 재료 검사 — v0.1 ⊇ v0 · 차단목록 정규화 판 · 근접 색인 규칙 판(ld = Loaded | SheetIn — 같은 칸 이름)."""
    f: list[F.Finding] = []
    bad_c = BD.contains_problems(ld.units, ld.units_final)
    if bad_c:
        f.append(
            F.Finding(
                "inputs.registry_final_contains",
                "input_invalid",
                f"보존 목록 v0.1 이 v0 를 품지 않습니다({len(bad_c)} 단위) — {bad_c[:3]}",
            )
        )
    for inp in (ld.blocklist, ld.blocklist_gen):
        if inp is None:
            continue
        try:
            nv = F.read_json(inp.dir / "blocklist.json").get("norm_version")
        except (OSError, ValueError, AttributeError) as e:
            nv = f"읽지 못함 {e}"
        if nv != NH.NORM_VERSION:
            f.append(
                F.Finding(
                    "inputs.blocklist_norm",
                    "input_invalid",
                    f"차단목록 {inp.ref} 의 정규화 판 {nv!r} ≠ 이 도구의 열쇠 규칙 {NH.NORM_VERSION}",
                )
            )
    try:
        _idx, rules = near_index(ld.near_index)
        for x in NH.rules_problems(rules):
            f.append(F.Finding("inputs.near_rules_known", "input_invalid", x))
    except (OSError, ValueError, KeyError, TypeError) as e:
        f.append(
            F.Finding("inputs.near_rules_known", "input_invalid", f"근접 색인을 읽지 못함: {e}")
        )
    return f


def sheet_held_problems(keys: Sequence[Mapping[str, Any]], si: SC.SheetIn) -> list[str]:
    """trainset.sheet_no_held_out — 시트 행의 기록·문서가 보존 단위(v0·v0.1)·차단목록 id 층에 없음(계약 §7 「시트 표집 전에도 B1~B5」를 독립으로 다시 봄)."""
    views = [
        BD.HeldView.of_units(si.units),
        BD.HeldView.of_units(si.units_final),
        _block(si.blocklist)[0],
    ]
    if si.blocklist_gen is not None:
        views.append(_block(si.blocklist_gen)[0])
    out = []
    for k in keys:
        qa_id, did = str(k.get("qa_id")), str(k.get("doc_id"))
        if any(v.qa_held(qa_id, [did]) or v.unit_held(did, None) for v in views):
            out.append(f"{k.get('row_id')}: 보존·차단 단위의 기록 {qa_id} 또는 문서 {did}")
    return out


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    if command not in COMMANDS_IMPLEMENTED:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"명령 {command} 은 이 판에서 구현되지 않았습니다 — {NOT_YET.get(command, '뒤 회차')}. "
                f"구현된 명령: {', '.join(COMMANDS_IMPLEMENTED)}",
            )
        )
    p, more = validate(command, raw)
    f += more
    if command == "build" and p is not None and not f:
        f += _build_precheck(p, Path(out))
    if command == "sheet" and p is not None and not f:
        if isinstance(p, ExamSheetParams):
            from . import examcmd  # noqa: PLC0415 — examcmd 가 이 모듈을 import(순환 피함)

            f += examcmd.precheck(p, Path(out))
        elif isinstance(p, ExamGenSheetParams):
            from . import examgencmd  # noqa: PLC0415

            f += examgencmd.precheck(p, Path(out))
        elif isinstance(p, SafetySheetParams):
            from . import generalcmd  # noqa: PLC0415

            f += generalcmd.precheck(p, Path(out))
        else:
            f += SC.precheck(p, Path(out))
    if command == "exam" and p is not None and not f:
        from . import examcmd  # noqa: PLC0415

        f += examcmd.precheck(p, Path(out))
    if command == "cpt" and p is not None and not f:
        from . import cptcmd  # noqa: PLC0415 — cptcmd 가 이 모듈을 import(순환 피함)

        f += cptcmd.precheck(p, Path(out))
    if command == "exam_pool" and p is not None and not f:
        from . import examcmd  # noqa: PLC0415

        f += examcmd.precheck(p, Path(out))
    if command == "exam_gen" and p is not None and not f:
        from . import examgencmd  # noqa: PLC0415

        f += examgencmd.precheck(p, Path(out))
    if command == "general" and p is not None and not f:
        from . import generalcmd  # noqa: PLC0415

        f += generalcmd.precheck(p, Path(out))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ───────────────────────────── 사후 검사 — verifiers ─────────────────────────────


def post_verifiers(
    d: Path, out: Path, results: dict[str, dict[str, Any]] | None = None
) -> list[F.Finding]:
    """verifiers 산출(검증기 묶음)의 사후 검사 — verifier.header · verifier.probes_all_pass · trainset.vendored_same · artifact.*."""
    d = Path(d)
    f: list[F.Finding] = []
    p = d / B.FILE
    try:
        doc = F.read_json(p)
    except (OSError, ValueError) as e:
        return [F.Finding("verifier.header", "postcheck_failed", f"{B.FILE} 를 읽지 못함: {e}")]
    names = sorted(rel for rel, _ in M.content_files(d) if rel != M.RESOLVED_CONFIG_NAME)
    if names != [B.FILE]:
        f.append(
            F.Finding(
                "verifier.header", "postcheck_failed", f"내용 파일 {names} ≠ [{B.FILE}](타입 files)"
            )
        )
    for x in T.verifier_header(doc):
        f.append(F.Finding("verifier.header", "postcheck_failed", x))
    for x in T.probes_all_pass(doc):
        f.append(F.Finding("verifier.probes_all_pass", "postcheck_failed", x))
    res = results if results is not None else B.probe_results()
    again = {ref: {"n": r["n"], "by_kind": r["by_kind"]} for ref, r in res.items()}
    if doc.get("probes") != again:
        f.append(
            F.Finding(
                "verifier.probes_all_pass",
                "postcheck_failed",
                "사본으로 다시 돌린 사전 검증 결과가 묶음의 probes 와 다릅니다",
            )
        )
    for x in B.probe_failures(res):
        f.append(F.Finding("verifier.probes_all_pass", "postcheck_failed", x))
    meas = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    if meas.get("trainset.probes") != doc.get("probes"):
        f.append(
            F.Finding(
                "verifier.probes_all_pass",
                "postcheck_failed",
                "measure trainset.probes 가 묶음의 probes 와 다릅니다",
            )
        )
    for x in B.same_as_vendored(doc):
        f.append(F.Finding("trainset.vendored_same", "postcheck_failed", x))
    return f + F.common_postcheck(d, MEASURE_NAMES)


# ───────────────────────────── 사후 검사 — build ─────────────────────────────


@dataclass
class BuildCtx:
    """사후 검사 재료 — 실행이 쓴 입력·뷰·결과(다시 짓기 대조용)."""

    p: BuildParams
    ld: Loaded
    docs: list[dict[str, Any]]
    orig_excluded: dict[str, str | None]
    bd: BD.Boundary
    built: BL.Built
    input_is_sample: bool
    qa: BL.QaIn | None = None
    marks: VP.Marks | None = None
    rebuilt: BL.Built | None = None
    #: 검수 관문 — 과제 → 상태(passed·pending·failed) 또는 과제 → {규칙 id: 상태}(T14) · measure trainset.review 값
    review: dict[str, Any] | None = None
    review_info: dict[str, Any] | None = None
    #: 규칙 계산 재료(T14 — 과제가 없으면 None)
    calc: BL.CalcIn | None = None


def build_of(ctx: BuildCtx) -> BL.Built:
    """실행·사후 검사(다시 짓기)가 같은 인수로 부르는 짓기."""
    return BL.build(
        ctx.docs,
        ctx.orig_excluded,
        ctx.bd,
        list(ctx.p.tasks),
        seed=ctx.p.seed,
        limit=ctx.p.limit,
        input_is_sample=ctx.input_is_sample,
        qa=ctx.qa,
        review=ctx.review,
        calc=ctx.calc,
    )


def _sub(d: Path) -> list[dict[str, Any]]:
    return list(F.iter_shards(Path(d) / "records"))


def _training_checks(role: str, d: Path, out: Path, ctx: BuildCtx) -> dict[str, list[str]]:
    """공통 레코드 검사(typechecks 사본의 training_jsonl 판정 — 쓰기 전이라 parent 를 직접 줌)."""
    texts = [ctx.ld.clean.dir] + ([ctx.ld.statute.dir] if ctx.ld.statute else [])
    given = {"id_registry": [ctx.ld.registry.dir], "clean_text_jsonl": texts}
    rep = TC.Report(TC.BOUNDARY["training_jsonl"])
    TC._check_training(Path(d), rep, out, given)  # noqa: SLF001 — 같은 판정을 이름만 바꿔 씀(사본은 고치지 않음)
    got = rep.problems()
    if role == "rl":
        got.pop(
            "messages.roles", None
        )  # 강화학습은 마지막 턴이 user — messages.prompt_roles 가 대신
    return got


def _pref_checks(d: Path, ctx: BuildCtx) -> dict[str, list[str]]:
    rep = TC.Report(
        ["layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique",
         "record.order_by_id", "text.nfc", "split.no_registered_units", "record.lineage"]
    )  # fmt: skip
    for x in TC.layout_problems(d, [], ["records"]):
        rep.add("layout.records_shards", x)
    rows = TC.read_shard_records(d, "records", rep)
    for r in rows:
        if not (
            isinstance(r.get("id"), str)
            and all(isinstance(r.get(k), list) for k in ("prompt", "chosen", "rejected"))
            and isinstance(r.get("meta"), dict)
        ):
            rep.add(
                "record.required_fields",
                f"{r.get('id')!r}: id·prompt·chosen·rejected·meta 꼴이 아님",
            )
        if not TC.nfc_ok(r):
            rep.add("text.nfc", f"{r.get('id')}: NFC 가 아닌 문자열")
    TC.order_checks(rows, "id", rep, "record.id_unique", "record.order_by_id")
    for x in TC.split_problems(rows, ctx.ld.units):
        rep.add("split.no_registered_units", x)
    excl = TC.doc_exclusion(ctx.ld.clean.dir)
    if ctx.ld.statute is not None:
        excl.update(TC.doc_exclusion(ctx.ld.statute.dir))
    for x in TC.lineage_problems(rows, excl):
        rep.add("record.lineage", x)
    return rep.problems()


def post_build(d: Path, out: Path, role: str, ctx: BuildCtx) -> list[F.Finding]:
    """build 산출(sft·rl·pref) 사후 검사 — 자기 checks + 하류 requires 전수 + 도구 고유 검사."""
    d = Path(d)
    f: list[F.Finding] = []

    def add(name: str, msgs: list[str]) -> None:
        if msgs:
            more = f" …그 밖 {len(msgs) - 5}건" if len(msgs) > 5 else ""
            f.append(F.Finding(name, "postcheck_failed", "; ".join(msgs[:5]) + more))

    found = _pref_checks(d, ctx) if role == "pref" else _training_checks(role, d, out, ctx)
    for k, v in found.items():
        add(k, v)
    rows = _sub(d)
    want = {"sft": ctx.built.sft, "rl": ctx.built.rl, "pref": ctx.built.pref}[role]
    if role != "pref":
        add("record.required_fields", T.extra_meta_problems(rows, rl=role == "rl"))
    if role == "sft":
        add("task.enums", T.task_enums(rows, ctx.p.share_tags_known))
        add("trainset.sections_cut", sections_cut_problems(rows))
    if role == "rl":
        add("trainset.sections_cut", sections_cut_problems(rows))
        add("messages.prompt_roles", T.prompt_roles(rows))
        add(
            "reward.fields",
            T.reward_fields(rows, list((ctx.ld.bundle.get("aliases") or {}).keys())),
        )
        add("reward.gold_passes", T.gold_passes(rows, V.REGISTRY))
        add("reward.verifier_in_bundle", T.verifier_in_bundle(rows, ctx.ld.bundle))
        add(
            "trainset.answer_not_in_prompt",
            [
                f"{r['id']}: 정답 글이 프롬프트에 있음"
                for r in rows
                if BL.in_prompt(D.answer_text(r["meta"]["reward"]["expected"]), rl_check_text(r))
            ],
        )
        meas = F.read_json(d / M.MEASURES_NAME)
        add(
            "trainset.chance_below",
            T.chance_below(rows, BL.CHANCE_MAX, meas.get("trainset.chance")),
        )
    if role == "pref":
        add("pair.roles", T.pair_roles(rows))
        add("pair.distinct", T.pair_distinct(rows))
        add("pair.enums", T.pair_enums(rows))
    add("split.no_registered_docs", T.no_registered_docs(rows, ctx.ld.units))
    add("split.no_registered_records", T.no_registered_records(rows, ctx.ld.units))
    bids, bkeys = _block(ctx.ld.blocklist)
    add("split.no_blocklist_hit", T.no_blocklist_hit(rows, bkeys, bids, NH.derived_keys))
    if ctx.ld.blocklist_gen is not None:
        gids, gkeys = _block(ctx.ld.blocklist_gen)
        add("split.no_blocklist_hit", T.no_blocklist_hit(rows, gkeys, gids, NH.derived_keys))
    # 도구 고유 — 다시 짓기·근접 전수·표시 겹·장부·절대경로·규칙 계산 프롬프트
    # 셋(sft·rl·pref)이 같은 다시 짓기를 대조(한 실행 안에서 한 번 — 입력에서 처음부터 다시 지음)
    if ctx.rebuilt is None:
        ctx.rebuilt = build_of(ctx)
    again = ctx.rebuilt
    if rows != want or rows != {"sft": again.sft, "rl": again.rl, "pref": again.pref}[role]:
        f.append(
            F.Finding(
                "trainset.rederive",
                "postcheck_failed",
                f"입력에서 다시 지은 {role} 레코드가 산출과 다릅니다(산출 {len(rows)} · 다시 지음 {len({'sft': again.sft, 'rl': again.rl, 'pref': again.pref}[role])})",
            )
        )
    near = []
    for r in rows:
        qa = r["meta"].get("qa") or {}
        res = NH.near_check(
            str(qa.get("question") or ""),
            near_options(r),
            ctx.bd.near,
            short_min_words=ctx.bd.short_min_words,
            answer_token_vocab=ctx.bd.answer_token_vocab,
        )
        if res.near and not near_relaxed_row(r, ctx.bd):
            near.append(f"{r['id']}: 봉인 문항 근접({res.how})")
    add("trainset.near_recheck", near)
    dropped = {
        str(x["id"]) for x in ctx.docs if (x.get("labels") or {}).get("exclude_reason") is not None
    }
    if ctx.qa is not None and ctx.qa.statute is not None:
        dropped |= {
            did
            for did, x in ctx.qa.statute.docs.items()
            if (x.get("labels") or {}).get("exclude_reason") is not None
        }
    # 중복 표시로만 빠진 지문 문서의 MRC 과제(D2-0505 ⑥)·019 죄명·참조조문 과제(대표가 이 원천 밖 — D2-0520 ④)는 다시 쓴 것 —
    # 같은 판정(qatasks.dup_only_passage)을 문서 표시로 다시 함
    dup_ok: set[str] = set()
    dup_ok_019: set[str] = set()
    allowed = [
        r
        for r in rows
        if QT.dup_passage_allowed(str(r.get("task_name")), str(r["meta"].get("source")))
    ]
    if ctx.marks is not None and allowed:
        cid = ctx.ld.clean.content_id
        own = {str(x["id"]) for x in ctx.docs}
        dup_ok = {
            str(x["id"])
            for x in ctx.docs
            if str(x["id"]) in dropped
            and QT.dup_only_passage(x, ctx.marks.get(cid, "doc", str(x["id"])))
        }
        dup_ok_019 = {
            str(x["id"])
            for x in ctx.docs
            if str(x["id"]) in dropped
            and QT.dup_only_passage(x, ctx.marks.get(cid, "doc", str(x["id"])), rep_outside=own)
        }

    def dup_reused(r: Mapping[str, Any]) -> bool:
        t, src, did = (
            str(r.get("task_name")),
            str(r["meta"].get("source")),
            r["meta"]["source_doc_id"],
        )
        if t in QT.DUP_PASSAGE_TASKS:
            return did in dup_ok
        return QT.dup_passage_allowed(t, src) and did in dup_ok_019

    marked = [
        f"{r['id']}: 학습 뷰에서 빠진 문서 {r['meta']['source_doc_id']} 의 과제"
        for r in rows
        if r["meta"]["source_doc_id"] in dropped and not dup_reused(r)
    ]
    if ctx.ld.qa is not None and ctx.marks is not None:
        qcid = ctx.ld.qa.content_id
        for r in rows:
            ref = r["meta"].get("qa_ref") or {}
            mk = ctx.marks.get(qcid, "record", str(ref.get("qa_id"))) if ref else None
            if mk is not None and (
                VP.mark_drop(mk) or ((mk.get("eval") or {}).get("kind") == "passage")
            ):
                marked.append(f"{r['id']}: 표시 겹이 학습에서 뺀 QA 기록 {ref.get('qa_id')}")
    add("trainset.marks_recheck", marked)
    # 검수 관문(계약 §5.9) — 통과 전에는 관문 과제(T14 는 그 규칙)의 레코드가 하나도 없어야 함(다시 짓기와 별도로 직접 봄)
    add(
        "trainset.rederive",
        [
            f"{r['id']}: 검수 관문을 통과하지 않은 과제(규칙)의 레코드"
            for r in rows
            if r.get("task_name") in QT.REVIEW_TASKS and gate_of_row(ctx.review, r) != "passed"
        ],
    )
    if role != "pref":
        add("trainset.calc_prompt_unique", T.calc_prompt_unique(rows))
    meas = F.read_json(d / M.MEASURES_NAME)
    add("trainset.ledger_closure", F.ledger_closure_problems(meas.get("trainset.ledger")))
    add("trainset.no_absolute_paths", F.no_absolute_paths_problems(d, out))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def gate_of_row(review: Mapping[str, Any] | None, r: Mapping[str, Any]) -> str:
    """레코드 하나의 관문 상태 — T14 는 레코드 id 의 규칙 id(deadline_calc:<문서>:<조>:<규칙>:<틀>:<기산일>)로 규칙 단위 상태를 찾음."""
    st = (review or {}).get(str(r.get("task_name")), "pending")
    if isinstance(st, Mapping):
        return str(st.get(str(r.get("id")).rsplit(":", 3)[1], "pending"))
    return str(st)


def near_relaxed_row(r: Mapping[str, Any], bd: BD.Boundary) -> bool:
    """근접 다시 대조에서 이 레코드의 근접 적중을 완화로 봐 줄 수 있나(D2-0505 ④) — T9 이고 걸린 봉인 항목의 법령이 이 레코드의 법령 문서와 같지 않을 때만.
    build 와 같은 판정(`Boundary.near_relaxed`)을 레코드의 질문·보기·법령 문서(meta.source_doc_id)로 다시 함 — 같은 법령 항목에 걸리면 완화가 아니라 오류."""
    qa = (r.get("meta") or {}).get("qa") or {}
    return (
        bd.near_relaxed(
            str(r.get("task_name")),
            str(qa.get("question") or ""),
            near_options(r),
            str((r.get("meta") or {}).get("source_doc_id")),
        )
        is not None
    )


def sections_cut_problems(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """trainset.sections_cut — 019 주문 라벨(T4) 프롬프트에 문서 머리·주문 구간이 남았나(지시학습·강화학습) · 115 지시학습 지문에 정답이 든 구간이 남았나: 헤딩 줄 `## 참조조문`·`## 판결요지`·`## 재결요지`(D2-0505 ⑤·D2-0510 ②)와
    재결문 `## 이유` 안 「관계법령」 소절(D2-0510 ②) — 뺀 글에 같은 판정을 다시 대어 더 뺄 것이 남지 않았는지 봄."""
    heads = {f"## {n}" for n in QT.ANSWER_SECTIONS}
    out = []
    for r in rows:
        if (
            r.get("task_name") == "disposition_labels"
        ):  # 019 T4 — 문서 머리·주문 구간을 지웠나(TS-13)
            why = DP.cut_problem(str(r["messages"][0]["content"]))
            if why:
                out.append(f"{r['id']}: {why}")
            continue
        if not str(r.get("task_name", "")).startswith("aihub_115"):
            continue
        user = str(r["messages"][0]["content"])
        left = sorted(h for h in heads if any(ln.strip() == h for ln in user.split("\n")))
        if left:
            out.append(f"{r['id']}: 지문에 {left} 구간이 남음")
        elif QT.cut_answer_sections(user.rsplit("\n\n질문: ", 1)[0])[1]:
            out.append(f"{r['id']}: 지문에 「관계법령」 소절이 남음")
    return out


def rl_check_text(r: Mapping[str, Any]) -> str:
    """강화학습 「정답이 프롬프트에 있나」를 볼 글 — 지문 과제(embedded·doc)는 질문(meta.qa.question)만, 그 밖은 프롬프트 전체(build.rl_leak 과 같은 규칙)."""
    meta = r.get("meta") or {}
    if ((meta.get("context") or {}).get("mode")) in ("embedded", "doc"):
        return str((meta.get("qa") or {}).get("question") or "")
    return str(r["messages"][0]["content"])


def near_options(r: Mapping[str, Any]) -> list[str]:
    """근접 다시 대조의 보기 — build 가 대조한 것과 같게: meta.qa.options(QA 보기·T2′) · T9 보기 줄 · T7 극성 둘 · 그 밖 없음."""
    qa = (r.get("meta") or {}).get("qa") or {}
    if r.get("chosen") is None and isinstance(qa.get("options"), list):
        return [str(o.get("text")) for o in qa["options"]]
    if r.get("task_name") == "holding_polarity":
        return list(D.POLARITY_OPTIONS)
    if r.get("task_name") == "article_number" and "reward" not in (r.get("meta") or {}):
        return [ln[3:] for ln in r_options(r)]
    return []


def r_options(r: Mapping[str, Any]) -> list[str]:
    """4지 지시학습 레코드의 보기 줄(「A. 제5조」 꼴) — 근접 다시 대조용."""
    user = str(r["messages"][0]["content"])
    return [ln for ln in user.split("\n") if len(ln) > 3 and ln[0] in D.LETTERS and ln[1:3] == ". "]


def build_ctx(p: BuildParams, out: Path) -> BuildCtx:
    ld, f = load(p, out)
    if ld is None:
        raise F.Fail(f[0].error, f[0].message, f[0].item, findings=f)
    marks = read_marks(ld)
    docs = view_docs(ld, marks)
    sdocs = statute_docs(ld, marks)
    records = (
        sorted(F.iter_shards(ld.qa.dir / "records"), key=lambda r: str(r["id"]))
        if ld.qa is not None
        else []
    )
    law_docs = [
        d for d in [*docs, *sdocs] if (d.get("metadata") or {}).get("doc_kind") == "law_main"
    ]
    qa = None
    if ld.qa is not None:
        qcid = ld.qa.content_id
        qa = BL.QaIn(
            records=records,
            mark_of=lambda rid: marks.get(qcid, "record", rid),
            doc_mark_of=lambda did: marks.get(ld.clean.content_id, "doc", did),
            statute=QT.StatuteIndex.of_docs(sdocs) if sdocs else None,
            opts=QT.Opts(
                law_qa_context=p.law_qa_context,
                qa_quality=p.qa_quality.model_dump(),
                civil_prec_qa=p.civil_prec_qa,
                llm_policy=p.llm_generated_policy.model_dump(),
                unknown_origin=p.unknown_origin,
                police_ministries=tuple(p.police_ministries),
                mrc_pairs=p.mrc_unanswerable_pairs,
            ),
            statute_excluded=TC.doc_exclusion(ld.statute.dir) if ld.statute is not None else {},
        )
    review: dict[str, Any] = {}
    review_info: dict[str, Any] | None = None
    calc = None
    if CT.TASK in p.tasks:
        cg = RV.calc_gate(p.rule_calc, ld.calc_sheet)
        if cg.findings:
            raise F.Fail(
                cg.findings[0].error,
                cg.findings[0].message,
                cg.findings[0].item,
                findings=cg.findings,
            )
        # 판정이 있으면 규칙 단위(채택 규칙만 passed), 없으면 과제 전체 pending
        review[CT.TASK] = dict(cg.units) if cg.units else cg.status
        review_info = {**(review_info or {}), CT.TASK: cg.info}
        assert p.rule_calc.per_rule_max is not None
        calc = BL.CalcIn(CT.LawDocs.of_docs(law_docs), int(p.rule_calc.per_rule_max))
    if "interp_polarity" in p.tasks:
        gate = RV.interp_gate(p.interp_polarity_gate, ld.interp_sheet)
        if gate.findings:
            raise F.Fail(
                gate.findings[0].error,
                gate.findings[0].message,
                gate.findings[0].item,
                findings=gate.findings,
            )
        review["interp_polarity"] = gate.status
        review_info = {**(review_info or {}), "interp_polarity": gate.info}
    return BuildCtx(
        p=p,
        ld=ld,
        docs=docs,
        orig_excluded=TC.doc_exclusion(ld.clean.dir),
        bd=boundary(ld, p, records, law_docs),
        built=BL.Built(),
        input_is_sample=M.is_sample_artifact(ld.clean.manifest, ld.clean.dir),
        qa=qa,
        marks=marks,
        review=review,
        review_info=review_info,
        calc=calc,
    )


def postcheck(artifact_dir: Path, *, out: Path | None = None) -> list[F.Finding]:
    """개발 명령 `postcheck <산출물 디렉터리>` — 기존 산출물 단독 재검사."""
    d = Path(artifact_dir).resolve()
    m = M.read_manifest(d)
    if m is None:
        return [
            F.Finding(
                "artifact.files_listed", "artifact_check_failed", f"manifest 가 없습니다: {d}"
            )
        ]
    out = Path(out) if out is not None else d.parents[2]
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    command = str(body["command"])
    if command == "verifiers":
        return post_verifiers(d, out)
    if command == "build":
        p = BuildParams.model_validate(body["params"])
        ctx = build_ctx(p, out)
        ctx.built = build_of(ctx)
        return post_build(d, out, str(body["role"]), ctx)
    if command == "sheet" and (body.get("params") or {}).get("frame") == "exam_item":
        from . import examcmd, examgate  # noqa: PLC0415

        ExamSheetParams.model_validate(body["params"])
        return [
            F.Finding("sheet.fields", "postcheck_failed", x) for x in examgate.sheet_fields(d)
        ] + F.common_postcheck(d, [*MEASURE_NAMES, *examcmd.EXAM_MEASURES])
    if command == "sheet" and (body.get("params") or {}).get("frame") == "exam_gen_item":
        from . import examgencmd  # noqa: PLC0415

        return examgencmd.postcheck_sheet_dir(d, out, body)
    if command == "sheet" and (body.get("params") or {}).get("frame") == "safety_label":
        from . import generalcmd  # noqa: PLC0415

        return generalcmd.postcheck_sheet_dir(d, out, body)
    if command == "general":
        from . import generalcmd  # noqa: PLC0415

        GeneralParams.model_validate(body["params"])
        return generalcmd.postcheck_dir(d, out, body)
    if command == "exam_pool":
        from . import exampoolcmd  # noqa: PLC0415

        ExamPoolParams.model_validate(body["params"])
        return exampoolcmd.postcheck_dir(d, out, body)
    if command == "exam_gen":
        from . import examgencmd  # noqa: PLC0415

        ExamGenParams.model_validate(body["params"])
        return examgencmd.postcheck_dir(d, out, body)
    if command == "exam":
        from . import examcmd  # noqa: PLC0415

        xp = ExamParams.model_validate(body["params"])
        xctx = examcmd.build_ctx(xp, out)
        xctx.built = examcmd.build_of(xctx)
        return examcmd.post_exam(d, out, xctx)
    if command == "sheet":
        sp = SheetParams.model_validate(body["params"])
        return SC.post_sheet(d, out, SC.build_ctx(sp, out), MEASURE_NAMES)
    if command == "cpt":
        from . import cptcmd  # noqa: PLC0415

        cp = CptParams.model_validate(body["params"])
        cctx = cptcmd.build_ctx(cp, out)
        cctx.built = cptcmd.build_of(cctx)
        return cptcmd.post_cpt(d, out, cctx)
    return [
        F.Finding(
            "params.implemented",
            "param_value_not_implemented",
            f"명령 {command} 의 사후 검사는 이 판에서 구현되지 않았습니다",
        )
    ]
