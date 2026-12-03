# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(M·LR) · 명령 줄 출력
"""sft `export-adapter`(docs/tools/sft.md §42.28 ④ — 구현 회차 T3-S): 이미 끝난 LoRA 병합 산출(lora_final — sft train·train-keep final · cpt LoRA 산출)에서
어댑터를 꺼내 병합하지 않은 어댑터 산출(lora_adapter)로. 학습 없음 · CPU · 파일 바이트 그대로 복사(하드 링크 아님 — 산출끼리 inode 를 나누지 않음).

시작 전 검사(tool.toml [precheck].items 의 일부): params.schema · params.command_fit · inputs.manifest · inputs.types · inputs.not_sample · edges.export_same ·
upstream.revoked · env.engine_present(실행 열쇠의 엔진 판) · env.disk_free · output.dir_writable · output.by_key. 학습 항목(records.* · template.* · env.gpu …)은 해당 없음.
권리: 학습 자료(records)가 없어 rights.train_allowed 는 해당 없음 — 산출 rights = 입력 둘(lora_final · init)의 최솟값(공통 §A9).
"""

from __future__ import annotations

import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from . import TOOL, checks, knobs
from ._vendor import keyindex
from ._vendor import manifest as M
from .params import EXPORT_ACCEPTS, EXPORT_COMMAND, SftParams
from .runtime import (
    Fail,
    engine_status,
    input_root,
    revoked_problems,
    rights_min,
    rights_of,
    sample_problem,
)

ROLE = "adapter"
#: lora_final 이 받는 타입(tool.toml [[consumes]] lora_final — sft final · cpt final·merged 가 이 타입)
LORA_FINAL_TYPE = "checkpoint_native"


def _json(p: Path) -> Any:
    import json  # noqa: PLC0415

    return json.loads(p.read_text(encoding="utf-8"))


