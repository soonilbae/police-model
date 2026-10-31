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

from . import _frame as F
from . import holdout as H
from . import typechecks as T
from . import units as U
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import (
    HOLDOUT_KEYS,
    IDS_KEYS,
    MODELS,
    OUTDATED,
    POLICIES_IMPLEMENTED,
    POSITIONS_IMPLEMENTED,
    TIERS_IMPLEMENTED,
    HoldoutParams,
    IdsParams,
)

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
TEXT_TYPE = "text_jsonl"
QA_TYPE = "qa_jsonl"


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
        "candidates": [],
        "registry": [],
        "external": [],
    }
    refs: list[tuple[str, str, Any, str]] = []
    if command == "ids":
        refs = [("text", f"text[{i}]", r, TEXT_TYPE) for i, r in enumerate(p.text)]
        refs += [("qa", f"qa[{i}]", r, QA_TYPE) for i, r in enumerate(p.qa)]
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


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    """tool.toml [precheck].items 전수. 빈 목록 = 통과."""
    p, f = validate(command, raw)
    if p is None:
        return f
    f += implemented(command, p)
    if (
        command == "ids"
    ):  # 계약 판 3(§16.2·§16.4): text·qa 가운데 하나 이상, text 쪽 필수 파라미터는 text 입력이 있을 때만 필수
        if not p.text and not p.qa:
            f.append(
                F.Finding(
                    "params.schema",
                    "param_invalid",
                    "입력이 없습니다 — text(법령·판례 문서)와 qa(평가 전용 원천의 문항 기록) 가운데 하나 이상이 필요합니다(레시피 run 의 consumes)",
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
    return f


# ───────────────────────────── postcheck ─────────────────────────────


def _named(probs: dict[str, list[str]]) -> list[F.Finding]:
    return [F.Finding(k, "postcheck_failed", "; ".join(v)) for k, v in probs.items()]


def post_ids(d: Path, out: Path, inputs: list[F.Input], p: IdsParams) -> list[F.Finding]:
    f = _named(T.check("id_registry", d, out=out))
    got = list(F.iter_shards(Path(d) / "units"))
    text_ins = [x for x in inputs if x.role.startswith("text[")]
    qa_ins = [x for x in inputs if x.role.startswith("qa[")]
    per_input, sources, qa = U.read_inputs(text_ins, qa_ins)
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
    # pbench.records_cover_inputs(계약 판 3 §16.4) — 입력 기록 id 마다 kind = record 단위가 정확히 하나(고른 표본이면 고른 기록만)
    rec_units = Counter(u["doc_id"] for u in got if u["kind"] == "record")
    want = Counter(
        u["doc_id"] for u in again.units if u["kind"] == "record"
    )  # 다시 지은 단위 = 입력에서 읽은 기록 몫(표본이면 고른 기록)
    in_ids = Counter(r.id for recs in qa for r in recs)
    if (
        rec_units != want
        or any(v != 1 for v in rec_units.values())
        or not set(rec_units) <= set(in_ids)
        or (p.limit is None and set(rec_units) != set(in_ids))
    ):
        f.append(
            F.Finding(
                "pbench.records_cover_inputs",
                "postcheck_failed",
                f"입력 기록 {len(in_ids)} 개 대 kind = record 단위 {sum(rec_units.values())} 개 — 기록마다 단위가 정확히 하나여야 합니다",
            )
        )
    meas = F.read_json(Path(d) / M.MEASURES_NAME)
    for x in F.ledger_closure_problems(meas.get("pbench.ledger")):
        f.append(F.Finding("pbench.ledger_closure", "postcheck_failed", x))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("pbench.no_absolute_paths", "postcheck_failed", x))
    return f + F.common_postcheck(d, MEASURE_NAMES)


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
        ins = [
            F.load_input(
                out, f"text[{i}]", r.model_dump(), expect_type=TEXT_TYPE, consumer_is_sample=True
            )
            for i, r in enumerate(p.text)
        ] + [
            F.load_input(
                out, f"qa[{i}]", r.model_dump(), expect_type=QA_TYPE, consumer_is_sample=True
            )
            for i, r in enumerate(p.qa)
        ]
        return post_ids(d, out, ins, p)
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
