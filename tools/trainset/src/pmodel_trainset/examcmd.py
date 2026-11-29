# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(BD·C·CC·E·F·G·M·NH·T·TC·VP·X) · 한글 문장부호
"""`exam` 명령과 `sheet --frame exam_item` — 원천 하나(법령·판례) → 기출꼴 4지 지시학습 `exam_sft_jsonl` · 꼴별 검수 시트(docs/tools/trainset.md §22 — 계약 판 3).

시작 전 검사(전수): 파라미터 · 입력 manifest·표본 · 입력 경계 재검사(build 와 같음) · 원천(법령·판례 하나) · 판례 run 의 statute ·
출제 법령 목록 sha(`inputs.statute_ids_sha`) · 경찰 몫 이름(`params.share_tags_known`) · 검수 판정 파일(`inputs.review_matches`) · 철회 · 권리.
사후 검사: 타입 checks(exam.*)·requires(response.answer_line_gold · sft_jsonl 상속 split.*·record.lineage) 전부 + 도구 고유(`trainset.exam_rederive`·근접·표시 겹·장부·절대경로)
— 통과해야 manifest(D2-0048). 지름길 문턱(exam.cue_balance)을 어기면 `cue_imbalance`(exit 2).
"""

from __future__ import annotations

import hashlib
import re
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import _frame as F
from . import checks as C
from . import cptcmd as CC
from . import exam as E
from . import examgate as G
from . import examrules as X
from . import nearhash as NH
from . import prepview as VP
from . import trainchecks as T
from . import typechecks as TC
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, ExamParams, ExamSheetParams

ROLE = "exam"
OUT_TYPE = "exam_sft_jsonl"
#: exam 명령에만 있는 measure 이름(다른 명령의 measures.json 바이트를 바꾸지 않음 — 판 3)
EXAM_MEASURES = (
    "trainset.exam.counts",
    "trainset.exam.ledger",
    "trainset.exam.choice_key_positions",
    "trainset.exam.cue",
    "trainset.exam.option_chars",
    "trainset.exam.subjects",
    "trainset.exam.reuse",
    "trainset.exam.review",
    "trainset.rule_version",
    # ★ EX2(§22.32.2) 한 문장 안 모순 금지 셈
    "trainset.exam.cohere",
    "trainset.exam.cohere_exhausted",
)
_STATUTE_ID = re.compile(r"^\d{6}$")


# ───────────────────────────── 입력 ─────────────────────────────


@dataclass
class ExamLoaded:
    """exam·시트 입력 — build 의 Loaded 와 같은 칸 이름(경계 재료 함수를 같이 씀)."""

    clean: F.Input
    marks: F.Input
    registry: F.Input
    registry_final: F.Input
    blocklist: F.Input
    near_index: F.Input
    blocklist_gen: F.Input | None
    statute: F.Input | None
    exam_review: F.Input | None
    units: list[dict[str, Any]]
    units_final: list[dict[str, Any]]
    #: ★ EX1c 법령 run 만 — 판례 run 산출(법령 문항 상한 = 판례 문항 × law_per_case_max)
    exam_case: F.Input | None = None
    #: ★ EG1 exam_gen·시트(exam_gen_item) — 참 후보 풀 · 채택된 거짓 문장 · 생성 몫 검수 시트
    pool: F.Input | None = None
    gen_false: F.Input | None = None
    exam_gen_review: F.Input | None = None

    def all(self) -> list[F.Input]:
        xs = [
            self.clean,
            self.marks,
            self.registry,
            self.registry_final,
            self.blocklist,
            self.near_index,
        ]
        return xs + [
            x
            for x in (
                self.blocklist_gen,
                self.statute,
                self.exam_review,
                self.exam_case,
                self.pool,
                self.gen_false,
                self.exam_gen_review,
            )
            if x is not None
        ]


def _clean_ref(p: Any) -> Any:
    """정제 문서 참조 — 시트 틀(exam_item·exam_gen_item)은 sheet_clean 하나, 나머지 명령은 clean."""
    return p.sheet_clean[0] if hasattr(p, "sheet_clean") else p.clean


