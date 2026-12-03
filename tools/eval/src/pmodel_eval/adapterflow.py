# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(AD·FF·G·M·S·SC); 명령 줄 출력
"""명령 `adaptercheck` — 비병합 채점(기반 + LoRA 어댑터) = 병합본 채점 동일성 점검(docs/tools/eval.md §42.5 · 장부 D2-0923).

    python -m pmodel_eval adaptercheck --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]

입력: model_native(LoRA 병합 산출 — adapter/ 를 함께 실음) · model_base(그 init) · suite(열린 평가 묶음 하나 — 보기 문항).
산출: adapter_check(adapter_check.json · logs/rows.jsonl — 문항 글 없음, 규칙 adapter-eq-1 = rules/adapter_eq_v1.json).
판정(모두 통과 = pass): (가) 우도 — 병합본 ⓜ 대 기반 + 어댑터 ⓤ(α = 1) 의 넓은 문항 고른 보기 일치 · (가-음) ⓤ½(α = 0.5)가 (가)에 걸림 ·
(나) 생성 — vLLM 병합본 ⓜ′ 대 vLLM LoRA ⓤ′ 첫 토큰 일치·턴 끝·빈 출력·길이 상한 · (다) ⓤ′ 엔진 다시 띄워 생성 id 완전 같음 ·
(라) 적재 모듈 수 = 어댑터 파일 모듈 수(vLLM 에서 셀 길이가 없으면 null — 판정은 (가)(가-음)(나)가 대신).
pass = false 여도 산출을 남긴다(사유 기록 — evaluate 는 pass 인 점검만 받음) — 그때 명령은 adapter_check_failed 로 끝난다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import traceback
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, knobs
from . import adapter as AD
from . import formsflow as FF
from . import genscore as G
from . import scoring as S
from . import suitecheck as SC
from ._vendor import access as A
from ._vendor import keyindex
from ._vendor import manifest as M
from .ckcheck import checkpoint_problems
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import EvalParams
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
    rights_of,
    run_context_paths,
    sample_problem,
    write_json,
    write_json_atomic,
)

COMMAND = "adaptercheck"
#: 산출 역할 — evaluate 의 입력 역할 adapter_check 와 이름이 겹치면 spine 이 산출 쪽을 먼저 읽어 거부(pdf2md md_in 선례)라 따로 둠
ROLE = "adapter_eq"
TYPE = "adapter_check"
DEFAULT_NAME = "adapter-check"
MEASURE = "eval.adapter_check"
MEASURES = (MEASURE, "eval.test_knobs", "eval.wall_seconds", "eval.peak_rss_mb")
#: 이 명령이 받는 칸(그 밖 칸이 기본값이 아니면 param_invalid)
KEYS = ("suite", "model_native", "model_base", "engine", "ci_seed", "log_level")
#: 선택 칸(EV-ctx — eval.md §46): 지역 vLLM 엔진의 문맥 상한·동시 처리 수. null 이면 본문에서 빠짐(기존 점검 산출의 열쇠·바이트 불변)
OPT_KEYS = checks.ENGINE_CTX_KEYS
#: adaptercheck 의 engine 은 이 값만 — spine 이 파라미터 engine 으로 실행 이미지를 고르므로(spec.image_for → [engines.vllm].image
#: = infer-vllm) 빠지면 기본 hf 의 train-hf 로 떠 vLLM 이 없어 env.engine_present 에서 멈춘다(감사 D2-0930 TA1). 우도(hf)는 같은
#: 이미지 안의 transformers 로 셈
ENGINE = "vllm"
RULE_FILE = Path(__file__).resolve().parent / "rules" / "adapter_eq_v1.json"
RULES_KNOWN = ("adapter-eq-1", "adapter-eq-2")  # 〔2026-12-03 D2-0935〕 eq-2 = 생성 여유 3(n 의 5%)
CHECK_FILE = "adapter_check.json"
ROWS_FILE = "logs/rows.jsonl"
DOC_KEYS = (
    "rule",
    "model_native",
    "model_base",
    "adapter_sha256",
    "arch",
    "model_type",
    "r",
    "alpha",
    "targets",
    "engine_versions",
    "max_lora_rank",
    "modules",
    "likelihood",
    "generation",
    "pass",
    "reasons",
)
LIK_KEYS = ("n", "n_wide", "agree_wide", "agree_all", "mean_abs_dlogp", "neg")
NEG_KEYS = ("scale", "agree_wide", "mean_abs_dlogp", "detected")
GEN_KEYS = (
    "n",
    "first_token_agree",
    "extracted_agree",
    "turn_end",
    "empty",
    "length_cap",
    "rerun_identical",
)
PAIR_KEYS = ("merged", "unmerged")
MOD_KEYS = ("expected", "vllm", "hf")


def rule() -> dict[str, Any]:
    return json.loads(RULE_FILE.read_text(encoding="utf-8"))


def rule_sha256() -> str:
    return hashlib.sha256(RULE_FILE.read_bytes()).hexdigest()


# ═══════════════════════════ 판정(규칙 — 산출 칸에서 다시 셈) ═══════════════════════════


def judge(doc: Mapping[str, Any], rl: Mapping[str, Any]) -> list[str]:
    """판정 칸 → 어긴 사유 목록(비면 pass). 판단 불가(재료 부족·칸 없음)는 사유 — 통과로 치지 않음."""
    lr, gr = rl["likelihood"], rl["generation"]
    lk = doc.get("likelihood") or {}
    neg = lk.get("neg") or {}
    gn = doc.get("generation") or {}
    mod = doc.get("modules") or {}
    out: list[str] = []
    n_wide = lk.get("n_wide")
    if not isinstance(n_wide, int) or n_wide < lr["n_wide_min"]:
        out.append(f"(가) 넓은 문항 {n_wide} < {lr['n_wide_min']} — 재료 부족")
    elif not (
        isinstance(lk.get("agree_wide"), (int, float)) and lk["agree_wide"] >= lr["agree_wide_min"]
    ):
        out.append(f"(가) 넓은 문항 고른 보기 일치 {lk.get('agree_wide')} < {lr['agree_wide_min']}")
    if neg.get("detected") is not True:
        out.append(
            f"(가-음) 배율 {neg.get('scale')} 음성 대조가 걸리지 않음 — 검출력 없음(넓은 문항 일치 {neg.get('agree_wide')} · 평균 절대 차 {neg.get('mean_abs_dlogp')})"
        )
    ft = gn.get("first_token_agree")
    if not (isinstance(ft, (int, float)) and ft >= gr["first_token_min"]):
        out.append(f"(나) 첫 생성 토큰 일치 {ft} < {gr['first_token_min']}")
    te, em, lc = gn.get("turn_end") or {}, gn.get("empty") or {}, gn.get("length_cap") or {}
    try:
        if te["unmerged"] < te["merged"] - gr["turn_end_slack"]:
            out.append(
                f"(나) 턴 끝 멈춤 비병합 {te['unmerged']} < 병합 {te['merged']} − {gr['turn_end_slack']}"
            )
        if em["unmerged"] > em["merged"]:
            out.append(f"(나) 빈 출력 비병합 {em['unmerged']} > 병합 {em['merged']}")
        if lc["unmerged"] > lc["merged"] + gr["length_cap_slack"]:
            out.append(
                f"(나) 길이 상한 닿음 비병합 {lc['unmerged']} > 병합 {lc['merged']} + {gr['length_cap_slack']}"
            )
    except (KeyError, TypeError):
        out.append("(나) 턴 끝·빈 출력·길이 상한 칸이 없음 — 판단 불가")
    if gn.get("rerun_identical") is not True:
        out.append(
            f"(다) 엔진을 다시 띄운 비병합 생성이 같지 않음(rerun_identical = {gn.get('rerun_identical')})"
        )
    exp = mod.get("expected")
    if mod.get("hf") != exp:
        out.append(f"(라) hf 훅 단 모듈 {mod.get('hf')} ≠ 어댑터 모듈 {exp}")
    if mod.get("vllm") is not None and mod.get("vllm") != exp:
        out.append(f"(라) vLLM 적재 모듈 {mod.get('vllm')} ≠ 어댑터 모듈 {exp}")
    return out


def _cid(x: Any) -> bool:
    return isinstance(x, str) and AD.CONTENT_ID.match(x) is not None


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0


def _frac(x: Any) -> bool:
    return _num(x) and x <= 1


def shape_problems(doc: Any) -> list[str]:
    """adapter_check.shape — 키 · rule 알려짐 · content_id 꼴 · 수 ≥ 0 · 몫 [0, 1] · pass 불리언 · pass = false 면 reasons 비지 않음."""
    c = "adapter_check.shape"
    if not isinstance(doc, dict):
        return [f"{c}: {CHECK_FILE} 가 객체가 아님"]
    miss = [k for k in DOC_KEYS if k not in doc]
    if miss:
        return [f"{c}: 키 없음 {miss}"]
    probs = []
    if doc["rule"] not in RULES_KNOWN:
        probs.append(f"{c}: rule {doc['rule']!r} 를 모름({RULES_KNOWN})")
    for k in ("model_native", "model_base"):
        if not _cid(doc[k]):
            probs.append(f"{c}: {k} 가 content_id 꼴이 아님")
    lk, gn, mod = doc["likelihood"], doc["generation"], doc["modules"]
    if not (isinstance(lk, dict) and all(k in lk for k in LIK_KEYS) and isinstance(lk["neg"], dict)
            and all(k in lk["neg"] for k in NEG_KEYS)):  # fmt: skip
        return [*probs, f"{c}: likelihood 키가 {list(LIK_KEYS)}·neg {list(NEG_KEYS)} 가 아님"]
    if not (isinstance(gn, dict) and all(k in gn for k in GEN_KEYS)
            and all(isinstance(gn[k], dict) and set(gn[k]) == set(PAIR_KEYS) for k in ("turn_end", "empty", "length_cap"))):  # fmt: skip
        return [*probs, f"{c}: generation 키가 {list(GEN_KEYS)} 가 아님"]
    if not (isinstance(mod, dict) and all(k in mod for k in MOD_KEYS)):
        return [*probs, f"{c}: modules 키가 {list(MOD_KEYS)} 가 아님"]
    nums = [lk["n"], lk["n_wide"], gn["n"], mod["expected"], doc["r"], doc["alpha"]]
    nums += [lk["mean_abs_dlogp"], lk["neg"]["mean_abs_dlogp"], lk["neg"]["scale"]]
    nums += [gn[k][s] for k in ("turn_end", "empty", "length_cap") for s in PAIR_KEYS]
    nums += [mod[k] for k in ("vllm", "hf") if mod[k] is not None]
    if not all(_num(x) for x in nums if x is not None) or any(x is None for x in nums[:6]):
        probs.append(f"{c}: 수 칸에 0 이상 수가 아닌 값이 있음")
    fr = [
        lk["agree_wide"],
        lk["agree_all"],
        lk["neg"]["agree_wide"],
        gn["first_token_agree"],
        gn["extracted_agree"],
    ]
    if not all(_frac(x) for x in fr if x is not None):
        probs.append(f"{c}: 몫 칸이 [0, 1] 밖")
    if not isinstance(doc["pass"], bool):
        probs.append(f"{c}: pass 가 불리언이 아님")
    if not isinstance(doc["reasons"], list) or (doc["pass"] is False and not doc["reasons"]):
        probs.append(f"{c}: pass = false 인데 reasons 가 비었거나 목록이 아님")
    return probs


def pass_problems(doc: Mapping[str, Any]) -> list[str]:
    """adapter_check.pass_consistent — pass·reasons 가 판정 칸에서 규칙대로 나옴(자기 인증 아님 — 문턱은 rule 이 가리키는 상수)."""
    c = "adapter_check.pass_consistent"
    if doc.get("rule") not in RULES_KNOWN:
        return [f"{c}: rule {doc.get('rule')!r} 의 문턱을 모름"]
    rl = rule()
    want = judge(doc, rl)
    probs = []
    if doc.get("pass") is not (not want):
        probs.append(
            f"{c}: pass = {doc.get('pass')} 인데 칸에서 다시 센 판정은 {not want}({want[:2]})"
        )
    if list(doc.get("reasons") or []) != want:
        probs.append(f"{c}: reasons 가 칸에서 다시 센 사유와 다름")
    lk = doc.get("likelihood") or {}
    neg = lk.get("neg") or {}
    lr = rl["likelihood"]
    try:
        det = (neg["agree_wide"] is not None and neg["agree_wide"] < lr["agree_wide_min"]) or (
            neg["mean_abs_dlogp"] >= lr["neg_abs_ratio"] * lk["mean_abs_dlogp"]
            and neg["mean_abs_dlogp"] > 0
        )
        if neg.get("detected") is not det or neg.get("scale") != lr["neg_scale"]:
            probs.append(
                f"{c}: neg.detected·scale 가 칸에서 다시 셈({det}·{lr['neg_scale']})과 다름"
            )
    except (KeyError, TypeError):
        probs.append(f"{c}: neg 칸을 다시 세지 못함")
    return probs


def check_doc_problems(art: Path) -> list[str]:
    """받은 점검 산출 하나의 경계(타입 checks 둘) — evaluate 의 inputs.boundary_recheck 가 씀."""
    try:
        doc = json.loads((Path(art) / CHECK_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"adapter_check.shape: {CHECK_FILE} 를 읽지 못함 — {e}"]
    probs = shape_problems(doc)
    return probs or pass_problems(doc)


# ═══════════════════════════ 셈(순수 — 시험이 직접 부름) ═══════════════════════════


def order(items: Sequence[Mapping[str, Any]], salt: str) -> list[Mapping[str, Any]]:
    return sorted(items, key=lambda it: hashlib.sha256(f"{salt}{it['id']}".encode()).hexdigest())


def likelihood_summary(
    lp_m: Sequence[Sequence[float]],
    lp_u: Sequence[Sequence[float]],
    lp_h: Sequence[Sequence[float]],
    answers: Sequence[int],
    rl: Mapping[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """문항마다 보기 로그 확률 셋(ⓜ·ⓤ·ⓤ½) → likelihood 칸과 문항 줄."""
    lr = rl["likelihood"]
    rows, wide_u, wide_h, all_u, d_u, d_h = [], [], [], [], [], []
    for m, u, h, c in zip(lp_m, lp_u, lp_h, answers, strict=True):
        sm = sorted(m, reverse=True)
        gap = sm[0] - sm[1] if len(sm) > 1 else float("inf")
        pm, pu, ph = S.argmax_first(m), S.argmax_first(u), S.argmax_first(h)
        wide = gap >= lr["wide_gap_nats"]
        all_u.append(pm == pu)
        if wide:
            wide_u.append(pm == pu)
            wide_h.append(pm == ph)
        d_u.append(abs(u[c] - m[c]))
        d_h.append(abs(h[c] - m[c]))
        rows.append({"pick": {"merged": pm, "unmerged": pu, "neg": ph}, "gap": round(gap, 6), "wide": wide,
                     "dlogp": {"unmerged": round(u[c] - m[c], 6), "neg": round(h[c] - m[c], 6)}})  # fmt: skip
    n = len(rows)
    mean = lambda xs: sum(xs) / len(xs) if xs else None  # noqa: E731
    mad_u, mad_h = mean(d_u), mean(d_h)
    agree_h = mean([float(x) for x in wide_h])
    detected = (agree_h is not None and agree_h < lr["agree_wide_min"]) or (
        mad_u is not None
        and mad_h is not None
        and mad_h >= lr["neg_abs_ratio"] * mad_u
        and mad_h > 0
    )
    lk = {
        "n": n,
        "n_wide": len(wide_u),
        "agree_wide": mean([float(x) for x in wide_u]),
        "agree_all": mean([float(x) for x in all_u]),
        "mean_abs_dlogp": mad_u,
        "neg": {
            "scale": lr["neg_scale"],
            "agree_wide": agree_h,
            "mean_abs_dlogp": mad_h,
            "detected": bool(detected),
        },
    }
    return lk, rows


def generation_summary(
    gm: Sequence[Mapping[str, Any]],
    gu: Sequence[Mapping[str, Any]],
    gu2: Sequence[Mapping[str, Any]],
    options: Sequence[Sequence[str]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """생성 줄 셋(ⓜ′·ⓤ′·ⓤ′ 다시) → generation 칸과 문항 줄. 줄 = {text, token_ids, finish_reason, truncated}."""
    rows, first, ext = [], [], []
    for a, b, opts in zip(gm, gu, options, strict=True):
        ia, ib = list(a.get("token_ids") or []), list(b.get("token_ids") or [])
        first.append((ia[:1] or [None])[0] == (ib[:1] or [None])[0])
        ea, eb = (
            G.extract(str(a.get("text") or ""), opts)[0],
            G.extract(str(b.get("text") or ""), opts)[0],
        )
        ext.append(ea == eb)
        rows.append({"first_token": {"merged": (ia[:1] or [None])[0], "unmerged": (ib[:1] or [None])[0]},
                     "n_tokens": {"merged": len(ia), "unmerged": len(ib)},
                     "finish": {"merged": a.get("finish_reason"), "unmerged": b.get("finish_reason")},
                     "extracted": {"merged": ea, "unmerged": eb}})  # fmt: skip

    def cnt(gs: Sequence[Mapping[str, Any]], f: Any) -> int:
        return sum(1 for g in gs if f(g))

    def stop(g: Mapping[str, Any]) -> bool:
        return g.get("finish_reason") == "stop"

    def empty(g: Mapping[str, Any]) -> bool:
        return not str(g.get("text") or "").strip()

    def cap(g: Mapping[str, Any]) -> bool:
        return bool(g.get("truncated"))

    n = len(rows)
    same = len(gu) == len(gu2) and all(
        list(x.get("token_ids") or []) == list(y.get("token_ids") or [])
        for x, y in zip(gu, gu2, strict=True)
    )
    gn = {
        "n": n,
        "first_token_agree": sum(first) / n if n else None,
        "extracted_agree": sum(ext) / n if n else None,
        "turn_end": {"merged": cnt(gm, stop), "unmerged": cnt(gu, stop)},
        "empty": {"merged": cnt(gm, empty), "unmerged": cnt(gu, empty)},
        "length_cap": {"merged": cnt(gm, cap), "unmerged": cnt(gu, cap)},
        "rerun_identical": bool(same) if n else False,
    }
    return gn, rows


# ═══════════════════════════ 정체성 ═══════════════════════════


def identity_params(raw: Mapping[str, Any]) -> dict[str, Any]:
    d = {k: raw.get(k) for k in KEYS if k != "log_level"}
    # EV-ctx — 주지 않으면 칸 자체가 없음(바이트 불변)
    d.update({k: raw[k] for k in OPT_KEYS if raw.get(k) is not None})
    return d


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
    assert p.suite is not None and p.model_native is not None and p.model_base is not None
    return [
        {"role": "suite", "content_id": p.suite.content_id},
        {"role": "model_native", "content_id": p.model_native.content_id},
        {"role": "model_base", "content_id": p.model_base.content_id},
    ]


def derivation_key(p: EvalParams, *, line: str | None, engine_versions: dict[str, str]) -> str:
    body = resolved_body(p)
    return M.derivation_key(
        parents=parents_of(p),
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=ENGINE,
        engine_versions=dict(engine_versions),
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([checks.SRC_DIR], checks.REPO_ROOT),
        image_digest=None,
        tokenizer_line=line,
        chat_line=None,
        seed=p.ci_seed,
    )


# ═══════════════════════════ 시작 전 검사 ═══════════════════════════


@dataclass
class CheckPlan:
    params: EvalParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    shim: checks.Plan = field(
        default_factory=checks.Plan
    )  # 렌더·생각·엔진 검사를 evaluate 와 같은 함수로(model_dir = model_native)
    native_dir: Path | None = None
    native_m: dict[str, Any] = field(default_factory=dict)
    base_dir: Path | None = None
    base_m: dict[str, Any] = field(default_factory=dict)
    suite_dir: Path | None = None
    suite_m: dict[str, Any] = field(default_factory=dict)
    items: list[dict[str, Any]] = field(default_factory=list)
    info: dict[str, Any] = field(default_factory=dict)
    rank: int | None = None
    key: str | None = None
    hit: Path | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


def precheck(raw: dict[str, Any], out: Path, *, name: str | None = None) -> CheckPlan:
    plan = CheckPlan()
    for k in sorted(set(raw) & set(checks.OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {checks.OUTDATED[k]}")
    p = FF._validate(raw, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if p is None:
        return plan
    plan.params = p
    dflt = EvalParams().model_dump(mode="json")
    got = p.model_dump(mode="json")
    bad = sorted(k for k in raw if k not in KEYS + OPT_KEYS and got.get(k) != dflt.get(k))
    miss = [k for k in ("suite", "model_native", "model_base") if getattr(p, k) is None]
    n0 = len(plan.failures)
    if p.engine_max_model_len is not None and p.engine_max_model_len < G.GEN_MAX_V1 + 1:
        plan.fail(
            "adaptercheck.params_consistent",
            "param_invalid",
            f"engine_max_model_len {p.engine_max_model_len} 이 출력 상한 {G.GEN_MAX_V1} + 1 = {G.GEN_MAX_V1 + 1} 보다 작습니다 — "
            "이 문맥으로는 프롬프트와 출력을 함께 담지 못합니다(eval.md §46)",
        )
    if bad or miss:
        plan.fail(
            "adaptercheck.params_consistent",
            "param_invalid",
            f"adaptercheck 칸이 맞지 않습니다 — 받지 않는 칸 {bad} · 빠진 칸 {miss}(받는 칸: {list(KEYS)} — "
            "model_native = LoRA 병합 산출, model_base = 그 init, suite = 열린 평가 묶음 하나, engine = vllm)",
        )
    # engine — 빠짐(raw 에 없음 → 기본 hf)과 hf 를 함께 거부: 실행 이미지가 이 값으로 정해진다
    if raw.get("engine") != ENGINE:
        got_e = "빠짐(기본값 hf)" if "engine" not in raw else f"{raw.get('engine')!r}"
        plan.fail(
            "adaptercheck.params_consistent",
            "param_invalid",
            f"adaptercheck 의 engine 은 {ENGINE} 만 받습니다(지금 {got_e}) — 이 값으로 vLLM 이 든 실행 환경(infer-vllm)이 골라집니다. "
            f"레시피 그 run 의 params 에 engine: {ENGINE} 을 적습니다",
        )
    if len(plan.failures) > n0:
        FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
        return plan
    assert p.suite is not None and p.model_native is not None and p.model_base is not None
    root = input_root(out)
    try:
        plan.suite_dir, plan.suite_m = read_input(root, "suite", p.suite, ("eval_suite",))
        plan.native_dir, plan.native_m = read_input(
            root, "model_native", p.model_native, ("checkpoint_native",)
        )
        plan.base_dir, plan.base_m = read_input(
            root, "model_base", p.model_base, ("checkpoint_hf", "checkpoint_native")
        )
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return plan
    for role, d, m in (("suite", plan.suite_dir, plan.suite_m), ("model_native", plan.native_dir, plan.native_m),
                       ("model_base", plan.base_dir, plan.base_m)):  # fmt: skip
        try:
            why = sample_problem(m, d, consumer_is_sample=False)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    # inputs.boundary_recheck — 묶음 · 두 체크포인트 · 병합 산출의 adapter/
    try:
        plan.items, sp = SC.boundary_problems(plan.suite_dir)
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
    for role, d, m in (
        ("model_native", plan.native_dir, plan.native_m),
        ("model_base", plan.base_dir, plan.base_m),
    ):
        cp = checkpoint_problems(d, manifest_line=m.get("tokenizer_line"))
        if knobs.fake_engine():
            cp = [c for c in cp if "엔진이 없어" not in c]
        if cp:
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                f"{role} 경계 검사 실패: " + "; ".join(cp[:5]),
            )
    ad_dir = plan.native_dir / AD.ADAPTER_DIR
    try:
        kp = AD.key_problems(AD.adapter_keys(ad_dir), check="adapter.files_present")
        plan.info = AD.info(ad_dir)
    except (OSError, ValueError, KeyError) as e:
        kp = [
            f"model_native 의 adapter/ 를 읽지 못함 — LoRA 병합 산출이 아님({type(e).__name__}: {e})"
        ]
    if kp:
        plan.fail("inputs.boundary_recheck", "input_invalid", "; ".join(kp[:3]))
    # access — 열린 묶음만(봉인 기출 글을 점검 재료로 쓰지 않음)
    try:
        tier = A.read_tier(plan.suite_dir)
    except A.AccessDenied as e:
        plan.fail("access.sealed_token", "input_invalid", str(e))
        tier = None
    if tier in A.SEALED:
        plan.fail(
            "access.sealed_token",
            "input_invalid",
            f"봉인 묶음(tier {tier})은 점검 재료로 쓰지 않습니다 — 열린 묶음(감시 묶음 등)을 줍니다",
        )
    if tier == "easy":
        plan.fail(
            "adaptercheck.params_consistent",
            "input_invalid",
            "tier easy 묶음은 보기가 없어 점검하지 못합니다 — 보기 문항 묶음을 줍니다",
        )
    # edges.adapter_base — 병합 산출의 adapter/ 와 init 대조(evaluate 와 같은 규칙)
    if not plan.failures:
        ep = AD.edge_problems(plan.native_dir, p.model_base.content_id, plan.base_dir)
        if ep:
            plan.fail(
                "edges.adapter_base",
                *AD.edge_failure(ep, scope="점검은 그 병합 산출의 init 위에서만 합니다"),
            )
    # 렌더·생각·엔진(evaluate 와 같은 함수 — model_dir = 병합 산출)
    sh = plan.shim
    sh.params, sh.model_dir, sh.model_m, sh.model_role, sh.tier = (
        p,
        plan.native_dir,
        plan.native_m,
        "model_native",
        tier,
    )
    from . import genflow  # noqa: PLC0415

    if not plan.failures:
        genflow.lik_chat_findings(sh, p)
        genflow.model_findings(sh, p)
        if sh.chat is None and not sh.failures:
            plan.notes.append("우도 렌더 = render-1(채팅 틀 선언 없음)")
        genflow.env_findings(sh, p)
    plan.failures += sh.failures
    plan.notes += sh.notes
    # adapter.engine_fit
    if plan.info:
        ranks, src = (
            (list(checks.FAKE_LORA_RANKS), "가짜 엔진")
            if knobs.fake_engine()
            else AD.engine_ranks()
        )
        if ranks is None:
            plan.fail("adapter.engine_fit", "engine_missing", f"vLLM 허용 랭크를 읽지 못함 — {src}")
        else:
            plan.rank = AD.fit_rank(plan.info["r"], ranks)
            if plan.rank is None:
                plan.fail(
                    "adapter.engine_fit",
                    "input_invalid",
                    f"어댑터 랭크 r = {plan.info['r']} 가 엔진 허용 랭크({src}: {ranks}) 밖입니다",
                )
    # tokenizer.probes_match
    try:
        from . import tokline as TL  # noqa: PLC0415

        tp = TL.probes_match_problems(
            plan.native_dir / "tokenizer",
            json.loads((plan.native_dir / "tokenizer-audit.json").read_text(encoding="utf-8")),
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
            "tokenizer.probes_match", "input_invalid", f"tokenizer-audit.json 을 읽지 못함 — {e}"
        )
    rv = revoked_problems(root, [r.content_id for r in (p.suite, p.model_native, p.model_base)])
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    for what, mm in (
        ("평가 묶음", plan.suite_m),
        ("병합 산출", plan.native_m),
        ("기반", plan.base_m),
    ):
        if rights_of(mm)["evaluate"] == "deny":
            plan.fail(
                "rights.evaluate_allowed",
                "rights_action_denied",
                f"{what} `{mm.get('name')}` 의 rights.evaluate = deny",
            )
    FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if plan.failures:
        return plan
    plan.key = derivation_key(
        p, line=plan.native_m.get("tokenizer_line"), engine_versions=sh.engine_versions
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
                plan.notes.append(f"같은 derivation_key 의 점검 완성본을 재사용({why})")
    return plan


# ═══════════════════════════ 실행 ═══════════════════════════


def _lik_requests(
    plan: CheckPlan, items: Sequence[Mapping[str, Any]]
) -> tuple[list[tuple[list[int], list[int]]], list[int]]:
    """문항마다 원래 보기 순서 한 줄(순환 없음) — 프롬프트 = 모델 선언대로(채팅 틀 → render-3, 아니면 render-1), 이어쓰기 = 보기 문자."""
    from .engines import hf  # noqa: PLC0415 — encoder·bos_prefix 는 tokenizers 만 씀

    assert plan.native_dir is not None
    enc = hf.encoder(plan.native_dir / "tokenizer" / "tokenizer.json")
    chat = plan.shim.chat
    prefix = hf.bos_prefix(plan.native_dir)
    reqs, ks = [], []
    for it in items:
        opts = [o["text"] for o in it["prompt"]["options"]]
        k = len(opts)
        if chat is not None:
            ids = chat.ids(enc, chat.prompt(it["prompt"]["question"], opts))
            conts = [S.LETTERS[j] for j in range(k)]
        else:
            ids = [*prefix, *enc(S.render(it["prompt"]["question"], opts))]
            conts = [" " + S.LETTERS[j] for j in range(k)]
        reqs += [(ids, enc(c)) for c in conts]
        ks.append(k)
    return reqs, ks


def _split(vals: Sequence[tuple[float, int, bool]], ks: Sequence[int]) -> list[list[float]]:
    out, pos = [], 0
    for k in ks:
        out.append([float(v[0]) for v in vals[pos : pos + k]])
        pos += k
    return out


def run_likelihood(
    plan: CheckPlan, items: Sequence[Mapping[str, Any]]
) -> tuple[list[list[float]], ...] | Any:
    """(가)(가-음) 우도 셋 — ⓜ 병합본 · ⓤ 기반 + 훅(α = 1) · ⓤ½(α = 0.5). → (lp_m, lp_u, lp_h, hf 훅 수, 엔진 결정 조건)."""
    reqs, ks = _lik_requests(plan, items)
    assert plan.native_dir is not None and plan.base_dir is not None and plan.params is not None
    neg = float(rule()["likelihood"]["neg_scale"])
    if knobs.fake_engine():
        from .engines import fake as FK  # noqa: PLC0415

        m = FK.FakeScorer(lora=1.0).logprobs(reqs)
        u = FK.FakeScorer(lora=FK.fake_lora_strength(1.0)).logprobs(reqs)
        h = FK.FakeScorer(lora=FK.fake_lora_strength(neg)).logprobs(reqs)
        return (
            _split(m, ks),
            _split(u, ks),
            _split(h, ks),
            FK.fake_modules(plan.info["n_modules"]),
            dict(FK.FakeScorer.determinism),
        )
    import gc  # noqa: PLC0415

    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존

    from .engines import hf  # noqa: PLC0415

    seed = plan.params.ci_seed
    sc = hf.HFScorer(plan.native_dir / "model", seed=seed, deterministic=True)
    m = sc.logprobs(reqs)
    del sc
    gc.collect()
    torch.cuda.empty_cache()
    sc = hf.HFScorer(plan.base_dir / "model", seed=seed, deterministic=True)
    handles: list[Any] = []
    n_hooked = len(AD.attach_hooks(sc.model, plan.native_dir / AD.ADAPTER_DIR, 1.0, handles))
    u = sc.logprobs(reqs)
    for hd in handles:
        hd.remove()
    AD.attach_hooks(sc.model, plan.native_dir / AD.ADAPTER_DIR, neg)
    h = sc.logprobs(reqs)
    det = dict(sc.determinism)
    del sc
    gc.collect()
    torch.cuda.empty_cache()
    return _split(m, ks), _split(u, ks), _split(h, ks), n_hooked, det


def _fake_gen(
    plan: CheckPlan, prompts: Sequence[str], *, unmerged: bool, rerun: bool
) -> list[dict[str, Any]]:
    from .engines import fake as FK  # noqa: PLC0415
    from .engines import hf  # noqa: PLC0415
    from .engines.fakegen import FakeGenerator  # noqa: PLC0415

    assert plan.native_dir is not None
    enc = hf.encoder(plan.native_dir / "tokenizer" / "tokenizer.json")
    eng = FakeGenerator(enc, max_tokens=G.GEN_MAX_V1)
    mode = FK.fake_adapter_mode()
    out = []
    for g in eng.generate(list(prompts)):
        text = g.text
        if unmerged and mode == "drift":
            text = "※ " + text
        if unmerged and rerun and mode == "nondet":
            text = text + " 다시"
        out.append({"text": text, "n_tokens": g.n_tokens, "truncated": g.truncated,
                    "token_ids": enc(text), "finish_reason": "length" if g.truncated else "stop"})  # fmt: skip
    return out


def run_generation(plan: CheckPlan, items: Sequence[Mapping[str, Any]]) -> tuple[Any, ...]:
    """(나)(다) — vLLM 병합본 ⓜ′ · vLLM LoRA ⓤ′(α = 1) · ⓤ′ 엔진 다시. → (gm, gu, gu2, vLLM 적재 모듈 수, 사유 글, 엔진 판)."""
    sh, p = plan.shim, plan.params
    assert (
        sh.gen_thinking is not None
        and p is not None
        and plan.native_dir is not None
        and plan.base_dir is not None
    )
    msgs = [
        G.messages(
            it["prompt"]["question"], [o["text"] for o in it["prompt"]["options"]], sh.gen_thinking
        )
        for it in items
    ]
    if knobs.fake_engine():
        from .engines import fake as FK  # noqa: PLC0415
        from .engines.fakegen import FakeGenerator  # noqa: PLC0415

        r = FakeGenerator(lambda t: [], max_tokens=G.GEN_MAX_V1)
        r.set_template_kwargs(sh.gen_thinking.template_kwargs)
        prompts = [r.render(m) for m in msgs]
        return (_fake_gen(plan, prompts, unmerged=False, rerun=False), _fake_gen(plan, prompts, unmerged=True, rerun=False),
                _fake_gen(plan, prompts, unmerged=True, rerun=True), FK.fake_modules(plan.info["n_modules"]), None, {})  # fmt: skip
    from . import genflow as GF  # noqa: PLC0415 — 엔진 배치·문맥 상한 넘침 셈(EV-ctx — evaluate 와 같은 함수)
    from .engines import hf  # noqa: PLC0415
    from .engines import vllmgen as V  # noqa: PLC0415

    mode = V.network_mode()
    if mode is None:
        raise Fail(
            "engine_network_open",
            "루프백만 있는 네트워크 이름공간을 만들 수 없습니다",
            item="env.engine_offline",
        )
    common = dict(template_kwargs=sh.gen_thinking.template_kwargs, bos_prefix=hf.bos_prefix(plan.native_dir),
                  batch=GF.engine_batch(p), seed=p.ci_seed, max_tokens=G.GEN_MAX_V1, mode=mode, return_ids=True,
                  max_model_len=p.engine_max_model_len)  # fmt: skip  # EV-ctx(eval.md §46) — 없으면 GEN_BATCH_V1·모델 config 값(이 판 전과 같은 요청)
    lora = {
        "adapter_dir": plan.native_dir / AD.ADAPTER_DIR,
        "scale": 1.0,
        "max_lora_rank": plan.rank,
    }

    def run(**kw: Any) -> tuple[list[dict[str, Any]], Any]:
        eng = V.VllmGenerator(**common, **kw)
        try:
            prompts = eng.render_many(msgs)
            # EV-ctx(eval.md §46) — 엔진 문맥 상한이 점검 문항을 다 담지 못하면 생성 전에 멈춤
            if p.engine_max_model_len is not None:
                over = GF.ctx_overflow(eng.count_many(prompts), [str(it["id"]) for it in items],
                                       G.GEN_MAX_V1, p.engine_max_model_len)  # fmt: skip
                if over:
                    raise Fail("param_invalid",
                               f"engine_max_model_len {p.engine_max_model_len} 이 렌더 프롬프트 + 출력 상한 {G.GEN_MAX_V1} 을 담지 못하는 점검 문항이 "
                               f"{len(over)} 개입니다(가장 긴 것 {max(n for _i, n in over)} 토큰) — 그 이상으로 고칩니다. 생성은 하지 않았습니다",
                               item="adaptercheck.params_consistent")  # fmt: skip
            return eng.generate_detail(prompts), eng
        finally:
            eng.close()

    gm, _e = run(model_dir=plan.native_dir / "model", tokenizer_dir=plan.native_dir / "tokenizer")
    ukw = dict(model_dir=plan.base_dir / "model", tokenizer_dir=plan.native_dir / "tokenizer",
               config_dir=plan.native_dir / "model", lora=lora)  # fmt: skip
    gu, e1 = run(**ukw)
    gu2, _e2 = run(**ukw)
    return gm, gu, gu2, e1.lora_modules, e1.lora_note, e1.versions()


def build(plan: CheckPlan) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    """점검 한 번 — adapter_check.json 본문 · 줄 · 엔진 결정 조건."""
    p = plan.params
    assert p is not None and plan.native_dir is not None and plan.base_dir is not None
    rl = rule()
    items = order(plan.items, rl["order_salt"])
    lik_items = items[: rl["likelihood"]["n"]]
    gen_items = items[: rl["generation"]["n"]]
    lp_m, lp_u, lp_h, n_hooked, det = run_likelihood(plan, lik_items)
    lk, lrows = likelihood_summary(
        lp_m, lp_u, lp_h, [int(it["answer"]["choice_index"]) for it in lik_items], rl
    )
    gm, gu, gu2, n_vllm, vnote, vers = run_generation(plan, gen_items)
    gn, grows = generation_summary(
        gm, gu, gu2, [[o["text"] for o in it["prompt"]["options"]] for it in gen_items]
    )
    cfg = json.loads(
        (plan.native_dir / AD.ADAPTER_DIR / AD.ADAPTER_CONFIG).read_text(encoding="utf-8")
    )
    base_meta = json.loads((plan.base_dir / "checkpoint.json").read_text(encoding="utf-8"))
    base_cfg = json.loads((plan.base_dir / "model" / "config.json").read_text(encoding="utf-8"))
    if knobs.fake_engine():  # 가짜 엔진 시험: 잠금 파일의 판을 흉내(시험 손잡이가 붙어 승격·재사용 안 됨) — 점검 → evaluate 사슬 시험용
        from . import genflow  # noqa: PLC0415

        vers = dict(genflow.lock_versions() or {})
    engine_versions = {
        k: str(v)
        for k, v in (vers or plan.shim.engine_versions).items()
        if k in ("vllm", "torch", "transformers")
    }
    doc: dict[str, Any] = {
        "rule": rl["rule"],
        "model_native": p.model_native.content_id if p.model_native else None,
        "model_base": p.model_base.content_id if p.model_base else None,
        "adapter_sha256": AD.file_sha256(plan.native_dir / AD.ADAPTER_DIR / AD.ADAPTER_WEIGHTS),
        "arch": base_meta.get("arch"),
        "model_type": base_cfg.get("model_type"),
        "r": int(cfg["r"]),
        "alpha": float(cfg["lora_alpha"]),
        "targets": str(cfg.get("target_modules")),
        "engine_versions": engine_versions,
        "max_lora_rank": plan.rank,
        "modules": {"expected": plan.info["n_modules"], "vllm": n_vllm, "hf": n_hooked},
        "likelihood": lk,
        "generation": gn,
    }
    if n_vllm is None:
        doc["modules"]["vllm_note"] = vnote or "엔진에서 LoRA 모듈 수를 세지 못함"
    reasons = judge(doc, rl)
    doc["pass"], doc["reasons"] = not reasons, reasons
    rows = [
        {"item_id": it["id"], "part": "likelihood", **r}
        for it, r in zip(lik_items, lrows, strict=True)
    ]
    rows += [
        {"item_id": it["id"], "part": "generation", **r}
        for it, r in zip(gen_items, grows, strict=True)
    ]
    return doc, rows, det


def postcheck(art: Path, params: dict[str, Any], root: Path | None = None) -> list[str]:
    """adapter_check checks 둘 + eval.no_absolute_paths + 공통 셋."""
    art = Path(art)
    try:
        doc = json.loads((art / CHECK_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"adapter_check.shape: {CHECK_FILE} 를 읽지 못함 — {e}"] + common_artifact_problems(
            art, MEASURES
        )
    probs = shape_problems(doc)
    if not probs:
        probs += pass_problems(doc)
        want = {
            k: params.get(k, {}).get("content_id") if isinstance(params.get(k), dict) else None
            for k in ("model_native", "model_base")
        }
        for k, v in want.items():
            if doc.get(k) != v:
                probs.append(f"adapter_check.shape: {k} ≠ 입력 {k}")
        try:
            meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8")).get(MEASURE)
            if meas != measure(doc):
                probs.append(
                    f"adapter_check.pass_consistent: measure {MEASURE} ≠ {CHECK_FILE} 요약"
                )
        except (OSError, ValueError) as e:
            probs.append(f"artifact.measures_present: measures.json 을 읽지 못함 — {e}")
    if not (art / ROWS_FILE).is_file():
        probs.append(f"adapter_check.shape: {ROWS_FILE} 없음")
    probs += absolute_path_problems(art, machine_roots(), check="eval.no_absolute_paths")
    return probs + common_artifact_problems(art, MEASURES)


def measure(doc: Mapping[str, Any]) -> dict[str, Any]:
    """measure eval.adapter_check — adapter_check.json 과 같은 칸의 요약(문항 줄 없음)."""
    return {
        k: doc[k]
        for k in (
            "rule",
            "r",
            "max_lora_rank",
            "modules",
            "likelihood",
            "generation",
            "pass",
            "reasons",
        )
    } | {"rule_sha256": rule_sha256()}


def run(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    name = (bundle.get("outputs") or {}).get(ROLE) or DEFAULT_NAME
    plan = precheck(bundle.get("params") or {}, out, name=name)
    if plan.failures:
        raise FF.PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and plan.key is not None
    test_knobs = knobs.measure()
    if plan.hit is not None and test_knobs is None:
        doc = json.loads((plan.hit / CHECK_FILE).read_text(encoding="utf-8"))
        return {
            ROLE: plan.hit.relative_to(out).as_posix(),
            "cached": {ROLE: True},
            "pass": doc.get("pass"),
        }
    doc, rows, _det = build(plan)
    body = resolved_body(p)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    write_json(w.path / CHECK_FILE, doc)
    (w.path / "logs").mkdir(parents=True, exist_ok=True)
    (w.path / ROWS_FILE).write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )
    M.write_resolved_config(w.path, body=body)
    write_json(
        w.path / M.MEASURES_NAME,
        {
            MEASURE: measure(doc),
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
        raise Fail("postcheck_failed", "; ".join(probs[:8]), item=f"postcheck.{ROLE}")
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
                "engine": "vllm",
                "engine_versions": plan.shim.engine_versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": plan.native_m.get("tokenizer_line"),
            "chat_line": None,
            "rights": dict(
                ALL_ALLOW
            ),  # 산출에 문항 글이 없음(id·수만) — 입력 권리를 싣지 않음(parents 는 기록)
            "measures": M.MEASURES_NAME,
        }
    )
    if test_knobs is None and doc["pass"]:
        keyindex.record(out, plan.key, final)
    return {
        ROLE: final.relative_to(out).as_posix(),
        "cached": {ROLE: False},
        "pass": doc["pass"],
        "reasons": doc["reasons"],
    }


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
                f"{TOOL}: 시작 전 검사 통과(문항 {len(plan.items)} · 어댑터 모듈 {plan.info.get('n_modules')} · r {plan.info.get('r')}) — 같은 명령을 --precheck-only 없이 돌립니다"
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
        if (
            res.get("pass") is False
        ):  # 산출(사유 기록)은 남기되 명령은 실패로 — evaluate 가 받지 않는 점검(eval.md §42.5)
            msg = f"동일성 점검 불통과 — {ROLE} {res[ROLE]} 의 reasons: " + "; ".join(
                res.get("reasons") or []
            )
            write_json_atomic(
                status,
                FF._failure_doc([Finding("adaptercheck.pass", "adapter_check_failed", msg)], t0)
                | {ROLE: res[ROLE]},
            )  # noqa: SLF001
            print(f"{TOOL}: adapter_check_failed: {msg}", file=sys.stderr)
            return exit_code("adapter_check_failed")
        write_json_atomic(
            status,
            {
                "state": "completed",
                "error_type": None,
                "exit_code": 0,
                ROLE: res[ROLE],
                "cached": res["cached"],
                "seconds": round(time.monotonic() - t0, 3),
            },  # fmt: skip
        )
        print(f"{TOOL}: 끝 — {ROLE} {res[ROLE]}(통과)")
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