def export_same_problems(lf_dir: Path, init_cid: str) -> list[str]:
    """edges.export_same(§42.28 ④): lora_final 의 checkpoint.json training 공통 칸이 LoRA(method = lora · adapter_sha256 있음 — 병합 평균 null 은 거부) ·
    adapter/adapter_model.safetensors sha256 = adapter_sha256 · init.from_content_id = 입력 init content_id · adapter_config.json base_model_name_or_path = 같은 값.
    공통 칸만 읽음(types.toml checkpoint_hf 주석 — sft 꼴·cpt 꼴 둘 다)."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    try:
        meta = _json(lf_dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        return [f"lora_final 의 checkpoint.json 을 읽지 못함 — {e}"]
    tr = meta.get("training") if isinstance(meta, dict) else None
    probs = []
    if not isinstance(tr, dict) or tr.get("method") != "lora":
        probs.append(
            "lora_final 이 LoRA 산출이 아닙니다(checkpoint.json training.method ≠ lora) — 전체 학습 산출에는 꺼낼 어댑터가 없습니다. LoRA 로 학습한 final 을 줍니다"
        )
    elif tr.get("adapter_sha256") is None:
        probs.append(
            "lora_final 의 training.adapter_sha256 = null 입니다(병합 평균 산출 — 어댑터 하나가 없음). 평균하지 않은 LoRA 산출을 줍니다"
        )
    else:
        f = lf_dir / "adapter" / LR.ADAPTER_WEIGHTS
        if not f.is_file():
            probs.append(f"lora_final 에 adapter/{LR.ADAPTER_WEIGHTS} 가 없습니다")
        elif LR.file_sha256(f) != tr["adapter_sha256"]:
            probs.append(
                f"lora_final 의 adapter/{LR.ADAPTER_WEIGHTS} sha256 이 checkpoint.json training.adapter_sha256 과 다릅니다(산출이 바뀜)"
            )
    frm = (meta.get("init") or {}).get("from_content_id") if isinstance(meta, dict) else None
    if frm != init_cid:
        probs.append(
            f"lora_final 의 기반(checkpoint.json init.from_content_id {frm}) ≠ 입력 init {init_cid} — 그 학습의 출발 체크포인트를 init 으로 줍니다"
        )
    try:
        base = _json(lf_dir / "adapter" / LR.ADAPTER_CONFIG).get("base_model_name_or_path")
    except (OSError, ValueError, AttributeError) as e:
        probs.append(f"lora_final 의 adapter/{LR.ADAPTER_CONFIG} 를 읽지 못함 — {e}")
    else:
        if base != init_cid:
            probs.append(
                f"lora_final 의 adapter_config.json base_model_name_or_path {base!r} ≠ 입력 init {init_cid}"
            )
    return probs


def _export_files(lf_dir: Path) -> list[str]:
    """꺼낼 파일(상대 경로) — checks.EXPORT_FILES(generation_config.json 은 있을 때만) + tokenizer/ 의 파일 전부."""
    out = [r for r in checks.EXPORT_FILES if (lf_dir / r).is_file()]
    out += [f"tokenizer/{f.name}" for f in sorted((lf_dir / "tokenizer").glob("*")) if f.is_file()]
    return out


def precheck_export(
    raw_params: dict[str, Any], out: Path, *, names: dict[str, str] | None = None
) -> checks.Plan:
    from pydantic import ValidationError  # noqa: PLC0415

    plan = checks.Plan(command=EXPORT_COMMAND)
    for k in sorted(set(raw_params) & set(checks.OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {checks.OUTDATED[k]}")
    try:
        p = SftParams.model_validate(raw_params, context={"command": EXPORT_COMMAND})
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return plan
    plan.params = p
    # params.command_fit — 입력 둘만(표본 상한 limit · 엔진 이름 engine 은 spine 이 넣을 수 있어 받음)
    if p.lora_final is None or p.init is None:
        plan.fail(
            "params.command_fit",
            "param_invalid",
            "export-adapter 는 입력 lora_final(끝난 LoRA 병합 산출)과 init(그 학습의 출발 체크포인트)이 둘 다 필요합니다(sft.md §42.28 ④)",
        )
    other = [
        k
        for k, f in SftParams.model_fields.items()
        if k not in EXPORT_ACCEPTS and getattr(p, k) != f.get_default(call_default_factory=True)
    ]
    if other:
        plan.fail(
            "params.command_fit",
            "param_invalid",
            f"export-adapter 는 파라미터 {other} 를 받지 않습니다 — 받는 것은 입력 lora_final·init 뿐입니다(학습 없음 — sft.md §42.28 ④)",
        )
    if plan.failures:
        return plan
    assert p.lora_final is not None and p.init is not None
    root = input_root(out)
    plan.root = root
    got: dict[str, tuple[Path, dict[str, Any]]] = {}
    for role, ref in (("lora_final", p.lora_final), ("init", p.init)):
        try:
            got[role] = checks._read_any(root, role, ref)
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
    if len(got) != 2:
        return plan
    lf_dir, lf_m = got["lora_final"]
    plan.init_dir, plan.init_m = got["init"]
    plan.src_dir, plan.src_m = (
        lf_dir,
        lf_m,
    )  # 산출 토크나이저 줄 = lora_final 의 것(토크나이저·틀을 그대로 꺼냄)
    plan.control_dirs["lora_final"] = lf_dir
    # inputs.types
    if lf_m.get("type") != LORA_FINAL_TYPE:
        plan.fail(
            "inputs.types",
            "input_invalid",
            f"lora_final 의 타입이 {lf_m.get('type')!r} 입니다 — 받는 타입: {LORA_FINAL_TYPE}(LoRA 로 학습한 병합 산출)",
        )
    if plan.init_m.get("type") not in checks.INIT_TYPES:
        plan.fail(
            "inputs.types",
            "input_invalid",
            f"init 의 타입이 {plan.init_m.get('type')!r} 입니다 — 받는 타입: {', '.join(checks.INIT_TYPES)}",
        )
    # inputs.not_sample
    for role, (d, m) in got.items():
        try:
            why = sample_problem(m, d, consumer_is_sample=p.limit is not None)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    # edges.export_same
    for why in export_same_problems(lf_dir, p.init.content_id):
        plan.fail("edges.export_same", "input_invalid", why)
    # upstream.revoked
    rv = revoked_problems(root, [c["content_id"] for c in checks.parents_of(p)])
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    # env.engine_present — 꺼내기는 엔진을 쓰지 않으나 실행 열쇠가 엔진 판을 실음(다른 명령과 같은 열쇠 규칙)
    plan.engine_versions, eprobs = engine_status(checks.ENGINE_DISTS)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
    # env.disk_free — 꺼낼 파일 크기 합 × 여유 배수
    need = sum((lf_dir / r).stat().st_size for r in _export_files(lf_dir))
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(out).free
    except OSError:
        free = None
    plan.disk = {"estimate_bytes": need, "free_bytes": free, "margin": checks.DISK_MARGIN}
    if free is not None and free < checks.DISK_MARGIN * need:
        plan.fail(
            "env.disk_free",
            "disk_insufficient",
            f"출력 자리의 여유 디스크 {free / 1e9:.1f} GB 가 꺼낼 파일 {need / 1e9:.1f} GB 의 {checks.DISK_MARGIN}배보다 적습니다",
        )
    # output.dir_writable
    try:
        probe = Path(out) / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        plan.fail(
            "output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없습니다: {out} — {e}"
        )
    if plan.failures:
        return plan
    # output.by_key
    plan.keys[ROLE] = checks.derivation_key(
        p,
        ROLE,
        line=lf_m.get("tokenizer_line"),
        engine_versions=plan.engine_versions,
        command=EXPORT_COMMAND,
    )
    nm = (names or {}).get(ROLE)
    if nm:
        hit, why = keyindex.lookup(Path(out), plan.keys[ROLE], tool=TOOL, name=nm)
        if hit is not None:
            vp = M.verify_dir(hit)
            if vp:
                plan.fail(
                    "output.by_key",
                    "artifact_check_failed",
                    f"재사용하려던 {ROLE} 완성본 {hit} 이 manifest 와 다릅니다: {vp[0]}",
                )
            else:
                plan.hits[ROLE] = hit
                plan.notes.append(f"{ROLE}: 같은 derivation_key 의 완성본을 재사용({why})")
    return plan


def run_export(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    """export-adapter 전 경로: 시작 전 검사 → 파일 복사 · checkpoint.json(format peft_lora · exported_from) → 종료 검사 → manifest."""
    from . import cli  # noqa: PLC0415 — cli 가 이 모듈을 함수 안에서 부름(순환 import 없음)
    from .runtime import write_json  # noqa: PLC0415

    names = {**cli.DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}
    plan = precheck_export(bundle.get("params") or {}, out, names=names)
    if plan.failures:
        raise cli._PrecheckFailed(plan.failures)
    p = plan.params
    lf_dir = plan.control_dirs["lora_final"]
    assert p is not None and p.lora_final is not None and plan.init_dir is not None
    test_knobs = knobs.measure()
    if test_knobs is None and ROLE in plan.hits:
        return {ROLE: plan.hits[ROLE].relative_to(out).as_posix(), "cached": {ROLE: True}}
    w = M.ArtifactWriter(out, tool=TOOL, name=names[ROLE])
    for rel in _export_files(lf_dir):
        (w.path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(lf_dir / rel, w.path / rel)
    write_json(
        w.path / "checkpoint.json",
        checks.export_meta(_json(lf_dir / "checkpoint.json"), p.lora_final.content_id),
    )
    measures: dict[str, Any] = dict.fromkeys(
        checks.MEASURES
    )  # 학습 없음 — 기존 이름 전부 null(§42.28 ④)
    measures["sft.test_knobs"] = test_knobs
    body = checks.resolved_body(p, ROLE, EXPORT_COMMAND)
    ignored = {k: v for k, v in p.model_dump(mode="json").items() if k in checks.CACHE_IGNORE}
    cli._write_common(w.path, body, measures, bundle, argv, out, ignored, EXPORT_COMMAND)
    probs = checks.postcheck(
        w.path,
        ROLE,
        params=p,
        manifest_line=plan.src_m.get("tokenizer_line"),
        init_dir=plan.init_dir,
        lora_final_dir=lf_dir,
    )
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    rights = rights_min(rights_of(plan.src_m), rights_of(plan.init_m))
    final = cli._commit(
        w, role=ROLE, key=plan.keys[ROLE], body=body, plan=plan, rights=rights, resumed_from=None
    )
    if test_knobs is None:
        keyindex.record(out, plan.keys[ROLE], final)
    print(
        f"{TOOL}: 어댑터 꺼냄 — {len(_export_files(lf_dir))}개 파일 · {round(time.monotonic() - t0, 1)}초"
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}