def load(p: ExamParams | ExamSheetParams, out: Path) -> tuple[ExamLoaded | None, list[F.Finding]]:
    s = p.limit is not None
    want: dict[str, tuple[str, Any]] = {
        "clean": ("clean_text_jsonl", _clean_ref(p)),
        "marks": ("clean_marks", p.marks),
        "registry": ("id_registry", p.registry),
        "registry_final": ("id_registry", p.registry_final),
        "blocklist": ("blocklist", p.blocklist),
        "near_index": ("overlap_index", p.near_index),
        "blocklist_gen": ("blocklist", p.blocklist_gen),
        "statute": ("clean_text_jsonl", p.statute),
        "exam_review": ("audit_sheet", getattr(p, "exam_review", None)),
        "exam_case": ("exam_sft_jsonl", getattr(p, "exam_case", None)),
        "pool": ("exam_pool_jsonl", getattr(p, "pool", None)),
        "gen_false": ("exam_false_jsonl", getattr(p, "gen_false", None)),
        "exam_gen_review": ("audit_sheet", getattr(p, "exam_gen_review", None)),
    }
    got: dict[str, F.Input | None] = {}
    f: list[F.Finding] = []
    for role, (typ, ref) in want.items():
        if ref is None:
            got[role] = None
            continue
        rname = "sheet_clean" if (role == "clean" and hasattr(p, "sheet_clean")) else role
        try:
            got[role] = F.load_input(
                out, rname, ref.model_dump(), expect_type=typ, consumer_is_sample=s
            )
        except F.Fail as e:
            f += e.findings
    if f:
        return None, f
    reg, regf = got["registry"], got["registry_final"]
    assert reg is not None and regf is not None
    return (
        ExamLoaded(
            clean=got["clean"],  # type: ignore[arg-type]
            marks=got["marks"],  # type: ignore[arg-type]
            registry=reg,
            registry_final=regf,
            blocklist=got["blocklist"],  # type: ignore[arg-type]
            near_index=got["near_index"],  # type: ignore[arg-type]
            blocklist_gen=got["blocklist_gen"],
            statute=got["statute"],
            exam_review=got["exam_review"],
            exam_case=got["exam_case"],
            pool=got["pool"],
            gen_false=got["gen_false"],
            exam_gen_review=got["exam_gen_review"],
            units=list(F.iter_shards(reg.dir / "units")),
            units_final=list(F.iter_shards(regf.dir / "units")),
        ),
        [],
    )


def case_items(inp: F.Input) -> tuple[int, list[str]]:
    """★ EX1c 판례 run 산출 → (문항 수, 문제). 기록마다 meta.task.family = case 여야 함."""
    n, bad = 0, 0
    for r in F.iter_shards(inp.dir / "records"):
        n += 1
        bad += ((r.get("meta") or {}).get("task") or {}).get("family") != "case"
    return n, (
        [
            f"exam_case {inp.ref} 의 기록 {bad} 개가 판례(case) 문항이 아님 — 판례 run 의 exam 산출을 줍니다"
        ]
        if bad
        else []
    )


def case_problems(inp: F.Input, src: str | None) -> list[str]:
    if src != "law":
        return ["exam_case(판례 run 산출 — 법령 문항 상한의 기준)는 법령 run 만 받습니다"]
    return case_items(inp)[1]


