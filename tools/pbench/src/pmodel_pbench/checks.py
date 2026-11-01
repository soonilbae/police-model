# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·K·T·U·H·N·C·P)
"""pbench 시작 전 검사(precheck — 시작 전 전수 조사)와 사후 검사(postcheck — 자기 checks + 하류 requires 전수, D2-0048).

precheck 항목 이름 = tool.toml [precheck].items, postcheck 이름 = [[produces]].postcheck. 둘 다 통과해야 manifest 를 쓴다.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from . import _frame as F
from . import holdout as H
from . import study as S
from . import typechecks as T
from . import units as U
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import (
    CACHE_IGNORE,
    HOLDOUT_KEYS,
    IDS_KEYS,
    MODELS,
    OUTDATED,
    POLICIES_IMPLEMENTED,
    POSITIONS_IMPLEMENTED,
    TIERS_IMPLEMENTED,
    HoldoutParams,
    IdsParams,
    dump,
)

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
#: measure 이름이 처음 생긴 계약 판 — 그 판 이전 산출물의 단독 재검사는 이 이름을 요구하지 않는다(ingest 의 measure since 와 같은 장치)
MEASURE_SINCE = {"pbench.prior_groups_merged": 4}


def measure_names_for(contract_version: int | None) -> list[str]:
    cv = CONTRACT_VERSION if contract_version is None else contract_version
    return [n for n in MEASURE_NAMES if MEASURE_SINCE.get(n, 0) <= cv]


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
    other = set(HOLDOUT_KEYS if command == "ids" else IDS_KEYS) - set(
        IDS_KEYS if command == "ids" else HOLDOUT_KEYS
    )
    wrong = sorted(k for k in raw if k in other)
    if wrong:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"{command} 명령은 {wrong} 를 받지 않습니다(그 키는 {'holdout' if command == 'ids' else 'ids'} 명령의 것)",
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
        bad = [t for t in p.tiers if t not in TIERS_IMPLEMENTED]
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


def precheck(
    command: str, raw: dict[str, Any], out: Path, name: str | None = None
) -> list[F.Finding]:
    """tool.toml [precheck].items 전수. 빈 목록 = 통과. name = 이 실행의 산출물 이름(꾸러미 outputs.id_registry — 전체 실행 승인 표본을 찾는 데 씀)."""
    p, f = validate(command, raw)
    if p is None:
        return f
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
    else:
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
    return f + F.common_postcheck(d, MEASURE_NAMES)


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
    return f + F.common_postcheck(d, MEASURE_NAMES)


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
    if m["type"] == "id_registry":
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
