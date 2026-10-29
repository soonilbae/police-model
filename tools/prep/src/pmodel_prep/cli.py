# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 명령 줄 도구(사람용 진행 줄·오류 줄)
"""prep 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1).

    python -m pmodel_prep clean --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_prep postcheck <산출물 디렉터리>          # 개발용 — 기존 산출물 단독 재검사
    python -m pmodel_prep toolspec [--check|--write|--sync-copies]

끝 코드: 0 성공, 1 실행·postcheck 실패, 2 시작 전 검사·입력·설정 실패(tool.toml [errors]).
시험용 손잡이(env, 산출물 정체성 밖 — 공통 §A6): PMODEL_PREP_BREAK=crash_after_shards:<n>(새로 쓴 샤드 n 개 뒤 끝 코드 75 로
죽음 — 재개 시험). 켜진 실행은 measure prep.test_knobs 에 적고 캐시 재사용·키 포인터를 쓰지 않음(spine S6 가 승격·하류 해석 거부).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import shutil
import sys
import time
import traceback
import unicodedata
from pathlib import Path
from typing import Any

import zstandard

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, extrap, rules
from . import artifacts as A
from . import partial as P
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import ERRORS, exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, CleanParams
from .shards import write_jsonl_zst

SRC_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[3]
DOCS_PER_SHARD = 10_000  # 샤드 경계 상수(문서 순서 + 이 값만 — 워커 수와 무관, types 공통 규약)
STAGE = "clean"
CRASH_EXIT = 75
BREAK_ENV = "PMODEL_PREP_BREAK"


def test_knobs() -> dict[str, str] | None:
    """시험 손잡이 env 를 읽는 유일한 자리(공통 §A6) — 꺼져 있으면 None."""
    v = os.environ.get(BREAK_ENV)
    return {BREAK_ENV: v} if v else None


def _crash_after(knobs: dict[str, str] | None) -> int:
    v = (knobs or {}).get(BREAK_ENV, "")
    return int(v.split(":", 1)[1]) if v.startswith("crash_after_shards:") else 0


class Fail(Exception):
    def __init__(
        self, error_type: str, message: str, failures: list[dict[str, str]] | None = None
    ) -> None:
        super().__init__(message)
        self.error_type, self.message = error_type, message
        self.failures = failures or [{"item": error_type, "error": error_type, "message": message}]


def _write_json(path: Path, doc: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(tmp, path)


def _peak_rss_mb() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def engine_versions() -> dict[str, str]:
    """결과를 정하는 라이브러리 판 — 유니코드 표(NFC·east_asian_width·범주)와 zstd."""
    return {"unicodedata": unicodedata.unidata_version, "zstandard": zstandard.__version__}


def body_and_key(params: CleanParams) -> tuple[dict[str, Any], str]:
    p = params.model_dump(mode="json")
    for k in CACHE_IGNORE:
        p.pop(k, None)
    body = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": checks.ROLE,
        "command": STAGE,
        "contract_version": CONTRACT_VERSION,
        "params": p,
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": {},
    }
    key = M.derivation_key(
        parents=parents_of(params),
        params_hash=M.params_hash(p),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine="builtin",
        engine_versions=engine_versions(),
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    return body, key


def parents_of(params: CleanParams) -> list[dict[str, str]]:
    return [
        {"role": "text", "content_id": params.text.content_id},
        {"role": "registry", "content_id": params.registry.content_id},
    ]


def _sig(key: str, idx: int, ids: list[str]) -> str:
    return (
        "sha256:"
        + hashlib.sha256(f"{key}\n{idx}\n".encode() + "\n".join(ids).encode("utf-8")).hexdigest()
    )


def _measures(
    tot: dict[str, Any],
    *,
    n_out: int,
    n_units: int,
    sample: dict[str, Any] | None,
    wall: float,
    rss: float,
    knobs: dict[str, str] | None,
) -> dict[str, Any]:
    led = {"in": tot["docs_in"], "out": n_out, "dropped": {}}
    meas = {
        "prep.docs": {"in": tot["docs_in"], "out": n_out, "excluded": tot["excluded"]},
        "prep.box_tables": {
            "candidates": tot["candidates"],
            "normalized": tot["normalized"],
            "kept": tot["kept"],
        },
        "prep.pii": {**tot["masked"], "protected": tot["protected"]},
        "prep.labels": {
            "relevance_tier": tot["relevance_tier"],
            "quality_bucket": tot["quality_bucket"],
        },
        "prep.split_aware": {
            "registry_units": n_units,
            "docs_in_registry": tot["docs_in_registry"],
            "stats_used": False,
            "dedup_used": False,
        },
        "prep.chars": {"in": tot["chars_in"], "out": tot["chars_out"]},
        "prep.ledger": {**led, "by_input": {"text": dict(led)}},
        "prep.sample": sample,
        "prep.extrapolated_full": None,
        "prep.wall_seconds": round(wall, 3),
        "prep.peak_rss_mb": rss,
        "prep.test_knobs": knobs,
    }
    assert set(meas) == set(MEASURES_MEANING["names"])
    return meas


def _precheck_fail(findings: list[checks.Finding]) -> Fail:
    first = findings[0].error
    msg = "; ".join(f"[{x.item}] {x.message}" for x in findings[:8])
    return Fail(
        first,
        msg,
        [
            {"item": x.item, "error": x.error, "message": x.message, "recovery": recovery(x.error)}
            for x in findings
        ],
    )


def run_clean(bundle: dict[str, Any], out: Path, t0: float) -> dict[str, Any]:
    base_rss = extrap.rss_now_mb()  # 입력을 읽기 전(파이썬·의존 import 몫 — 공통 §A3 base_rss_mb)
    raw = dict(bundle.get("params") or {})
    name = (bundle.get("outputs") or {}).get(checks.ROLE)
    if not isinstance(name, str) or not name:
        raise Fail(
            "param_invalid",
            "params 꾸러미에 outputs.clean(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
        )

    def key_of(ctx: checks.Ctx) -> tuple[str, dict[str, Any]]:
        b, k = body_and_key(ctx.params)  # type: ignore[arg-type]
        return k, b

    key_of.name = name  # type: ignore[attr-defined]
    findings, ctx = checks.precheck(raw, out, key_of=key_of)
    if findings:
        raise _precheck_fail(findings)
    assert (
        ctx.params is not None
        and ctx.text_dir is not None
        and ctx.key is not None
        and ctx.body is not None
    )
    params, key, body = ctx.params, ctx.key, ctx.body
    knobs = test_knobs()
    if ctx.hit is not None and knobs is None:
        K.record(out, key, ctx.hit)
        return {checks.ROLE: ctx.hit.relative_to(out).as_posix(), "cached": {checks.ROLE: True}}
    t_r2 = (
        time.monotonic()
    )  # R2 — 입력 문서를 전부 읽어 표본 단위를 고름(외삽 고정 몫, prep.md §16)
    docs, sample = checks.selected_inputs(ctx.text_dir, params, ctx.reg_units, ctx.reg_is_sample)
    r2_seconds, fixed_rss = (
        time.monotonic() - t_r2,
        extrap.rss_now_mb(),
    )  # 문서 목록이 메모리에 든 직후
    reg_doc_ids = {u["doc_id"] for u in ctx.reg_units}
    part = P.Partial(out, key, STAGE)
    crash_after = _crash_after(knobs)
    written = 0
    parts: list[dict[str, Any]] = []
    shard_names: list[str] = []
    convert = params.box_tables == "normalize_to_gfm"
    for idx in range(0, max(1, -(-len(docs) // DOCS_PER_SHARD))):
        chunk = docs[idx * DOCS_PER_SHARD : (idx + 1) * DOCS_PER_SHARD]
        if not chunk:
            break
        fname = f"shard_{idx:06d}.jsonl.zst"
        rname = f"shard_{idx:06d}"
        sig = _sig(key, idx, [d["id"] for d in chunk])
        r = part.done(rname, sig)
        if r is not None:
            parts.append(r["totals"])
            shard_names.append(fname)
            continue
        part.claim(rname, sig)
        tot = rules.empty_totals()
        recs = []
        for d in chunk:
            rec, st = rules.clean_doc(
                d, pii_mask=params.pii_mask, pii_keep=params.pii_keep, box_convert=convert
            )
            rules.add_stats(tot, st, in_registry=d["id"] in reg_doc_ids)
            recs.append(rec)
        write_jsonl_zst(part.dir / fname, recs)
        part.complete(rname, sig, {"totals": tot, "docs": len(recs)}, [fname])
        parts.append(tot)
        shard_names.append(fname)
        written += 1
        if crash_after and written >= crash_after:
            print(
                f"{TOOL}: 시험용 중단({BREAK_ENV}={knobs})",
                file=sys.stderr,
                flush=True,
            )
            os._exit(CRASH_EXIT)
    tot = rules.merge_totals(parts, params.pii_mask)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    if shard_names:
        (w.path / "documents").mkdir()
        for fname in shard_names:
            shutil.copyfile(part.dir / fname, w.path / "documents" / fname)
    M.write_resolved_config(w.path, body=body)
    meas = _measures(
        tot,
        n_out=len(docs),
        n_units=len(ctx.reg_units),
        sample=sample,
        wall=time.monotonic() - t0,
        rss=_peak_rss_mb(),
        knobs=knobs,
    )
    timing: dict[str, float] = {}
    probs = checks.postcheck(
        w.path, out=out, measures=meas, params_raw=body["params"], timing=timing
    )
    if probs:
        raise Fail(
            "postcheck_failed",
            "; ".join(f"[{n}] {m}" for n, m in probs[:8]),
            [
                {
                    "item": n,
                    "error": "postcheck_failed",
                    "message": m,
                    "recovery": recovery("postcheck_failed"),
                }
                for n, m in probs
            ],
        )
    meas["prep.wall_seconds"] = round(time.monotonic() - t0, 3)
    meas["prep.peak_rss_mb"] = _peak_rss_mb()
    if sample is not None:
        ins = [(ctx.text_m, ctx.text_dir), (ctx.reg_m, ctx.reg_dir)]
        inputs_sample = any(A.is_sample(m, d) for m, d in ins)
        # 고정 몫(prep.md §16): 통제 입력 준비(t0 → R1 시작)는 늘 고정. 입력 읽기 R1·R2·R3 는 입력이 표본이 아닐 때만
        # 고정(표본이면 읽기도 표본 크기에 비례 — 비율을 이어받는 경우, extrap.extrapolate 의 inherited 와 같은 조건)
        taken, total = sample.get("units_taken") or 0, sample.get("units_in") or 0
        inherits = bool(inputs_sample and taken and total / taken == 1.0)
        fixed = (ctx.r1_started or t0) - t0
        if not inherits:
            fixed += ctx.r1_seconds + r2_seconds + timing.get("r3_seconds", 0.0)
        up = extrap.upstream_basis(ins)
        meas["prep.extrapolated_full"] = extrap.extrapolate(
            sample,
            by="문서",
            wall=meas["prep.wall_seconds"],
            peak=meas["prep.peak_rss_mb"],
            base=base_rss,
            inputs_sample=inputs_sample,
            upstream=up[0] if up else None,
            upstream_by=up[1] if up else None,
            fixed_seconds=fixed,
            fixed_rss_mb=fixed_rss,
        )
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
    (w.path / M.LOGS_DIR / "measures_meaning.json").write_text(
        json.dumps(MEASURES_MEANING, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {STAGE} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: getattr(params, k) for k in CACHE_IGNORE},
    )
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": P.resumed_from(part),
            "derivation_key": key,
            "name": name,
            "type": checks.OUT_TYPE,
            "provenance_class": "human",
            "parents": parents_of(params),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": "builtin",
                "engine_versions": engine_versions(),
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": A.rights_min([ctx.text_m.get("rights") or {}]),
            "measures": M.MEASURES_NAME,
        }
    )
    if (
        knobs is None
    ):  # 시험 손잡이가 켜진 실행은 캐시 포인터를 남기지 않음(진짜 실행이 재사용하지 않게)
        K.record(out, key, final)
    if not P.cleanup(out, key):
        print(f"{TOOL}: 경고 — 부분 산출물(_partial)을 지우지 못함(산출물은 완성)", file=sys.stderr)
    return {checks.ROLE: final.relative_to(out).as_posix(), "cached": {checks.ROLE: False}}


def _status(run_dir: Path, sample: bool, doc: dict[str, Any]) -> None:
    _write_json(run_dir / ("status.sample.json" if sample else "status.json"), doc)


def cmd_run(a: argparse.Namespace) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 꾸러미를 읽지 못함 — {e}", file=sys.stderr)
        return exit_code("param_invalid")
    raw = bundle.get("params") or {}
    sample = raw.get("limit") is not None or raw.get("sample") is not None
    run_dir = Path(a.run_dir)
    if (
        a.precheck_only
    ):  # status.json 을 쓰지 않음(spine.md §5.4) — 실패면 precheck.json(공통 §A1, D2-0194 ⑦)
        findings, _ctx = checks.precheck(raw, out)
        for x in findings:
            print(
                f"{TOOL}: {x.error}: [{x.item}] {x.message}\n  → {recovery(x.error)}",
                file=sys.stderr,
            )
        if not findings:
            print(f"{TOOL}: 시작 전 검사 통과 — 같은 명령을 --precheck-only 없이 돌립니다")
            (run_dir / "precheck.json").unlink(missing_ok=True)  # 앞선 실패의 기록이 남지 않게
            return 0
        code = exit_code(findings[0].error)
        _write_json(
            run_dir / "precheck.json",
            {
                "error_type": findings[0].error,
                "exit_code": code,
                "failures": [
                    {
                        "item": x.item,
                        "error": x.error,
                        "message": x.message,
                        "recovery": recovery(x.error),
                    }
                    for x in findings
                ],
            },
        )
        return code
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        res = run_clean(bundle, out, t0)
        _status(
            run_dir,
            sample,
            {
                "state": "completed",
                "error_type": None,
                "exit_code": 0,
                **res,
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        print(f"{TOOL}: 끝 — {res[checks.ROLE]}{' (재사용)' if res['cached'][checks.ROLE] else ''}")
        return 0
    except Fail as e:
        code = exit_code(e.error_type)
        _status(
            run_dir,
            sample,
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
        print(f"{TOOL}: {e.error_type}: {e.message}\n  → {recovery(e.error_type)}", file=sys.stderr)
        return code
    except OSError as e:
        kind = "disk_full" if getattr(e, "errno", None) == 28 else "internal_error"
        _status(
            run_dir,
            sample,
            {
                "state": "failed",
                "error_type": kind,
                "exit_code": exit_code(kind),
                "message": str(e),
                "traceback": traceback.format_exc(),
                "cached": {},
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        print(f"{TOOL}: {kind}: {e}\n  → {recovery(kind)}", file=sys.stderr)
        return exit_code(kind)
    except Exception as e:  # noqa: BLE001 — 분류 안 된 예외는 internal_error 로 기록하고 끝 코드 1
        _status(
            run_dir,
            sample,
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


def cmd_postcheck(a: argparse.Namespace) -> int:
    target = a.artifact_pos or a.artifact
    if not target:
        print(
            f"{TOOL}: param_invalid: 재검사할 산출물 디렉터리를 줍니다(postcheck <디렉터리>)",
            file=sys.stderr,
        )
        return exit_code("param_invalid")
    d = Path(target).resolve()
    probs = checks.postcheck(d, out=Path(a.out).resolve() if a.out else None)
    for n, m in probs:
        print(f"[{n}] {m}", file=sys.stderr)
    if probs:
        print(
            f"{TOOL}: artifact_check_failed: postcheck 실패 {len(probs)}건\n  → {recovery('artifact_check_failed')}",
            file=sys.stderr,
        )
        return exit_code("artifact_check_failed")
    print(f"{TOOL}: postcheck 통과 — {d}")
    return 0


def cmd_toolspec(a: argparse.Namespace) -> int:
    from . import toolspec as S  # noqa: PLC0415 — 개발 명령에서만

    if a.write:
        S.write_parameters()
    if a.sync_copies:
        S.sync_copies()
    diffs = S.compare() + S.copies_diff()
    for x in diffs:
        print(x, file=sys.stderr)
    if not (a.check or a.write or a.sync_copies):
        print(json.dumps(S.parameters_table(), ensure_ascii=False, indent=2))
    return 1 if diffs else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pmodel_prep", description="정제(clean) — docs/tools/prep.md")
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("clean", help="ingest text_jsonl 한 원천 → clean_text_jsonl")
    c.add_argument("--params", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--run-dir", required=True)
    c.add_argument("--corpus-dir")
    c.add_argument("--precheck-only", action="store_true")
    c.set_defaults(func=cmd_run)
    pc = sub.add_parser("postcheck", help="기존 산출물 단독 재검사(개발용)")
    pc.add_argument(
        "artifact_pos",
        nargs="?",
        metavar="artifact",
        help="산출물 디렉터리 <out>/prep/<이름>/<id12>",
    )
    pc.add_argument("--artifact", help="(ingest 꼴) 산출물 디렉터리")
    pc.add_argument("--out", help="출력 루트(없으면 산출물의 세 단계 위)")
    pc.set_defaults(func=cmd_postcheck)
    ts = sub.add_parser("toolspec", help="CleanParams → tool.toml [parameters] 생성·대조(개발용)")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true")
    ts.add_argument("--sync-copies", action="store_true")
    ts.set_defaults(func=cmd_toolspec)
    a = ap.parse_args(argv)
    assert set(ERRORS) >= {"internal_error", "postcheck_failed"} or not ERRORS
    return int(a.func(a))