def statute_ids(
    path: str, want: str, *, cwd: Path | None = None
) -> tuple[frozenset[str] | None, list[str]]:
    """경찰 출제 법령 ID 목록(mix sftmix.statute_list 와 같은 파일 규칙 — 저장소 뿌리 기준 상대 경로 TSV, 첫 칸 법령ID 6 자리, sha256 = 파일 바이트)."""
    rel = Path(path)
    if rel.is_absolute() or ".." in rel.parts:
        return None, [f"경찰 출제 법령 목록 경로 {path!r} 는 저장소 뿌리 기준 상대 경로여야 합니다"]
    try:
        raw = ((cwd or Path.cwd()) / rel).read_bytes()
    except OSError as e:
        return None, [f"경찰 출제 법령 목록 {path} 를 읽지 못함(저장소 뿌리 기준) — {e}"]
    got = hashlib.sha256(raw).hexdigest()
    if got != want.split(":", 1)[-1]:
        return None, [
            f"경찰 출제 법령 목록 {path} 의 sha256 {got[:12]} ≠ 설정 {want.split(':', 1)[-1][:12]} — 목록 파일이 바뀌었으면 설정의 sha256 을 사람이 고칩니다"
        ]
    rows = [ln for ln in raw.decode("utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    if not rows or rows[0].split("\t", 1)[0].strip() != "법령ID":
        return None, [f"경찰 출제 법령 목록 {path} 의 머리 줄 첫 칸이 「법령ID」가 아님"]
    ids = [ln.split("\t", 1)[0].strip() for ln in rows[1:]]
    bad = [x for x in ids if not _STATUTE_ID.match(x)]
    dup = sorted(k for k, n in Counter(ids).items() if n > 1)
    if bad or dup or not ids:
        return None, [
            f"경찰 출제 법령 목록 {path}: 6 자리가 아닌 값 {bad[:3]} · 겹친 값 {dup[:3]} · 행 {len(ids)}"
        ]
    return frozenset(ids), []


def precheck(p: ExamParams | ExamSheetParams, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    nd = [k for k in ("short_min_words", "answer_token_vocab") if getattr(p.near_dup, k) is None]
    if nd:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"near_dup 의 {nd} 가 비었습니다 — 근접 대조(B4)의 짧은 글 규칙 값(config holdout.near_dup)",
            )
        )
    if isinstance(p, ExamParams) and X.SHARE_TAG not in p.share_tags_known:
        f.append(
            F.Finding(
                "params.share_tags_known",
                "share_tag_unknown",
                f"exam 이 쓰는 경찰 몫 이름 {X.SHARE_TAG!r} 이 share_tags_known(config sft.mix.police_share_extra_targets) 에 없습니다 — 그 목록에 더하는 것은 사람 값입니다(계약 §22.3)",
            )
        )
    _ids, why = statute_ids(p.police_statute_ids_path, p.police_statute_ids_sha256)
    f += [F.Finding("inputs.statute_ids_sha", "input_invalid", x) for x in why]
    ld, more = load(p, out)
    f += more
    if ld is None:
        return f
    srcs = C.doc_sources(ld.clean.dir)
    allowed = allowed_sources(p)
    if len(srcs) != 1 or next(iter(srcs)) not in allowed:
        what = (
            "기출꼴 문항(exam)은 법령(law)·판례(precedent) 원천 하나씩만 받습니다(계약 §22.3)"
            if allowed is E.SOURCES
            else "기출꼴 생성 몫(exam_pool·exam_gen)은 법령·판례·경찰대학 교재(police_textbook)·경찰 업무 매뉴얼(police_manual) 원천 하나씩만 받습니다(계약 §22.22.1)"
        )
        f.append(
            F.Finding(
                "inputs.sources_allowed",
                "source_not_allowed",
                f"정제 문서 {ld.clean.ref} 의 원천 {sorted(srcs)} — {what}",
            )
        )
    src = next(iter(srcs)) if len(srcs) == 1 else None
    if src == "precedent" and ld.statute is None:
        f.append(
            F.Finding(
                "inputs.statute_present",
                "input_invalid",
                "판례 run 에는 statute(법령 정제 문서 — 주제 장·조 제목과 대조 풀)가 있어야 합니다(계약 §22.11)",
            )
        )
    if ld.exam_case is not None:
        f += [
            F.Finding("inputs.exam_case", "input_invalid", x)
            for x in case_problems(ld.exam_case, src)
        ]
    if src is not None and src != "precedent" and ld.statute is not None:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"statute 는 판례 run 만 받습니다 — {src} run 에는 주지 않습니다(계약 §22.11)",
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
        C.view_docs(ld, marks)  # type: ignore[arg-type]
        if ld.statute is not None:
            C.statute_docs(ld, marks)  # type: ignore[arg-type]
    except (ValueError, OSError, KeyError, TypeError) as e:
        f.append(F.Finding("inputs.marks_cover", "input_invalid", str(e)))
    if isinstance(p, ExamParams):
        _rv, bad, _k = G.gate(
            p.review_filled_path, p.review_filled_sha256, ld.exam_review, src,
            X.EDITS_OF.get(E.SOURCES.get(src or "", ""), ()), p.review_sample_n, p.review_max_upper,
            **gate_units(p),
        )  # fmt: skip
        f += bad
    for why2 in F.revoked_problems(out, [x.content_id for x in ld.all()]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why2))
    for inp in (ld.clean, ld.statute):
        if inp is None:
            continue
        w = F.rights_action_problem(inp, "train")
        if w:
            f.append(F.Finding("rights.train_allowed", "rights_action_denied", w))
    return f


def gate_units(p: ExamParams) -> dict[str, Any]:
    """★ EX2 관문 셈 단위·보류 꼴(사람 결정 D2-0737 ①② — 파라미터 기본값 = 그 결정 값) · ★ EX5 판정자 결합 방식(§22.32.11 ⑤ — 기본 union)."""
    return {
        "answer_unit": p.review_answer_defect_unit,
        "easy_unit": p.review_easy_defect_unit,
        "deferred": tuple(p.review_shapes_deferred),
        "combine": p.review_combine,
    }


def allowed_sources(p: Any) -> Mapping[str, str]:
    """명령이 받는 원천 — exam·exam_item 시트 = 법령·판례(E.SOURCES), 생성 몫(exam_pool·exam_gen·exam_gen_item 시트) = 넷(★ EG1)."""
    from . import exampool as EP  # noqa: PLC0415 — exampool 이 exam 을 import(순환 피함)

    return E.SOURCES if isinstance(p, ExamParams | ExamSheetParams) else EP.POOL_SOURCES


# ───────────────────────────── 실행 재료 ─────────────────────────────


@dataclass
class ExamCtx:
    p: ExamParams | ExamSheetParams
    ld: ExamLoaded
    ein: E.ExamIn
    bd: Any
    review: E.Review
    review_keys: dict[str, Any]
    source: str | None
    input_is_sample: bool
    built: E.ExamBuilt | None = None
    rebuilt: E.ExamBuilt | None = None


