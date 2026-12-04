# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""eval 시작 전·종료 검사(docs/tools/eval.md §5, 공통 §A5, D2-0048).

- `precheck(raw_params, out, names)` — 시작 전 전수 조사. 봉인 토큰은 여기서 **소비하지 않는다**(실행 때 cli 가 verify).
- `postcheck(art, …)` — eval_results 의 종료 검사(types checks + eval.render_matches_tier·rescore·rotations_complete·no_absolute_paths
  + few-shot 이면 eval.fewshot_recompute + 공통 셋).
- few-shot(eval.md §16): `shots` 입력과 `fewshot_k` 가 조건을 정함(둘 다 있으면 fewshot, 둘 다 없으면 closed). 닫힌 책은 세 칸이
  resolved params 본문·parents·bundle 에서 빠져 바이트가 이 판 전과 같다.
- 문항 꼴 표지(eval.md §18.6): 선택 입력 `forms`(승인된 item_forms)가 있을 때만 결과 줄 metadata.item_form·bundle forms·subscores·measure 둘이 생긴다.
  표지가 없으면 본문·parents·bundle·measures 모두 이 판 전과 같은 바이트(forms 칸과 forms 명령 전용 칸은 resolved params 본문에서 빠짐).
- 품질 확인 제외 목록(eval.md §24.9.1 — QC3): 선택 입력 `qc`(qc_exclusions 여럿)가 있을 때만 목록 원천 문항을 정책대로 빼고(bundle dropped_items 사유
  qc_excluded·qc_unchecked) bundle qc·measure eval.qc·장부 dropped 두 칸이 생긴다. 없으면 본문·parents·bundle·measures 모두 이 판 전과 같은 바이트.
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
from . import fewshot as FS
from . import formrules as FR
from . import formsflow as FF
from . import qcuse as QU
from . import scoring as S
from . import subscores as SUB
from . import suitecheck as SC
from . import tokline as TL
from ._vendor import access as A
from ._vendor import keyindex
from ._vendor import manifest as M
from .ckcheck import checkpoint_problems
from .params import (
    LEAKPRINT_ONLY_KEYS,
    PROBE_ONLY_KEYS,
    QC_ONLY_KEYS,
    TRAINBLOCK_ONLY_KEYS,
    VALIDITY_ONLY_KEYS,
    EvalParams,
)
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
    "engine": ["hf", "vllm", "openai_http"],
    "scoring": ["letter_likelihood", "generate_parse"],
    "position": ["balanced_cyclic"],
    "condition": ["closed", "fewshot"],
}
CACHE_IGNORE = ("log_level",)
FEWSHOT_KEYS = (
    "shots",
    "fewshot_k",
    "fewshot_seed",
)  # 닫힌 책이면 resolved params 본문에서 빠지는 세 칸(eval.md §16.2)
FORMS_ONLY_KEYS = (
    "qa",
    "pool",
    "sheet",
    "item_forms",
    "forms_seed",
)  # forms·formcheck 명령 전용 칸 — evaluate 의 정체성(resolved params 본문)에서 늘 빠짐
HELD_ONLY_KEYS = (
    "task",
    "seed",
    "size",
    "strata",
    "registry",
    "case_qa",
    "law_qa",
    "law_train",
    "statute",
    "prec",
    "issue_qa",
    "passage",
    "exclude_suite",
    "calc_sft",
    "calc_rl",
    "calc_sheet",
    "deadline",
    "rule_calc",
)  # heldsuite 명령 전용 칸(eval.md §21.3) — evaluate 의 정체성에서 늘 빠짐(바이트 불변 — EV-20·EV-44)
FORMS_MEASURES = (
    "eval.subscores",
    "eval.forms.unmarked_items",
)  # forms 입력이 있을 때만 measures 에 더해짐
QC_MEASURES = (QU.MEASURE,)  # qc 입력이 있을 때만 measures 에 더해짐(eval.md §24.9.1)
ADAPTER_MEASURES = ("eval.adapter",)  # 어댑터 입력이 있을 때만 measures 에 더해짐(eval.md §42.4)
#: 비병합 채점 입력 칸(eval.md §42.2) — 셋이 함께, adapter_scale 은 그때만. 없으면 resolved params 본문에서 빠짐(바이트 불변)
ADAPTER_ROLES = ("model_base", "adapter", "adapter_check")
ADAPTER_KEYS = (*ADAPTER_ROLES, "adapter_scale")
#: 지역 vLLM 엔진의 문맥 상한·동시 처리 수(EV-ctx — eval.md §46). null 이면 resolved params 본문에서 빠짐(기존 run 의 열쇠·바이트 불변)
ENGINE_CTX_KEYS = ("engine_max_model_len", "engine_max_num_seqs")
FEWSHOT_TIERS = ("easy", "main")  # 예시 묶음으로 받는 tier — 봉인 tier 는 예시로도 쓰지 않음(§16.4)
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
    "eval.fewshot",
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
    # 문항 꼴 표지(eval.md §18.6) — 선택 입력 forms. 없으면 아래 칸은 모두 비어 있음
    forms_dir: Path | None = None
    forms_m: dict[str, Any] = field(default_factory=dict)
    forms_header: dict[str, Any] = field(default_factory=dict)
    forms_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    # 품질 확인 제외 목록(eval.md §24.9.1) — 선택 입력 qc. 없으면 qc_plan 은 None, items_pool = items_all
    qc_inputs: list[tuple[str, Path, dict[str, Any]]] = field(default_factory=list)
    qc_plan: QU.QcPlan | None = None
    items_pool: list[dict[str, Any]] = field(
        default_factory=list
    )  # 목록으로 뺀 뒤 남은 문항(limit 전)
    # few-shot(eval.md §16) — fewshot_on = fewshot_k·shots 가 둘 다 있음(닫힌 책이면 아래 칸은 모두 비어 있음)
    fewshot_on: bool = False
    shots_dir: Path | None = None
    shots_m: dict[str, Any] = field(default_factory=dict)
    shots_items: list[dict[str, Any]] = field(default_factory=list)
    shots_tier: str | None = None
    fewshot: FS.Selection | None = None
    suite_ok: bool = (
        False  # 시험 묶음 경계 검사 통과(예시 고르기의 전제 — 엔진 같은 다른 실패에는 안 막힘)
    )
    shots_ok: bool = False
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
    # 생성 채점(eval.md §27.2 — scoring = generate_parse). 우도 채점이면 gen = False 이고 아래 칸은 비어 있음
    gen: bool = False
    gen_thinking: Any = None  # genscore.Thinking
    gen_template: str | None = None  # 체크포인트 토크나이저 파일의 채팅 틀 글
    gen_max_tokens: int = 0
    # 우도 채점의 채팅 틀 렌더 render-3(eval.md §29 ② — 등록부 선언 from_tokenizer 체크포인트의 main). 그 밖이면 None(render-1/2 그대로)
    chat: Any = None  # chatlik.ChatLik
    # 비병합 채점(eval.md §42 — model_base + adapter + adapter_check). 그때 model_role = "adapter" 이고 model_dir·model_m = 어댑터 산출
    # (토크나이저·틀·선언·config 를 읽는 자리), base_dir = 기반(가중치를 읽는 자리). 아니면 아래 칸은 비어 있음
    base_dir: Path | None = None
    base_m: dict[str, Any] = field(default_factory=dict)
    check_dir: Path | None = None
    check_m: dict[str, Any] = field(default_factory=dict)
    adapter_info: dict[str, Any] | None = None  # adapter.info + {scale, max_lora_rank}
    # 끝점 채점(eval.md §44 — engine = openai_http). 참이면 model_dir·model_m 은 비어 있고 servedflow 가 시작 전 검사·실행·종료 검사를 맡음
    served: bool = False

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))

    @property
    def model_ref(self) -> Any:
        assert self.params is not None
        if self.model_role == "adapter":
            return self.params.adapter
        return self.params.model if self.model_role == "model" else self.params.model_native

    @property
    def weights_root(self) -> Path | None:
        """가중치(model/*.safetensors)·크기(checkpoint.json params)를 읽는 산출 — 비병합이면 기반, 아니면 평가할 모델 그 자체."""
        return self.base_dir if self.model_role == "adapter" else self.model_dir


