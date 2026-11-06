# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201, PLC0415 — 명령 줄 도구(사람용 진행 줄·오류 줄)
"""prep 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1).

    python -m pmodel_prep clean --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_prep cross --params … --out … --run-dir … [--precheck-only]
    python -m pmodel_prep postcheck <산출물 디렉터리>                 # 개발용 — 기존 산출물 단독 재검사
    python -m pmodel_prep toolspec [--check|--write|--sync-copies]
    python -m pmodel_prep pairs <clean_cross 산출 경로> --n <수>        # 개발용 — 근접 중복 쌍을 나란히(화면에만)
    python -m pmodel_prep adsample <clean 산출 경로> --n <수>           # 개발용 — 광고성 적중 구간별 표본 문서(화면에만)
    python -m pmodel_prep removed <clean 산출 경로> [--class <칸>] [--top <수>]   # 개발용 — 지운 양 모아 보기

끝 코드: 0 성공, 1 실행·postcheck 실패, 2 시작 전 검사·입력·설정 실패(tool.toml [errors]).
시험용 손잡이(env, 산출물 정체성 밖 — 공통 §A6): PMODEL_PREP_BREAK=crash_after_shards:<n>(새로 쓴 샤드 n 개 뒤 끝 코드 75 로
죽음 — 재개 시험). 켜진 실행은 measure prep.test_knobs 에 적고 캐시 재사용·키 포인터를 쓰지 않음(spine S6 가 승격·하류 해석 거부).
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import shutil
import sys
import time
import traceback
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import zstandard

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, extrap, post
from . import artifacts as A
from . import clean as CL
from . import measures as MS
from . import partial as P
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, PrepParams
from .shards import ShardWriter

SRC_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[3]
CRASH_EXIT = 75
BREAK_ENV = "PMODEL_PREP_BREAK"
ROLE_BY_COMMAND = {"clean": checks.ROLE_CLEAN, "cross": checks.ROLE_MARKS}
TYPE_BY_COMMAND = {"clean": checks.OUT_CLEAN, "cross": checks.OUT_MARKS}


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
    """결과를 정하는 라이브러리 판 — 유니코드 표(NFC·범주·east_asian_width)와 zstd."""
    return {"unicodedata": unicodedata.unidata_version, "zstandard": zstandard.__version__}


# ───────────────────────────── 실행 키 ─────────────────────────────


def parents_of(ctx: checks.Ctx) -> list[dict[str, str]]:
    ps: list[dict[str, str]] = []
    if ctx.command == "clean":
        if ctx.body_in is not None:
            ps.append({"role": ctx.kind, "content_id": ctx.body_in.m["content_id"]})
        for a in (ctx.qa_in, ctx.reg_in, ctx.digits_in):
            if a is not None:
                ps.append({"role": a.role, "content_id": a.m["content_id"]})
    else:
        for grp in (
            ctx.clean_ins,
            ctx.qa_ins,
            [ctx.reg_in] if ctx.reg_in else [],
            [ctx.eval_reg] if ctx.eval_reg else [],
            ctx.eval_qa_ins,
        ):
            for a in grp:
                ps.append({"role": a.role.split("[")[0], "content_id": a.m["content_id"]})
    return ps


def body_for(params: PrepParams, command: str) -> dict[str, Any]:
    p = params.model_dump(mode="json", exclude_none=True)
    for k in CACHE_IGNORE:
        p.pop(k, None)
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE_BY_COMMAND[command],
        "command": command,
        "contract_version": CONTRACT_VERSION,
        "params": p,
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": {},
    }


def key_fn(body: dict[str, Any], parents: list[dict[str, str]]) -> str:
    return M.derivation_key(
        parents=parents,
        params_hash=M.params_hash(body["params"]),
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


def make_key_of(command: str, name: str) -> Any:
    def key_of(ctx: checks.Ctx) -> tuple[str, dict[str, Any]]:
        assert ctx.params is not None
        body = body_for(ctx.params, command)
        return key_fn(body, parents_of(ctx)), body

    key_of.name = name  # type: ignore[attr-defined]
    key_of.key_fn = key_fn  # type: ignore[attr-defined]
    return key_of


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


# ───────────────────────────── 공통 마무리 ─────────────────────────────


def _finish_measures(
    meas: dict[str, Any],
    *,
    sample: dict[str, Any] | None,
    wall: float,
    rss: float,
    base_rss: float,
    bound: int | None,
    knobs: dict[str, str] | None,
) -> None:
    meas[MS.NS + "sample"] = sample
    meas[MS.NS + "extrapolated_full"] = None
    meas[MS.NS + "wall_seconds"] = round(wall, 3)
    meas[MS.NS + "peak_rss_mb"] = rss
    meas[MS.NS + "memory_mb"] = {
        "peak": rss,
        "base": base_rss,
        "bound": bound,
        "over_bound": bool(bound is not None and rss > bound),
    }
    meas[MS.NS + "test_knobs"] = knobs


def _rights_of(*ms: dict[str, Any] | None) -> dict[str, str]:
    return A.rights_min([(m or {}).get("rights") or {} for m in ms if m])


def _write_meaning(w_path: Path) -> None:
    (w_path / M.LOGS_DIR).mkdir(exist_ok=True)
    (w_path / M.LOGS_DIR / "measures_meaning.json").write_text(
        json.dumps(MEASURES_MEANING, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def _origin_class(tot: Counter[str]) -> str:
    """문서 metadata.origin_method 에서 유도한 manifest 출처 등급 — 모두 같으면 그 값, 섞이면 mixed, 없으면 human."""
    vals = {k[len("origin.") :] for k, v in tot.items() if k.startswith("origin.") and v}
    if not vals:
        return "human"
    return vals.pop() if len(vals) == 1 else "mixed"


# ───────────────────────────── clean ─────────────────────────────


def run_clean(bundle: dict[str, Any], out: Path, run_dir: Path, t0: float) -> dict[str, Any]:
    base_rss = extrap.rss_now_mb()
    raw = dict(bundle.get("params") or {})
    name = (bundle.get("outputs") or {}).get(checks.ROLE_CLEAN)
    if not isinstance(name, str) or not name:
        raise Fail(
            "param_invalid",
            "params 꾸러미에 outputs.clean(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
        )
    findings, ctx = checks.precheck(raw, out, command="clean", key_of=make_key_of("clean", name))
    if findings:
        raise _precheck_fail(findings)
    assert ctx.params is not None and ctx.key is not None and ctx.body is not None
    params, key, body = ctx.params, ctx.key, ctx.body
    knobs = test_knobs()
    if ctx.hit is not None and knobs is None:
        K.record(out, key, ctx.hit)
        return {
            checks.ROLE_CLEAN: ctx.hit.relative_to(out).as_posix(),
            "cached": {checks.ROLE_CLEAN: True},
        }
    prep = CL.prepare(ctx)
    fixed_rss = extrap.rss_now_mb()
    part = P.Partial(out, key, "clean")
    st_plan: Counter[str] = Counter()
    # 재묶음 원천의 임시 자리 — 끝난 표가 있으면 재개 때 다시 만들지 않음
    regroup_spool = part.root / "regroup"
    entries = CL.plan_entries(
        prep.run,
        prep.body_dir,
        prep.qa_dirs,
        prep.sample,
        st_plan,
        subset=prep.subset,
        spool_dir=regroup_spool,
    )
    crash_after = _crash_after(knobs)

    def on_crash() -> None:
        print(f"{TOOL}: 시험용 중단({BREAK_ENV}={knobs})", file=sys.stderr, flush=True)
        os._exit(CRASH_EXIT)

    try:
        results = CL.stream_shards(
            entries,
            part,
            key,
            int(params.shard_docs or 10000),
            prep.run,
            workers=_workers(params),
            crash_after=crash_after,
            on_crash=on_crash,
        )
    except CL.InputFailError as e:
        raise Fail("input_invalid", str(e)) from e
    tot = CL.merge_counters([r["tot"] for r in results])
    info = post.clean_info(ctx, prep.run, st_plan)
    meas = MS.clean_measures(tot, info)
    # 차단 게이트 — 남은 수가 0 이 아니면 manifest 를 쓰지 않고 남은 자리 목록을 run 자리에
    if any(
        tot[f"gate_chars.{c}"] or tot[f"gate_items.{c}"]
        for c in ("char", "symbol", "jamo", "markup", "mask", "space", "page")
    ):
        _gate_failure(run_dir, results, tot)
    # 속성 사이드카 — 어느 샤드에서 한 번도 안 나온 이름도 줄 수를 맞춰 채움
    names = sorted({n for r in results for n in r["attr_names"]})
    for r in results:
        fname = f"shard_{r['idx']:06d}.jsonl.zst"
        for nm in names:
            f = part.dir / "attributes" / f"pmodel__prep__{nm}" / fname
            if not f.is_file():
                w = ShardWriter(f)
                for did in r["ids"]:
                    w.write({"id": did, "attributes": {}})
                w.close()
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    if any(r["docs"] for r in results):
        (w.path / "documents").mkdir()
        for r in results:
            if r["docs"]:
                fname = f"shard_{r['idx']:06d}.jsonl.zst"
                shutil.copyfile(part.dir / "documents" / fname, w.path / "documents" / fname)
                for nm in names:
                    dst = w.path / "attributes" / f"pmodel__prep__{nm}"
                    dst.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(
                        part.dir / "attributes" / f"pmodel__prep__{nm}" / fname, dst / fname
                    )
    M.write_resolved_config(w.path, body=body)
    CL.write_dropped_docs(
        w.path, results
    )  # postcheck 가 다시 유도한 목록과 대조(prep.docs_accounted)
    sample = None
    if prep.sample is not None:
        sample = {
            "limit": prep.sample.limit,
            "units_in": prep.sample.units_in_docs,
            "units_taken": st_plan["in_docs"],
            "select_units_in": prep.sample.select_units_in,
            "select_units_taken": len(prep.sample.taken),
            "registry_units_added": prep.sample.registry_units_added,
        }
        if prep.sample.risk_summary:
            sample["risk"] = prep.sample.risk_summary
            sample["no_extrapolation"] = (
                "위험 모양 층화 몫이 포함되어 무작위 표본 비율로 외삽하지 않음"
            )
    _finish_measures(
        meas,
        sample=sample,
        wall=time.monotonic() - t0,
        rss=_peak_rss_mb(),
        base_rss=base_rss,
        bound=params.max_rss_mb,
        knobs=knobs,
    )
    if meas[MS.NS + "memory_mb"]["over_bound"]:
        print(
            f"{TOOL}: 경고 — 메모리 peak {meas[MS.NS + 'memory_mb']['peak']} MB 가 상한 {params.max_rss_mb} MB 를 넘음(실패 아님 — 상한은 파일럿 뒤 조정)",
            file=sys.stderr,
        )
    timing: dict[str, float] = {}
    probs = post.postcheck(
        w.path, out=out, measures=meas, params_raw=body["params"], timing=timing, body=body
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
    meas[MS.NS + "wall_seconds"] = round(time.monotonic() - t0, 3)
    meas[MS.NS + "peak_rss_mb"] = _peak_rss_mb()
    if sample is not None and "risk" not in sample:
        up = extrap.upstream_basis(
            [(a.m, a.dir) for a in (ctx.body_in, ctx.reg_in) if a is not None]
        )
        fixed = (ctx.r1_started or t0) - t0
        inherits = bool(
            ctx.sample_inputs
            and sample["units_taken"]
            and sample["units_in"] / sample["units_taken"] == 1.0
        )
        if not inherits:
            fixed += ctx.r1_seconds + prep.sample_seconds + timing.get("r3_seconds", 0.0)
        meas[MS.NS + "extrapolated_full"] = extrap.extrapolate(
            sample,
            by="문서",
            wall=meas[MS.NS + "wall_seconds"],
            peak=meas[MS.NS + "peak_rss_mb"],
            base=base_rss,
            inputs_sample=ctx.sample_inputs,
            upstream=up[0] if up else None,
            upstream_by=up[1] if up else None,
            fixed_seconds=fixed,
            fixed_rss_mb=fixed_rss,
        )
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    _write_meaning(w.path)
    # 문서 단위 흔적(logs — 산출 정체성 밖)
    rw = ShardWriter(w.path / M.LOGS_DIR / "removed_by_doc.jsonl.zst")
    for r in results:
        f = part.dir / f"removed_{r['idx']:06d}.jsonl"
        if f.is_file():
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rw.write(json.loads(line))
    rw.close()
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} clean -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: getattr(params, k) for k in CACHE_IGNORE},
    )
    bi = ctx.body_in
    assert bi is not None
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": P.resumed_from(part),
            "derivation_key": key,
            "name": name,
            "type": checks.OUT_CLEAN,
            "provenance_class": _origin_class(tot),
            "parents": parents_of(ctx),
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
            "rights": _rights_of(bi.m, ctx.qa_in.m if ctx.qa_in else None),
            "measures": M.MEASURES_NAME,
        }
    )
    if knobs is None:
        K.record(out, key, final)
    if not P.cleanup(out, key):
        print(f"{TOOL}: 경고 — 부분 산출물(_partial)을 지우지 못함(산출물은 완성)", file=sys.stderr)
    return {
        checks.ROLE_CLEAN: final.relative_to(out).as_posix(),
        "cached": {checks.ROLE_CLEAN: False},
    }


def _workers(params: PrepParams) -> int:
    """작업자 수(0 = 자동: CPU 의 절반, 최대 8). 결과는 작업자 수와 무관(샤드 경계·문서 줄 같음 — cache_ignore)."""
    n = params.num_workers
    return n if n else max(1, min(8, (os.cpu_count() or 2) // 2))


def _gate_failure(run_dir: Path, results: list[dict[str, Any]], tot: Counter[str]) -> None:
    rows: list[list[Any]] = [x for r in results for x in r["gate_left"]]
    lines = CL.gate_left_lines(rows)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "gate_left.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in lines),
        encoding="utf-8",
    )
    fails = []
    for cls in ("char", "symbol", "jamo", "markup", "mask", "space", "page"):
        n_c, n_i = tot[f"gate_chars.{cls}"], tot[f"gate_items.{cls}"]
        if not (n_c or n_i):
            continue
        ex = next((x for x in lines if x["class"] == cls), None)
        docs = len({x["id"] for x in lines if x["class"] == cls})
        fix = {
            "char": "그 글자를 바꿀 글자가 있으면 `clean_tables/char_map.tsv`(PUA 면 그 원천의 `pua_<계통>.tsv`)에, 남겨야 할 기호면 `symbol_keep.tsv` 에 한 줄을 더하고 해시를 고친 뒤(§17.3.1 순서) 다시 실행합니다",
            "symbol": "그 글자를 바꿀 글자가 있으면 `clean_tables/char_map.tsv` 에, 남겨야 할 기호면 `symbol_keep.tsv` 에 한 줄을 더하고 해시를 고친 뒤 다시 실행합니다",
            "jamo": "이 원천이 옛 한글 원천이 아니면 설정 `clean.source_rules.<원천>` 에 `restore_jamo: true` 를 더합니다(옛 한글이면 더하지 않음)",
            "markup": "태그로 잡힌 것이 원천의 양식 칸이면 `clean.source_rules.<원천>.form_field_tags` 에, 진짜 HTML 이면 `html_elements.txt` 에 요소 이름이 있는지 봅니다. 풀지 못한 엔터티 꼴 `&<이름>;` 이 원천의 글(옛 인쇄 약어 등)이면 `entity_keep.tsv` 에 그 이름과 근거를 더하고 해시를 고친 뒤(§17.3.1 순서) 다시 실행합니다",
            "mask": "대응표에 없는 가림 표지가 있습니다. `recipes/police/clean_tables/mask_tag_map.tsv` 에 그 표지를 8종 가운데 하나(또는 `delete`)로 대응시키는 줄을 더하고 해시를 고친 뒤(§17.3.1 순서) 다시 실행합니다. 가림 표지가 아니라 원천의 글(약어·이름표 — `<OECD>` 같은 꼴)이면 그 표지를 `keep` 으로 적습니다(그 원천의 표지 대부분이 글이면 `mask_tags` 선언을 다시 봅니다)",
            "space": "도구 결함입니다(규칙이 고정점에 이르지 못함) — `<run_dir>/gate_left.jsonl` 을 붙여 구현 담당에게 알립니다",
            "page": "도구 결함입니다(규칙이 고정점에 이르지 못함) — `<run_dir>/gate_left.jsonl` 을 붙여 구현 담당에게 알립니다",
        }[cls]
        msg = f"정제 뒤 학습 글에 남으면 안 되는 것이 `{cls}` 에 {n_i} 개 남았습니다(문서 {docs} 개{', 예 ' + ex['id'] + ' 의 ' + str(ex['what']) if ex else ''}). 무엇이 남았는지는 `<run_dir>/gate_left.jsonl` 에 있습니다. {fix}"
        if cls == "mask":
            seen = sorted({x["what"] for x in lines if x["class"] == "mask"})
            msg += f" — 남은 표지 {seen[:10]}"
        fails.append(
            {
                "item": "prep.hygiene_gate",
                "error": "postcheck_failed",
                "message": msg,
                "recovery": recovery("postcheck_failed"),
            }
        )
    raise Fail("postcheck_failed", "; ".join(f["message"][:200] for f in fails), fails)


# ───────────────────────────── 명령 ─────────────────────────────


def _status(run_dir: Path, sample: bool, doc: dict[str, Any]) -> None:
    _write_json(run_dir / ("status.sample.json" if sample else "status.json"), doc)


def cmd_run(a: argparse.Namespace) -> int:
    t0 = time.monotonic()
    command = a.command
    out = Path(a.out).resolve()
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 꾸러미를 읽지 못함 — {e}", file=sys.stderr)
        return exit_code("param_invalid")
    raw = bundle.get("params") or {}
    sample = raw.get("limit") is not None or raw.get("sample") is not None
    run_dir = Path(a.run_dir)
    role = ROLE_BY_COMMAND[command]
    if getattr(a, "check_only", False):
        from . import checkonly

        if not a.report:
            print(f"{TOOL}: param_invalid: --check-only에는 --report가 필요합니다", file=sys.stderr)
            return exit_code("param_invalid")
        destination = Path(a.report).resolve()
        if destination == out or destination.is_relative_to(out):
            print(
                f"{TOOL}: param_invalid: 검사 보고는 실제 output 밖에 저장합니다", file=sys.stderr
            )
            return exit_code("param_invalid")
        result = checkonly.run_check_only(bundle, out, scratch_dir=run_dir)
        checkonly.write_report(destination, result, out)
        print(f"{TOOL}: 전체 검사 {'통과' if result['ok'] else '실패'} — 산출 승격 없음")
        if result["ok"]:
            return 0
        failures = result.get("failures") or []
        return exit_code(failures[0]["error"]) if failures else 1
    if getattr(a, "report", None):
        print(f"{TOOL}: param_invalid: --report는 --check-only에서만 씁니다", file=sys.stderr)
        return exit_code("param_invalid")
    if a.precheck_only:  # status.json 을 쓰지 않음(spine.md §5.4) — 실패면 precheck.json(공통 §A1)
        findings, _ctx = checks.precheck(raw, out, command=command)
        for x in findings:
            print(
                f"{TOOL}: {x.error}: [{x.item}] {x.message}\n  → {recovery(x.error)}",
                file=sys.stderr,
            )
        if not findings:
            print(f"{TOOL}: 시작 전 검사 통과 — 같은 명령을 --precheck-only 없이 돌립니다")
            (run_dir / "precheck.json").unlink(missing_ok=True)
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
        if command == "clean":
            res = run_clean(bundle, out, run_dir, t0)
        else:
            from . import cross_run

            res = cross_run.run_cross(bundle, out, run_dir, t0)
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
        print(f"{TOOL}: 끝 — {res[role]}{' (재사용)' if res['cached'][role] else ''}")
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
    probs = post.postcheck(d, out=Path(a.out).resolve() if a.out else None)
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


def cmd_join_dictionary(a: argparse.Namespace) -> int:
    from .joinbuild import main as build

    return build(a)


def cmd_dev(a: argparse.Namespace) -> int:
    from . import devtools  # noqa: PLC0415 — 개발 명령에서만

    return devtools.main(a)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="pmodel_prep", description="정제(clean·cross) — docs/tools/prep.md"
    )
    sub = ap.add_subparsers(dest="command", required=True)
    jd = sub.add_parser("build-join-dictionary", help="승인 학습 입력에서 결정적 쪽 이음 사전 생성")
    jd.add_argument("--params", required=True)
    jd.add_argument("--destination", required=True)
    jd.set_defaults(func=cmd_join_dictionary)
    for cmd, helptext in (
        ("clean", "원천 하나의 text·md → clean_text_jsonl"),
        ("cross", "정제 산출 여럿 → 표시 겹 clean_marks"),
    ):
        c = sub.add_parser(cmd, help=helptext)
        c.add_argument("--params", required=True)
        c.add_argument("--out", required=True)
        c.add_argument("--run-dir", required=True)
        c.add_argument("--corpus-dir")
        mode = c.add_mutually_exclusive_group()
        mode.add_argument("--precheck-only", action="store_true")
        if cmd == "clean":
            mode.add_argument(
                "--check-only",
                action="store_true",
                help="전체 정제·게이트·postcheck 후 임시 파일 제거; 산출 승격 없음",
            )
            c.add_argument("--report", help="check-only 수치 보고 JSON(실제 output 밖)")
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
    ts = sub.add_parser("toolspec", help="PrepParams → tool.toml [parameters] 생성·대조(개발용)")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true")
    ts.add_argument("--sync-copies", action="store_true")
    ts.set_defaults(func=cmd_toolspec)
    for dev, helptext in (
        ("pairs", "근접 중복 쌍을 나란히(화면에만)"),
        ("adsample", "광고성 적중 구간별 표본(화면에만)"),
        ("removed", "지운 양을 문서·칸별로 모아 보기"),
    ):
        d = sub.add_parser(dev, help=helptext + "(개발용)")
        d.add_argument("path", help="산출 경로(<out>/prep/<이름>/<id12>)")
        d.add_argument("--n", type=int, default=10)
        d.add_argument("--top", type=int, default=10)
        d.add_argument("--class", dest="cls", default=None)
        d.set_defaults(func=cmd_dev)
    a = ap.parse_args(argv)
    return int(a.func(a))
