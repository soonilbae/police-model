# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(V·G·FF·M); 명령 줄 출력
"""명령 `validity` — 하네스 타당성 관문(docs/tools/eval.md §27.3 · §27.4, 사람 결정 D2-0579 [3]).

    python -m pmodel_eval validity --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]

입력: model(checkpoint_hf — 계보·등록부 선언) + 같은 모델의 결과 묶음 likelihood(우도 — 여럿) · generation(생성 — 여럿). 산출: baseline_validity
(validity.json — 글 없음, 숫자·판정만) · measure eval.validity{verdict, failed[]}. 판정은 이 산출의 measure 로만 — 다른 단계의 상태를 바꾸지 않음(D2-0048).
선언 배선: types.toml baseline_validity 가 생겨 tool.toml 의 이 명령 선언을 풂(E-fp 회차 — eval.md §30) — 레시피 배선(기준점 단계 뒤 모델마다 run)은 따로.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, knobs
from . import formsflow as FF
from . import validity as V
from ._vendor import keyindex
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import VALIDITY_ONLY_KEYS, EvalParams
from .runtime import (
    ALL_ALLOW,
    Fail,
    Finding,
    absolute_path_problems,
    common_artifact_problems,
    input_root,
    machine_roots,
    peak_rss_mb,
    read_input,
    revoked_problems,
    run_context_paths,
    sample_problem,
    write_json,
    write_json_atomic,
)

COMMAND = "validity"
ROLE = "validity"
TYPE = "baseline_validity"
DEFAULT_NAME = "eval-validity"
MEASURE = "eval.validity"
MEASURES = (MEASURE, "eval.test_knobs", "eval.wall_seconds", "eval.peak_rss_mb")
#: 이 명령이 받는 칸(그 밖 칸이 기본값이 아니면 param_invalid)
KEYS = ("model", *VALIDITY_ONLY_KEYS, "bootstrap_n", "ci_seed", "log_level")
RESULT_ROLES = ("likelihood", "generation")


@dataclass
class ValidPlan:
    params: EvalParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    model_dir: Path | None = None
    model_m: dict[str, Any] = field(default_factory=dict)
    decl: dict[str, Any] = field(default_factory=dict)
    init_mode: str | None = None
    #: [{role, content_id, dir, manifest, bundle, measures, rows, suite, tasks, render}]
    inputs: list[dict[str, Any]] = field(default_factory=list)
    engine_versions: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    hit: Path | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


# ═══════════════════════════ 정체성 ═══════════════════════════


def identity_params(raw: dict[str, Any]) -> dict[str, Any]:
    return {k: raw.get(k) for k in KEYS if k != "log_level"}


def resolved_body(p: EvalParams) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": COMMAND,
        "contract_version": CONTRACT_VERSION,
        "params": identity_params(p.model_dump(mode="json")),
        "params_hash_excludes": ["log_level"],
        "parents_in_run": {},
    }


def parents_of(p: EvalParams) -> list[dict[str, str]]:
    assert p.model is not None
    out = [{"role": "model", "content_id": p.model.content_id}]
    for role in RESULT_ROLES:
        out += [{"role": role, "content_id": r.content_id} for r in getattr(p, role) or []]
    return out


def derivation_key(p: EvalParams, *, engine_versions: dict[str, str]) -> str:
    body = resolved_body(p)
    return M.derivation_key(
        parents=parents_of(p),
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=FF.ENGINE,
        engine_versions=dict(engine_versions),
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([FF.SRC_DIR], FF.REPO_ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=p.ci_seed,
    )


# ═══════════════════════════ 입력 읽기 ═══════════════════════════


def load_result(d: Path) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    rows = [
        json.loads(x)
        for x in (d / "results.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    bundle = json.loads((d / "bundle.json").read_text(encoding="utf-8"))
    meas = json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8"))
    return rows, bundle, meas


def read_all(p: EvalParams, root: Path) -> tuple[Path, dict[str, Any], list[dict[str, Any]]]:
    """model + 결과 묶음 전부를 읽음(시작 전 검사·종료 검사의 다시 셈이 같이 씀). 읽기 실패는 Fail."""
    assert p.model is not None
    md, mm = read_input(root, "model", p.model, ("checkpoint_hf",))
    inputs: list[dict[str, Any]] = []
    for role in RESULT_ROLES:
        for r in getattr(p, role) or []:
            d, m = read_input(root, role, r, ("eval_results",))
            try:
                rows, bundle, meas = load_result(d)
            except (OSError, ValueError) as e:
                raise Fail(
                    "input_invalid",
                    f"입력 `{role}` {m.get('name')} 의 결과 파일을 읽지 못함 — {e}",
                    item="inputs.boundary_recheck",
                ) from e
            inputs.append(
                {
                    "role": role,
                    "content_id": r.content_id,
                    "dir": d,
                    "manifest": m,
                    "rows": rows,
                    "bundle": bundle,
                    "measures": meas,
                    "suite": str(bundle.get("eval_suite_content_id")),
                    "tasks": sorted((bundle.get("scores") or {}).keys()),
                    "render": str((bundle.get("render") or {}).get("id")),
                }
            )
    return md, mm, inputs


def checkpoint_meta(md: Path) -> tuple[dict[str, Any], str | None]:
    try:
        meta = json.loads((md / "checkpoint.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, None
    decl = meta.get("declaration") if isinstance(meta.get("declaration"), dict) else {}
    init = meta.get("init") if isinstance(meta.get("init"), dict) else {}
    return decl, (str(init.get("mode")) if init.get("mode") is not None else None)


def build_doc(
    p: EvalParams, md: Path, mm: dict[str, Any], inputs: list[dict[str, Any]]
) -> dict[str, Any]:
    assert p.model is not None and p.validity is not None and p.bootstrap_n is not None
    decl, mode = checkpoint_meta(md)
    return V.evaluate(
        row=p.row or str(mm.get("name")),
        model_content_id=p.model.content_id,
        decl=decl,
        init_mode=mode,
        inputs=inputs,
        values=p.validity.model_dump(mode="json"),
        bootstrap_n=p.bootstrap_n,
        ci_seed=p.ci_seed,
    )


def measure_of(doc: dict[str, Any]) -> dict[str, Any]:
    return {"verdict": doc["verdict"], "failed": list(doc["failed"]), "baseline": doc["baseline"]}


# ═══════════════════════════ 시작 전 검사 ═══════════════════════════


def precheck(raw: dict[str, Any], out: Path, *, name: str | None = None) -> ValidPlan:
    plan = ValidPlan()
    p = FF._validate(raw, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if p is None:
        return plan
    plan.params = p
    dflt = EvalParams().model_dump(mode="json")
    got = p.model_dump(mode="json")
    bad = sorted(k for k in raw if k not in KEYS and got.get(k) != dflt.get(k))
    miss = [k for k in ("model", "validity", "bootstrap_n") if getattr(p, k) is None]
    if bad or miss:
        plan.fail(
            "validity.params_consistent",
            "param_invalid",
            f"validity 칸이 맞지 않습니다 — 받지 않는 칸 {bad} · 빠진 칸 {miss}(받는 칸: {list(KEYS)})",
        )
    if not (p.likelihood or p.generation):
        plan.fail(
            "validity.params_consistent",
            "param_invalid",
            "결과 묶음이 없습니다 — likelihood·generation 가운데 하나 이상을 줍니다",
        )
    if plan.failures:
        FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
        return plan
    root = input_root(out)
    try:
        plan.model_dir, plan.model_m, plan.inputs = read_all(p, root)
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
        return plan
    for role, d, m in [("model", plan.model_dir, plan.model_m)] + [
        (x["role"], x["dir"], x["manifest"]) for x in plan.inputs
    ]:
        try:
            why = sample_problem(m, d, consumer_is_sample=False)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    plan.decl, plan.init_mode = checkpoint_meta(plan.model_dir)
    # inputs.same_model
    other = sorted(
        {str(x["bundle"].get("model_content_id")) for x in plan.inputs} - {p.model.content_id}
    )  # type: ignore[union-attr]
    if other:
        plan.fail(
            "inputs.same_model",
            "validity_inputs_mismatch",
            f"관문 입력의 결과 묶음이 서로 다른 모델({[p.model.content_id[15:27], *(o[15:27] for o in other)]})에서 왔습니다. "  # type: ignore[union-attr]
            "한 모델의 우도·생성 결과만 넣습니다",
        )
    # inputs.render_fit
    chat = plan.decl.get("chat_template")
    want_lk = "render-3" if chat == "from_tokenizer" else "render-1"
    for x in plan.inputs:
        nm = x["manifest"].get("name")
        if x["role"] == "generation":
            if x["render"] != "render-7":
                plan.fail(
                    "inputs.render_fit",
                    "input_invalid",
                    f"generation 입력 {nm} 의 렌더가 render-7 이 아님({x['render']})",
                )
            elif chat != "from_tokenizer":
                plan.fail(
                    "inputs.render_fit",
                    "input_invalid",
                    f"채팅 틀 선언 {chat} 모델에 render-7 생성 결과({nm})가 왔습니다 — 답 줄을 낼 수 없는 모델은 생성 채점으로 재지 않습니다",
                )
        elif x["render"] != want_lk:
            plan.fail(
                "inputs.render_fit",
                "input_invalid",
                f"likelihood 입력 {nm} 의 렌더 {x['render']} — 채팅 틀 선언 {chat} 모델의 우도 결과는 {want_lk} 여야 합니다"
                + (
                    "(지시 모델을 채팅 틀 없는 보기 우도로 잰 결과는 받지 않음 — v1 우연 미만 표의 원인)"
                    if chat == "from_tokenizer"
                    else ""
                ),
            )
    seen: dict[tuple[str, str], str] = {}
    for x in plan.inputs:
        k = (x["role"], x["suite"])
        if k in seen:
            plan.fail(
                "inputs.one_per_suite",
                "input_invalid",
                f"같은 평가 묶음({x['suite'][15:27]})의 {x['role']} 결과가 둘({seen[k]} · {x['manifest'].get('name')}) — 벤치·채점마다 하나",
            )
        seen[k] = str(x["manifest"].get("name"))
    rv = revoked_problems(root, [p.model.content_id, *(x["content_id"] for x in plan.inputs)])  # type: ignore[union-attr]
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if plan.failures:
        return plan
    plan.engine_versions = {}
    plan.key = derivation_key(p, engine_versions=plan.engine_versions)
    if name:
        hit, why = keyindex.lookup(Path(out), plan.key, tool=TOOL, name=name)
        if hit is not None:
            vp = M.verify_dir(hit)
            if vp:
                plan.fail(
                    "output.by_key",
                    "artifact_check_failed",
                    f"재사용하려던 완성본 {hit} 이 manifest 와 다릅니다: {vp[0]}",
                )
            else:
                plan.hit = hit
                plan.notes.append(f"같은 derivation_key 의 관문 완성본을 재사용({why})")
    return plan


# ═══════════════════════════ 종료 검사 ═══════════════════════════


def postcheck(art: Path, params: dict[str, Any], root: Path | None = None) -> list[str]:
    art = Path(art)
    if root is None:
        root = input_root(art.parents[2])
    probs: list[str] = []
    try:
        doc = json.loads((art / "validity.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [
            f"validity.fields: validity.json 을 읽지 못함 — {e}",
            *common_artifact_problems(art, MEASURES),
        ]
    if (
        not isinstance(doc, dict)
        or set(doc) != set(V.DOC_KEYS)
        or doc.get("verdict") not in V.VERDICTS
    ):
        probs.append(
            f"validity.fields: validity.json 키가 {list(V.DOC_KEYS)} 와 다르거나 verdict 가 닫힌 목록 밖"
        )
    try:
        p = EvalParams.model_validate(dict(params))
        md, mm, inputs = read_all(p, root)
        want = build_doc(p, md, mm, inputs)
    except Fail as e:
        probs.append(
            f"eval.validity_recompute: 입력에서 다시 셈하지 못함 — {e.error_type}: {e.message}"
        )
    except Exception as e:  # noqa: BLE001 — 다시 셈 실패도 검사 실패로 남김
        probs.append(
            f"eval.validity_recompute: 입력에서 다시 셈하지 못함 — {type(e).__name__}: {e}"
        )
    else:
        if want != doc:
            diff = sorted(
                k
                for k in set(want) | set(doc if isinstance(doc, dict) else {})
                if want.get(k) != (doc or {}).get(k)
            )
            probs.append(
                f"eval.validity_recompute: 입력에서 다시 센 관문이 산출과 다름 — 칸 {diff}"
            )
        try:
            meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8"))
            if meas.get(MEASURE) != measure_of(want):
                probs.append(f"eval.validity_recompute: measure {MEASURE} 가 다시 셈과 다름")
        except (OSError, ValueError):
            pass
    probs += absolute_path_problems(art, machine_roots(root), check="eval.no_absolute_paths")
    return probs + common_artifact_problems(art, MEASURES)


# ═══════════════════════════ 실행 ═══════════════════════════


def run(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    name = (bundle.get("outputs") or {}).get(ROLE) or DEFAULT_NAME
    plan = precheck(bundle.get("params") or {}, out, name=name)
    if plan.failures:
        raise FF.PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and plan.key is not None and plan.model_dir is not None
    test_knobs = knobs.measure()
    if plan.hit is not None and test_knobs is None:
        return {ROLE: plan.hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    for x in plan.inputs:  # 판정 재료만 남김(폴더·manifest 는 문서에 싣지 않음)
        x.pop("dir", None)
    doc = build_doc(p, plan.model_dir, plan.model_m, plan.inputs)
    body = resolved_body(p)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    write_json(w.path / "validity.json", doc)
    M.write_resolved_config(w.path, body=body)
    write_json(
        w.path / M.MEASURES_NAME,
        {
            MEASURE: measure_of(doc),
            "eval.test_knobs": test_knobs,
            "eval.wall_seconds": round(time.monotonic() - t0, 3),
            "eval.peak_rss_mb": peak_rss_mb(),
        },
    )
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {COMMAND} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={"log_level": p.log_level},
    )
    write_json(w.path / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)
    probs = postcheck(w.path, body["params"], input_root(out))
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item=f"postcheck.{ROLE}")
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": plan.key,
            "name": name,
            "type": TYPE,
            "provenance_class": "derived",
            "parents": parents_of(p),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": FF.ENGINE,
                "engine_versions": plan.engine_versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict(ALL_ALLOW),  # 글 없음 — 숫자·판정만(parents 는 기록, carries 아님)
            "measures": M.MEASURES_NAME,
        }
    )
    if test_knobs is None:
        keyindex.record(out, plan.key, final)
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def cmd_run(a: argparse.Namespace, argv: list[str]) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 파일을 읽지 못함 — {e}", file=sys.stderr)
        return 2
    raw = bundle.get("params") or {}
    if a.precheck_only:
        plan = precheck(raw, out, name=(bundle.get("outputs") or {}).get(ROLE) or DEFAULT_NAME)
        for n in plan.notes:
            print(f"{TOOL}: 알림 — {n}")
        for f in plan.failures:
            print(
                f"{TOOL}: {f.item}: {f.error}: {f.message}\n  다음: {recovery(f.error)}",
                file=sys.stderr,
            )
        if not plan.failures:
            print(
                f"{TOOL}: 시작 전 검사 통과(결과 묶음 {len(plan.inputs)}) — 같은 명령을 --precheck-only 없이 돌립니다"
            )
            return 0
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
    run_dir = Path(a.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    status = run_dir / "status.json"
    try:
        res = run(bundle, out, argv, t0)
        write_json_atomic(
            status,
            {
                "state": "completed",
                "error_type": None,
                "exit_code": 0,
                **res,
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        print(f"{TOOL}: 끝 — {ROLE} {res[ROLE]}")
        return 0
    except FF.PrecheckFailed as e:
        write_json_atomic(status, FF._failure_doc(e.failures, t0))  # noqa: SLF001
        for f in e.failures:
            print(f"{TOOL}: {f.item}: {f.error}: {f.message}", file=sys.stderr)
        return exit_code(e.failures[0].error)
    except Fail as e:
        write_json_atomic(status, FF._failure_doc([Finding(e.item, e.error_type, e.message)], t0))  # noqa: SLF001
        print(f"{TOOL}: {e.error_type}: {e.message}", file=sys.stderr)
        return exit_code(e.error_type)
    except Exception as e:  # noqa: BLE001 — 분류 안 된 실패도 status 에 남김
        doc = FF._failure_doc(
            [Finding("internal", "internal_error", f"{type(e).__name__}: {e}")], t0
        )  # noqa: SLF001
        doc["traceback"] = traceback.format_exc()
        write_json_atomic(status, doc)
        traceback.print_exc()
        return 1
