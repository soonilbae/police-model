# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·G·GK·GC·NH·SC·T·RC·C)
"""sftgen 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/sftgen.md §11·§13, 생성 공통 §G15.4, 공통 §A5.

공통 항목(끝점·묶음·skill·재생·프록시·입력 읽기·호출 기록·비밀·단위 장부 머리)의 구현은 엔진 `gencheck`·`gencli` 에 있고, 이 파일은 SFT 문답 고유 검사만 갖는다.
postcheck 는 산출물을 **처음부터 다시** 셈한다(자기 인증 금지): 자리 계획은 같은 입력에서 다시 짓고(`sg.core_rechecked`·`sg.assign_matches_plan`), 응답 값·핵심은 같은 순수 함수로
다시 대조하며(`sg.values_rechecked`), 근거 인용 구간은 조각 글에서 다시 자른다(`sftrec.evidence_rechecked`), 근접 대조는 색인을 다시 읽어 돌린다(`sg.near_recheck`).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import _frame as F
from . import core as C
from . import gencore as G
from . import heldmap as HM
from . import nearhash as NH
from . import packdata as PK
from . import reccheck as RC
from . import sgchk as SC
from . import sgtypes as T
from ._vendor import manifest as M
from ._vendor.pmodel_gen import gencheck as GK
from ._vendor.pmodel_gen import gencli as GC
from ._vendor.pmodel_gen import packflow as PF
from .meaning import MEASURES_MEANING
from .params import (
    FORMS,
    OPEN_SLOT_OF,
    OUTDATED,
    SHARE_TAG_OF,
    SHARE_TAGS,
    STRATA,
    UNACCEPTED,
    SftgenParams,
)

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
STATUSES = GK.STATUSES
UNIT_KEYS = GK.UNIT_KEYS
UNITS_HEAD = {
    "pack",
    "plugins",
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
GEN_KEYS = {
    "unit_id",
    "unit_key",
    "chunk_sha256",
    "use",
    "pack",
    "generator",
    "judge",
    "form",
    "stratum",
    "asker",
    "core",
    "evidence",
    "attempts",
    "flags",
}
FAMILIES = ("regulation", "knowledge")
CORE_KINDS = ("term", "steps", "set", "rule", "pair", "none")
#: 시험이 끝점 없이 끝점 검사를 돌리게 하는 자리(엔진 틀이 부를 때마다 값을 읽음)
ENGINE_FACTORY: Callable[[Any], Any] | None = None


def _f(item: str, msg: str, error: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, error, msg)


# ───────────────────────────── precheck ─────────────────────────────


def _after_required(p: SftgenParams, command: str) -> list[F.Finding]:
    """도구 고유 파라미터 검사 — 엔진 「사람이 정할 값」 검사 앞(옛 순서 규칙 그대로)."""
    f: list[F.Finding] = []
    bad = [k for k in UNACCEPTED if getattr(p, k) is not None]
    if bad:
        f.append(
            F.Finding(
                "params.not_accepted",
                "param_invalid",
                f"sftgen 은 공통 칸 {', '.join(bad)} 를 받지 않습니다(null 만 — 계약 §10). 레시피·config 배선에서 그 키를 빼십시오",
            )
        )
    if p.harness != "single_call":
        f.append(
            F.Finding(
                "params.implemented",
                "param_invalid",
                "harness 는 single_call 만 받습니다 — 이 도구의 생성 칸에는 LLM 도구 반복이 없습니다(판정 칸은 언제나 도구 반복, 계약 §10)",
            )
        )
    unknown = sorted(set(p.forms) - set(STRATA))
    if unknown:
        f.append(
            F.Finding(
                "params.forms_known",
                "param_invalid",
                f"forms 의 층 이름 {', '.join(unknown)} 는 원천 층({', '.join(STRATA)})이 아닙니다",
            )
        )
    for st, forms in sorted(p.forms.items()):
        if forms and st not in OPEN_SLOT_OF:
            f.append(
                F.Finding(
                    "params.forms_known",
                    "param_invalid",
                    f"층 {st} 는 이 도구가 다루지 않습니다(판례 제외 — D2-0487 ①) — forms.{st} 를 null 로",
                )
            )
        elif forms and OPEN_SLOT_OF[st] not in p.open_slots:
            f.append(
                F.Finding(
                    "params.open_slots",
                    "param_invalid",
                    f"층 {st} 의 생성 자리 {OPEN_SLOT_OF[st]} 가 synth.open_slots({p.open_slots})에 없습니다 — 열려면 사람 결정을 먼저",
                )
            )
    miss = [t for t in SHARE_TAGS if t not in p.share_tags_known]
    if miss:
        f.append(
            F.Finding(
                "params.share_tags_known",
                "share_tag_unknown",
                f"경찰 몫 이름 {', '.join(miss)} 가 config sft.mix.police_share_targets 에 없습니다(D2-0487 ⑦)",
            )
        )
    if p.near_dup is None:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                "near_dup(config holdout.near_dup)이 없습니다 — generate 는 필수",
            )
        )
    if p.model is not None and not (p.paired_models or {}).get(p.model.name):
        f.append(
            F.Finding(
                "judge.paired",
                "param_invalid",
                f"판정 모델이 생성 모델({p.model.name})과 달라야 합니다(교차 판정 — D2-0453 ②·D2-0478) — paired_models 에 이 모델의 판정 모델을 적으십시오",
            )
        )
    return f


def validate(raw: dict[str, Any], command: str) -> tuple[SftgenParams | None, list[F.Finding]]:
    return GK.validate_params(  # type: ignore[no-any-return]
        raw,
        command,
        params_cls=SftgenParams,
        outdated=OUTDATED,
        pack=PK.pack,
        need={"generate": ["chunks", "registry", "blocklist", "near_index", "model"]},
        after_required=_after_required,
        undecided_keys=("judge_max_model_calls",),
    )


def allowed_sources(p: SftgenParams) -> tuple[set[str], set[str]]:
    """(허용 원천, 알려진 원천) — 허용 = `forms` 에서 null 이 아닌 층의 `strata` 원천 키(계약 §5.3 정본 하나 · GE117), 알려진 = `strata` 의 모든 원천 키."""
    strata = p.strata or {}
    allowed = {s for st, forms in p.forms.items() if forms for s in strata.get(st, [])}
    known = {s for v in strata.values() for s in v}
    return allowed, known


def _version_tuple(v: Any) -> tuple[int, ...] | None:
    try:
        return tuple(int(x) for x in str(v).lstrip("v").split("."))
    except ValueError:
        return None


def extra_findings(
    p: SftgenParams, out: Path, extras: list[tuple[str, F.Input]], chunks: F.Input
) -> list[F.Finding]:
    """도구 고유 입력 검사 — `inputs.sources_allowed`·`inputs.near_rules_known`·`registry.version`·`inputs.sealed_same_run`(GE141)."""
    f: list[F.Finding] = []
    allowed, known = allowed_sources(p)
    srcs = sorted({str(r.get("source")) for r in F.iter_shards(chunks.dir / "documents")})
    outside = [s for s in srcs if s not in known or (s not in allowed and not _null_layer(p, s))]
    if outside:
        f.append(
            F.Finding(
                "inputs.sources_allowed",
                "source_not_allowed",
                f"입력 조각에 허용 원천 밖 원천 {outside} 가 있습니다(허용 = config sftgen.forms 에서 null 이 아닌 층의 원천 {sorted(allowed)})",
            )
        )
    near = next((i for r, i in extras if r == "near_index"), None)
    if near is not None:
        meta = F.read_json(near.dir / "index.json") if (near.dir / "index.json").is_file() else {}
        for why in NH.rules_problems(meta.get("rules")):
            f.append(F.Finding("inputs.near_rules_known", "input_invalid", why))
    if p.registry is not None:
        try:
            reg = F.load_input(
                out,
                "registry",
                p.registry.model_dump(),
                expect_type="id_registry",
                consumer_is_sample=True,
            )
            rj = (
                F.read_json(reg.dir / "registry.json")
                if (reg.dir / "registry.json").is_file()
                else {}
            )
            vt = _version_tuple(rj.get("version"))
            if vt is None or vt < (0, 1):
                f.append(
                    F.Finding(
                        "registry.version",
                        "input_invalid",
                        f"보존 목록 판 {rj.get('version')!r} 이 v0.1 보다 낮습니다(계약 §11 B2 — 보존 목록 v0.1 이상)",
                    )
                )
            sealed = [("registry", reg)]
            if p.blocklist is not None:
                sealed.append(
                    (
                        "blocklist",
                        F.load_input(
                            out,
                            "blocklist",
                            p.blocklist.model_dump(),
                            expect_type="blocklist",
                            consumer_is_sample=True,
                        ),
                    )
                )
            if near is not None:
                sealed.append(("near_index", near))
            sigs = {
                r: (
                    i.manifest.get("params_hash"),
                    tuple(
                        sorted((x["role"], x["content_id"]) for x in i.manifest.get("parents", []))
                    ),
                )
                for r, i in sealed
            }
            if len(set(sigs.values())) > 1:
                f.append(
                    F.Finding(
                        "inputs.sealed_same_run",
                        "input_invalid",
                        f"봉인 입력 셋({', '.join(sigs)})이 같은 pbench 실행의 산출이 아닙니다(params_hash·부모가 다름) — 레시피의 @v 판을 한 실행의 셋으로 맞추십시오",
                    )
                )
        except F.Fail as e:
            f += e.findings
    return f


def _null_layer(p: SftgenParams, source: str) -> bool:
    """원천이 `forms` 에서 null 인 층(판례 등)의 원천인가 — 그 조각은 생성 전 `skipped(out_of_scope)` 로 세고 시작은 막지 않음(파일럿 표본에 판례 층이 섞임)."""
    strata = p.strata or {}
    return any(source in strata.get(st, []) and not forms for st, forms in p.forms.items()) or any(
        source in v and st not in p.forms for st, v in strata.items()
    )


def endpoint_findings(p: SftgenParams) -> list[F.Finding]:
    return GK.endpoint_findings(p, ENGINE_FACTORY)  # type: ignore[no-any-return]


def all_skill_names() -> list[str]:
    from .sgreq import gen_skill_names, judge_skill_names  # noqa: PLC0415

    names: set[str] = set()
    for st in OPEN_SLOT_OF:
        for form in FORMS:
            for asker in T.ASKERS_REGULATION if st in ("law", "admrule") else T.ASKERS_OTHER:
                su = _AxesOnly(st, form, asker)
                names.update(gen_skill_names(su))  # type: ignore[arg-type]
                names.update(judge_skill_names(su))  # type: ignore[arg-type]
    return sorted(names)


class _AxesOnly:
    def __init__(self, stratum: str, form: str, asker: str) -> None:
        self.axes = {
            "form": form,
            "form_dash": form.replace("_", "-"),
            "stratum": stratum,
            "asker": asker,
        }


def skills_findings(out: Path) -> list[F.Finding]:
    return GK.skills_findings(T.TOOL, PK.SKILLS_DIR, all_skill_names(), out)  # type: ignore[no-any-return]


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    from .cli import GENTOOL  # noqa: PLC0415 — 순환 피함(cli 가 이 모듈을 import)

    return GC.precheck(GENTOOL, command, raw, out)  # type: ignore[no-any-return]


# ───────────────────────────── postcheck ─────────────────────────────


class Inputs:
    """postcheck 가 입력에서 다시 만드는 것 — 조각·보존 ID·차단목록·근접 색인·자리 계획·검사 맥락."""

    def __init__(self, out: Path, p: SftgenParams) -> None:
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
        # 문서째 보존 = item_key 가 null 인 단위(kind doc·record — 정책 무관), 조항 단위는 heldmap 이 조각마다 판정(§11 B1 — D2-0494)
        self.held_docs = {u["doc_id"] for u in units if u.get("item_key") is None}
        self.keys = {x["key"] for x in F.iter_shards(blk.dir / "derived")}
        near = None
        if p.near_index is not None:
            from .cli import read_near  # noqa: PLC0415

            near = read_near(
                F.load_input(
                    out,
                    "near_index",
                    p.near_index.model_dump(),
                    expect_type="overlap_index",
                    consumer_is_sample=True,
                )
            )
        self.near = near
        self.all_chunks = [T.make_chunk(r, p.strata) for r in self.rows]
        self.chunk_by_id = {c.id: c for c in self.all_chunks}
        from .cli import _plan  # noqa: PLC0415

        self.held_view = HM.view_from_units(units, self.all_chunks)
        self.plan = _plan(p, self.all_chunks, self.held_view)
        self.slot_by_id = {su.id: su for su in self.plan.planned}
        self.env = SimpleEnv(self.keys, near, T.law_names_table(self.rows))


class SimpleEnv:
    """검사 함수가 읽는 실행 환경 몫(차단목록 열쇠·근접 색인·법령 이름 표)만."""

    def __init__(self, keys: set[str], near: Any, law_names: set[str]) -> None:
        self.keys, self.near, self.law_names = keys, near, law_names


def _units_dir(d: Path, out: Path, siblings: dict[str, Path] | None) -> Path | None:
    return GK.units_dir(T.TOOL, d, out, siblings)  # type: ignore[no-any-return]


def post_items(
    d: Path, out: Path, p: SftgenParams, siblings: dict[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    rows = RC.read_records(d, f)
    inp = Inputs(out, p)
    f += RC.record_checks(
        rows,
        held_docs=inp.held_docs,
        held_items=inp.held_items,
        chunk_docs={c.doc_id for c in inp.all_chunks},
    )
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    use_want = "pilot_only" if p.scope == "pilot" else "train"
    models: set[tuple[Any, Any]] = set()
    n_expl = 0
    for r in rows:
        meta = r.get("meta") or {}
        g = meta.get("gen")
        if not isinstance(g, dict) or set(g) != GEN_KEYS:
            f.append(
                _f(
                    "gen.fields",
                    f"{r.get('id')}: meta.gen 키가 어긋남 — {sorted(GEN_KEYS ^ set(g or {}))}",
                )
            )
            continue
        msgs = r.get("messages") or []
        q, a = (meta.get("qa") or {}).get("question"), (meta.get("qa") or {}).get("answer")
        if (
            len(msgs) != 2
            or [m.get("role") for m in msgs] != ["user", "assistant"]
            or msgs[0].get("content") != q
            or msgs[1].get("content") != a
            or (meta.get("task") or {}).get("form") != g["form"]
            or r.get("task_name") != f"sftgen.{g['form']}"
        ):
            f.append(
                _f(
                    "sftrec.shape",
                    f"{r.get('id')}: messages(user → assistant 둘)·meta.qa·task.form·task_name 이 서로 맞지 않음",
                )
            )
        task, ctxm = meta.get("task") or {}, meta.get("context") or {}
        if (
            task.get("family") not in FAMILIES
            or g["form"] not in FORMS
            or ctxm.get("mode") != "none"
            or (g.get("core") or {}).get("kind") not in CORE_KINDS
            or g["use"] not in ("pilot_only", "train")
            or (g.get("judge") or {}).get("outcome") != "pass"
        ):
            f.append(
                _f(
                    "sftrec.enums",
                    f"{r.get('id')}: family·form·context.mode·core.kind·use·judge.outcome 가 닫힌 목록 밖",
                )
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
            or meta.get("source_doc_id") != chunk.doc_id
        ):
            f.append(
                _f(
                    "gen.unit_lineage",
                    f"{r['id']}: gen.unit_id {g['unit_id']!r} 가 조상 조각 산출의 레코드(같은 chunk_sha256)가 아닙니다",
                )
            )
            continue
        models.add(g["generator"]["name"])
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
        if any(
            k in inp.keys
            for k in (NH.key_question(q or ""), SC.key_question_answer(q or "", a or ""))
        ):
            f.append(
                _f(
                    "split.no_blocklist_hit",
                    f"{r['id']}: meta.qa 의 norm-1 열쇠가 차단목록 파생 층에 있습니다",
                )
            )
        for e in g["evidence"]:
            if chunk.text[e["start"] : e["end"]] != e["quote"]:
                f.append(
                    _f(
                        "sftrec.evidence_rechecked",
                        f"{r['id']}: 근거 인용 [{e['start']}, {e['end']}) 이 조각 글과 다름",
                    )
                )
                break
        if not g["evidence"]:
            f.append(_f("sftrec.evidence_rechecked", f"{r['id']}: 근거 인용이 없음"))
        su = inp.slot_by_id.get(SC.slot_id_of(r))
        if (
            su is None
            or su.core.as_record() != g["core"]
            or su.form != g["form"]
            or su.asker != g["asker"]
            or su.record_id != r["id"]
        ):
            f.append(
                _f(
                    "sg.core_rechecked",
                    f"{r['id']}: 입력에서 다시 지은 자리·핵심(꼴·질문자·구간)이 레코드와 다름",
                )
            )
        else:
            ok, why = SC.core_present(su, a or "")
            if ok is False:
                f.append(_f("sg.core_rechecked", f"{r['id']}: 핵심 대조를 다시 하니 실패 — {why}"))
            base = chunk.text + ("\n" + (q or "") if su.form == "situation_to_rule" else "")
            added = SC.new_values(base, a or "")
            if added:
                f.append(_f("sg.values_rechecked", f"{r['id']}: 응답의 값이 근거에 없음 — {added}"))
            if su.share_tags != task.get("share_tags") or SHARE_TAG_OF.get(
                su.stratum, []
            ) != task.get("share_tags"):
                f.append(
                    _f(
                        "sg.share_tags_by_stratum",
                        f"{r['id']}: 몫 이름 {task.get('share_tags')} ≠ 층 {su.stratum} 의 {SHARE_TAG_OF.get(su.stratum)}",
                    )
                )
            if inp.near is not None and p.near_dup is not None:
                nr = NH.near_check(
                    q or "",
                    inp.near,
                    short_min_words=p.near_dup.short_min_words,
                    answer_token_vocab=p.near_dup.answer_token_vocab,
                )
                if nr.near:
                    f.append(
                        _f(
                            "sg.near_recheck",
                            f"{r['id']}: 질문이 봉인 문항 근접 색인과 근접({nr.how})",
                        )
                    )
        n_expl += g["form"] == "explanatory"
    if len(models) > 1:
        f.append(
            _f("gen.single_model", f"한 산출물 안 생성 모델이 {len(models)} 개 — {sorted(models)}")
        )
    if ms.get("sftgen.held_out_overlap_total") not in (0,):
        f.append(
            _f(
                "gen.no_held_out",
                f"measure sftgen.held_out_overlap_total = {ms.get('sftgen.held_out_overlap_total')!r}(0 이어야 함 — 파일럿에도)",
            )
        )
    es = ms.get("sftgen.explanatory_share") or {}
    if es.get("accepted") != n_expl or es.get("accepted_total") != len(rows):
        f.append(
            _f(
                "sg.explanatory_share",
                f"measure sftgen.explanatory_share 의 채택 수 {es.get('accepted')}/{es.get('accepted_total')} ≠ 레코드에서 다시 센 {n_expl}/{len(rows)}(상한 초과는 경고 칸 over_max — 실패 아님)",
            )
        )
    ud = _units_dir(d, out, siblings)
    if ud is None or not (ud / "units.json").is_file():
        f.append(_f("sg.ledger_two_layers", "형제 단위 장부(units)를 찾지 못했습니다"))
    else:
        uj, lines = GK.read_units_dir(ud)
        gen_ids = sorted(
            ln["piece_ids"][0]
            for ln in lines
            if ln.get("kind") == "slot" and ln["status"] == "generated" and ln["piece_ids"]
        )
        if gen_ids != sorted(r["id"] for r in rows):
            f.append(
                _f(
                    "sg.ledger_two_layers",
                    "산출 레코드 id 가 단위 장부 generated 자리의 piece_ids 와 다릅니다",
                )
            )
        if rows and uj["model"]["name"] not in models:
            f.append(_f("gen.single_model", "산출의 생성 모델이 단위 장부의 모델과 다릅니다"))
    for name in ("sftgen.ledger", "sftgen.chunk_ledger"):
        for x in F.ledger_closure_problems(ms.get(name)):
            f.append(_f("sg.ledger_two_layers", f"{name}: {x}"))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_f("sftgen.no_absolute_paths", x))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def applies(cid: str, su: T.SlotUnit) -> bool:
    """검사가 그 자리에 해당하는가(sg.checks_ran — 해당하는 자리가 있는데 한 번도 안 돈 검사를 잡음)."""
    if cid == "sg.a_source_named":
        return su.chunk.regulation
    if cid == "sg.q_no_new_values":
        return su.form != "situation_to_rule"
    if cid == "sg.core_present":
        return su.core.kind != "none"
    if cid == "sg.answer_not_in_question":
        return su.core.kind in ("term", "set", "rule")
    if cid == "sg.q_situation":
        return su.form == "situation_to_rule"
    if cid in ("sg.q_no_invented_order", "sg.a_no_invented_order"):
        return su.form != "procedure_order"
    if cid == "sg.a_list_scope":
        return su.core.kind in ("steps", "set")
    return True


def post_units(
    d: Path, out: Path, p: SftgenParams, siblings: dict[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    if not (d / "units.json").is_file():
        return [_f("units.header", "units.json 이 없습니다")]
    uj, lines = GK.read_units_dir(d)
    calls = list(F.iter_shards(d / "calls"))
    chunk_lines = [ln for ln in lines if ln.get("kind") == "unit"]
    slot_lines = [ln for ln in lines if ln.get("kind") == "slot"]
    hf, fatal = GK.units_header_problems(
        T.TOOL, UNITS_HEAD, d, uj, lines, p, count_lines=chunk_lines, count_what="조각 줄"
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
        cks = [k for a in ln["attempts"] for k in a.get("call_keys", [])]
        cks += list((ln.get("c2") or {}).get("call_keys", []))
        cks += [k for a in ln["attempts"] for k in ((a.get("c2") or {}).get("call_keys") or [])]
        bad = GK.call_keys_resolve_problem(ln["id"], cks, keys)
        if bad is not None:
            f.append(bad)
    f += GK.calls_problems(calls, uj)
    inp = Inputs(out, p)
    if sorted(ln["unit_id"] for ln in chunk_lines) != sorted(inp.plan.taken_chunk_ids):
        f.append(
            _f(
                "units.covers_input",
                f"입력 조각 {len(inp.plan.taken_chunk_ids)} 개와 조각 줄 {len(chunk_lines)} 개가 다릅니다(조각마다 kind = unit 줄이 정확히 하나)",
            )
        )
    want = {su.id: su for su in inp.plan.units}
    if sorted(ln["unit_id"] for ln in slot_lines) != sorted(want):
        f.append(
            _f(
                "sg.assign_matches_plan",
                f"입력에서 다시 지은 계획 자리 {len(want)} 개와 자리 줄 {len(slot_lines)} 개가 다릅니다",
            )
        )
    else:
        for ln in slot_lines:
            su = want[ln["unit_id"]]
            if (ln.get("form"), ln.get("asker"), ln.get("stratum")) != (
                su.form,
                su.asker,
                su.stratum,
            ) or ln.get("core") != su.core.as_record():
                f.append(
                    _f(
                        "sg.assign_matches_plan",
                        f"{ln['id']}: 자리 줄의 꼴·질문자·층·핵심이 배정 규칙으로 다시 지은 것과 다름",
                    )
                )
                break
    f += _checks_ran(slot_lines, want)
    f += GK.secret_scan(d)
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    for nm, n_in in (("sftgen.ledger", len(slot_lines)), ("sftgen.chunk_ledger", len(chunk_lines))):
        for x in F.ledger_closure_problems(ms.get(nm)):
            f.append(_f("sg.ledger_two_layers", f"{nm}: {x}"))
        if (ms.get(nm) or {}).get("in") != n_in:
            f.append(_f("sg.ledger_two_layers", f"{nm}.in 이 단위 줄 수({n_in})와 다릅니다"))
    if uj.get("replayed_from"):
        f += GK.replay_sent_zero(T.TOOL, d, uj)
    return f + F.common_postcheck(d, MEASURE_NAMES)


def _checks_ran(slot_lines: list[dict[str, Any]], units: dict[str, T.SlotUnit]) -> list[F.Finding]:
    """`sg.checks_ran`(T12 — v1 「실행 안 함」 사고): 선언 검사마다, 그 단계까지 간(내장 항목에 안 걸린) 해당 자리가 하나라도 있으면 실행(pass|fail) 건수 > 0."""
    from . import packdata as _PK  # noqa: PLC0415

    declared = [(c["name"], c.get("step")) for c in _PK.pack().checks().get("checks") or []]
    hard = set(PF._HARD_SKIP_CHECKS)
    ran: Counter[str] = Counter()
    reached: Counter[str] = Counter()
    for ln in slot_lines:
        su = units.get(ln["unit_id"])
        if su is None:
            continue
        for a in ln["attempts"]:
            c1 = a.get("c1") or {}
            if any(c1.get(h) == "fail" for h in hard) or not c1:
                continue
            for name, step in declared:
                if a.get("step") not in (None, step) or name not in c1:
                    continue
                if applies(name, su):
                    reached[name] += 1
                if c1[name] in ("pass", "fail"):
                    ran[name] += 1
    return [
        _f(
            "sg.checks_ran",
            f"선언 검사 {name} 가 해당 자리 {reached[name]} 개 시도에서 한 번도 돌지 않았습니다",
        )
        for name, _s in declared
        if reached[name] > 0 and ran[name] == 0
    ]


def _chunk_line_problems(ln: dict[str, Any], slots: list[dict[str, Any]]) -> list[F.Finding]:
    """조각 줄 ↔ 자리 줄(장부 두 층 — sg.ledger_two_layers): 상태는 자리들의 상태에서 정해지고, 건너뜀은 자리가 없음."""
    uid = ln["id"]
    if ln["status"] == "skipped":
        if slots or ln["attempts"] or not ln["reasons"] or ln["reasons"][0] not in T.SKIP_REASONS:
            return [
                _f(
                    "sg.ledger_two_layers",
                    f"{uid}: skipped 인데 자리·시도가 있거나 이유가 닫힌 목록 밖",
                )
            ]
        return []
    if not slots:
        return [_f("sg.ledger_two_layers", f"{uid}: skipped 가 아닌데 자리 줄이 없음")]
    st, stage = T.chunk_status([(x["status"], x.get("stage")) for x in slots])
    probs: list[F.Finding] = []
    if (ln["status"], ln.get("stage")) != (st, stage):
        probs.append(
            _f(
                "sg.ledger_two_layers",
                f"{uid}: 조각 상태 {ln['status']}/{ln.get('stage')} ≠ 자리들에서 정해지는 {st}/{stage}",
            )
        )
    if sorted(ln.get("slot_ids", [])) != sorted(x["unit_id"] for x in slots):
        probs.append(_f("sg.ledger_two_layers", f"{uid}: slot_ids 가 자리 줄과 다름"))
    return probs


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
    p = SftgenParams.model_validate(body["params"])
    if m["type"] == "synthetic_sft_jsonl":
        return post_items(d, out, p)
    return post_units(d, out, p)


__all__ = ["C", "G", "MEASURE_NAMES", "UNITS_HEAD", "postcheck", "precheck", "validate"]