def params_for_identity(p: EvalParams) -> dict[str, Any]:
    d = p.model_dump(mode="json")
    for k in CACHE_IGNORE:
        d.pop(k, None)
    if (
        p.fewshot_k is None
    ):  # 닫힌 책 — 세 칸이 본문에 없음(기본값을 dump 에서 뺌): 이 판 전과 같은 바이트
        for k in FEWSHOT_KEYS:
            d.pop(k, None)
    else:  # condition 은 도구가 정함(§16.2)
        d["condition"] = "fewshot"
    for k in FORMS_ONLY_KEYS:  # forms·formcheck 전용 칸 — evaluate 정체성에 없음
        d.pop(k, None)
    for k in HELD_ONLY_KEYS:  # heldsuite 전용 칸 — evaluate 정체성에 없음
        d.pop(k, None)
    for (
        k
    ) in QC_ONLY_KEYS:  # qcsheet·qcapply 전용 칸(eval.md §24) — evaluate 정체성에 없음(바이트 불변)
        d.pop(k, None)
    for k in (
        VALIDITY_ONLY_KEYS
    ):  # validity 전용 칸(eval.md §27.3) — evaluate 정체성에 없음(바이트 불변)
        d.pop(k, None)
    for k in PROBE_ONLY_KEYS:  # probe 전용 칸(eval.md §30) — evaluate 정체성에 없음(바이트 불변)
        d.pop(k, None)
    for k in (
        TRAINBLOCK_ONLY_KEYS
    ):  # trainblock 전용 칸(eval.md §34) — evaluate 정체성에 없음(바이트 불변)
        d.pop(k, None)
    for k in (
        LEAKPRINT_ONLY_KEYS
    ):  # leakprint 전용 칸(eval.md §48) — evaluate 정체성에 없음(바이트 불변)
        d.pop(k, None)
    if (
        p.batch_invariant == "required"
    ):  # 기본 정책은 칸 자체가 없음(이 판 전과 같은 바이트 — eval.md §39)
        d.pop("batch_invariant", None)
    if p.thinking in (
        None,
        "off",
    ):  # 생각 끔(주 채점)은 칸 자체가 없음 — 우도 채점 본문은 이 판 전과 같은 바이트
        d.pop("thinking", None)
    if p.forms is None:  # 표지 입력이 없으면 칸 자체가 없음(바이트 불변 — eval.md §18.6)
        d.pop("forms", None)
    if p.qc is None:  # 제외 목록 입력이 없으면 칸 자체가 없음(바이트 불변 — eval.md §24.9.1)
        d.pop("qc", None)
    for k in ADAPTER_KEYS:  # 비병합 입력·배율이 없으면 칸 자체가 없음(바이트 불변 — eval.md §42.4 · adapter_scale null = 1.0)
        if d.get(k) is None:
            d.pop(k, None)
    # 엔진 문맥 상한·동시 처리 수를 주지 않으면 칸 자체가 없음(바이트 불변 — eval.md §46)
    for k in ENGINE_CTX_KEYS:
        if d.get(k) is None:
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
    assert p.suite is not None
    out = [{"role": "suite", "content_id": p.suite.content_id}]
    if p.adapter is not None:  # 비병합(eval.md §42.2) — 기반·어댑터(권리 실음)·점검(제어 — 권리 밖)
        assert p.model_base is not None and p.adapter_check is not None
        out += [
            {"role": "model_base", "content_id": p.model_base.content_id},
            {"role": "adapter", "content_id": p.adapter.content_id},
            {"role": "adapter_check", "content_id": p.adapter_check.content_id},
        ]
    elif (
        p.engine != "openai_http"
    ):  # 끝점 채점(eval.md §44.4)은 부모 모델 없음 — 부모 = suite(·forms·qc)
        m_role, ref = (
            ("model", p.model) if p.model is not None else ("model_native", p.model_native)
        )
        assert ref is not None and not isinstance(ref, dict)
        out.append({"role": m_role, "content_id": ref.content_id})
    if (
        p.fewshot_k is not None and p.shots is not None
    ):  # 예시 글이 prompt 에 들어가므로 권리가 내려감(carries)
        out.append({"role": "shots", "content_id": p.shots.content_id})
    if p.forms is not None:  # 표지는 글이 아니라 id → 꼴 표지라 권리가 내려가지 않음(carries 아님)
        out.append({"role": "forms", "content_id": p.forms.content_id})
    for r in p.qc or []:  # 제외 목록은 글이 없는 id 목록이라 권리가 내려가지 않음(carries 아님)
        out.append({"role": "qc", "content_id": r.content_id})
    return out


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


#: 평가할 모델의 세 꼴(eval.md §42.2 — inputs.one_model·inputs.adapter_pair 문구)
MODEL_FORMS = (
    "(가) model(checkpoint_hf) · (나) model_native(checkpoint_native — 병합본) · "
    "(다) model_base + adapter + adapter_check(비병합 — 배율 adapter_scale 은 선택)"
)
#: 가짜 엔진 시험의 vLLM 허용 랭크(엔진이 없어 읽을 수 없을 때만 — 실제 실행은 adapter.engine_ranks 가 엔진 소스에서 읽음)
FAKE_LORA_RANKS = (1, 8, 16, 32, 64, 128, 256, 320, 512)


def _adapter_precheck(plan: Plan, p: EvalParams) -> None:
    """비병합 채점(eval.md §42.2): adapter(lora_adapter) 경계(checks ∪ requires) · edges.adapter_base · edges.adapter_check_same · adapter.engine_fit.
    통과하면 plan.adapter_info = adapter.info + {scale, max_lora_rank}."""
    from . import adapter as AD  # noqa: PLC0415 — 비병합 갈래에서만
    from . import adapterflow as AF  # noqa: PLC0415
    from . import genflow  # noqa: PLC0415

    assert plan.model_dir is not None and plan.base_dir is not None and plan.check_dir is not None
    assert p.model_base is not None
    root = plan.model_dir
    try:
        probs = AD.files_problems(root)
        if not probs:
            probs += AD.meta_problems(root)
            probs += AD.consumer_problems(
                root, plan.base_dir, manifest_line=plan.model_m.get("tokenizer_line")
            )
    except (OSError, ValueError, KeyError, TypeError) as e:
        probs = [f"어댑터를 읽지 못함 — {type(e).__name__}: {e}"]
    if probs:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "adapter(lora_adapter) 경계 검사 실패: " + "; ".join(probs[:5]),
        )
        return
    cprobs = AF.check_doc_problems(plan.check_dir)
    if cprobs:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "adapter_check(adapter_check) 경계 검사 실패: " + "; ".join(cprobs[:5]),
        )
        return
    ep = AD.edge_problems(root, p.model_base.content_id, plan.base_dir)
    if ep:
        plan.fail(
            "edges.adapter_base",
            *AD.edge_failure(ep, scope="어댑터는 학습한 init 위에서만 채점합니다"),
        )
    info = AD.info(root / AD.ADAPTER_DIR)
    try:
        doc = _json(plan.check_dir / "adapter_check.json")
        arch = _json(plan.base_dir / "checkpoint.json").get("arch")
        model_type = _json(plan.base_dir / "model" / "config.json").get("model_type")
    except (OSError, ValueError, AttributeError) as e:
        plan.fail("edges.adapter_check_same", "input_invalid", f"점검·기반 파일을 읽지 못함 — {e}")
        return
    cs = AD.check_same_problems(
        doc,
        pins=genflow.lock_versions(),
        arch=arch,
        model_type=model_type,
        r=info["r"],
        targets=info["targets"],
    )
    if cs:
        plan.fail(
            "edges.adapter_check_same",
            "input_invalid",
            "; ".join(cs)
            + " — 같은 엔진 판 · 구조 · 랭크로 eval adaptercheck 를 돌려 승인한 점검을 줍니다",
        )
    rank = None
    if p.engine == "vllm":
        if knobs.fake_engine():
            ranks, src = list(FAKE_LORA_RANKS), "가짜 엔진"
        else:
            ranks, src = AD.engine_ranks()
        if ranks is None:
            plan.fail("adapter.engine_fit", "engine_missing", f"vLLM 허용 랭크를 읽지 못함 — {src}")
            return
        rank = AD.fit_rank(info["r"], ranks)
        if rank is None:
            plan.fail(
                "adapter.engine_fit",
                "input_invalid",
                f"어댑터 랭크 r = {info['r']} 가 엔진 허용 랭크({src}: {ranks}) 밖입니다",
            )
            return
    plan.adapter_info = {
        **info,
        "scale": 1.0 if p.adapter_scale is None else float(p.adapter_scale),
        "max_lora_rank": rank,
    }


