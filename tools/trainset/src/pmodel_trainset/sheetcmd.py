# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·BL·C·IP·QT·RV·TC·VP)
"""`sheet` 명령 — 사람 검수 시트(audit_sheet). 구현 회차 4: `interp_polarity` 틀(해석례 극성 — docs/tools/trainset.md §3.3·§5.9·§7).

시트 행 = build 가 해석례 극성(T12)으로 낼 후보(경계 B1~B5·과제 판정을 다 지난 것 — build 와 **같은 함수** `build.build` 를 관문만 열고 부름) 가운데
sha256(`sheet:<seed>:<기록 id>`) 순 앞 `sample_n` 개(config `trainset.interp_polarity_gate.sample_n`). 사람에게 보이는 칸(rows) = 질의요지 본문·회답 첫 문장,
정답 열쇠(key) = 규칙 판정(극성·시작어·판 `pol-1`)·기록 id·원천·문서 id. 빈 양식 form/judgments.tsv = row_id · verdict · error_kind · reviewer.
"""

from __future__ import annotations

import hashlib
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _frame as F
from . import build as BL
from . import interp as IP
from . import prepview as VP
from . import qatasks as QT
from . import review as RV
from . import typechecks as TC
from ._vendor import manifest as M
from .params import CACHE_IGNORE, INTERP_SOURCES, SheetParams

ROLE = "sheet"
NAME = {"interp_polarity": "trainset-interp-polarity-sheet"}
TASK = "interp_polarity"
#: build 의 관문 상태 표에 이 값을 주면 관문을 지나감(시트는 관문 앞 후보를 뽑는 단계)
OPEN = "open"


@dataclass
class SheetIn:
    """sheet 입력 — 원천마다 (QA 기록, 정제 문서) 짝과 경계 재료(checks.boundary 가 읽는 이름과 같은 칸)."""

    pairs: list[tuple[str, F.Input, F.Input]]  # (원천, qa, clean)
    marks: F.Input
    registry: F.Input
    registry_final: F.Input
    blocklist: F.Input
    near_index: F.Input
    blocklist_gen: F.Input | None
    units: list[dict[str, Any]]
    units_final: list[dict[str, Any]]

    def all(self) -> list[F.Input]:
        xs = [x for _s, q, c in self.pairs for x in (q, c)]
        xs += [self.marks, self.registry, self.registry_final, self.blocklist, self.near_index]
        return xs + ([self.blocklist_gen] if self.blocklist_gen is not None else [])


@dataclass
class SheetCtx:
    p: SheetParams
    si: SheetIn
    rows: list[dict[str, Any]] = field(default_factory=list)
    keys: list[dict[str, Any]] = field(default_factory=list)
    ledger: dict[str, Any] = field(default_factory=dict)
    sample: dict[str, Any] | None = None


def _first_source(d: Path, sub: str) -> str | None:
    for r in F.iter_shards(d / sub):
        return str(r.get("source"))
    return None


