# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(F·M·C·B), 명령 줄 도구의 사람용 줄
"""trainset 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_trainset {build|verifiers|sheet} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_trainset postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_trainset toolspec [--check|--write|--sync-copies]
구현 회차 1: verifiers 만 돈다(build·sheet 는 precheck 가 param_value_not_implemented 로 거부).
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

from . import _frame as F
from . import bundle as B
from . import checks as C
from . import toolspec
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, VerifiersParams

ROLE = "bundle"
NAME = "trainset-verifiers"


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


def _not_implemented(**_kw: Any) -> dict[str, Any]:  # precheck 가 먼저 거부 — 여기 오면 도구 결함
    raise F.Fail("internal_error", "구현되지 않은 명령이 시작 전 검사를 지나왔습니다")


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
        commands={"build": _not_implemented, "verifiers": run_verifiers, "sheet": _not_implemented},
        precheck=C.precheck,
        errors=ERRORS,
        dev={"postcheck": _dev_postcheck, "toolspec": toolspec.main},
    )


if __name__ == "__main__":
    sys.exit(main())