def _fewshot_precheck(plan: Plan, p: EvalParams) -> None:
    """fewshot.pool_tier·pool_disjoint·pool_covers_tasks(eval.md §16.4) — 실패를 모두 모아 알리고, 통과하면 예시를 고름(`plan.fewshot`)."""
    if not plan.fewshot_on or plan.shots_dir is None or p.shots is None or p.fewshot_k is None:
        return
    try:
        plan.shots_tier = A.read_tier(plan.shots_dir)
        tier_read = True
    except A.AccessDenied:  # 경계 검사(access.tier_present)가 같은 사유를 이미 알림
        tier_read = False
    if tier_read and plan.shots_tier not in FEWSHOT_TIERS:
        why = "봉인 tier" if plan.shots_tier in A.SEALED else "tier 없음"
        plan.fail(
            "fewshot.pool_tier",
            "fewshot_pool_sealed",
            f"예시 묶음 `{plan.shots_m.get('name')}` 의 tier 가 {plan.shots_tier!r}({why}) — 예시로 받는 tier 는 {'·'.join(FEWSHOT_TIERS)} 뿐입니다(봉인 tier 의 문항은 예시로도 쓰지 않습니다)",
        )
    disjoint = True
    if p.shots.content_id == p.suite.content_id:
        disjoint = False
        plan.fail(
            "fewshot.pool_disjoint",
            "fewshot_overlap",
            "시험 묶음(suite)과 예시 묶음(shots)이 같은 산출물입니다 — 자기 자신과 겹칩니다",
        )
    elif plan.items_all and plan.shots_items:
        n_id, n_grp = FS.overlap_counts(plan.items_all, plan.shots_items)
        if n_id or n_grp:
            disjoint = False
            plan.fail(
                "fewshot.pool_disjoint",
                "fewshot_overlap",
                f"시험 묶음과 예시 묶음이 겹칩니다 — 문항 id {n_id}개·묶음(group_id) {n_grp}개(수만 알림)",
            )
    if not (plan.suite_ok and plan.shots_ok and disjoint and plan.items_all):
        return
    short = FS.shortfalls(
        plan.shots_items, plan.items_all, {it["task"] for it in plan.items_all}, p.fewshot_k
    )
    if short:
        plan.fail(
            "fewshot.pool_covers_tasks",
            "fewshot_pool_too_small",
            str(FS.PoolTooSmall(short, p.fewshot_k)),
        )
        return
    plan.fewshot = FS.select(
        plan.shots_items,
        plan.items_all,
        {it["task"] for it in plan.items},
        k=p.fewshot_k,
        seed=p.fewshot_seed,
        tier=plan.tier or "main",
        shots_content_id=p.shots.content_id,
    )


def _forms_precheck(plan: Plan, p: EvalParams) -> None:
    """forms 입력(선택 — eval.md §18.6): 경계 재검사(inputs.boundary_recheck)·forms.rule_known·forms.covers_suite. 입력이 없으면 아무 일 없음."""
    if p.forms is None or plan.forms_dir is None:
        return
    header, rows, probs = FF.forms_boundary(plan.forms_dir)
    if probs:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "forms(item_forms) 경계 검사 실패: " + "; ".join(probs[:5]),
        )
        return
    plan.forms_header = header
    rk = FF.rule_known_problems(header, FR.rules())
    if rk:
        plan.fail("forms.rule_known", "forms_rule_unknown", "; ".join(rk))
    plan.forms_by_id = {r["item_id"]: r for r in rows}
    if not plan.suite_ok:
        return  # 묶음을 못 읽었으면 덮는지는 알 수 없음(묶음 경계 실패가 이미 보고됨)
    srcs = {i["source"] for i in header["inputs"]}
    need = [it for it in plan.items if it["source"] in srcs]
    miss = [it["id"] for it in need if it["id"] not in plan.forms_by_id]
    other = [
        it["id"]
        for it in need
        if it["id"] in plan.forms_by_id and plan.forms_by_id[it["id"]]["source"] != it["source"]
    ]
    if miss or other:
        plan.fail(
            "forms.covers_suite",
            "forms_incomplete",
            f"표지 산출이 이 평가 묶음의 문항을 다 덮지 않습니다 — 표지 줄이 빠진 문항 {len(miss)}개(예: {miss[0] if miss else '-'})"
            f"·표지의 원천이 문항과 다른 문항 {len(other)}개(예: {other[0] if other else '-'})",
        )


