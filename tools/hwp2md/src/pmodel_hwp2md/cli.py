# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806, T201 — 명령 줄 출력이 일이다
"""명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

    python -m pmodel_hwp2md convert --params <attempt>/params.json --out <output_dir> --run-dir <run_dir>
                                    [--corpus-dir <corpus_dir>] [--work-dir <work_dir>] [--precheck-only]
    python -m pmodel_hwp2md postcheck --artifact <산출물 디렉터리> [--out …] [--corpus-dir …]
    python -m pmodel_hwp2md toolspec [--check | --write | --sync-copies]
    python -m pmodel_hwp2md show artifact=<도구/이름/id12> doc=<문서 id> [--out …]

경로: 인자 → env(PMODEL_OUTPUT·PMODEL_CORPUS·PMODEL_WORK) → pmodel.toml(현재 디렉터리와 그 위) → pmodel.toml 옆 기본값.
파일 하나 = 작업 하나(새 프로세스), 묶음(CHUNK 개)마다 `_partial/<key>/convert/` 에 영수증 — 죽었다 다시 돌리면 끝난 묶음을 건너뜀.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import shutil
import subprocess
import sys
import time
import tomllib
import traceback
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, convert, rawio
from . import engine as E
from . import measures as MS
from ._vendor import keyindex
from ._vendor import manifest as M
from ._vendor import partial as P
from .errors import ERRORS, MEASURES_MEANING, Fail, recovery
from .params import ConvertParams

SRC_DIR = Path(__file__).resolve().parents[1]  # <root>/tools/hwp2md/src
ROOT = Path(__file__).resolve().parents[4]
ROLE = "md"
TYPE = "md_docs"
CACHE_IGNORE = ("log_level", "num_workers", "full_run_approval")
CHUNK = 64  # 묶음 크기(재개 단위 — 도구 상수, 결과와 무관)
SHARD_DOCS = 2000  # 샤드 하나의 문서 수(도구 상수 — 문서 순서는 id 순)
PATH_KEYS = {
    "corpus_dir": "PMODEL_CORPUS",
    "output_dir": "PMODEL_OUTPUT",
    "work_dir": "PMODEL_WORK",
}
DEFAULTS = {"corpus_dir": "corpus", "output_dir": "output", "work_dir": "work"}


def _find_pmodel_toml() -> Path | None:
    explicit = os.environ.get("PMODEL_CONFIG", "").strip()
    if explicit:
        p = Path(explicit)
        return p if p.is_file() else None
    d = Path.cwd().resolve()
    for c in (d, *d.parents):
        if (c / "pmodel.toml").is_file():
            return c / "pmodel.toml"
    return None


def resolve_dirs(flags: dict[str, str | None]) -> tuple[dict[str, Path | None], dict[str, str]]:
    cfg = _find_pmodel_toml()
    doc: dict[str, Any] = {}
    if cfg is not None:
        try:
            doc = tomllib.loads(cfg.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as e:
            raise Fail("paths_unknown", f"{cfg} 를 읽지 못함: {e}") from e
    out: dict[str, Path | None] = {}
    origin: dict[str, str] = {}
    for k, env in PATH_KEYS.items():
        if flags.get(k):
            out[k], origin[k] = Path(flags[k]).resolve(), "인자"  # type: ignore[arg-type]
        elif os.environ.get(env, "").strip():
            out[k], origin[k] = Path(os.environ[env]).resolve(), f"env {env}"
        elif cfg is not None and isinstance(doc.get(k), str):
            p = Path(doc[k])
            out[k], origin[k] = (
                (p if p.is_absolute() else cfg.parent / p).resolve(),
                f"pmodel.toml ({cfg})",
            )
        elif cfg is not None:
            out[k], origin[k] = (
                (cfg.parent / DEFAULTS[k]).resolve(),
                f"기본값(pmodel.toml 옆 {DEFAULTS[k]}/)",
            )
        else:
            out[k], origin[k] = None, ""
    return out, origin


def _write_json(path: Path, doc: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(tmp, path)


def _rss_mb() -> float:
    a = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    b = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return round(max(a, b) / 1024.0, 1)


def _chunks(rows: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    return [rows[i : i + CHUNK] for i in range(0, len(rows), CHUNK)]


def _chunk_name_sig(i: int, rows: list[dict[str, Any]]) -> tuple[str, str]:
    h = hashlib.sha256("\n".join(f"{r['id']}\t{r['sha256']}" for r in rows).encode()).hexdigest()
    return f"chunk-{i:06d}-{h[:16]}.jsonl", M.KEY_PREFIX + h


WORKER_GRACE_S = 60  # 작업 프로세스 안전 상한 = 3 × timeout_seconds + 이 값(작업 프로세스가 스스로 끝내지 못할 때 — 도구 상수)


def run_jobs(
    jobs: list[dict[str, Any]], n: int, tmp_root: Path, timeout: int
) -> list[dict[str, Any]]:
    """파일마다 새 작업 프로세스(`python -m pmodel_hwp2md._worker`)를 최대 n 개 나란히. 부모가 죽으면 작업 프로세스도 SIGKILL
    (PR_SET_PDEATHSIG) — 떠도는 프로세스를 남기지 않음. 결과는 job 순서대로.

    결과 없이 끝난 작업: 안전 상한(3 × timeout + WORKER_GRACE_S)으로 **우리가** 죽였으면 그 문서의 conversion_timeout,
    신호로 죽었으면(예: 메모리 폭주로 커널이 SIGKILL) 그 문서의 conversion_error(code `worker_signal_<n>`).
    작업 안 도구 결함(`tool_error`)이나 신호 없이 결과 없이 끝남은 실행 전체를 internal_error 로 멈춤(§5.1·§10, 감사 H39)."""
    jdir = tmp_root / "_jobs"
    jdir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC_DIR) + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    results: list[dict[str, Any] | None] = [None] * len(jobs)
    running: list[tuple[int, subprocess.Popen, float, Path]] = []
    nxt = 0
    limit = 3 * timeout + WORKER_GRACE_S
    try:
        while nxt < len(jobs) or running:
            while nxt < len(jobs) and len(running) < n:
                jp, rp = jdir / f"{nxt:06d}.job.json", jdir / f"{nxt:06d}.out.json"
                jp.write_text(json.dumps(jobs[nxt], ensure_ascii=False), encoding="utf-8")
                pr = subprocess.Popen(  # noqa: S603 — 이 도구 자신
                    [sys.executable, "-m", "pmodel_hwp2md._worker", str(jp), str(rp)],
                    env=env,
                    stdin=subprocess.DEVNULL,
                    preexec_fn=E.die_with_parent,
                )
                running.append((nxt, pr, time.monotonic(), rp))
                nxt += 1
            time.sleep(0.005)
            still = []
            for k, pr, ts, rp in running:
                rc = pr.poll()
                ours = False
                if rc is None and time.monotonic() - ts > limit:
                    pr.kill()
                    pr.wait()
                    rc, ours = pr.returncode, True
                if rc is None:
                    still.append((k, pr, ts, rp))
                    continue
                res = (
                    json.loads(rp.read_text(encoding="utf-8")) if rc == 0 and rp.is_file() else None
                )
                if res is not None and "tool_error" in res:
                    te = res["tool_error"]
                    raise Fail(
                        "internal_error",
                        f"작업 프로세스 안 도구 오류({jobs[k]['row']['id']}): {te['type']}: {te['message']}",
                        traceback=te["traceback"],
                    )
                if res is None:
                    if ours:
                        res = {
                            "record": convert.worker_failed(jobs[k], "timeout"),
                            "seconds": round(time.monotonic() - ts, 3),
                        }
                    elif rc < 0:
                        res = {
                            "record": convert.worker_failed(jobs[k], f"worker_signal_{-rc}"),
                            "seconds": round(time.monotonic() - ts, 3),
                        }
                    else:
                        raise Fail(
                            "internal_error",
                            f"작업 프로세스가 결과 없이 끝남(끝 코드 {rc}, {jobs[k]['row']['id']})",
                        )
                results[k] = res
            running = still
    finally:
        for _k, pr, _ts, _rp in running:
            pr.kill()
            pr.wait()
        shutil.rmtree(jdir, ignore_errors=True)
    return [r for r in results if r is not None]


def _test_knob_on() -> bool:
    """시험 손잡이(정체성 밖). 켜지면 캐시 조회·포인터를 하지 않고 이름에 `.test` 를 붙인다."""
    if os.environ.get("PMODEL_HWP2MD_BREAK"):
        return True
    raw = os.environ.get("PMODEL_HWP2MD_CRASH_AFTER") or ""
    return raw.isdigit() and int(raw) > 0


def reindex_pointers(output_dir: Path) -> list[str]:
    """이미 만든 전체 실행 산출물에 엔진 정체(판·커밋·탐침)를 넣은 캐시 키 포인터만 덧붙인다.

    산출물 파일·content_id 는 고치지 않는다. 표본 산출물은 건너뛴다. 다음 전체 실행이 같은 엔진이면 이 포인터로 다시 쓰고, 엔진이 다르면 찾지 못한다.
    """
    output_dir = Path(output_dir)
    root = output_dir / TOOL
    if not root.is_dir():
        return []
    src = M.tree_digest([SRC_DIR], ROOT)
    noted: list[str] = []
    for name_dir in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("_")):
        for child in sorted(
            p for p in name_dir.iterdir() if p.is_dir() and not p.name.startswith("_")
        ):
            try:
                m = M.read_manifest(child)
            except M.ManifestError:
                continue
            if not m or not isinstance(m.get("params_hash"), str):
                continue
            ev = checks.cache_engine_versions((m.get("producer") or {}).get("engine_versions"))
            rc = child / M.RESOLVED_CONFIG_NAME
            if ev is None or not rc.is_file():
                continue
            try:
                sample = (M.read_resolved_config(rc)["body"].get("params") or {}).get("sample")
            except (M.ManifestError, OSError):
                continue
            if sample is not None:
                continue  # 표본은 포인터를 붙이지 않음 — 붙이면 옛 표본이 재사용되고, 그 기록 키로는 전체 실행 승인이 안 됨
            key = checks.convert_derivation_key(
                parents=list(m.get("parents") or []),
                params_hash=m["params_hash"],
                resolved_config_sha256=M.KEY_PREFIX + M.file_sha256(rc),
                source_digest=src,
                engine_versions=ev,
            )
            if key == m.get("derivation_key"):
                continue
            keyindex.record(output_dir, key, child)
            noted.append(child.relative_to(output_dir).as_posix())
    return noted


def _workers(p: ConvertParams) -> int:
    if p.num_workers:
        return p.num_workers
    return max(1, min(32, (os.cpu_count() or 2) // 2))


def _convert(
    a: argparse.Namespace, bundle: dict[str, Any], t0: float, sample: bool
) -> dict[str, Any]:
    dirs, origins = resolve_dirs(
        {"corpus_dir": a.corpus_dir, "output_dir": a.out, "work_dir": a.work_dir}
    )
    out, corpus, work = dirs["output_dir"], dirs["corpus_dir"], dirs["work_dir"]
    raw_params = bundle.get("params") or {}
    name0 = (bundle.get("outputs") or {}).get(ROLE)
    findings, ctx, p = checks.run_precheck(
        raw_params,
        output_dir=out,
        corpus_dir=corpus,
        work_dir=work,
        name=name0 if isinstance(name0, str) else None,
    )
    if a.precheck_only:
        print(json.dumps({"precheck": findings}, ensure_ascii=False, indent=2))
        if findings:
            print(
                f"{TOOL}: 시작 전 검사 실패 {len(findings)}건 — 첫 문제: {findings[0]['item']} "
                f"({findings[0]['error']}). 어떻게: {recovery(findings[0]['error'])}",
                file=sys.stderr,
            )
        else:
            print(
                f"{TOOL}: 시작 전 검사 통과 — 같은 명령을 --precheck-only 없이 돌립니다",
                file=sys.stderr,
            )
        raise SystemExit(2 if findings else 0)
    if findings:
        f0 = findings[0]
        raise Fail(
            f0["error"], f0["message"], [dict(f, recovery=recovery(f["error"])) for f in findings]
        )
    assert (
        p is not None and ctx is not None and ctx.selected is not None and out and corpus and work
    )
    name = (bundle.get("outputs") or {}).get(ROLE)
    if not isinstance(name, str):
        raise Fail("param_invalid", "꾸러미 outputs.md(산출물 이름)가 없음")
    pj = p.model_dump(mode="json")
    ignored = {k: pj.pop(k) for k in CACHE_IGNORE}
    body: dict[str, Any] = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": "convert",
        "contract_version": CONTRACT_VERSION,
        "params": pj,
        "params_hash_excludes": sorted(CACHE_IGNORE),
        "parents_in_run": {},
    }
    parents = [{"role": "raw", "content_id": p.raw.content_id}]
    ident = checks.engine_identity(work)
    knob = _test_knob_on()
    if knob and not name.endswith(".test"):
        name = name + ".test"  # 시험 실행은 다른 디렉터리(§5.18.6 E4) — 진짜 산출물을 덮지 않음
    key = checks.convert_derivation_key(
        parents=parents,
        params_hash=M.params_hash(pj),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        source_digest=M.tree_digest([SRC_DIR], ROOT),
        engine_versions=checks.cache_engine_versions(ident),
    )
    hit = None
    if not knob:
        hit, _why = keyindex.lookup(out, key, tool=TOOL, name=name)
    if hit is not None:
        hm = M.read_manifest(hit) or {}
        if checks.same_engine((hm.get("producer") or {}).get("engine_versions"), ident):
            probs = M.verify_dir(hit)
            if probs:
                raise Fail(
                    "artifact_check_failed", f"재사용하려던 완성본이 manifest 와 다름: {probs[0]}"
                )
            print(
                f"{TOOL}: 같은 산출물이 있어 재사용 — {hit.relative_to(out).as_posix()}", flush=True
            )
            return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
        print(f"{TOOL}: 같은 키의 산출물이 있으나 엔진 정체가 달라 다시 만든다", flush=True)
    rows = ctx.selected
    rows_by_id = {r["id"]: r for r in ctx.rows}
    tmp_root = work / "hwp2md" / key.split(":")[-1][:12]
    tmp_root.mkdir(parents=True, exist_ok=True)
    roots = [
        [str(corpus) + "/", "<corpus>/"],
        [str(tmp_root), "<work>"],
        [str(work), "<work>"],
        [str(out), "<output>"],
    ]
    part = P.Partial(out, key, "convert")
    exe = str(E.binary(work))
    records: list[dict[str, Any]] = []
    seconds: dict[str, float] = {}
    strays: dict[str, int] = {}
    fresh = 0
    crash_after = int(
        os.environ.get("PMODEL_HWP2MD_CRASH_AFTER") or 0
    )  # 시험 손잡이(정체성 밖): k 묶음 뒤 끝 코드 75
    for i, chunk in enumerate(_chunks(rows)):
        cname, sig = _chunk_name_sig(i, chunk)
        if part.done(cname, sig) is not None:
            for ln in (part.dir / cname).read_text(encoding="utf-8").splitlines():
                if ln:
                    o = json.loads(ln)
                    records.append(o["record"])
                    seconds[o["record"]["id"]] = o["seconds"]
                    strays[o["record"]["id"]] = o.get("stray", 0)
            continue
        part.claim(cname, sig)
        jobs = []
        for r in chunk:
            jobs.append(
                {
                    "row": r,
                    "src": str(corpus / r.get("path_on_disk", r["path"])),
                    "tmp": str(tmp_root / hashlib.sha256(r["id"].encode()).hexdigest()[:16]),
                    "exe": exe,
                    "timeout": p.timeout_seconds,
                    "near_empty": p.near_empty_chars,
                    "roots": roots,
                }
            )
        outs = run_jobs(jobs, _workers(p), tmp_root, p.timeout_seconds)
        data = "".join(json.dumps(o, ensure_ascii=False, sort_keys=True) + "\n" for o in outs)
        tmpf = part.dir / (cname + ".tmp")
        with open(tmpf, "w", encoding="utf-8") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmpf, part.dir / cname)
        part.complete(cname, sig, {"records": len(outs)}, [cname])
        for o in outs:
            records.append(o["record"])
            seconds[o["record"]["id"]] = o["seconds"]
            strays[o["record"]["id"]] = o.get("stray", 0)
        fresh += 1
        print(
            f"{TOOL}: 묶음 {i + 1}/{len(_chunks(rows))} — 문서 {len(records)}/{len(rows)}",
            flush=True,
        )
        if crash_after and fresh >= crash_after:
            sys.stdout.flush()
            os._exit(75)
    shutil.rmtree(tmp_root, ignore_errors=True)
    records.sort(key=lambda r: r["id"])
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    try:
        return _write_artifact(
            w,
            out,
            key,
            name,
            records,
            rows_by_id,
            ctx,
            p,
            seconds,
            strays,
            t0,
            body,
            bundle,
            dirs,
            origins,
            ignored,
            ident,
            corpus,
            work,
            tmp_root,
            part,
            parents,
            pj,
            knob,
        )
    except BaseException:
        shutil.rmtree(w.path, ignore_errors=True)  # 실패한 실행의 임시 산출물을 치움(H62)
        raise


def _write_artifact(
    w,
    out,
    key,
    name,
    records,
    rows_by_id,
    ctx,
    p,
    seconds,
    strays,
    t0,
    body,
    bundle,
    dirs,
    origins,
    ignored,
    ident,
    corpus,
    work,
    tmp_root,
    part,
    parents,
    pj,
    knob: bool,
) -> dict[str, Any]:
    if records:
        (w.path / rawio.DOCS_DIR).mkdir()
        for k in range(0, len(records), SHARD_DOCS):
            rawio.write_jsonl_zst(
                w.path / rawio.DOCS_DIR / f"shard_{k // SHARD_DOCS:06d}.jsonl.zst",
                records[k : k + SHARD_DOCS],
            )
    M.write_resolved_config(w.path, body=body)
    wall = time.monotonic() - t0
    meas = MS.compute(
        records, rows_by_id, ctx, params=p, seconds=seconds, wall=wall, peak_rss_mb=_rss_mb()
    )
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    logs = w.path / M.LOGS_DIR
    logs.mkdir(exist_ok=True)
    _write_json(logs / "measures_meaning.json", MEASURES_MEANING)
    (logs / "timing.tsv").write_text(
        "".join(f"{k}\t{v}\n" for k, v in sorted(seconds.items())), encoding="utf-8"
    )
    (
        logs / "engine_warnings.tsv"
    ).write_text(  # 경고 기록(content_id 밖): 문서 id · 엔진 경고 줄 수 · 끝난 뒤 남아 죽인 프로세스 그룹 수
        "".join(
            f"{r['id']}\t{r['quality'].get('engine_warnings', 0)}\t{strays.get(r['id'], 0)}\n"
            for r in records
            if r["quality"].get("engine_warnings") or strays.get(r["id"])
        ),
        encoding="utf-8",
    )
    paths = {
        k: {"path": str(v), "origin": origins[k] or "인자"}
        for k, v in dirs.items()
        if v is not None
    }
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=paths,
        re_run=f"pmodel tool {TOOL} convert -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored=ignored,
    )
    # 실행 안 postcheck(H41): 커밋 전 임시 디렉터리의 파일을 디스크에서 다시 읽어 — types 검사·도구 고유 검사 전부,
    # 고르기는 디스크의 resolved_config 와 parent 로 독립 재계산(메모리의 records·ctx 를 믿지 않음). files_listed 는 커밋 뒤(개발 postcheck·재사용 직전).
    post = checks.postcheck(
        w.path,
        output_dir=out,
        corpus_dir=corpus,
        roots=[str(corpus), str(out), str(work), str(tmp_root)],
    )
    bad = [
        {
            "item": k,
            "error": "postcheck_failed",
            "message": m,
            "recovery": recovery("postcheck_failed"),
        }
        for k, ms in post.items()
        for m in ms
    ]
    if bad:
        shutil.rmtree(
            w.path, ignore_errors=True
        )  # 실패한 실행의 임시 산출물은 남기지 않음(H62 — 재개 재료는 _partial 쪽)
        raise Fail("postcheck_failed", f"{bad[0]['item']}: {bad[0]['message']}", bad[:50])
    # H61: 시간·최대 메모리는 실행 안 postcheck 를 마친 뒤(시작 전 검사부터 커밋 직전까지, 작업·엔진 하위 프로세스 포함 최대)
    wall = time.monotonic() - t0
    peak = _rss_mb()
    meas["hwp2md.wall_seconds"] = round(wall, 3)
    meas["hwp2md.peak_rss_mb"] = peak
    if meas.get("hwp2md.extrapolated_full"):
        ratio = (meas.get("hwp2md.sample") or {}).get("byte_ratio")
        meas["hwp2md.extrapolated_full"] = {
            "basis": "bytes_linear",
            "wall_seconds": round(wall / ratio, 1) if ratio else None,
            "peak_rss_mb": peak,
        }
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": P.resumed_from(part),
            "derivation_key": key,
            "name": name,
            "type": TYPE,
            "provenance_class": "human",
            "parents": parents,
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": "rhwp",
                "engine_versions": ident,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(pj),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict(ctx.raw_manifest.get("rights") or {}),
            "measures": M.MEASURES_NAME,
        }
    )
    if not knob:
        keyindex.record(out, key, final)
    if not P.cleanup(out, key):
        print(
            f"{TOOL}: 경고 — 부분 산출물 _partial/{key.split(':')[-1]}/ 를 지우지 못함(산출물은 완성)",
            file=sys.stderr,
        )
    print(summary_line(meas, final.relative_to(out).as_posix(), wall), flush=True)
    for line in shortfall_lines(meas):
        print(line, file=sys.stderr, flush=True)
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def summary_line(meas: dict[str, Any], where: str, wall: float) -> str:
    """끝 줄 — 쉬운 말로: 변환됨·거의 빈 결과·변환 못 함(암호·시간 초과·오류)."""
    led = meas["hwp2md.ledger"]
    ex = led["documents_excluded"]
    bad = ex["encrypted"] + ex["conversion_timeout"] + ex["conversion_error"]
    return (
        f"{TOOL}: 완료 — 문서 {led['documents_emitted']}개 중 변환됨 {led['documents_ok']} · "
        f"거의 빈 결과 {ex['near_empty']} · 변환 못 함 {bad}"
        f"(암호·보호 {ex['encrypted']} · 시간 초과 {ex['conversion_timeout']} · 오류 {ex['conversion_error']}) · "
        f"결과 {where} · {round(wall, 1)}초"
    )


def shortfall_lines(meas: dict[str, Any]) -> list[str]:
    """표본의 층 몫이 모자랐으면 알림(다음 층으로 넘긴 수, 끝내 모자란 수)."""
    smp = meas.get("hwp2md.sample") or {}
    by = smp.get("by_stratum") or {}
    out = []
    for name, st in by.items():
        if st.get("spilled_to_next"):
            out.append(
                f"{TOOL}: 알림 — 파일럿 층 {name}: 몫 {st['count']}(앞 층에서 넘어온 몫 포함 {st['picked'] + st['spilled_to_next']}) 중 "
                f"{st['picked']}개만 있어 {st['spilled_to_next']}개를 다음 층으로 넘김"
            )
    if smp and smp.get("value") != smp.get("rows_sampled") and smp.get("mode") == "files":
        out.append(
            f"{TOOL}: 알림 — 표본 {smp.get('value')}개를 요청했으나 {smp.get('rows_sampled')}개만 고름(고를 수 있는 행이 모자람)"
        )
    return out


def rel_paths(text: str, a: argparse.Namespace | None = None) -> str:
    """status.json 의 message·traceback 안 절대경로를 상대로(§8 — 루트 자리는 이름으로, 저장소 루트 아래 소스는 상대경로로)."""
    roots: list[tuple[str, str]] = []
    for env, flag, name in (
        ("PMODEL_CORPUS", "corpus_dir", "<corpus>"),
        ("PMODEL_OUTPUT", "out", "<output>"),
        ("PMODEL_WORK", "work_dir", "<work>"),
    ):
        for v in (os.environ.get(env), getattr(a, flag, None) if a is not None else None):
            if v:
                roots.append((str(Path(v).resolve()), name))
    for v, name in sorted(roots, key=lambda x: -len(x[0])):
        text = text.replace(v, name)
    return text.replace(str(ROOT) + "/", "")


def cmd_convert(a: argparse.Namespace) -> int:
    t0 = time.monotonic()
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: 꾸러미 {a.params} 를 읽지 못함 — {e}", file=sys.stderr)
        return 2
    sample = (bundle.get("params") or {}).get("sample") is not None
    run_dir = Path(a.run_dir)
    status = run_dir / ("status.sample.json" if sample else "status.json")
    try:
        res = _convert(a, bundle, t0, sample)
        _write_json(
            status,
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
        _write_json(
            status,
            {
                "state": "failed",
                "error_type": e.error_type,
                "exit_code": e.exit_code,
                "message": rel_paths(e.message, a),
                **({"traceback": rel_paths(e.traceback, a)} if e.traceback else {}),
                "failures": [
                    dict(f, message=rel_paths(str(f.get("message", "")), a))
                    for f in (
                        e.failures
                        or [
                            {
                                "item": e.error_type,
                                "error": e.error_type,
                                "message": e.message,
                                "recovery": recovery(e.error_type),
                            }
                        ]
                    )
                ],
                "cached": {},
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        print(
            f"{TOOL}: {e.error_type}: {rel_paths(e.message, a)}\n  어떻게: {recovery(e.error_type)}",
            file=sys.stderr,
        )
        return e.exit_code
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 — 분류 안 된 예외는 internal_error 로 status 에
        _write_json(
            status,
            {
                "state": "failed",
                "error_type": "internal_error",
                "exit_code": 1,
                "message": rel_paths(str(e)[:500], a),
                "traceback": rel_paths(traceback.format_exc(), a),
                "cached": {},
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        traceback.print_exc()
        return 1


def cmd_postcheck(a: argparse.Namespace) -> int:
    dirs, _ = resolve_dirs({"corpus_dir": a.corpus_dir, "output_dir": a.out, "work_dir": None})
    d = Path(a.artifact).resolve()
    if (
        dirs["corpus_dir"] is None
    ):  # 입력 고르기를 다시 하려면 원천 자리가 필요 — 엉뚱한 「은퇴」 안내로 가지 않게(UX 5)
        msg = checks.paths_unknown_message({"corpus_dir": None})
        print(
            f"{TOOL}: paths_unknown: {msg}\n  어떻게: {recovery('paths_unknown')}", file=sys.stderr
        )
        return 2
    out = dirs["output_dir"] or d.parents[2]
    roots = [str(x) for x in dirs.values() if x is not None]
    res = checks.postcheck(d, output_dir=out, corpus_dir=dirs["corpus_dir"], roots=roots)
    if not res:
        print("postcheck: 통과")
        return 0
    for k, ms in res.items():
        for m in ms:
            print(f"{k}: {m}", file=sys.stderr)
    print(
        f"postcheck: 실패 {sum(len(v) for v in res.values())}건 — artifact_check_failed\n  어떻게: {recovery('artifact_check_failed')}",
        file=sys.stderr,
    )
    return 1


SHOW_LIST_N = 20  # doc= 없이 부르면 보여 줄 문서 id 수


def cmd_show(argv: list[str]) -> int:
    """개발 명령 — 문서 하나를 쪽 표식과 함께. doc= 없이 부르면 그 산출물의 앞 SHOW_LIST_N 개 문서 id 와 꼴을 보여 줌."""
    kv = dict(x.split("=", 1) for x in argv if "=" in x)
    dirs, _ = resolve_dirs({"corpus_dir": None, "output_dir": kv.get("out"), "work_dir": None})
    out = dirs["output_dir"]
    if out is None or "artifact" not in kv:
        print(
            "사용법: show artifact=<도구/이름/id 12자> [doc=<문서 id>] [out=<출력 루트>]\n"
            "  예: show artifact=hwp2md/admrul-hwp-md/0123456789ab doc=md:lawcorpus/admrul/files/…/x.hwp\n"
            "  문서 id 는 'md:' + 원천 파일의 corpus 상대경로. doc= 를 빼면 앞쪽 문서 id 목록을 보여 줌",
            file=sys.stderr,
        )
        return 2
    d = out / kv["artifact"]
    recs, probs = rawio.read_records(d, rawio.DOCS_DIR)
    if "doc" not in kv:
        if not recs:
            print(f"{d} 에 문서가 없음{' — ' + probs[0] if probs else ''}", file=sys.stderr)
            return 1
        print(f"# 문서 {len(recs)}개 — 앞 {min(SHOW_LIST_N, len(recs))}개 id(제외 사유):")
        for r in recs[:SHOW_LIST_N]:
            print(f"{r['id']}\t{r['triage']['exclude_reason'] or '-'}")
        return 0
    for r in recs:
        if r.get("id") == kv["doc"]:
            print(
                f"# {r['id']}  원천={r['source_id']}  쪽 기준={r['page_basis']}  표시={r['triage']}"
            )
            if r.get("failure"):
                print(f"# 변환 실패: {r['failure']}")
            print(r["md"])
            for pp in r.get("page_parts") or []:
                print(f"# 본문 밖[{pp['role']}] 쪽={pp.get('page')}: {pp['text']}")
            return 0
    print(
        f"문서 {kv['doc']} 를 {d} 에서 찾지 못함 — doc= 없이 불러 id 목록을 본다"
        f"{' (' + probs[0] + ')' if probs else ''}",
        file=sys.stderr,
    )
    return 1


HELP = """pmodel_hwp2md — 한글 문서(HWP·HWPX·HML)와 DOCX·XLSX 를 본문 Markdown(md_docs)으로 바꾼다.

