# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail); 명령 줄 출력
"""ckpt 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1).

    python -m pmodel_ckpt import --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_ckpt postcheck <산출물 디렉터리>        # 개발용: 완성된 산출물 단독 재검사
    python -m pmodel_ckpt toolspec [--check|--write]          # 개발용: [parameters] 생성·대조, errors·measures 사본 대조

params.json = spine 꾸러미 `{bundle_version, params, origin, recipe, outputs{역할: 이름}, stage, run_id}`(도구 단독 실행도 같은 꼴).
산출: tokenizer(tokenizer_line) → checkpoint(checkpoint_hf, parent = 같은 실행의 tokenizer). 둘 다 rights = 행위 10개 allow(공통 §A9).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks
from . import toolspec as TS
from ._vendor import keyindex
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .runtime import ALL_ALLOW, Fail, peak_rss_mb, run_context_paths, write_json, write_json_atomic

DEFAULT_OUTPUTS = {"tokenizer": "tokenizer", "checkpoint": "checkpoint"}
TYPES = {"tokenizer": "tokenizer_line", "checkpoint": "checkpoint_hf"}


def _status(run_dir: Path, doc: dict[str, Any]) -> None:
    write_json_atomic(run_dir / "status.json", doc)


def _failure_doc(failures: list[Any], t0: float) -> dict[str, Any]:
    first = failures[0]
    return {
        "state": "failed",
        "error_type": first.error,
        "exit_code": exit_code(first.error),
        "message": first.message,
        "failures": [
            {"item": f.item, "error": f.error, "message": f.message, "recovery": recovery(f.error)}
            for f in failures
        ],
        "cached": {},
        "seconds": round(time.monotonic() - t0, 3),
    }


def _write_common(
    art: Path,
    body: dict[str, Any],
    measures: dict[str, Any],
    bundle: dict[str, Any],
    argv: list[str],
    out: Path,
    params_ignored: dict[str, Any],
) -> None:
    M.write_resolved_config(art, body=body)
    write_json(art / M.MEASURES_NAME, measures)
    M.write_run_context(
        art,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=(
            f"pmodel tool {TOOL} {checks.COMMAND} -c {M.RESOLVED_CONFIG_NAME}"
            if body["role"] == "checkpoint"
            else f"pmodel tool {TOOL} {checks.COMMAND} -c <같은 실행의 checkpoint 산출물>/{M.RESOLVED_CONFIG_NAME}"
            " — 이 산출물은 checkpoint 산출물의 resolved_config 로 함께 다시 만듭니다(본문은 model.tokenizer 만, CK-02)"
        ),
        params_ignored=params_ignored,
    )
    write_json(art / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)


def _commit(
    w: M.ArtifactWriter,
    *,
    role: str,
    key: str,
    body: dict[str, Any],
    parents: list[dict[str, str]],
    line: str,
    engine_versions: dict[str, str],
) -> Path:
    return w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": key,
            "name": w.name,
            "type": TYPES[role],
            "provenance_class": "derived",
            "parents": parents,
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": checks.ENGINE,
                "engine_versions": engine_versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": line,
            "chat_line": None,
            "rights": dict(ALL_ALLOW),
            "measures": M.MEASURES_NAME,
        }
    )


def _copy_tokenizer(dst: Path, cache_files: dict[str, Path], audit: dict[str, Any]) -> None:
    (dst / "tokenizer").mkdir(parents=True, exist_ok=True)
    for name, src in sorted(cache_files.items()):
        (dst / "tokenizer" / name).write_bytes(src.read_bytes())
    write_json(dst / "tokenizer-audit.json", audit)


def run_import(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    names = {**DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}
    plan = checks.precheck(bundle.get("params") or {}, out, names=names)
    if plan.failures:
        raise _PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and plan.audit is not None
    audit, line, ev = plan.audit, plan.audit["line"], plan.engine_versions
    ignored = {k: getattr(p, k) for k in checks.CACHE_IGNORE}
    from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

    result: dict[str, Any] = {"cached": {}}
    if (
        "tokenizer" in plan.hits and "checkpoint" in plan.hits
    ):  # 둘 다 같은 derivation_key 의 완성본이 있음 — 재사용
        return {
            "tokenizer": plan.hits["tokenizer"].relative_to(out).as_posix(),
            "checkpoint": plan.hits["checkpoint"].relative_to(out).as_posix(),
            "cached": {"tokenizer": True, "checkpoint": True},
        }
    measures: dict[str, Any] = dict.fromkeys(checks.MEASURES)
    measures["ckpt.vocab_size"] = audit["vocab_size"]
    measures["ckpt.tokenizer_line"] = line
    model = hf.build_random(
        p.model.arch,
        p.model.dims,
        vocab_size=audit["vocab_size"],
        eos_id=audit["eos_id"],
        seed=p.model.init_seed,
    )
    c = hf.counts(model)
    measures["ckpt.params"] = c["params"]
    measures["ckpt.embedding_share"] = (
        round(c["embedding"] / c["params"], 4) if c["embedding"] else None
    )

    def finish_measures() -> dict[str, Any]:
        measures["ckpt.wall_seconds"] = round(time.monotonic() - t0, 3)
        measures["ckpt.peak_rss_mb"] = peak_rss_mb()
        return dict(measures)

    # ── tokenizer ──
    if "tokenizer" in plan.hits:
        tok_dir = plan.hits["tokenizer"]
        result["cached"]["tokenizer"] = True
    else:
        body = checks.resolved_body(p, "tokenizer", {})
        w = M.ArtifactWriter(out, tool=TOOL, name=names["tokenizer"])
        _copy_tokenizer(w.path, plan.cache_files, audit)
        _write_common(w.path, body, finish_measures(), bundle, argv, out, ignored)
        probs = checks.postcheck(w.path, "tokenizer", manifest_line=line, params=p)
        if probs:
            raise Fail("postcheck_failed", "; ".join(probs), item="postcheck.tokenizer")
        tok_dir = _commit(
            w,
            role="tokenizer",
            key=plan.keys["tokenizer"],
            body=body,
            parents=[],
            line=line,
            engine_versions=ev,
        )
        keyindex.record(out, plan.keys["tokenizer"], tok_dir)
        result["cached"]["tokenizer"] = False
    result["tokenizer"] = tok_dir.relative_to(out).as_posix()
    tok_cid = M.read_manifest(tok_dir)["content_id"]

    # ── checkpoint ──
    key = plan.keys.get("checkpoint") or checks.derivation_key(
        p, "checkpoint", parents_in_run={"tokenizer": tok_cid}, line=line, engine_versions=ev
    )
    hit = plan.hits.get("checkpoint")
    if hit is None:
        hit, _why = keyindex.lookup(out, key, tool=TOOL, name=names["checkpoint"])
        if hit is not None and M.verify_dir(hit):
            raise Fail(
                "artifact_check_failed",
                f"재사용하려던 checkpoint 완성본이 manifest 와 다릅니다: {hit}",
            )
    if hit is not None:
        result["cached"]["checkpoint"] = True
        result["checkpoint"] = hit.relative_to(out).as_posix()
        return result
    body = checks.resolved_body(p, "checkpoint", {"tokenizer": tok_cid})
    w = M.ArtifactWriter(out, tool=TOOL, name=names["checkpoint"])
    hf.save_bf16(model, w.path / "model")
    del model
    _copy_tokenizer(w.path, plan.cache_files, audit)
    write_json(
        w.path / "checkpoint.json",
        {
            "format": "hf",
            "arch": p.model.arch,
            "model_family": p.model.family,
            "params": c["params"],
            "dtype": "bf16",
            "init": {"mode": "random", "seed": p.model.init_seed},
            "tokenizer_line": line,
            "step": 0,
            "tokens_seen": 0,
        },
    )
    _write_common(w.path, body, finish_measures(), bundle, argv, out, ignored)
    probs = checks.postcheck(w.path, "checkpoint", manifest_line=line, params=p)
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck.checkpoint")
    final = _commit(
        w,
        role="checkpoint",
        key=key,
        body=body,
        parents=[{"role": "tokenizer", "content_id": tok_cid}],
        line=line,
        engine_versions=ev,
    )
    keyindex.record(out, key, final)
    result["cached"]["checkpoint"] = False
    result["checkpoint"] = final.relative_to(out).as_posix()
    return result


class _PrecheckFailed(Exception):
    def __init__(self, failures: list[Any]) -> None:
        super().__init__(failures[0].message)
        self.failures = failures


def cmd_import(a: argparse.Namespace, argv: list[str]) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    run_dir = Path(a.run_dir)
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 파일을 읽지 못함 — {e}", file=sys.stderr)
        return 2
    if a.precheck_only:
        plan = checks.precheck(
            bundle.get("params") or {},
            out,
            names={**DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})},
        )
        for n in plan.notes:
            print(f"{TOOL}: 알림 — {n}")
        for f in plan.failures:
            print(
                f"{TOOL}: {f.item}: {f.error}: {f.message}\n  다음: {recovery(f.error)}",
                file=sys.stderr,
            )
        if not plan.failures:
            print(f"{TOOL}: 시작 전 검사 통과 — 같은 명령을 --precheck-only 없이 돌립니다")
        if plan.failures:  # 사전 점검 실패만 기록(공통 §A1, D2-0194 ⑦ — spine 이 오류 종류로 화면을 분류, 완료 판정에는 안 씀)
            f0 = plan.failures[0]
            write_json_atomic(
                Path(a.run_dir) / "precheck.json",
                {
                    "error_type": f0.error,
                    "exit_code": exit_code(f0.error),
                    "failures": [
                        {
                            "item": f.item,
                            "error": f.error,
                            "message": f.message,
                            "recovery": recovery(f.error),
                        }
                        for f in plan.failures
                    ],
                },
            )
            return exit_code(f0.error)
        return 0
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        res = run_import(bundle, out, argv, t0)
        _status(
            run_dir,
            {
                "state": "completed",
                "error_type": None,
                "exit_code": 0,
                **res,
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        print(f"{TOOL}: 끝 — tokenizer {res['tokenizer']} · checkpoint {res['checkpoint']}")
        return 0
    except _PrecheckFailed as e:
        _status(run_dir, _failure_doc(e.failures, t0))
        for f in e.failures:
            print(f"{TOOL}: {f.item}: {f.error}: {f.message}", file=sys.stderr)
        return exit_code(e.failures[0].error)
    except Fail as e:
        _status(run_dir, _failure_doc([checks.Finding(e.item, e.error_type, e.message)], t0))
        print(f"{TOOL}: {e.error_type}: {e.message}", file=sys.stderr)
        return exit_code(e.error_type)
    except Exception as e:  # noqa: BLE001 — 분류 안 된 실패도 status 에 남김
        doc = _failure_doc(
            [checks.Finding("internal", "internal_error", f"{type(e).__name__}: {e}")], t0
        )
        doc["traceback"] = traceback.format_exc()
        _status(run_dir, doc)
        traceback.print_exc()
        return 1


def cmd_postcheck(a: argparse.Namespace) -> int:
    probs = checks.postcheck(Path(a.artifact))
    for pr in probs:
        print(pr)
    print(
        f"{TOOL}: postcheck {'실패 ' + str(len(probs)) + '건' if probs else '통과'}: {a.artifact}"
    )
    return exit_code("artifact_check_failed") if probs else 0


def cmd_toolspec(a: argparse.Namespace) -> int:
    if a.write:
        TS.write_parameters()
        TS.sync_copies()
    diffs = TS.compare() + TS.copies_diff()
    for d in diffs:
        print(d)
    print(f"{TOOL}: toolspec {'차이 ' + str(len(diffs)) + '건' if diffs else '일치'}")
    return 1 if diffs else 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(
        prog="pmodel_ckpt", description="ckpt — 체크포인트 가져오기(docs/tools/ckpt.md)"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser(
        "import", help="등록부 항목 하나 → tokenizer_line + checkpoint_hf(판 1: 무작위 초기화)"
    )
    r.add_argument("--params", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--run-dir", required=True)
    r.add_argument("--corpus-dir")
    r.add_argument("--precheck-only", action="store_true")
    pc = sub.add_parser("postcheck", help="완성된 산출물 하나를 다시 전수 검사")
    pc.add_argument("artifact")
    ts = sub.add_parser("toolspec", help="ImportParams → tool.toml [parameters] 생성·대조")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "import":
        return cmd_import(a, argv)
    if a.cmd == "postcheck":
        return cmd_postcheck(a)
    return cmd_toolspec(a)
