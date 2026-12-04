# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, N812, N818 — 명령 줄 도구(사람용 줄)·모듈 한 글자 별칭·계약 예외 이름(Fail)
"""mix 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1).

    python -m pmodel_mix cpt --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_mix count --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]   # 판 4 — 토큰 셈(§14), binidx 를 쓰지 않음
    python -m pmodel_mix postcheck <산출물 디렉터리> [--out <출력 루트>]   # 개발용 — 기존 산출물 단독 재검사
    python -m pmodel_mix toolspec [--check|--write|--sync-copies]

끝 코드: 0 성공, 1 실행·postcheck 실패, 2 시작 전 검사·입력·설정 실패(tool.toml [errors]).
시험용 손잡이(env, 산출물 정체성 밖 — 공통 §A6): PMODEL_MIX_BREAK=crash_after_chunks:<n>(새로 쓴 조각 n 개 뒤 끝 코드 75 로
죽음 — 재개 시험). 켜진 실행은 measure mix.test_knobs 에 적고 캐시 재사용·키 포인터를 쓰지 않음(spine S6).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import sys
import time
import traceback
from collections import Counter
from pathlib import Path
from typing import Any

import zstandard

from . import FROZEN_CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, extrap
from . import artifacts as A
from . import binidx as B
from . import partial as P
from . import rules as R
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import Fail, exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, MixParams
from .shards import write_jsonl_zst

_ITEM_RECOVERY = {
    # 판 2(mix.md §13.1-6): 입력이 derive 판 1 산출물이라 제목이 없음 — 일반 안내보다 구체적으로
    "inputs.title_coverage": "학습 과제 산출물을 지금 derive 판으로 다시 만듭니다(`pmodel run derive_train` 으로 제목이 실린 학습 과제를 만들고 승인한 뒤 이 명령을 다시 돌립니다)",
    # 판 6(§18.3)·판 7(§19.7) — 같은 오류 이름(input_invalid)에 검사별로 더 구체적인 회복
    "inputs.registry_v01_contains": "보존 목록 v0.1 과 차단목록 v0.1 을 같은 pbench final 실행의 승인 산출로 맞춥니다 — `pmodel show holdout_v01`",
    "inputs.blocklist_parent": "보존 목록 v0.1 과 차단목록 v0.1 을 같은 pbench final 실행의 승인 산출로 맞춥니다 — `pmodel show holdout_v01`",
    "inputs.blocklist_add_derived_only": "덧붙는 차단목록은 문항 단위 파생 층만 받습니다(생성 갈래 blocklist-gen-v01 — id 층 0 줄). 레시피의 blocklist_add 를 그 산출로 고칩니다 — `pmodel show holdout_v01`",
    "inputs.instruction_types_excluded": "지시학습 레코드(sft_jsonl·synthetic_sft_jsonl)는 사전학습 문답 자리에 넣을 수 없습니다. 지시학습 자료는 sft 혼합 단계(mix sft) 입력으로 옮깁니다",
}


def _recovery_of(x) -> str:
    return _ITEM_RECOVERY.get(x.item) or recovery(x.error)


SRC_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[3]
DOCS_PER_CHUNK = 10_000  # 부분 산출물 조각 경계(문서 순서 + 이 값만 — 산출물 바이트와 무관)
ENCODE_BATCH = 256
STAGE = "cpt"
CRASH_EXIT = 75
BREAK_ENV = "PMODEL_MIX_BREAK"


def test_knobs() -> dict[str, str] | None:
    """시험 손잡이 env 를 읽는 유일한 자리(공통 §A6) — 꺼져 있으면 None."""
    v = os.environ.get(BREAK_ENV)
    return {BREAK_ENV: v} if v else None


def _crash_after(knobs: dict[str, str] | None) -> int:
    v = (knobs or {}).get(BREAK_ENV, "")
    return int(v.split(":", 1)[1]) if v.startswith("crash_after_chunks:") else 0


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
    import importlib.metadata  # noqa: PLC0415

    try:
        tv = importlib.metadata.version("tokenizers")
    except importlib.metadata.PackageNotFoundError:
        tv = "missing"
    return {"tokenizers": tv, "zstandard": zstandard.__version__}


def _one_role(rows: list[dict[str, Any]]) -> str:
    roles = sorted({rw["doc_role"] for rw in rows})
    return roles[0] if len(roles) == 1 else ("corpus" if not roles else "mixed")


def parents_of(params: MixParams, command: str = checks.CPT) -> list[dict[str, str]]:
    out = [{"role": "corpus", "content_id": r.content_id} for r in params.corpus]
    if command == checks.CPT:
        out += [{"role": "derived", "content_id": r.content_id} for r in params.derived]
    out += [
        {"role": k, "content_id": getattr(params, k).content_id}
        for k in (
            ("registry", "blocklist", "tokenizer")
            if command == checks.CPT
            else ("registry", "tokenizer")
        )
    ]
    if params.marks is not None:
        out.append({"role": "marks", "content_id": params.marks.content_id})
    return out


def body_and_key(
    params: MixParams, tokenizer_line: str | None, command: str = checks.CPT
) -> tuple[dict[str, Any], str]:
    p = params.model_dump(mode="json")
    if (
        command == checks.COUNT
    ):  # count 는 과제·차단목록을 받지 않음 — 빈 값은 본문에 넣지 않음(cpt 본문은 그대로)
        p.pop("derived")
        p.pop("blocklist")
    if not params.excluded_sources:
        p.pop("excluded_sources")
    if params.marks is None:
        p.pop("marks")
    if not params.exclude_surrogate:
        p.pop("exclude_surrogate")
    if params.doc_sample_share >= 1.0 or command == checks.COUNT:
        # 표집이 꺼졌으면 두 키 모두 본문에서 뺌 — 기본 실행의 params_hash·resolved_config 가 표집 도입 전과 같음(seed 는 표집이 켜졌을 때만 뜻이 있음)
        p.pop("doc_sample_share")
        p.pop("doc_sample_seed")
    for k in CACHE_IGNORE:
        p.pop(k, None)
    body = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": checks.ROLE if command == checks.CPT else checks.COUNT_ROLE,
        "command": command,
        "contract_version": FROZEN_CONTRACT_VERSION,
        "params": p,
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": {},
    }
    key = M.derivation_key(
        parents=parents_of(params, command),
        params_hash=M.params_hash(p),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine="builtin",
        engine_versions=engine_versions(),
        contract_version=FROZEN_CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], ROOT),
        image_digest=None,
        tokenizer_line=tokenizer_line,
        chat_line=None,
        seed=None,
    )
    return body, key


def _precheck_fail(findings: list[checks.Finding]) -> Fail:
    msg = "; ".join(f"[{x.item}] {x.message}" for x in findings[:8])
    return Fail(
        findings[0].error,
        msg,
        [
            {"item": x.item, "error": x.error, "message": x.message, "recovery": _recovery_of(x)}
            for x in findings
        ],
    )


def title_alert(measures: dict[str, Any], threshold: float) -> str | None:
    """현재 파생 계약에서 제목 필수인 법령 기록만 분모로 삼는다. 극성 과제는 제목이 없다."""
    total = sum(v["with_title"] for v in measures.get("mix.title_coverage", {}).values())
    dropped = measures.get("mix.blocklist_dropped_by_kind", {}).get("title_answer", 0)
    if total and dropped / total > threshold:
        return f"mix: 알림 — 제목 열쇠로 학습 기록 {dropped}/{total}건({dropped / total:.1%}) 제외, 알림 기준 {threshold:.1%} 초과. 제외 사례를 검토합니다(실행은 계속)."
    return None


def cpt_meaning() -> dict[str, Any]:
    return {
        **MEASURES_MEANING,
        "names": {n: m for n, m in MEASURES_MEANING["names"].items() if n in checks.CPT_MEASURES},
    }


def run_cpt(bundle: dict[str, Any], out: Path, t0: float) -> dict[str, Any]:
    base_rss = extrap.rss_now_mb()  # 입력을 읽기 전(파이썬·의존 import 몫 — 공통 §A3 base_rss_mb)
    raw = dict(bundle.get("params") or {})
    name = (bundle.get("outputs") or {}).get(checks.ROLE)
    if not isinstance(name, str) or not name:
        raise Fail(
            "param_invalid",
            "params 꾸러미에 outputs.binidx(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
        )

    def key_of(ctx: checks.Ctx) -> tuple[str, dict[str, Any]]:
        b, k = body_and_key(ctx.params, ctx.tokenizer_line)  # type: ignore[arg-type]
        return k, b

    key_of.name = name  # type: ignore[attr-defined]
    findings, ctx = checks.precheck(raw, out, key_of=key_of)
    if findings:
        raise _precheck_fail(findings)
    assert (
        ctx.params is not None
        and ctx.key is not None
        and ctx.body is not None
        and ctx.audit is not None
    )
    params, key, body = ctx.params, ctx.key, ctx.body
    knobs = test_knobs()
    if ctx.hit is not None and knobs is None:
        if note := title_alert(
            json.loads((ctx.hit / M.MEASURES_NAME).read_text()), params.title_answer_alert_share
        ):
            print(note, file=sys.stderr)
        K.record(out, key, ctx.hit)
        return {checks.ROLE: ctx.hit.relative_to(out).as_posix(), "cached": {checks.ROLE: True}}
    from tokenizers import Tokenizer  # noqa: PLC0415 — 엔진 라이브러리(precheck tokenizer.probes_match 가 있음을 확인)

    tok = Tokenizer.from_file(str(ctx.tok_dir / "tokenizer.json"))  # type: ignore[operator]
    # 외삽 고정 몫 ①(mix.md §13.2) — t0 → 첫 입력 문서를 읽기 직전. 통제 입력(registry·blocklist·tokenizer)은 표본 비율과 무관
    fixed_a, fixed_rss = round(time.monotonic() - t0, 3), extrap.rss_now_mb()
    eos = int(
        ctx.audit["doc_sep_id"]
    )  # 문서 구분 토큰(공통 §A8, D2-0189 ⑩ — 대화 끝 eos_id 가 아님)
    prefix = list(
        ctx.bos_prefix or []
    )  # 문서 머리 BOS 접두(판 5, D2-0419) — 빈 목록이면 판 4 와 바이트 같음
    part = P.Partial(out, key, STAGE)
    crash_after = _crash_after(knobs)
    written = 0
    datasets: list[dict[str, Any]] = []
    led_by: dict[str, dict[str, Any]] = {}
    sampling = params.doc_sample_share < 1.0
    reasons = R.drop_reasons(sampling)
    sample_in = sample_taken = 0
    kinds: Counter[str] = Counter()
    title_cov: dict[str, dict[str, int]] = {}
    prep_view = {}
    for x in [*ctx.of("corpus"), *ctx.of("derived")]:
        st: dict[str, Any] = {}
        items, n_all = checks.dataset_items(x, ctx, st)
        prep_view[x.name] = st.get("prep_view", {})
        if x.role == "derived":
            kinds.update(st["block_kinds"])
            title_cov[x.name] = {"records": st["records"], "with_title": st["with_title"]}
        sample_in += n_all
        sample_taken += len(items)
        drops = dict.fromkeys(reasons, 0)
        for _i, why, _t, _r in items:
            if why:
                drops[why] += 1
        keep = [(i, t, r) for i, why, t, r in items if why is None]
        lengths: list[int] = []
        rows: list[dict[str, Any]] = []
        chars = 0
        files: list[str] = []
        for c in range(0, max(1, -(-len(keep) // DOCS_PER_CHUNK))):
            chunk = keep[c * DOCS_PER_CHUNK : (c + 1) * DOCS_PER_CHUNK]
            if not chunk:
                break
            rname = f"{x.name}.c{c:06d}"
            fname = f"{rname}.bin"
            sig = (
                "sha256:"
                + hashlib.sha256(
                    (key + "\n" + rname + "\n" + "\n".join(i for i, _t, _r in chunk)).encode(
                        "utf-8"
                    )
                ).hexdigest()
            )
            r = part.done(rname, sig)
            if r is None:
                part.claim(rname, sig)
                ids: list[int] = []
                ln: list[int] = []
                for b in range(0, len(chunk), ENCODE_BATCH):
                    batch = chunk[b : b + ENCODE_BATCH]
                    for enc in tok.encode_batch(
                        [t for _i, t, _r in batch], add_special_tokens=False
                    ):
                        seq = B.doc_tokens(prefix, enc.ids, eos)
                        ids += seq
                        ln.append(len(seq))
                part.write_file(fname, B.tokens_bytes(ids))
                r = part.complete(
                    rname,
                    sig,
                    {"lengths": ln, "chars": sum(len(t) for _i, t, _r in chunk)},
                    [fname],
                )
                written += 1
                if crash_after and written >= crash_after:
                    print(
                        f"{TOOL}: 시험용 중단({BREAK_ENV}={knobs})",
                        file=sys.stderr,
                        flush=True,
                    )
                    os._exit(CRASH_EXIT)
            files.append(fname)
            base = len(lengths)
            lengths += r["lengths"]
            chars += int(r["chars"])
            rows += [
                {
                    "dataset": x.name,
                    "index": base + k,
                    "doc_id": i,
                    "tokens": r["lengths"][k],
                    "doc_role": role,
                }
                for k, (i, _t, role) in enumerate(chunk)
            ]
        datasets.append(
            {
                "name": x.name,
                "path": f"data/{x.name}",
                "docs": len(lengths),
                "tokens": sum(lengths),
                "parent_role": x.role,
                "doc_role": _one_role(rows),
                "_lengths": lengths,
                "_rows": rows,
                "_files": files,
                "_chars": chars,
            }
        )
        led_by[x.key] = {"in": len(items), "out": len(keep), "dropped": drops}
    total = sum(ds["tokens"] for ds in datasets)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    (w.path / "data").mkdir()
    all_rows: list[dict[str, Any]] = []
    for ds in datasets:
        with open(w.path / f"{ds['path']}.bin", "wb") as fh:
            for fname in ds["_files"]:
                fh.write((part.dir / fname).read_bytes())
        (w.path / f"{ds['path']}.idx").write_bytes(B.index_bytes(ds["_lengths"]))
        all_rows += ds["_rows"]
    write_jsonl_zst(w.path / "docs.jsonl.zst", all_rows)
    doc_sample = (
        {"share": params.doc_sample_share, "seed": params.doc_sample_seed} if sampling else None
    )
    blend = {
        "format": checks.BLEND_FORMAT,
        "dtype": B.DTYPE,
        "tokenizer_line": ctx.tokenizer_line,
        "doc_sep_id": eos,
        "bos_prefix_ids": prefix,
        "seq_len_hint": None,
        "phase": checks.PHASE,
        "datasets": [
            {k: ds[k] for k in ("name", "path", "docs", "tokens", "parent_role", "doc_role")}
            | {"weight": (ds["tokens"] / total) if total else 0.0}
            for ds in datasets
        ],
    }
    if doc_sample is not None:  # 표집이 꺼진 실행은 칸 자체가 없음(판 5 산출물과 바이트 같음)
        blend["doc_sample"] = doc_sample
    (w.path / "blend.json").write_text(
        json.dumps(blend, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    M.write_resolved_config(w.path, body=body)
    dropped = {k: sum(v["dropped"][k] for v in led_by.values()) for k in reasons}
    sample = None
    if params.limit is not None:
        sample = {"limit": params.limit, "units_in": sample_in, "units_taken": sample_taken}
    meas: dict[str, Any] = {
        "mix.datasets": {
            ds["name"]: {
                "docs": ds["docs"],
                "tokens": ds["tokens"],
                "chars": ds["_chars"],
                "weight": (ds["tokens"] / total) if total else 0.0,
            }
            for ds in datasets
        },
        "mix.tokens_total": total,
        "mix.tokens_per_char": {
            ds["name"]: (
                round((ds["tokens"] - ds["docs"] * B.extra_per_doc(prefix)) / ds["_chars"], 4)
                if ds["_chars"]
                else None
            )
            for ds in datasets
        },
        "mix.blocklist_dropped": dropped["blocklist"],
        "mix.blocklist_dropped_by_kind": {k: kinds.get(k, 0) for k in R.BLOCK_KIND_ORDER},
        "mix.blocklist_residual": 0,
        "mix.title_coverage": title_cov,
        "mix.exclusions": {
            "exclude_doc": dropped["exclude_doc"],
            "registered_unit": dropped["registered_unit"],
        },
        "mix.ledger": {
            "in": sum(v["in"] for v in led_by.values()),
            "out": sum(v["out"] for v in led_by.values()),
            "dropped": dropped,
            "by_input": led_by,
            "tokens": {"out": total},
            **({"doc_sample": doc_sample} if doc_sample is not None else {}),
        },
        "mix.sample": sample,
        "mix.extrapolated_full": None,
        "mix.wall_seconds": None,
        "mix.peak_rss_mb": None,
        "mix.test_knobs": knobs,
    }
    timing: dict[str, float] = {}
    if note := title_alert(meas, params.title_answer_alert_share):
        print(note, file=sys.stderr)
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
    wall = round(time.monotonic() - t0, 3)
    meas["mix.wall_seconds"], meas["mix.peak_rss_mb"] = wall, _peak_rss_mb()
    if sample is not None:
        data_in = [*ctx.of("corpus"), *ctx.of("derived")]
        up = extrap.upstream_basis((x.manifest, x.dir) for x in ctx.inputs)
        meas["mix.extrapolated_full"] = extrap.extrapolate(
            sample,
            by="문서",
            wall=wall,
            peak=meas["mix.peak_rss_mb"],
            base=base_rss,
            inputs_sample=all(A.is_sample(x.manifest, x.dir) for x in data_in),
            upstream=up[0] if up else None,
            upstream_by=up[1] if up else None,
            fixed_seconds=fixed_a + timing.get("retokenize_seconds", 0.0),  # ① + ②(mix.retokenize)
            fixed_rss_mb=fixed_rss,
        )
    assert set(meas) == checks.CPT_MEASURES
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
    if params.marks is not None:
        (w.path / M.LOGS_DIR / "prep_view.json").write_text(
            json.dumps(prep_view, ensure_ascii=False, sort_keys=True) + "\n"
        )
    (w.path / M.LOGS_DIR / "measures_meaning.json").write_text(
        json.dumps(cpt_meaning(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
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
            "contract_version": FROZEN_CONTRACT_VERSION,
            "resumed_from": P.resumed_from(part),
            "derivation_key": key,
            "name": name,
            "type": checks.OUT_TYPE,
            "provenance_class": "derived",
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
            "tokenizer_line": ctx.tokenizer_line,
            "chat_line": None,
            "rights": A.rights_min(
                [x.manifest.get("rights") or {} for x in [*ctx.of("corpus"), *ctx.of("derived")]]
            ),
            "measures": M.MEASURES_NAME,
        }
    )
    post = checks.postcheck(
        final, out=out
    )  # manifest 를 쓴 뒤 files_sha256·files_listed 까지(통과 못 하면 결함 — 산출물은 이미 있음)
    if post:
        print(f"{TOOL}: 경고 — commit 뒤 재검사 실패 {post[:3]}", file=sys.stderr)
    if knobs is None:  # 시험 손잡이가 켜진 실행은 캐시 포인터를 남기지 않음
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
        findings, _ctx = checks.precheck(raw, out, command=a.command)
        for x in findings:
            print(
                f"{TOOL}: {x.error}: [{x.item}] {x.message}\n  → {_recovery_of(x)}",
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
                        "recovery": _recovery_of(x),
                    }
                    for x in findings
                ],
            },
        )
        return code
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        if a.command == checks.COUNT:
            from . import census  # noqa: PLC0415 — count 에서만(census 가 cli 를 부름 — 순환 방지)

            res = census.run_count(bundle, out, t0)
            role = checks.COUNT_ROLE
        elif a.command in (checks.SFT, checks.SFT_INSTRUCT):
            from . import sftmix  # noqa: PLC0415 — sft 에서만(sftmix 가 cli 를 부름 — 순환 방지)

            res = sftmix.run_sft(bundle, out, t0, command=a.command)
            role = sftmix.ROLE
        elif a.command in checks.OV_COMMANDS:
            from . import ovmix  # noqa: PLC0415 — sft-pick·sft-overlay 에서만(순환 방지)

            res = ovmix.run(bundle, out, t0, a.command)
            role = ovmix.ROLE[a.command]
        elif a.command in checks.BLEND_COMMANDS:
            from . import blendmix  # noqa: PLC0415 — blend·blend-relevance 에서만(순환 방지)

            res = blendmix.run_blend(bundle, out, t0, command=a.command)
            role = blendmix.ROLE
        elif a.command == checks.RL:
            from . import rlmix  # noqa: PLC0415 — rl 에서만(순환 방지)

            res = rlmix.run_rl(bundle, out, t0)
            role = rlmix.ROLE
        elif a.command == checks.NEAR_ALLOW:
            from . import nearallow  # noqa: PLC0415 — near-allow 에서만(순환 방지)

            res = nearallow.run(bundle, out, t0)
            role = nearallow.ROLE
        elif a.command in checks.SWAP_COMMANDS:
            from . import swapmix  # noqa: PLC0415 — 교체 갈래 셋에서만(순환 방지)

            res = swapmix.run(bundle, out, t0, a.command)
            role = swapmix.ROLE[a.command]
        else:
            res = run_cpt(bundle, out, t0)
            role = checks.ROLE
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


RUN_COMMANDS: dict[str, str] = {
    "cpt": "정제 문서·학습 과제 → binidx(bin/idx + blend.json)",
    "count": "정제 문서 → 모델 토크나이저로 센 토큰 census(읽기만, binidx 를 쓰지 않음)",
    "sft": "지시학습 레코드(trainset·sftgen) → 설정 몫대로 고른 mixed_training_jsonl + 노출 장부(판 7, mix.md §19.4.2)",
    "sft-instruct-start": "C 갈래(공식 지시 모델 출발 가벼운 지시학습)의 혼합 S_C — sft 와 같은 입력·규칙, 경찰 몫 하한·일반 몫·총 건수만 다른 설정 키(판 9, mix.md §31.4)",
    "blend": "본 학습 CPT — 도메인 원문(반복 그룹별 등장)·조각마다 붙인 문답·되새김(채널 표) → binidx 구간 둘(판 7, mix.md §19.4.1)",
    "blend-relevance": "과목 관련성 재배합 시범 CPT — blend 와 같은 길에 관련성 등급(rel-1)·원천 간 같은 판결 하나(xdup-1)·담금질 문답 몫(aqa-1)·꼴 묶음 상한(판 14, mix.md §46·§46.10)",
    "rl": "강화학습 과제·선호 쌍(trainset) → 보존·차단을 다시 거른 mixed_rl_tasks + mixed_preference_jsonl + 노출 장부(판 7, mix.md §19.4.3)",
    "sft-pick": "승인된 지시학습 혼합 → sft 몫 표집과 같은 규칙(pick-1)으로 고른 표본(줄 바이트 그대로 · 판 12, mix.md §42.2)",
    "sft-overlay": "혼합 표본 + 자기 재작성 + 자기 생성 되새김 → 응답을 덧씌우고 되새김을 얹은 혼합(판 12, mix.md §42.3)",
    "near-allow": "두 교사 갈래 공통 표본 혼합 + 되새김 후보 + 다섯 평가 몫 지문 목록 → 근접 지문(ndb-1)에 걸리지 않은 허용 기록 id 집합(판 15, mix.md §54.3)",
    "swap-plan": "기준 혼합 + qgen 지시학습 응답 + 지문 목록 + 학생 토크나이저 → 교체 계획(층별 빠질·들어갈 짝 · 학습 전 판정 — 판 16, mix.md §55.2)",
    "swap-apply": "기준 혼합 + 교체 계획 + 대조군 trained-ids → 짝 자리만 바꾼 처리군 혼합(학습 전 판정 ok 일 때만 — 판 16, mix.md §55.2)",
    "swap-exposure": "교체 계획 + 두 갈래 trained-ids + 처리군 혼합 → 층별 실제 노출량·비교 성립 판정(읽기 전용 — 판 16, mix.md §55.2)",
}


def add_run_args(p: argparse.ArgumentParser) -> None:
    """spine 실행기가 모든 실행 명령에 넘기는 공통 인자(runner.py: --params·--out·--run-dir·--corpus-dir, 시작 전 검사면 --precheck-only).

    한 곳에서 붙여 명령마다 어긋나지 않게 한다 — 판 7·9 에 더한 sft·sft-instruct-start·blend·rl 이 --corpus-dir 를 빠뜨려
    `pmodel run` 이 argparse 끝 코드 2 로 멈춘 결함(mix.md §37). --corpus-dir 는 받기만 한다(mix 는 원천을 읽지 않음, 도구 틀 _frame 과 같은 꼴).
    """
    p.add_argument("--params", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--run-dir", required=True)
    p.add_argument("--corpus-dir")
    p.add_argument("--precheck-only", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="pmodel_mix", description="CPT 학습 데이터 조립(cpt → binidx) — docs/tools/mix.md"
    )
    sub = ap.add_subparsers(dest="command", required=True)
    for name, help_ in RUN_COMMANDS.items():
        r = sub.add_parser(name, help=help_)
        add_run_args(r)
        r.set_defaults(func=cmd_run)
    pc = sub.add_parser("postcheck", help="기존 산출물 단독 재검사(개발용)")
    pc.add_argument("artifact_pos", nargs="?", metavar="artifact")
    pc.add_argument("--artifact")
    pc.add_argument("--out")
    pc.set_defaults(func=cmd_postcheck)
    ts = sub.add_parser("toolspec", help="MixParams → tool.toml [parameters] 생성·대조(개발용)")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true")
    ts.add_argument("--sync-copies", action="store_true")
    ts.set_defaults(func=cmd_toolspec)
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    return int(a.func(a))