def load(p: SheetParams, out: Path) -> tuple[SheetIn | None, list[F.Finding]]:
    """inputs.manifest · inputs.not_sample · 원천 짝 맞추기(inputs.qa_clean_same_source·inputs.sources_allowed)."""
    s = p.limit is not None
    f: list[F.Finding] = []
    got: dict[str, Any] = {}

    def one(role: str, ref: Any, typ: str) -> F.Input | None:
        try:
            return F.load_input(out, role, ref.model_dump(), expect_type=typ, consumer_is_sample=s)
        except F.Fail as e:
            f.extend(e.findings)
            return None

    qas = [one(f"sheet_qa[{i}]", r, "qa_jsonl") for i, r in enumerate(p.sheet_qa or [])]
    cls = [
        one(f"sheet_clean[{i}]", r, "clean_text_jsonl") for i, r in enumerate(p.sheet_clean or [])
    ]
    for role, typ in (
        ("marks", "clean_marks"),
        ("registry", "id_registry"),
        ("registry_final", "id_registry"),
        ("blocklist", "blocklist"),
        ("near_index", "overlap_index"),
    ):
        got[role] = one(role, getattr(p, role), typ)
    gen = (
        one("blocklist_gen", p.blocklist_gen, "blocklist") if p.blocklist_gen is not None else None
    )
    if not qas or not cls:
        f.append(
            F.Finding(
                "inputs.manifest",
                "input_missing",
                "interp_polarity 틀은 형사·행정 QA 기록(sheet_qa)과 정제 문서(sheet_clean)가 하나 이상씩 있어야 합니다(계약 §3.3)",
            )
        )
    if f:
        return None, f
    by_src: dict[str, F.Input] = {}
    for c in cls:
        assert c is not None
        src = _first_source(c.dir, "documents") or "?"
        if src in by_src:
            f.append(
                F.Finding(
                    "inputs.qa_clean_same_source", "input_invalid", f"정제 문서 원천 {src} 가 둘"
                )
            )
        by_src[src] = c
    pairs: list[tuple[str, F.Input, F.Input]] = []
    for q in qas:
        assert q is not None
        src = _first_source(q.dir, "records") or "?"
        if src not in INTERP_SOURCES:
            f.append(
                F.Finding(
                    "inputs.sources_allowed",
                    "source_not_allowed",
                    f"원천 {src} 은 interp_polarity 틀의 재료가 아닙니다(형사·행정 해석례만 — {list(INTERP_SOURCES)})",
                )
            )
        elif src not in by_src:
            f.append(
                F.Finding(
                    "inputs.qa_clean_same_source",
                    "input_invalid",
                    f"QA 기록 원천 {src} 와 짝인 정제 문서(sheet_clean)가 없습니다",
                )
            )
        elif any(x[0] == src for x in pairs):
            f.append(
                F.Finding(
                    "inputs.qa_clean_same_source", "input_invalid", f"QA 기록 원천 {src} 가 둘"
                )
            )
        else:
            pairs.append((src, q, by_src[src]))
    extra = sorted(set(by_src) - {x[0] for x in pairs})
    if extra:
        f.append(
            F.Finding(
                "inputs.qa_clean_same_source",
                "input_invalid",
                f"짝인 QA 기록이 없는 정제 문서 원천 {extra}",
            )
        )
    if f:
        return None, f
    return (
        SheetIn(
            pairs=sorted(pairs, key=lambda x: x[0]),
            marks=got["marks"],
            registry=got["registry"],
            registry_final=got["registry_final"],
            blocklist=got["blocklist"],
            near_index=got["near_index"],
            blocklist_gen=gen,
            units=list(F.iter_shards(got["registry"].dir / "units")),
            units_final=list(F.iter_shards(got["registry_final"].dir / "units")),
        ),
        [],
    )


