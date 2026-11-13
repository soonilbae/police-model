# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·K·T·U·H·N·C·P)
"""pbench 시작 전 검사(precheck — 시작 전 전수 조사)와 사후 검사(postcheck — 자기 checks + 하류 requires 전수, D2-0048).

precheck 항목 이름 = tool.toml [precheck].items, postcheck 이름 = [[produces]].postcheck. 둘 다 통과해야 manifest 를 쓴다.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import _frame as F
from . import devsuite as D
from . import finalchecks as FC
from . import holdout as H
from . import study as S
from . import typechecks as T
from . import units as U
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import (
    CACHE_IGNORE,
    COMMAND_KEYS,
    MODELS,
    OUTDATED,
    POLICIES_IMPLEMENTED,
    POSITIONS_IMPLEMENTED,
    TIERS_IMPLEMENTED,
    FinalGenParams,
    FinalParams,
    HoldoutDevParams,
    HoldoutParams,
    IdsParams,
    dump,
)

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
#: measure 이름이 처음 생긴 계약 판 — 그 판 이전 산출물의 단독 재검사는 이 이름을 요구하지 않는다(ingest 의 measure since 와 같은 장치)
MEASURE_SINCE = {
    "pbench.prior_groups_merged": 4,
    # 판 6(pbench.md §20.8): final·final_gen 의 칸 — 판 5 이하 산출물의 단독 재검사는 이 이름을 요구하지 않는다([compat])
    "pbench.final.suites": 6,
    "pbench.final.gate_ids_sha256": 6,
    "pbench.final.context_answer_in_prompt": 6,
    "pbench.final.cross_tier_components": 6,
    "pbench.final.origins": 6,
    "pbench.v01_added": 6,
    "pbench.giant_component": 6,
    "pbench.contam": 6,
    "pbench.gen": 6,
    # 판 6 S2(§20.8): 근접 중복 — final 의 단일 수 measure(게이트용)·근접 단계 칸·overlap 의 표
    "pbench.final.giant_max_share": 6,
    "pbench.final.unhandled_train_hit_items": 6,
    "pbench.final.near_dup": 6,
    "pbench.overlap.pairs": 6,
    "pbench.overlap.grid": 6,
    "pbench.overlap.template_affixes": 6,
    "pbench.overlap_skipped_by_reason": 6,
}


#: holdout_dev 에서만 값이 있는 measure — 다른 명령의 옛 산출물(이 이름이 생기기 전 같은 계약 판)은 이 이름이 없어도 통과해야 한다
MEASURE_DEV_ONLY = ("pbench.dev",)


def measure_names_for(contract_version: int | None) -> list[str]:
    cv = CONTRACT_VERSION if contract_version is None else contract_version
    return [n for n in MEASURE_NAMES if MEASURE_SINCE.get(n, 0) <= cv and n not in MEASURE_DEV_ONLY]


def holdout_measure_names(d: Path) -> list[str]:
    """holdout·holdout_dev 산출의 필수 measure 이름 — pbench.dev 는 holdout_dev 의 산출만 요구(resolved_config 의 command 로 가름)."""
    try:
        cmd = M.read_resolved_config(Path(d) / M.RESOLVED_CONFIG_NAME)["body"].get("command")
    except (OSError, M.ManifestError):
        cmd = None
    cv = CONTRACT_VERSION
    try:
        cv = int((M.read_manifest(Path(d)) or {}).get("contract_version") or CONTRACT_VERSION)
    except (OSError, M.ManifestError, ValueError):
        cv = CONTRACT_VERSION
    return [
        n
        for n in MEASURE_NAMES
        if (cmd == "holdout_dev" or n not in MEASURE_DEV_ONLY) and MEASURE_SINCE.get(n, 0) <= cv
    ]


TEXT_TYPE = "text_jsonl"
QA_TYPE = "qa_jsonl"
DEFAULT_REGISTRY_NAME = (
    "id-registry-v0"  # 꾸러미에 outputs.id_registry 가 없을 때(cli.DEFAULT_NAMES 와 같음)
)
#: 입력 참조 파라미터 — 승인 대조는 content_id 로만 비교(ref·path 는 이름표 — 같은 내용을 @approved·@v3 로 달리 가리켜도 같은 입력)
_REF_PARAMS = ("text", "qa", "qa_domain", "registry_prior", "registry_eval")


def approval_problems(p: IdsParams, out: Path, name: str | None) -> list[str]:
    """승인 값 D2-NNNN@<id12> 의 표본이 지금 실행과 같은 입력(content_id)·파라미터(limit·cache_ignore 밖)·도구 판으로 만든 표본 산출물인가
    (hwp2md.md §0 과 같은 대조 — pbench.md §17.11 ⑥-5). 결정 장부에 그 번호가 있는지는 보지 않음(도구는 장부를 읽지 않음)."""
    val = p.full_run_approval or ""
    dec, _, id12 = val.partition("@")
    nm = name or DEFAULT_REGISTRY_NAME
    d = Path(out) / TOOL / nm / id12
    head = f"승인 값 {val}"
    if not (d / M.MANIFEST_NAME).is_file():
        return [f"{head}: 표본 산출물 {TOOL}/{nm}/{id12} 가 출력 루트에 없음"]
    try:
        m = M.read_manifest(d) or {}
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    except (M.ManifestError, OSError) as e:
        return [f"{head}: 표본 산출물을 읽지 못함 — {e}"]
    sp = dict(body.get("params") or {})
    diffs: list[str] = []
    if sp.get("limit") is None:
        diffs.append("표본 실행 산출물이 아님(limit = null)")
    drop = {"limit", *CACHE_IGNORE}

    def ident(d_: dict[str, Any]) -> dict[str, Any]:
        out_: dict[str, Any] = {}
        for k, v in d_.items():
            if k in drop:
                continue
            if k in _REF_PARAMS:
                v = (
                    [x.get("content_id") for x in v]
                    if isinstance(v, list)
                    else (v or {}).get("content_id")
                )
            out_[k] = v
        return out_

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


def validate(command: str, raw: dict[str, Any]) -> tuple[Any | None, list[F.Finding]]:
    """params.outdated · params.schema — (모델 | None, 실패)."""
    f: list[F.Finding] = []
    for k in sorted(set(raw) & set(OUTDATED)):
        f.append(F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}"))
    mine = set(COMMAND_KEYS[command])
    others = {c: set(ks) for c, ks in COMMAND_KEYS.items() if c != command}
    wrong = sorted(k for k in raw if k not in mine and any(k in ks for ks in others.values()))
    if wrong:
        owners = sorted({c for k in wrong for c, ks in others.items() if k in ks})
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"{command} 명령은 {wrong} 를 받지 않습니다(그 키는 {'·'.join(owners)} 명령의 것)",
            )
        )
        return None, f
    try:
        return MODELS[command].model_validate(raw), f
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


def implemented(command: str, p: Any) -> list[F.Finding]:
    f = []
    if command == "ids":
        if p.source_doc_policy is not None and p.source_doc_policy not in POLICIES_IMPLEMENTED:
            f.append(
                F.Finding(
                    "params.implemented",
                    "param_value_not_implemented",
                    f"source_doc_policy = {p.source_doc_policy} 은 이 판에서 구현되지 않았습니다(구현된 값: {', '.join(POLICIES_IMPLEMENTED)})",
                )
            )
    else:
        if p.position not in POSITIONS_IMPLEMENTED:
            f.append(
                F.Finding(
                    "params.implemented",
                    "param_value_not_implemented",
                    f"position = {p.position} 은 이 판에서 구현되지 않았습니다(구현된 값: {', '.join(POSITIONS_IMPLEMENTED)})",
                )
            )
        bad = [t for t in getattr(p, "tiers", []) if t not in TIERS_IMPLEMENTED]
        if bad:
            f.append(
                F.Finding(
                    "params.tiers_implemented",
                    "param_value_not_implemented",
                    f"tiers = {', '.join(bad)} 은 이 판에서 구현되지 않았습니다(구현된 값: {', '.join(TIERS_IMPLEMENTED)} — 봉인 tier 는 판정용 시험 구성이 사람 결정으로 정해진 뒤)",
                )
            )
    return f


def _inputs(command: str, p: Any, out: Path, f: list[F.Finding]) -> dict[str, list[F.Input]]:
    sample = p.limit is not None
    res: dict[str, list[F.Input]] = {
        "text": [],
        "qa": [],
        "qa_domain": [],
        "registry_prior": [],
        "registry_eval": [],
        "candidates": [],
        "registry": [],
        "external": [],
        "context": [],
    }
    refs: list[tuple[str, str, Any, str]] = []
    if command == "ids":
        refs = [("text", f"text[{i}]", r, TEXT_TYPE) for i, r in enumerate(p.text)]
        refs += [("qa", f"qa[{i}]", r, QA_TYPE) for i, r in enumerate(p.qa)]
        refs += [("qa_domain", f"qa_domain[{i}]", r, QA_TYPE) for i, r in enumerate(p.qa_domain)]
        if p.registry_prior is not None:
            refs += [("registry_prior", "registry_prior", p.registry_prior, "id_registry")]
        if p.registry_eval is not None:
            refs += [("registry_eval", "registry_eval", p.registry_eval, "id_registry")]
    elif command == "holdout_dev":
        refs = [("registry", "registry", p.registry, "id_registry")]
        refs += [("external", f"external[{i}]", r, "qa_jsonl") for i, r in enumerate(p.external)]
        refs += [("context", f"context[{i}]", r, TEXT_TYPE) for i, r in enumerate(p.context)]
    else:
        refs = [
            ("candidates", f"candidates[{i}]", r, "bench_candidates")
            for i, r in enumerate(p.candidates)
        ]
        refs += [("registry", "registry", p.registry, "id_registry")]
        refs += [("external", f"external[{i}]", r, "qa_jsonl") for i, r in enumerate(p.external)]
    for key, role, ref, typ in refs:
        try:
            res[key].append(
                F.load_input(
                    out, role, ref.model_dump(), expect_type=typ, consumer_is_sample=sample
                )
            )
        except F.Fail as e:
            f.extend(e.findings)
    return res


def dev_prechecks(p: HoldoutDevParams, ins: dict[str, list[F.Input]]) -> list[F.Finding]:
    """holdout_dev(pbench.md §19.5) — inputs.registry_version · inputs.external_kind · rights.evaluate_allowed · inputs.external_registered ·
    inputs.dev_no_final_sources · params.dev_fields · params.exam_split_feasible · inputs.context_docs(§19.10 — 지문이 필요한 문항의 지문 문서가 context 입력에 있음)."""
    f: list[F.Finding] = []
    reg = ins["registry"][0]
    try:
        hdr = F.read_json(reg.dir / "registry.json")
    except (OSError, ValueError):
        hdr = {}
    if hdr.get("version") != U.REGISTRY_VERSION:
        f.append(
            F.Finding(
                "inputs.registry_version",
                "input_invalid",
                f"registry 판이 {hdr.get('version')!r} 입니다 — 이 판은 {U.REGISTRY_VERSION} 만 받습니다",
            )
        )
    rec_units: dict[str, dict[str, Any]] = {
        u["doc_id"]: u for u in F.iter_shards(reg.dir / "units") if u.get("kind") == "record"
    }
    final = set(p.final_heldout_sources)
    n_eligible, any_sample = 0, False
    need_ctx: list[dict[str, Any]] = []  # 지문이 필요한 적격 문항의 기록
    for c in ins["context"]:
        why = F.rights_action_problem(c, "evaluate")
        if why:
            f.append(F.Finding("rights.evaluate_allowed", "rights_action_denied", why))
    for e in ins["external"]:
        why = F.rights_action_problem(e, "evaluate")
        if why:
            f.append(F.Finding("inputs.external_kind", "rights_action_denied", why))
            f.append(F.Finding("rights.evaluate_allowed", "rights_action_denied", why))
        any_sample = any_sample or M.is_sample_artifact(e.manifest, e.dir)
        recs = list(F.iter_shards(e.dir / "records"))
        lost = [r.get("id") for r in recs if r.get("id") not in rec_units]
        if lost:
            f.append(
                F.Finding(
                    "inputs.external_registered",
                    "input_invalid",
                    f"{e.role}({e.ref}) 의 기록 {len(lost)} 개가 보존 ID 목록 {reg.ref} 에 record 단위로 없습니다(예 {lost[:3]}) — 목록에 고정되지 않은 문항은 개발 묶음이 되지 않습니다. 평가용 목록(id-registry-eval-v0)을 이 입력으로 다시 만들어 받습니다",
                )
            )
        sealed_src = sorted({str(r.get("source")) for r in recs if r.get("source") in final})
        sealed_unit = [
            r.get("id")
            for r in recs
            if (rec_units.get(r.get("id")) or {}).get("reason") == "final_reserve"
        ]
        if sealed_src or sealed_unit:
            f.append(
                F.Finding(
                    "inputs.dev_no_final_sources",
                    "input_invalid",
                    f"{e.role}({e.ref}) 에 최종 보존 후보가 들어 있습니다(원천 {sealed_src}, 보존 ID 목록이 final_reserve 로 적은 기록 {len(sealed_unit)} 개) — 최종 보존 원천은 개발 묶음의 입력이 되지 못합니다(pbench.md §19.4 ①)",
                )
            )
        bad = [m for r in recs for m in D.record_problems(r, p)]
        if bad:
            f.append(
                F.Finding(
                    "params.dev_fields",
                    "input_invalid",
                    f"{e.role}({e.ref}): {len(bad)} 건 — {'; '.join(bad[:3])}",
                )
            )
        n_eligible += sum(1 for r in recs if H.external_item(r)[0] is not None)
        need_ctx += [r for r in recs if D.wants_context(r) and H.external_item(r)[0] is not None]
    if need_ctx:
        docs, clash = (
            D.read_context_docs(ins["context"], {d for r in need_ctx if (d := D.ref_doc_id(r))})
            if ins["context"]
            else (None, [])
        )
        why_not = [m for r in need_ctx if (m := D.context_problem(r, docs)) is not None]
        if why_not:
            f.append(
                F.Finding(
                    "inputs.context_docs",
                    "input_invalid",
                    f"지문이 필요한(context_mode ≠ none) 문항 {len(need_ctx)} 개 가운데 {len(why_not)} 개가 지문을 얻지 못합니다(예 {'; '.join(why_not[:2])}) — 레시피 run 의 consumes.context 에 그 qa 의 parent text 산출물을 더합니다. 조용히 지문 없이 싣지 않습니다(pbench.md §19.10)",
                )
            )
        if clash:
            f.append(
                F.Finding(
                    "inputs.context_docs",
                    "input_invalid",
                    f"같은 문서 id 가 context 입력 둘 이상에 서로 다른 글로 있습니다(예 {clash[:3]}) — 어느 글을 접을지 정할 수 없어 받지 않습니다",
                )
            )
    if p.exam_split is not None and p.limit is None and not any_sample:
        need = p.exam_split.gate + p.exam_split.tune
        if n_eligible < need:
            f.append(
                F.Finding(
                    "params.exam_split_feasible",
                    "input_invalid",
                    f"적격 문항 {n_eligible} 개가 gate {p.exam_split.gate} + tune {p.exam_split.tune} 보다 적어 분할 수에 닿지 못합니다(config holdout.polqa_split 또는 입력을 확인)",
                )
            )
    return f


def precheck(
    command: str, raw: dict[str, Any], out: Path, name: str | None = None
) -> list[F.Finding]:
    """tool.toml [precheck].items 전수. 빈 목록 = 통과. name = 이 실행의 산출물 이름(꾸러미 outputs.id_registry — 전체 실행 승인 표본을 찾는 데 씀)."""
    p, f = validate(command, raw)
    if p is None:
        return f
    if command == "overlap":  # 판 6 S2 — 근접 중복 실측 표(pbench.md §20.1)
        from . import overlap as OV  # noqa: PLC0415 — 순환 import 를 피함

        return OV.precheck_overlap(p, Path(out), f)
    if command in (
        "final",
        "final_gen",
    ):  # 판 6 — 이 두 명령의 검사는 finalchecks 가 전수(pbench.md §20.6)
        return (
            FC.precheck_final(p, Path(out), name, f)
            if command == "final"
            else FC.precheck_gen(p, Path(out), name, f)
        )
    f += implemented(command, p)
    if (
        command == "ids"
    ):  # 계약 판 3(§16.2·§16.4): text·qa 가운데 하나 이상, text 쪽 필수 파라미터는 text 입력이 있을 때만 필수
        if not p.text and not p.qa and not p.qa_domain:
            f.append(
                F.Finding(
                    "params.schema",
                    "param_invalid",
                    "입력이 없습니다 — text(법령·판례 문서)·qa(평가 전용 원천의 문항 기록)·qa_domain(도메인 QA 기록) 가운데 하나 이상이 필요합니다(레시피 run 의 consumes)",
                )
            )
        if p.qa and p.qa_domain:
            f.append(
                F.Finding(
                    "params.schema",
                    "param_invalid",
                    "qa 와 qa_domain 을 한 run 에서 함께 받지 않습니다 — 평가 전용 원천은 평가 목록(run eval)이 정본, 도메인 QA 는 연구용 목록(run study)입니다(pbench.md §17.2)",
                )
            )
        if p.duty_precedent_articles and p.duty_precedent_max is None:
            f.append(
                F.Finding(
                    "params.schema",
                    "param_invalid",
                    "duty_precedent_articles 가 있으면 duty_precedent_max 도 필요합니다(config holdout.duty_precedent_max)",
                )
            )
        if (
            p.qa_reserve
            or p.eval_use_sources
            or p.duty_precedent_articles
            or p.duty_precedent_max is not None
        ) and not p.qa_domain:
            f.append(
                F.Finding(
                    "params.schema",
                    "param_invalid",
                    "qa_reserve·duty_precedent_*·eval_use_sources 는 도메인 문답 입력(qa_domain — 레시피 run study)이 있을 때만 씁니다",
                )
            )
        if p.text:
            miss = [
                k
                for k in ("time_split_after", "item_sampling", "source_doc_policy")
                if getattr(p, k) is None
            ]
            if miss:
                f.append(
                    F.Finding(
                        "params.schema",
                        "param_invalid",
                        f"text 입력이 있으면 {', '.join(miss)} 가 필수입니다(config holdout.* 에서 레시피 params_from_config 로)",
                    )
                )
    ins = _inputs(command, p, Path(out), f)
    if any(x.item == "inputs.manifest" for x in f):
        return f
    allin = [x for v in ins.values() for x in v]
    for inp in allin:
        f += T.findings(
            inp.manifest["type"],
            inp.dir,
            out=Path(out),
            error="input_invalid",
            item="inputs.boundary_recheck",
        )
    if command == "ids":
        seen: dict[str, str] = {}
        key_owner: dict[str, str] = {}  # 단위 열쇠 값 → 처음 본 입력(inputs.unit_keys_disjoint)
        clash: set[str] = set()
        for inp in ins["text"]:
            mine: set[str] = set()
            srcs: Counter[str] = Counter()
            missing: Counter[str] = Counter()
            kinds: set[str] = set()
            for r in F.iter_shards(inp.dir / "documents"):
                srcs[r.get("source")] += 1
                kind = (r.get("metadata") or {}).get("doc_kind")
                kinds.add(str(kind))
                fld = U.UNIT_RULES.get(str(kind))
                val = ((r.get("metadata") or {}).get("src") or {}).get(fld) if fld else None
                if val not in (None, ""):
                    mine.add(str(val))
                if fld is not None and ((r.get("metadata") or {}).get("src") or {}).get(fld) in (
                    None,
                    "",
                ):
                    missing[f"{kind}.{fld}"] += 1
            for v in mine:
                if v in key_owner and key_owner[v] != inp.role:
                    clash.add(f"{v!r}({key_owner[v]}·{inp.role})")
                key_owner.setdefault(v, inp.role)
            if len(srcs) > 1:
                f.append(
                    F.Finding(
                        "inputs.one_source_each",
                        "input_invalid",
                        f"{inp.role}({inp.ref}) 에 원천이 여럿 섞였습니다 {dict(srcs)} — 원천마다 산출물 하나(산출물 단위 권리)",
                    )
                )
            for s in srcs:
                if s in seen:
                    f.append(
                        F.Finding(
                            "inputs.one_source_each",
                            "input_invalid",
                            f"원천 {s!r} 가 {seen[s]} 와 {inp.role} 두 입력에 있습니다",
                        )
                    )
                seen[str(s)] = inp.role
            if missing:
                f.append(
                    F.Finding(
                        "inputs.unit_fields",
                        "input_invalid",
                        f"{inp.role}: 단위 열쇠 필드가 빈 문서 {dict(missing)}",
                    )
                )
            idf = inp.params().get("id_fields")
            if idf:
                have = {(x.get("doc_kind"), x.get("field")) for x in idf if isinstance(x, dict)}
                for kind in sorted(kinds & set(U.UNIT_RULES)):
                    if (kind, U.UNIT_RULES[kind]) not in have:
                        f.append(
                            F.Finding(
                                "params.unit_rules_match_sources",
                                "input_invalid",
                                f"{inp.role}: 단위 규칙 표의 {kind} → {U.UNIT_RULES[kind]!r} 가 생산자 id_fields 에 없습니다",
                            )
                        )
        qa_sources: set[str] = set()
        for inp in ins[
            "qa"
        ]:  # 계약 판 3(§16.2·§16.4): 평가 전용 원천만, 입력마다 원천 하나·입력끼리·text 와 겹치지 않음
            srcs = Counter(r.get("source") for r in F.iter_shards(inp.dir / "records"))
            if len(srcs) > 1:
                f.append(
                    F.Finding(
                        "inputs.one_source_each",
                        "input_invalid",
                        f"{inp.role}({inp.ref}) 에 원천이 여럿 섞였습니다 {dict(srcs)} — 원천마다 산출물 하나(산출물 단위 권리)",
                    )
                )
            for s_ in srcs:
                if s_ in seen:
                    f.append(
                        F.Finding(
                            "inputs.one_source_each",
                            "input_invalid",
                            f"원천 {s_!r} 가 {seen[s_]} 와 {inp.role} 두 입력에 있습니다",
                        )
                    )
                seen[str(s_)] = inp.role
                qa_sources.add(str(s_))
            rt = F.rights_of(inp.manifest)
            if rt["train"] != "deny" or rt["evaluate"] == "deny":
                f.append(
                    F.Finding(
                        "inputs.qa_eval_only",
                        "input_invalid",
                        f"{inp.role}({inp.ref}) 의 권리가 평가 전용이 아닙니다(train = {rt['train']}, evaluate = {rt['evaluate']}) — 학습 허용 QA 원천의 보존 규칙은 다음 판입니다(pbench.md §16.2)",
                    )
                )
        dom_sources: set[str] = set()
        conds = {
            s_: (v.count_where or {}, v.count_except or {})
            for s_, v in (p.qa_reserve or {}).items()
            if v.count_where or v.count_except
        }
        seen_vals: dict[tuple[str, str], set[str]] = {}  # (원천, 셈 조건 키) → 입력 기록에 있는 값
        for inp in ins[
            "qa_domain"
        ]:  # 계약 판 4(§17.2): 학습에도 쓰는 원천만 — 평가 전용이면 평가 목록이 정본
            srcs: Counter[Any] = Counter()
            for r in F.iter_shards(inp.dir / "records"):
                srcs[r.get("source")] += 1
                if r.get("source") in conds:
                    for key in {*conds[r["source"]][0], *conds[r["source"]][1]}:
                        v = S.count_value(r, key)
                        if v is not None:
                            seen_vals.setdefault((r["source"], key), set()).add(v)
            if len(srcs) > 1:
                f.append(
                    F.Finding(
                        "inputs.one_source_each",
                        "input_invalid",
                        f"{inp.role}({inp.ref}) 에 원천이 여럿 섞였습니다 {dict(srcs)} — 원천마다 산출물 하나(산출물 단위 권리)",
                    )
                )
            for s_ in srcs:
                if s_ in seen:
                    f.append(
                        F.Finding(
                            "inputs.one_source_each",
                            "input_invalid",
                            f"원천 {s_!r} 가 {seen[s_]} 와 {inp.role} 두 입력에 있습니다",
                        )
                    )
                seen[str(s_)] = inp.role
                dom_sources.add(str(s_))
            rt = F.rights_of(inp.manifest)
            if rt["train"] == "deny" and rt["evaluate"] != "deny":
                f.append(
                    F.Finding(
                        "inputs.qa_domain_not_eval_only",
                        "input_invalid",
                        f"{inp.role}({inp.ref}) 는 평가 전용 원천입니다(train = deny) — 평가 전용 원천은 평가 목록이 정본입니다(pbench.md §17.2, run eval 의 qa 입력)",
                    )
                )
        for (
            s_,
            rule,
        ) in conds.items():  # 셈 조건의 값 오타 막기(§17.11 ① — 어느 기록에도 맞지 않는 값)
            if s_ not in dom_sources:
                continue  # 원천이 입력에 없음은 아래 inputs.qa_domain_sources_wired
            for kind, mapping in zip(("count_where", "count_except"), rule, strict=True):
                for key, vals in mapping.items():
                    for v in vals:
                        if v not in seen_vals.get((s_, key), set()):
                            f.append(
                                F.Finding(
                                    "inputs.count_values_match",
                                    "input_invalid",
                                    f"qa_reserve.{s_}.{kind}.{key} 의 값 {v!r} 이 {s_} 입력의 어느 기록에도 맞지 않습니다(원천 문자열 그대로여야 함 — 오타이거나 입력이 바뀜). config holdout.qa_reserve 를 고칩니다",
                                )
                            )
        wired = (
            sorted((set(p.eval_use_sources) | set(p.qa_reserve or {})) - dom_sources)
            if p.qa_domain
            else []
        )
        if wired:
            f.append(
                F.Finding(
                    "inputs.qa_domain_sources_wired",
                    "input_missing",
                    f"eval_use_sources·qa_reserve 의 원천 {wired} 의 qa 산출물이 qa_domain 입력에 없습니다 — 레시피 run 의 consumes.qa_domain 에 더하거나 config holdout.* 를 고칩니다",
                )
            )
        lost = [x for x in p.final_heldout_sources if x not in qa_sources]
        if lost:
            f.append(
                F.Finding(
                    "inputs.final_sources_wired",
                    "input_missing",
                    f"최종 보존 후보 원천의 qa 산출물이 입력에 없습니다: {lost} — 레시피 run 의 consumes.qa 에 그 원천의 qa 산출물을 더하거나 config holdout.final_heldout_sources 를 고칩니다",
                )
            )
        if clash:
            f.append(
                F.Finding(
                    "inputs.unit_keys_disjoint",
                    "input_invalid",
                    f"원천 사이 단위 열쇠 값이 겹칩니다 {sorted(clash)[:5]} — 묶음 이름(group:<열쇠>)이 섞이므로 받지 않습니다(§3.3)",
                )
            )
    elif command == "holdout":
        reg = ins["registry"][0]
        try:
            hdr = F.read_json(reg.dir / "registry.json")
        except (OSError, ValueError):
            hdr = {}
        if hdr.get("version") != U.REGISTRY_VERSION:
            f.append(
                F.Finding(
                    "inputs.registry_version",
                    "input_invalid",
                    f"registry 판이 {hdr.get('version')!r} 입니다 — 이 판은 {U.REGISTRY_VERSION} 만 받습니다",
                )
            )
        for c in ins["candidates"]:
            pc = {
                x["content_id"]
                for x in c.manifest.get("parents") or []
                if x.get("role") == "registry"
            }
            if reg.content_id not in pc:
                f.append(
                    F.Finding(
                        "inputs.registry_version",
                        "input_invalid",
                        f"평가 후보 {c.role}({c.ref})가 다른 보존 ID 판으로 만들어졌습니다(후보의 registry {sorted(pc)} ≠ {reg.content_id})",
                    )
                )
        ids: Counter[str] = Counter()
        for c in ins["candidates"]:
            ids.update(r.get("id") for r in F.iter_shards(c.dir / "items"))
        dup = sorted(k for k, n in ids.items() if n > 1)
        if dup:
            f.append(
                F.Finding(
                    "inputs.boundary_recheck",
                    "input_invalid",
                    f"같은 문항 id 가 두 입력에 있습니다: {dup[:5]}",
                )
            )
        for e in ins["external"]:
            why = F.rights_action_problem(e, "evaluate")
            if why:
                f.append(F.Finding("inputs.external_kind", "rights_action_denied", why))
        for c in ins["candidates"] + ins["external"]:
            why = F.rights_action_problem(c, "evaluate")
            if why:
                f.append(F.Finding("rights.evaluate_allowed", "rights_action_denied", why))
    else:
        f += dev_prechecks(p, ins)
    for why in F.revoked_problems(Path(out), [x.content_id for x in allin]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    if (
        command == "ids" and p.qa_domain and p.limit is None
    ):  # 전체 실행 승인(§17.11 ⑥-5) — text·qa 만인 실행(v0·eval)에는 걸지 않음
        if p.full_run_approval is None:
            f.append(
                F.Finding(
                    "params.full_run_approved",
                    "full_run_not_approved",
                    "표본 실행이 아닌데 전체 실행 승인 값(full_run_approval = D2-NNNN@<표본 산출물 id 12자>)이 비었음",
                )
            )
        else:
            f += [
                F.Finding("params.full_run_approved", "full_run_not_approved", m)
                for m in approval_problems(p, Path(out), name)
            ]
    return f


# ───────────────────────────── postcheck ─────────────────────────────


def _named(probs: dict[str, list[str]]) -> list[F.Finding]:
    return [F.Finding(k, "postcheck_failed", "; ".join(v)) for k, v in probs.items()]


def post_ids(
    d: Path, out: Path, inputs: list[F.Input], p: IdsParams, *, contract_version: int | None = None
) -> list[F.Finding]:
    f = _named(T.check("id_registry", d, out=out))
    got = list(F.iter_shards(Path(d) / "units"))
    text_ins = [x for x in inputs if x.role.startswith("text[")]
    qa_ins = [x for x in inputs if x.role.startswith("qa[")]
    dom_ins = [x for x in inputs if x.role.startswith("qa_domain[")]
    per_input, sources, qa = U.read_inputs(text_ins, qa_ins)
    dom: list[list[S.DRec]] = []
    if dom_ins:
        wanted = (
            {x.dup_group for docs in per_input for x in docs if x.dup_group and not x.excluded}
            if "context_hash" in p.regroup_keys
            else None
        )
        dom = S.read_inputs(dom_ins, Path(out), wanted, S.count_keys_of(p))
        again = S.build(per_input, sources, p, dom)
    else:
        again = U.build(per_input, sources, p, qa)
    if [u["unit_id"] for u in got] != [u["unit_id"] for u in again.units]:
        f.append(
            F.Finding(
                "pbench.selection_recheck",
                "postcheck_failed",
                "입력으로 다시 고른 단위 집합이 산출과 다릅니다",
            )
        )
    if {u["unit_id"]: u["group_id"] for u in got} != {
        u["unit_id"]: u["group_id"] for u in again.units
    }:
        f.append(
            F.Finding(
                "pbench.groups_recheck",
                "postcheck_failed",
                "입력으로 다시 이은 묶음이 산출과 다릅니다",
            )
        )
    if dom_ins:
        taken = S.sample_take(dom, p.limit) if p.limit is not None else None
        mine = [[r for r in recs if taken is None or r.id in taken] for recs in dom]
        bad_links = S.link_split_problems(
            mine, {u["unit_id"] for u in got if u["kind"] == "record"}, p.regroup_keys
        )
        if bad_links:
            f.append(
                F.Finding(
                    "pbench.record_links_one_side",
                    "postcheck_failed",
                    "; ".join(bad_links)
                    + " — 이음 열쇠가 같은 기록은 모두 보존되거나 모두 보존되지 않아야 합니다",
                )
            )
    if dom_ins and {u["unit_id"]: (u["reason"], u["train_policy"]) for u in got} != {
        u["unit_id"]: (u["reason"], u["train_policy"]) for u in again.units
    }:
        f.append(
            F.Finding(
                "pbench.selection_recheck",
                "postcheck_failed",
                "입력으로 다시 고른 단위의 사유·정책이 산출과 다릅니다",
            )
        )
    # pbench.records_cover_inputs(계약 판 3 §16.4) — 입력 기록 id 마다 kind = record 단위가 정확히 하나(고른 표본이면 고른 기록만)
    rec_units = Counter(u["doc_id"] for u in got if u["kind"] == "record")
    want = Counter(
        u["doc_id"] for u in again.units if u["kind"] == "record"
    )  # 다시 지은 단위 = 입력에서 읽은 기록 몫(표본이면 고른 기록)
    in_ids = Counter(r.id for recs in qa for r in recs) + Counter(
        r.id for recs in dom for r in recs
    )
    # 평가 전용 입력(qa)은 기록 전부가 단위, 도메인 입력(qa_domain)은 보존 규칙이 고른 기록만 단위(계약 판 4 — 안 고른 기록은 학습 쪽)
    if (
        rec_units != want
        or any(v != 1 for v in rec_units.values())
        or not set(rec_units) <= set(in_ids)
        or (p.limit is None and not dom_ins and set(rec_units) != set(in_ids))
    ):
        f.append(
            F.Finding(
                "pbench.records_cover_inputs",
                "postcheck_failed",
                f"입력 기록 {len(in_ids)} 개 대 kind = record 단위 {sum(rec_units.values())} 개 — 기록마다 단위가 정확히 하나여야 합니다(도메인 입력은 보존 규칙이 고른 기록만)",
            )
        )
    # pbench.contains_prior(계약 판 4 §17.4) — 옛 배선 판의 단위를 같은 id·사유·정책으로 품음(전체 실행에서만)
    prior = next((x for x in inputs if x.role == "registry_prior"), None)
    if prior is not None and p.limit is None:
        bad, _merged = S.prior_check(list(F.iter_shards(prior.dir / "units")), got)
        if bad:
            f.append(
                F.Finding(
                    "pbench.contains_prior",
                    "postcheck_failed",
                    f"옛 판의 단위 {len(bad)} 개가 새 판에서 빠졌거나 사유·정책이 달라졌습니다 — {bad[:3]}",
                )
            )
    # pbench.sources_disjoint_from(계약 판 4 §17.2) — 평가 목록과 원천이 겹치지 않음(한 원천은 한 목록에만)
    ev = next((x for x in inputs if x.role == "registry_eval"), None)
    if ev is not None:
        mine = set(F.read_json(Path(d) / "registry.json").get("sources") or [])
        other = set(F.read_json(ev.dir / "registry.json").get("sources") or [])
        if mine & other:
            f.append(
                F.Finding(
                    "pbench.sources_disjoint_from",
                    "postcheck_failed",
                    f"평가 목록과 겹치는 원천 {sorted(mine & other)} — 한 원천은 한 목록에만 들어갑니다",
                )
            )
    meas = F.read_json(Path(d) / M.MEASURES_NAME)
    for x in F.ledger_closure_problems(meas.get("pbench.ledger")):
        f.append(F.Finding("pbench.ledger_closure", "postcheck_failed", x))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("pbench.no_absolute_paths", "postcheck_failed", x))
    return f + F.common_postcheck(d, measure_names_for(contract_version))


def post_suite(
    d: Path,
    out: Path,
    tier: str,
    built: H.Built,
    p: HoldoutParams,
    pool_ids: dict[str, str],
    seed_tiers: list[str],
) -> list[F.Finding]:
    f = _named(T.check("eval_suite", d, out=out))
    rows = list(F.iter_shards(Path(d) / "items"))
    for r in rows:
        want = (
            "main"
            if r["task"].startswith(H.EXTERNAL_TASK_PREFIX)
            else H.tier_of(r["group_id"], p.seed, p.easy_share, seed_tiers)
        )
        if want != tier:
            f.append(
                F.Finding(
                    "pbench.tier_split_recheck",
                    "postcheck_failed",
                    f"{r['id']}: 묶음 {r['group_id']} 의 tier 는 {want}",
                )
            )
            break
    by: dict[str, Counter[int]] = {}
    ks: dict[str, int] = {}
    for r in rows:
        if r["task"].startswith(H.EXTERNAL_TASK_PREFIX):
            continue
        by.setdefault(r["task"], Counter())[r["answer"]["choice_index"]] += 1
        ks[r["task"]] = max(ks.get(r["task"], 0), len(r["prompt"]["options"]))
    for task, c in by.items():
        vals = [c.get(i, 0) for i in range(ks[task])]
        if max(vals) - min(vals) > 1:
            f.append(
                F.Finding(
                    "pbench.position_balance",
                    "postcheck_failed",
                    f"{tier}/{task}: 정답 자리별 수 {vals} — 차 > 1",
                )
            )
    for r in rows:
        if pool_ids.get(r["id"]) != r["answer"]["text"]:
            f.append(
                F.Finding(
                    "pbench.items_from_candidates",
                    "postcheck_failed",
                    f"{r['id']}: 후보·외부 문항에 없거나 정답이 다름",
                )
            )
            break
    meas = F.read_json(Path(d) / M.MEASURES_NAME)
    for x in F.ledger_closure_problems(meas.get("pbench.ledger")):
        f.append(F.Finding("pbench.ledger_closure", "postcheck_failed", x))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("pbench.no_absolute_paths", "postcheck_failed", x))
    return f + F.common_postcheck(d, holdout_measure_names(d))


def n_titled(suites: dict[str, list[dict[str, Any]]]) -> int:
    """제목(비지 않은 문자열 `title`)이 있는 문항 수 — 판 2 파생 층은 이 문항마다 `title_answer` 열쇠를 더함."""
    return sum(
        1
        for rows in suites.values()
        for it in rows
        if isinstance(it.get("title"), str) and it["title"].strip()
    )


def post_blocklist(
    d: Path, out: Path, n_items: int, n_units: int, n_title: int = 0
) -> list[F.Finding]:
    f = _named(T.check("blocklist", d, out=out))
    ids = list(F.iter_shards(Path(d) / "ids"))
    der = list(F.iter_shards(Path(d) / "derived"))
    meas = F.read_json(Path(d) / M.MEASURES_NAME)
    coll = (meas.get("pbench.blocklist") or {}).get("key_collisions", 0)
    if len(der) != 2 * n_items + n_title - coll or len(ids) != n_units:
        f.append(
            F.Finding(
                "pbench.blocklist_covers",
                "postcheck_failed",
                f"파생 층 {len(der)} ≠ 문항 {n_items} × 2 + 제목 있는 문항 {n_title} − 겹침 {coll}, 또는 id 층 {len(ids)} ≠ 단위 {n_units}",
            )
        )
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("pbench.no_absolute_paths", "postcheck_failed", x))
    return f + F.common_postcheck(d, holdout_measure_names(d))


def _dev_items(p: HoldoutDevParams, out: Path) -> list[dict[str, Any]]:
    """입력에서 개발 문항을 처음부터 다시 읽는다(표본 규칙까지 — 쓰기 전 postcheck 와 단독 재검사가 같은 값을 봄)."""
    exts = [
        F.load_input(
            out, f"external[{i}]", r.model_dump(), expect_type=QA_TYPE, consumer_is_sample=True
        )
        for i, r in enumerate(p.external)
    ]
    erow = [(e.role, list(F.iter_shards(e.dir / "records"))) for e in exts]
    docs = None
    if p.context:
        ctxs = [
            F.load_input(
                out, f"context[{i}]", r.model_dump(), expect_type=TEXT_TYPE, consumer_is_sample=True
            )
            for i, r in enumerate(p.context)
        ]
        docs, _clash = D.read_context_docs(
            ctxs,
            {d for _, rows in erow for r in rows if D.wants_context(r) and (d := D.ref_doc_id(r))},
        )
    items, _drops, _n = D.load_items(erow, p, docs)
    if p.limit is not None:
        items, _s = D.take_sample(
            items, p.limit, any(M.is_sample_artifact(e.manifest, e.dir) for e in exts)
        )
    return items


def indep_context(p: HoldoutDevParams, out: Path, only: set[str] | None = None) -> dict[str, Any]:
    """지문 접기를 계약 문안(§19.10)에서 **따로** 다시 셈 — devsuite 의 fold_context·context_problem 을 부르지 않는다.
    only = 셈할 문항 id(표본 실행이면 표본에 든 문항 — 없으면 적격 문항 전부).
    반환 = {"question": {문항 id: 접은 뒤 있어야 할 question}, "n_ctx": 지문이 필요한 적격 문항 수, "missing": 지문을 못 얻은 문항 id}."""
    import unicodedata  # noqa: PLC0415

    exts = [
        F.load_input(
            out, f"external[{i}]", r.model_dump(), expect_type=QA_TYPE, consumer_is_sample=True
        )
        for i, r in enumerate(p.external)
    ]
    recs = [
        r
        for e in exts
        for r in F.iter_shards(e.dir / "records")
        if H.external_item(r)[0] is not None and (only is None or r["id"] in only)
    ]
    ctx = [
        (
            r,
            (
                (r.get("doc_ref") or {}).get("doc_id")
                if (r.get("doc_ref") or {}).get("resolved") is True
                else None
            ),
        )
        for r in recs
        if (r.get("prompt") or {}).get("context_mode") not in (None, "none")
    ]
    need = {d for _, d in ctx if d}
    text: dict[str, str] = {}
    for i, c in enumerate(p.context):
        inp = F.load_input(
            out, f"context[{i}]", c.model_dump(), expect_type=TEXT_TYPE, consumer_is_sample=True
        )
        for d in F.iter_shards(inp.dir / "documents"):
            if d.get("id") in need:
                text.setdefault(d["id"], d.get("text") or "")
    want = {r["id"]: (r["prompt"].get("question") or "") for r in recs}
    missing = []
    for r, did in ctx:
        doc = text.get(did) if did else None
        if doc is None or not doc.strip():
            missing.append(r["id"])
            continue
        body = unicodedata.normalize("NFC", doc).strip()
        q = r["prompt"].get("question") or ""
        want[r["id"]] = body + "\n\n" + q if q else body
    return {"question": want, "n_ctx": len(ctx), "missing": missing}


def indep_split(items: list[dict[str, Any]], p: HoldoutDevParams) -> dict[str, set[str]]:
    """배정을 계약 문안(§19.3·§19.4)에서 **따로** 다시 셈 — devsuite 의 묶음(UF)·몫 나눔·고르기 함수를 부르지 않는다(같은 결함이 두 번 나지 않게).
    반환 = {"gate"|"main"|"pool": 문항 id 집합}."""
    from fractions import Fraction  # noqa: PLC0415

    keyed: dict[tuple[str, str, str], list[str]] = {}
    for it in items:
        keyed.setdefault(("g", str(it["source"]), it["group_id"]), []).append(it["id"])
        if it["_qkey"] is not None:
            keyed.setdefault(("q", str(it["source"]), it["_qkey"]), []).append(it["id"])
    adj: dict[str, set[str]] = {it["id"]: set() for it in items}
    for ids in keyed.values():
        for a in ids:
            adj[a].update(ids)
    comps: dict[str, set[str]] = {}
    done: set[str] = set()
    for start in sorted(adj):
        if start in done:
            continue
        seen, stack = {start}, [start]
        while stack:
            x = stack.pop()
            for y in adj[x] - seen:
                seen.add(y)
                stack.append(y)
        done |= seen
        comps["group:" + min(seen)] = seen
    task = {it["id"]: it["task"] for it in items}
    out: dict[str, set[str]] = {"gate": set(), "main": set(), "pool": set()}
    if p.exam_split is not None:
        year = {it["id"]: it["_year"] for it in items}
        cyear = {c: min(year[i] for i in ids) for c, ids in comps.items()}
        n_year: Counter[int] = Counter()
        for c, ids in comps.items():
            n_year[cyear[c]] += len(ids)
        total = sum(n_year.values())
        want = min(p.exam_split.gate, total)
        exact = {y: Fraction(want * n, total) for y, n in n_year.items()}
        quota = {y: e.numerator // e.denominator for y, e in exact.items()}
        order = sorted(exact, key=lambda y: (-(exact[y] - quota[y]), y))
        for y in order[: want - sum(quota.values())]:
            quota[y] += 1

        def ranked(cs: list[str]) -> list[str]:
            return sorted(
                cs,
                key=lambda c: (hashlib.sha256(f"exam-split:{p.seed}:{c}".encode()).hexdigest(), c),
            )

        gate_c: set[str] = set()
        for y in sorted(n_year):
            got = 0
            for c in ranked([c for c in comps if cyear[c] == y]):
                if got >= quota[y]:
                    break
                gate_c.add(c)
                got += len(comps[c])
        got = 0
        tune_c: set[str] = set()
        for c in ranked([c for c in comps if c not in gate_c]):
            if got >= p.exam_split.tune:
                break
            tune_c.add(c)
            got += len(comps[c])
        for c, ids in comps.items():
            out["gate" if c in gate_c else "main" if c in tune_c else "pool"] |= ids
        return out
    pool_c: set[str] = set()
    n = p.external_dev.pool_per_task
    if n is not None:
        tasks: dict[str, set[str]] = {}
        for c, ids in comps.items():
            for i in ids:
                tasks.setdefault(task[i], set()).add(c)
        for t, cs in tasks.items():
            rk = sorted(
                cs, key=lambda c: (hashlib.sha256(f"pool:{p.seed}:{t}:{c}".encode()).hexdigest(), c)
            )
            pool_c |= set(rk[: min(n, len(cs) // 2)])
    for c, ids in comps.items():
        out["pool" if c in pool_c else "main"] |= ids
    return out


def post_dev_suite(
    d: Path, out: Path, role: str, built: H.Built, p: HoldoutDevParams, pool_ids: dict[str, str]
) -> list[F.Finding]:
    """holdout_dev 의 시험·풀 묶음(suite_main·suite_pool) — types eval_suite checks + 아래 이 도구의 검사."""
    f = _named(T.check("eval_suite", d, out=out))
    rows = list(F.iter_shards(Path(d) / "items"))
    mine = {r["id"] for r in rows}
    key = "main" if role == "suite_main" else "pool"
    tier = (
        F.read_json(Path(d) / "access.json") if (Path(d) / "access.json").is_file() else {}
    ).get("tier")
    if tier != "main" or any(
        not str(r.get("task")).startswith(H.EXTERNAL_TASK_PREFIX) for r in rows
    ):
        f.append(
            F.Finding(
                "pbench.tier_split_recheck",
                "postcheck_failed",
                f"개발 묶음은 외부 문항만이고 tier 는 main 이어야 합니다(access tier {tier!r})",
            )
        )
    for r in rows:
        if pool_ids.get(r["id"]) != (r.get("answer") or {}).get("text"):
            f.append(
                F.Finding(
                    "pbench.items_from_candidates",
                    "postcheck_failed",
                    f"{r['id']}: 외부 문항에 없거나 정답이 다름",
                )
            )
            break
    other = built.suites["pool" if key == "main" else "main"]
    o_ids, o_groups = {x["id"] for x in other}, {x["group_id"] for x in other}
    clash = [r["id"] for r in rows if r["id"] in o_ids or r.get("group_id") in o_groups]
    if clash:
        f.append(
            F.Finding(
                "pbench.pool_disjoint",
                "postcheck_failed",
                f"시험 묶음과 풀 묶음이 문항 id 또는 group_id 로 겹칩니다 {len(clash)} 개(예 {clash[:3]})",
            )
        )
    meas = F.read_json(Path(d) / M.MEASURES_NAME)
    dev = meas.get("pbench.dev")
    if not isinstance(dev, dict):
        f.append(
            F.Finding(
                "artifact.measures_present", "postcheck_failed", "pbench.dev 가 객체가 아닙니다"
            )
        )
        dev = {}
    dev_items = _dev_items(p, out)
    want = indep_split(dev_items, p)
    everything = want["gate"] | want["main"] | want["pool"]
    # 접은 지문 안에 정답 글이 든 문항은 배정 뒤에 싣지 않고 센다(devsuite.build) — 같은 규칙으로 따로 셈
    leaked = {
        it["id"]
        for it in dev_items
        if it.get("_ctx")
        and "".join(str(it["answer"]["text"]).split())
        and "".join(str(it["answer"]["text"]).split())
        in "".join(str(it["prompt"]["question"]).split())
    }
    want["main"] -= leaked
    want["pool"] -= leaked
    ictx = indep_context(p, out, {it["id"] for it in dev_items})
    bad_q = [r["id"] for r in rows if r["prompt"]["question"] != ictx["question"].get(r["id"])]
    if bad_q:
        f.append(
            F.Finding(
                "pbench.context_attached_recheck",
                "postcheck_failed",
                f"문항 {len(bad_q)} 개의 question 이 입력에서 다시 만든 것(지문 {{지문}}\\n\\n{{질문}})과 다릅니다(예 {bad_q[:3]})",
            )
        )
    # 지문 칸이 생기기 전 판의 산출(칸 없음 + 지문 문항 없음)은 칸 대조만 건너뜀 — 지문 문항이 있는데 칸이 없으면 실패
    legacy = "context_attached" not in dev and ictx["n_ctx"] == 0
    if not legacy and (ictx["missing"] or dev.get("context_missing") != 0):
        f.append(
            F.Finding(
                "pbench.context_attached_recheck",
                "postcheck_failed",
                f"지문을 못 얻은 문항이 있거나 measure context_missing({dev.get('context_missing')!r}) 이 0 이 아닙니다(입력 기준 {len(ictx['missing'])} 개)",
            )
        )
    if not legacy and (
        dev.get("context_attached") != ictx["n_ctx"] - len(ictx["missing"])
        or dev.get("context_items") != ictx["n_ctx"]
    ):
        f.append(
            F.Finding(
                "pbench.context_attached_recheck",
                "postcheck_failed",
                f"measure context_items({dev.get('context_items')!r})·context_attached({dev.get('context_attached')!r}) 이 입력에서 다시 센 값({ictx['n_ctx']}·{ictx['n_ctx'] - len(ictx['missing'])})과 다릅니다",
            )
        )
    if mine != want[key]:
        f.append(
            F.Finding(
                "pbench.exam_split_recheck",
                "postcheck_failed",
                f"입력에서 다시 셈한 {key} 문항 {len(want[key])} 개와 산출 {len(mine)} 개가 다릅니다(산출만 {sorted(mine - want[key])[:3]}, 셈만 {sorted(want[key] - mine)[:3]})",
            )
        )
    if p.exam_split is not None:
        ex = dev.get("exam_split") or {}
        gids = ex.get("gate_ids")
        if not isinstance(gids, list) or set(gids) != want["gate"] or len(gids) != len(set(gids)):
            f.append(
                F.Finding(
                    "pbench.exam_split_recheck",
                    "postcheck_failed",
                    f"measure 의 gate 문항 id 목록이 다시 셈한 gate({len(want['gate'])} 개)와 다릅니다",
                )
            )
        elif ex.get("gate_ids_sha256") != D.ids_sha256(gids) or (
            (F.read_json(Path(d) / "suite.json").get("dev") or {}).get("gate_ids_sha256")
            != D.ids_sha256(gids)
        ):
            f.append(
                F.Finding(
                    "pbench.exam_split_recheck",
                    "postcheck_failed",
                    "gate id 목록의 sha256 이 목록과 맞지 않습니다",
                )
            )
        if want["gate"] & mine:
            f.append(
                F.Finding(
                    "pbench.exam_split_recheck",
                    "postcheck_failed",
                    f"봉인 후보(gate) 문항 {len(want['gate'] & mine)} 개가 이 산출에 실렸습니다",
                )
            )
        if isinstance(gids, list) and len(gids) < min(p.exam_split.gate, len(everything)):
            f.append(
                F.Finding(
                    "pbench.exam_split_recheck",
                    "postcheck_failed",
                    f"gate 합계 {len(gids)} 가 요구 몫보다 작습니다",
                )
            )
    elif dev.get("exam_split") is not None:
        f.append(
            F.Finding(
                "pbench.exam_split_recheck",
                "postcheck_failed",
                "exam_split 파라미터가 없는데 measure 에 분할이 있습니다",
            )
        )
    for x in F.ledger_closure_problems(meas.get("pbench.ledger")):
        f.append(F.Finding("pbench.ledger_closure", "postcheck_failed", x))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("pbench.no_absolute_paths", "postcheck_failed", x))
    return f + F.common_postcheck(d, holdout_measure_names(d))


def postcheck(artifact_dir: Path, *, out: Path | None = None) -> list[F.Finding]:
    """개발 명령 `postcheck <산출물 디렉터리>` — 기존 산출물 단독 재검사(타입 경계 + 다시 짓기 재검사 + 공통 셋)."""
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
    if m["type"] == "id_registry" and body.get("command") not in ("final", "final_gen"):
        p = IdsParams.model_validate(body["params"])

        def li(role: str, r: Any, typ: str) -> F.Input:
            return F.load_input(out, role, r.model_dump(), expect_type=typ, consumer_is_sample=True)

        ins = (
            [li(f"text[{i}]", r, TEXT_TYPE) for i, r in enumerate(p.text)]
            + [li(f"qa[{i}]", r, QA_TYPE) for i, r in enumerate(p.qa)]
            + [li(f"qa_domain[{i}]", r, QA_TYPE) for i, r in enumerate(p.qa_domain)]
            + ([li("registry_prior", p.registry_prior, "id_registry")] if p.registry_prior else [])
            + ([li("registry_eval", p.registry_eval, "id_registry")] if p.registry_eval else [])
        )
        return post_ids(d, out, ins, p, contract_version=m.get("contract_version"))
    if body.get("command") == "overlap":
        from . import overlap as OV  # noqa: PLC0415
        from .cli import overlap_build  # noqa: PLC0415 — 순환 import 를 피함
        from .params import OverlapParams  # noqa: PLC0415

        op = OverlapParams.model_validate(body["params"])
        obuilt, octx, _oins = overlap_build(op, out)
        return OV.post_overlap(d, out, obuilt, octx)
    if body.get("command") in ("final", "final_gen"):
        from . import finalpost as FP  # noqa: PLC0415
        from .cli import final_build, gen_build  # noqa: PLC0415 — 순환 import 를 피함

        role = body.get("role")
        if body["command"] == "final":
            fp = FinalParams.model_validate(body["params"])
            fbuilt, fctx, _fins = final_build(fp, out)
            return FP.post_final(d, out, str(role), fbuilt, fp, fctx)
        gp = FinalGenParams.model_validate(body["params"])
        gbuilt, gctx, _gins = gen_build(gp, out)
        return FP.post_gen(d, out, str(role), gbuilt, gp, gctx)
    if body.get("command") == "holdout_dev":
        from .cli import dev_build  # noqa: PLC0415 — 순환 import 를 피함

        dp = HoldoutDevParams.model_validate(body["params"])
        dbuilt, dpool, _dins = dev_build(dp, out)
        if m["type"] == "eval_suite":
            role = (
                "suite_pool"
                if F.read_json(d / "suite.json").get("dev", {}).get("role") == "pool"
                else "suite_main"
            )
            return post_dev_suite(d, out, role, dbuilt, dp, dpool)
        return post_blocklist(
            d,
            out,
            sum(len(v) for v in dbuilt.suites.values()),
            len(dbuilt.ids),
            n_titled(dbuilt.suites),
        )
    p = HoldoutParams.model_validate(body["params"])
    from .cli import holdout_build  # noqa: PLC0415 — 순환 import 를 피함

    built, pool, _ins = holdout_build(p, out)
    if m["type"] == "eval_suite":
        tier = F.read_json(d / "access.json").get("tier")
        return post_suite(
            d, out, tier, built, p, pool, [t for t in ("easy", "main") if t in p.tiers]
        )
    return post_blocklist(
        d, out, sum(len(v) for v in built.suites.values()), len(built.ids), n_titled(built.suites)
    )
