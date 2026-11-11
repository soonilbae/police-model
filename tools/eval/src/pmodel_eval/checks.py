# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""eval 시작 전·종료 검사(docs/tools/eval.md §5, 공통 §A5, D2-0048).

- `precheck(raw_params, out, names)` — 시작 전 전수 조사. 봉인 토큰은 여기서 **소비하지 않는다**(실행 때 cli 가 verify).
- `postcheck(art, …)` — eval_results 의 종료 검사(types checks + eval.render_matches_tier·rescore·rotations_complete·no_absolute_paths + 공통 셋).
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, knobs
from . import scoring as S
from . import suitecheck as SC
from . import tokline as TL
from ._vendor import access as A
from ._vendor import keyindex
from ._vendor import manifest as M
from .ckcheck import checkpoint_problems
from .params import EvalParams
from .runtime import (
    Fail,
    Finding,
    _find_dir,
    absolute_path_problems,
    common_artifact_problems,
    engine_status,
    input_root,
    machine_roots,
    read_input,
    revoked_problems,
    rights_of,
    sample_problem,
)

SRC_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[4]
COMMAND = "evaluate"
ROLE = "results"
ENGINE_DISTS = (
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "accelerate",
    "huggingface-hub",
)
IMPLEMENTED = {
    "engine": ["hf"],
    "scoring": ["letter_likelihood"],
    "position": ["balanced_cyclic"],
    "condition": ["closed"],
}
CACHE_IGNORE = ("log_level",)
OUTDATED: dict[str, str] = {}
MEASURES = (
    "eval.n",
    "eval.accuracy",
    "eval.accuracy_strict",
    "eval.accuracy_ci_low",
    "eval.accuracy_ci_high",
    "eval.bpb",
    "eval.bpb_ci_low",
    "eval.bpb_ci_high",
    "eval.by_task",
    "eval.chance",
    "eval.determinism",
    "eval.peak_gpu_mb",
    "eval.ledger",
    "eval.sample",
    "eval.extrapolated_full",
    "eval.test_knobs",
    "eval.wall_seconds",
    "eval.peak_rss_mb",
)
RESULT_KEYS = (
    "problem_idx",
    "repeat",
    "reward",
    "item_id",
    "native_id",
    "task",
    "prompt",
    "prompt_hash",
    "chat_line",
    "gen_config",
    "condition",
    "model_output",
    "expected_answer",
    "extracted_answer",
    "scoring_details",
    "metadata",
)
OUTPUT_KEYS = {"continuation", "sum_logits", "num_tokens", "is_greedy"}
BUNDLE_KEYS = (
    "derivation_key",
    "eval_suite_content_id",
    "model_content_id",
    "harness_version",
    "render",
    "seeds",
    "scores",
    "chance",
    "dropped_items",
)
MEMORY_SHARE = 0.9


@dataclass
class Plan:
    params: EvalParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    model_role: str = "model"
    suite_dir: Path | None = None
    model_dir: Path | None = None
    suite_m: dict[str, Any] = field(default_factory=dict)
    model_m: dict[str, Any] = field(default_factory=dict)
    tier: str | None = None
    items_all: list[dict[str, Any]] = field(default_factory=list)
    items: list[dict[str, Any]] = field(default_factory=list)
    engine_versions: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    hit: Path | None = None
    kept: list[dict[str, Any]] = field(default_factory=list)  # 길이 초과로 뺀 뒤 채점할 문항(id 순)
    dropped: list[dict[str, str]] = field(
        default_factory=list
    )  # bundle.dropped_items[{item_id, reason}]
    # 외삽 고정 몫(eval.md §13) — 둘레 시간(초), 산출물에는 쓰지 않음: 문항 읽기(suite 전체 경계 검사)·거름(고른 문항마다 토큰화하는 길이 점검)
    read_seconds: float = 0.0
    filter_seconds: float = 0.0

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))

    @property
    def model_ref(self) -> Any:
        assert self.params is not None
        return self.params.model if self.model_role == "model" else self.params.model_native


