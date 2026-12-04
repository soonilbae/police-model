# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail); 명령 줄 출력
"""eval 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1).

    python -m pmodel_eval evaluate --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_eval forms|formcheck --params … --out … --run-dir … [--precheck-only]   (문항 꼴 표지 — docs/tools/eval.md §18)
    python -m pmodel_eval heldsuite --params … --out … --run-dir … [--precheck-only]   (떼어 둔 몫 평가 묶음 — docs/tools/eval.md §21.3)
    python -m pmodel_eval qcsheet|qcapply --params … --out … --run-dir … [--precheck-only]   (최종 평가 품질 확인 — docs/tools/eval.md §24)
    python -m pmodel_eval validity --params … --out … --run-dir … [--precheck-only]   (하네스 타당성 관문 — docs/tools/eval.md §27.3)
    python -m pmodel_eval probe --params … --out … --run-dir … [--precheck-only]   (학습 중 망각 문항 — docs/tools/eval.md §30)
    python -m pmodel_eval watchsuite --params … --out … --run-dir … [--precheck-only]   (망각 감시 생성 채점 묶음 — docs/tools/eval.md §31)
    python -m pmodel_eval trainblock --params … --out … --run-dir … [--precheck-only]   (외부 벤치 차단 목록 — docs/tools/eval.md §21.2.3 · §34)
    python -m pmodel_eval leakprint --params … --out … --run-dir … [--precheck-only]   (다섯 평가 몫 지문 목록 — docs/tools/eval.md §48)
    python -m pmodel_eval postcheck <산출물 디렉터리>
    python -m pmodel_eval toolspec [--check|--write]

봉인 tier(final_aux·final_heldout — 옛 이름 gate_once, D2-0428) 입력은 시작 전 검사가 모두 통과한 뒤 `access.verify`(env PMODEL_SEALED_TOKEN) — 실패하면
sealed_access_denied(끝 코드 2, manifest 없음). `--precheck-only` 는 토큰을 쓰지 않는다.
시험용 env `PMODEL_EVAL_BREAK=skip_access`(봉인 확인 건너뜀)·`nondeterministic`(결정 조건 끔 + 산출물에 시각 파일) — 음성 대조 전용.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, extrap, knobs
from . import chatlik as CL
from . import fewshot as FS
from . import formrules as FR
from . import formsflow as FF
from . import scoring as S
from . import subscores as SUB
from . import toolspec as TS
from ._vendor import access as A
from ._vendor import keyindex
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .runtime import (
    Fail,
    Finding,
    peak_rss_mb,
    rights_min,
    rights_of,
    run_context_paths,
    write_json,
    write_json_atomic,
)

DEFAULT_NAME = "eval-results"


class _PrecheckFailed(Exception):
    def __init__(self, failures: list[Finding]) -> None:
        super().__init__(failures[0].message)
        self.failures = failures


def _failure_doc(failures: list[Finding], t0: float) -> dict[str, Any]:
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


def _measures(
    agg: dict[str, Any],
    tier: str,
    *,
    det: dict[str, Any],
    peak: float | None,
    n_in: int,
    n_taken: int,
    n_too_long: int,
    n_pool: int | None = None,
    qc_counts: dict[str, int] | None = None,
    fewshot: dict[str, Any] | None,
    limit: int | None,
    test_knobs: dict[str, str] | None,
    wall: float,
    rss: float,
) -> dict[str, Any]:
    o = agg["overall"]
    easy = tier == "easy"
    pool = (
        n_in if n_pool is None else n_pool
    )  # 제외 목록(qc)으로 뺀 뒤 남은 문항 — 목록이 없으면 묶음 문항 그대로
    dropped: dict[str, int] = {"beyond_limit": pool - n_taken, "prompt_too_long": n_too_long}
    if (
        qc_counts is not None
    ):  # qc 입력이 있을 때만 두 칸(없으면 장부 바이트 그대로 — eval.md §24.9.1)
        dropped.update(qc_counts)
    return {
        "eval.n": o["n"],
        "eval.accuracy": None if easy else o["accuracy"],
        "eval.accuracy_strict": None if easy else o["accuracy_strict"],
        "eval.accuracy_ci_low": None if easy else o["ci_low"],
        "eval.accuracy_ci_high": None if easy else o["ci_high"],
        "eval.bpb": o["bpb"] if easy else None,
        "eval.bpb_ci_low": o["ci_low"] if easy else None,
        "eval.bpb_ci_high": o["ci_high"] if easy else None,
        "eval.by_task": agg["by_task"],
        "eval.chance": agg["chance"],
        "eval.determinism": det,
        "eval.peak_gpu_mb": peak,
        "eval.ledger": {
            "unit": "문항",
            "in": n_in,
            "out": n_taken - n_too_long,
            "dropped": dropped,
        },
        "eval.fewshot": fewshot,  # 닫힌 책이면 null(0 과 구분 — eval.md §16.5)
        "eval.test_knobs": test_knobs,
        "eval.sample": {"limit": limit, "units_in": pool, "units_taken": n_taken}
        if limit is not None
        else None,
        "eval.extrapolated_full": None,  # 표본 실행이면 run_evaluate 가 extrap.extrapolate 로 채움
        "eval.wall_seconds": wall,
        "eval.peak_rss_mb": rss,
    }


def adapter_record(
    plan: Any, *, engine: str, modules: int | None, note: str | None = None
) -> dict[str, Any]:
    """bundle.json adapter · measure eval.adapter(eval.md §42.4) — 엔진 칸은 엔진마다(vllm: 허용 랭크·bf16·배치 불변 부분, hf: 훅 fp32)."""
    from . import adapter as AD  # noqa: PLC0415 — 비병합 갈래에서만

    p, ad = plan.params, plan.adapter_info
    vllm = p.engine == "vllm"  # 생성 채점 엔진(가짜 생성 엔진도 vLLM 자리)
    eng: dict[str, Any] = {
        "name": engine,
        "max_lora_rank": ad["max_lora_rank"] if vllm else None,
        "lora_dtype": AD.VLLM_LORA_DTYPE if vllm else AD.HF_LORA_DTYPE,
        "modules_loaded": modules,
        "lora_batch_invariant": AD.VLLM_LORA_BATCH_INVARIANT if vllm else None,
    }
    if modules is None and note:
        eng["modules_loaded_note"] = note
    rec = AD.bundle_record(
        content_id=p.adapter.content_id,
        base_content_id=p.model_base.content_id,
        scale=ad["scale"],
        alpha=ad["alpha"],
        r=ad["r"],
        check_content_id=p.adapter_check.content_id,
        engine=eng,
    )
    return rec


def run_evaluate(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    name = (bundle.get("outputs") or {}).get(checks.ROLE) or DEFAULT_NAME
    base_rss = extrap.rss_now_mb()  # 입력을 읽기 전(파이썬·의존 import 몫 — 공통 §A3 base_rss_mb)
    plan = checks.precheck(bundle.get("params") or {}, out, name=name)
    if plan.failures:
        raise _PrecheckFailed(plan.failures)
    if (
        plan.served
    ):  # 끝점 채점(eval.md §44) — 봉인 문항은 시작 전 검사가 막음(네트워크 단계로 보내지 않음)
        from . import servedflow  # noqa: PLC0415

        if plan.hit is not None and knobs.measure() is None:
            return {
                checks.ROLE: plan.hit.relative_to(out).as_posix(),
                "cached": {checks.ROLE: True},
            }
        return servedflow.run(bundle, out, argv, t0, plan, name)
    p = plan.params
    assert (
        p is not None
        and plan.model_dir is not None
        and plan.suite_dir is not None
        and plan.key is not None
    )
    brk = knobs.brk()
    test_knobs = knobs.measure()
    if plan.tier in A.SEALED and brk != "skip_access":
        try:
            A.verify(
                out,
                os.environ.get(A.TOKEN_ENV),
                tier=plan.tier,
                suite_content_id=p.suite.content_id,
            )
        except A.AccessDenied as e:
            raise Fail(
                "sealed_access_denied",
                f"봉인 tier {plan.tier} 문항을 열 수 없습니다: {e}",
                item="access.sealed_token",
            ) from e
    if plan.hit is not None and test_knobs is None:
        return {checks.ROLE: plan.hit.relative_to(out).as_posix(), "cached": {checks.ROLE: True}}
    if plan.gen:  # 생성 채점(eval.md §27.2) — 우도 갈래(아래)는 바이트 그대로
        from . import genflow  # noqa: PLC0415

        return genflow.run_generate(bundle, out, argv, t0, plan, name)
    from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

    ad = plan.adapter_info  # 비병합(eval.md §42) — 없으면 아래는 이 판 전과 같은 경로
    n_hooked: int | None = None
    if knobs.fake_engine():
        from .engines.fake import FakeScorer  # noqa: PLC0415 — 시험 손잡이로만 고르는 엔진

        if ad is None:
            scorer: Any = FakeScorer()
        else:
            from .engines import fake as FK  # noqa: PLC0415

            scorer = FakeScorer(lora=FK.fake_lora_strength(ad["scale"]))
            n_hooked = FK.fake_modules(ad["n_modules"])
    else:
        wroot = plan.weights_root
        assert wroot is not None
        scorer = hf.HFScorer(
            wroot / "model", seed=p.ci_seed, deterministic=brk != "nondeterministic"
        )
        if ad is not None:
            from . import adapter as AD  # noqa: PLC0415 — 비병합 갈래에서만

            n_hooked = len(AD.attach_hooks(scorer.model, plan.model_dir / "adapter", ad["scale"]))
    ad_rec = None
    if ad is not None:
        ad_rec = adapter_record(
            plan, engine="fake" if knobs.fake_engine() else "hf", modules=n_hooked
        )
        if n_hooked != ad["n_modules"]:
            raise Fail(
                "engine_adapter_partial",
                f"엔진 hf 가 어댑터의 대상 층 {ad['n_modules']} 가운데 {n_hooked} 에만 훅을 달았습니다(모듈 이름이 모델과 맞지 않음)",
                item="adapter.modules_loaded",
            )
    enc = hf.encoder(plan.model_dir / "tokenizer" / "tokenizer.json")
    tier = plan.tier or "main"
    # 외삽 고정 몫(eval.md §13) — t0 → S.score 직전(precheck·봉인 확인·엔진 import·모델·토크나이저 적재)에서 문항에 비례하는 몫을 뺌:
    # 고른 문항마다 하는 거름(길이 점검)은 늘 빼고, suite 가 표본이면 문항 읽기도 뺌(표본이 아니면 suite 전체를 읽으므로 고정)
    pre_score = time.monotonic()
    fixed_rss = extrap.rss_now_mb()  # 모델·토크나이저를 올린 뒤
    suite_is_sample = M.is_sample_artifact(plan.suite_m, plan.suite_dir)
    fixed_seconds = (
        (pre_score - t0) - plan.filter_seconds - (plan.read_seconds if suite_is_sample else 0.0)
    )
    sel = plan.fewshot  # few-shot 이면 과제마다 예시 덩어리 하나를 모든 시험 문항·순환 앞에 붙임(BOS 는 전체 맨 앞 한 번)
    rows = S.score(
        plan.kept,
        tier,
        scorer,
        enc,
        ci_seed=p.ci_seed,
        prefix=hf.bos_prefix(plan.model_dir),
        fewshot_prefix=sel.prefixes if sel else None,
        condition=FS.row_condition(sel.k, sel.seed) if sel else None,
        chat=plan.chat,
    )
    forms_on = (
        plan.forms_dir is not None
    )  # 승인된 표지 입력(선택 — eval.md §18.6). 없으면 아래 표지 갈래는 모두 건너뜀(바이트 불변)
    if forms_on:
        SUB.annotate_rows(rows, plan.forms_by_id)
    agg = S.aggregate(rows, plan.kept, tier, bootstrap_n=p.bootstrap_n, ci_seed=p.ci_seed)
    peak = scorer.peak_gpu_mb()
    det = scorer.determinism
    if ad_rec is not None:  # 비병합일 때만 결정 조건에 adapter 칸(eval.md §42.4)
        det = {**det, "adapter": dict(ad_rec["engine"])}
    del scorer
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    (w.path / "results.jsonl").write_text(
        "".join(
            json.dumps(r, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n" for r in rows
        ),
        encoding="utf-8",
    )
    bundle_doc: dict[str, Any] = {
        "derivation_key": plan.key,
        "eval_suite_content_id": p.suite.content_id,
        "model_content_id": plan.model_ref.content_id,
        "harness_version": S.HARNESS_VERSION if plan.chat is None else CL.HARNESS_VERSION_CHAT,
        # D2-0428 ② — main = render-1, easy = render-2 · 채팅 틀 선언 체크포인트의 main = render-3(eval.md §29 ②)
        "render": {"id": S.render_id(tier)} if plan.chat is None else plan.chat.bundle_render(),
        "seeds": [p.ci_seed],
        "scores": agg["scores"],
        "chance": agg["chance"],
        "dropped_items": plan.dropped,
    }
    if (
        sel is not None
    ):  # 닫힌 책은 새 칸 없음(바이트 불변) — few-shot 만 condition 칸이 생김(eval.md §16.5)
        bundle_doc["condition"] = FS.condition_doc(sel)
    qcp = plan.qc_plan  # 제외 목록 입력이 있을 때만 새 칸(eval.md §24.9.1)
    if qcp is not None:
        bundle_doc["qc"] = qcp.bundle
    sub_doc: dict[str, Any] | None = None
    n_unmarked = 0
    if forms_on:  # 표지 입력이 있을 때만 새 칸(eval.md §18.6)
        assert p.forms is not None
        sub_doc, _n_marked, n_unmarked = SUB.compute(
            rows, {it["id"]: it["source"] for it in plan.kept}, plan.forms_by_id, FR.rules(), tier
        )
        bundle_doc["forms"] = {
            "content_id": p.forms.content_id,
            "rule": plan.forms_header["rule"],
            "task_map": plan.forms_header["task_map"],
        }
        bundle_doc["subscores"] = sub_doc
    if ad_rec is not None:  # 비병합일 때만 새 칸(eval.md §42.4)
        bundle_doc["adapter"] = ad_rec
    write_json(w.path / "bundle.json", bundle_doc)
    (w.path / "eval_trace.jsonl").write_text(
        json.dumps({"_type": "meta", "derivation_key": plan.key}, sort_keys=True)
        + "\n"
        + "".join(
            json.dumps({"item_id": it["id"], "done": True}, ensure_ascii=False, sort_keys=True)
            + "\n"
            for it in plan.kept
        ),
        encoding="utf-8",
    )
    if (
        brk == "nondeterministic"
    ):  # 음성 대조 전용: 시각을 산출물에 넣어 재현성 시험이 차이를 잡는지 본다(stub 선례)
        (w.path / "break_nondeterministic.txt").write_text(f"{time.time_ns()}\n", encoding="utf-8")
    wall = round(time.monotonic() - t0, 3)
    measures = _measures(
        agg,
        tier,
        det=det,
        peak=peak,
        n_in=len(plan.items_all),
        n_taken=len(plan.items),
        n_too_long=sum(1 for d in plan.dropped if d["reason"] == "prompt_too_long"),
        n_pool=None if qcp is None else len(plan.items_pool),
        qc_counts=None
        if qcp is None
        else {
            w: sum(1 for v in qcp.drops.values() if v == w) for w in ("qc_excluded", "qc_unchecked")
        },
        fewshot=None
        if sel is None
        else {
            "k": sel.k,
            "seed": sel.seed,
            "form": FS.FORM,
            "shots_content_id": sel.shots_content_id,
            "tasks": {
                t: {"examples": len(sel.examples[t]), "example_tokens": len(enc(sel.prefixes[t]))}
                for t in sorted(sel.examples)
            },
            "overlap": {"items": 0, "groups": 0, "questions_excluded": sel.excluded},
        },
        limit=p.limit,
        test_knobs=test_knobs,
        wall=wall,
        rss=peak_rss_mb(),
    )
    if forms_on:
        measures["eval.subscores"] = sub_doc
        measures["eval.forms.unmarked_items"] = n_unmarked
    if qcp is not None:
        measures["eval.qc"] = qcp.measure
    if ad_rec is not None:
        measures["eval.adapter"] = ad_rec
    if measures["eval.sample"] is not None:
        ins = [(plan.suite_m, plan.suite_dir), (plan.model_m, plan.model_dir)]
        if plan.base_dir is not None:
            ins.append((plan.base_m, plan.base_dir))
        if plan.shots_dir is not None:
            ins.append((plan.shots_m, plan.shots_dir))
        if plan.forms_dir is not None:
            ins.append((plan.forms_m, plan.forms_dir))
        ins += [(m, d) for _c, d, m in plan.qc_inputs]
        up = extrap.upstream_basis(ins)
        measures["eval.extrapolated_full"] = extrap.extrapolate(
            measures["eval.sample"],
            by="문항",
            wall=wall,
            peak=measures["eval.peak_rss_mb"],
            base=base_rss,
            inputs_sample=any(M.is_sample_artifact(m, d) for m, d in ins),
            upstream=up[0] if up else None,
            upstream_by=up[1] if up else None,
            fixed_seconds=max(fixed_seconds, 0.0),
            fixed_rss_mb=fixed_rss,
        )
    body = checks.resolved_body(p)
    M.write_resolved_config(w.path, body=body)
    write_json(w.path / M.MEASURES_NAME, measures)
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {checks.COMMAND} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: getattr(p, k) for k in checks.CACHE_IGNORE},
    )
    write_json(w.path / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)
    probs = checks.postcheck(
        w.path, params=p, suite_items=plan.items, tier=tier, root=checks.input_root(out)
    )
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": plan.key,
            "name": name,
            "type": "eval_results",
            "provenance_class": "derived",
            "parents": checks.parents_of(p),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": p.engine,
                "engine_versions": plan.engine_versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": plan.model_m.get("tokenizer_line"),
            "chat_line": None,
            "rights": rights_min(
                rights_of(plan.suite_m),
                rights_of(plan.model_m),
                *([rights_of(plan.shots_m)] if sel is not None else []),
                *([rights_of(plan.base_m)] if plan.base_dir is not None else []),
            ),
            "measures": M.MEASURES_NAME,
        }
    )
    if (
        test_knobs is None
    ):  # 시험 손잡이가 켜진 산출물은 캐시 포인터에 올리지 않음 — 정상 실행이 재사용하지 않게
        keyindex.record(out, plan.key, final)
    return {checks.ROLE: final.relative_to(out).as_posix(), "cached": {checks.ROLE: False}}


def cmd_evaluate(a: argparse.Namespace, argv: list[str]) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 파일을 읽지 못함 — {e}", file=sys.stderr)
        return 2
    raw = bundle.get("params") or {}
    if a.precheck_only:
        plan = checks.precheck(
            raw, out, name=(bundle.get("outputs") or {}).get(checks.ROLE) or DEFAULT_NAME
        )
        for n in plan.notes:
            print(f"{TOOL}: 알림 — {n}")
        for f in plan.failures:
            print(
                f"{TOOL}: {f.item}: {f.error}: {f.message}\n  다음: {recovery(f.error)}",
                file=sys.stderr,
            )
        if not plan.failures:
            print(
                f"{TOOL}: 시작 전 검사 통과(문항 {len(plan.items)}) — 같은 명령을 --precheck-only 없이 돌립니다"
            )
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
    run_dir = Path(a.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    status = run_dir / ("status.sample.json" if raw.get("limit") is not None else "status.json")
    try:
        res = run_evaluate(bundle, out, argv, t0)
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
        print(f"{TOOL}: 끝 — results {res[checks.ROLE]}")
        return 0
    except _PrecheckFailed as e:
        write_json_atomic(status, _failure_doc(e.failures, t0))
        for f in e.failures:
            print(f"{TOOL}: {f.item}: {f.error}: {f.message}", file=sys.stderr)
        return exit_code(e.failures[0].error)
    except Fail as e:
        write_json_atomic(status, _failure_doc([Finding(e.item, e.error_type, e.message)], t0))
        print(f"{TOOL}: {e.error_type}: {e.message}", file=sys.stderr)
        return exit_code(e.error_type)
    except Exception as e:  # noqa: BLE001 — 분류 안 된 실패도 status 에 남김
        doc = _failure_doc([Finding("internal", "internal_error", f"{type(e).__name__}: {e}")], t0)
        doc["traceback"] = traceback.format_exc()
        write_json_atomic(status, doc)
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
        prog="pmodel_eval", description="eval — 평가 하네스(docs/tools/eval.md)"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("evaluate", help="eval_suite × 체크포인트 → eval_results")
    r.add_argument("--params", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--run-dir", required=True)
    r.add_argument("--corpus-dir")
    r.add_argument("--precheck-only", action="store_true")
    fm = sub.add_parser("forms", help="반입 qa_jsonl → item_forms(문항 꼴 표지) + 사람 확인 시트")
    fm.add_argument("--params", required=True)
    fm.add_argument("--out", required=True)
    fm.add_argument("--run-dir", required=True)
    fm.add_argument("--corpus-dir")
    fm.add_argument("--precheck-only", action="store_true")
    fc = sub.add_parser(
        "formcheck", help="사람이 채운 시트 양식 → form_check(표지 정밀도·놓침 Wilson)"
    )
    fc.add_argument("--params", required=True)
    fc.add_argument("--out", required=True)
    fc.add_argument("--run-dir", required=True)
    fc.add_argument("--corpus-dir")
    fc.add_argument("--precheck-only", action="store_true")
    hs = sub.add_parser(
        "heldsuite", help="보존 목록 + 재료 → held_suite(떼어 둔 몫 평가 묶음, 과제 하나)"
    )
    hs.add_argument("--params", required=True)
    hs.add_argument("--out", required=True)
    hs.add_argument("--run-dir", required=True)
    hs.add_argument("--corpus-dir")
    hs.add_argument("--precheck-only", action="store_true")
    for qn, qh in (
        ("qcsheet", "확인할 문항 → qc_sheet(판정 시트 — 정답 모르고 풀 칸 rows · 열쇠 key)"),
        ("qcapply", "판정한 시트 + 두 판정 파일·열람 장부 → qc_exclusions(글 없는 제외 목록)"),
    ):
        q = sub.add_parser(qn, help=qh)
        q.add_argument("--params", required=True)
        q.add_argument("--out", required=True)
        q.add_argument("--run-dir", required=True)
        q.add_argument("--corpus-dir")
        q.add_argument("--precheck-only", action="store_true")
    vd = sub.add_parser(
        "validity",
        help="한 모델의 우도·생성 결과 묶음 → baseline_validity(하네스 타당성 관문 — eval.md §27.3)",
    )
    vd.add_argument("--params", required=True)
    vd.add_argument("--out", required=True)
    vd.add_argument("--run-dir", required=True)
    vd.add_argument("--corpus-dir")
    vd.add_argument("--precheck-only", action="store_true")
    pr = sub.add_parser(
        "probe",
        help="init 체크포인트 + 감시 벤치·개발 기출 → forgetting_probe(학습 중 망각 문항 — eval.md §30)",
    )
    pr.add_argument("--params", required=True)
    pr.add_argument("--out", required=True)
    pr.add_argument("--run-dir", required=True)
    pr.add_argument("--corpus-dir")
    pr.add_argument("--precheck-only", action="store_true")
    wsp = sub.add_parser(
        "watchsuite",
        help="감시 벤치 반입 하나 → eval_suite(망각 감시 생성 채점 묶음 — eval.md §31)",
    )
    wsp.add_argument("--params", required=True)
    wsp.add_argument("--out", required=True)
    wsp.add_argument("--run-dir", required=True)
    wsp.add_argument("--corpus-dir")
    wsp.add_argument("--precheck-only", action="store_true")
    tbp = sub.add_parser(
        "trainblock",
        help="평가 전용 벤치 반입들(+ 떼어 둔 몫 묶음) → blocklist(외부 벤치 차단 목록 — 파생 층만, eval.md §34)",
    )
    tbp.add_argument("--params", required=True)
    tbp.add_argument("--out", required=True)
    tbp.add_argument("--run-dir", required=True)
    tbp.add_argument("--corpus-dir")
    tbp.add_argument("--precheck-only", action="store_true")
    lpp = sub.add_parser(
        "leakprint",
        help="근접 색인(봉인 셋) + 열린 개발 묶음 둘 → leak_list(다섯 평가 몫 지문 목록 — 글 없음, eval.md §48)",
    )
    lpp.add_argument("--params", required=True)
    lpp.add_argument("--out", required=True)
    lpp.add_argument("--run-dir", required=True)
    lpp.add_argument("--corpus-dir")
    lpp.add_argument("--precheck-only", action="store_true")
    acp = sub.add_parser(
        "adaptercheck",
        help="LoRA 병합 산출 + 그 init + 열린 묶음 → adapter_check(비병합 채점 = 병합본 채점 동일성 점검 — eval.md §42.5)",
    )
    acp.add_argument("--params", required=True)
    acp.add_argument("--out", required=True)
    acp.add_argument("--run-dir", required=True)
    acp.add_argument("--corpus-dir")
    acp.add_argument("--precheck-only", action="store_true")
    pc = sub.add_parser("postcheck", help="완성된 산출물 하나를 다시 전수 검사")
    pc.add_argument("artifact")
    ts = sub.add_parser("toolspec", help="EvalParams → tool.toml [parameters] 생성·대조")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "evaluate":
        return cmd_evaluate(a, argv)
    if a.cmd in FF.COMMANDS:
        return FF.cmd_run(a.cmd, a, argv)
    if a.cmd == "heldsuite":
        from . import heldflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

        return heldflow.cmd_run(a, argv)
    if a.cmd in ("qcsheet", "qcapply"):
        from . import qcflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

        return qcflow.cmd_run(a.cmd, a, argv)
    if a.cmd == "validity":
        from . import validflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

        return validflow.cmd_run(a, argv)
    if a.cmd == "probe":
        from . import probeflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

        return probeflow.cmd_run(a, argv)
    if a.cmd == "watchsuite":
        from . import watchflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

        return watchflow.cmd_run(a, argv)
    if a.cmd == "trainblock":
        from . import tbflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

        return tbflow.cmd_run(a, argv)
    if a.cmd == "leakprint":
        from . import leakflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

        return leakflow.cmd_run(a, argv)
    if a.cmd == "adaptercheck":
        from . import adapterflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음(어댑터 입력 검사만 함수 안에서)

        return adapterflow.cmd_run(a, argv)
    if a.cmd == "postcheck":
        return cmd_postcheck(a)
    return cmd_toolspec(a)
