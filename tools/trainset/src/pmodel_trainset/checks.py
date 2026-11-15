# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·B·T)
"""trainset 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/trainset.md §8, 공통 §A5.

구현 회차 1: `verifiers` 명령의 검사만. `build`·`sheet` 는 `params.implemented` 가 거부(파라미터 꼴은 그래도 전수 검사해 함께 알림).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import bundle as B
from . import trainchecks as T
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import COMMAND_KEYS, COMMANDS_IMPLEMENTED, MODELS, OUTDATED

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
OUT_TYPE = {"build": "sft_jsonl", "verifiers": "verifier", "sheet": "audit_sheet"}
NOT_YET = {
    "build": "구현 회차 2~5(경계 검사·문서 과제 → QA 과제·선호 쌍 → 019 라벨·해석례 극성 → 규칙 계산)",
    "sheet": "구현 회차 4(interp_polarity 틀)·5(rule_table 틀)",
}


def validate(command: str, raw: dict[str, Any]) -> tuple[Any | None, list[F.Finding]]:
    """params.outdated · params.schema — (명령별 모델 | None, 실패)."""
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    mine = set(COMMAND_KEYS[command])
    others = {c: set(ks) for c, ks in COMMAND_KEYS.items() if c != command}
    wrong = sorted(k for k in raw if k not in mine and any(k in ks for ks in others.values()))
    if wrong:
        owners = sorted({c for k in wrong for c, ks in others.items() if k in ks})
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"{command} 명령은 키 {wrong} 를 받지 않습니다(그 키는 {', '.join(owners)} 명령의 것)",
            )
        )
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


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    if command not in COMMANDS_IMPLEMENTED:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"명령 {command} 은 이 판(계약 판 1 구현 회차 1)에서 구현되지 않았습니다 — {NOT_YET.get(command, '뒤 회차')}. "
                f"구현된 명령: {', '.join(COMMANDS_IMPLEMENTED)}",
            )
        )
    _p, more = validate(command, raw)
    f += more
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ───────────────────────────── 사후 검사 ─────────────────────────────


def post_verifiers(
    d: Path, out: Path, results: dict[str, dict[str, Any]] | None = None
) -> list[F.Finding]:
    """verifiers 산출(검증기 묶음)의 사후 검사 — verifier.header · verifier.probes_all_pass · trainset.vendored_same · artifact.*."""
    d = Path(d)
    f: list[F.Finding] = []
    p = d / B.FILE
    try:
        doc = F.read_json(p)
    except (OSError, ValueError) as e:
        return [F.Finding("verifier.header", "postcheck_failed", f"{B.FILE} 를 읽지 못함: {e}")]
    names = sorted(rel for rel, _ in M.content_files(d) if rel != M.RESOLVED_CONFIG_NAME)
    if names != [B.FILE]:
        f.append(
            F.Finding(
                "verifier.header", "postcheck_failed", f"내용 파일 {names} ≠ [{B.FILE}](타입 files)"
            )
        )
    for x in T.verifier_header(doc):
        f.append(F.Finding("verifier.header", "postcheck_failed", x))
    for x in T.probes_all_pass(doc):
        f.append(F.Finding("verifier.probes_all_pass", "postcheck_failed", x))
    res = results if results is not None else B.probe_results()
    again = {ref: {"n": r["n"], "by_kind": r["by_kind"]} for ref, r in res.items()}
    if doc.get("probes") != again:
        f.append(
            F.Finding(
                "verifier.probes_all_pass",
                "postcheck_failed",
                "사본으로 다시 돌린 사전 검증 결과가 묶음의 probes 와 다릅니다",
            )
        )
    for x in B.probe_failures(res):
        f.append(F.Finding("verifier.probes_all_pass", "postcheck_failed", x))
    meas = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    if meas.get("trainset.probes") != doc.get("probes"):
        f.append(
            F.Finding(
                "verifier.probes_all_pass",
                "postcheck_failed",
                "measure trainset.probes 가 묶음의 probes 와 다릅니다",
            )
        )
    for x in B.same_as_vendored(doc):
        f.append(F.Finding("trainset.vendored_same", "postcheck_failed", x))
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
    command = str(body["command"])
    if command == "verifiers":
        return post_verifiers(d, out)
    return [
        F.Finding(
            "params.implemented",
            "param_value_not_implemented",
            f"명령 {command} 의 사후 검사는 이 판에서 구현되지 않았습니다",
        )
    ]
