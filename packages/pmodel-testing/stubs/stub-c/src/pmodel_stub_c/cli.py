# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 계약·fixture 예외 이름·명령 줄 출력·모듈 한 글자 별칭(M·P·A·R)
"""stub-c(stub-a 사본 + SC 손잡이: PMODEL_STUB_FAIL="이름=메시지;…"·PMODEL_STUB_EXTRAP_WALL=<초>·PMODEL_STUB_NO_MEANING=1·PMODEL_STUB_NO_PRECHECK_JSON=1; 사전 점검 실패는 precheck.json) 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4 「도구 실행 규약」).

    python -m pmodel_stub_c make --params <attempt>/params.json --out <output_dir> --run-dir <run_dir>
                                 [--corpus-dir <corpus_dir>] [--precheck-only]

원천 파일 하나 = 청크 하나를 `pmodel_core.partial.Partial` 로 처리하고(재개), 끝에 `ArtifactWriter` → `keyindex.record`.
시험 손잡이는 env 로만(정체성 밖): PMODEL_STUB_CRASH_AFTER=<k>(이번 실행에서 k 청크 뒤 끝 코드 75), PMODEL_STUB_SLEEP=<초>
(시작 전 잠듦), PMODEL_STUB_BREAK=<이름>(nondeterministic·omit_source_digest·rights_escalate·open_socket),
PMODEL_STUB_TRACE=<파일>(띄워질 때마다 한 줄 — 하위 프로세스 수를 세는 시험용, 이 fixture 가 더한 손잡이),
PMODEL_STUB_DUMP_ENV=<파일>·PMODEL_STUB_DUMP_ENV_KEYS=<키,…>(받은 env 의 그 키들을 파일로 — 오프라인 env 주입 시험).
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import resource
import socket
import sys
import time
import traceback
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pmodel_core import keyindex
from pmodel_core import manifest as M
from pmodel_core import partial as P
from pydantic import ValidationError

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks
from .params import MakeParams

SRC_DIR = Path(__file__).resolve().parents[1]  # <root>/tools/stub-c/src
ROOT = Path(__file__).resolve().parents[4]  # <root>
ROLE = "items"
TYPE = "smoke_items"
MEASURES = (
    "stub-c.items",
    "stub-c.score",
    "stub-c.score_ci_low",
    "stub-c.score_ci_high",
    "stub-c.wall_seconds",
    "stub-c.peak_rss_mb",
    "stub-c.extrapolated_full",
)
EXITS = {
    "param_invalid": 2,
    "input_missing": 2,
    "rights_store_denied": 2,
    "network_blocked": 2,
    "full_run_not_approved": 2,
    "disk_full": 2,
    "bad_data": 1,
    "postcheck_failed": 1,
    "internal_error": 1,
}
CRASH_EXIT = 75


class Fail(Exception):
    def __init__(
        self, error_type: str, message: str, failures: list[dict[str, Any]] | None = None
    ) -> None:
        super().__init__(message)
        self.error_type, self.message, self.failures = error_type, message, failures or []


def _break() -> str:
    return os.environ.get("PMODEL_STUB_BREAK", "")


def _trace(command: str) -> None:
    p = os.environ.get("PMODEL_STUB_TRACE")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"{TOOL}\t{command}\t{os.getpid()}\n")
    d = os.environ.get(
        "PMODEL_STUB_DUMP_ENV"
    )  # 시험 손잡이: 받은 env 중 PMODEL_STUB_DUMP_ENV_KEYS 의 키만 파일로(오프라인 env 주입 확인)
    if d:
        keys = [k for k in os.environ.get("PMODEL_STUB_DUMP_ENV_KEYS", "").split(",") if k]
        Path(d).write_text(
            json.dumps({k: os.environ.get(k) for k in keys}, sort_keys=True), encoding="utf-8"
        )


def _write_json(path: Path, doc: dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(tmp, path)


def _rss_mb() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)


def _try_network() -> None:
    """open_socket 음성 대조: 연결을 시도한다. 시험 차단(pmodel-netblock)에 막히면 실패, 보통 연결 오류(거부)는 차단이 없었다는 뜻."""
    try:
        socket.create_connection(("127.0.0.1", 9), timeout=1).close()
    except OSError as e:
        if str(e).startswith("pmodel-netblock:"):
            raise Fail("network_blocked", f"네트워크 연결이 막힘: {e}") from e


def _injected() -> list[dict[str, Any]]:
    out = []
    for part in filter(None, os.environ.get("PMODEL_STUB_FAIL", "").split(";")):
        name, _, msg = part.partition("=")
        out.append(
            {
                "item": "inputs.globs_resolve",
                "error": name,
                "message": msg or f"{name} 주입",
                "recovery": "tool.toml [errors]",
            }
        )
    return out


def _records(path: Path, rel: str) -> list[dict[str, Any]]:
    """원천 한 줄 = 문항 하나. span 둘(코드포인트): 첫 공백 앞까지(start 0)·마지막 공백 뒤 끝 낱말(start ≠ 0 —
    앞에 한글·이모지·전각 문자가 있어 바이트·UTF-16 단위와 갈림, A19)."""
    stem = Path(rel).stem
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = unicodedata.normalize("NFC", line.rstrip("\n"))
        if not text.strip():
            continue
        end = text.find(" ")
        end = len(text) if end < 0 else end
        spans = [{"start": 0, "end": end, "text": text[:end]}]
        last = text.rfind(" ") + 1
        if 0 < last < len(text):
            spans.append({"start": last, "end": len(text), "text": text[last:]})
        out.append({"id": f"{stem}-{i:03d}", "text": text, "spans": spans})
    return out


def _choose(files: list[Path], sample: dict[str, Any] | None) -> list[Path]:
    if not sample:
        return files
    n = sample["files"] if "files" in sample else max(1, math.ceil(sample["fraction"] * len(files)))
    return files[:n]


def _inventory(corpus: Path, files: list[Path]) -> dict[str, Any]:
    rows = sorted(
        (unicodedata.normalize("NFC", f.relative_to(corpus).as_posix()), f.stat().st_size)
        for f in files
    )
    digest = hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()
    return {
        "digest": M.KEY_PREFIX + digest,
        "files": len(rows),
        "bytes": sum(s for _, s in rows),
        "sidecars": [],
    }


def _make(a: argparse.Namespace, bundle: dict[str, Any], t0: float) -> dict[str, Any]:
    out = Path(a.out).resolve()
    try:
        params = MakeParams.model_validate(bundle.get("params") or {})
    except ValidationError as e:
        raise Fail(
            "param_invalid", f"파라미터가 스키마에 맞지 않는다: {e.errors(include_url=False)}"
        ) from e
    if os.environ.get("PMODEL_STUB_SLEEP"):
        time.sleep(
            float(os.environ["PMODEL_STUB_SLEEP"])
        )  # 사전 점검에서도 잠듦(SC-09: 사전 점검은 외삽 알림을 내지 않음)
    corpus = a.corpus_dir or os.environ.get("PMODEL_CORPUS")
    corpus = Path(corpus).resolve() if corpus else None
    pre = checks.precheck(params, corpus_dir=corpus)
    probs = [
        {
            "item": k,
            "error": "input_missing" if k.startswith("inputs") else "rights_store_denied",
            "message": m,
            "recovery": "tool.toml [errors]",
        }
        for k, ms in pre.items()
        for m in ms
    ]
    inj = _injected()
    if inj:  # 시험 손잡이 PMODEL_STUB_FAIL="이름=메시지;이름=메시지" — 도구가 쓴 실패 항목을 그대로 만든다(SC-01~03)
        probs = inj
    if (
        a.precheck_only
    ):  # 실패면 <run_dir>/precheck.json(§A1), 끝 코드 2(환경 범주 3 은 spine 이 갈래로 정함)
        if probs and not os.environ.get(
            "PMODEL_STUB_NO_PRECHECK_JSON"
        ):  # 손잡이: 기록을 남기지 않는 도구(SC-02 음성 대조)
            _write_json(
                Path(a.run_dir) / "precheck.json",
                {
                    "error_type": probs[0]["error"],
                    "failures": probs,
                    "message": probs[0]["message"],
                },
            )
        print(json.dumps({"precheck": pre}, ensure_ascii=False))
        raise SystemExit(2 if probs else 0)
    if probs:
        raise Fail(probs[0]["error"], probs[0]["message"], probs)
    if _break() == "open_socket":
        _try_network()
    assert corpus is not None
    all_files = sorted(
        {Path(p).resolve() for g in params.inputs for p in glob.glob(str(corpus / g))}
    )
    files = _choose(all_files, params.sample)
    p = params.model_dump(mode="json")
    approval = p.pop(
        "full_run_approval", None
    )  # cache_ignore — 본문·params_hash 밖, run_context.params_ignored 에만
    body: dict[str, Any] = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": "make",
        "contract_version": CONTRACT_VERSION,
        "params": p,
        "params_hash_excludes": ["full_run_approval"],
        "parents_in_run": {},
        "source_inventory": _inventory(corpus, files),
    }
    if bundle.get("source_review") is not None:
        body["source_review"] = bundle["source_review"]
    key = M.derivation_key(
        parents=[],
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
    name = bundle["outputs"][ROLE]
    hit, _why = keyindex.lookup(out, key, tool=TOOL, name=name)
    if hit is not None and _break() != "nondeterministic":
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}

    part = P.Partial(out, key, "make")
    crash_after = int(os.environ.get("PMODEL_STUB_CRASH_AFTER") or 0)
    records: list[dict[str, Any]] = []
    fresh = 0
    for f in files:
        rel = f.relative_to(corpus).as_posix()
        cname = "chunk-" + hashlib.sha256(rel.encode()).hexdigest()[:16] + ".jsonl"
        sig = M.KEY_PREFIX + hashlib.sha256(f"{rel}\0{M.file_sha256(f)}".encode()).hexdigest()
        got = part.done(cname, sig)
        if got is not None:
            records += [
                json.loads(x)
                for x in (part.dir / cname).read_text(encoding="utf-8").splitlines()
                if x
            ]
            continue
        part.claim(cname, sig)
        recs = _records(f, rel)
        data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in recs)
        tmp = part.dir / (cname + ".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, part.dir / cname)
        part.complete(cname, sig, {"records": len(recs)}, [cname])
        records += recs
        fresh += 1
        if crash_after and fresh >= crash_after:
            sys.stdout.flush()
            os._exit(CRASH_EXIT)
    records.sort(key=lambda r: r["id"])
    if params.limit is not None:
        records = records[: params.limit]

    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    (w.path / checks.SHARD_DIR).mkdir()
    (w.path / checks.SHARD_DIR / "part-00000.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records),
        encoding="utf-8",
    )
    if params.access_tier is not None:
        (w.path / checks.ACCESS_FILE).write_text(
            json.dumps({"tier": params.access_tier}, sort_keys=True) + "\n", encoding="utf-8"
        )
    if _break() == "nondeterministic":
        (w.path / "generated_at.txt").write_text(
            datetime.now(UTC).isoformat() + f" {time.time_ns()}\n", encoding="utf-8"
        )
    M.write_resolved_config(w.path, body=body)
    wall = round(time.monotonic() - t0, 3)
    ci = params.score_ci or [None, None]
    measures = {
        "stub-c.items": len(records),
        "stub-c.score": params.score,
        "stub-c.score_ci_low": ci[0],
        "stub-c.score_ci_high": ci[1],
        "stub-c.wall_seconds": wall,
        "stub-c.peak_rss_mb": _rss_mb(),
        "stub-c.extrapolated_full": (
            {
                "wall_seconds": float(os.environ["PMODEL_STUB_EXTRAP_WALL"])
                if os.environ.get("PMODEL_STUB_EXTRAP_WALL")
                else round(wall * len(all_files) / max(1, len(files)), 3),
                "peak_rss_mb": _rss_mb(),
                "basis": {
                    "by": "파일",
                    "ratio": round(len(all_files) / max(1, len(files)), 3),
                    "inherited": False,
                },
                "fixed_seconds": 0.5,
            }
            if params.sample or params.limit
            else None
        ),
    }
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(measures, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    paths = {
        "output_dir": {"path": str(out), "origin": "인자"},
        "corpus_dir": {"path": str(corpus), "origin": "인자"},
    }
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=paths,
        re_run=f"pmodel tool {TOOL} make -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={"full_run_approval": approval} if approval is not None else None,
    )
    if not os.environ.get("PMODEL_STUB_NO_MEANING"):  # SC-12: 뜻 파일이 없으면 spine 은 이름만 보임
        (w.path / "logs" / "measures_meaning.json").write_text(
            json.dumps(
                {n: f"뜻 글: {n} 의 시험용 설명" for n in MEASURES},
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
    post = checks.postcheck(w.path, measure_names=list(MEASURES))
    bad = [
        {"item": k, "error": "postcheck_failed", "message": m, "recovery": "도구 결함"}
        for k, ms in post.items()
        for m in ms
    ]
    if bad:
        raise Fail("postcheck_failed", bad[0]["message"], bad)
    rights = params.rights.model_dump()
    if _break() == "rights_escalate":
        rights = dict.fromkeys(rights, "allow")
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": P.resumed_from(part),
            "derivation_key": key,
            "name": name,
            "type": TYPE,
            "provenance_class": "synthetic",
            "parents": [],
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
    ):  # 성공 뒤 자기 부분 산출물 정리(spine.md §5.4 쓰기 규약 「정리」) — 실패는 경고만
        print(
            f"{TOOL}: 경고 — 부분 산출물 _partial/{key.split(':')[-1]}/ 를 지우지 못함(산출물은 완성)",
            file=sys.stderr,
        )
    print(
        f"chunks_processed={fresh} chunks_skipped={len(part.resumed)} chunks_total={len(files)}",
        flush=True,
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def main(argv: list[str] | None = None) -> int:
    t0 = time.monotonic()
    ap = argparse.ArgumentParser(prog="pmodel_stub_c")
    ap.add_argument("command", choices=["make"])
    ap.add_argument("--params", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--corpus-dir")
    ap.add_argument("--precheck-only", action="store_true")
    a = ap.parse_args(argv)
    _trace(a.command)
    bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    raw = bundle.get("params") or {}
    sample = raw.get("sample") is not None or raw.get("limit") is not None
    run_dir = Path(a.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    status_path = run_dir / ("status.sample.json" if sample else "status.json")
    try:
        res = _make(a, bundle, t0)
        doc = {
            "state": "completed",
            "error_type": None,
            "exit_code": 0,
            **res,
            "seconds": round(time.monotonic() - t0, 3),
        }
        _write_json(status_path, doc)
        return 0
    except Fail as e:
        code = EXITS.get(e.error_type, 1)
        _write_json(
            status_path,
            {
                "state": "failed",
                "error_type": e.error_type,
                "exit_code": code,
                "message": e.message,
                "failures": e.failures,
                "cached": {},
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        print(f"{TOOL}: {e.error_type}: {e.message}", file=sys.stderr)
        return code
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 — 분류 안 된 예외는 internal_error 로 status 에 남긴다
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
