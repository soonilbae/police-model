# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·T·D)
"""derive 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/derive.md §5, 공통 §A5."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import tasks as D
from . import typechecks as T
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import OUTDATED, TASKS_IMPLEMENTED, DeriveParams

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
ACTION = {"bench": "evaluate", "train": "train"}
OUT_TYPE = {"bench": "bench_candidates", "train": "training_jsonl"}


def validate(raw: dict[str, Any]) -> tuple[DeriveParams | None, list[F.Finding]]:
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    try:
        return DeriveParams.model_validate(raw), f
    except ValidationError as e:
        msgs = "; ".join(
            f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)
        )
        return None, [
            *f,
            F.Finding(
                "params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {msgs}"
            ),
        ]


def load(p: DeriveParams, out: Path) -> tuple[F.Input, F.Input]:
    s = p.limit is not None
    clean = F.load_input(
        out, "clean", p.clean.model_dump(), expect_type="clean_text_jsonl", consumer_is_sample=s
    )
    reg = F.load_input(
        out, "registry", p.registry.model_dump(), expect_type="id_registry", consumer_is_sample=s
    )
    return clean, reg


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(raw)
    if p is None:
        return f
    bad = [t for t in p.tasks if t not in TASKS_IMPLEMENTED]
    if bad:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"tasks = {', '.join(bad)} 은 이 판에서 구현되지 않았습니다(구현된 값: {', '.join(TASKS_IMPLEMENTED)} — 조문 cloze·주문 결론·참조조문은 뒤의 판)",
            )
        )
    try:
        clean, reg = load(p, Path(out))
    except F.Fail as e:
        return f + e.findings
    for inp in (clean, reg):
        f += T.findings(
            inp.manifest["type"],
            inp.dir,
            out=Path(out),
            error="input_invalid",
            item="inputs.boundary_recheck",
        )
    pc = {
        x["content_id"] for x in clean.manifest.get("parents") or [] if x.get("role") == "registry"
    }
    if reg.content_id not in pc:
        f.append(
            F.Finding(
                "inputs.registry_same",
                "input_invalid",
                f"정제 문서 {clean.ref} 를 만들 때의 보존 ID 판 {sorted(pc)} ≠ 이 실행의 registry {reg.content_id}",
            )
        )
    for why in F.revoked_problems(Path(out), [clean.content_id, reg.content_id]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.rights_action_problem(clean, ACTION[command])
    if why:
        f.append(F.Finding(f"rights.{ACTION[command]}_allowed", "rights_action_denied", why))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def post(
    d: Path,
    out: Path,
    command: str,
    clean: F.Input,
    reg: F.Input,
    p: DeriveParams,
    units: list[dict[str, Any]],
    docs: list[dict[str, Any]],
    input_is_sample: bool,
) -> list[F.Finding]:
    typ = OUT_TYPE[command]
    given = {"id_registry": [reg.dir], "clean_text_jsonl": [clean.dir]}
    f = [
        F.Finding(k, "postcheck_failed", "; ".join(v))
        for k, v in T.check(typ, d, out=out, parents=given).items()
    ]
    sub = "items" if command == "bench" else "records"
    got = list(F.iter_shards(Path(d) / sub))
    again = D.derive(docs, units, command, p, input_is_sample=input_is_sample).rows
    if got != again:
        f.append(
            F.Finding(
                "derive.rederive",
                "postcheck_failed",
                "입력에서 다시 지은 문항·보기 순서가 산출과 다릅니다",
            )
        )
    if command == "bench":
        for x in T.check_units_registered(got, units):
            f.append(F.Finding("derive.only_registered", "postcheck_failed", x))
    meas = F.read_json(Path(d) / M.MEASURES_NAME)
    for x in F.ledger_closure_problems(meas.get("derive.ledger")):
        f.append(F.Finding("derive.ledger_closure", "postcheck_failed", x))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("derive.no_absolute_paths", "postcheck_failed", x))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def postcheck(artifact_dir: Path, *, out: Path | None = None) -> list[F.Finding]:
    """개발 명령 `postcheck <산출물 디렉터리>` — 기존 산출물 단독 재검사."""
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
    p = DeriveParams.model_validate(body["params"])
    command = str(body["command"])
    clean = F.load_input(
        out, "clean", p.clean.model_dump(), expect_type="clean_text_jsonl", consumer_is_sample=True
    )
    reg = F.load_input(
        out, "registry", p.registry.model_dump(), expect_type="id_registry", consumer_is_sample=True
    )
    units = list(F.iter_shards(reg.dir / "units"))
    is_sample = M.is_sample_artifact(clean.manifest, clean.dir)
    return post(d, out, command, clean, reg, p, units, D.read_docs(clean.dir), is_sample)