def params_for_identity(p: EvalParams) -> dict[str, Any]:
    d = p.model_dump(mode="json")
    for k in CACHE_IGNORE:
        d.pop(k, None)
    return d


def resolved_body(p: EvalParams) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": COMMAND,
        "contract_version": CONTRACT_VERSION,
        "params": params_for_identity(p),
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": {},
    }


def parents_of(p: EvalParams) -> list[dict[str, str]]:
    m_role, ref = ("model", p.model) if p.model is not None else ("model_native", p.model_native)
    assert ref is not None
    return [
        {"role": "suite", "content_id": p.suite.content_id},
        {"role": m_role, "content_id": ref.content_id},
    ]


def derivation_key(p: EvalParams, *, line: str | None, engine_versions: dict[str, str]) -> str:
    body = resolved_body(p)
    return M.derivation_key(
        parents=parents_of(p),
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=p.engine,
        engine_versions=engine_versions,
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], REPO_ROOT),
        image_digest=None,
        tokenizer_line=line,
        chat_line=None,
        seed=p.ci_seed,
    )


def _json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def precheck(raw_params: dict[str, Any], out: Path, *, name: str | None = None) -> Plan:
    from pydantic import ValidationError  # noqa: PLC0415 — 가벼운 의존

    plan = Plan()
    for k in sorted(set(raw_params) & set(OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {OUTDATED[k]}")
    try:
        p = EvalParams.model_validate(raw_params)
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return plan
    plan.params = p
    for k, allowed in IMPLEMENTED.items():
        v = getattr(p, k)
        bad = [x for x in (v if isinstance(v, list) else [v]) if x not in allowed]
        if bad:
            plan.fail(
                "params.implemented",
                "param_value_not_implemented",
                f"{k} = {bad} 는 이 판에서 구현되지 않았습니다(구현: {', '.join(allowed)})",
            )
    # inputs.one_model (입력을 읽기 전에 — 어느 쪽을 읽을지 정함)
    if (p.model is None) == (p.model_native is None):
        plan.fail(
            "inputs.one_model",
            "input_invalid",
            "model 과 model_native 가운데 정확히 하나만 줍니다(둘 다 또는 둘 다 없음)",
        )
        return plan
    plan.model_role = "model" if p.model is not None else "model_native"
    root = input_root(out)
    is_sample = p.limit is not None
    try:
        plan.suite_dir, plan.suite_m = read_input(root, "suite", p.suite, ("eval_suite",))
        want = ("checkpoint_hf",) if plan.model_role == "model" else ("checkpoint_native",)
        plan.model_dir, plan.model_m = read_input(root, plan.model_role, plan.model_ref, want)
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return plan
    for role, d, m in (
        ("suite", plan.suite_dir, plan.suite_m),
        (plan.model_role, plan.model_dir, plan.model_m),
    ):
        try:
            why = sample_problem(m, d, consumer_is_sample=is_sample)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    # inputs.boundary_recheck
    t_read = time.monotonic()
    try:
        plan.items_all, sp = SC.boundary_problems(plan.suite_dir)
        plan.read_seconds = time.monotonic() - t_read
    except Fail as e:
        plan.fail(
            "inputs.boundary_recheck", e.error_type, f"suite(eval_suite) 경계 검사: {e.message}"
        )
        sp = None
    if sp:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "suite(eval_suite) 경계 검사 실패: " + "; ".join(sp[:5]),
        )
    cprobs = checkpoint_problems(plan.model_dir, manifest_line=plan.model_m.get("tokenizer_line"))
    eng = [c for c in cprobs if "엔진이 없어" in c]
    if eng and knobs.fake_engine():  # 가짜 엔진 시험: 가중치 이름·모양 대조(엔진 필요)만 건너뜀
        plan.notes.append("가짜 엔진 — 체크포인트 가중치 이름·모양 대조는 건너뜀(엔진 없음)")
        eng = []
        cprobs = [c for c in cprobs if "엔진이 없어" not in c]
    if eng:
        plan.fail(
            "inputs.boundary_recheck", "engine_missing", f"{plan.model_role} 경계 검사: {eng[0]}"
        )
    other = [c for c in cprobs if c not in eng]
    if other:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            f"{plan.model_role} 경계 검사 실패: " + "; ".join(other[:5]),
        )
    try:
        if _json(plan.model_dir / "checkpoint.json").get("format") != "hf":
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                "체크포인트 checkpoint.json.format 이 hf 가 아님(판 1)",
            )
    except (OSError, ValueError):
        pass
    plan.items = plan.items_all[: p.limit] if p.limit is not None else list(plan.items_all)
    # access.sealed_token
    try:
        plan.tier = A.read_tier(plan.suite_dir)
    except A.AccessDenied as e:
        plan.fail("access.sealed_token", "input_invalid", str(e))
    if plan.tier in A.SEALED:
        plan.notes.append(
            f"봉인 문항({plan.tier}) 확인은 실제 실행 때 합니다(시작 전 검사는 토큰을 쓰지 않음)"
        )
    # tokenizer.probes_match
    try:
        tp = TL.probes_match_problems(
            plan.model_dir / "tokenizer", _json(plan.model_dir / "tokenizer-audit.json")
        )
        if tp:
            plan.fail("tokenizer.probes_match", "input_invalid", "; ".join(tp))
    except ImportError as e:
        plan.fail(
            "tokenizer.probes_match",
            "engine_missing",
            f"tokenizers 가 없어 probe 를 다시 인코딩하지 못함 — {e}",
        )
    except (OSError, ValueError) as e:
        plan.fail(
            "tokenizer.probes_match",
            "input_invalid",
            f"모델의 tokenizer-audit.json 을 읽지 못함 — {e}",
        )
    # upstream.revoked
    rv = revoked_problems(root, [p.suite.content_id, plan.model_ref.content_id])
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    # rights.evaluate_allowed
    if rights_of(plan.suite_m)["evaluate"] == "deny":
        plan.fail(
            "rights.evaluate_allowed",
            "rights_action_denied",
            f"평가 묶음 `{plan.suite_m.get('name')}` 의 rights.evaluate = deny",
        )
    # env.*
    if knobs.fake_engine():
        plan.engine_versions, eprobs = engine_status(("tokenizers",))
        if eprobs:
            plan.fail(
                "env.engine_present",
                "engine_missing",
                "가짜 엔진에 쓸 tokenizers 확인 실패: " + "; ".join(eprobs),
            )
        plan.notes.append(
            "가짜 엔진(PMODEL_EVAL_ENGINE=fake) — GPU·메모리 검사는 하지 않음, 산출물은 시험 표지가 붙음"
        )
    else:
        plan.engine_versions, eprobs = engine_status(ENGINE_DISTS)
    if eprobs or knobs.fake_engine():
        if eprobs and not knobs.fake_engine():
            plan.fail(
                "env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs)
            )
    else:
        from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

        ok, n, gname = hf.gpu_status()
        if not ok or n < 1:
            plan.fail(
                "env.gpu",
                "gpu_unavailable",
                "torch.cuda 가 GPU 를 보지 못합니다(CUDA_VISIBLE_DEVICES·드라이버 확인)",
            )
        else:
            plan.notes.append(f"GPU: {gname}")
        try:
            cfg = _json(plan.model_dir / "model" / "config.json")
            meta = _json(plan.model_dir / "checkpoint.json")
            enc = hf.encoder(plan.model_dir / "tokenizer" / "tokenizer.json")
            t_est = time.monotonic()
            longest = max(
                (
                    len(
                        enc(
                            S.render_easy(it["prompt"]["question"])
                            if plan.tier == "easy"
                            else S.render(
                                it["prompt"]["question"],
                                [o["text"] for o in it["prompt"]["options"]],
                            )
                        )
                    )
                    + 8
                    for it in plan.items
                ),
                default=0,
            )
            plan.filter_seconds += time.monotonic() - t_est
            est = (
                int(meta.get("params") or 0) * 2
                + longest * hf.BATCH_V1 * int(cfg.get("vocab_size", 0)) * 4
            )
            cap = (
                hf.device_memory_bytes() if ok and n else None
            )  # eval 파라미터에 gpu_memory_gb 가 없어 장치 실제 용량으로
            if cap is not None and est > MEMORY_SHARE * cap:
                plan.fail(
                    "env.memory_estimate",
                    "gpu_memory_insufficient",
                    f"추론 메모리 추정 {est / 1e9:.2f} GB 가 GPU 한 장({cap / 1e9:.0f} GB)의 {int(MEMORY_SHARE * 100)}% 를 넘음",
                )
            plan.notes.append(
                f"추론 메모리 추정 {est / 1e9:.3f} GB(가장 긴 프롬프트 {longest} 토큰)"
            )
        except (OSError, ValueError, KeyError) as e:
            plan.fail(
                "env.memory_estimate",
                "input_invalid",
                f"메모리 추정에 쓸 모델 파일을 읽지 못함 — {e}",
            )
    # 길이 초과(eval.md §3 ⑧, D2-0189 ⑲): 렌더한 프롬프트 + 이어쓰기 토큰 수 > 모델 max_position_embeddings 인 문항은 빼고 셈
    plan.kept = list(plan.items)
    if not eprobs and plan.model_dir is not None:
        try:
            from .engines import hf  # noqa: PLC0415 — encoder 는 tokenizers 만 씀

            enc = hf.encoder(plan.model_dir / "tokenizer" / "tokenizer.json")
            max_len = int(
                _json(plan.model_dir / "model" / "config.json")["max_position_embeddings"]
            )
            t_long = time.monotonic()
            long_ids = S.too_long_ids(
                plan.items, plan.tier or "main", enc, max_len, hf.bos_prefix(plan.model_dir)
            )
            plan.filter_seconds += time.monotonic() - t_long
            plan.kept = [it for it in plan.items if it["id"] not in long_ids]
            plan.dropped = [{"item_id": i, "reason": "prompt_too_long"} for i in sorted(long_ids)]
            if long_ids:
                plan.notes.append(
                    f"모델 최대 길이 {max_len} 를 넘는 문항 {len(long_ids)}개는 채점하지 않고 셈(자르지 않음)"
                )
        except (OSError, ValueError, KeyError) as e:
            plan.fail(
                "env.memory_estimate",
                "input_invalid",
                f"길이 검사에 쓸 모델 파일을 읽지 못함 — {e}",
            )
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        probe = Path(out) / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        plan.fail(
            "output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없습니다: {out} — {e}"
        )
    if plan.failures:
        return plan
    plan.key = derivation_key(
        p, line=plan.model_m.get("tokenizer_line"), engine_versions=plan.engine_versions
    )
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
                plan.notes.append(f"같은 derivation_key 의 완성본을 재사용({why})")
    return plan