def _qc_precheck(plan: Plan, p: EvalParams) -> None:
    """qc 입력(선택 — eval.md §24.9.1): 목록 경계 재검사·qc.policy_known·qc.related(·qc.scope_matches 는 measure 경보) → plan.items_pool.
    묶음을 못 읽었거나 목록을 못 읽었으면 적용하지 않음(실패가 이미 보고됨)."""
    lists: list[QU.QcList] = []
    for cid, d, _m in plan.qc_inputs:
        ql, probs = QU.load(cid, d)
        for item, msg in probs:
            plan.fail(item, "input_invalid", msg)
        if ql is not None:
            lists.append(ql)
    if len(lists) != len(plan.qc_inputs) or len(plan.qc_inputs) != len(p.qc or []):
        return
    if not plan.suite_ok:
        return
    qp = QU.plan(lists, plan.items_all)
    for item, msg in qp.problems:
        plan.fail(item, "input_invalid", msg)
    if qp.problems:
        return
    plan.qc_plan = qp
    plan.items_pool = [it for it in plan.items_all if it["id"] not in qp.drops]
    plan.notes.append(
        f"제외 목록 {len(lists)}개 — 뺀 문항 {qp.bundle['dropped']['excluded']}(제외)·{qp.bundle['dropped']['unchecked']}(확인 안 됨), 남은 문항 {len(plan.items_pool)}"
    )
    if qp.measure["alerts"]:
        plan.notes.append(
            f"경보 {qp.measure['alerts']} — 봉인 기출 목록이 묶음 문항을 다 덮지 못해 확인 안 된 문항을 뺐습니다(수는 measure eval.qc)"
        )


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
    missing = [k for k in ("suite", "position", "bootstrap_n") if getattr(p, k) is None]
    if missing:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"evaluate 에 필요한 칸이 없습니다 — {missing}(suite·position·bootstrap_n 은 evaluate 필수)",
        )
        return plan
    foreign = [k for k in FORMS_ONLY_KEYS if raw_params.get(k) is not None]
    if foreign:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"evaluate 에는 주지 않는 칸이 있습니다 — {foreign}(forms·formcheck 명령의 입력·설정입니다)",
        )
        return plan
    foreign = [k for k in HELD_ONLY_KEYS if raw_params.get(k) is not None]
    if foreign:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"evaluate 에는 주지 않는 칸이 있습니다 — {foreign}(heldsuite 명령의 입력·설정입니다)",
        )
        return plan
    foreign = [k for k in QC_ONLY_KEYS if raw_params.get(k) is not None]
    if foreign:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"evaluate 에는 주지 않는 칸이 있습니다 — {foreign}(qcsheet·qcapply 명령의 입력·설정입니다)",
        )
        return plan
    foreign = [k for k in VALIDITY_ONLY_KEYS if raw_params.get(k) is not None]
    if foreign:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"evaluate 에는 주지 않는 칸이 있습니다 — {foreign}(validity 명령의 입력·설정입니다)",
        )
        return plan
    foreign = [
        k
        for k in (*PROBE_ONLY_KEYS, *TRAINBLOCK_ONLY_KEYS, *LEAKPRINT_ONLY_KEYS)
        if raw_params.get(k) is not None
    ]
    if foreign:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"evaluate 에는 주지 않는 칸이 있습니다 — {foreign}(probe·trainblock·leakprint 명령의 입력입니다)",
        )
        return plan
    for k, allowed in IMPLEMENTED.items():
        v = getattr(p, k)
        bad = [x for x in (v if isinstance(v, list) else [v]) if x not in allowed]
        if bad:
            plan.fail(
                "params.implemented",
                "param_value_not_implemented",
                f"{k} = {bad} 는 이 판에서 구현되지 않았습니다(구현: {', '.join(allowed)})",
            )
    plan.gen = p.scoring == ["generate_parse"]
    if (
        p.engine == "openai_http"
    ):  # 끝점 채점(eval.md §44) — 체크포인트 입력 없음, 다른 엔진 경로는 아래 그대로
        from . import servedflow  # noqa: PLC0415

        servedflow.precheck(plan, p, raw_params, out, name)
        return plan
    if not plan.failures:
        from . import genflow  # noqa: PLC0415 — 생성 채점 갈래(우도 경로는 읽지 않음)

        genflow.params_findings(plan, p)
    # fewshot.params_consistent(eval.md §16.4) — 조건은 fewshot_k·shots 가 정함(condition 은 도구가 정함)
    k_on, shots_on = p.fewshot_k is not None, p.shots is not None
    if k_on != shots_on:
        have, miss = ("fewshot_k", "shots") if k_on else ("shots", "fewshot_k")
        plan.fail(
            "fewshot.params_consistent",
            "param_invalid",
            f"{have} 만 있고 {miss} 가 없습니다 — few-shot 은 둘 다 주고 닫힌 책은 둘 다 주지 않습니다",
        )
    elif not k_on and p.condition == "fewshot":
        plan.fail(
            "fewshot.params_consistent",
            "param_invalid",
            "condition = fewshot 인데 fewshot_k·shots 가 없습니다 — 조건은 두 칸이 정하므로 둘 다 줍니다",
        )
    if not k_on and raw_params.get("fewshot_seed") is not None:
        plan.fail(
            "fewshot.params_consistent",
            "param_invalid",
            "fewshot_seed 가 있는데 닫힌 책(fewshot_k·shots 없음)입니다 — 닫힌 책에는 시드를 주지 않습니다",
        )
    plan.fewshot_on = k_on and shots_on
    # inputs.adapter_pair · inputs.one_model (입력을 읽기 전에 — 어느 꼴을 읽을지 정함, eval.md §42.2)
    have_ad = [k for k in ADAPTER_ROLES if getattr(p, k) is not None]
    if have_ad and len(have_ad) != len(ADAPTER_ROLES):
        plan.fail(
            "inputs.adapter_pair",
            "param_invalid",
            f"비병합 채점은 model_base·adapter·adapter_check 셋을 함께 줍니다(받은 것 {have_ad}) — {MODEL_FORMS}",
        )
        return plan
    if p.adapter_scale is not None and not have_ad:
        plan.fail(
            "inputs.adapter_pair",
            "param_invalid",
            f"adapter_scale 은 비병합(model_base·adapter·adapter_check)에서만 줍니다 — {MODEL_FORMS}",
        )
        return plan
    n_forms = int(p.model is not None) + int(p.model_native is not None) + int(bool(have_ad))
    if n_forms != 1:
        plan.fail(
            "inputs.one_model",
            "input_invalid",
            f"평가할 모델은 세 꼴 가운데 정확히 하나만 줍니다(지금 {n_forms}꼴) — {MODEL_FORMS}",
        )
        return plan
    if have_ad:
        plan.model_role = "adapter"
    else:
        plan.model_role = "model" if p.model is not None else "model_native"
    root = input_root(out)
    is_sample = p.limit is not None
    try:
        plan.suite_dir, plan.suite_m = read_input(root, "suite", p.suite, ("eval_suite",))
        if plan.model_role == "adapter":
            plan.base_dir, plan.base_m = read_input(
                root, "model_base", p.model_base, ("checkpoint_hf", "checkpoint_native")
            )
            plan.model_dir, plan.model_m = read_input(root, "adapter", p.adapter, ("lora_adapter",))
            plan.check_dir, plan.check_m = read_input(
                root, "adapter_check", p.adapter_check, ("adapter_check",)
            )
        else:
            want = ("checkpoint_hf",) if plan.model_role == "model" else ("checkpoint_native",)
            plan.model_dir, plan.model_m = read_input(root, plan.model_role, plan.model_ref, want)
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return plan
    if plan.fewshot_on:
        assert p.shots is not None
        try:
            plan.shots_dir, plan.shots_m = read_input(root, "shots", p.shots, ("eval_suite",))
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
    if p.forms is not None:
        try:
            plan.forms_dir, plan.forms_m = read_input(root, "forms", p.forms, ("item_forms",))
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
    for r in p.qc or []:
        try:
            qd, qm = read_input(root, "qc", r, ("qc_exclusions",))
            plan.qc_inputs.append((r.content_id, qd, qm))
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
    roles = [
        ("suite", plan.suite_dir, plan.suite_m),
        (plan.model_role, plan.model_dir, plan.model_m),
    ]
    if plan.shots_dir is not None:
        roles.append(("shots", plan.shots_dir, plan.shots_m))
    if plan.forms_dir is not None:
        roles.append(("forms", plan.forms_dir, plan.forms_m))
    roles += [("qc", d, m) for _c, d, m in plan.qc_inputs]
    if plan.base_dir is not None and plan.check_dir is not None:
        roles += [
            ("model_base", plan.base_dir, plan.base_m),
            ("adapter_check", plan.check_dir, plan.check_m),
        ]
    for role, d, m in roles:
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
    plan.suite_ok = sp is not None and not sp
    if sp:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "suite(eval_suite) 경계 검사 실패: " + "; ".join(sp[:5]),
        )
    if plan.shots_dir is not None:
        try:
            plan.shots_items, shp = SC.boundary_problems(plan.shots_dir)
        except Fail as e:
            plan.fail(
                "inputs.boundary_recheck",
                e.error_type,
                f"shots(eval_suite) 경계 검사: {e.message}",
            )
            shp = None
        plan.shots_ok = shp is not None and not shp
        if shp:
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                "shots(eval_suite) 경계 검사 실패: " + "; ".join(shp[:5]),
            )
    wroot = plan.weights_root
    assert wroot is not None
    wrole = "model_base" if plan.model_role == "adapter" else plan.model_role
    cprobs = checkpoint_problems(
        wroot, manifest_line=(plan.base_m if plan.base_dir else plan.model_m).get("tokenizer_line")
    )
    eng = [c for c in cprobs if "엔진이 없어" in c]
    if eng and knobs.fake_engine():  # 가짜 엔진 시험: 가중치 이름·모양 대조(엔진 필요)만 건너뜀
        plan.notes.append("가짜 엔진 — 체크포인트 가중치 이름·모양 대조는 건너뜀(엔진 없음)")
        eng = []
        cprobs = [c for c in cprobs if "엔진이 없어" not in c]
    if eng:
        plan.fail("inputs.boundary_recheck", "engine_missing", f"{wrole} 경계 검사: {eng[0]}")
    other = [c for c in cprobs if c not in eng]
    if other:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            f"{wrole} 경계 검사 실패: " + "; ".join(other[:5]),
        )
    if plan.model_role == "adapter":  # 어댑터 경계 · 짝 대조 · 점검 대조 · 엔진 랭크(eval.md §42.2)
        _adapter_precheck(plan, p)
    try:
        if _json(wroot / "checkpoint.json").get("format") != "hf":
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                "체크포인트 checkpoint.json.format 이 hf 가 아님(판 1)",
            )
    except (OSError, ValueError):
        pass
    if (
        plan.fewshot_on
    ):  # few-shot 은 여러 턴(fs-2)이 예약된 채팅 틀과는 이 판에서 조합하지 않음(§16.3 7)
        try:
            decl = _json(plan.model_dir / "checkpoint.json").get("declaration") or {}
            chat = decl.get("chat_template")
        except (OSError, ValueError, AttributeError):
            chat = None
        if chat not in (None, "none"):
            plan.fail(
                "params.implemented",
                "param_value_not_implemented",
                f"shots = few-shot 은 채팅 틀이 없는 체크포인트(chat_template = none)에만 구현됐습니다(이 체크포인트: {chat}) — 채팅 틀 렌더와의 조합 fs-2 는 이 판 밖",
            )
    if plan.gen:  # 생성 채점 — 등록부 선언·채팅 틀·생각 끄기·답 꼴 지시(eval.md §27.2)
        from . import genflow  # noqa: PLC0415

        genflow.model_findings(plan, p)
    plan.items_pool = list(plan.items_all)
    if p.qc is not None:
        _qc_precheck(plan, p)
    plan.items = plan.items_pool[: p.limit] if p.limit is not None else list(plan.items_pool)
    # access.sealed_token
    try:
        plan.tier = A.read_tier(plan.suite_dir)
    except A.AccessDenied as e:
        plan.fail("access.sealed_token", "input_invalid", str(e))
    if plan.tier in A.SEALED:
        plan.notes.append(
            f"봉인 문항({plan.tier}) 확인은 실제 실행 때 합니다(시작 전 검사는 토큰을 쓰지 않음)"
        )
    if (
        not plan.gen and not plan.failures
    ):  # 우도 채점 — 채팅 틀 선언 체크포인트면 render-3(eval.md §29 ②), 아니면 그대로
        from . import genflow  # noqa: PLC0415

        genflow.lik_chat_findings(plan, p)
    _fewshot_precheck(plan, p)
    _forms_precheck(plan, p)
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
    rv = revoked_problems(
        root,
        [p.suite.content_id, plan.model_ref.content_id]
        + [r.content_id for r in (p.model_base, p.adapter_check) if r is not None]
        + ([p.shots.content_id] if plan.fewshot_on and p.shots is not None else [])
        + ([p.forms.content_id] if p.forms is not None else [])
        + [r.content_id for r in p.qc or []],
    )
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    # rights.evaluate_allowed
    if rights_of(plan.suite_m)["evaluate"] == "deny":
        plan.fail(
            "rights.evaluate_allowed",
            "rights_action_denied",
            f"평가 묶음 `{plan.suite_m.get('name')}` 의 rights.evaluate = deny",
        )
    if plan.shots_m and rights_of(plan.shots_m)["evaluate"] == "deny":
        plan.fail(
            "rights.evaluate_allowed",
            "rights_action_denied",
            f"예시 묶음 `{plan.shots_m.get('name')}` 의 rights.evaluate = deny",
        )
    if (
        plan.model_role == "adapter"
    ):  # 비병합 — 기반·어댑터의 평가 권리(eval.md §42.2 「권리 · 철회 · 봉인 항목은 세 입력 모두에」)
        for what, mm in (("기반", plan.base_m), ("어댑터", plan.model_m)):
            if rights_of(mm)["evaluate"] == "deny":
                plan.fail(
                    "rights.evaluate_allowed",
                    "rights_action_denied",
                    f"{what} `{mm.get('name')}` 의 rights.evaluate = deny",
                )
    # env.*
    if plan.gen:  # 생성 채점의 엔진·GPU·잠금 판·오프라인 검사(길이 초과 판정은 실행 때 — 채팅 틀 렌더가 엔진에 있음)
        from . import genflow  # noqa: PLC0415

        eprobs = genflow.env_findings(plan, p)
    elif knobs.fake_engine():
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
    if plan.gen:
        pass
    elif eprobs or knobs.fake_engine():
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
            meta = _json(wroot / "checkpoint.json")
            enc = hf.encoder(plan.model_dir / "tokenizer" / "tokenizer.json")
            t_est = time.monotonic()
            longest = max(
                (
                    (
                        len(
                            plan.chat.ids(
                                enc,
                                plan.chat.prompt(
                                    it["prompt"]["question"],
                                    [o["text"] for o in it["prompt"]["options"]],
                                ),
                            )
                        )
                        if plan.chat is not None
                        else len(
                            enc(
                                (plan.fewshot.prefixes[it["task"]] if plan.fewshot else "")
                                + (
                                    S.render_easy(it["prompt"]["question"])
                                    if plan.tier == "easy"
                                    else S.render(
                                        it["prompt"]["question"],
                                        [o["text"] for o in it["prompt"]["options"]],
                                    )
                                )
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
    if not eprobs and plan.model_dir is not None and not plan.gen:
        try:
            from .engines import hf  # noqa: PLC0415 — encoder 는 tokenizers 만 씀

            enc = hf.encoder(plan.model_dir / "tokenizer" / "tokenizer.json")
            max_len = int(
                _json(plan.model_dir / "model" / "config.json")["max_position_embeddings"]
            )
            t_long = time.monotonic()
            long_ids = S.too_long_ids(
                plan.items,
                plan.tier or "main",
                enc,
                max_len,
                hf.bos_prefix(plan.model_dir),
                plan.fewshot.prefixes if plan.fewshot else None,
                chat=plan.chat,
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
    if plan.qc_plan is not None:  # 목록으로 뺀 문항도 같은 칸(문항 id 순 — eval.md §24.9.1)
        plan.dropped = sorted(
            plan.dropped + [{"item_id": i, "reason": w} for i, w in plan.qc_plan.drops.items()],
            key=lambda x: x["item_id"],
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
    prefixes: dict[str, str] | None = None,
    chat: dict[str, Any] | None = None,
) -> list[str]:
    """eval.render_matches_tier(D2-0428 ②, eval.md §15) — 줄마다 prompt 가 문항 글에서 다시 렌더한 것과 같음.
    `chat`(chat_expect — 채팅 틀 선언 체크포인트의 main)이면 render-3 대조: bundle render 칸이 체크포인트 틀·생각 끄기·지시 글과 같고,
    줄마다 prompt 에 render-3 사용자 턴(순환 r 의 보기)이 들고 chat_line 이 같고 이어쓰기가 앞 공백 없는 보기 문자(틀 렌더 자체는 엔진 몫 —
    표준 postcheck 는 transformers 없이 돌아야 해서 사용자 턴 글·틀 sha·chat_line 으로 대조).
    few-shot 이면(`prefixes` = 다시 고른 과제별 예시 덩어리) 줄 = 예시 덩어리 + 시험 렌더(eval.md §16.4).

    easy = render-2(`질문: …\\n답:` — 보기 줄 없음), 그 밖(main·봉인 tier) = render-1(순환 r 로 돌린 보기 목록).
    bundle.json render.id 도 tier 의 렌더 이름과 같아야 함. 문항 글과 대조 — suite 를 못 읽었으면(suite_items None) 줄 대조는 건너뜀.
    """
    if chat is not None:
        return chat_render_problems(rows, bundle, suite_items, chat)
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
        lead = "" if prefixes is None else prefixes.get(it["task"], "")
        if easy:
            want = lead + S.render_easy(q)
        else:
            opts = [o["text"] for o in it["prompt"]["options"]]
            want = lead + S.render(q, S.rotate(opts, int(r["repeat"])))
        if r["prompt"] != want:
            probs.append(
                f"eval.render_matches_tier: {r['item_id']} 순환 {r['repeat']} 의 prompt 가 "
                + ("예시 덩어리 + " if prefixes is not None else "")
                + f"{want_id} 로 다시 렌더한 것과 다름"
                + (" (easy 는 보기 줄이 없어야 함)" if easy else "")
            )
            break
        if r["prompt_hash"] != hashlib.sha256(r["prompt"].encode("utf-8")).hexdigest():
            probs.append(
                f"eval.render_matches_tier: {r['item_id']} 의 prompt_hash 가 prompt 와 다름"
            )
            break
    return probs


def chat_expect(params: EvalParams, root: Path, tier: str | None) -> dict[str, Any] | None:
    """render-3 기대값 — 체크포인트 등록부 선언이 from_tokenizer 이고 tier 가 easy 가 아니면 {template_sha256, line, thinking, inst_sha256},
    아니면 None(render-1/2). 체크포인트를 출력 루트에서 못 찾으면 {error}."""
    from . import chatlik as CL  # noqa: PLC0415
    from . import genflow  # noqa: PLC0415
    from . import genscore as G  # noqa: PLC0415

    ref = params.model if params.model is not None else params.model_native
    if params.adapter is not None:  # 비병합 — 렌더 선언·틀은 어댑터 산출의 것(eval.md §42.2)
        ref = params.adapter
    if ref is None:
        return None
    d = _find_dir(root, ref.content_id)
    if d is None:
        return {"error": "체크포인트를 출력 루트에서 찾지 못해 렌더 선언을 대조하지 못함"}
    try:
        decl = _json(d / "checkpoint.json").get("declaration") or {}
    except (OSError, ValueError, AttributeError):
        decl = {}
    if (
        not isinstance(decl, dict)
        or decl.get("chat_template") != "from_tokenizer"
        or tier == "easy"
    ):
        return None
    template = genflow.chat_template_text(d / "tokenizer")
    th, _why = G.thinking_plan(decl, "off")
    if template is None or th is None:
        return {"error": "채팅 틀 선언 체크포인트의 틀 글·생각 끄기 선언을 읽지 못함"}
    return {
        "template_sha256": hashlib.sha256(template.encode("utf-8")).hexdigest(),
        "line": G.chat_line(template, th),
        "thinking": th.doc(),
        "inst_sha256": CL.inst_sha256(),
    }


def chat_render_problems(
    rows: list[dict[str, Any]],
    bundle: dict[str, Any],
    suite_items: list[dict[str, Any]] | None,
    chat: dict[str, Any],
) -> list[str]:
    """eval.render_matches_tier 의 render-3 몫(eval.md §29 ②)."""
    from . import chatlik as CL  # noqa: PLC0415

    tag = "eval.render_matches_tier"
    if "error" in chat:
        return [f"{tag}: {chat['error']}"]
    probs: list[str] = []
    want = {
        "id": CL.RENDER_CHAT,
        "chat_template_sha256": chat["template_sha256"],
        "thinking": chat["thinking"],
        "inst_sha256": chat["inst_sha256"],
    }
    if bundle.get("render") != want or bundle.get("harness_version") != CL.HARNESS_VERSION_CHAT:
        probs.append(
            f"{tag}: 채팅 틀 선언 체크포인트의 우도 묶음인데 bundle render·harness_version 이 render-3·{CL.HARNESS_VERSION_CHAT}·체크포인트 틀과 다름"
            f"(받음 render.id {(bundle.get('render') or {}).get('id')!r})"
        )
    by_id = {it["id"]: it for it in suite_items or []}
    for r in rows:
        if r.get("chat_line") != chat["line"]:
            probs.append(
                f"{tag}: {r['item_id']} 순환 {r['repeat']} 의 chat_line 이 체크포인트 틀·생각 끄기와 다름"
            )
            break
        k = len(r["model_output"])
        if [o["continuation"] for o in r["model_output"]] != CL.letters(k):
            probs.append(
                f"{tag}: {r['item_id']} 의 이어쓰기가 앞 공백 없는 보기 문자(render-3)가 아님"
            )
            break
        it = by_id.get(r["item_id"])
        if it is None:
            continue
        opts = [o["text"] for o in it["prompt"]["options"]]
        turn = CL.user_turn(it["prompt"]["question"], S.rotate(opts, int(r["repeat"])))
        if turn not in r["prompt"]:
            probs.append(
                f"{tag}: {r['item_id']} 순환 {r['repeat']} 의 prompt 에 render-3 사용자 턴(지시 + 질문 + 순환한 보기)이 없음"
            )
            break
        if r["prompt_hash"] != hashlib.sha256(r["prompt"].encode("utf-8")).hexdigest():
            probs.append(f"{tag}: {r['item_id']} 의 prompt_hash 가 prompt 와 다름")
            break
    return probs


def results_problems(
    art: Path,
    suite_items: list[dict[str, Any]] | None,
    *,
    tier: str | None,
    bootstrap_n: int,
    ci_seed: int,
    fewshot: FS.Selection | None = None,
    chat: dict[str, Any] | None = None,
) -> list[str]:
    """`fewshot` = 다시 고른 예시(few-shot 실행) — 없으면 닫힌 책(bundle 에 condition 칸이 없고 줄 condition = closed)."""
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
    # eval.rotations_complete
    easy = tier == "easy"
    probs += bundle_rows_problems(rows, bundle, suite_items, dropped, easy=easy)
    by_item: dict[int, list[int]] = {}
    for r in rows:
        by_item.setdefault(r["problem_idx"], []).append(r["repeat"])
    for idx, rr in by_item.items():
        k = len(next(r for r in rows if r["problem_idx"] == idx)["model_output"])
        want = [0] if easy else list(range(k))
        if sorted(rr) != want:
            probs.append(f"eval.rotations_complete: 문항 {idx} 의 순환 {sorted(rr)} ≠ {want}")
            break
    probs += render_problems(
        rows, bundle, suite_items, tier, None if fewshot is None else fewshot.prefixes, chat
    )
    probs += fewshot_problems(rows, bundle, fewshot)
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


def bundle_rows_problems(
    rows: list[dict[str, Any]],
    bundle: dict[str, Any],
    suite_items: list[dict[str, Any]] | None,
    dropped: set[Any],
    *,
    easy: bool,
) -> list[str]:
    """results.bundle 의 줄 수 수지(D2-0831) — 기대 줄 수 = 문항마다 기대 순환 수의 합(main = 그 문항의 보기 수 k, easy = 1).

    보기 수는 문항마다 다를 수 있다(eval.md §3 ③ — kmmlu_pro 4·5지, mmlu_pro 3~10지). 옛 식 「Σ scores.n × 과제에서 관측된
    순환 번호 수」는 한 과제 안에서 보기 수가 섞이면 과대계상했다(감시 기준점 두 run 이 38·929줄 차이로 실패).
    입력(평가 묶음)이 있으면 묶음 − dropped_items 의 문항마다 입력 보기 수로 센다. 없으면 결과 줄에서 문항마다 보기 수
    (model_output 길이)를 읽고, 과제마다 결과에 나온 문항 수가 bundle scores.n 과 같은지 본다.
    문항 집합(results.items_match_suite)·문항마다 순환 번호(eval.rotations_complete)는 따로 본다 — 여기는 과제별 줄 수만.
    """
    got: dict[str, int] = {}
    for r in rows:
        got[r["task"]] = got.get(r["task"], 0) + 1
    want: dict[str, int] = {}
    probs: list[str] = []
    if suite_items is not None:
        for it in suite_items:
            if it["id"] in dropped:
                continue
            t = it["task"]
            want[t] = want.get(t, 0) + (1 if easy else len(it["prompt"]["options"]))
        basis = "평가 묶음 − dropped_items 의 문항마다 순환 수(main 보기 수·easy 1) 합"
    else:
        seen: dict[int, tuple[str, int]] = {}
        for r in rows:
            seen.setdefault(r["problem_idx"], (r["task"], 1 if easy else len(r["model_output"])))
        n_seen: dict[str, int] = {}
        for t, k in seen.values():
            want[t] = want.get(t, 0) + k
            n_seen[t] = n_seen.get(t, 0) + 1
        basis = "결과 문항마다 순환 수(main 보기 수·easy 1) 합"
        n_bundle = {t: int(v["n"]) for t, v in bundle["scores"].items()}
        bad_n = sorted(t for t in set(n_bundle) | set(n_seen) if n_bundle.get(t) != n_seen.get(t))
        if bad_n:
            t = bad_n[0]
            probs.append(
                f"results.bundle: 과제 {t} 의 scores.n {n_bundle.get(t)} ≠ 결과에 나온 문항 수 {n_seen.get(t)}"
                f"(어긋난 과제 {len(bad_n)}개)"
            )
    expect, total = sum(want.values()), len(rows)
    bad = sorted(t for t in set(want) | set(got) if want.get(t, 0) != got.get(t, 0))
    if expect != total or bad:
        detail = ", ".join(f"{t} 기대 {want.get(t, 0)}·실제 {got.get(t, 0)}" for t in bad[:3])
        more = f" 외 {len(bad) - 3}개 과제" if len(bad) > 3 else ""
        probs.append(
            f"results.bundle: 기대 줄 수 {expect}({basis}) ≠ results 줄 수 {total} — 과제별 {detail}{more}"
        )
    return probs


def fewshot_problems(
    rows: list[dict[str, Any]], bundle: dict[str, Any], sel: FS.Selection | None
) -> list[str]:
    """eval.fewshot_recompute 의 results·bundle 몫(eval.md §16.4) — `sel` = 입력에서 처음부터 다시 고른 예시.

    닫힌 책(`sel` 없음)은 새 칸이 없어야 함. few-shot 은 bundle.condition 이 다시 고른 것과 같고, 줄 condition 이 같고,
    예시 문항 id 가 시험으로 채점된 줄에 없음(프롬프트 = 예시 덩어리 + 시험 렌더 대조는 render_matches_tier 가 같은 prefix 로 함).
    """
    tag = "eval.fewshot_recompute"
    if sel is None:
        probs = []
        if "condition" in bundle:
            probs.append(f"{tag}: 닫힌 책인데 bundle.json 에 condition 칸이 있음")
        if any(r.get("condition") != {"mode": "closed"} for r in rows):
            probs.append(f"{tag}: 닫힌 책인데 results 줄의 condition 이 {{mode: closed}} 가 아님")
        return probs
    probs = []
    want, got = FS.condition_doc(sel), bundle.get("condition")
    if got != want:
        if not isinstance(got, dict):
            probs.append(f"{tag}: bundle.json 에 condition 칸이 없음(few-shot 실행)")
        else:
            diff = sorted(k for k in set(want) | set(got) if want.get(k) != got.get(k))
            probs.append(
                f"{tag}: bundle.condition 이 입력에서 다시 고른 것과 다름 — 다른 칸 {diff}"
                + (
                    " (예시 문항·순서·보기 자리가 다시 고른 것과 다름)"
                    if "examples" in diff
                    else ""
                )
            )
    row_cond = FS.row_condition(sel.k, sel.seed)
    if any(r.get("condition") != row_cond for r in rows):
        probs.append(f"{tag}: results 줄의 condition 이 {row_cond} 와 다름")
    clash = sorted(sel.example_ids() & {r["item_id"] for r in rows})
    if clash:
        probs.append(f"{tag}: 예시 문항 {len(clash)}개가 시험으로 채점됨(예: {clash[0]})")
    return probs


def fewshot_measure_problems(art: Path, sel: FS.Selection | None) -> list[str]:
    """eval.fewshot_recompute 의 measure 몫 — 닫힌 책은 eval.fewshot = null, few-shot 은 k·시드·꼴·묶음·과제·겹침 수가 다시 고른 것과 같음."""
    tag = "eval.fewshot_recompute"
    try:
        m = _json(art / M.MEASURES_NAME).get("eval.fewshot", "(없음)")
    except (OSError, ValueError):
        return []  # artifact.measures_present 가 알림
    if m == "(없음)":
        return []  # artifact.measures_present 가 알림
    if sel is None:
        return [] if m is None else [f"{tag}: 닫힌 책인데 measure eval.fewshot 이 null 이 아님"]
    if not isinstance(m, dict):
        return [f"{tag}: measure eval.fewshot 이 few-shot 실행인데 null"]
    probs = []
    for k, v in (
        ("k", sel.k),
        ("seed", sel.seed),
        ("form", FS.FORM),
        ("shots_content_id", sel.shots_content_id),
    ):
        if m.get(k) != v:
            probs.append(f"{tag}: eval.fewshot.{k} {m.get(k)!r} ≠ 다시 고른 {v!r}")
    tasks = m.get("tasks")
    if not isinstance(tasks, dict) or set(tasks) != set(sel.examples):
        probs.append(f"{tag}: eval.fewshot.tasks 의 과제가 다시 고른 예시의 과제와 다름")
    else:
        for t, d in tasks.items():
            tok = d.get("example_tokens") if isinstance(d, dict) else None
            if (
                not isinstance(d, dict)
                or d.get("examples") != sel.k
                or not isinstance(tok, int)
                or tok < 1
            ):
                probs.append(f"{tag}: eval.fewshot.tasks[{t}] 의 examples·example_tokens 꼴이 틀림")
                break
    ov = {"items": 0, "groups": 0, "questions_excluded": sel.excluded}
    if m.get("overlap") != ov:
        probs.append(f"{tag}: eval.fewshot.overlap {m.get('overlap')!r} ≠ 다시 센 {ov!r}")
    return probs


def fewshot_expect(
    params: EvalParams,
    root: Path,
    tier: str | None,
    suite_items: list[dict[str, Any]],
) -> tuple[FS.Selection | None, list[str]]:
    """예시를 입력 산출물에서 **처음부터 다시 읽어** 다시 고름(독립 재계산) → (선택, 문제). 시험 묶음 전체로 질문 일치를 거름."""
    tag = "eval.fewshot_recompute"
    assert params.shots is not None and params.fewshot_k is not None
    sd = _find_dir(root, params.suite.content_id)
    pd = _find_dir(root, params.shots.content_id)
    if sd is None or pd is None:
        return None, [
            f"{tag}: 시험 묶음·예시 묶음 산출물을 출력 루트에서 찾지 못해 다시 고르지 못함"
        ]
    try:
        sel = FS.select(
            SC.load_items(pd),
            SC.load_items(sd),
            {it["task"] for it in suite_items},
            k=params.fewshot_k,
            seed=params.fewshot_seed,
            tier=tier or "main",
            shots_content_id=params.shots.content_id,
        )
    except FS.PoolTooSmall as e:
        return None, [f"{tag}: 다시 고르지 못함 — {e}"]
    return sel, []


LEDGER_REASONS = (
    "beyond_limit",
    "prompt_too_long",
    *QU.REASONS,
)  # qc 두 사유는 qc 입력이 있을 때만 칸이 생김


def forms_problems(
    art: Path,
    params: EvalParams,
    suite_items: list[dict[str, Any]] | None,
    tier: str | None,
    root: Path,
) -> list[str]:
    """eval.subscores_recompute(eval.md §18.6) — 표지 입력이 없으면 새 칸이 하나도 없음, 있으면 입력 표지에서 처음부터 다시 읽어
    결과 줄의 metadata.item_form·bundle.forms·bundle.subscores·measure 둘이 다시 센 것과 같음."""
    tag = "eval.subscores_recompute"
    try:
        rows = [
            json.loads(x)
            for x in (art / "results.jsonl").read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
        bundle = _json(art / "bundle.json")
        meas = _json(art / M.MEASURES_NAME)
    except (OSError, ValueError) as e:
        return [f"{tag}: results·bundle·measures 를 읽지 못함 — {e}"]
    if params.forms is None:
        probs = []
        if "forms" in bundle or "subscores" in bundle:
            probs.append(f"{tag}: 표지 입력이 없는데 bundle.json 에 forms·subscores 칸이 있음")
        if any("item_form" in r["metadata"] for r in rows):
            probs.append(f"{tag}: 표지 입력이 없는데 결과 줄 metadata 에 item_form 이 있음")
        if any(k in meas for k in FORMS_MEASURES):
            probs.append(f"{tag}: 표지 입력이 없는데 measures 에 {list(FORMS_MEASURES)} 가 있음")
        return probs
    fd = _find_dir(root, params.forms.content_id)
    if fd is None:
        return [f"{tag}: 표지 산출물을 출력 루트에서 찾지 못해 다시 셈하지 못함"]
    header, frows, fprobs = FF.forms_boundary(fd)
    if fprobs:
        return [f"{tag}: 표지 산출 경계 검사 실패 — " + "; ".join(fprobs[:3])]
    by_id = {r["item_id"]: r for r in frows}
    probs = []
    if bundle.get("forms") != {
        "content_id": params.forms.content_id,
        "rule": header["rule"],
        "task_map": header["task_map"],
    }:
        probs.append(f"{tag}: bundle.forms 가 입력 표지의 content_id·규칙 판과 다름")
    for r in rows:
        want = by_id.get(r["item_id"])
        got = r["metadata"].get("item_form")
        if (want is None) != (got is None) or (
            want is not None and got != SUB.item_form_meta(want)
        ):
            probs.append(f"{tag}: 결과 줄 {r['item_id']} 의 metadata.item_form 이 입력 표지와 다름")
            break
    src = {it["id"]: it["source"] for it in (suite_items or [])}
    doc, _marked, unmarked = SUB.compute(rows, src, by_id, FR.rules(), tier)
    if bundle.get("subscores") != doc:
        probs.append(f"{tag}: bundle.subscores 가 결과 줄·입력 표지에서 다시 센 것과 다름")
    if meas.get("eval.subscores") != doc:
        probs.append(f"{tag}: measure eval.subscores 가 다시 센 것과 다름")
    if meas.get("eval.forms.unmarked_items") != unmarked:
        probs.append(f"{tag}: measure eval.forms.unmarked_items 가 다시 센 {unmarked} 와 다름")
    return probs


def ledger_closure_problems(art: Path) -> list[str]:
    """eval.ledger_closure — 문항 장부 in = out + Σ dropped(사유 닫힌 목록), 사유마다 dropped 수 = bundle.dropped_items 의 그 사유 수
    (prompt_too_long · qc 입력이 있으면 qc_excluded·qc_unchecked)."""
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
    got: dict[str, int] = {}
    for d in bundle.get("dropped_items") or []:
        got[str(d.get("reason"))] = got.get(str(d.get("reason")), 0) + 1
    if set(got) - {"prompt_too_long", *QU.REASONS}:
        probs.append(
            f"eval.ledger_closure: bundle.dropped_items 에 닫힌 목록 밖 사유 {sorted(set(got) - {'prompt_too_long', *QU.REASONS})}"
        )
    for why in ("prompt_too_long", *QU.REASONS):
        if led["dropped"].get(why, 0) != got.get(why, 0):
            probs.append(f"eval.ledger_closure: dropped.{why} ≠ bundle.dropped_items 의 {why} 수")
    return probs


def qc_expect(
    params: EvalParams, root: Path, items_all: list[dict[str, Any]]
) -> tuple[QU.QcPlan | None, list[str]]:
    """제외 목록을 출력 루트에서 **처음부터 다시 읽어** 다시 적용(eval.qc_recompute 재료) → (계획, 문제)."""
    tag = "eval.qc_recompute"
    lists: list[QU.QcList] = []
    for r in params.qc or []:
        d = _find_dir(root, r.content_id)
        if d is None:
            return None, [
                f"{tag}: 제외 목록 {r.content_id} 를 출력 루트에서 찾지 못해 다시 셈하지 못함"
            ]
        ql, probs = QU.load(r.content_id, d)
        if probs:
            return None, [f"{tag}: {m}" for _i, m in probs]
        assert ql is not None
        lists.append(ql)
    qp = QU.plan(lists, items_all)
    if qp.problems:
        return None, [f"{tag}: {m}" for _i, m in qp.problems]
    return qp, []


def qc_problems(art: Path, params: EvalParams, qp: QU.QcPlan | None) -> list[str]:
    """eval.qc_recompute(eval.md §24.9.1) — 목록 입력이 없으면 새 칸·사유가 하나도 없음, 있으면 bundle.qc·dropped_items 의 qc 사유·measure eval.qc·
    장부 두 칸이 목록에서 다시 적용한 것과 같음."""
    tag = "eval.qc_recompute"
    try:
        bundle = _json(art / "bundle.json")
        meas = _json(art / M.MEASURES_NAME)
    except (OSError, ValueError) as e:
        return [f"{tag}: bundle·measures 를 읽지 못함 — {e}"]
    led = (meas.get("eval.ledger") or {}).get("dropped") or {}
    got = {
        str(d.get("item_id")): str(d.get("reason"))
        for d in bundle.get("dropped_items") or []
        if d.get("reason") in QU.REASONS
    }
    if params.qc is None:
        probs = []
        if "qc" in bundle or got:
            probs.append(f"{tag}: 제외 목록 입력이 없는데 bundle.json 에 qc 칸·qc 사유가 있음")
        if any(k in meas for k in QC_MEASURES) or any(k in led for k in QU.REASONS):
            probs.append(f"{tag}: 제외 목록 입력이 없는데 measures 에 eval.qc·장부 qc 칸이 있음")
        return probs
    if qp is None:
        return []  # 다시 셈 실패는 qc_expect 가 알림
    probs = []
    if bundle.get("qc") != qp.bundle:
        probs.append(f"{tag}: bundle.qc 가 목록에서 다시 적용한 것과 다름")
    if got != qp.drops:
        n = len(set(got.items()) ^ set(qp.drops.items()))
        probs.append(f"{tag}: bundle.dropped_items 의 qc 사유 문항이 다시 적용한 것과 {n}건 다름")
    if meas.get(QU.MEASURE) != qp.measure:
        probs.append(f"{tag}: measure {QU.MEASURE} 가 다시 적용한 것과 다름")
    for why in QU.REASONS:
        if led.get(why) != sum(1 for v in qp.drops.values() if v == why):
            probs.append(f"{tag}: 장부 dropped.{why} 가 다시 적용한 수와 다름")
    return probs


def postcheck(
    art: Path,
    *,
    params: EvalParams | None = None,
    suite_items: list[dict[str, Any]] | None = None,
    tier: str | None = None,
    root: Path | None = None,
) -> list[str]:
    art = Path(art)
    if params is None:
        m = M.read_manifest(art)
        if m is None:
            return ["artifact.files_listed: manifest 가 없음(완성되지 않은 디렉터리)"]
        body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]
        if body.get("role") in (
            "qc_sheet",
            "qc_exclusions",
        ):  # qcsheet·qcapply 명령의 산출(eval.md §24)
            from . import qcflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

            return qcflow.postcheck(art, body["role"], body["params"], root)
        if body.get("role") == "validity":  # validity 명령의 산출(eval.md §27.3)
            from . import validflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

            return validflow.postcheck(art, body["params"], root)
        if body.get("role") == "watch_suite":  # watchsuite 명령의 산출(eval.md §31)
            from . import watchflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

            return watchflow.postcheck(art, body["params"], root)
        if body.get("role") == "probe":  # probe 명령의 산출(eval.md §30)
            from . import probeflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

            return probeflow.postcheck(art, body["params"], root)
        if body.get("role") == "held_suite":  # heldsuite 명령의 산출(eval.md §21.3)
            from . import heldflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

            return heldflow.postcheck(art, body["params"], root)
        if body.get("role") == "adapter_eq":  # adaptercheck 명령의 산출(eval.md §42.5)
            from . import adapterflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

            return adapterflow.postcheck(art, body["params"], root)
        if body.get("role") == "leak_list":  # leakprint 명령의 산출(eval.md §48)
            from . import leakflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

            return leakflow.postcheck(art, body["params"], root)
        if body.get("role") == "blocklist":  # trainblock 명령의 산출(eval.md §34)
            from . import tbflow  # noqa: PLC0415 — evaluate 경로는 이 모듈을 읽지 않음

            return tbflow.postcheck(art, body["params"], root)
        if (
            body.get("role") != ROLE
        ):  # forms·formcheck 명령의 산출(item_forms·form_sheet·form_check)
            return FF.postcheck(art, body["role"], body["params"], root)
        params = EvalParams.model_validate(body["params"])
    qp: QU.QcPlan | None = None
    qprobs: list[str] = []
    if suite_items is None or tier is None or params.qc is not None:
        rt = root if root is not None else input_root(art.parents[2])
        sd = _find_dir(rt, params.suite.content_id)
        if sd is None:
            return ["results.items_match_suite: parent 평가 묶음을 출력 루트에서 찾지 못함"]
        allx = SC.load_items(sd)
        if params.qc is not None:  # 목록을 다시 적용한 남은 문항이 채점 대상(eval.qc_recompute)
            qp, qprobs = qc_expect(params, rt, allx)
            if qp is not None:
                allx = [it for it in allx if it["id"] not in qp.drops]
        if suite_items is None or tier is None:
            suite_items = allx[: params.limit] if params.limit is not None else allx
            tier = A.read_tier(sd)
    sel = None
    if params.fewshot_k is not None and params.shots is not None:  # eval.fewshot_recompute
        sel, fprobs = fewshot_expect(
            params, root if root is not None else input_root(art.parents[2]), tier, suite_items
        )
        if fprobs:
            return fprobs
    gen = params.scoring == ["generate_parse"]
    served = params.engine == "openai_http"
    if served:  # 끝점 채점 묶음(eval.md §44.4) — render-7c · model_content_id null · served 칸
        from . import servedflow  # noqa: PLC0415

        probs = servedflow.results_problems(
            art, suite_items, tier=tier, bootstrap_n=params.bootstrap_n, ci_seed=params.ci_seed
        )
    elif gen:  # 생성 채점 묶음(eval.md §27.2) — 문항당 한 줄·render-7·extract-2·분모 전체
        from . import genflow  # noqa: PLC0415

        probs = genflow.results_problems(
            art,
            suite_items,
            tier=tier,
            bootstrap_n=params.bootstrap_n,
            ci_seed=params.ci_seed,
            bi_policy=params.batch_invariant,
        )
    else:
        probs = results_problems(
            art,
            suite_items,
            tier=tier,
            bootstrap_n=params.bootstrap_n,
            ci_seed=params.ci_seed,
            fewshot=sel,
            chat=chat_expect(
                params, root if root is not None else input_root(art.parents[2]), tier
            ),
        )
    probs += fewshot_measure_problems(art, sel)
    probs += ledger_closure_problems(art)
    probs += forms_problems(
        art, params, suite_items, tier, root if root is not None else input_root(art.parents[2])
    )
    probs += qprobs + qc_problems(art, params, qp)
    probs += adapter_record_problems(
        art, params, root if root is not None else input_root(art.parents[2])
    )
    probs += absolute_path_problems(art, machine_roots(), check="eval.no_absolute_paths")
    probs += common_artifact_problems(
        art,
        MEASURES
        + (("eval.generation",) if gen else ())
        + (("eval.served",) if served else ())
        + (FORMS_MEASURES if params.forms is not None else ())
        + (QC_MEASURES if params.qc is not None else ())
        + (ADAPTER_MEASURES if params.adapter is not None else ()),
    )
    return probs


ADAPTER_RECORD_KEYS = (
    "content_id",
    "base_content_id",
    "scale",
    "alpha",
    "r",
    "effective_scale",
    "merged",
    "check_content_id",
    "engine",
)
ADAPTER_ENGINE_KEYS = (
    "name",
    "max_lora_rank",
    "lora_dtype",
    "modules_loaded",
    "lora_batch_invariant",
)


def adapter_record_problems(art: Path, params: EvalParams, root: Path) -> list[str]:
    """results.bundle 의 비병합 칸(eval.md §42.4) — 어댑터 입력이 없으면 bundle·measures 에 칸이 없어야 하고, 있으면
    bundle adapter = measure eval.adapter = 입력에서 다시 셈(배율·alpha·r·유효 배율·content_id 셋·merged false) · model_content_id = 어댑터 id."""
    try:
        bundle = _json(art / "bundle.json")
        meas = _json(art / M.MEASURES_NAME)
    except (OSError, ValueError) as e:
        return [f"results.bundle: bundle.json·measures.json 을 읽지 못함 — {e}"]
    if params.adapter is None:
        bad = ["bundle.adapter"] if "adapter" in bundle else []
        bad += [k for k in ADAPTER_MEASURES if k in meas]
        det = meas.get("eval.determinism")
        if isinstance(det, dict) and "adapter" in det:
            bad.append("eval.determinism.adapter")
        return [f"results.bundle: 어댑터 입력이 없는데 비병합 칸이 있음 {bad}"] if bad else []
    assert params.model_base is not None and params.adapter_check is not None
    ad = bundle.get("adapter")
    if not isinstance(ad, dict) or set(ad) != set(ADAPTER_RECORD_KEYS):
        return [
            f"results.bundle: adapter 칸이 없거나 키가 다름 — {sorted(ad) if isinstance(ad, dict) else ad!r}"
        ]
    probs = []
    eng = ad.get("engine")
    if not isinstance(eng, dict) or set(eng) - {"modules_loaded_note"} != set(ADAPTER_ENGINE_KEYS):
        probs.append(f"results.bundle: adapter.engine 키가 {list(ADAPTER_ENGINE_KEYS)} 가 아님")
    want_ids = {
        "content_id": params.adapter.content_id,
        "base_content_id": params.model_base.content_id,
        "check_content_id": params.adapter_check.content_id,
    }
    for k, v in want_ids.items():
        if ad.get(k) != v:
            probs.append(f"results.bundle: adapter.{k} ≠ 입력 {k}")
    if bundle.get("model_content_id") != params.adapter.content_id:
        probs.append("results.bundle: model_content_id ≠ 어댑터 산출 content_id(eval.md §42.4)")
    if ad.get("merged") is not False:
        probs.append("results.bundle: adapter.merged 가 false 가 아님")
    scale = 1.0 if params.adapter_scale is None else float(params.adapter_scale)
    d = _find_dir(root, params.adapter.content_id)
    try:
        if d is None:
            raise OSError("어댑터 산출을 출력 루트에서 찾지 못함")
        cfg = _json(d / "adapter" / "adapter_config.json")
        alpha, r = float(cfg["lora_alpha"]), int(cfg["r"])
        want = {"scale": scale, "alpha": alpha, "r": r, "effective_scale": scale * alpha / r}
        for k, v in want.items():
            if ad.get(k) != v:
                probs.append(f"results.bundle: adapter.{k} = {ad.get(k)!r} ≠ 다시 셈 {v!r}")
    except (OSError, ValueError, KeyError, TypeError) as e:
        probs.append(f"results.bundle: 어댑터 배율을 다시 세지 못함 — {e}")
    if meas.get("eval.adapter") != ad:
        probs.append("results.bundle: measure eval.adapter ≠ bundle.json adapter")
    det = meas.get("eval.determinism")
    if not (isinstance(det, dict) and isinstance(det.get("adapter"), dict)):
        probs.append("results.bundle: measure eval.determinism 에 adapter 칸이 없음")
    return probs
