# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(F·M·C·D), 명령 줄 도구의 사람용 줄
"""derive 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_derive {bench|train} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_derive postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_derive toolspec [--check|--write|--sync-copies]
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

from . import _frame as F
from . import checks as C
from . import prepview as V
from . import tasks as D
from . import toolspec
from ._vendor import manifest as M
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, DeriveParams

ROLE = {"bench": "candidates", "train": "training"}
SUFFIX = {"bench": "bench-candidates", "train": "train"}


def _run(
    command: str,
    *,
    raw: dict[str, Any],
    out: Path,
    bundle: dict[str, Any],
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    p = DeriveParams.model_validate(raw)
    clean, reg = C.load(p, out)
    role = ROLE[command]
    params = p.model_dump(mode="json")
    if p.marks is None:
        params.pop("marks")
    body = F.resolved_body(role=role, command=command, params=params, cache_ignore=CACHE_IGNORE)
    parents = [
        {"role": "clean", "content_id": clean.content_id},
        {"role": "registry", "content_id": reg.content_id},
    ]
    if p.marks is not None:
        parents.append({"role": "marks", "content_id": p.marks.content_id})
    key = F.derivation_key(body, parents)
    # 외삽 고정 몫(D2-0231, derive.md §14.2): 입력 읽기 직전의 시각·최대 메모리
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    docs = C.input_docs(p, out, clean, command)
    src = sorted({d["source"] for d in docs})
    name = str(
        (bundle.get("outputs") or {}).get(role)
        or f"{(src[0] if src else 'empty').replace('_', '-')}-{SUFFIX[command]}"
    )
    hit = F.cached(out, key, name)
    if hit is not None:
        return {role: hit.relative_to(out).as_posix(), "cached": {role: True}}
    units = list(F.iter_shards(reg.dir / "units"))
    is_sample = M.is_sample_artifact(clean.manifest, clean.dir)
    o = D.derive(docs, units, command, p, input_is_sample=is_sample)
    m: dict[str, Any] = dict.fromkeys(C.MEASURE_NAMES)
    m.update(D.measures(o, p))
    # 입력 문서·단위·파생 문답을 보관하므로 메모리는 holds_units. 고정 몫: 입력이 표본이면 입력을 읽기
    # 직전까지, 아니면 표본을 고른 직후까지(전체를 한 번 읽는 일은 표본 크기와 무관). by 는 표본이면 상류의 것
    fixed_at = t_read if is_sample or o.selected_at is None else o.selected_at
    fixed_rss = rss_read if is_sample or o.selected_rss_mb is None else o.selected_rss_mb
    m.update(
        F.sample_measures(
            prefix="derive",
            sample=o.sample,
            inputs=[clean, reg],
            by="단위",
            memory_rule="holds_units",
            t0=t0,
            fixed_seconds=round(fixed_at - t0, 3),
            fixed_rss_mb=fixed_rss,
            by_from_upstream=True,
        )
    )
    sub = "items" if command == "bench" else "records"

    def write(d: Path) -> None:
        F.write_sharded(d / sub, o.rows)

    oc = F.Outcome(
        role,
        C.OUT_TYPE[command],
        name,
        body,
        parents,
        F.rights_min([clean.manifest]),
        write,
        lambda d: C.post(d, out, command, clean, reg, p, units, docs, is_sample),
        key=key,
        extra_logs={"prep_view.json": V.diagnostics(docs)} if p.marks is not None else {},
    )
    final = F.commit(
        out,
        oc,
        measures=m,
        meaning=MEASURES_MEANING,
        argv=argv,
        bundle=bundle,
        command=command,
        ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
    )
    return {role: final.relative_to(out).as_posix(), "cached": {role: False}}


def run_bench(**kw: Any) -> dict[str, Any]:
    return _run("bench", **kw)


def run_train(**kw: Any) -> dict[str, Any]:
    return _run("train", **kw)


def _dev_postcheck(args: list[str]) -> int:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(prog="pmodel_derive postcheck")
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
        commands={"bench": run_bench, "train": run_train},
        precheck=C.precheck,
        errors=ERRORS,
        dev={"postcheck": _dev_postcheck, "toolspec": toolspec.main},
    )


if __name__ == "__main__":
    sys.exit(main())