명령:
  convert   --params <꾸러미.json> --run-dir <실행 기록 폴더> [--out <출력 루트>] [--corpus-dir <원천 루트>]
            [--work-dir <작업 루트>] [--precheck-only]      변환(spine 실행 규약). --precheck-only = 시작 전 검사만
  postcheck --artifact <산출물 폴더> [--out …] [--corpus-dir …]   산출물 단독 재검사(실패면 끝 코드 1)
  toolspec  [--check | --write | --sync-copies]                    파라미터 표·오류 문구 사본 ↔ tool.toml
  show      artifact=<도구/이름/id 12자> [doc=<문서 id>] [out=…]   문서 하나를 쪽 표식과 함께(doc= 없으면 id 목록)

경로: 인자 → env(PMODEL_CORPUS·PMODEL_OUTPUT·PMODEL_WORK) → pmodel.toml(현재 디렉터리와 그 위) 순서.
보통은 spine 으로 돌린다: pmodel run convert --sample files:<층 몫의 합>(파일럿 먼저) → 사람 승인 → pmodel run convert.
설명: docs/tools/hwp2md.md
"""


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["toolspec"]:
        from . import toolspec  # noqa: PLC0415

        return toolspec.main(argv[1:])
    if argv[:1] == ["show"]:
        return cmd_show(argv[1:])
    if not argv or argv[:1] in (["-h"], ["--help"], ["help"]):
        print(HELP)
        return 0 if argv else 2
    ap = argparse.ArgumentParser(
        prog="pmodel_hwp2md",
        description="한글 문서 → md_docs (python -m pmodel_hwp2md --help 로 전체 명령)",
    )
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("convert", help="변환(spine 실행 규약)")
    c.add_argument("--params", required=True, help="spine 이 넘기는 꾸러미 params.json")
    c.add_argument("--out", help="출력 루트(없으면 env PMODEL_OUTPUT → pmodel.toml)")
    c.add_argument("--run-dir", required=True, help="실행 기록 폴더(status.json 을 씀)")
    c.add_argument("--corpus-dir", help="원천 루트(없으면 env PMODEL_CORPUS → pmodel.toml)")
    c.add_argument("--work-dir", help="작업 루트 — rhwp 는 <작업 루트>/tools/bin/rhwp")
    c.add_argument(
        "--precheck-only", action="store_true", help="시작 전 검사만(status.json 을 쓰지 않음)"
    )
    pc = sub.add_parser("postcheck", help="산출물 단독 재검사")
    pc.add_argument(
        "--artifact", required=True, help="산출물 폴더 <출력 루트>/hwp2md/<이름>/<id 12자>"
    )
    pc.add_argument("--out", help="출력 루트")
    pc.add_argument("--corpus-dir", help="원천 루트(입력 고르기를 다시 하는 데 필요)")
    a = ap.parse_args(argv)
    if a.command == "convert":
        return cmd_convert(a)
    return cmd_postcheck(a)


_ = ERRORS  # 오류 이름의 사본(errors.py)이 이 모듈에서도 쓰임을 보임
