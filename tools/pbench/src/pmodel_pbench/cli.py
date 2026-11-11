# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·K·T·U·H·N·C·P)
# ruff: noqa: T201 — 명령 줄 도구: 사람용 줄을 표준 출력에
"""pbench 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

    python -m pmodel_pbench {ids|holdout|holdout_dev} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_pbench postcheck <산출물 디렉터리> [--out <output_dir>]      # 개발: 기존 산출물 단독 재검사
    python -m pmodel_pbench toolspec [--check|--write|--sync-copies]             # 개발: [parameters] 생성·사본 대조

params.json = spine 꾸러미 `{bundle_version, params, outputs{역할: 이름}, recipe?, origin?}` — 도구 단독 실행도 같은 꼴.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from . import _frame as F
from . import checks as C
from . import devsuite as D
from . import holdout as H
from . import norm as N
from . import study as S
from . import toolspec
from . import units as U
from ._vendor import manifest as M
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import (
    CACHE_IGNORE,
    HOLDOUT_CACHE_IGNORE,
    HoldoutDevParams,
    HoldoutParams,
    IdsParams,
    dump,
)

DEFAULT_NAMES = {
    "id_registry": "id-registry-v0",
    "suite_easy": "suite-easy-v0",
    "suite_main": "suite-main-v0",
    "blocklist": "blocklist-v0",
    "suite_pool": "suite-pool-v0",
}


def _name(bundle: dict[str, Any], role: str) -> str:
    return str((bundle.get("outputs") or {}).get(role) or DEFAULT_NAMES[role])


def _measures(
    t0: float,
    extra: dict[str, Any],
    sample: dict[str, Any] | None,
    inputs: list[F.Input],
    by: str,
    *,
    fixed_at: float | None = None,
    fixed_rss_mb: float | None = None,
    by_from_upstream: bool = False,
) -> dict[str, Any]:
    """measures 전부 — 해당 없는 것은 null. 외삽은 고정 몫을 뺀 뒤 비율을 곱한다(판 2)."""
    m: dict[str, Any] = dict.fromkeys(n for n in C.MEASURE_NAMES if n not in C.MEASURE_DEV_ONLY)
    m.update(extra)
    fixed_s = None if fixed_at is None else round(fixed_at - t0, 3)
    m.update(
        F.sample_measures(
            prefix="pbench",
            sample=sample,
            inputs=inputs,
            by=by,
            memory_rule="holds_units",
            t0=t0,
            fixed_seconds=fixed_s,
            fixed_rss_mb=fixed_rss_mb,
            by_from_upstream=by_from_upstream,
        )
    )
    return m


def _ignored(raw: dict[str, Any]) -> dict[str, Any]:
    return {k: raw[k] for k in CACHE_IGNORE if k in raw}


def run_ids(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = IdsParams.model_validate(raw)
    ins = [
        F.load_input(
            out,
            f"text[{i}]",
            r.model_dump(),
            expect_type=C.TEXT_TYPE,
            consumer_is_sample=p.limit is not None,
        )
        for i, r in enumerate(p.text)
    ]
    qins = [
        F.load_input(
            out,
            f"qa[{i}]",
            r.model_dump(),
            expect_type=C.QA_TYPE,
            consumer_is_sample=p.limit is not None,
        )
        for i, r in enumerate(p.qa)
    ]
    dins = [
        F.load_input(
            out,
            f"qa_domain[{i}]",
            r.model_dump(),
            expect_type=C.QA_TYPE,
            consumer_is_sample=p.limit is not None,
        )
        for i, r in enumerate(p.qa_domain)
    ]
    ctl = [
        F.load_input(
            out,
            role,
            ref.model_dump(),
            expect_type="id_registry",
            consumer_is_sample=p.limit is not None,
        )
        for role, ref in (("registry_prior", p.registry_prior), ("registry_eval", p.registry_eval))
        if ref is not None
    ]
    body = F.resolved_body(
        role="id_registry",
        command="ids",
        params=dump(p),
        cache_ignore=CACHE_IGNORE,
    )
    parents = (
        [{"role": "text", "content_id": x.content_id} for x in ins]
        + [{"role": "qa", "content_id": x.content_id} for x in qins]
        + [{"role": "qa_domain", "content_id": x.content_id} for x in dins]
        + [{"role": x.role, "content_id": x.content_id} for x in ctl]
    )
    key = F.derivation_key(body, parents)
    name = _name(bundle, "id_registry")
    hit = F.cached(out, key, name)
    if hit is not None:
        return {"id_registry": hit.relative_to(out).as_posix(), "cached": {"id_registry": True}}
    per_input, sources, qa = U.read_inputs(ins, qins)
    prior_merged: int | None = None
    if dins:
        wanted = (
            {d.dup_group for docs in per_input for d in docs if d.dup_group and not d.excluded}
            if "context_hash" in p.regroup_keys
            else None
        )
        dom = S.read_inputs(dins, out, wanted, S.count_keys_of(p))
        for recs in dom:
            sources += sorted({r.source for r in recs})
        res = S.build(per_input, sources, p, dom)
    else:
        res = U.build(per_input, sources, p, qa)
    prior = next((x for x in ctl if x.role == "registry_prior"), None)
    if (
        prior is not None and p.limit is None
    ):  # 표본은 옛 단위를 다 못 만들 수 있어 품음을 보지 않음(전체 실행에서만)
        _bad, prior_merged = S.prior_check(list(F.iter_shards(prior.dir / "units")), res.units)
    header = U.registry_header(p, ins + qins + dins, sources, res.counts)
    measures = _measures(
        t0,
        {**res.measures, "pbench.ledger": res.ledger, "pbench.prior_groups_merged": prior_merged},
        res.sample,
        ins + qins + dins,
        "단위",
        fixed_at=res.fixed_at,
        fixed_rss_mb=res.fixed_rss_mb,
    )

    def write(d: Path) -> None:
        F.write_sharded(d / "units", res.units)
        F.write_json(d / "registry.json", header)

    oc = F.Outcome(
        "id_registry",
        "id_registry",
        name,
        body,
        parents,
        F.rights_min([]),
        write,
        lambda d: C.post_ids(d, out, ins + qins + dins + ctl, p),
        key=key,
    )
    final = F.commit(
        out,
        oc,
        measures=measures,
        meaning=MEASURES_MEANING,
        argv=argv,
        bundle=bundle,
        command="ids",
        ignored=_ignored(raw),
    )
    return {"id_registry": final.relative_to(out).as_posix(), "cached": {"id_registry": False}}


def holdout_build(
    p: HoldoutParams, out: Path, *, consumer_is_sample: bool = True
) -> tuple[H.Built, dict[str, str], dict[str, list[F.Input]]]:
    cands = [
        F.load_input(
            out,
            f"candidates[{i}]",
            r.model_dump(),
            expect_type="bench_candidates",
            consumer_is_sample=consumer_is_sample,
        )
        for i, r in enumerate(p.candidates)
    ]
    reg = F.load_input(
        out,
        "registry",
        p.registry.model_dump(),
        expect_type="id_registry",
        consumer_is_sample=consumer_is_sample,
    )
    exts = [
        F.load_input(
            out,
            f"external[{i}]",
            r.model_dump(),
            expect_type="qa_jsonl",
            consumer_is_sample=consumer_is_sample,
        )
        for i, r in enumerate(p.external)
    ]
    t_before, rss_before = H.stamp()
    crow = [(c.role, list(F.iter_shards(c.dir / "items"))) for c in cands]
    erow = [(e.role, list(F.iter_shards(e.dir / "records"))) for e in exts]
    pool = {r["id"]: r["answer"]["text"] for _, rows in crow for r in rows}
    for _, rows in erow:
        for r in rows:
            it, _why = H.external_item(r)
            if it is not None:
                pool[it["id"]] = it["answer"]["text"]
    reg_units = list(F.iter_shards(reg.dir / "units"))
    t_after, rss_after = H.stamp()
    is_sample = any(M.is_sample_artifact(c.manifest, c.dir) for c in cands + exts)
    meta = (
        [{"role": "candidates", "content_id": c.content_id} for c in cands]
        + [{"role": "registry", "content_id": reg.content_id}]
        + [{"role": "external", "content_id": e.content_id} for e in exts]
    )
    built = H.build(
        crow,
        erow,
        reg_units,
        p,
        inputs_are_sample=is_sample,
        inputs_meta=meta,
    )
    # 표본 입력을 이어받으면 읽기 시작 전이 고정 몫. 아니면 입력을 다 읽은 직후.
    if is_sample:
        built.fixed_at, built.fixed_rss_mb = t_before, rss_before
    else:
        built.fixed_at, built.fixed_rss_mb = t_after, rss_after
    return built, pool, {"candidates": cands, "registry": [reg], "external": exts}


def run_holdout(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = HoldoutParams.model_validate(raw)
    built, pool, ins = holdout_build(p, out, consumer_is_sample=p.limit is not None)
    parents = (
        [{"role": "candidates", "content_id": c.content_id} for c in ins["candidates"]]
        + [{"role": "external", "content_id": e.content_id} for e in ins["external"]]
        + [{"role": "registry", "content_id": ins["registry"][0].content_id}]
    )
    rights = F.rights_min([x.manifest for x in ins["candidates"] + ins["external"]])
    params = p.model_dump(mode="json")
    seed_tiers = [t for t in ("easy", "main") if t in p.tiers]
    n_items = sum(len(v) for v in built.suites.values())
    n_title = C.n_titled(built.suites)
    measures = _measures(
        t0,
        {**built.measures, "pbench.ledger": built.ledger},
        built.sample,
        ins["candidates"] + ins["registry"] + ins["external"],
        "후보 묶음",
        fixed_at=built.fixed_at,
        fixed_rss_mb=built.fixed_rss_mb,
        by_from_upstream=True,  # PB-24 — 표본 입력을 이어받으면 basis.by 는 상류의 것(ids 는 켜지 않음)
    )
    outcomes = []
    for role, tier in (("suite_easy", "easy"), ("suite_main", "main")):

        def write(d: Path, tier: str = tier) -> None:
            F.write_sharded(d / "items", built.suites[tier])
            F.write_json(d / "access.json", {"tier": tier})
            F.write_json(d / "suite.json", built.suite_json[tier])

        def post(d: Path, tier: str = tier) -> list[F.Finding]:
            return C.post_suite(d, out, tier, built, p, pool, seed_tiers)

        body = F.resolved_body(
            role=role, command="holdout", params=params, cache_ignore=HOLDOUT_CACHE_IGNORE
        )
        outcomes.append(
            F.Outcome(role, "eval_suite", _name(bundle, role), body, parents, rights, write, post)
        )

    def write_bl(d: Path) -> None:
        F.write_sharded(d / "ids", built.ids)
        F.write_sharded(d / "derived", built.derived)
        F.write_json(
            d / "blocklist.json",
            {
                "norm_version": N.NORM_VERSION,
                "key_rule": N.KEY_RULE
                + (
                    N.TITLE_KEY_RULE
                    if any(r["kind"] == "title_answer" for r in built.derived)
                    else ""
                ),
                "layers": {"ids": len(built.ids), "derived": len(built.derived)},
                "inputs": built.suite_json["main"]["inputs"],
            },
        )

    body = F.resolved_body(
        role="blocklist", command="holdout", params=params, cache_ignore=HOLDOUT_CACHE_IGNORE
    )
    outcomes.append(
        F.Outcome(
            "blocklist",
            "blocklist",
            _name(bundle, "blocklist"),
            body,
            parents,
            rights,
            write_bl,
            lambda d: C.post_blocklist(d, out, n_items, len(built.ids), n_title),
        )
    )
    hits = {}
    for oc in outcomes:
        oc.key = F.derivation_key(oc.body, parents)
        hits[oc.role] = F.cached(out, oc.key, oc.name)
    if all(h is not None for h in hits.values()):
        return {
            **{r: h.relative_to(out).as_posix() for r, h in hits.items() if h is not None},
            "cached": dict.fromkeys(hits, True),
        }
    res: dict[str, Any] = {"cached": {}}
    for oc in outcomes:
        final = F.commit(
            out,
            oc,
            measures=measures,
            meaning=MEASURES_MEANING,
            argv=argv,
            bundle=bundle,
            command="holdout",
            ignored=_ignored(raw),
        )
        res[oc.role] = final.relative_to(out).as_posix()
        res["cached"][oc.role] = False
    return res


def dev_build(
    p: HoldoutDevParams, out: Path, *, consumer_is_sample: bool = True
) -> tuple[H.Built, dict[str, str], dict[str, list[F.Input]]]:
    """holdout_dev — 외부 문항만(candidates 없음). 반환은 holdout_build 와 같은 꼴."""
    reg = F.load_input(
        out,
        "registry",
        p.registry.model_dump(),
        expect_type="id_registry",
        consumer_is_sample=consumer_is_sample,
    )
    exts = [
        F.load_input(
            out,
            f"external[{i}]",
            r.model_dump(),
            expect_type="qa_jsonl",
            consumer_is_sample=consumer_is_sample,
        )
        for i, r in enumerate(p.external)
    ]
    ctxs = [
        F.load_input(
            out,
            f"context[{i}]",
            r.model_dump(),
            expect_type=C.TEXT_TYPE,
            consumer_is_sample=consumer_is_sample,
        )
        for i, r in enumerate(p.context)
    ]
    t_before, rss_before = H.stamp()
    erow = [(e.role, list(F.iter_shards(e.dir / "records"))) for e in exts]
    pool: dict[str, str] = {}
    for _, rows in erow:
        for r in rows:
            it, _why = H.external_item(r)
            if it is not None:
                pool[it["id"]] = it["answer"]["text"]
    reg_units = list(F.iter_shards(reg.dir / "units"))
    docs: dict[str, str] | None = None
    if ctxs:  # 지문 문서는 필요한 것만 읽음(external 기록이 doc_ref 로 가리키는 문서)
        need = {
            d for _, rows in erow for r in rows if D.wants_context(r) and (d := D.ref_doc_id(r))
        }
        docs, _clash = D.read_context_docs(ctxs, need)
    t_after, rss_after = H.stamp()
    is_sample = any(M.is_sample_artifact(e.manifest, e.dir) for e in exts)
    meta = (
        [{"role": "registry", "content_id": reg.content_id}]
        + [{"role": "external", "content_id": e.content_id} for e in exts]
        + [{"role": "context", "content_id": c.content_id} for c in ctxs]
    )
    built = D.build(erow, reg_units, p, inputs_are_sample=is_sample, inputs_meta=meta, docs=docs)
    if is_sample:
        built.fixed_at, built.fixed_rss_mb = t_before, rss_before
    else:
        built.fixed_at, built.fixed_rss_mb = t_after, rss_after
    return built, pool, {"registry": [reg], "external": exts, "context": ctxs}


def run_holdout_dev(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = HoldoutDevParams.model_validate(raw)
    built, pool, ins = dev_build(p, out, consumer_is_sample=p.limit is not None)
    parents = (
        [{"role": "external", "content_id": e.content_id} for e in ins["external"]]
        + [{"role": "registry", "content_id": ins["registry"][0].content_id}]
        + [{"role": "context", "content_id": c.content_id} for c in ins["context"]]
    )
    rights = F.rights_min([x.manifest for x in ins["external"] + ins["context"]])
    params = dump(p)
    n_items = sum(len(v) for v in built.suites.values())
    n_title = C.n_titled(built.suites)
    measures = _measures(
        t0,
        {**built.measures, "pbench.ledger": built.ledger},
        built.sample,
        ins["registry"] + ins["external"],
        "후보 묶음",
        fixed_at=built.fixed_at,
        fixed_rss_mb=built.fixed_rss_mb,
        by_from_upstream=True,
    )
    outcomes = []
    for role, key in (("suite_main", "main"), ("suite_pool", "pool")):

        def write(d: Path, key: str = key) -> None:
            F.write_sharded(d / "items", built.suites[key])
            F.write_json(d / "access.json", {"tier": "main"})
            F.write_json(d / "suite.json", built.suite_json[key])

        def post(d: Path, role: str = role) -> list[F.Finding]:
            return C.post_dev_suite(d, out, role, built, p, pool)

        body = F.resolved_body(
            role=role, command="holdout_dev", params=params, cache_ignore=HOLDOUT_CACHE_IGNORE
        )
        outcomes.append(
            F.Outcome(role, "eval_suite", _name(bundle, role), body, parents, rights, write, post)
        )

    def write_bl(d: Path) -> None:
        F.write_sharded(d / "ids", built.ids)
        F.write_sharded(d / "derived", built.derived)
        F.write_json(
            d / "blocklist.json",
            {
                "norm_version": N.NORM_VERSION,
                "key_rule": N.KEY_RULE
                + (
                    N.TITLE_KEY_RULE
                    if any(r["kind"] == "title_answer" for r in built.derived)
                    else ""
                ),
                "layers": {"ids": len(built.ids), "derived": len(built.derived)},
                "inputs": built.suite_json["main"]["inputs"],
            },
        )

    body = F.resolved_body(
        role="blocklist", command="holdout_dev", params=params, cache_ignore=HOLDOUT_CACHE_IGNORE
    )
    outcomes.append(
        F.Outcome(
            "blocklist",
            "blocklist",
            _name(bundle, "blocklist"),
            body,
            parents,
            rights,
            write_bl,
            lambda d: C.post_blocklist(d, out, n_items, len(built.ids), n_title),
        )
    )
    hits = {}
    for oc in outcomes:
        oc.key = F.derivation_key(oc.body, parents)
        hits[oc.role] = F.cached(out, oc.key, oc.name)
    if all(h is not None for h in hits.values()):
        return {
            **{r: h.relative_to(out).as_posix() for r, h in hits.items() if h is not None},
            "cached": dict.fromkeys(hits, True),
        }
    res: dict[str, Any] = {"cached": {}}
    for oc in outcomes:
        final = F.commit(
            out,
            oc,
            measures=measures,
            meaning=MEASURES_MEANING,
            argv=argv,
            bundle=bundle,
            command="holdout_dev",
            ignored=_ignored(raw),
        )
        res[oc.role] = final.relative_to(out).as_posix()
        res["cached"][oc.role] = False
    return res


def _dev_postcheck(args: list[str]) -> int:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(prog="pmodel_pbench postcheck")
    ap.add_argument("artifact")
    ap.add_argument("--out")
    a = ap.parse_args(args)
    found = C.postcheck(Path(a.artifact), out=Path(a.out) if a.out else None)
    for x in found:
        print(f"FAIL {x.item}: {x.message}")
    print("postcheck 통과" if not found else f"postcheck 실패 {len(found)}건")
    return 0 if not found else 1


def _precheck_with_name(argv: list[str] | None) -> Any:
    """precheck 에 이 실행의 산출물 이름(꾸러미 outputs.id_registry)을 건넴 — 전체 실행 승인의 표본을 같은 이름 아래에서 찾는 데 씀.
    공유 틀(_frame.run_protocol)은 precheck(명령, params, 출력 루트) 셋만 넘기므로 꾸러미는 명령 줄의 --params 에서 다시 읽는다."""
    args = list(sys.argv[1:] if argv is None else argv)

    def pre(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
        path = next(
            (
                a.split("=", 1)[1] if a.startswith("--params=") else args[i + 1]
                for i, a in enumerate(args)
                if a.startswith("--params=") or (a == "--params" and i + 1 < len(args))
            ),
            None,
        )
        name = None
        if path is not None:
            try:
                name = _name(F.read_json(Path(path)), "id_registry")
            except (OSError, ValueError):
                name = None
        return C.precheck(command, raw, out, name)

    return pre


def main(argv: list[str] | None = None) -> int:
    return F.run_protocol(
        argv,
        commands={"ids": run_ids, "holdout": run_holdout, "holdout_dev": run_holdout_dev},
        precheck=_precheck_with_name(argv),
        errors=ERRORS,
        dev={"postcheck": _dev_postcheck, "toolspec": toolspec.main},
    )


if __name__ == "__main__":
    sys.exit(main())