def build_ctx(p: ExamParams | ExamSheetParams, out: Path) -> ExamCtx:
    ld, f = load(p, out)
    if ld is None:
        raise F.Fail(f[0].error, f[0].message, f[0].item, findings=f)
    ids, why = statute_ids(p.police_statute_ids_path, p.police_statute_ids_sha256)
    if ids is None:
        raise F.Fail("input_invalid", why[0], "inputs.statute_ids_sha")
    marks = VP.Marks.read(ld.marks.dir)
    docs = C.view_docs(ld, marks)  # type: ignore[arg-type]
    sdocs = C.statute_docs(ld, marks) if ld.statute is not None else []  # type: ignore[arg-type]
    cuts, _fallback = CC.cuts_of(ld, docs)  # type: ignore[arg-type]
    src = E.source_of(docs)
    law_docs = [
        d
        for d in (docs if src == "law" else sdocs)
        if (d.get("metadata") or {}).get("doc_kind") == "law_main"
    ]
    bd = C.boundary(ld, p, None, law_docs)  # type: ignore[arg-type]
    kinds = X.EDITS_OF.get(E.SOURCES.get(src or "", ""), ())
    if isinstance(p, ExamParams):
        review, bad, keys = G.gate(
            p.review_filled_path,
            p.review_filled_sha256,
            ld.exam_review,
            src,
            kinds,
            p.review_sample_n,
            p.review_max_upper,
            **gate_units(p),
        )
        if bad:
            raise F.Fail(bad[0].error, bad[0].message, bad[0].item, findings=bad)
    else:
        review, keys = E.Review("pending"), {}
    return ExamCtx(
        p=p,
        ld=ld,
        ein=E.ExamIn(
            docs=docs,
            statute_docs=sdocs,
            orig_excluded=TC.doc_exclusion(ld.clean.dir),
            cuts=cuts,
            # ★ EX1c: 목록 밖 법령을 이 명령에만 더함(config trainset.exam.extra_statutes — 기본 빈 목록)
            listed=ids | frozenset(p.extra_statutes),
            police_jur=police_jurisdiction(p.police_statute_ids_path),
            # ★ EX1e 판례 참 문장 선고 연도 하한(config trainset.exam.prec_min_year — 기본 1990)
            prec_min_year=p.prec_min_year,
        ),
        bd=bd,
        review=review,
        review_keys=keys,
        source=src,
        input_is_sample=M.is_sample_artifact(ld.clean.manifest, ld.clean.dir),
    )


def subjects_of(ctx: ExamCtx) -> E.Subjects:
    """★ EX1b 과목 몫 — 파라미터 subjects + 출제 법령 목록 칸 「소관경찰청」(priority_police_jurisdiction 이면 우선 법령에 더함)."""
    sj = ctx.p.subjects
    pri = frozenset(sj.priority_law_ids) | (
        ctx.ein.police_jur if sj.priority_police_jurisdiction else frozenset()
    )
    return E.Subjects(
        civil=frozenset(sj.civil_law_ids), civil_share_max=sj.civil_share_max, priority=pri
    )


def police_jurisdiction(path: str, *, cwd: Path | None = None) -> frozenset[str]:
    """출제 법령 목록 칸 「소관경찰청」 = 1 인 법령 ID(sha 대조는 statute_ids 가 먼저 함). 칸이 없으면 빈 집합."""
    raw = ((cwd or Path.cwd()) / path).read_text(encoding="utf-8")
    rows = [ln.split("\t") for ln in raw.splitlines() if ln.strip() and not ln.startswith("#")]
    head = [h.strip() for h in rows[0]]
    if "소관경찰청" not in head:
        return frozenset()
    j = head.index("소관경찰청")
    return frozenset(r[0].strip() for r in rows[1:] if len(r) > j and r[j].strip() == "1")


def law_cap(ctx: ExamCtx) -> dict[str, Any] | None:
    """★ EX1c 법령 문항 상한 = floor(판례 문항 × law_per_case_max) — exam_case 가 있는 법령 run 만(아니면 None)."""
    ec = getattr(ctx.ld, "exam_case", None)
    if ec is None or ctx.source != "law":
        return None
    n, _bad = case_items(ec)
    r = float(getattr(ctx.p, "law_per_case_max", 1.5))
    return {"case_items": n, "law_per_case_max": r, "cap": int(n * r + 1e-9)}


def build_of(ctx: ExamCtx) -> E.ExamBuilt:
    mx = getattr(ctx.p, "max_items", None)
    cap = law_cap(ctx)
    if cap is not None:
        mx = cap["cap"] if mx is None else min(mx, cap["cap"])
    o = E.build(
        ctx.ein,
        ctx.bd,
        ctx.review,
        seed=ctx.p.seed,
        limit=ctx.p.limit,
        max_items=mx,
        input_is_sample=ctx.input_is_sample,
        subjects=subjects_of(ctx),
        in_force_on=ctx.p.in_force_on,
    )
    if ctx.review_keys:
        # 판정한 시트의 문항이 지금 다시 지은 관문 앞 문항과 같은가(같은 입력·같은 규칙이면 같은 id·같은 보기 글) — 다르면 다른 문항을 판정한 것
        now = {it.id: it for it in o.pre_gate}
        stale = []
        for k in ctx.review_keys.values():
            it = now.get(str(k.get("item_id")))
            mine = (
                None
                if it is None
                else [
                    X.LETTERS[it.key],
                    E.render_assistant(it),
                    [op.edit.as_json() if op.edit is not None else None for op in it.options],
                ]
            )
            if mine != [k.get("key"), k.get("response"), k.get("edits")]:
                stale.append(str(k.get("row_id")))
        if stale:
            raise F.Fail(
                "review_mismatch",
                f"검수 시트의 행 {len(stale)} 개가 지금 입력·규칙으로 다시 지은 문항과 다릅니다(다른 입력으로 뽑은 시트) — {stale[:3]}. 지금 입력으로 시트를 다시 뽑아 판정을 다시 받습니다",
                G.ITEM,
            )
    return o


