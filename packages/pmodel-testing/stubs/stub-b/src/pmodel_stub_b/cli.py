# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 계약·fixture 예외 이름·명령 줄 출력·모듈 한 글자 별칭(M·P·A·R)
"""stub-b 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4). 명령 evaluate·serve.

    python -m pmodel_stub_b {evaluate|serve} --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [...]

evaluate: 입력 문항(`suite`)의 access.json tier 가 봉인(gate_once·final_heldout)이면 시작 전에 `access.verify` — 실패하면
오류 sealed_access_denied(끝 코드 2, manifest 없음). 그래서 spine 을 거치지 않은 직접 호출은 실패한다(A11 ②).
손잡이(env): PMODEL_STUB_BREAK=skip_access(봉인 확인 건너뜀 — 음성 대조)·rights_escalate·nondeterministic,
PMODEL_STUB_SLEEP·PMODEL_STUB_TRACE 는 stub-a 와 같음. 봉인 재발급 시험(A28)용: PMODEL_STUB_CRASH=before_access|after_access
(봉인 확인 앞·뒤에서 끝 코드 75), PMODEL_STUB_DUMP_TOKEN=<파일>(받은 env 토큰을 파일에 — 「쓴 토큰 재사용」 시험, A11 ⑤).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from pmodel_core import access as A
from pmodel_core import keyindex
from pmodel_core import manifest as M
from pmodel_core import partial as P
from pydantic import ValidationError

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks
from .params import EvalParams

SRC_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[4]
OUTPUT_TOKEN = "<output>/"
CRASH_EXIT = 75
ROLES = {"evaluate": ("results", "smoke_results"), "serve": ("bundle", "smoke_bundle")}
MEASURES = ("stub-b.accuracy", "stub-b.accuracy_ci_low", "stub-b.accuracy_ci_high")
EXITS = {
    "param_invalid": 2,
    "input_missing": 2,
    "input_is_sample": 2,
    "rights_action_denied": 2,
    "sealed_access_denied": 2,
    "postcheck_failed": 1,
    "internal_error": 1,
}


class Fail(Exception):
    def __init__(self, error_type: str, message: str) -> None:
        super().__init__(message)
        self.error_type, self.message = error_type, message


def _break() -> str:
    return os.environ.get("PMODEL_STUB_BREAK", "")


def _trace(command: str) -> None:
    p = os.environ.get("PMODEL_STUB_TRACE")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"{TOOL}\t{command}\t{os.getpid()}\n")


def _write_json(path: Path, doc: dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(tmp, path)


def _wilson(k: int, n: int, z: float = 1.959964) -> tuple[float | None, float | None]:
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(c - h, 6), round(c + h, 6)


def _correct(item_id: str) -> bool:
    """결정적 채점 — id 의 sha256 첫 바이트가 4 의 배수가 아니면 정답."""
    return hashlib.sha256(item_id.encode("utf-8")).digest()[0] % 4 != 0


def _items(art: Path) -> list[dict[str, Any]]:
    out = []
    for p in sorted(art.glob("items/part-*.jsonl")):
        out += [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return out


def _run(a: argparse.Namespace, bundle: dict[str, Any], t0: float) -> dict[str, Any]:
    out = Path(a.out).resolve()
    role, type_ = ROLES[a.command]
    try:
        params = EvalParams.model_validate(bundle.get("params") or {})
    except ValidationError as e:
        raise Fail(
            "param_invalid", f"파라미터가 스키마에 맞지 않는다: {e.errors(include_url=False)}"
        ) from e
    suite_dir = out / params.suite.path[len(OUTPUT_TOKEN) :]
    m = M.read_manifest(suite_dir) if suite_dir.is_dir() else None
    if m is None or m.get("content_id") != params.suite.content_id:
        raise Fail(
            "input_missing", f"입력 산출물이 없거나 content_id 가 다르다: {params.suite.path}"
        )
    why = M.sample_input_problem(m, suite_dir, consumer_is_sample=params.limit is not None)
    if why:
        raise Fail("input_is_sample", why)
    rights = {k: (m.get("rights") or {}).get(k, "deny") for k in M.RIGHT_ACTIONS}
    if rights["evaluate"] == "deny":
        raise Fail("rights_action_denied", "입력 문항의 rights.evaluate = deny")
    tier = A.read_tier(suite_dir)
    if os.environ.get("PMODEL_STUB_DUMP_TOKEN"):
        Path(os.environ["PMODEL_STUB_DUMP_TOKEN"]).write_text(
            os.environ.get(A.TOKEN_ENV, ""), encoding="utf-8"
        )
    if os.environ.get("PMODEL_STUB_CRASH") == "before_access":
        os._exit(CRASH_EXIT)
    if a.command == "evaluate" and tier in A.SEALED and _break() != "skip_access":
        try:
            A.verify(
                out,
                os.environ.get(A.TOKEN_ENV),
                tier=tier,
                suite_content_id=params.suite.content_id,
            )
        except A.AccessDenied as e:
            raise Fail("sealed_access_denied", f"봉인 tier {tier} 문항을 열 수 없다: {e}") from e
    if os.environ.get("PMODEL_STUB_CRASH") == "after_access":
        os._exit(CRASH_EXIT)
    if os.environ.get("PMODEL_STUB_SLEEP"):
        time.sleep(float(os.environ["PMODEL_STUB_SLEEP"]))
    p = params.model_dump(mode="json")
    body = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": role,
        "command": a.command,
        "contract_version": CONTRACT_VERSION,
        "params": p,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    parents = [{"role": "suite", "content_id": params.suite.content_id}]
    key = M.derivation_key(
        parents=parents,
        params_hash=M.params_hash(p),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=None,
        engine_versions=None,
        contract_version=CONTRACT_VERSION,
        source_digest=None if _break() == "omit_source_digest" else M.tree_digest([SRC_DIR], ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    name = bundle["outputs"][role]
    hit, _why = keyindex.lookup(out, key, tool=TOOL, name=name)
    if hit is not None and _break() != "nondeterministic":
        return {role: hit.relative_to(out).as_posix(), "cached": {role: True}}

    items = _items(suite_dir)
    if params.limit is not None:
        items = items[: params.limit]
    ids = [it["id"] for it in items]
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    measures: dict[str, Any]
    if a.command == "evaluate":
        rows = [{"id": i, "correct": _correct(i)} for i in ids]
        (w.path / checks.RESULTS_FILE).write_text(
            "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8"
        )
        k = sum(r["correct"] for r in rows)
        lo, hi = _wilson(k, len(rows))
        measures = {
            "stub-b.accuracy": round(k / len(rows), 6) if rows else None,
            "stub-b.accuracy_ci_low": lo,
            "stub-b.accuracy_ci_high": hi,
        }
        post = checks.results_problems(w.path, ids)
    else:
        (w.path / checks.BUNDLE_FILE).write_text(
            json.dumps({"inputs": [params.suite.content_id]}, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        measures = dict.fromkeys(MEASURES)
        post = checks.bundle_problems(w.path, [params.suite.content_id])
    if _break() == "nondeterministic":
        (w.path / "generated_at.txt").write_text(f"{time.time_ns()}\n", encoding="utf-8")
    if post:
        raise Fail("postcheck_failed", "; ".join(post))
    M.write_resolved_config(w.path, body=body)
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(measures, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths={"output_dir": {"path": str(out), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {a.command} -c {M.RESOLVED_CONFIG_NAME}",
    )
    if _break() == "rights_escalate":
        rights = dict.fromkeys(rights, "allow")
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": type_,
            "provenance_class": "derived",
            "parents": parents,
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(p),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": rights,
            "measures": M.MEASURES_NAME,
        }
    )
    keyindex.record(out, key, final)
    if not P.cleanup(
        out, key
    ):  # 성공 뒤 정리(§5.4) — stub-b 는 부분 산출물을 만들지 않아 보통 할 일이 없음
        print(f"{TOOL}: 경고 — 부분 산출물을 지우지 못함(산출물은 완성)", file=sys.stderr)
    return {role: final.relative_to(out).as_posix(), "cached": {role: False}}


def main(argv: list[str] | None = None) -> int:
    t0 = time.monotonic()
    ap = argparse.ArgumentParser(prog="pmodel_stub_b")
    ap.add_argument("command", choices=sorted(ROLES))
    ap.add_argument("--params", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--corpus-dir")
    ap.add_argument("--precheck-only", action="store_true")
    a = ap.parse_args(argv)
    _trace(a.command)
    bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    raw = bundle.get("params") or {}
    sample = raw.get("limit") is not None or raw.get("sample") is not None
    run_dir = Path(a.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    status_path = run_dir / ("status.sample.json" if sample else "status.json")
    if (
        a.precheck_only
    ):  # precheck 규약(spine.md §5.4): status.json 을 쓰지 않음, 봉인 토큰을 확인·소비하지 않음
        try:
            params = EvalParams.model_validate(raw)
        except ValidationError as e:
            print(e, file=sys.stderr)
            return 2
        suite_dir = Path(a.out).resolve() / params.suite.path[len(OUTPUT_TOKEN) :]
        if not suite_dir.is_dir() or M.read_manifest(suite_dir) is None:
            print(
                f"{TOOL}: input_missing: 입력 산출물이 없다: {params.suite.path}", file=sys.stderr
            )
            return 2
        if A.read_tier(suite_dir) in A.SEALED:
            print(
                f"{TOOL}: 알림 — 봉인 문항({A.read_tier(suite_dir)}) 확인은 실제 실행 때 한다(시작 전 검사는 토큰을 쓰지 않음)"
            )
        return 0
    try:
        res = _run(a, bundle, t0)
        _write_json(
            status_path,
            {
                "state": "completed",
                "error_type": None,
                "exit_code": 0,
                **res,
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        return 0
    except Fail as e:
        code = EXITS[e.error_type]
        _write_json(
            status_path,
            {
                "state": "failed",
                "error_type": e.error_type,
                "exit_code": code,
                "message": e.message,
                "failures": [
                    {
                        "item": e.error_type,
                        "error": e.error_type,
                        "message": e.message,
                        "recovery": "tool.toml [errors]",
                    }
                ],
                "cached": {},
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        print(f"{TOOL}: {e.error_type}: {e.message}", file=sys.stderr)
        return code
    except Exception as e:  # noqa: BLE001
        _write_json(
            status_path,
            {
                "state": "failed",
                "error_type": "internal_error",
                "exit_code": 1,
                "message": str(e),
                "traceback": traceback.format_exc(),
                "cached": {},
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        traceback.print_exc()
        return 1