# ══════════════════════════ 종료 검사 ══════════════════════════


def render_problems(
    rows: list[dict[str, Any]],
    bundle: dict[str, Any],
    suite_items: list[dict[str, Any]] | None,
    tier: str | None,
) -> list[str]:
    """eval.render_matches_tier(D2-0428 ②, eval.md §15) — 줄마다 prompt 가 문항 글에서 다시 렌더한 것과 같음.

    easy = render-2(`질문: …\\n답:` — 보기 줄 없음), 그 밖(main·봉인 tier) = render-1(순환 r 로 돌린 보기 목록).
    bundle.json render.id 도 tier 의 렌더 이름과 같아야 함. 문항 글과 대조 — suite 를 못 읽었으면(suite_items None) 줄 대조는 건너뜀.
    """
    probs: list[str] = []
    want_id = S.render_id(tier)
    got = bundle.get("render")
    got_id = got.get("id") if isinstance(got, dict) else None
    if got_id != want_id:
        probs.append(
            f"eval.render_matches_tier: bundle.json render.id {got_id!r} ≠ tier {tier or 'main'} 의 {want_id!r}"
        )
    if suite_items is None:
        return probs
    by_id = {it["id"]: it for it in suite_items}
    easy = tier == "easy"
    for r in rows:
        it = by_id.get(r["item_id"])
        if it is None:  # 집합 불일치는 results.items_match_suite 몫
            continue
        q = it["prompt"]["question"]
        if easy:
            want = S.render_easy(q)
        else:
            opts = [o["text"] for o in it["prompt"]["options"]]
            want = S.render(q, S.rotate(opts, int(r["repeat"])))
        if r["prompt"] != want:
            probs.append(
                f"eval.render_matches_tier: {r['item_id']} 순환 {r['repeat']} 의 prompt 가 {want_id} 로 다시 렌더한 것과 다름"
                + (" (easy 는 보기 줄이 없어야 함)" if easy else "")
            )
            break
        if r["prompt_hash"] != hashlib.sha256(r["prompt"].encode("utf-8")).hexdigest():
            probs.append(
                f"eval.render_matches_tier: {r['item_id']} 의 prompt_hash 가 prompt 와 다름"
            )
            break
    return probs


