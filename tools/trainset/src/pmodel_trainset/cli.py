# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(F·M·C·B), 명령 줄 도구의 사람용 줄
"""trainset 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_trainset {build|verifiers|sheet|cpt|exam|exam_pool|exam_gen|general} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_trainset postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_trainset toolspec [--check|--write|--sync-copies]
구현 회차 3: verifiers·build(문서 과제 T6·T7·T8 판례·T9·T10 + QA 과제 T1·T2·T3·T11·T13·선호 쌍 T3′).
구현 회차 4: build 의 019 T4·T5·T8·해석례 극성 T12(사람 검수 관문) · sheet(interp_polarity 틀 — rule_table 틀은 precheck 가 거부).
구현 회차 7(계약 판 2): cpt(CPT 규칙 문답 — cptcmd.py). 판 1 명령 셋은 frozen 으로 산출에 계약 판 1 을 적음(§19.10).
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

from . import CPT_CONTRACT_VERSION, toolspec
from . import _frame as F
from . import build as BL
from . import bundle as B
from . import checks as C
from . import cptcmd as CC
from . import examcmd as XC
from . import frozen as FZ
from . import prepview as V
from . import sheetcmd as SC
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, BuildParams, VerifiersParams

ROLE = "bundle"
NAME = "trainset-verifiers"


@FZ.frozen  # 판 1 명령 — 산출에 계약 판 1(§19.10)
def run_verifiers(
    *,
    raw: dict[str, Any],
    out: Path,
    bundle: dict[str, Any],
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    p = VerifiersParams.model_validate(raw)
    params = p.model_dump(mode="json")
    body = F.resolved_body(role=ROLE, command="verifiers", params=params, cache_ignore=CACHE_IGNORE)
    parents: list[dict[str, str]] = []
    key = F.derivation_key(body, parents)
    name = str((bundle.get("outputs") or {}).get(ROLE) or NAME)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    results = B.probe_results()
    doc = B.build(results)
    m: dict[str, Any] = dict.fromkeys(C.MEASURE_NAMES)
    m["trainset.probes"] = doc["probes"]
    m["trainset.wall_seconds"] = round(time.monotonic() - t0, 3)
    m["trainset.peak_rss_mb"] = F.peak_rss_mb()

    def write(d: Path) -> None:
        F.write_json(d / B.FILE, doc)

    oc = F.Outcome(
        ROLE,
        C.OUT_TYPE["verifiers"],
        name,
        body,
        parents,
        F.rights_min([]),
        write,
        lambda d: C.post_verifiers(d, out, results),
        key=key,
    )
    final = F.commit(
        out,
        oc,
        measures=m,
        meaning=MEASURES_MEANING,
        argv=argv,
        bundle=bundle,
        command="verifiers",
        ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def _name(bundle: dict[str, Any], role: str, src: str) -> str:
    return str(
        (bundle.get("outputs") or {}).get(role) or f"{src.replace('_', '-')}-trainset-{role}"
    )


@FZ.frozen  # 판 1 명령 — 산출에 계약 판 1(§19.10)
def run_build(
    *,
    raw: dict[str, Any],
    out: Path,
    bundle: dict[str, Any],
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    """build — 원천 하나 → 지시학습·강화학습·선호 쌍 산출 셋(계약 §3.1·§4)."""
    p = BuildParams.model_validate(raw)
    params = p.model_dump(mode="json")
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    ctx = C.build_ctx(p, out)
    ld = ctx.ld
    common = [
        {"role": "clean", "content_id": ld.clean.content_id},
        *([{"role": "qa", "content_id": ld.qa.content_id}] if ld.qa else []),
        *([{"role": "statute", "content_id": ld.statute.content_id}] if ld.statute else []),
        {"role": "marks", "content_id": ld.marks.content_id},
        {"role": "registry", "content_id": ld.registry.content_id},
        {"role": "blocklist", "content_id": ld.blocklist.content_id},
    ]
    parents = {
        "sft": common,
        "rl": [*common, {"role": "verifiers", "content_id": ld.verifiers.content_id}],
        "pref": common,
    }
    srcs = sorted(C.doc_sources(ld.clean.dir))
    src = srcs[0] if srcs else "empty"
    bodies = {
        role: F.resolved_body(role=role, command="build", params=params, cache_ignore=CACHE_IGNORE)
        for role in C.BUILD_TYPES
    }
    keys = {role: F.derivation_key(bodies[role], parents[role]) for role in C.BUILD_TYPES}
    hits = {role: F.cached(out, keys[role], _name(bundle, role, src)) for role in C.BUILD_TYPES}
    if all(h is not None for h in hits.values()):
        return {
            **{r: h.relative_to(out).as_posix() for r, h in hits.items() if h is not None},
            "cached": dict.fromkeys(hits, True),
        }
    ctx.built = C.build_of(ctx)
    o = ctx.built
    m: dict[str, Any] = dict.fromkeys(C.MEASURE_NAMES)
    m.update(BL.measures(o, list(p.tasks), C.USED_VERIFIERS))
    m["trainset.review"] = ctx.review_info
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
    rights = F.rights_min([x.manifest for x in (ld.clean, ld.qa, ld.statute) if x is not None])
    rows = {"sft": o.sft, "rl": o.rl, "pref": o.pref}
    res: dict[str, Any] = {"cached": {}}
    for role, typ in C.BUILD_TYPES.items():

        def write(d: Path, role: str = role) -> None:
            F.write_sharded(d / "records", rows[role])

        def post(d: Path, role: str = role) -> list[F.Finding]:
            return C.post_build(d, out, role, ctx)

        oc = F.Outcome(
            role,
            typ,
            _name(bundle, role, src),
            bodies[role],
            parents[role],
            rights,
            write,
            post,
            key=keys[role],
            extra_logs={"prep_view.json": V.diagnostics(ctx.docs)},
        )
        final = F.commit(
            out,
            oc,
            measures=m,
            meaning=MEASURES_MEANING,
            argv=argv,
            bundle=bundle,
            command="build",
            ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
        )
        res[role] = final.relative_to(out).as_posix()
        res["cached"][role] = False
    return res


def run_sheet(*, raw: dict[str, Any], **k: Any) -> dict[str, Any]:
    """sheet — 틀 exam_item(판 3 — §22.9 ②)은 examcmd, 판 1 틀 둘은 판 1 그대로(산출 바이트 불변)."""
    if raw.get("frame") == "exam_item":
        return XC.run_exam_sheet(raw=raw, **k)
    if raw.get("frame") == "exam_gen_item":
        from . import examgencmd  # noqa: PLC0415

        return examgencmd.run_exam_gen_sheet(raw=raw, **k)
    if raw.get("frame") == "safety_label":
        from . import generalcmd  # noqa: PLC0415

        return generalcmd.run_safety_sheet(raw=raw, **k)
    return SC.run_sheet(raw=raw, **k)  # 판 1 명령 감싸기(frozen)는 sheetcmd 안


@FZ.frozen_at(
    CPT_CONTRACT_VERSION
)  # 판 2 명령 — 판 3(exam)이 들어와도 산출에 계약 판 2(§22.11 판·호환)
def run_cpt(**k: Any) -> dict[str, Any]:
    return CC.run_cpt(**k)


def _run_exam_pool(**k: Any) -> dict[str, Any]:
    from . import exampoolcmd  # noqa: PLC0415

    return exampoolcmd.run_exam_pool(**k)


def _run_exam_gen(**k: Any) -> dict[str, Any]:
    from . import examgencmd  # noqa: PLC0415

    return examgencmd.run_exam_gen(**k)


def _run_general(**k: Any) -> dict[str, Any]:
    from . import generalcmd  # noqa: PLC0415

    return generalcmd.run_general(**k)


def _dev_postcheck(args: list[str]) -> int:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(prog="pmodel_trainset postcheck")
    ap.add_argument("artifact")
    ap.add_argument("--out")
    a = ap.parse_args(args)
    found = C.postcheck(Path(a.artifact), out=Path(a.out) if a.out else None)
    for x in found:
        print(f"FAIL {x.item}: {x.message}")
    print("postcheck 통과" if not found else f"postcheck 실패 {len(found)}건")
    return 0 if not found else 1


def main(argv: list[str] | None = None) -> int:
    return F.run_protocol(
        argv,
        commands={
            "build": run_build,
            "verifiers": run_verifiers,
            "sheet": run_sheet,
            "cpt": run_cpt,
            "exam": XC.run_exam,
            "exam_pool": _run_exam_pool,
            "exam_gen": _run_exam_gen,
            "general": _run_general,
        },
        precheck=C.precheck,
        errors=ERRORS,
        dev={"postcheck": _dev_postcheck, "toolspec": toolspec.main},
    )


if __name__ == "__main__":
    sys.exit(main())
