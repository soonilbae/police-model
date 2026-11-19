# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·G·U·K·RC·GK)
"""qagen 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/qagen.md §8, 생성 공통 §G15.4, 공통 §A5.

공통 항목(끝점·묶음·skill·재생·프록시·입력 읽기·호출 기록·비밀·단위 장부 머리)의 구현은 엔진 `gencheck`·`gencli`(엔진 설계 §E2.3)에 있고, 이 파일은 문답 고유 검사만 갖는다.

postcheck 는 산출물을 **처음부터 다시** 셈한다(자기 인증 금지): 정답 구간·보기·거짓 값은 코드가 같은 입력에서 다시 배정해 대조하고(`qg.span_recompute`),
질문 C1 은 같은 순수 함수로 다시 돌린다(`qg.recheck`). 판정 인용은 원문에서 다시 찾는다(`qg.quotes_recheck`)."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from . import _frame as F
from . import gencore as G
from . import heldmap as HM
from . import packdata as PK
from . import qakit as K
from . import qgpost as QP
from . import reccheck as RC
from . import units as U
from ._vendor import manifest as M
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import gencheck as GK
from ._vendor.pmodel_gen import gencli as GC
from .meaning import MEASURES_MEANING
from .params import (
    OPEN_SLOT_OF,
    OUTDATED,
    STRATA,
    QagenParams,
)

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
STATUSES = GK.STATUSES
UNIT_KEYS = GK.UNIT_KEYS
CALL_KEYS = GK.CALL_KEYS

UNITS_HEAD = {
    "pack",
    "plugins",
    "verifiers",
    "gencore",
    "tool",
    "contract_version",
    "scope",
    "use",
    "purpose",
    "model",
    "endpoint",
    "harness",
    "skills",
    "judge_skills",
    "tools",
    "judge_tools",
    "prompt_ids",
    "sampling",
    "checker_version",
    "cleanup_rule",
    "numnorm",
    "inputs",
    "setup_params_sha256",
    "counts",
}
GEN_KEYS_REQUIRED = {
    "pack",
    "gencore",
    "purpose",
    "unit_id",
    "slot_id",
    "unit_key",
    "source_doc_id",
    "chunk_sha256",
    "form",
    "slot_rule",
    "template",
    "fact_id",
    "bundle",
    "use",
    "attempt",
    "answer",
    "generator",
    "engine",
    "harness",
    "skills",
    "tools",
    "prompt",
    "sampling",
    "checks",
    "roundtrip",
    "judge",
    "bm25",
    "cleanup",
    "flags",
    "eval_refs",
}
GEN_KEYS_OPTIONAL = {
    "options",
    "truth",
    "swap",
    "ambiguous_value",
    "anchor",
    "application",
    "recorded",  # 판 3.4 — 탈락시키지 않고 기록만 한 규칙 이름들(비어 있으면 칸 자체가 없음)
}
#: 시험이 끝점 없이 끝점 검사를 돌리게 하는 자리 — 엔진을 만드는 함수 (EndpointInfo) -> Engine (엔진 틀이 부를 때마다 값을 읽음)
ENGINE_FACTORY: Callable[[G.EndpointInfo], G.Engine] | None = None


def _f(item: str, msg: str, error: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, error, msg)


# ───────────────────────────── 입력 읽기 ─────────────────────────────

read_units_dir = GK.read_units_dir
read_calls = GK.read_calls


def read_covered(
    inputs: Iterable[F.Input], docs: set[str], *, per_doc_max: int = 5000
) -> tuple[dict[str, list[str]], dict[str, int]]:
    """derive 학습 산출(covered)의 meta.qa.answer 를 조각이 속한 문서(docs)만 모음 — 큰 산출을 스트리밍으로 읽고 문서 몫만 메모리에. 반환 (문서 id → 답 글들, 센 것)."""
    out: dict[str, list[str]] = {}
    st = {"inputs": 0, "records_read": 0, "records_matched": 0}
    for inp in inputs:
        st["inputs"] += 1
        for r in F.iter_shards(inp.dir / "records"):
            st["records_read"] += 1
            meta = r.get("meta") or {}
            doc = meta.get("source_doc_id")
            ans = (meta.get("qa") or {}).get("answer")
            if doc in docs and isinstance(ans, str) and ans.strip():
                lst = out.setdefault(doc, [])
                if len(lst) < per_doc_max:
                    lst.append(ans)
                    st["records_matched"] += 1
    return {k: sorted(set(v)) for k, v in out.items()}, st


def validate(raw: dict[str, Any], command: str) -> tuple[QagenParams | None, list[F.Finding]]:
    p, f = GK.validate_params(
        raw,
        command,
        params_cls=QagenParams,
        outdated=OUTDATED,
        pack=PK.pack,
        need={
            "generate": ["chunks", "registry", "blocklist", "model"],
            "audit_import": ["rounds", "audit_dir"],
            "rejudge": ["base", "chunks", "registry", "blocklist", "judge_arm", "model"],
            "judge_compare": ["judge_arms", "audits", "base"],
        },
    )
    if p is None:
        return p, f
    bad = sorted(set(p.forms) - set(STRATA))
    if bad:
        f.append(
            F.Finding(
                "params.forms_allowed",
                "param_invalid",
                f"forms 의 갈래 이름 {', '.join(bad)} 는 원천 갈래({', '.join(STRATA)})가 아닙니다",
            )
        )
    if not p.qa_rules.distractors_by_code:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                "qa_rules.distractors_by_code = false 는 구현되지 않았습니다(구현된 값: true — 거짓 진술·오답 보기는 언제나 코드가 만듦)",
            )
        )
    for st, forms in sorted(p.forms.items()):
        if forms and st in OPEN_SLOT_OF and OPEN_SLOT_OF[st] not in p.open_slots:
            f.append(
                F.Finding(
                    "scope.open_slot",
                    "forms_not_open",
                    f"원천 갈래 {st} 는 생성을 연 자리({OPEN_SLOT_OF[st]})가 아닙니다(synth.open_slots = {p.open_slots}) — 열려면 사람 결정을 먼저",
                )
            )
    return p, f


def engine_kind(p: QagenParams) -> str:  # cli.engine_name 과 같은 규칙(순환 import 피함)
    return p.engine


def endpoint_findings(p: QagenParams) -> list[F.Finding]:
    return GK.endpoint_findings(p, ENGINE_FACTORY)


def all_skill_names() -> list[str]:
    forms = K.FORMS
    return sorted(
        {
            n
            for st in U.STRATA_ALL
            for form in forms
            for n in [*U.gen_skill_names(st, form), *U.judge_skill_names(st, form)]
        }
    )


def skills_findings(out: Path) -> list[F.Finding]:
    return GK.skills_findings(U.TOOL, U.SKILLS_DIR, all_skill_names(), out)


def covered_findings(
    out: Path, p: QagenParams, covered: list[F.Input], chunks: F.Input
) -> list[F.Finding]:
    """`inputs.covered_same_source` — covered 마다 ① 그 산출의 조상 id_registry 가 이 실행의 registry 와 같은 판 ② 원천이 조각의 원천과 겹침(원천마다 하나씩 받는 many)."""
    f: list[F.Finding] = []
    assert p.registry is not None
    chunk_sources = {r["source"] for r in F.iter_shards(chunks.dir / "documents")}
    for i, cv in enumerate(covered):
        reg_ids = {
            x["content_id"]
            for x in cv.manifest.get("parents", [])
            if (F.find_artifact(out, x["content_id"]) is not None)
            and (M.read_manifest(F.find_artifact(out, x["content_id"])) or {}).get("type")  # type: ignore[arg-type]
            == "id_registry"
        }
        if p.registry.content_id not in reg_ids:
            f.append(
                F.Finding(
                    "inputs.covered_same_source",
                    "covered_mismatch",
                    f"covered[{i}]({cv.ref})가 이 실행의 보존 ID 판과 다른 판 위에서 만들어졌습니다 — derive 학습 산출을 같은 정제 산출로 다시 돌린 뒤",
                )
            )
            continue
        srcs: set[str] = set()
        for n, r in enumerate(F.iter_shards(cv.dir / "records")):
            srcs.add(str((r.get("meta") or {}).get("source")))
            if n >= 2000:
                break
        if srcs and not srcs & chunk_sources:
            f.append(
                F.Finding(
                    "inputs.covered_same_source",
                    "covered_mismatch",
                    f"covered[{i}]({cv.ref})의 원천 {sorted(srcs)[:3]} 가 조각의 원천({sorted(chunk_sources)[:4]})과 겹치지 않습니다",
                )
            )
    return f


def replay_findings(p: QagenParams, out: Path) -> list[F.Finding]:
    return GK.replay_findings(p, out)


def replay_sent_zero(d: Path, uj: dict[str, Any]) -> list[F.Finding]:
    return GK.replay_sent_zero(U.TOOL, d, uj)


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    from .cli import GENTOOL  # noqa: PLC0415 — 순환 피함(cli 가 이 모듈을 import)

    return GC.precheck(GENTOOL, command, raw, out)


# ───────────────────────────── postcheck ─────────────────────────────


secret_scan = GK.secret_scan


def _units_dir(d: Path, out: Path, siblings: dict[str, Path] | None) -> Path | None:
    return GK.units_dir(U.TOOL, d, out, siblings)


class Inputs:
    """postcheck 가 입력에서 다시 만드는 것 — 조각·보존 ID·차단목록·덮음·문항 자리 배정·검사 맥락."""

    def __init__(self, out: Path, p: QagenParams) -> None:
        assert p.chunks and p.registry and p.blocklist and p.model
        self.chunks_in = F.load_input(
            out,
            "chunks",
            p.chunks.model_dump(),
            expect_type="source_chunks",
            consumer_is_sample=True,
        )
        self.rows = sorted(F.iter_shards(self.chunks_in.dir / "documents"), key=lambda r: r["id"])
        reg = F.load_input(
            out,
            "registry",
            p.registry.model_dump(),
            expect_type="id_registry",
            consumer_is_sample=True,
        )
        blk = F.load_input(
            out,
            "blocklist",
            p.blocklist.model_dump(),
            expect_type="blocklist",
            consumer_is_sample=True,
        )
        units = list(F.iter_shards(reg.dir / "units"))
        _docs, self.held_items = RC.registry_exclusions(units)
        # 문서째 보존 = item_key 가 null 인 단위(kind doc·record — 정책 무관), 조항 단위는 heldmap 이 조각마다 판정(D2-0497 ②)
        self.held_docs = {u["doc_id"] for u in units if u.get("item_key") is None}
        self.keys = {x["key"] for x in F.iter_shards(blk.dir / "derived")}
        self.all_chunks = [U.make_chunk(r, p.strata) for r in self.rows]
        if p.topic_name_hint:  # 판 3.5 — 생성 때와 같은 켬/끔(기본 끔)
            U.attach_topics(self.all_chunks)  # 판 3.3 — 생성 때와 같은 주제 이름 재료
        self.chunk_by_id = {c.id: c for c in self.all_chunks}
        self.law_names = U.law_name_table(self.rows)
        # 역검색 순위는 문턱(bm25_k)이 있을 때만 재검사 판정에 쓰임 — null 이면 색인을 짓지 않음(큰 원천에서 수 분·수 GB, 판정 그대로)
        self.bm25 = (
            K.build_bm25((c.id, c.text) for c in self.all_chunks) if p.bm25_k is not None else None
        )
        cov_inputs = [
            F.load_input(
                out,
                f"covered[{i}]",
                r.model_dump(),
                expect_type="training_jsonl",
                consumer_is_sample=True,
            )
            for i, r in enumerate(p.covered or [])
        ]
        self.has_covered = bool(cov_inputs)
        # 입력 조각 전체로 지음(앞 조각을 거슬러 봄)
        self.held_view = HM.view_from_units(units, self.all_chunks)

        def covered_of(cs: Any) -> Any:
            return read_covered(cov_inputs, {c.doc_id for c in cs})[0]

        # 생성 때와 같은 함수 — 해시 몫(part·subsets)·표본(limit)으로 이 run 의 조각을 정함(엔진 gc-11)
        # 문서 풀과 자리 배정이 같은 조각의 후보를 한 번만 뽑음(생성 준비와 같음 — 결과 같음)
        with K.candidate_memo():
            self.pool = K.build_doc_pool(
                [(c.doc_id, c.text, c.stratum or "") for c in self.all_chunks if c.stratum],
                boundary_terms=tuple(p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS),
            )
            taken, self.plans, self.selection = U.plan_run(
                p, self.all_chunks, self.held_view, covered_of, self.pool
            )
        self.covered, self.covered_stats = read_covered(cov_inputs, {c.doc_id for c in taken})
        self.slot_by_id = {su.id: su for pl in self.plans.values() for su in pl.slots}
        self.ctx = U.check_ctx(p, self.bm25, self.keys, self.law_names)
        self.taken_ids = [c.id for c in taken]


#: 같은 프로세스에서 산출물 둘(문항·단위 장부)의 postcheck 가 같은 입력을 두 번 처음부터 짓던 것(큰 원천에서 조각 전부 읽기·풀·자리 계획 — 논문 전체 수십 분)을 한 번으로.
#: 열쇠 = (출력 루트, 파라미터 전부) — 입력 산출물은 content_id 로 고정된 불변이라 같은 열쇠면 같은 결과. 마지막 하나만 둠.
_INPUTS_MEMO: dict[tuple[str, str], Inputs] = {}


def inputs_of(out: Path, p: QagenParams) -> Inputs:
    key = (str(Path(out).resolve()), p.model_dump_json())
    hit = _INPUTS_MEMO.get(key)
    if hit is None:
        _INPUTS_MEMO.clear()
        hit = _INPUTS_MEMO[key] = Inputs(out, p)
    return hit


def post_items(
    d: Path, out: Path, p: QagenParams, siblings: dict[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    rows = RC.read_records(d, f)
    inp = inputs_of(out, p)
    f += RC.record_checks(
        rows,
        held_docs={u for u in inp.held_docs},
        held_items=inp.held_items,
        chunk_docs={c.doc_id for c in inp.all_chunks},
    )
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    use_want = "pilot_only" if p.scope == "pilot" else "train"
    models: set[tuple[Any, Any]] = set()
    cov_iv: dict[str, list[tuple[int, int]]] = {}
    for c in inp.all_chunks:
        for ans in inp.covered.get(c.doc_id, ()):
            cov_iv.setdefault(c.id, []).extend(K.find_norm(c.text, ans))
    ud = _units_dir(d, out, siblings)
    units_read = read_units_dir(ud) if ud is not None and (ud / "units.json").is_file() else None
    by: dict[str, dict[str, Any]] = (
        {ln["unit_id"]: ln for ln in units_read[1] if ln.get("kind") == "slot"}
        if units_read
        else {}
    )
    for r in rows:
        meta = r.get("meta") or {}
        g = meta.get("gen")
        if not isinstance(g, dict) or not (
            GEN_KEYS_REQUIRED <= set(g) <= GEN_KEYS_REQUIRED | GEN_KEYS_OPTIONAL
        ):
            f.append(
                _f(
                    "gen.fields",
                    f"{r.get('id')}: meta.gen 키가 어긋남 — {sorted(GEN_KEYS_REQUIRED ^ set(g or {}))}",
                )
            )
            continue
        if (
            any(v not in ("pass", "skip") for v in g["checks"].values())
            or g["use"] not in ("pilot_only", "train")
            or not set(g["flags"]) <= {"eval_similar", "covered_overlap"}
            or g["purpose"] != p.purpose
        ):
            f.append(
                _f("gen.fields", f"{r['id']}: checks·use·flags·purpose 값이 닫힌 목록 밖입니다")
            )
        if g["use"] != use_want:
            f.append(
                _f(
                    "gen.use_matches_scope",
                    f"{r['id']}: use {g['use']!r} ≠ scope {p.scope!r} 의 {use_want!r}",
                )
            )
        chunk = inp.chunk_by_id.get(g["unit_id"])
        if (
            chunk is None
            or chunk.sha256 != g["chunk_sha256"]
            or g["source_doc_id"] != chunk.doc_id
            or meta.get("source_doc_id") != chunk.doc_id
        ):
            f.append(
                _f(
                    "gen.unit_lineage",
                    f"{r['id']}: gen.unit_id {g['unit_id']!r} 가 조상 조각 산출의 레코드(같은 chunk_sha256)가 아닙니다",
                )
            )
            continue
        ans = g["answer"]
        final = (meta.get("qa") or {}).get("question", "")
        hk, hkeys = inp.held_view.verdict(chunk)
        if hk == "doc":
            f.append(_f("gen.no_held_out", f"{r['id']}: 문서째 보존 문서의 조각입니다"))
        elif hk == "item":
            f.append(
                _f(
                    "gen.no_held_out",
                    f"{r['id']}: 보존 조항({', '.join(sorted(hkeys))})에 걸친 조각입니다",
                )
            )
        elif hk == "unsure":
            f.append(
                _f(
                    "gen.no_held_out",
                    f"{r['id']}: 보존 조항이 있는 문서의 조각인데 조 대응을 확신할 수 없습니다(보수적으로 빼야 함)",
                )
            )
        if K.eval_hit(final, inp.keys):
            f.append(_f("gen.no_held_out", f"{r['id']}: 차단목록과 같은 줄이 있습니다"))
        models.add((g["generator"]["name"], g["generator"]["served_model"]))
        # ── 정답 구간 처음부터 다시(qg.span_recompute)
        probs = K.verify_item(
            chunk.text,
            start=ans["start"],
            end=ans["end"],
            span=ans["span"],
            sent_start=ans["sentence_start"],
            sent_end=ans["sentence_end"],
            sentence=ans["sentence"],
            form=g["form"],
            kind=g["slot_rule"],
            options=g.get("options") or (),
            truth=g.get("truth"),
            swap=g.get("swap"),
            reject_in_evidence=p.qa_rules.reject_swap_value_in_evidence,
        )
        su = inp.slot_by_id.get(g["slot_id"])
        if su is None:
            probs.append("입력에서 다시 배정한 문항 자리에 이 자리가 없음(정답 자리는 코드가 정함)")
        else:
            s = su.slot
            if (s.form, s.start, s.end) != (g["form"], ans["start"], ans["end"]):
                probs.append("다시 배정한 자리의 꼴·구간이 레코드와 다름")
            if g.get("fact_id") != s.fact_id or g.get("bundle") != {
                "index": s.bundle,
                "size": s.bundle_size,
            }:
                probs.append("다시 배정한 사실 id·묶음 순번이 레코드와 다름")
            if [dict(o) for o in s.options] != [dict(o) for o in g.get("options", [])]:
                probs.append("다시 배정한 객관식 보기(순서 포함)가 레코드와 다름")
            if g["form"] == "truefalse" and (
                s.truth != g.get("truth")
                or (s.truth is False and s.swap_to != (g.get("swap") or {}).get("to"))
            ):
                probs.append("다시 배정한 참거짓 라벨·바꾼 값이 레코드와 다름")
            if g["form"] == "application":
                # 판 3.2 — 응용의 상황 값·정답 라벨은 코드가 정함: 레코드와 다시 배정한 것이 같고, 라벨이 규칙 값과 상황 값의 비교(`compare_holds`)와 맞아야 함
                app = g.get("application")
                if not app or app != s.extra.get("app"):
                    probs.append("다시 배정한 응용 상황 값·정답 라벨이 레코드와 다름")
                elif app["label"] != (
                    "예" if K.compare_holds(app["op"], app["x"], app["n"]) else "아니오"
                ):
                    probs.append("응용 정답 라벨이 규칙 값과 상황 값의 비교와 다름")
            msgs = r["messages"]
            if (
                msgs[0]["content"] != U.user_content(su, final)
                or msgs[-1]["content"] != U.assistant_content(su)
                or meta["qa"]["answer"] != U.assistant_content(su)
            ):
                probs.append("messages 가 정답·보기에서 다시 지은 것과 다름")
        if probs:
            f.append(_f("qg.span_recompute", f"{r['id']}: {'; '.join(probs)}"))
        # ── 교차 중복 — derive 가 이미 낸 답 구간과 같은 구간은 내지 않음(qagen.md §4.1 ②)
        if (ans["start"], ans["end"]) in cov_iv.get(g["unit_id"], []):
            f.append(
                _f(
                    "qg.no_cross_duplicate",
                    f"{r['id']}: derive 가 이미 낸 답 구간 [{ans['start']}, {ans['end']}) 과 같음 — 같은 (원천 문서, 답 구간)은 두 도구에서 나오지 않음",
                )
            )
        # ── C1 처음부터 다시(qg.recheck) — 같은 순수 함수
        if su is not None:
            texts = [final]
            if g["form"] == "truefalse" and g.get("truth") is False and g.get("swap"):
                # 거짓 진술 → 모델이 쓴 참 진술. 대체 값이 진술에 두 번 이상 있으면(법령 이름 등) 역치환 후보가 여럿 — 단위 장부의 생성 글 sha 로 고름
                cands = K.unswap_candidates(
                    final,
                    g["swap"]["from"],
                    g["swap"]["to"],
                    fix_josa=su.slot.kind in K.TRUEFALSE_POOL_KINDS,
                )
                atts = (by.get(g["slot_id"]) or {}).get("attempts") or []
                want = atts[-1].get("text_sha256") if atts else None
                hit = [c for c in cands if want and G.sha_hex(c) == want]
                if want and not hit:
                    f.append(
                        _f(
                            "qg.recheck",
                            f"{r['id']}: 거짓 진술을 되돌린 참 진술 후보 {len(cands)}개 가운데 단위 장부의 생성 글(sha)과 같은 것이 없음",
                        )
                    )
                texts = hit or cands or [final]
            runs = [(text, U.text_checks(inp.ctx, su, text, final)) for text in texts]
            text, (checks, failed, _info) = next(
                (x for x in runs if not [y for y in x[1][1] if y["check"] != "qg.dedup"]), runs[0]
            )
            bad = [x for x in failed if x["check"] != "qg.dedup"]
            if bad:
                f.append(
                    _f(
                        "qg.recheck",
                        f"{r['id']}: 처음부터 다시 돌린 결정적 검사가 실패 — {[(x['check'], x['detail'][:60]) for x in bad]}",
                    )
                )
            shape = QP.answer_shape(
                form=su.form,
                question=final,
                span=su.span,
                chunk=su.chunk.text,
                start=su.slot.start,
                end=su.slot.end,
                legal=su.legal,
            )
            if shape:  # 사후 정답 검사(판 3.7) — 채택 문항은 이것도 통과해야 함
                f.append(
                    _f(
                        "qg.recheck",
                        f"{r['id']}: 사후 정답 검사({QP.CHECK_ID})에 걸림 — {[x[0] for x in shape]}",
                    )
                )
            again, cl = G.clean_generated(text, chunk.text)
            if cl or again != text.strip() or G.is_refusal(text) or G.is_empty_form(text):
                f.append(
                    _f(
                        "qg.recheck",
                        f"{r['id']}: 정리 규칙을 다시 돌리면 걸림(덧붙은 설명·상투어·거절·빈 양식) — {[c['kind'] for c in cl]}",
                    )
                )
    if len(models) > 1:
        f.append(
            _f("gen.single_model", f"한 산출물 안 생성 모델이 {len(models)} 개 — {sorted(models)}")
        )
    if ms.get("qagen.held_out_overlap_total") not in (0,):
        f.append(
            _f(
                "gen.no_held_out",
                f"measure qagen.held_out_overlap_total = {ms.get('qagen.held_out_overlap_total')!r} (0 이어야 함 — 파일럿에도)",
            )
        )
    if units_read is None:
        f.append(_f("qg.quotes_recheck", "형제 단위 장부(units)를 찾지 못했습니다"))
    else:
        uj, lines = units_read
        gen_ids = sorted(
            ln["piece_ids"][0]
            for ln in lines
            if ln.get("kind") == "slot" and ln["status"] == "generated" and ln["piece_ids"]
        )
        if gen_ids != sorted(r["id"] for r in rows) or uj["counts"]["generated"] != len(
            [ln for ln in lines if ln["kind"] == "unit" and ln["status"] == "generated"]
        ):
            f.append(
                _f(
                    "qagen.ledger_closure",
                    "문항 산출의 레코드 id 가 단위 장부의 generated 자리의 piece_ids 와 다릅니다",
                )
            )
        if (uj["model"]["name"], uj["model"]["served_model"]) not in models and rows:
            f.append(_f("gen.single_model", "문항 산출의 생성 모델이 단위 장부의 모델과 다릅니다"))
        for r in rows:
            g = (r.get("meta") or {}).get("gen") or {}
            ln = by.get(g.get("slot_id"))
            chunk = inp.chunk_by_id.get(g.get("unit_id"))
            if ln is None or chunk is None:
                continue
            c2 = ln.get("c2") or {}
            qs = c2.get("quotes") or []
            if (
                ln["status"] != "generated"
                or not qs
                or any(not G.verify_quote(q["quote"], chunk.text)["found"] for q in qs)
                or c2.get("outcome") != "pass"
                or not (c2.get("roundtrip") or {}).get("match")
            ):
                f.append(
                    _f(
                        "qg.quotes_recheck",
                        f"{r['id']}: 판정 인용을 원문에서 다시 대조하니 없거나 비었거나, 왕복 답이 일치하지 않습니다",
                    )
                )
    for name in ("qagen.ledger", "qagen.chunk_ledger"):
        for x in F.ledger_closure_problems(ms.get(name)):
            f.append(_f("qagen.ledger_closure", f"{name}: {x}"))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_f("qagen.no_absolute_paths", x))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def post_units(
    d: Path, out: Path, p: QagenParams, siblings: dict[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    if not (d / "units.json").is_file():
        return [_f("units.header", "units.json 이 없습니다")]
    uj, lines = read_units_dir(d)
    calls = list(F.iter_shards(d / "calls"))
    chunk_lines = [ln for ln in lines if ln.get("kind") == "unit"]
    slot_lines = [ln for ln in lines if ln.get("kind") == "slot"]
    hf, fatal = GK.units_header_problems(
        U.TOOL, UNITS_HEAD, d, uj, lines, p, count_lines=chunk_lines, count_what="조각 줄"
    )
    f += hf
    if fatal:
        return f
    keys = {c["call_key"] for c in calls}
    by_chunk: dict[str, list[dict[str, Any]]] = {}
    for ln in slot_lines:
        by_chunk.setdefault(ln.get("chunk_id"), []).append(ln)
    for ln in lines:
        if (
            not set(ln) >= UNIT_KEYS
            or ln["status"] not in STATUSES
            or ln["kind"] not in ("unit", "slot")
        ):
            f.append(_f("units.fields", f"{ln.get('id')}: 키·status·kind 가 어긋남"))
            continue
        if ln["kind"] == "unit":
            f += _chunk_line_problems(ln, by_chunk.get(ln["unit_id"], []))
            continue
        f += _slot_machine_problems(ln)
        cks = [k for a in ln["attempts"] for k in a.get("call_keys", [])]
        c2 = ln.get("c2") or {}
        cks += list(c2.get("call_keys", [])) + list(
            (c2.get("roundtrip") or {}).get("call_keys", [])
        )
        bad = GK.call_keys_resolve_problem(ln["id"], cks, keys)
        if bad is not None:
            f.append(bad)
    f += GK.calls_problems(calls, uj)
    inp = inputs_of(out, p)
    cids = sorted(inp.taken_ids)
    if sorted(ln["unit_id"] for ln in chunk_lines) != cids:
        f.append(
            _f(
                "units.covers_input",
                f"입력 조각 {len(cids)} 개와 조각 줄 {len(chunk_lines)} 개가 다릅니다(조각마다 kind = unit 줄이 정확히 하나)",
            )
        )
    want_slots = sorted(su.id for pl in inp.plans.values() for su in pl.slots)
    if sorted(ln["unit_id"] for ln in slot_lines) != want_slots:
        f.append(
            _f(
                "units.covers_input",
                f"입력에서 다시 배정한 문항 자리 {len(want_slots)} 개와 자리 줄 {len(slot_lines)} 개가 다릅니다",
            )
        )
    f += secret_scan(d)
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    for nm, n_in in (("qagen.ledger", len(slot_lines)), ("qagen.chunk_ledger", len(chunk_lines))):
        for x in F.ledger_closure_problems(ms.get(nm)):
            f.append(_f("qagen.ledger_closure", f"{nm}: {x}"))
        if (ms.get(nm) or {}).get("in") != n_in:
            f.append(_f("qagen.ledger_closure", f"{nm}.in 이 단위 줄 수({n_in})와 다릅니다"))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def _chunk_line_problems(ln: dict[str, Any], slots: list[dict[str, Any]]) -> list[F.Finding]:
    """조각 줄 ↔ 자리 줄(장부 두 층): 상태는 자리들의 상태에서 정해지고, 건너뜀은 자리가 없음."""
    uid = ln["id"]
    if ln["status"] == "skipped":
        if slots or ln["attempts"] or not ln["reasons"]:
            return [_f("units.fields", f"{uid}: skipped 인데 자리·시도가 있거나 이유가 없음")]
        return []
    if not slots:
        return [_f("units.fields", f"{uid}: skipped 가 아닌데 문항 자리 줄이 없음")]
    st, stage = U.chunk_status([(x["status"], x.get("stage")) for x in slots])
    probs: list[F.Finding] = []
    if (ln["status"], ln.get("stage")) != (st, stage):
        probs.append(
            _f(
                "units.fields",
                f"{uid}: 조각 상태 {ln['status']}/{ln.get('stage')} ≠ 자리들에서 정해지는 {st}/{stage}",
            )
        )
    if sorted(ln.get("slot_ids", [])) != sorted(x["unit_id"] for x in slots):
        probs.append(_f("units.fields", f"{uid}: slot_ids 가 자리 줄과 다름"))
    return probs


def _slot_machine_problems(ln: dict[str, Any]) -> list[F.Finding]:
    """상태 기계(생성 공통 §G3)가 자리 줄에서 그대로 읽힘 — 재시도 정확히 1회, C2 탈락 재시도 없음, 재시도분도 C2. 근접 중복(qg.dedup)은 C2 통과 뒤 묶음 단계에서 내려옴."""
    f: list[F.Finding] = []
    st, at, uid = ln["status"], ln["attempts"], ln["id"]
    if st == "skipped":
        return [_f("units.fields", f"{uid}: 문항 자리 줄은 skipped 일 수 없음")]
    if not 1 <= len(at) <= 2:
        return [_f("units.fields", f"{uid}: 시도 수 {len(at)}")]
    if len(at) == 2 and not at[0].get("c1_failed"):
        f.append(_f("units.fields", f"{uid}: 첫 시도가 C1 을 통과했는데 재시도가 있음"))
    if st == "gen_failed":
        return f
    last = at[-1]
    # 근접 중복·사후 정답 검사(판 3.7)는 C2 통과 뒤 run 끝에서 내림
    dedup = ln.get("reasons") in (["qg.dedup"], [QP.CHECK_ID])
    if st == "generated":
        if (
            last.get("c1_failed")
            or (ln.get("c2") or {}).get("outcome") != "pass"
            or len(ln["piece_ids"]) != 1
        ):
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: generated 인데 마지막 시도가 C1 탈락이거나 C2 통과가 아님",
                )
            )
    elif dedup:
        if ln.get("stage") != "c1" or (ln.get("c2") or {}).get("outcome") != "pass":
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: {ln['reasons'][0]} 탈락은 C2 를 통과한 뒤의 c1 탈락이어야 함",
                )
            )
    elif ln.get("stage") == "c1":
        if len(at) != 2 or not last.get("c1_failed") or ln.get("c2") is not None:
            f.append(
                _f("units.fields", f"{uid}: C1 탈락은 재시도 1회 뒤 마지막 시도도 탈락이어야 함")
            )
    elif ln.get("stage") == "c2":
        if last.get("c1_failed") or ln.get("c2") is None or (ln["c2"].get("outcome") == "pass"):
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: C2 탈락 줄의 시도·판정이 어긋남(재시도분도 C2 를 거쳐야 하고 C2 탈락은 재시도 없음)",
                )
            )
        rt = (ln.get("c2") or {}).get("roundtrip")
        if ln["c2"].get("outcome") == "c2.roundtrip_mismatch" and (
            not rt or rt.get("match") or ln["c2"].get("call_keys")
        ):
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: 왕복 불일치 탈락인데 왕복 기록이 없거나 판정 호출이 있음",
                )
            )
    else:
        f.append(_f("units.fields", f"{uid}: check_failed 인데 stage 가 c1|c2 가 아님"))
    return f


def postcheck(artifact_dir: Path, *, out: Path | None = None) -> list[F.Finding]:
    """개발 명령 `postcheck <산출물 디렉터리>` — 기존 산출물 단독 재검사(generate 의 items·units)."""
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
    p = QagenParams.model_validate(body["params"])
    from .cli import GENTOOL as _GT  # noqa: PLC0415 — 순환 피함

    bench = GC.post_bench_types(
        _GT, m["type"], d, out, p
    )  # 판정 방식 비교 명령 셋의 산출(gen_audit·judge_rerun·judge_compare)
    if bench is not None:
        return bench
    if m["type"] == "synthetic_jsonl":
        return post_items(d, out, p)
    return post_units(d, out, p)
