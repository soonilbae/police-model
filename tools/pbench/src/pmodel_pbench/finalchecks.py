# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806 — 모듈 한 글자 별칭(F·H·D·N·Q·S·T·M) · 길이 L
"""`final`·`final_gen` 의 시작 전 검사(precheck)와 사후 검사(postcheck — 봉인 승인의 기계 검사, pbench.md §20.6·§20.7).

postcheck 의 재셈(`pbench.final_split_recheck`·`pbench.groups_recheck`·`pbench.blocklist_covers`·`pbench.gen_not_near_human`)은 산출 쪽 함수(final.build·gen.build)를
부르지 않고 입력에서 따로 구현한다(PB-69 — 자기 인증 금지). 새 타입 `contam_report`·`overlap_index` 의 경계 검사는 이 파일에 둔다(공유 typechecks.py 는 derive 와 같은 사본이라 고치지 않음 — §20.12).
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import _frame as F
from . import devsuite as D
from . import final as FN
from . import gen as G
from . import mhash as MH
from . import (
    near as NRC,  # 상수(조각 크기·밴드·틀 규칙 수치)만 — 판정 함수는 부르지 않는다(indep_near 가 따로 구현)
)
from . import norm as N
from . import qaunits as Q
from . import typechecks as T
from ._vendor import manifest as M
from .params import CACHE_IGNORE, FinalGenParams, FinalParams

NEW_TYPES = ("contam_report", "overlap_index")
_REF_FINAL = (
    "external",
    "context",
    "candidates",
    "qa_domain",
    "registry",
    "registry_eval",
    "marks",
    "blocklist_other",
)
_REF_GEN = ("gen_items", "registry", "near_index", "blocklist_human", "gen_prior")
FINAL_ROLES = (
    "id_registry",
    "suite_final_heldout",
    "suite_final_aux",
    "suite_scored",
    "blocklist",
    "contam",
    "near_index",
)
SUITE_ROLES = {
    "suite_final_heldout": "final_heldout",
    "suite_final_aux": "final_aux",
    "suite_scored": "scored",
}
_HEX12 = frozenset("0123456789abcdef")
WINDOW = 20


# ═════════════════════════ 새 타입 경계 검사 ═════════════════════════
def _jsonl_rows(d: Path, sub: str, problems: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for p in F.shard_paths(Path(d) / sub):
        try:
            for _, line in F.read_lines(p):
                rows.append(__import__("json").loads(line))
        except (UnicodeDecodeError, ValueError) as e:
            problems.append(f"{p.name}: {type(e).__name__}")
    return rows


def _layout(d: Path, allowed: list[str], sub: str) -> list[str]:
    return list(T.layout_problems(d, allowed, [sub]))


def check_contam(d: Path) -> dict[str, list[str]]:
    """types `contam_report`(v1-draft — pbench.md §20.13 ③): layout·jsonl.parse_utf8·entry.required_fields·entry.order_by_key·contam.header."""
    out: dict[str, list[str]] = defaultdict(list)
    out["layout.contam_shards"] += _layout(d, ["contam.json"], "items")
    probs: list[str] = []
    rows = _jsonl_rows(d, "items", probs)
    out["jsonl.parse_utf8"] += probs
    want = {"eval_ref", "suite", "origin", "train_hits", "kmmlu_hit", "cross_tier"}
    for r in rows:
        th = r.get("train_hits")
        ok = (
            set(r) == want
            and isinstance(r["eval_ref"], str)
            and len(r["eval_ref"]) == 12
            and set(r["eval_ref"]) <= _HEX12
            and r["suite"] in FN.SUITE_NAMES
            and r["origin"] in T.ITEM_ORIGINS
            and isinstance(r["cross_tier"], bool)
            and (
                th is None
                or (
                    isinstance(th, dict)
                    and set(th) == {"item", "item_answer", "passage", "citation"}
                )
            )
        )
        if not ok:
            out["entry.required_fields"].append(f"{r.get('eval_ref')!r}: 키·값이 맞지 않음")
    ks = [(r.get("eval_ref"), r.get("suite")) for r in rows]
    if any(not (a < b) for a, b in zip(ks, ks[1:], strict=False)):
        out["entry.order_by_key"].append("(eval_ref, suite) 오름차순·중복 없음이 아님")
    hp = Path(d) / "contam.json"
    if not hp.is_file():
        out["contam.header"].append("contam.json 이 없음")
    else:
        h = F.read_json(hp)
        need = {"rules", "dev_conflicts", "kmmlu_hits", "inputs"}
        if not isinstance(h, dict) or need - set(h):
            out["contam.header"].append(f"contam.json 키가 모자람: {sorted(need - set(h or {}))}")
        else:
            for x in h["dev_conflicts"] or []:
                if set(x) != {"item_id", "dev_suite"}:
                    out["contam.header"].append(f"dev_conflicts 줄의 키: {sorted(x)}")
                    break
            for x in h["kmmlu_hits"] or []:
                if set(x) != {"kmmlu", "exam", "exam_suite", "match"} or x["match"] not in (
                    "exact",
                    "near",
                ):
                    out["contam.header"].append(f"kmmlu_hits 줄의 키·값: {sorted(x)}")
                    break
    return {k: v for k, v in out.items() if v}


def check_index(d: Path) -> dict[str, list[str]]:
    """types `overlap_index`(v1-draft — §20.13 ②): layout·jsonl.parse_utf8·index.fields·entry.order_by_key. 글·보기·정답은 없음."""
    out: dict[str, list[str]] = defaultdict(list)
    out["layout.index_shards"] += _layout(d, ["index.json"], "items")
    probs: list[str] = []
    rows = _jsonl_rows(d, "items", probs)
    out["jsonl.parse_utf8"] += probs
    want = {"eval_ref", "suite", "len_norm", "exact_key", "bands"}
    for r in rows:
        ok = (
            set(r) == want
            and isinstance(r["eval_ref"], str)
            and len(r["eval_ref"]) == 12
            and set(r["eval_ref"]) <= _HEX12
            and isinstance(r["len_norm"], int)
            and isinstance(r["exact_key"], str)
            and r["exact_key"].startswith("sha256:")
            and len(r["exact_key"]) == 7 + 64
            and isinstance(r["bands"], list)
        )
        if not ok:
            out["index.fields"].append(
                f"{r.get('eval_ref')!r}: 키·값이 맞지 않음(글 칸이 있으면 안 됨)"
            )
    ks = [(r.get("eval_ref"), r.get("suite")) for r in rows]
    if any(not (a < b) for a, b in zip(ks, ks[1:], strict=False)):
        out["entry.order_by_key"].append("(eval_ref, suite) 오름차순·중복 없음이 아님")
    hp = Path(d) / "index.json"
    if not hp.is_file():
        out["index.fields"].append("index.json 이 없음")
    else:
        h = F.read_json(hp)
        if not isinstance(h, dict) or {"rules", "inputs"} - set(h):
            out["index.fields"].append("index.json 의 rules·inputs 가 없음")
        elif {"tmpl", "norm", "shingle", "bands", "rows"} - set(h["rules"] or {}):
            out["index.fields"].append("index.json.rules 의 칸이 모자람")
    return {k: v for k, v in out.items() if v}


def check_new_type(type_: str, d: Path) -> list[F.Finding]:
    chk = check_contam if type_ == "contam_report" else check_index
    return [F.Finding(k, "postcheck_failed", "; ".join(v)) for k, v in chk(d).items()]


# ═════════════════════════ 입력 읽기 ═════════════════════════
def _expect(role: str) -> str:
    return {
        "external": "qa_jsonl",
        "qa_domain": "qa_jsonl",
        "context": "text_jsonl",
        "candidates": "bench_candidates",
        "gen_items": "bench_candidates",
        "registry": "id_registry",
        "registry_eval": "id_registry",
        "marks": "clean_marks",
        "blocklist_other": "blocklist",
        "blocklist_human": "blocklist",
        "gen_prior": "blocklist",
        "near_index": "overlap_index",
    }[role]


def load_inputs(
    command: str, p: Any, out: Path, f: list[F.Finding], *, sample: bool
) -> dict[str, list[F.Input]]:
    roles = _REF_FINAL if command == "final" else _REF_GEN
    res: dict[str, list[F.Input]] = {r: [] for r in roles}
    for role in roles:
        v = getattr(p, role)
        refs = v if isinstance(v, list) else ([] if v is None else [v])
        for i, ref in enumerate(refs):
            name = f"{role}[{i}]" if isinstance(v, list) else role
            try:
                res[role].append(
                    F.load_input(
                        out,
                        name,
                        ref.model_dump(),
                        expect_type=_expect(role),
                        consumer_is_sample=sample,
                    )
                )
            except F.Fail as e:
                f.extend(e.findings)
    return res


def read_rows(inp: F.Input, sub: str) -> list[dict[str, Any]]:
    return list(F.iter_shards(inp.dir / sub))


def _eval_units(ins: dict[str, list[F.Input]]) -> list[dict[str, Any]]:
    return read_rows(ins["registry_eval"][0], "units")


def approval_problems(p: Any, out: Path, name: str, refs: tuple[str, ...]) -> list[str]:
    """승인 값 D2-NNNN@<id12> 의 표본이 지금 실행과 같은 입력·파라미터·도구 판인가(pbench.md §17.11 ⑥-5 와 같은 대조 — final·final_gen 의 첫 산출물 이름 아래)."""
    val = p.full_run_approval or ""
    dec, _, id12 = val.partition("@")
    d = Path(out) / TOOL / name / id12
    head = f"승인 값 {val}"
    if not (d / M.MANIFEST_NAME).is_file():
        return [f"{head}: 표본 산출물 {TOOL}/{name}/{id12} 가 출력 루트에 없음"]
    try:
        m = M.read_manifest(d) or {}
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    except (M.ManifestError, OSError) as e:
        return [f"{head}: 표본 산출물을 읽지 못함 — {e}"]
    from .params import dump  # noqa: PLC0415

    sp = dict(body.get("params") or {})
    diffs: list[str] = []
    if sp.get("limit") is None:
        diffs.append("표본 실행 산출물이 아님(limit = null)")
    drop = {"limit", *CACHE_IGNORE}

    def ident(d_: dict[str, Any]) -> dict[str, Any]:
        o: dict[str, Any] = {}
        for k, v in d_.items():
            if k in drop:
                continue
            if k in refs:
                v = (
                    [x.get("content_id") for x in v]
                    if isinstance(v, list)
                    else (v or {}).get("content_id")
                )
            o[k] = v
        return o

    a, b = ident(sp), ident(dump(p))
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            diffs.append(f"파라미터 {k} 가 다름(표본 {a.get(k)!r:.60} · 지금 {b.get(k)!r:.60})")
    if (
        body.get("contract_version") != CONTRACT_VERSION
        or m.get("contract_version") != CONTRACT_VERSION
        or (m.get("producer") or {}).get("tool_version") != TOOL_VERSION
    ):
        diffs.append("도구 판(tool_version·contract_version)이 다름")
    else:
        try:
            key = F.derivation_key(
                body,
                [
                    {"role": x["role"], "content_id": x["content_id"]}
                    for x in m.get("parents") or []
                ],
            )
            if key != m.get("derivation_key"):
                diffs.append("도구 소스가 다름(표본을 만든 뒤 도구 코드가 바뀜)")
        except (KeyError, M.ManifestError) as e:
            diffs.append(f"표본의 캐시 키를 다시 셈하지 못함: {e}")
    return [f"{head}({dec}): 표본 {id12} 과 지금 실행이 다름 — {x}" for x in diffs]


# ═════════════════════════ precheck ═════════════════════════
def _common_param_findings(command: str, p: Any) -> list[F.Finding]:
    f: list[F.Finding] = []
    if p.position != "balanced_cyclic":
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"position = {p.position} 은 이 판에서 구현되지 않았습니다(구현된 값: balanced_cyclic)",
            )
        )
    miss = (
        [
            "exact_max_chars",
            "jaccard_from_chars",
            "jaccard",
            "short_min_words",
            "answer_token_vocab",
        ]
        if p.near_dup is None
        else p.near_dup.missing()
    )
    if miss:
        f.append(
            F.Finding(
                "params.near_dup_set",
                "param_value_missing",
                f"근접 중복 경계값(config holdout.near_dup)이 비었습니다(빈 칸 {miss}) — `pmodel run holdout_overlap` 의 실측 표(`pmodel show holdout_overlap`)를 보고 사람이 값을 적은 뒤 다시 실행합니다",
            )
        )
    return f


def precheck_final(
    p: FinalParams, out: Path, name: str | None, f: list[F.Finding]
) -> list[F.Finding]:
    f += _common_param_findings("final", p)
    sample = p.limit is not None
    ins = load_inputs("final", p, out, f, sample=sample)
    if any(x.item == "inputs.manifest" for x in f):
        return f
    allin = [x for v in ins.values() for x in v]
    for inp in allin:
        if inp.manifest["type"] in ("clean_marks",):
            continue
        f += T.findings(
            inp.manifest["type"],
            inp.dir,
            out=Path(out),
            error="input_invalid",
            item="inputs.boundary_recheck",
        )
    for role in ("external", "context", "candidates"):
        for inp in ins[role]:
            why = F.rights_action_problem(inp, "evaluate")
            if why:
                f.append(F.Finding("rights.evaluate_allowed", "rights_action_denied", why))
                if role == "external":
                    f.append(F.Finding("inputs.external_kind", "rights_action_denied", why))
    reg, ev = ins["registry"][0], ins["registry_eval"][0]
    hdr = _read_hdr(reg)
    if hdr.get("version") != "v0" or hdr.get("purpose") != "study":
        f.append(
            F.Finding(
                "inputs.registry_version_v0",
                "input_invalid",
                f"registry 가 version = {hdr.get('version')!r}·purpose = {hdr.get('purpose')!r} 입니다 — 연구용 v0(id-registry-study-v0)만 받습니다",
            )
        )
    for c in ins["candidates"]:
        pc = {
            x["content_id"] for x in c.manifest.get("parents") or [] if x.get("role") == "registry"
        }
        if reg.content_id not in pc:
            f.append(
                F.Finding(
                    "inputs.candidates_registry_same",
                    "input_invalid",
                    f"채점형 후보 {c.role}({c.ref})가 다른 보존 목록으로 만들어졌습니다(후보의 registry {sorted(pc)} ≠ {reg.content_id}) — 채점형 후보를 연구용 보존 목록으로 다시 만듭니다(`pmodel run derive_bench_study`)",
                )
            )
    ext_rows = [(e.role, read_rows(e, "records")) for e in ins["external"]]
    srcs = {str(r.get("source")) for _, rows in ext_rows for r in rows}
    lost = [s for s in p.final_heldout_sources if s not in srcs]
    if lost:
        f.append(
            F.Finding(
                "inputs.final_sources_present",
                "input_invalid",
                f"최종 보존 원천 {lost} 의 qa 산출물이 external 입력에 없습니다(없으면 최종 보존 묶음이 빕니다)",
            )
        )
    _kinds, bad = FN.classify_sources(ext_rows, list(p.final_heldout_sources))
    for b in bad:
        f.append(F.Finding("inputs.external_roles", "input_invalid", b))
    eval_units = _eval_units(ins)
    ev_rec = {u["doc_id"] for u in eval_units if u["kind"] == "record"}
    miss = [r.get("id") for _, rows in ext_rows for r in rows if r.get("id") not in ev_rec]
    if miss:
        f.append(
            F.Finding(
                "inputs.external_registered",
                "input_invalid",
                f"external 기록 {len(miss)} 개가 평가 목록 {ev.ref} 에 record 단위로 없습니다(예 {miss[:3]}) — 평가 목록을 이 입력으로 다시 만듭니다",
            )
        )
    # 표시 겹이 같은 평가 목록으로 만들어졌나
    try:
        mh = F.read_json(ins["marks"][0].dir / "marks.json")
    except (OSError, ValueError):
        mh = {}
    if ev.content_id not in {x.get("content_id") for x in mh.get("inputs") or []}:
        f.append(
            F.Finding(
                "inputs.marks_eval_list_same",
                "input_invalid",
                f"marks 의 평가 목록이 registry_eval({ev.ref}) 과 다른 산출물이거나 marks.json.inputs 에 없습니다 — prep cross 를 같은 평가 목록으로 다시 돌립니다",
            )
        )
    # 개발 묶음 차단목록의 id 층이 v0.1 ∪ 평가 목록 단위 안인가(덮임)
    if ins["blocklist_other"]:
        v0_ids = {u["unit_id"] for u in read_rows(reg, "units")}
        covered = v0_ids | {u["unit_id"] for u in eval_units}
        for b in ins["blocklist_other"]:
            try:
                bh = F.read_json(b.dir / "blocklist.json")
            except (OSError, ValueError):
                bh = {}
            if bh.get("norm_version") not in T.KNOWN_NORM_VERSIONS:
                f.append(
                    F.Finding(
                        "inputs.other_blocklists_covered",
                        "input_invalid",
                        f"{b.role}({b.ref}) 의 norm_version {bh.get('norm_version')!r} 를 모름",
                    )
                )
            out_ids = [r["unit_id"] for r in read_rows(b, "ids") if r["unit_id"] not in covered]
            if out_ids:
                f.append(
                    F.Finding(
                        "inputs.other_blocklists_covered",
                        "input_invalid",
                        f"{b.role}({b.ref}) 의 id 층 단위 {len(out_ids)} 개가 v0.1 ∪ 평가 목록 단위 밖입니다(예 {out_ids[:3]})",
                    )
                )
    # 계획(적격 문항·gate) — gate 고정 기록 대조·수·지문
    if not any(x.item == "inputs.external_roles" for x in f):
        try:
            plan = FN.plan_external(ext_rows, p)
        except F.Fail as e:
            f.extend(e.findings)
            plan = None
        if plan is not None:
            any_sample = any(M.is_sample_artifact(e.manifest, e.dir) for e in ins["external"])
            if not any_sample and plan.gate_sha != p.gate_ids_sha256:
                f.append(
                    F.Finding(
                        "inputs.gate_ids_fixed",
                        "input_invalid",
                        f"gate 목록 sha256 {plan.gate_sha} 이 고정 기록 {p.gate_ids_sha256} 과 다릅니다 — gate 목록이 기준점 때 고정한 것과 다릅니다(입력 기출 산출물·시드·분할 값이 바뀌었는지 `pmodel show holdout_dev` 와 대조)",
                    )
                )
            if not any_sample and not sample:
                if p.exam_split.reserve is not None and plan.n_final != p.exam_split.reserve:
                    f.append(
                        F.Finding(
                            "params.exam_split_feasible",
                            "input_invalid",
                            f"최종 보존 원천의 적격 문항 {plan.n_final} 개가 config 수(reserve = {p.exam_split.reserve})와 다릅니다 — 입력 또는 config holdout.polqa_split 을 확인",
                        )
                    )
                if plan.exam is not None and len(plan.gate_ids) < min(
                    p.exam_split.gate, plan.exam["total"]
                ):
                    f.append(
                        F.Finding(
                            "params.exam_split_feasible",
                            "input_invalid",
                            "gate 합계가 요구 몫에 못 미침",
                        )
                    )
            need_ids = {
                it["_ref_doc"]
                for it in plan.items
                if it["_ctx"] and (it["_branch"] == "final" or it["id"] in set(plan.gate_ids))
            }
            ctx_items = [
                it
                for it in plan.items
                if it["_ctx"] and (it["_branch"] == "final" or it["id"] in set(plan.gate_ids))
            ]
            if ctx_items:
                docs, clash = (
                    D.read_context_docs(ins["context"], {d for d in need_ids if d})
                    if ins["context"]
                    else (None, [])
                )
                why = [
                    m
                    for it in ctx_items
                    if (
                        m := D.context_problem(
                            {
                                "id": it["id"],
                                "prompt": {"context_mode": "embedded"},
                                "doc_ref": {
                                    "doc_id": it["_ref_doc"],
                                    "resolved": it["_ref_doc"] is not None,
                                },
                            },
                            docs,
                        )
                    )
                    is not None
                ]
                if why or clash:
                    f.append(
                        F.Finding(
                            "inputs.context_docs",
                            "input_invalid",
                            f"지문이 필요한 봉인 문항 {len(ctx_items)} 개 가운데 {len(why)} 개가 지문을 얻지 못하거나 같은 문서 id 가 다른 글로 둘 이상 있습니다(예 {(why or clash)[:2]}) — 레시피 run 의 consumes.context 에 지문 산출물을 더합니다",
                        )
                    )
    if p.giant_component_max_share is None and not sample:
        f.append(
            F.Finding(
                "params.giant_share_set",
                "param_value_missing",
                "거대 성분 경보 몫(config holdout.giant_component_max_share)이 비었습니다 — `pmodel run holdout_overlap` 의 실측 표를 보고 사람이 값을 적은 뒤 다시 실행합니다(표본 실행은 셈만)",
            )
        )
    for why in F.revoked_problems(Path(out), [x.content_id for x in allin]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    f += _approval(p, out, name, _REF_FINAL)
    return f


def _approval(p: Any, out: Path, name: str | None, refs: tuple[str, ...]) -> list[F.Finding]:
    if p.limit is not None:
        return []
    if p.full_run_approval is None:
        return [
            F.Finding(
                "params.full_run_approved",
                "full_run_not_approved",
                "표본 실행이 아닌데 전체 실행 승인 값(full_run_approval = D2-NNNN@<표본 산출물 id 12자>)이 비었음",
            )
        ]
    return [
        F.Finding("params.full_run_approved", "full_run_not_approved", m)
        for m in approval_problems(p, out, name or "", refs)
    ]


def _read_hdr(inp: F.Input) -> dict[str, Any]:
    try:
        return F.read_json(inp.dir / "registry.json")
    except (OSError, ValueError):
        return {}


def precheck_gen(
    p: FinalGenParams, out: Path, name: str | None, f: list[F.Finding]
) -> list[F.Finding]:
    f += _common_param_findings("final_gen", p)
    sample = p.limit is not None
    ins = load_inputs("final_gen", p, out, f, sample=sample)
    if any(x.item == "inputs.manifest" for x in f):
        return f
    allin = [x for v in ins.values() for x in v]
    for inp in allin:
        t = inp.manifest["type"]
        if t == "overlap_index":
            f += [
                F.Finding("inputs.boundary_recheck", "input_invalid", f"{k}: " + "; ".join(v))
                for k, v in check_index(inp.dir).items()
            ]
        elif t == "bench_candidates":
            f += T.findings(
                t,
                inp.dir,
                out=Path(out),
                error="input_invalid",
                item="inputs.boundary_recheck",
                skip=("item.units_registered",),
            )
        else:
            f += T.findings(
                t, inp.dir, out=Path(out), error="input_invalid", item="inputs.boundary_recheck"
            )
    for inp in ins["gen_items"]:
        why = F.rights_action_problem(inp, "evaluate")
        if why:
            f.append(F.Finding("rights.evaluate_allowed", "rights_action_denied", why))
    rows = [(i.role, read_rows(i, "items")) for i in ins["gen_items"]]
    bad = [m for _, rs in rows for m in G.review_problems(rs)]
    if bad:
        f.append(
            F.Finding(
                "inputs.gen_reviewed",
                "input_invalid",
                f"검수 통과 표지가 없는 생성 문항 {len(bad)} 개(예 {bad[:3]}) — 사람 전수 검수를 통과한 생성 문항만 받습니다(생성 도구의 검수 결과 반영 단계를 먼저 실행합니다)",
            )
        )
    reg, near, hum = ins["registry"][0], ins["near_index"][0], ins["blocklist_human"][0]
    rh = _read_hdr(reg)
    if rh.get("version") != "v0.1":
        f.append(
            F.Finding(
                "inputs.registry_v01",
                "input_invalid",
                f"registry 가 version = {rh.get('version')!r} 입니다 — final 이 낸 v0.1 만 받습니다",
            )
        )
    try:
        nin = F.read_json(near.dir / "index.json").get("inputs")
        hin = F.read_json(hum.dir / "blocklist.json").get("inputs")
    except (OSError, ValueError):
        nin = hin = None
    if not (nin == rh.get("inputs") == hin):
        f.append(
            F.Finding(
                "inputs.registry_v01",
                "input_invalid",
                "near_index·blocklist_human·registry 가 같은 final 실행의 산출물이 아닙니다(각 산출물이 적은 inputs 가 다름) — 셋 다 같은 final 산출물에서 옵니다",
            )
        )
    if ins["gen_prior"]:
        have = {r["item_id"] for r in read_rows(ins["gen_prior"][0], "derived")}
        mine = {r["id"] for _, rs in rows for r in rs}
        lost = sorted(have - mine)
        if lost:
            f.append(
                F.Finding(
                    "inputs.gen_prior_contained",
                    "input_invalid",
                    f"직전 생성 차단목록의 문항 {len(lost)} 개가 이번 입력에 없습니다(예 {lost[:3]}) — 새 판은 옛 판 문항을 모두 품어야 합니다(봉인 문항을 빼지 않음)",
                )
            )
    for why in F.revoked_problems(Path(out), [x.content_id for x in allin]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    f += _approval(p, out, name, _REF_GEN)
    return f


# ═════════════════════════ postcheck — 독립 재셈 ═════════════════════════
def indep_groups(
    v0_units: list[dict[str, Any]],
    eval_units: list[dict[str, Any]],
    ext_rows: list[dict[str, Any]],
    dom_rows: list[tuple[str, str, str]],
    near: dict[str, Any] | None = None,
    passage: dict[str, list[str]] | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    """v0.1 묶음을 계약 문안(§20.3 ④)에서 **따로** 다시 셈(BFS) — final.build_graph·_UF 를 부르지 않는다.
    near = indep_near 의 결과(근접 간선 — 노드 이름 쌍), passage = 같은 지문 dup_group → 평가 기록 id 목록(다시 읽은 것).
    반환 = ({노드: 성분 id}, {학습 쪽 기록 id: 성분 id(평가 문항과 한 성분인 것만)})."""
    adj: dict[str, set[str]] = defaultdict(set)

    def link(a: str, b: str) -> None:
        adj[a].add(b)
        adj[b].add(a)

    for u in v0_units:
        adj[f"v0|{u['group_id']}"]
    for u in eval_units:
        adj[f"ev|{u['group_id']}"]
    evg = {u["doc_id"]: u["group_id"] for u in eval_units if u["kind"] == "record"}
    v0rec = {u["doc_id"]: u["group_id"] for u in v0_units if u["kind"] == "record"}
    classes: dict[str, list[str]] = defaultdict(list)
    for r in ext_rows:
        k = Q.question_key(r)
        if k is not None and r["id"] in evg:
            classes[k].append(f"ev|{evg[r['id']]}")
    for (
        rid,
        _src,
        k,
    ) in dom_rows:  # (기록 id, 원천, 줄기+정렬 보기 열쇠) — 평가 열쇠와 겹치는 기록만 들어옴
        if k in classes:
            classes[k].append(f"v0|{v0rec[rid]}" if rid in v0rec else f"dom|{rid}")
    for nodes in classes.values():
        for n in nodes:
            adj[n]
            link(nodes[0], n)
    if near is not None:
        # 항목 단위만으로 된 v0 묶음(§3.3 「항목은 자기 하나가 묶음」)은 근접 간선이 닿아도 잇지 않는다 — final.item_only_nodes 와 따로 셈
        kinds_by_group: dict[str, set[str]] = defaultdict(set)
        for u in v0_units:
            kinds_by_group[u["group_id"]].add(u["kind"])
        item_only = {f"v0|{g}" for g, ks in kinds_by_group.items() if ks == {"item"}}
        for a, b in near["ee"]:
            adj[a]
            adj[b]
            if a not in item_only and b not in item_only:
                link(a, b)
        for a, rid in near["ed"]:
            b = f"v0|{v0rec[rid]}" if rid in v0rec else f"dom|{rid}"
            adj[a]
            adj[b]
            if a not in item_only and b not in item_only:
                link(a, b)
    for rids in (passage or {}).values():
        ns = [f"ev|{evg[r]}" for r in rids if r in evg]
        for n in ns:
            adj[n]
            link(ns[0], n)
    comp: dict[str, str] = {}
    seen: set[str] = set()
    for start in sorted(adj):
        if start in seen:
            continue
        stack, got = [start], {start}
        while stack:
            x = stack.pop()
            for y in adj[x] - got:
                got.add(y)
                stack.append(y)
        seen |= got
        name = min(("group:" + n[4:]) if n.startswith("dom|") else n.split("|", 1)[1] for n in got)
        for n in got:
            comp[n] = name
    with_eval = {c for n, c in comp.items() if n.startswith("ev|")}
    dom = {n[4:]: c for n, c in comp.items() if n.startswith("dom|") and c in with_eval}
    return comp, dom


def _all_windows(texts: list[str]) -> set[str]:
    w: set[str] = set()
    for t in texts:
        n = N.norm(t)
        w |= {n[i : i + WINDOW] for i in range(0, max(0, len(n) - WINDOW + 1))}
    return w


def no_eval_text_problems(d: Path, windows: set[str]) -> list[str]:
    """prep `no_eval_text` 와 같은 꼴 — 봉인 문항 정규화 글의 20자 창이 이 산출 어느 파일에도 없음(해시·id 만 있어야 하는 산출물용)."""
    bad: list[str] = []
    for p in sorted(Path(d).rglob("*")):
        if not p.is_file() or p.name in (M.MANIFEST_NAME,):
            continue
        try:
            if p.suffix == ".zst":
                text = "\n".join(line for _, line in F.read_lines(p))
            else:
                text = p.read_text(encoding="utf-8", errors="replace")
        except (OSError, UnicodeDecodeError):
            continue
        n = N.norm(text)
        if any(n[i : i + WINDOW] in windows for i in range(0, max(0, len(n) - WINDOW + 1))):
            bad.append(f"{p.relative_to(d).as_posix()} 에 봉인 문항의 {WINDOW}자 창이 있음")
    return bad


def expected_derived(
    items: list[dict[str, Any]], orig_q: dict[str, str], other: list[dict[str, Any]]
) -> dict[str, str]:
    """차단목록 파생 층의 기대 — 열쇠 → 가장 작은 item_id. 접기 전 원문 질문(orig_q)으로(없으면 문항 자기 질문). N 의 열쇠 함수만 씀(H.derived_layer 를 부르지 않음)."""
    exp: dict[str, str] = {}

    def put(k: str, i: str) -> None:
        if k not in exp or i < exp[k]:
            exp[k] = i

    for it in items:
        q = orig_q.get(it["id"], it["prompt"]["question"])
        a = it["answer"]["text"]
        put(N.key_question(q), it["id"])
        put(N.key_question_answer(q, a), it["id"])
        t = it.get("title")
        if isinstance(t, str) and t.strip():
            put(N.key_title_answer(t, a), it["id"])
    for r in other:
        put(r["key"], r["item_id"])
    return exp


def blocklist_covers(
    d: Path,
    items: list[dict[str, Any]],
    orig_q: dict[str, str],
    other: list[dict[str, Any]],
    unit_ids: list[str] | None,
) -> list[F.Finding]:
    got = {r["key"]: r["item_id"] for r in F.iter_shards(Path(d) / "derived")}
    want = expected_derived(items, orig_q, other)
    f: list[F.Finding] = []
    if got != want:
        miss = sorted(set(want) - set(got))
        extra = sorted(set(got) - set(want))
        f.append(
            F.Finding(
                "pbench.blocklist_covers",
                "postcheck_failed",
                f"파생 층이 이 run 묶음 문항 × 열쇠 + 다른 차단목록 줄과 다릅니다(없는 열쇠 {len(miss)} 개, 더 있는 열쇠 {len(extra)} 개, item_id 다름 {sum(1 for k in set(got) & set(want) if got[k] != want[k])} 개)",
            )
        )
    ids = [r["unit_id"] for r in F.iter_shards(Path(d) / "ids")]
    if unit_ids is not None and ids != sorted(unit_ids):
        f.append(
            F.Finding(
                "pbench.blocklist_covers",
                "postcheck_failed",
                f"id 층 {len(ids)} 줄이 v0.1 단위 {len(unit_ids)} 개와 다릅니다",
            )
        )
    if unit_ids is None and ids:
        f.append(
            F.Finding(
                "pbench.blocklist_covers",
                "postcheck_failed",
                "생성 갈래 차단목록의 id 층은 0 줄이어야 합니다",
            )
        )
    return f


def sealed_windows(items: list[dict[str, Any]], orig_q: dict[str, str]) -> set[str]:
    texts: list[str] = []
    for it in items:
        texts.append(orig_q.get(it["id"], it["prompt"]["question"]))
        texts += [o["text"] for o in it["prompt"]["options"]]
    return _all_windows(texts)


# ═════════════════════════ 근접 중복 독립 재셈(PB-69) ═════════════════════════
_DIGITS_I = __import__("re").compile(r"\d")


def _i_question(rec: dict[str, Any]) -> str | None:
    p = rec.get("prompt") or {}
    q = p.get("question")
    if not (isinstance(q, str) and q.strip()):
        q = p.get("instruction")
    return q if isinstance(q, str) and q.strip() else None


def _i_options(rec: dict[str, Any]) -> list[str]:
    return [
        str(o.get("text") or "")
        for o in (rec.get("prompt") or {}).get("options") or []
        if isinstance(o, dict)
    ]


def _i_prefix(strings: list[str]) -> str:
    """strings 의 ⌈1%⌉(최소 20)개 이상이 공유하는 가장 긴 머리 — 정렬한 창 방식을 따로 구현."""
    pool = sorted(x for x in strings if x)
    need = max(NRC.TMPL_MIN_COUNT, -(-len(pool) // 100))
    if len(pool) < need:
        return ""
    best, at = 0, 0
    for i in range(len(pool) - need + 1):
        a, b = pool[i], pool[i + need - 1]
        k = 0
        for x, y in zip(a, b, strict=False):
            if x != y:
                break
            k += 1
        if k > best:
            best, at = k, i
    return pool[at][:best]


def _i_cut(stem: str, head: str, tail: str) -> str:
    s = stem
    if head and s.startswith(head):
        s = s[len(head) :]
    if tail and s.endswith(tail):
        s = s[: len(s) - len(tail)]
    return s or stem


def _i_text(stem: str, opts: list[str]) -> tuple[str, int, str]:
    if opts:
        o = sorted(opts)
        return stem + Q.Q_SEP + Q.OPT_SEP.join(o), len(stem) + sum(len(x) for x in o), "mc"
    return stem, len(stem), "q"


def _i_skip(q: str, opts: list[str], nd: Any) -> str | None:
    words = " ".join([q, *opts]).split()
    if not words:
        return "no_text"
    if len(words) < nd.short_min_words:
        return "too_few_words"
    vocab = set(nd.answer_token_vocab)
    if vocab and all(_DIGITS_I.sub("", w) in vocab for w in words):
        return "answer_token_only"
    return None


def _i_grams(text: str) -> frozenset[str]:
    n = NRC.SHINGLE_N
    if len(text) < n:
        return frozenset((text,)) if text else frozenset()
    return frozenset(text[i : i + n] for i in range(len(text) - n + 1))


def _i_bands(grams: frozenset[str]) -> list[int] | None:
    hs = {
        __import__("zlib").crc32(g.encode("utf-8")) for g in grams
    }  # 5자 미만 글도 글 전체 하나(= 위 grams 한 개)
    sig = MH.oph_signature(hs, NRC.BANDS * NRC.ROWS)
    return None if sig is None else MH.band_keys(sig, NRC.BANDS, NRC.ROWS)


def _i_accept(short_len: int, jac: float, same: bool, nd: Any) -> bool:
    e, f, j = nd.exact_max_chars, nd.jaccard_from_chars, nd.jaccard
    if short_len <= e:
        return same
    t = j if short_len >= f else 1.0 - (1.0 - j) * (short_len - e) / (f - e)
    return jac >= t - 1e-12


def indep_near(
    ext_rows: list[dict[str, Any]],
    cand_rows: list[dict[str, Any]],
    eval_units: list[dict[str, Any]],
    dom_inputs: list[F.Input],
    nd: Any,
    contrast: set[str],
    exam_like: set[str],
) -> dict[str, Any]:
    """근접 중복 간선을 입력 글에서 **다시** 셈 — near.py 의 scan·accepts·Index 를 부르지 않고 따로 구현(MinHash 원시 함수와 상수만 공유).
    반환 = {ee: [(노드 이름, 노드 이름)], ed: [(평가 노드 이름, 학습 쪽 기록 id)], kmmlu: [(대조 기록 id, 기출 기록 id)], meta: {(side, 기록 id): (대조 글, L, 밴드 키)}}."""
    evg = {u["doc_id"]: u["group_id"] for u in eval_units if u["kind"] == "record"}
    items: list[dict[str, Any]] = []
    for r in ext_rows:
        q = _i_question(r)
        if q is None or r["id"] not in evg:
            continue
        s = str(r.get("source"))
        items.append(
            {
                "id": str(r["id"]),
                "side": "ext",
                "grp": s,
                "src": s,
                "node": f"ev|{evg[r['id']]}",
                "q": q,
                "o": _i_options(r),
            }
        )
    for r in cand_rows:
        q = _i_question(r)
        if q is None:
            continue
        items.append(
            {
                "id": str(r["id"]),
                "side": "cand",
                "grp": f"cand:{r['task']}",
                "src": str(r.get("source")),
                "node": f"v0|{r['group_id']}",
                "q": q,
                "o": [],
            }
        )
    stems: dict[str, list[str]] = defaultdict(list)
    for it in items:
        stems[it["grp"]].append(N.norm(it["q"]))
    for d in _iter_dom(dom_inputs):
        q = _i_question(d)
        if q is not None:
            stems[str(d.get("source"))].append(N.norm(q))
    aff = {g: (_i_prefix(v), _i_prefix([x[::-1] for x in v])[::-1]) for g, v in stems.items()}
    del stems

    def prep(q: str, opts: list[str], grp: str) -> tuple[str, int, str]:
        h, t = aff.get(grp, ("", ""))
        return _i_text(_i_cut(N.norm(q), h, t), [N.norm(o) for o in opts])

    nodes: list[dict[str, Any]] = []
    meta: dict[tuple[str, str], tuple[str, int, list[int]]] = {}
    exact: dict[str, list[int]] = defaultdict(list)
    band: dict[int, list[int]] = defaultdict(list)
    for it in items:
        text, L, kind = prep(it["q"], it["o"], it["grp"])
        g = _i_grams(text)
        skipped = _i_skip(it["q"], it["o"], nd) is not None
        meta[(it["side"], it["id"])] = (text, L, [] if skipped else (_i_bands(g) or []))
        if skipped or not text:
            continue
        it |= {"text": text, "L": L, "kind": kind, "g": g, "i": len(nodes)}
        for b in _i_bands(g) or ():
            band[b].append(len(nodes))
        exact[text].append(len(nodes))
        nodes.append(it)
    floor = min(0.5, nd.jaccard)
    ee: set[tuple[str, str]] = set()
    kmmlu: set[tuple[str, str]] = set()
    for a in nodes:
        cand = set(exact[a["text"]])
        for b in _i_bands(a["g"]) or ():
            cand.update(band[b])
        for j in cand:
            if j <= a["i"]:
                continue
            b = nodes[j]
            if b["kind"] != a["kind"]:
                continue
            same = a["text"] == b["text"]
            jac = 1.0 if same else MH.jaccard(a["g"], b["g"])
            if not (same or jac >= floor - 1e-12):
                continue
            if _i_accept(min(a["L"], b["L"]), jac, same, nd):
                ee.add((a["node"], b["node"]))
                if a["side"] == b["side"] == "ext":
                    for x, y in ((a, b), (b, a)):
                        if x["src"] in contrast and y["src"] in exam_like:
                            kmmlu.add((x["id"], y["id"]))
    ed: set[tuple[str, str]] = set()
    for d in _iter_dom(dom_inputs):
        q = _i_question(d)
        if q is None or _i_skip(q, _i_options(d), nd) is not None:
            continue
        text, L, kind = prep(q, _i_options(d), str(d.get("source")))
        if not text:
            continue
        g = _i_grams(text)
        cand = set(exact.get(text, ()))
        for b in _i_bands(g) or ():
            cand.update(band.get(b, ()))
        for j in cand:
            b = nodes[j]
            if b["kind"] != kind:
                continue
            same = text == b["text"]
            jac = 1.0 if same else MH.jaccard(g, b["g"])
            if (same or jac >= floor - 1e-12) and _i_accept(min(L, b["L"]), jac, same, nd):
                ed.add((b["node"], str(d["id"])))
    return {"ee": sorted(ee), "ed": sorted(ed), "kmmlu": sorted(kmmlu), "meta": meta}


def _iter_dom(inputs: list[F.Input]) -> Any:
    for inp in inputs:
        yield from F.iter_shards(inp.dir / "records")


def indep_passage(ext_inputs: list[F.Input], out: Path) -> dict[str, list[str]]:
    """같은 지문 — 평가 기록의 parent 지문 문서 dup_group 을 다시 읽어 묶음(§17.12 ③ 규칙). final.passage_groups 를 부르지 않는다."""
    by: dict[str, list[str]] = defaultdict(list)
    for inp in ext_inputs:
        want: dict[str, str] = {}
        for r in F.iter_shards(inp.dir / "records"):
            dr = r.get("doc_ref")
            if isinstance(dr, dict) and dr.get("resolved") is True and dr.get("doc_id"):
                want[str(r["id"])] = str(dr["doc_id"])
        docs = set(want.values())
        got: dict[str, str] = {}
        for par in inp.manifest.get("parents") or []:
            if par.get("role") != "text":
                continue
            d = F.find_artifact(out, par["content_id"])
            if d is None:
                continue
            for doc in F.iter_shards(d / "documents"):
                if doc["id"] in docs:
                    t = (doc.get("metadata") or {}).get("triage") or {}
                    if t.get("dup_group") and not t.get("exclude_reason"):
                        got[doc["id"]] = t["dup_group"]
        for rid, did in want.items():
            if did in got:
                by[got[did]].append(rid)
    return {k: sorted(v) for k, v in by.items() if len(v) > 1}