def precheck(p: SheetParams, out: Path) -> list[F.Finding]:
    """sheet 시작 전 검사 전수 — 틀·관문 값·근접 규칙 값·입력·경계 재검사·보존 판·차단목록·색인 규칙·표시 겹·철회·권리."""
    from . import checks as C  # noqa: PLC0415 — checks 가 이 모듈을 부름(순환 피함)

    f: list[F.Finding] = []
    if p.frame != "interp_polarity":
        return [
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"frame = {p.frame} 은 이 판에서 구현되지 않았습니다(rule_table 틀은 구현 회차 5) — 구현된 값: ['interp_polarity']",
            )
        ]
    if p.interp_polarity_gate is None:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                "interp_polarity 틀은 interp_polarity_gate(표본 크기 sample_n — config trainset.interp_polarity_gate)가 있어야 합니다",
            )
        )
    if (
        p.near_dup is None
        or p.near_dup.short_min_words is None
        or p.near_dup.answer_token_vocab is None
    ):
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                "near_dup 의 short_min_words·answer_token_vocab 가 있어야 합니다 — 근접 대조(B4)의 짧은 글 규칙 값(config holdout.near_dup)",
            )
        )
    si, more = load(p, out)
    f += more
    if si is None:
        return f
    for inp in [
        si.registry,
        si.registry_final,
        si.blocklist,
        si.blocklist_gen,
        *(x for _s, q, c in si.pairs for x in (q, c)),
    ]:
        if inp is None:
            continue
        f += TC.findings(
            inp.manifest["type"],
            inp.dir,
            out=out,
            error="input_invalid",
            item="inputs.boundary_recheck",
        )
    for src, _q, c in si.pairs:
        pc = {
            x["content_id"] for x in c.manifest.get("parents") or [] if x.get("role") == "registry"
        }
        if si.registry.content_id not in pc:
            f.append(
                F.Finding(
                    "inputs.registry_same",
                    "input_invalid",
                    f"정제 문서 {c.ref}({src}) 를 만들 때의 보존 ID 판 {sorted(pc)} ≠ 이 실행의 registry {si.registry.content_id}",
                )
            )
    f += C.shared_boundary_prechecks(si)
    try:
        marks = VP.Marks.read(si.marks.dir)
        for _src, q, c in si.pairs:
            VP.require_marks(c.manifest, marks, c.content_id)
            if q.content_id not in marks.inputs:
                f.append(
                    F.Finding(
                        "inputs.marks_cover",
                        "input_invalid",
                        f"표시 겹 {si.marks.ref} 의 inputs 에 QA 기록 {q.ref} 가 없습니다 — 기록 위생·평가 겹침 표시를 읽을 수 없음",
                    )
                )
    except (ValueError, OSError, KeyError, TypeError) as e:
        f.append(F.Finding("inputs.marks_cover", "input_invalid", str(e)))
    for why in F.revoked_problems(out, [x.content_id for x in si.all()]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for _src, q, c in si.pairs:
        for inp in (q, c):
            why = F.rights_action_problem(inp, "train")
            if why:
                f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    return f


def candidates(
    p: SheetParams, si: SheetIn
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any] | None]:
    """원천마다 build 와 같은 함수로 T12 후보를 지음(관문만 열고) → (지시학습 레코드 전부, 장부, 표본 셈)."""
    from . import checks as C  # noqa: PLC0415

    marks = VP.Marks.read(si.marks.dir)
    rows: list[dict[str, Any]] = []
    by_input: dict[str, Any] = {}
    samples: list[dict[str, Any]] = []
    for src, q, c in si.pairs:
        docs = list(VP.documents(c.dir, c.content_id, marks, train=True))
        records = sorted(F.iter_shards(q.dir / "records"), key=lambda r: str(r["id"]))
        bd = C.boundary(si, p, records, None)  # type: ignore[arg-type]
        qcid, ccid = q.content_id, c.content_id
        qa = BL.QaIn(
            records=records,
            mark_of=lambda rid, qcid=qcid: marks.get(qcid, "record", rid),
            doc_mark_of=lambda did, ccid=ccid: marks.get(ccid, "doc", did),
            statute=None,
            opts=QT.Opts(),
        )
        built = BL.build(
            docs,
            TC.doc_exclusion(c.dir),
            bd,
            [TASK],
            seed=p.seed,
            limit=p.limit,
            input_is_sample=M.is_sample_artifact(q.manifest, q.dir),
            qa=qa,
            review={TASK: OPEN},
        )
        led = BL.measures(built, [TASK], ())["trainset.ledger"]
        by_input[src] = {k: led[k] for k in ("in", "out", "dropped")}
        if built.sample is not None:
            samples.append(built.sample)
        rows += built.sft
    ledger = {
        "in": sum(v["in"] for v in by_input.values()),
        "out": sum(v["out"] for v in by_input.values()),
        "dropped": {
            n: sum(v["dropped"].get(n, 0) for v in by_input.values()) for n in BL.DROP_NAMES
        },
        "by_input": by_input,
    }
    sample = (
        {
            "limit": p.limit,
            "units_in": sum(x["units_in"] for x in samples),
            "units_taken": sum(x["units_taken"] for x in samples),
        }
        if samples
        else None
    )
    return rows, ledger, sample


def sheet_key(seed: int, qa_id: str) -> str:
    return hashlib.sha256(f"sheet:{seed}:{qa_id}".encode()).hexdigest()


