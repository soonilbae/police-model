# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·GK·GC·PF·CC·NH·OT·PL·RC·RV·SK·T·V)
"""casegen 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/casegen.md §10, 생성 공통 §G15.4, 공통 §A5.

공통 항목(끝점·묶음·skill·재생·프록시·입력 읽기·호출 기록·비밀·단위 장부 머리)의 구현은 엔진 `gencheck`·`gencli` 에 있고, 이 파일은 판례 사안 적용 고유 검사만 갖는다.
postcheck 는 산출물을 **처음부터 다시** 셈한다(자기 인증 금지): 자리 계획은 같은 입력에서 다시 짓고(`cg.assign_matches_plan`·`units.covers_input`),
채택 레코드마다 §5 검사를 같은 순수 함수로 다시 돌리며(`cg.recheck`), 근거 인용 구간은 원천 글에서 다시 자르고(`case.evidence_rechecked`), 보존 목록을 다시 대조한다(`cg.no_held`).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import _frame as F
from . import casecheck as CC
from . import cgtypes as T
from . import cgview as V
from . import forms as FM
from . import nearhash as NH
from . import offense_table as OT
from . import plan as PL
from . import reccheck as RC
from . import review as RV
from ._vendor import manifest as M
from ._vendor.pmodel_gen import gencheck as GK
from ._vendor.pmodel_gen import gencli as GC
from ._vendor.pmodel_gen import packflow as PF
from .cgtypes import TOOL
from .meaning import MEASURES_MEANING
from .params import FRAMES_IMPLEMENTED, OUTDATED, SHARE_TAG, UNACCEPTED, CasegenParams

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
CASE_KEYS = {
    "case_id",
    "source_doc_id",
    "form",
    "answer_kind",
    "answer_fixed_by",
    "record_needed",
    "record_chars",
    "facts_changed",
    "additions",
    "evidence",
    "offense",
    "old_law",
    "revised_since",
    "documents",
    "answer",
    "options",
    "gold",  #: skeleton 꼴 = 뼈대 계산 정답(자리 계획 gold — 강화학습 rl 이 보상 정답으로 씀, 〔GA23〕) · judgment 꼴 = null
}
#: 이 도구 레코드의 task.family(types synthetic_sft_jsonl 주석 — family = case 는 casegen, 근거는 meta.case.evidence)
FAMILIES = ("case",)
CORE_KINDS = ("none",)
#: 시험이 끝점 없이 끝점 검사를 돌리게 하는 자리(엔진 틀이 부를 때마다 값을 읽음)
ENGINE_FACTORY: Callable[[Any], Any] | None = None


def _f(item: str, msg: str, error: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, error, msg)


# ───────────────────────────── precheck ─────────────────────────────


def _after_required(p: CasegenParams, command: str) -> list[F.Finding]:
    """도구 고유 파라미터 검사 — 엔진 「사람이 정할 값」 검사 앞."""
    f: list[F.Finding] = []
    bad = [k for k in UNACCEPTED if getattr(p, k, None) is not None]
    if bad:
        f.append(
            F.Finding(
                "params.not_accepted",
                "param_invalid",
                f"casegen 은 공통 칸 {', '.join(bad)} 를 받지 않습니다(null 만 — 계약 §9). 레시피·config 배선에서 그 키를 빼십시오",
            )
        )
    if p.harness != "single_call":
        f.append(
            F.Finding(
                "params.implemented",
                "param_invalid",
                "harness 는 single_call 만 받습니다 — 이 도구의 생성 칸에는 LLM 도구 반복이 없습니다(판정 칸은 언제나 도구 반복, 계약 §6)",
            )
        )
    if p.frame is not None:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                "frame 은 sheet 명령의 칸입니다 — generate 는 null",
            )
        )
    if p.questions_per_case.min > p.questions_per_case.max:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"questions_per_case.min {p.questions_per_case.min} > max {p.questions_per_case.max}",
            )
        )
    if p.name_blocklist is None:
        f.append(
            F.Finding(
                "params.name_blocklist_set",
                "param_value_missing",
                "실존 인물 차단 목록이 비었습니다 — 이 도구는 목록 없이 돌지 않습니다(사람 결정 D2-0554 ③)",
            )
        )
    # 경찰 몫 덧붙임 목록은 섞기 편입(D2-0557 ②)의 자리 — 학습·평가 쓰임은 사람 결정 전(D2-0561)이라 대량(scope = all)에서만 요구, 시범(pilot_only)은 막지 않음
    if p.scope == "all" and SHARE_TAG not in p.police_share_extra:
        f.append(
            F.Finding(
                "params.share_tags_known",
                "share_tag_unknown",
                f"이 도구의 경찰 몫 이름 {SHARE_TAG} 이 config sft.mix.police_share_extra_targets(경찰 몫 덧붙임 목록)에 없습니다(D2-0557 ②)",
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
                f"판정 모델이 생성 모델({p.model.name})과 달라야 합니다(교차 판정 — Qwen 생성·gpt-oss 판정, D2-0554 ①) — paired_models 에 이 모델의 판정 모델을 적으십시오",
            )
        )
    return f


def validate(raw: dict[str, Any], command: str) -> tuple[CasegenParams | None, list[F.Finding]]:
    return GK.validate_params(  # type: ignore[no-any-return]
        raw,
        command,
        params_cls=CasegenParams,
        outdated=OUTDATED,
        pack=_pack,
        need={
            "generate": ["prec", "statute", "registry", "blocklist", "near_index", "model"],
            "sheet": ["statute", "frame"],
            "rl": ["records", "verifier"],
        },
        after_required=_after_required,
        undecided_keys=("judge_max_model_calls",),
    )


def _pack() -> Any:
    from . import packdata as PK  # noqa: PLC0415

    return PK.pack()


def table_findings(p: CasegenParams, root: Path) -> list[F.Finding]:
    """`params.surrogate_tables`·`params.name_blocklist_set`(파일·sha) · `inputs.offense_review`(판정 파일 관문)."""
    f: list[F.Finding] = []
    for what, ref in (
        ("surrogate_names", p.surrogate_names),
        ("surrogate_regions", p.surrogate_regions),
    ):
        try:
            RV.read_ref(what, ref, root)
        except RV.RefFileError as e:
            f.append(
                F.Finding(
                    "params.surrogate_tables",
                    "param_value_missing" if ref is None else "input_invalid",
                    f"가상 표 {e.what}: {e.msg}",
                )
            )
    if p.name_blocklist is not None:
        try:
            txt = RV.read_ref("name_blocklist", p.name_blocklist, root)
            if not [
                ln for ln in txt.splitlines() if ln.strip() and not ln.lstrip().startswith("#")
            ]:
                f.append(
                    F.Finding(
                        "params.name_blocklist_set",
                        "param_value_missing",
                        "실존 인물 차단 목록 파일에 이름이 없습니다(D2-0554 ③)",
                    )
                )
        except RV.RefFileError as e:
            f.append(
                F.Finding(
                    "params.name_blocklist_set", "input_invalid", f"실존 인물 차단 목록: {e.msg}"
                )
            )
    g = RV.gate(p.offense_table_review, root)
    for why in g.problems:
        f.append(
            F.Finding(
                RV.ITEM,
                "review_mismatch",
                f"죄명 표 판정 파일({p.offense_table_review.filled_path})이 시트와 맞지 않습니다 — {why}",
            )
        )
    return f


def phrase_findings(statute_in: F.Input) -> list[F.Finding]:
    """`inputs.offense_phrases_present` — 죄명 표 행의 법정형 구절·소추조건 구절이 현행 조문 본문에 글자 그대로 있음(시범 K3)."""
    from .statute import StatuteIndex  # noqa: PLC0415

    ix = StatuteIndex.of(F.iter_shards(statute_in.dir / "documents"), want=PL.wanted_laws())
    f: list[F.Finding] = []
    for r in OT.ROWS:
        for key, phrase in (
            (OT.row_key(dict(r)), str(r["phrase"])),
            *(
                (
                    (
                        f"{r['law_doc']}|{r['prosecution']['article']}",
                        str(r["prosecution"]["phrase"]),
                    ),
                )
                if r.get("prosecution")
                else ()
            ),
        ):  # type: ignore[index]
            a = ix.article(key)
            if a is None or phrase not in a.body:
                f.append(
                    F.Finding(
                        "inputs.offense_phrases_present",
                        "offense_phrase_missing",
                        f"죄명 표 {r['offense']} 의 구절 「{phrase}」이 현행 {key.replace('|', ' ')} 본문에 없습니다 — 법이 바뀌었을 수 있습니다. 표 행을 고쳐 다시 판정받습니다",
                    )
                )
    return f


def extra_findings(
    p: CasegenParams, out: Path, extras: list[tuple[str, F.Input]], prec: F.Input
) -> list[F.Finding]:
    """도구 고유 입력 검사 — 법령 정제 읽기·`inputs.offense_phrases_present`·`inputs.near_rules_known`·`inputs.registry_v01`·`inputs.sealed_same_run`·가상 표·판정 관문."""
    f: list[F.Finding] = []
    statute = next((i for r, i in extras if r == "statute"), None)
    if statute is not None:
        f += phrase_findings(statute)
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
                        "inputs.registry_v01",
                        "input_invalid",
                        f"보존 목록 판 {rj.get('version')!r} 이 v0.1 보다 낮습니다(계약 §10 — 보존 목록 v0.1)",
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
                        f"봉인 입력 셋({', '.join(sigs)})이 같은 pbench 실행의 산출이 아닙니다 — 레시피의 @v 판을 한 실행의 셋으로 맞추십시오",
                    )
                )
        except F.Fail as e:
            f += e.findings
    f += table_findings(p, RV.files_root())
    return f


def _version_tuple(v: Any) -> tuple[int, ...] | None:
    try:
        return tuple(int(x) for x in str(v).lstrip("v").split("."))
    except ValueError:
        return None


def endpoint_findings(p: CasegenParams) -> list[F.Finding]:
    return GK.endpoint_findings(p, ENGINE_FACTORY)  # type: ignore[no-any-return]


def all_skill_names() -> list[str]:
    from .cgreq import gen_skill_names, judge_skill_names  # noqa: PLC0415
    from .cgtypes import CaseUnit  # noqa: PLC0415

    u = CaseUnit(id="x", sha256="", text="")
    return sorted({*gen_skill_names(u), *judge_skill_names(u)})


def skills_findings(out: Path) -> list[F.Finding]:
    from . import packdata as PK  # noqa: PLC0415

    return GK.skills_findings(TOOL, PK.SKILLS_DIR, all_skill_names(), out)  # type: ignore[no-any-return]


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    from .cli import GENTOOL  # noqa: PLC0415 — 순환 피함(cli 가 이 모듈을 import)

    if command == "sheet":
        from . import sheet as SH  # noqa: PLC0415

        return SH.precheck(raw, out)
    if command == "rl":
        from . import rltasks as RL  # noqa: PLC0415

        p, f = validate(raw, "rl")
        return f if p is None else f + RL.precheck(p, out)
    return GC.precheck(GENTOOL, command, raw, out)  # type: ignore[no-any-return]


# ───────────────────────────── postcheck ─────────────────────────────


class Inputs:
    """postcheck 가 입력에서 다시 만드는 것 — 판례 정제·법령 정제·보존 ID·차단목록·근접 색인·자리 계획·검사 맥락."""

    def __init__(self, out: Path, p: CasegenParams) -> None:
        from types import SimpleNamespace  # noqa: PLC0415

        from ._vendor.pmodel_gen.gencli import HeldUnits  # noqa: PLC0415

        assert p.prec and p.statute and p.registry and p.blocklist and p.model

        def ld(role: str, ref: Any, typ: str) -> F.Input:
            return F.load_input(
                out, role, ref.model_dump(), expect_type=typ, consumer_is_sample=True
            )

        self.prec_in = ld("prec", p.prec, "clean_text_jsonl")
        self.statute_in = ld("statute", p.statute, "clean_text_jsonl")
        reg = ld("registry", p.registry, "id_registry")
        blk = ld("blocklist", p.blocklist, "blocklist")
        self.units_reg = list(F.iter_shards(reg.dir / "units"))
        self.held_docs = {str(u["doc_id"]) for u in self.units_reg}
        self.keys = {x["key"] for x in F.iter_shards(blk.dir / "derived")}
        self.near = None
        if p.near_index is not None:
            from .cli import read_near  # noqa: PLC0415

            self.near = read_near(ld("near_index", p.near_index, "overlap_index"))
        self.inp = PL.load_inputs(
            F.iter_shards(self.statute_in.dir / "documents"),
            HeldUnits.from_lines(self.units_reg),
            p,
            RV.files_root(),
        )
        ctx = SimpleNamespace(params=p)
        self.plan = PL.plan_units(ctx, F.iter_shards(self.prec_in.dir / "documents"), self.inp)
        self.prec_texts = self.plan.texts
        self.unit_by_id = {u.id: u for u in self.plan.units}
        self.env = SimpleNamespace(
            tables=self.inp.tables,
            held_article_keys=self.inp.held_article_keys,
            keys=self.keys,
            near=self.near,
            source_texts=lambda u: self.source_texts(u),
        )

    def source_texts(self, u: Any) -> dict[str, str]:
        out = {u.id: self.prec_texts[u.id]} if u.id in self.prec_texts else {}
        docs = {d.doc_id: d.text for d in self.inp.statute.laws.values()}
        for s in u.sents:
            if s.source == "law" and s.doc_id in docs:
                out[s.doc_id] = docs[s.doc_id]
        return out


def _units_dir(d: Path, out: Path, siblings: dict[str, Path] | None) -> Path | None:
    return GK.units_dir(TOOL, d, out, siblings)  # type: ignore[no-any-return]


def _view_of_records(u: Any, recs: list[dict[str, Any]], env: Any) -> CC.CaseView:
    """레코드(한 사건의 문항들) → 검사 모듈 입력 — 서류·바꾼 사실은 레코드의 meta.case, 근거 좌표는 레코드 그대로(조 열쇠는 자리 문장에서)."""
    c0 = recs[0]["meta"]["case"]
    docs = tuple((str(d["name"]), str(d["text"])) for d in c0["documents"])
    keys = {(s.doc_id, s.start, s.end): s.key for s in u.sents if s.source == "law"}
    qs = []
    for r in recs:
        c = r["meta"]["case"]
        meta = FM.FORMS.get(c["form"], {})
        ev = tuple(
            CC.Evidence(
                e["source"],
                e["doc_id"],
                e["start"],
                e["end"],
                e["quote"],
                keys.get((e["doc_id"], e["start"], e["end"])),
            )
            for e in c["evidence"]
        )
        asst = str(r["messages"][1]["content"])
        rationale = asst.rsplit("\n답:", 1)[0]
        stem = str(r["messages"][0]["content"]).split("</기록>", 1)[-1].strip().split("\n", 1)[0]
        qs.append(
            CC.Question(
                r["id"],
                c["form"],
                stem,
                tuple(c["options"]),
                str(c["answer"]),
                ev,
                rationale,
                bool(meta.get("record_needed")),
                str(meta.get("answer_kind") or "choice"),
                str(meta.get("answer_fixed_by") or "judgment"),
                bool(meta.get("lookup")),
            )
        )
    model_changes = tuple(x for x in c0["facts_changed"] if x.get("kind") not in CC.TOOL_KINDS)
    marks = V.marks_of(u, env)
    marks["forms"] = [q.form for q in qs]  # 채택 문항만(run 끝에 내려간 문항은 빠짐)
    return CC.CaseView(docs, model_changes, tuple(c0.get("additions") or ()), tuple(qs), marks)


def post_items(
    d: Path, out: Path, p: CasegenParams, siblings: dict[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    rows = RC.read_records(d, f)
    inp = Inputs(out, p)
    f += RC.record_checks(rows, held_docs=inp.held_docs, held_items=set(), chunk_docs=inp.plan.ids)
    use_want = "pilot_only" if p.scope == "pilot" else "train"
    models: set[Any] = set()
    by_case: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        meta = r.get("meta") or {}
        g, c = meta.get("gen"), meta.get("case")
        if not isinstance(g, dict) or set(g) != GEN_KEYS:
            f.append(
                _f(
                    "gen.fields",
                    f"{r.get('id')}: meta.gen 키가 어긋남 — {sorted(GEN_KEYS ^ set(g or {}))}",
                )
            )
            continue
        if not isinstance(c, dict) or set(c) != CASE_KEYS:
            f.append(
                _f(
                    "case.shape",
                    f"{r.get('id')}: meta.case 키가 어긋남 — {sorted(CASE_KEYS ^ set(c or {}))}",
                )
            )
            continue
        msgs = r.get("messages") or []
        q, a = (meta.get("qa") or {}).get("question"), (meta.get("qa") or {}).get("answer")
        task, ctxm = meta.get("task") or {}, meta.get("context") or {}
        if (
            len(msgs) != 2
            or [m.get("role") for m in msgs] != ["user", "assistant"]
            or msgs[0].get("content") != q
            or msgs[1].get("content") != a
            or task.get("form") != g["form"]
            or r.get("task_name") != f"casegen.{g['form']}"
        ):
            f.append(
                _f(
                    "sftrec.shape",
                    f"{r.get('id')}: messages(user → assistant 둘)·meta.qa·task.form·task_name 이 서로 맞지 않음",
                )
            )
        if (
            task.get("family") not in FAMILIES
            or g["form"] not in FM.FORMS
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
        if (
            not str(q or "").startswith("<기록>\n")
            or "</기록>" not in str(q)
            or c["form"] != g["form"]
            or c["source_doc_id"] != meta.get("source_doc_id")
            or c["answer_kind"] != FM.answer_kind(c["form"])
            or c["answer_fixed_by"] != FM.fixed_by(c["form"])
            or ctxm.get("doc_id") is not None
            or ctxm.get("chars") != 0
            or meta.get("exposure_key") != f"case:{meta.get('source_doc_id')}"
            or task.get("share_tags") != [SHARE_TAG]
            or not str(a or "").rstrip().split("\n")[-1].startswith("답:")
        ):
            f.append(
                _f(
                    "case.shape",
                    f"{r.get('id')}: user 글(기록 + 질문)·meta.case·context(빈 꼴)·exposure_key·share_tags·답 줄 꼴이 어긋남",
                )
            )
        if g["use"] != use_want:
            f.append(
                _f(
                    "gen.use_matches_scope",
                    f"{r['id']}: use {g['use']!r} ≠ scope {p.scope!r} 의 {use_want!r}",
                )
            )
        sd = meta.get("source_doc_id")
        src = inp.prec_texts.get(str(sd))
        if src is None or PL.sha(src) != g["chunk_sha256"] or g["unit_id"] != sd:
            f.append(
                _f(
                    "gen.unit_lineage",
                    f"{r['id']}: gen.unit_id {g['unit_id']!r} 가 조상 판례 정제 문서(같은 본문 sha256)가 아닙니다",
                )
            )
            continue
        models.add(g["generator"]["name"])
        if sd in inp.held_docs:
            f.append(_f("gen.no_held_out", f"{r['id']}: 보존 목록 판결입니다"))
            f.append(_f("cg.no_held", f"{r['id']}: source_doc_id {sd} 가 보존 목록 문서"))
        if g["evidence"]:
            f.append(
                _f(
                    "sftrec.evidence_rechecked",
                    f"{r['id']}: family = case 는 meta.gen.evidence 가 빈 목록이어야 함(근거는 meta.case.evidence)",
                )
            )
        if not c["evidence"]:
            f.append(_f("sftrec.evidence_rechecked", f"{r['id']}: meta.case.evidence 가 비었음"))
        docs = [str(x["text"]) for x in c["documents"]]
        u = inp.unit_by_id.get(str(sd))
        texts = inp.source_texts(u) if u is not None else {}
        for e in c["evidence"]:
            if e["source"] == "record":
                k = int(str(e["doc_id"]).rsplit(":", 1)[-1])
                hay = docs[k - 1] if 1 <= k <= len(docs) else None
            else:
                hay = texts.get(e["doc_id"])
            if hay is None or hay[e["start"] : e["end"]] != e["quote"]:
                f.append(
                    _f(
                        "case.evidence_rechecked",
                        f"{r['id']}: 근거 [{e['start']}, {e['end']}) 이 원천({e['source']} {e['doc_id']})과 다름",
                    )
                )
                f.append(_f("sftrec.evidence_rechecked", f"{r['id']}: 근거 인용이 원천과 다름"))
                break
        user = str(q or "")
        stem = user.split("</기록>", 1)[-1].strip().split("\n", 1)[0]
        ans_text = CC.answer_text(
            CC.Question(
                r["id"],
                c["form"],
                stem,
                tuple(c["options"]),
                str(c["answer"]),
                (),
                "",
                answer_kind=c["answer_kind"],
            )
        )
        if any(
            k in inp.keys
            for k in (
                NH.key_question(stem),
                NH.sha("qa:" + NH.norm(stem) + "\n" + NH.norm(ans_text)),
            )
        ):
            f.append(
                _f(
                    "split.no_blocklist_hit",
                    f"{r['id']}: 질문 norm-1 열쇠가 차단목록 파생 층에 있습니다",
                )
            )
        by_case[str(sd)].append(r)
    for sd, recs in sorted(by_case.items()):
        u = inp.unit_by_id.get(sd)
        if u is None or u.sk is None:
            f.append(_f("cg.recheck", f"{sd}: 입력에서 다시 지은 자리에 이 판결이 없습니다"))
            continue
        if [r["meta"]["case"]["form"] for r in recs] != [
            fm for fm in u.forms if any(r["meta"]["case"]["form"] == fm for r in recs)
        ]:
            f.append(
                _f(
                    "cg.recheck",
                    f"{sd}: 레코드 꼴이 다시 지은 배정 {list(u.forms)} 의 부분 순서가 아님",
                )
            )
        for r in recs:
            c = r["meta"]["case"]
            jq = ((r["meta"].get("gen") or {}).get("judge") or {}).get("quotes") or []
            if any(
                T.quote_in_facts(
                    u.facts, str(x.get("quote") or "") if isinstance(x, dict) else str(x)
                )
                for x in jq
            ):
                f.append(
                    _f(
                        "cg.recheck",
                        f"{r['id']}: meta.gen.judge.quotes 에 판결 범죄사실 절 글이 실림(D2-0602 — 레코드에 싣지 않음)",
                    )
                )
            if c["gold"] != u.gold.get(c["form"]):
                f.append(
                    _f(
                        "cg.recheck",
                        f"{r['id']}: meta.case.gold 가 입력에서 다시 지은 뼈대 정답과 다름(skeleton 꼴은 뼈대 계산값, judgment 꼴은 null)",
                    )
                )
        v = _view_of_records(u, recs, inp.env)
        hits, _n = CC.case_checks(
            v,
            blocklist=inp.inp.tables.blocklist,
            facts_text=u.facts,
            copy_max=p.copy_max_chars,
            facts_also=(V.shifted_facts(u), V.shown_facts(u, inp.inp.tables.regions)),
        )
        hits += [
            h
            for h in CC.question_checks(
                v,
                sources=inp.source_texts(u),
                mn=p.record_evidence_min.min,
                of=p.record_evidence_min.of,
            )
            if h.check != "cg.forms_distinct" or "≠ 배정" not in h.detail
        ]
        for h in hits[:5]:
            f.append(
                _f("cg.recheck", f"{sd}: {h.check} — {h.qid + ': ' if h.qid else ''}{h.detail}")
            )
    if len(models) > 1:
        f.append(
            _f("gen.single_model", f"한 산출물 안 생성 모델이 {len(models)} 개 — {sorted(models)}")
        )
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    if ms.get("casegen.held_out_overlap_total") not in (0,):
        f.append(
            _f(
                "gen.no_held_out",
                f"measure casegen.held_out_overlap_total = {ms.get('casegen.held_out_overlap_total')!r}(0 이어야 함)",
            )
        )
    ud = _units_dir(d, out, siblings)
    if ud is None or not (ud / "units.json").is_file():
        f.append(_f("cg.ledger_matches", "형제 단위 장부(units)를 찾지 못했습니다"))
    else:
        uj, lines = GK.read_units_dir(ud)
        gen_ids = sorted(x for ln in lines if ln["status"] == "generated" for x in ln["piece_ids"])
        if gen_ids != sorted(r["id"] for r in rows):
            f.append(
                _f(
                    "cg.ledger_matches",
                    "산출 레코드 id 가 단위 장부 generated 자리의 piece_ids 와 다릅니다",
                )
            )
        if rows and uj["model"]["name"] not in models:
            f.append(_f("gen.single_model", "산출의 생성 모델이 단위 장부의 모델과 다릅니다"))
        f += _rebuild_from_ledger(rows, lines, GK.read_calls(ud), inp, p)
    for x in F.ledger_closure_problems(ms.get("casegen.ledger")):
        f.append(_f("cg.ledger_matches", f"casegen.ledger: {x}"))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_f("casegen.no_absolute_paths", x))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def _rebuild_from_ledger(
    rows: list[dict[str, Any]],
    lines: list[dict[str, Any]],
    calls: dict[str, dict[str, Any]],
    inp: Inputs,
    p: CasegenParams,
) -> list[F.Finding]:
    """`cg.recheck` 의 레코드 글 재구성 — 장부 마지막 문항 시도의 모델 응답(보기·정답 번호·풀이)에서 정답 위치 섞기·근거 풀이·답 줄까지 다시 지어
    레코드 user·assistant 글·meta.case.options·answer 와 대조(data-engineer CG2 검증 ★1 — 정답 보기 글 맞바꿈·답 줄 원문자 바꿈을 잡음)."""
    from . import cgchk as SC  # noqa: PLC0415
    from . import firstlook as FLK  # noqa: PLC0415

    f: list[F.Finding] = []
    by_unit = {str(ln["unit_id"]): ln for ln in lines}
    raw_of: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        sd = str(r["meta"]["source_doc_id"])
        u, ln = inp.unit_by_id.get(sd), by_unit.get(sd)
        if u is None or ln is None:
            continue  # 다른 검사(cg.recheck·cg.ledger_matches)가 이미 잡음
        if sd not in raw_of:
            raw_of[sd] = V.parse_questions(FLK.last_text(ln, calls, "questions"))[0]
        c = r["meta"]["case"]
        docs = tuple((str(x["name"]), str(x["text"])) for x in c["documents"])
        n = int(str(r["id"]).rsplit("#", 1)[1].split("-", 1)[0])
        raw = raw_of[sd][n - 1] if 0 < n <= len(raw_of[sd]) else None
        if raw is None:
            f.append(_f("cg.recheck", f"{r['id']}: 장부 마지막 문항 응답에 {n} 번째 문항이 없음"))
            continue
        idx = V.sents_index(u, docs)
        q0, _bad = V.to_question(n, raw, idx)
        q = SC.shuffle_choice(
            q0, str(raw.get("rationale") or ""), idx, seed=p.seed, unit_id=u.id, qi=n
        )
        want_user = SC.user_turn(docs, q)
        want_asst = (q.rationale.strip() + "\n" + SC.answer_line(q)).strip()
        if (
            r["messages"][0]["content"] != want_user
            or r["messages"][1]["content"] != want_asst
            or list(c["options"]) != list(q.options)
            or str(c["answer"]) != q.answer
        ):
            f.append(
                _f(
                    "cg.recheck",
                    f"{r['id']}: 레코드 글이 장부 모델 응답에서 다시 지은 글(보기 순서·정답 번호·풀이·답 줄)과 다름",
                )
            )
    return f


def post_units(
    d: Path, out: Path, p: CasegenParams, siblings: dict[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    if not (d / "units.json").is_file():
        return [_f("units.header", "units.json 이 없습니다")]
    uj, lines = GK.read_units_dir(d)
    calls = list(F.iter_shards(d / "calls"))
    hf, fatal = GK.units_header_problems(
        TOOL, UNITS_HEAD, d, uj, lines, p, count_lines=lines, count_what="자리 줄"
    )
    f += hf
    if fatal:
        return f
    keys = {c["call_key"] for c in calls}
    for ln in lines:
        if not set(ln) >= UNIT_KEYS or ln["status"] not in STATUSES or ln["kind"] != "unit":
            f.append(_f("units.fields", f"{ln.get('id')}: 키·status·kind 가 어긋남"))
            continue
        cks = [k for a in ln["attempts"] for k in a.get("call_keys", [])]
        cks += list((ln.get("c2") or {}).get("call_keys", []))
        cks += [k for a in ln["attempts"] for k in ((a.get("c2") or {}).get("call_keys") or [])]
        bad = GK.call_keys_resolve_problem(ln["id"], cks, keys)
        if bad is not None:
            f.append(bad)
    f += GK.calls_problems(calls, uj)
    inp = Inputs(out, p)
    if [ln["unit_id"] for ln in lines] != [u.id for u in inp.plan.units]:
        f.append(
            _f(
                "units.covers_input",
                f"입력에서 다시 지은 자리 {len(inp.plan.units)} 개와 장부 줄 {len(lines)} 개가 다릅니다(자리마다 줄 하나)",
            )
        )
    else:
        for ln, u in zip(lines, inp.plan.units, strict=True):
            want = (
                (u.skip_reason, list(u.forms), PL.sha(u.assignment or ""))
                if u.skip_reason is None
                else (u.skip_reason, [], None)
            )
            got = (
                ln["reasons"][0] if ln["status"] == "skipped" else None,
                ln.get("forms") or [],
                ln.get("assignment_sha256"),
            )
            if u.skip_reason is None:
                got = (None, got[1], got[2])
            if got != want:
                f.append(
                    _f(
                        "cg.assign_matches_plan",
                        f"{ln['id']}: 장부의 건너뜀 사유·꼴·배정 지문이 입력에서 다시 지은 것과 다름",
                    )
                )
                break
    f += _checks_ran(lines)
    f += GK.secret_scan(d)
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    for x in F.ledger_closure_problems(ms.get("casegen.ledger")):
        f.append(_f("cg.ledger_matches", f"casegen.ledger: {x}"))
    if (ms.get("casegen.ledger") or {}).get("in") != len(lines):
        f.append(
            _f("cg.ledger_matches", f"casegen.ledger.in 이 단위 줄 수({len(lines)})와 다릅니다")
        )
    if uj.get("replayed_from"):
        f += GK.replay_sent_zero(TOOL, d, uj)
    return f + F.common_postcheck(d, MEASURE_NAMES)


def _checks_ran(lines: list[dict[str, Any]]) -> list[F.Finding]:
    """`cg.checks_ran`(v1 「실행 안 함」 사고): 선언 검사마다, 그 단계까지 간(내장 항목에 안 걸린) 시도가 하나라도 있으면 실행(pass|fail) 건수 > 0."""
    declared = [(c["name"], c.get("step")) for c in _pack().checks().get("checks") or []]
    hard = set(PF._HARD_SKIP_CHECKS)
    ran: Counter[str] = Counter()
    reached: Counter[str] = Counter()
    for ln in lines:
        for a in ln["attempts"]:
            c1 = a.get("c1") or {}
            if any(c1.get(h) == "fail" for h in hard) or not c1:
                continue
            for name, step in declared:
                if a.get("step") not in (None, step) or name not in c1:
                    continue
                reached[name] += 1
                if c1[name] in ("pass", "fail"):
                    ran[name] += 1
    return [
        _f(
            "cg.checks_ran",
            f"선언 검사 {name} 가 해당 시도 {reached[name]} 개에서 한 번도 돌지 않았습니다",
        )
        for name, _s in declared
        if reached[name] > 0 and ran[name] == 0
    ]


def postcheck(artifact_dir: Path, *, out: Path | None = None) -> list[F.Finding]:
    """개발 명령 `postcheck <산출물 디렉터리>` — 기존 산출물 단독 재검사(generate 의 items·units, sheet 의 시트)."""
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
    p = CasegenParams.model_validate(body["params"])
    if m["type"] == "audit_sheet":
        from . import sheet as SH  # noqa: PLC0415

        return SH.post_sheet(d, out, p)
    if m["type"] == "rl_tasks":
        from . import rltasks as RL  # noqa: PLC0415

        return RL.post_tasks(d, out, p)
    if m["type"] == "case_sft_jsonl":
        return post_items(d, out, p)
    return post_units(d, out, p)


__all__ = ["FRAMES_IMPLEMENTED", "MEASURE_NAMES", "UNITS_HEAD", "postcheck", "precheck", "validate"]
