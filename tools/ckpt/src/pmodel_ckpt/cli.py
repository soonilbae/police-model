# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS·VF)·계약 오류 이름(Fail); 명령 줄 출력
"""ckpt 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1). 명령 셋: fetch · import · gate(docs/tools/ckpt.md §13.1).

    python -m pmodel_ckpt fetch  --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]   # 네트워크 단계(승인한 1회)
    python -m pmodel_ckpt import --params … --out … --run-dir … [--precheck-only]                                         # 반입 — 오프라인
    python -m pmodel_ckpt gate   --params … --out … --run-dir … [--precheck-only]                                         # 칸 ⑤⑥ — 오프라인·torch 없음
    python -m pmodel_ckpt postcheck <산출물 디렉터리>        # 개발용: 완성된 산출물 단독 재검사
    python -m pmodel_ckpt toolspec [--check|--write]          # 개발용: [parameters] 생성·대조, errors·measures 사본 대조

params.json = spine 꾸러미 `{bundle_version, params, origin, recipe, outputs{역할: 이름}, stage, run_id}`(도구 단독 실행도 같은 꼴).
산출: fetch → receipt(model_receipt) · import → tokenizer(tokenizer_line)·checkpoint(checkpoint_hf, parent = tokenizer·영수증) · gate → gate(model_gate).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, gate, hubfetch, probes, stfile
from . import toolspec as TS
from ._vendor import keyindex
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .runtime import (
    ALL_ALLOW,
    Fail,
    peak_rss_mb,
    run_context_paths,
    sha256_file,
    write_json,
    write_json_atomic,
)

DEFAULT_OUTPUTS = {
    "import": {"tokenizer": "tokenizer", "checkpoint": "checkpoint"},
    "fetch": {"receipt": "receipt"},
    "gate": {"gate": "gate"},
}
TYPES = {
    "tokenizer": "tokenizer_line",
    "checkpoint": "checkpoint_hf",
    "receipt": "model_receipt",
    "gate": "model_gate",
}
#: 내용 없는 기록(영수증·관문)의 권리 — evaluate·store 만 allow(공통 §A9 의 「내용 없음」 + 외부 원천의 약관은 학습 후보 관문이 따로 봄)
META_ALLOW = {a: ("allow" if a in ("evaluate", "store") else "deny") for a in M.RIGHT_ACTIONS}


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
    command = body["command"]
    M.write_run_context(
        art,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=(
            f"pmodel tool {TOOL} {command} -c <같은 실행의 checkpoint 산출물>/{M.RESOLVED_CONFIG_NAME}"
            " — 이 산출물은 checkpoint 산출물의 resolved_config 로 함께 다시 만듭니다(본문은 model.tokenizer 만, CK-02)"
            if body["role"] == "tokenizer"
            else f"pmodel tool {TOOL} {command} -c {M.RESOLVED_CONFIG_NAME}"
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
    line: str | None,
    engine_versions: dict[str, str],
    rights: dict[str, str],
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
            "rights": dict(rights),
            "measures": M.MEASURES_NAME,
        }
    )


def _copy_tokenizer(dst: Path, cache_files: dict[str, Path], audit: dict[str, Any]) -> None:
    (dst / "tokenizer").mkdir(parents=True, exist_ok=True)
    for name, src in sorted(cache_files.items()):
        (dst / "tokenizer" / name).write_bytes(src.read_bytes())
    write_json(dst / "tokenizer-audit.json", audit)


class _PrecheckFailed(Exception):
    def __init__(self, failures: list[Any]) -> None:
        super().__init__(failures[0].message)
        self.failures = failures


def _plan_or_raise(bundle: dict[str, Any], out: Path, command: str) -> checks.Plan:
    names = {**DEFAULT_OUTPUTS[command], **(bundle.get("outputs") or {})}
    plan = checks.precheck(bundle.get("params") or {}, out, names=names, command=command)
    if plan.failures:
        raise _PrecheckFailed(plan.failures)
    assert plan.params is not None
    return plan


def _rights_for(p: checks.CkptParams) -> dict[str, str]:
    """권리 — 무작위 초기화는 내용 없는 난수 + Apache-2.0 토크나이저 파일이라 모두 allow, 들여온 가중치는 등록부 `actions`(없으면 evaluate·store 만 allow, §11.1)."""
    if p.model.kind == "random_init":
        return dict(ALL_ALLOW)
    acts = p.model.actions or {}
    return {a: acts.get(a, META_ALLOW[a]) for a in M.RIGHT_ACTIONS}


def _round(x: float | None, digits: int) -> float | None:
    return None if x is None else round(float(x), digits)


# ═════════════════════════════ fetch ═════════════════════════════


def run_fetch(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    plan = _plan_or_raise(bundle, out, "fetch")
    p = plan.params
    assert p is not None and p.model.repo and p.model.revision
    names = {**DEFAULT_OUTPUTS["fetch"], **(bundle.get("outputs") or {})}
    if "receipt" in plan.hits:  # 같은 revision 은 한 번만 받음 — 같은 키의 완성본 재사용
        return {
            "receipt": plan.hits["receipt"].relative_to(out).as_posix(),
            "cached": {"receipt": True},
        }
    repo, rev = p.model.repo, p.model.revision
    hub = hubfetch.get_hub()
    try:
        hub_files = hub.list_files(repo, rev)
    except Fail:
        raise
    except Exception as e:  # noqa: BLE001 — 허브 접근 예외를 오류 이름으로
        raise hubfetch.hub_error_to_fail(e) from e
    keep, skipped = hubfetch.plan_files(hub_files)
    snap = hubfetch.snapshot_dir(repo, rev)
    todo = [f for f in keep if not (snap / f.path).is_file()]
    need = int(sum(f.size for f in todo) * hubfetch.DISK_MARGIN)
    free = hubfetch.free_bytes(hubfetch.cache_root())
    if need > free:
        raise Fail(
            "insufficient_disk",
            f"받을 파일 {len(todo)}개의 크기 합 × {hubfetch.DISK_MARGIN} = {need / 2**30:.1f} GiB 가 HF 캐시 디스크의 여유 {free / 2**30:.1f} GiB 보다 큽니다 — 받은 것 없이 멈춥니다",
            item="fetch.disk",
        )
    downloaded = 0
    for f in todo:
        try:
            hub.download(repo, rev, f.path)
        except Fail:
            raise
        except Exception as e:  # noqa: BLE001
            raise hubfetch.hub_error_to_fail(e) from e
        downloaded += f.size
    receipt = hubfetch.build_receipt(repo, rev, snap, {f.path: f for f in hub_files}, keep)
    ev = plan.engine_versions
    key = plan.keys["receipt"]
    body = checks.resolved_body(p, "receipt", {})
    meas = dict.fromkeys(checks.FETCH_MEASURES)
    meas.update(hubfetch.receipt_measures(receipt, downloaded))
    meas["ckpt.wall_seconds"] = round(time.monotonic() - t0, 3)
    meas["ckpt.peak_rss_mb"] = peak_rss_mb()
    w = M.ArtifactWriter(out, tool=TOOL, name=names["receipt"])
    write_json(w.path / "receipt.json", receipt)
    hubfetch.write_card_copies(w.path, receipt, snap)
    ignored = {k: getattr(p, k) for k in checks.CACHE_IGNORE}
    _write_common(w.path, body, meas, bundle, argv, out, ignored)
    probs = checks.postcheck(w.path, "receipt", params=p, out=out)
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck.receipt")
    final = _commit(
        w,
        role="receipt",
        key=key,
        body=body,
        parents=[],
        line=None,
        engine_versions=ev,
        rights=META_ALLOW,
    )
    keyindex.record(out, key, final)
    if skipped:
        print(
            f"{TOOL}: 받지 않은 파일(pickle·실행 코드): {', '.join(sorted(x for v in skipped.values() for x in v))}"
        )
    return {"receipt": final.relative_to(out).as_posix(), "cached": {"receipt": False}}


# ═════════════════════════════ import ═════════════════════════════


def run_import(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    names = {**DEFAULT_OUTPUTS["import"], **(bundle.get("outputs") or {})}
    plan = _plan_or_raise(bundle, out, "import")
    p = plan.params
    assert p is not None and plan.audit is not None
    line, ev = plan.audit["line"], plan.engine_versions
    ignored = {k: getattr(p, k) for k in checks.CACHE_IGNORE}
    from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

    tok_hit, ck_hit = plan.hits.get("tokenizer"), plan.hits.get("checkpoint")
    if (
        tok_hit is not None and ck_hit is not None
    ):  # 둘 다 같은 derivation_key 의 완성본이 있음 — 재사용
        return {
            "tokenizer": tok_hit.relative_to(out).as_posix(),
            "checkpoint": ck_hit.relative_to(out).as_posix(),
            "cached": {"tokenizer": True, "checkpoint": True},
        }
    pretrained = plan.pretrained
    # 토크나이저 파일 목록 — 가중치를 들이면 스냅숏의 LICENSE* 첫째를 tokenizer/LICENSE 로(없으면 audit 에 absent 로 적음)
    cache_files = dict(plan.cache_files)
    audit = dict(plan.audit)
    if pretrained:
        lic = sorted((plan.receipt or {}).get("license_files") or [], key=lambda x: x["path"])
        if lic and plan.snapshot is not None:
            cache_files["LICENSE"] = plan.snapshot / lic[0]["path"]
        audit["source"] = {
            **audit["source"],
            "files": {n: sha256_file(pp) for n, pp in sorted(cache_files.items())},
        }
        audit["license_file"] = "LICENSE" if "LICENSE" in cache_files else "absent"
    else:
        audit["license_file"] = "LICENSE" if "LICENSE" in cache_files else None
    receipt_parent = (
        [{"role": "receipt", "content_id": plan.receipt_cid}]
        if pretrained and plan.receipt_cid
        else []
    )
    rights = _rights_for(p)
    measures: dict[str, Any] = dict.fromkeys(checks.IMPORT_MEASURES)
    measures["ckpt.vocab_size"] = audit["vocab_size"]
    measures["ckpt.tokenizer_line"] = line

    def finish_measures() -> dict[str, Any]:
        measures["ckpt.wall_seconds"] = round(time.monotonic() - t0, 3)
        measures["ckpt.peak_rss_mb"] = peak_rss_mb()
        return dict(measures)

    # ── ③ 순전파·④ 왕복을 먼저 통과시킨다(통과한 것만 낸다 — 실패하면 어떤 산출물도 commit 하지 않음) ──
    w = M.ArtifactWriter(out, tool=TOOL, name=names["checkpoint"])
    if pretrained:
        # 봉인 예외(D2-0716 ②): BOS 접두·출처를 토크나이저 산출을 쓰기 전에 한 번 정함 — 틀 머리일 때만 audit 에 칸(두 산출 모두)
        bos = _bos_rule(w.path, cache_files, p)
        if bos[1] is not None:
            audit[probes.BOS_PREFIX_KEY] = {"prefix_ids": list(bos[0]), "source": bos[1]}
        meta = _build_pretrained(plan, p, w.path, audit, line, measures, hf, bos=bos)
    else:
        meta = _build_random(plan, p, w.path, audit, line, measures, hf)
    result: dict[str, Any] = {"cached": {}}
    if tok_hit is not None:
        tok_dir, tok_cid = tok_hit, M.read_manifest(tok_hit)["content_id"]
        result["cached"]["tokenizer"] = True
    else:
        tok_dir, tok_cid = _write_tokenizer(
            out,
            names,
            plan,
            p,
            audit,
            cache_files,
            finish_measures(),
            ev,
            ignored,
            bundle,
            argv,
            rights,
            receipt_parent,
        )
        result["cached"]["tokenizer"] = False
    result["tokenizer"] = tok_dir.relative_to(out).as_posix()
    key = checks.derivation_key(
        p, "checkpoint", parents_in_run={"tokenizer": tok_cid}, line=line, engine_versions=ev
    )
    body = checks.resolved_body(p, "checkpoint", {"tokenizer": tok_cid})
    _copy_tokenizer(w.path, cache_files, audit)
    write_json(w.path / "checkpoint.json", meta)
    _write_common(w.path, body, finish_measures(), bundle, argv, out, ignored)
    probs = checks.postcheck(w.path, "checkpoint", manifest_line=line, params=p, out=out)
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck.checkpoint")
    final = _commit(
        w,
        role="checkpoint",
        key=key,
        body=body,
        parents=[{"role": "tokenizer", "content_id": tok_cid}, *receipt_parent],
        line=line,
        engine_versions=ev,
        rights=rights,
    )
    keyindex.record(out, key, final)
    result["cached"]["checkpoint"] = False
    result["checkpoint"] = final.relative_to(out).as_posix()
    return result


def _write_tokenizer(
    out: Path,
    names: dict[str, str],
    plan: checks.Plan,
    p: checks.CkptParams,
    audit: dict[str, Any],
    cache_files: dict[str, Path],
    measures: dict[str, Any],
    ev: dict[str, str],
    ignored: dict[str, Any],
    bundle: dict[str, Any],
    argv: list[str],
    rights: dict[str, str],
    receipt_parent: list[dict[str, str]],
) -> tuple[Path, str]:
    line = audit["line"]
    body = checks.resolved_body(p, "tokenizer", {})
    w = M.ArtifactWriter(out, tool=TOOL, name=names["tokenizer"])
    _copy_tokenizer(w.path, cache_files, audit)
    _write_common(w.path, body, measures, bundle, argv, out, ignored)
    probs = checks.postcheck(w.path, "tokenizer", manifest_line=line, params=p, out=out)
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck.tokenizer")
    d = _commit(
        w,
        role="tokenizer",
        key=plan.keys["tokenizer"],
        body=body,
        parents=receipt_parent,
        line=line,
        engine_versions=ev,
        rights=rights,
    )
    keyindex.record(out, plan.keys["tokenizer"], d)
    return d, M.read_manifest(d)["content_id"]


def _roundtrip_record(res: dict[str, Any], *, pretrained: bool) -> dict[str, Any]:
    return {
        "probes": probes.PROBES_VERSION,
        "tol_ref": probes.TOL_REF if pretrained else None,
        "max_ref_diff": _round(res["max_ref_diff"], 9),
        "reload_exact": bool(res["reload_exact"]),
        "nll_ratio": _round(res["nll_ratio"], 6),
        # 봉인 예외(D2-0675): 판정에서 뺀 때만 칸이 생김 — 범위 안·무작위 초기화 산출은 칸 없음(바이트 그대로)
        **({probes.NLL_EXEMPT_KEY: res["nll_exempt"]} if res.get("nll_exempt") else {}),
    }


def _bos_rule(
    art: Path, cache_files: dict[str, Path], p: checks.CkptParams
) -> tuple[list[int], str | None]:
    """BOS 접두 두 단계 규칙(probes.bos_prefix_rule)을 산출 `tokenizer/` 와 같은 파일 집합으로 — 그 파일들을 작업 디렉터리 `<art>/tokenizer/` 에 먼저 둠(스냅숏을 통째로 열지 않음)."""
    (art / "tokenizer").mkdir(parents=True, exist_ok=True)
    for name, src in sorted(cache_files.items()):
        (art / "tokenizer" / name).write_bytes(src.read_bytes())
    try:
        return probes.bos_prefix_rule(art / "tokenizer", p.model.kind, p.model.chat_template)
    except probes.BosRenderError as e:
        raise Fail("model_roundtrip_failed", str(e), item="model.bos_prefix") from e


def _bos_record(
    prefix_ids: list[int], cache_files: dict[str, Path], *, source: str | None = None
) -> dict[str, Any]:
    """checkpoint.json `bos`. `conflict` = 설정 add_bos_token ↔ 빈 문자열 인코딩 E 의 어긋남(틀이 붙이는 표지는 비교 밖) —
    출처가 틀 머리(ⓑ)면 E 는 빈 목록(ⓑ 는 E 가 빌 때만), 아니면 접두 = E. `source` 칸은 틀 머리일 때만(D2-0716 ②)."""
    try:
        add = json.loads(cache_files["tokenizer_config.json"].read_text(encoding="utf-8")).get(
            "add_bos_token"
        )
    except (OSError, ValueError, KeyError):
        add = None
    add = add if isinstance(add, bool) else None
    empty = [] if source == probes.BOS_SOURCE_TEMPLATE else list(prefix_ids)
    return {
        "prefix_ids": list(prefix_ids),
        "add_bos_token": add,
        "conflict": add is not None and add != bool(empty),
        **({"source": source} if source == probes.BOS_SOURCE_TEMPLATE else {}),
    }


def _fail_roundtrip(res: dict[str, Any]) -> Fail:
    return Fail("model_roundtrip_failed", "; ".join(res["reasons"]), item="model.roundtrip")


def _build_random(
    plan: checks.Plan,
    p: checks.CkptParams,
    art: Path,
    audit: dict[str, Any],
    line: str,
    measures: dict[str, Any],
    hf: Any,
) -> dict[str, Any]:
    m = p.model
    assert m.dims is not None and m.init_seed is not None
    model = hf.build_random(
        m.arch, m.dims, vocab_size=audit["vocab_size"], eos_id=audit["eos_id"], seed=m.init_seed
    )
    c = hf.counts(model)
    measures["ckpt.params"] = c["params"]
    measures["ckpt.params_total"] = measures["ckpt.params_text"] = c["params"]
    measures["ckpt.params_dropped"] = 0
    measures["ckpt.embedding_share"] = (
        round(c["embedding"] / c["params"], 4) if c["embedding"] else None
    )
    hf.save_bf16(model, art / "model")
    del model
    # ④ 왕복만(③-a 는 원 스냅숏이 없고, 난수라 기준 손실 범위는 쓰지 않음)
    (art / "tokenizer").mkdir(parents=True, exist_ok=True)
    (art / "tokenizer" / "tokenizer.json").write_bytes(
        plan.cache_files["tokenizer.json"].read_bytes()
    )
    res = hf.forward_report(
        adapter=plan.adapter,
        model_dir=art / "model",
        tokenizer_json=art / "tokenizer" / "tokenizer.json",
        snapshot=None,
        gate_nll=False,
    )
    if not res["ok"]:
        raise _fail_roundtrip(res)
    measures.update(
        {
            "ckpt.max_ref_diff": None,
            "ckpt.reload_exact": bool(res["reload_exact"]),
            "ckpt.nll_ratio": _round(res["nll_ratio"], 6),
            "ckpt.load_missing_keys": len(res["load"]["text"]["missing"]),
            "ckpt.load_unexpected_keys": len(res["load"]["text"]["unexpected"]),
        }
    )
    return {
        "format": "hf",
        "arch": m.arch,
        "model_family": m.family,
        "params": c["params"],
        "dtype": "bf16",
        "init": {"mode": "random", "seed": m.init_seed},
        "tokenizer_line": line,
        "step": 0,
        "tokens_seen": 0,
        "roundtrip": _roundtrip_record(res, pretrained=False),
    }


def _build_pretrained(
    plan: checks.Plan,
    p: checks.CkptParams,
    art: Path,
    audit: dict[str, Any],
    line: str,
    measures: dict[str, Any],
    hf: Any,
    *,
    bos: tuple[list[int], str | None],
) -> dict[str, Any]:
    m, ad, part, snap = p.model, plan.adapter, plan.part, plan.snapshot
    assert ad is not None and part is not None and snap is not None and plan.tensors is not None
    full_cfg = json.loads((snap / "config.json").read_text(encoding="utf-8"))
    try:
        text_cfg = hf.text_config_dict(full_cfg, ad)
        required, allowed = hf.expected_keys(ad, text_cfg)
    except Exception as e:  # noqa: BLE001 — 설정에서 텍스트 클래스를 세우지 못함 = 이 구조를 올릴 수 없음
        raise Fail(
            "model_roundtrip_failed",
            f"텍스트 설정으로 {ad.text_class} 를 세우지 못함 — {type(e).__name__}: {e}",
            item="model.expected_keys",
        ) from e
    kept = set(part.kept)
    missing, extra = sorted(required - kept), sorted(kept - allowed)
    # 쓰기 전에(§13.3) — 접두 불일치로 키 겹침 0 → 오류 없이 난수(v1 L1)를 막는 자리
    if missing or extra:
        raise Fail(
            "model_roundtrip_failed",
            f"남긴 텐서 이름과 {ad.text_class} 의 기대 키가 맞지 않음 — 빠진 키 {len(missing)}개(앞 20: {missing[:20]}), 남는 키 {len(extra)}개(앞 20: {extra[:20]})",
            item="model.text_body",
        )
    stfile.write_shards(part.kept, art / "model")
    dtype = stfile.single_dtype(part.kept)
    hf_dtype = {"bf16": "bfloat16", "fp16": "float16", "fp32": "float32"}.get(dtype, "bfloat16")
    write_json(
        art / "model" / "config.json",
        {**text_cfg, "architectures": [ad.text_class], "dtype": hf_dtype},
    )
    (art / "tokenizer").mkdir(parents=True, exist_ok=True)
    (art / "tokenizer" / "tokenizer.json").write_bytes(
        plan.cache_files["tokenizer.json"].read_bytes()
    )
    res = hf.forward_report(
        adapter=ad,
        model_dir=art / "model",
        tokenizer_json=art / "tokenizer" / "tokenizer.json",
        snapshot=snap,
        gate_nll=True,
        kind=m.kind,
        prefix_ids=bos[0],
    )
    if not res["ok"]:
        raise _fail_roundtrip(res)
    params_text = stfile.counts(part.kept)
    total = plan.params_total
    hidden = text_cfg.get("hidden_size")
    measures.update(
        {
            "ckpt.params": params_text,
            "ckpt.params_total": total,
            "ckpt.params_text": params_text,
            "ckpt.params_dropped": total - params_text,
            "ckpt.embedding_share": round(res["vocab_rows"] * hidden / params_text, 4)
            if isinstance(hidden, int) and params_text
            else None,
            "ckpt.max_ref_diff": _round(res["max_ref_diff"], 9),
            "ckpt.reload_exact": bool(res["reload_exact"]),
            "ckpt.nll_ratio": _round(res["nll_ratio"], 6),
            "ckpt.load_missing_keys": len(res["load"]["text"]["missing"]),
            "ckpt.load_unexpected_keys": len(res["load"]["text"]["unexpected"]),
        }
    )
    th = m.thinking
    meta = {
        "format": "hf",
        "arch": ad.name,
        "model_family": m.family,  # 비면 null — 어댑터 이름으로 채우지 않음(후보·주 모델은 선언 필수)
        "params": params_text,
        "dtype": dtype,
        "init": {"mode": "pretrained", "repo": m.repo, "revision": m.revision},
        "tokenizer_line": line,
        "step": 0,
        "tokens_seen": 0,
        "declaration": {
            "arch": m.arch,
            "chat_template": m.chat_template,
            "thinking": None
            if th is None
            else {"default": th.default, "off_method": th.off_method, "off_value": th.off_value},
            "released": m.released,
            "license": m.license,
        },
        "source": {"repo": m.repo, "revision": m.revision, "receipt": plan.receipt_cid},
        "text_body": {
            "adapter": ad.name,
            "params_total": total,
            "params_text": params_text,
            "params_dropped": total - params_text,
            "dropped_patterns": list(ad.drop),
            "renamed": [list(r) for r in ad.rename],
        },
        "bos": _bos_record(res["prefix_ids"], plan.cache_files, source=bos[1]),
        "roundtrip": _roundtrip_record(res, pretrained=True),
    }
    return meta


# ═════════════════════════════ gate ═════════════════════════════


def run_gate(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    names = {**DEFAULT_OUTPUTS["gate"], **(bundle.get("outputs") or {})}
    plan = _plan_or_raise(bundle, out, "gate")
    p = plan.params
    assert p is not None and plan.imported_meta is not None and plan.receipt is not None
    if "gate" in plan.hits:
        return {"gate": plan.hits["gate"].relative_to(out).as_posix(), "cached": {"gate": True}}
    m = p.model
    doc = gate.build_gate(
        name=str(m.name),
        use=str(m.use),
        meta=plan.imported_meta,
        receipt=plan.receipt,
        gpus=int(p.gpus or 0),
        gpu_memory_gb=float(p.gpu_memory_gb or 0),
        headroom_share=p.headroom_share,
        saving=str(p.optimizer_memory_saving),
        allowed_licenses=list(p.allowed_licenses or []),
        kind=m.kind,
    )
    by = {c["cell"]: c for c in doc["cells"]}
    meas = dict.fromkeys(checks.GATE_MEASURES)
    eq, lic = by["equipment"], by["license"]
    meas["ckpt.gate_pass"] = doc["pass"]
    meas["ckpt.train_state_gb"] = eq["values"].get("state_gb")
    meas["ckpt.train_capacity_gb"] = eq["values"].get("capacity_gb")
    meas["ckpt.license_allowed"] = _license_allowed(lic)
    declared, card = lic["values"].get("declared"), lic["values"].get("card")
    meas["ckpt.license_card_matches"] = (
        None if card is None or not declared else card.lower() == declared.lower()
    )
    meas["ckpt.wall_seconds"] = round(time.monotonic() - t0, 3)
    meas["ckpt.peak_rss_mb"] = peak_rss_mb()
    body = checks.resolved_body(p, "gate", {})
    w = M.ArtifactWriter(out, tool=TOOL, name=names["gate"])
    write_json(w.path / "gate.json", doc)
    ignored = {k: getattr(p, k) for k in checks.CACHE_IGNORE}
    _write_common(w.path, body, meas, bundle, argv, out, ignored)
    probs = checks.postcheck(w.path, "gate", params=p, out=out)
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck.gate")
    parents = [
        {"role": "checkpoint", "content_id": plan.imported_cid or ""},
        {"role": "receipt", "content_id": plan.receipt_cid or ""},
    ]
    final = _commit(
        w,
        role="gate",
        key=plan.keys["gate"],
        body=body,
        parents=parents,
        line=None,
        engine_versions={},
        rights=META_ALLOW,
    )
    keyindex.record(out, plan.keys["gate"], final)
    return {
        "gate": final.relative_to(out).as_posix(),
        "cached": {"gate": False},
        "pass": doc["pass"],
    }


def _license_allowed(cell: dict[str, Any]) -> bool | None:
    """ckpt.license_allowed — 선언한 라이선스가 단일 이름이고 허용 목록에 있나(카드 대조와 별개)."""
    declared, allowed = cell["values"].get("declared"), cell["values"].get("allowed") or []
    if not declared:
        return None
    return gate.license_cell(declared, None, allowed)["ok"]


# ═════════════════════════════ 명령 처리 ═════════════════════════════

RUNNERS = {"fetch": run_fetch, "import": run_import, "gate": run_gate}


def _announce(command: str, res: dict[str, Any]) -> str:
    if command == "import":
        return f"끝 — tokenizer {res['tokenizer']} · checkpoint {res['checkpoint']}"
    if command == "fetch":
        return f"끝 — receipt {res['receipt']}"
    return f"끝 — gate {res['gate']} (pass = {res.get('pass')})"


def cmd_run(a: argparse.Namespace, argv: list[str]) -> int:
    command = a.cmd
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
            names={**DEFAULT_OUTPUTS[command], **(bundle.get("outputs") or {})},
            command=command,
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
            return 0
        f0 = plan.failures[
            0
        ]  # 사전 점검 실패만 기록(공통 §A1, D2-0194 ⑦ — spine 이 오류 종류로 화면을 분류, 완료 판정에는 안 씀)
        write_json_atomic(
            run_dir / "precheck.json",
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
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        res = RUNNERS[command](bundle, out, argv, t0)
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
        print(f"{TOOL}: {_announce(command, res)}")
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
        prog="pmodel_ckpt", description="ckpt — 체크포인트 반입 관문(docs/tools/ckpt.md)"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    helps = {
        "fetch": "등록부가 고정한 revision 의 파일을 HF 캐시로 받고 sha256 영수증을 냄(네트워크 단계 1회)",
        "import": "등록부 항목 하나 → tokenizer_line + checkpoint_hf(무작위 초기화 또는 영수증의 가중치를 어댑터로 꺼내 순전파·왕복 확인)",
        "gate": "칸 ⑤ 장비 · ⑥ 라이선스를 계산해 관문 기록(model_gate)을 냄",
    }
    for c, h in helps.items():
        r = sub.add_parser(c, help=h)
        r.add_argument("--params", required=True)
        r.add_argument("--out", required=True)
        r.add_argument("--run-dir", required=True)
        r.add_argument("--corpus-dir")
        r.add_argument("--precheck-only", action="store_true")
    pc = sub.add_parser("postcheck", help="완성된 산출물 하나를 다시 전수 검사")
    pc.add_argument("artifact")
    ts = sub.add_parser("toolspec", help="CkptParams → tool.toml [parameters] 생성·대조")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd in RUNNERS:
        return cmd_run(a, argv)
    if a.cmd == "postcheck":
        return cmd_postcheck(a)
    return cmd_toolspec(a)