def draw(
    p: SheetParams, recs: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """표집 — sha256(`sheet:<seed>:<기록 id>`) 순 앞 sample_n. row_id = r<순번 5자리>-<기록 id 지문 6자>(다른 시트의 양식이 조용히 맞아 들지 않게)."""
    assert p.interp_polarity_gate is not None
    pick = sorted(recs, key=lambda r: sheet_key(p.seed, str(r["meta"]["qa_ref"]["qa_id"])))
    pick = pick[: p.interp_polarity_gate.sample_n]
    rows, keys = [], []
    for i, r in enumerate(pick, 1):
        qa_id = str(r["meta"]["qa_ref"]["qa_id"])
        rid = f"r{i:05d}-{hashlib.sha256(qa_id.encode()).hexdigest()[:6]}"
        q = str(r["meta"]["qa"]["question"])
        ans = str(r["messages"][1]["content"]).split("\n", 1)[1]
        pol, cue, fs = IP.judge(q, ans)
        rows.append({"row_id": rid, "question": q, "answer_first": fs})
        keys.append(
            {
                "row_id": rid,
                "qa_id": qa_id,
                "source": r["meta"]["source"],
                "doc_id": r["meta"]["source_doc_id"],
                "polarity": pol,
                "cue": cue,
                "rule": IP.POL_VERSION,
            }
        )
    return rows, keys


def build_ctx(p: SheetParams, out: Path) -> SheetCtx:
    si, f = load(p, out)
    if si is None:
        raise F.Fail(f[0].error, f[0].message, f[0].item, findings=f)
    ctx = SheetCtx(p=p, si=si)
    recs, ctx.ledger, ctx.sample = candidates(p, si)
    ctx.rows, ctx.keys = draw(p, recs)
    return ctx


def header(p: SheetParams, n: int) -> dict[str, Any]:
    """sheet.json — 생성 칸(rejected_c1·rejected_c2·corrupted)은 0, model = null(규칙 판정 — 계약 §5.9)."""
    return {
        "stage": "trainset.sheet",
        "seed": p.seed,
        "frame": p.frame,
        "model": None,
        "counts": {"accepted": n, "rejected_c1": 0, "rejected_c2": 0, "corrupted": 0},
    }


def write(d: Path, ctx: SheetCtx) -> None:
    F.write_json(d / "sheet.json", header(ctx.p, len(ctx.rows)))
    F.write_sharded(d / "rows", ctx.rows)
    F.write_sharded(d / "key", ctx.keys)
    (d / "form").mkdir(parents=True, exist_ok=True)
    (d / "form" / "judgments.tsv").write_text(
        RV.judgments_template([r["row_id"] for r in ctx.rows]), encoding="utf-8"
    )


def post_sheet(d: Path, out: Path, ctx: SheetCtx, measure_names: list[str]) -> list[F.Finding]:
    """sheet 산출 사후 검사 — sheet.fields · trainset.sheet_no_held_out · artifact.*. 결정적이라 다시 짓기 대조도 sheet.fields 에 둠."""
    from . import checks as C  # noqa: PLC0415

    f: list[F.Finding] = []

    def add(name: str, msgs: list[str]) -> None:
        if msgs:
            more = f" …그 밖 {len(msgs) - 5}건" if len(msgs) > 5 else ""
            f.append(F.Finding(name, "postcheck_failed", "; ".join(msgs[:5]) + more))

    probs = RV.sheet_fields(d)
    head, rows, keys = RV.read_sheet(d) if not probs else ({}, [], [])
    if not probs:
        if head.get("frame") != ctx.p.frame:
            probs.append(f"frame {head.get('frame')!r} ≠ 파라미터 {ctx.p.frame!r}")
        if rows != ctx.rows or keys != ctx.keys:
            probs.append("입력에서 다시 지은 시트 행·열쇠가 산출과 다릅니다")
        for r, k in zip(rows, keys, strict=False):
            if k.get("polarity") not in IP.LABELS:
                probs.append(
                    f"{r.get('row_id')}: 열쇠의 극성 {k.get('polarity')!r} 이 닫힌 목록 밖"
                )
    add("sheet.fields", probs)
    add("trainset.sheet_no_held_out", C.sheet_held_problems(keys, ctx.si))
    meas = F.read_json(d / M.MEASURES_NAME)
    add("trainset.ledger_closure", F.ledger_closure_problems(meas.get("trainset.ledger")))
    return f + F.common_postcheck(d, measure_names)


def run_sheet(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    from . import checks as C  # noqa: PLC0415
    from .meaning import MEASURES_MEANING  # noqa: PLC0415

    p = SheetParams.model_validate(raw)
    params = p.model_dump(mode="json")
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    ctx = build_ctx(p, out)
    parents = [{"role": "sheet_qa", "content_id": q.content_id} for _s, q, _c in ctx.si.pairs]
    body = F.resolved_body(role=ROLE, command="sheet", params=params, cache_ignore=CACHE_IGNORE)
    key = F.derivation_key(body, parents)
    name = str((bundle.get("outputs") or {}).get(ROLE) or NAME[p.frame])
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    m: dict[str, Any] = dict.fromkeys(C.MEASURE_NAMES)
    m["trainset.sheet_rows"] = len(ctx.rows)
    m["trainset.ledger"] = ctx.ledger
    m["trainset.polarity"] = {TASK: dict(sorted(Counter(k["polarity"] for k in ctx.keys).items()))}
    m.update(
        F.sample_measures(
            prefix="trainset",
            sample=ctx.sample,
            inputs=[q for _s, q, _c in ctx.si.pairs],
            by="기록",
            memory_rule="holds_units",
            t0=t0,
            fixed_seconds=round(t_read - t0, 3),
            fixed_rss_mb=rss_read,
            by_from_upstream=True,
        )
    )
    rights = F.rights_min([x.manifest for _s, q, c in ctx.si.pairs for x in (q, c)])
    oc = F.Outcome(
        ROLE,
        "audit_sheet",
        name,
        body,
        parents,
        rights,
        lambda d: write(d, ctx),
        lambda d: post_sheet(d, out, ctx, C.MEASURE_NAMES),
        key=key,
    )
    final = F.commit(
        out,
        oc,
        measures=m,
        meaning=MEASURES_MEANING,
        argv=argv,
        bundle=bundle,
        command="sheet",
        ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}