def results_problems(
    art: Path,
    suite_items: list[dict[str, Any]] | None,
    *,
    tier: str | None,
    bootstrap_n: int,
    ci_seed: int,
) -> list[str]:
    probs: list[str] = []
    try:
        rows = [
            json.loads(x)
            for x in (art / "results.jsonl").read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return [f"jsonl.parse_utf8: results.jsonl — {e}"]
    for r in rows:
        if not isinstance(r, dict) or any(k not in r for k in RESULT_KEYS):
            probs.append("results.required_fields: 키가 빠진 줄")
            break
        mo = r["model_output"]
        if not (
            isinstance(mo, list)
            and mo
            and all(isinstance(o, dict) and set(o) == OUTPUT_KEYS for o in mo)
        ):
            probs.append(f"results.required_fields: {r['item_id']} 의 model_output 꼴이 틀림")
            break
    if probs:
        return probs
    keys = [(r["problem_idx"], r["repeat"]) for r in rows]
    if keys != sorted(keys) or len(set(keys)) != len(keys):
        probs.append("results.order: (problem_idx, repeat) 오름차순·중복 없음이 아님")
    try:
        bundle = _json(art / "bundle.json")
    except (OSError, ValueError) as e:
        return [*probs, f"results.bundle: bundle.json 을 읽지 못함 — {e}"]
    miss = [k for k in BUNDLE_KEYS if k not in bundle]
    if miss:
        return [*probs, f"results.bundle: 키 없음 {miss}"]
    dropped = {d.get("item_id") for d in bundle.get("dropped_items") or []}
    if suite_items is not None and sorted({r["item_id"] for r in rows}) != sorted(
        it["id"] for it in suite_items if it["id"] not in dropped
    ):
        probs.append(
            "results.items_match_suite: item_id 집합 ≠ 평가 묶음 문항 id 집합 − dropped_items"
        )
    reps: dict[str, set[int]] = {}
    for r in rows:
        reps.setdefault(r["task"], set()).add(r["repeat"])
    expect = sum(int(v["n"]) * len(reps.get(t, ())) for t, v in bundle["scores"].items())
    if expect != len(rows):
        probs.append(f"results.bundle: Σ n × 순환 수 {expect} ≠ results 줄 수 {len(rows)}")
    # eval.rotations_complete
    easy = tier == "easy"
    by_item: dict[int, list[int]] = {}
    for r in rows:
        by_item.setdefault(r["problem_idx"], []).append(r["repeat"])
    for idx, rr in by_item.items():
        k = len(next(r for r in rows if r["problem_idx"] == idx)["model_output"])
        want = [0] if easy else list(range(k))
        if sorted(rr) != want:
            probs.append(f"eval.rotations_complete: 문항 {idx} 의 순환 {sorted(rr)} ≠ {want}")
            break
    probs += render_problems(rows, bundle, suite_items, tier)
    # eval.rescore
    probs += S.rescore_rows(rows)
    pseudo: dict[int, dict[str, Any]] = {}
    for r in rows:
        pseudo.setdefault(
            r["problem_idx"],
            {"task": r["task"], "prompt": {"options": r["model_output"]}, "exposure": {}},
        )
    items_view = [
        pseudo.get(i, {"task": "", "prompt": {"options": [0]}})
        for i in range(max(pseudo, default=-1) + 1)
    ]
    agg = S.aggregate(
        rows, items_view, "easy" if easy else "main", bootstrap_n=bootstrap_n, ci_seed=ci_seed
    )
    if agg["scores"] != bundle["scores"] or agg["chance"] != bundle["chance"]:
        probs.append("eval.rescore: results 에서 다시 센 점수·CI·우연 수준이 bundle.json 과 다름")
    return probs


LEDGER_REASONS = ("beyond_limit", "prompt_too_long")


def ledger_closure_problems(art: Path) -> list[str]:
    """eval.ledger_closure — 문항 장부 in = out + Σ dropped(사유 닫힌 목록), dropped.prompt_too_long = bundle.dropped_items 수."""
    try:
        led = _json(art / M.MEASURES_NAME).get("eval.ledger")
        bundle = _json(art / "bundle.json")
    except (OSError, ValueError) as e:
        return [f"eval.ledger_closure: measures.json·bundle.json 을 읽지 못함 — {e}"]
    if not isinstance(led, dict) or not isinstance(led.get("dropped"), dict):
        return [f"eval.ledger_closure: eval.ledger 꼴이 아님: {led!r}"]
    probs = []
    if set(led["dropped"]) - set(LEDGER_REASONS):
        probs.append(
            f"eval.ledger_closure: 닫힌 목록 밖 사유 {sorted(set(led['dropped']) - set(LEDGER_REASONS))}"
        )
    if led.get("in") != led.get("out", 0) + sum(led["dropped"].values()):
        probs.append(f"eval.ledger_closure: in {led.get('in')} ≠ out {led.get('out')} + Σ dropped")
    if led["dropped"].get("prompt_too_long", 0) != len(bundle.get("dropped_items") or []):
        probs.append("eval.ledger_closure: dropped.prompt_too_long ≠ bundle.dropped_items 수")
    return probs


def postcheck(
    art: Path,
    *,
    params: EvalParams | None = None,
    suite_items: list[dict[str, Any]] | None = None,
    tier: str | None = None,
) -> list[str]:
    art = Path(art)
    if params is None:
        m = M.read_manifest(art)
        if m is None:
            return ["artifact.files_listed: manifest 가 없음(완성되지 않은 디렉터리)"]
        params = EvalParams.model_validate(
            M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        )
    if suite_items is None or tier is None:
        sd = _find_dir(input_root(art.parents[2]), params.suite.content_id)
        if sd is None:
            return ["results.items_match_suite: parent 평가 묶음을 출력 루트에서 찾지 못함"]
        allx = SC.load_items(sd)
        suite_items = allx[: params.limit] if params.limit is not None else allx
        tier = A.read_tier(sd)
    probs = results_problems(
        art, suite_items, tier=tier, bootstrap_n=params.bootstrap_n, ci_seed=params.ci_seed
    )
    probs += ledger_closure_problems(art)
    probs += absolute_path_problems(art, machine_roots(), check="eval.no_absolute_paths")
    probs += common_artifact_problems(art, MEASURES)
    return probs