def _name(bundle: Mapping[str, Any], src: str) -> str:
    return str((bundle.get("outputs") or {}).get(ROLE) or f"{src.replace('_', '-')}-trainset-exam")


def parents_of(ld: ExamLoaded) -> list[dict[str, str]]:
    return [
        {"role": "clean", "content_id": ld.clean.content_id},
        *([{"role": "statute", "content_id": ld.statute.content_id}] if ld.statute else []),
        {"role": "marks", "content_id": ld.marks.content_id},
        {"role": "registry", "content_id": ld.registry.content_id},
        {"role": "blocklist", "content_id": ld.blocklist.content_id},
    ]


def run_exam(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    """exam — 원천 하나 → 기출꼴 문항 산출 하나(계약 §22.11). 계약 판 3 을 적음."""
    p = ExamParams.model_validate(raw)
    params = p.model_dump(mode="json")
    ctx = build_ctx(p, out)
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    ld = ctx.ld
    parents = parents_of(ld)
    src = ctx.source or "empty"
    body = F.resolved_body(role=ROLE, command="exam", params=params, cache_ignore=CACHE_IGNORE)
    key = F.derivation_key(body, parents)
    name = _name(bundle, src)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    ctx.built = build_of(ctx)
    o = ctx.built
    names = [*C.MEASURE_NAMES, *EXAM_MEASURES]
    m: dict[str, Any] = dict.fromkeys(names)
    m.update(E.measures(o, ctx.review, E.SOURCES.get(src)))
    m["trainset.exam.counts"]["law_cap"] = law_cap(ctx)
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
        (d / M.LOGS_DIR).mkdir(parents=True, exist_ok=True)
        (d / M.LOGS_DIR / "dropped.jsonl").write_text(
            "".join(F.dumps(x) + "\n" for x in dropped_log(o)), encoding="utf-8"
        )
        write_overruled(d, o.overruled)

    def post(d: Path) -> list[F.Finding]:
        fs = post_exam(d, out, ctx)
        if fs and all(x.error == "cue_imbalance" for x in fs):
            raise F.Fail(
                "cue_imbalance", "; ".join(f"{x.item}: {x.message}" for x in fs), findings=fs
            )
        return fs

    oc = F.Outcome(ROLE, OUT_TYPE, name, body, parents, rights, write, post, key=key,
                   extra_logs={"prep_view.json": VP.diagnostics(ctx.ein.docs)})  # fmt: skip
    final = F.commit(out, oc, measures=m, meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command="exam",
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def write_overruled(d: Path, ov: X.Overruled | None) -> None:
    """★ EG1 logs/overruled.jsonl — 변경된 판례 목록(사건번호 · 변경한 문서 · 신호 · 이 원천의 그 사건 문서). 판례 run 만."""
    if ov is None:
        return
    (d / M.LOGS_DIR).mkdir(parents=True, exist_ok=True)
    (d / M.LOGS_DIR / "overruled.jsonl").write_text(
        "".join(F.dumps(x) + "\n" for x in ov.log_rows()), encoding="utf-8"
    )


def dropped_log(o: E.ExamBuilt) -> list[dict[str, Any]]:
    """logs/dropped.jsonl — 문항 버림 이름별 수(표본 id 는 관문·균형·상한으로 빠진 문항 앞 5)."""
    return [
        {"stage": "items", "name": n, "count": int(o.item_dropped.get(n, 0))} for n in E.ITEM_DROPS
    ] + [
        {"stage": "sentences", "name": n, "count": int(o.sent_dropped.get(n, 0))}
        for n in E.SENT_DROPS
    ]


# ───────────────────────────── 사후 검사 ─────────────────────────────


def options_problems(rows: Sequence[Mapping[str, Any]]) -> dict[str, list[str]]:
    """exam.options_four · exam.key_consistent · response.answer_line_gold — 레코드만 봄."""
    four, key, gold = [], [], []
    for r in rows:
        rid = r.get("id")
        ex = (r.get("meta") or {}).get("exam") or {}
        opts = ex.get("options") or []
        msgs = r.get("messages") or []
        user = msgs[0].get("content", "") if msgs else ""
        ans = msgs[-1].get("content", "") if msgs else ""
        if len(opts) != 4 or [o.get("letter") for o in opts] != list(X.LETTERS):
            four.append(f"{rid}: 보기가 넷(A~D 차례)이 아님")
            continue
        texts = [str(o.get("text")) for o in opts]
        if len({X.nz(t) for t in texts}) != 4:
            four.append(f"{rid}: 보기 글이 서로 다르지 않음")
        lines = user.split("\n")
        shown = [ln[3:] for ln in lines if len(ln) > 3 and ln[:3] in ("A. ", "B. ", "C. ", "D. ")]
        if shown != texts:
            four.append(f"{rid}: 사용자 턴의 보기 글이 options[].text 와 다름")
        truths = [o.get("truth") for o in opts]
        sk = ex.get("stem_kind")
        k = ex.get("key")
        want_t = False if sk == "neg" else True if sk == "pos" else None
        if (
            want_t is None
            or k not in X.LETTERS
            or truths.count(want_t) != 1
            or truths[X.LETTERS.index(k)] is not want_t
        ):
            key.append(f"{rid}: stem_kind {sk} 와 truth 배치 {truths}·정답 {k} 가 맞지 않음")
        elif ((r.get("meta") or {}).get("qa") or {}).get("answer") != texts[X.LETTERS.index(k)]:
            key.append(f"{rid}: qa.answer 가 정답 보기 글과 다름")
        al = ans.split("\n")
        if not al or al[-1] != f"답: {k}":
            gold.append(f"{rid}: 마지막 줄이 「답: {k}」 가 아님")
        for i, o in enumerate(opts):
            want = f"{X.LETTERS[i]}. {'옳은' if o.get('truth') else '틀린'} 설명이다."
            if i >= len(al) or not al[i].startswith(want):
                gold.append(f"{rid}: 보기 줄 {X.LETTERS[i]} 의 옳음/틀림이 truth 와 다름")
                break
    return {
        "exam.options_four": four,
        "exam.key_consistent": key,
        "response.answer_line_gold": gold,
    }


def origin_problems(
    rows: Sequence[Mapping[str, Any]],
    view: Mapping[str, str],
    topic_of: Mapping[str, str | None],
    kinds: Sequence[str] = X.EX_EDITS_V1,
) -> dict[str, list[str]]:
    """exam.origin_text · exam.edit_single_site · exam.topic_single — 정제 문서 학습 뷰 글과 대조."""
    otext, single, topic = [], [], []
    for r in rows:
        rid = r.get("id")
        ex = r["meta"]["exam"]
        units = set()
        for o in ex["options"]:
            g = o["origin"]
            t = view.get(str(g["doc_id"]))
            s, e = g["start"], g["end"]
            orig = t[s:e] if t is not None and type(s) is int and type(e) is int else None
            units.add((g["doc_id"], g.get("unit_key")))
            if orig is None:
                otext.append(f"{rid}: 출처 문서 {g['doc_id']} 가 정제 문서 학습 뷰에 없음")
                continue
            ed = o.get("edit")
            if o["truth"]:
                if ed is not None or o["text"] != orig:
                    otext.append(f"{rid}: 참 보기 글이 원 구간 글과 바이트 같지 않음")
                continue
            if not isinstance(ed, Mapping):
                otext.append(f"{rid}: 거짓 보기에 변형 기록이 없음")
                continue
            a0, a1 = ed.get("at", [None, None])
            if not (type(a0) is int and type(a1) is int and s <= a0 <= a1 <= e) or t[
                a0:a1
            ] != ed.get("from"):
                otext.append(f"{rid}: 변형 자리 at·from 이 원 구간 글과 맞지 않음")
                continue
            new = t[s:a0] + str(ed.get("to")) + t[a1:e]
            if new != o["text"]:
                otext.append(f"{rid}: 거짓 보기 글 ≠ 원 구간에 한 자리 바꿈을 적용한 글")
            if ed.get("from") == ed.get("to") or new == orig:
                single.append(f"{rid}: 바꾼 곳이 없음")
            if X.neg_count(new) > X.neg_count(orig):
                single.append(f"{rid}: 거짓 보기가 부정 표지를 더함(「않」을 넣어 만든 거짓)")
            if ed.get("kind") not in kinds:
                single.append(f"{rid}: 변형 꼴 {ed.get('kind')!r} 가 생산자 변형 표 밖")
        if len(units) != 4:
            topic.append(f"{rid}: 네 출처가 서로 다른 조(법령)·문서(판례)가 아님")
        tks = {
            (
                topic_of.get(
                    "{}#{}-{}".format(
                        o["origin"]["doc_id"], o["origin"]["start"], o["origin"]["end"]
                    ),
                    topic_of.get(str(o["origin"]["doc_id"]), "?"),
                )
                if ex["topic_key"] and topic_of
                else None
            )
            for o in ex["options"]
        }
        if topic_of and tks != {ex["topic_key"]}:
            topic.append(
                f"{rid}: 네 출처의 주제 {sorted(map(str, tks))} ≠ topic_key {ex['topic_key']}"
            )
    return {"exam.origin_text": otext, "exam.edit_single_site": single, "exam.topic_single": topic}


def topic_map(ctx: ExamCtx) -> dict[str, str | None]:
    """출처 → 주제(독립 재계산). 법령 = 문서 id → 법령ID. 판례(★ EX1e ex-item-4) = 문장 열쇠 「<문서>#<시작>-<끝>」 → 「법령ID:제N조」
    (판결요지 항목의 참조조문 조 — X.sentence_topics)."""
    out: dict[str, str | None] = {}
    if ctx.source == "law":
        for d in ctx.ein.docs:
            ld = X.LawDoc.of(d)
            if ld is not None:
                out[ld.id] = ld.law_id
        return out
    laws = E._law_index(ctx.ein.statute_docs, ctx.ein.listed)  # noqa: SLF001 — 같은 도구의 색인
    for d in ctx.ein.docs:
        if not isinstance(X.precedent_topic(d, laws, ctx.ein.listed), tuple):
            continue
        for (s, e), t in X.sentence_topics(d, laws, ctx.ein.listed).items():
            out[f"{d['id']}#{s}-{e}"] = t[0] if t is not None else None
    return out


def post_exam(d: Path, out: Path, ctx: ExamCtx) -> list[F.Finding]:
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
    rows = list(F.iter_shards(d / "records"))
    add("record.required_fields", T.extra_meta_problems(rows, rl=False))
    add(
        "record.required_fields",
        [
            f"{r.get('id')}: meta.exam 이 없음"
            for r in rows
            if not isinstance((r.get("meta") or {}).get("exam"), Mapping)
        ],
    )
    rows = [r for r in rows if isinstance((r.get("meta") or {}).get("exam"), Mapping)]
    add("task.enums", T.task_enums(rows, getattr(ctx.p, "share_tags_known", [])))
    for k, v in options_problems(rows).items():
        add(k, v)
    view = {str(x["id"]): str(x.get("text") or "") for x in ctx.ein.docs}
    for k, v in origin_problems(rows, view, topic_map(ctx)).items():
        add(k, v)
    # 네 출처 모두 보존 목록(v0·v0.1)·차단목록 id 층에 없음(정답 출처만 보는 소비자 대조를 넷으로 넓힘)
    views = [ctx.bd.held, ctx.bd.held_final, ctx.bd.block_ids] + (
        [ctx.bd.gen_ids] if ctx.bd.gen_ids is not None else []
    )
    reg = []
    for r in rows:
        for o in r["meta"]["exam"]["options"]:
            g = o["origin"]
            if any(v.unit_held(str(g["doc_id"]), g.get("unit_key")) for v in views):
                reg.append(
                    f"{r['id']}: 보기 {o['letter']} 의 출처 ({g['doc_id']}, {g.get('unit_key')}) 가 보존·차단 단위"
                )
    add("exam.origins_unregistered", reg)
    add("exam.cue_balance", E.cue_problems(E.cue_stats(rows)), error="cue_imbalance")
    add("split.no_registered_docs", T.no_registered_docs(rows, ld.units))
    add("split.no_registered_records", T.no_registered_records(rows, ld.units))
    bids, bkeys = C._block(ld.blocklist)  # noqa: SLF001
    add("split.no_blocklist_hit", T.no_blocklist_hit(rows, bkeys, bids, NH.derived_keys))
    if ld.blocklist_gen is not None:
        gids, gkeys = C._block(ld.blocklist_gen)  # noqa: SLF001
        add("split.no_blocklist_hit", T.no_blocklist_hit(rows, gkeys, gids, NH.derived_keys))
    # 도구 고유 — 입력에서 처음부터 다시 지어 바이트 대조
    if ctx.rebuilt is None:
        ctx.rebuilt = build_of(ctx)
    want = ctx.built.records if ctx.built is not None else None
    if rows != ctx.rebuilt.records or (want is not None and rows != want):
        add(
            "trainset.exam_rederive",
            [
                f"입력에서 다시 지은 레코드가 산출과 다릅니다(산출 {len(rows)} · 다시 지음 {len(ctx.rebuilt.records)})"
            ],
        )
    adopted = set(ctx.review.adopted)
    add(
        "trainset.exam_rederive",
        [f"{r['id']}: 검수에서 채택되지 않은 꼴의 거짓 보기" for r in rows
         if {(o.get("edit") or {}).get("kind") for o in r["meta"]["exam"]["options"] if o.get("edit")} - adopted],
    )  # fmt: skip
    near = []
    for r in rows:
        q = r["meta"]["qa"]["question"]
        # ★ EX1b: 문항 짓기와 같은 대조 글(발문 틀 글을 뺀 주제 + 보기 넷 — exam.near_question)
        stem = E.near_question(r["meta"]["task"]["family"], q.split("\n\n", 1)[0])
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
            elif any(g["start"] < p < g["end"] for p in ctx.ein.cuts.get(did) or []):
                marked.append(f"{r['id']}: 출처 구간이 학습 뷰가 지운 자리에 걸침")
    add("trainset.marks_recheck", marked)
    meas = F.read_json(d / M.MEASURES_NAME)
    add("trainset.ledger_closure", F.ledger_closure_problems(meas.get("trainset.ledger")))
    add("trainset.no_absolute_paths", F.no_absolute_paths_problems(d, out))
    return f + F.common_postcheck(d, [*C.MEASURE_NAMES, *EXAM_MEASURES])


# ───────────────────────────── sheet --frame exam_item ─────────────────────────────

SHEET_ROLE = "sheet"


def run_exam_sheet(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    """sheet --frame exam_item — 관문 앞 문항에서 변형 꼴마다 표본(계약 §22.9 ②). 계약 판 3 을 적음(판 1 틀 둘은 판 1 그대로)."""
    p = ExamSheetParams.model_validate(raw)
    params = p.model_dump(mode="json")
    ctx = build_ctx(p, out)
    ld = ctx.ld
    parents = [{"role": "sheet_clean", "content_id": ld.clean.content_id},
               *([{"role": "statute", "content_id": ld.statute.content_id}] if ld.statute else [])]  # fmt: skip
    body = F.resolved_body(
        role=SHEET_ROLE, command="sheet", params=params, cache_ignore=CACHE_IGNORE
    )
    key = F.derivation_key(body, parents)
    src = ctx.source or "empty"
    name = str(
        (bundle.get("outputs") or {}).get(SHEET_ROLE)
        or f"{src.replace('_', '-')}-trainset-exam-sheet"
    )
    hit = F.cached(out, key, name)
    if hit is not None:
        return {SHEET_ROLE: hit.relative_to(out).as_posix(), "cached": {SHEET_ROLE: True}}
    ctx.built = build_of(ctx)
    kinds = X.EDITS_OF.get(E.SOURCES.get(src, ""), ())
    picks = G.sample(ctx.built.pre_gate, kinds, p.review_sample_n, p.seed)
    rows, keys = G.rows_of(picks, p.seed)
    m: dict[str, Any] = dict.fromkeys([*C.MEASURE_NAMES, *EXAM_MEASURES])
    m["trainset.sheet_rows"] = len(rows)
    m["trainset.exam.review"] = {
        "frame": G.FRAME,
        "sample_n": p.review_sample_n,
        "rows_by_kind": {k: sum(1 for x in picks if x[0] == k) for k in kinds},
        "available_by_kind": {
            k: sum(1 for it in ctx.built.pre_gate if k in it.kinds) for k in kinds
        },
    }
    m["trainset.rule_version"] = dict(X.RULES)
    m["trainset.wall_seconds"] = round(time.monotonic() - t0, 3)
    m["trainset.peak_rss_mb"] = F.peak_rss_mb()

    def write(d: Path) -> None:
        F.write_json(d / "sheet.json", {"stage": "trainset_exam", "seed": p.seed, "frame": G.FRAME, "model": None,
                                         "counts": {"accepted": len(rows), "rejected_c1": 0, "rejected_c2": 0, "corrupted": 0}})  # fmt: skip
        F.write_sharded(d / "rows", rows)
        F.write_sharded(d / "key", keys)
        (d / "form").mkdir(parents=True, exist_ok=True)
        (d / "form" / "judgments.jsonl").write_text(
            G.agent_template([r["row_id"] for r in rows]), encoding="utf-8"
        )
        (d / "form" / "judgments.tsv").write_text(G.human_template(rows, keys), encoding="utf-8")

    def post(d: Path) -> list[F.Finding]:
        fs = [F.Finding("sheet.fields", "postcheck_failed", x) for x in G.sheet_fields(d)]
        held = []
        views = [ctx.bd.held, ctx.bd.held_final, ctx.bd.block_ids]
        for k in F.iter_shards(Path(d) / "key"):
            for g in k["origins"]:
                if any(v.unit_held(str(g["doc_id"]), g.get("unit_key")) for v in views):
                    held.append(
                        f"{k['row_id']}: 출처 ({g['doc_id']}, {g.get('unit_key')}) 가 보존·차단 단위"
                    )
        if held:
            fs.append(
                F.Finding("trainset.sheet_no_held_out", "postcheck_failed", "; ".join(held[:5]))
            )
        fs += [
            F.Finding("trainset.no_absolute_paths", "postcheck_failed", x)
            for x in F.no_absolute_paths_problems(d, out)
        ]
        return fs + F.common_postcheck(d, [*C.MEASURE_NAMES, *EXAM_MEASURES])

    rights = F.rights_min([x.manifest for x in (ld.clean, ld.statute) if x is not None])
    oc = F.Outcome(SHEET_ROLE, "audit_sheet", name, body, parents, rights, write, post, key=key)
    final = F.commit(out, oc, measures=m, meaning=MEASURES_MEANING, argv=argv, bundle=bundle, command="sheet",
                     ignored={k: raw[k] for k in CACHE_IGNORE if k in raw})  # fmt: skip
    return {SHEET_ROLE: final.relative_to(out).as_posix(), "cached": {SHEET_ROLE: False}}
