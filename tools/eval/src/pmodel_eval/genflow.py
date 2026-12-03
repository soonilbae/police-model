# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(G·S·M·A·FS·SUB·QU)
"""evaluate 의 생성 채점 갈래(scoring = generate_parse — docs/tools/eval.md §27.2 · §27.6).

우도 갈래(cli.run_evaluate·checks)는 바이트 그대로 두고, 이 모듈이 생성 채점만 맡는다:
- 시작 전 검사 몫: 파라미터 짝(generate_parse ↔ engine vllm · 실행 하나에 채점 하나 · thinking 은 생성만 · few-shot 없음) ·
  model.render_declared(등록부 선언 — 안전망) · render.fits_model(채팅 틀 선언 from_tokenizer 만 — 기본·CPT 지점은 render-1 표로만) ·
  model.thinking_off(끌 수 없는 생각 모드 거부) · model.chat_template_present · render.ans_inst_same · env(엔진·잠금 판·GPU·오프라인).
- 실행: 채팅 틀 렌더 → 길이 초과(프롬프트 토큰 + 출력 상한 > 모델 최대 길이) 문항은 자르지 않고 뺌 → 탐욕 생성(묶음 단위로
  `<output>/_partial/<key>/generate/gen_{k:06d}.jsonl` 에 원자적으로 쓰고 다시 돌리면 다 쓴 묶음은 건너뜀 — v1 16.6 GPU-h 사고) →
  extract-2 → 결과 줄·bundle(harness_version eval-3, render-7)·measures(eval.generation) → 종료 검사 → commit.
- 종료 검사 몫: results 꼴·순서·문항 집합 · 문항당 한 줄(repeat 0) · eval.render_matches_tier(render-7 — 사용자 턴 글 대조) ·
  eval.extract_recompute · eval.rescore(분모 = 채점 대상 전체) · eval.generation 다시 셈.
"""

from __future__ import annotations

import json
import os
import shutil
import time
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, knobs
from . import genscore as G
from . import scoring as S
from ._vendor import manifest as M
from .runtime import Fail, engine_status

PARTIAL_STAGE = "generate"
#: 부분 산출 묶음 크기(문항) — 이 수마다 디스크에 씀
CHUNK_V1 = 512
GEN_DISTS = ("vllm", "torch", "transformers")
LOCK = Path("containers") / "infer-vllm" / "uv.lock"
#: 실엔진의 모델 bf16 크기 여유 배수(장당 메모리가 이보다 작으면 거부 — KV 캐시 몫)
GPU_MEM_MARGIN_V1 = 1.3
GEN_MEASURE = "eval.generation"
GEN_BUNDLE_KEYS = ("extract_ref", "gen_config")
FAULT_ENV = "PMODEL_EVAL_FAKE_GEN"
#: 배치 불변 정책이 기본(required)이 아닐 때만 bundle.json 에 더하는 칸 {batch_invariant, policy, reason}(eval.md §39)
BI_BUNDLE_KEY = "batch_invariant"


def _decl(plan: checks.Plan) -> dict[str, Any]:
    assert plan.model_dir is not None
    try:
        d = json.loads((plan.model_dir / "checkpoint.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    v = d.get("declaration")
    return v if isinstance(v, dict) else {}


def chat_template_text(tokenizer_dir: Path) -> str | None:
    """체크포인트 토크나이저 파일의 채팅 틀 — chat_template.jinja 가 있으면 그것, 없으면 tokenizer_config.json 의 chat_template
    (글 하나, 또는 [{name, template}] 목록의 default)."""
    j = tokenizer_dir / "chat_template.jinja"
    if j.is_file():
        return j.read_text(encoding="utf-8")
    try:
        cfg = json.loads((tokenizer_dir / "tokenizer_config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    t = cfg.get("chat_template")
    if isinstance(t, str) and t:
        return t
    if isinstance(t, list):
        for e in t:
            if isinstance(e, dict) and e.get("name") == "default" and e.get("template"):
                return str(e["template"])
    return None


# ═══════════════════════════ 시작 전 검사 ═══════════════════════════


def params_findings(plan: checks.Plan, p: Any) -> None:
    gen = p.scoring == ["generate_parse"]
    if len(p.scoring) != 1:
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"scoring = {p.scoring} — 실행 하나에 채점 형식 하나만(우도·생성 결과는 따로 run — 관문 validity 가 둘을 받음)",
        )
        return
    if gen and p.engine != "vllm":
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"scoring = generate_parse 는 engine = vllm 에만 구현됐습니다(지금 {p.engine})",
        )
    if not gen and p.engine != "hf":
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"scoring = letter_likelihood 는 engine = hf 에만 구현됐습니다(지금 {p.engine})",
        )
    if not gen and p.thinking is not None:
        plan.fail(
            "params.schema",
            "param_invalid",
            "thinking 은 생성 채점(generate_parse)에만 줍니다 — 우도 채점은 생각 모드가 없음",
        )
    if not gen and p.batch_invariant != "required":
        plan.fail(
            "params.schema",
            "param_invalid",
            "batch_invariant 는 생성 채점(generate_parse)에만 줍니다 — 우도 채점 엔진(hf)은 배치 불변 모드가 없음",
        )
    ctx_findings(plan, p, gen=gen)
    if gen and (p.fewshot_k is not None or p.shots is not None):
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            "생성 채점은 0샷만(render-7 — eval.md §27.2) — few-shot(shots·fewshot_k)을 주지 않습니다",
        )


def ctx_findings(plan: checks.Plan, p: Any, *, gen: bool) -> None:
    """EV-ctx(eval.md §46) — 엔진 문맥 상한·동시 처리 수의 짝 검사(params.schema · param_invalid). 둘 다 null 이면 아무것도 안 함(지금 경로 그대로).

    ① 생성 채점(vllm) 밖(우도 채점 hf)에 주면 거부 ② 문맥 상한 < 출력 상한 + 1(프롬프트 한 토큰도 못 담음)이면 거부.
    렌더 프롬프트 길이는 엔진의 토크나이저로만 셀 수 있어 실행에서 생성 전에 다시 봄(ctx_overflow)."""
    given = [k for k in checks.ENGINE_CTX_KEYS if getattr(p, k) is not None]
    if not given:
        return
    if not gen:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"{given} 는 생성 채점(generate_parse · engine = vllm)의 지역 vLLM 엔진에만 줍니다 — 우도 채점 엔진(hf)은 받지 않음",
        )
        return
    n = p.engine_max_model_len
    cap = G.GEN_MAX_THINK_V1 if p.thinking == "on" else G.GEN_MAX_V1
    if n is not None and n < cap + 1:
        plan.fail(
            "params.schema",
            "param_invalid",
            f"engine_max_model_len {n} 이 출력 상한 {cap} + 1 = {cap + 1} 보다 작습니다 — 이 문맥으로는 프롬프트와 출력을 함께 담지 못합니다"
            "(레시피 run 이 읽는 config 값 — 31B 기준점은 eval.generation.reference_upper_engine.max_model_len — 을 고칩니다)",
        )


def ctx_overflow(
    lens: Sequence[int], ids: Sequence[str], max_tokens: int, limit: int | None
) -> list[tuple[str, int]]:
    """EV-ctx(eval.md §46) — 남긴 문항 가운데 렌더 프롬프트 토큰 + 출력 상한이 엔진 문맥 상한을 넘는 것 [(문항 id, 필요 토큰)]. 상한 null 이면 빈 목록.
    모델 config 상한을 넘는 문항은 이미 prompt_too_long 으로 빠졌으므로(지금 규칙 그대로) 여기 걸리는 문항이 있으면 결과가 상한 없는 실행과
    달라질 것이라 생성 전에 멈춘다(문항을 몰래 더 빼지 않음)."""
    if limit is None:
        return []
    return [(i, n + max_tokens) for i, n in zip(ids, lens, strict=True) if n + max_tokens > limit]


def model_findings(plan: checks.Plan, p: Any) -> None:
    """model.render_declared · render.fits_model · model.thinking_off · model.chat_template_present · render.ans_inst_same."""
    decl = _decl(plan)
    th = decl.get("thinking")
    miss = [k for k in ("chat_template", "thinking") if decl.get(k) in (None, "")]
    if isinstance(th, dict):
        miss += [f"thinking.{k}" for k in ("default", "off_method") if th.get(k) in (None, "")]
    if miss:
        plan.fail(
            "model.render_declared",
            "model_declaration_missing",
            f"체크포인트의 등록부 선언에서 빈 항목: {miss}",
        )
        return
    if decl.get("chat_template") != "from_tokenizer":
        plan.fail(
            "render.fits_model",
            "input_invalid",
            f"생성 채점(render-7)은 채팅 틀 선언 from_tokenizer 체크포인트만 잽니다(이 체크포인트 chat_template = {decl.get('chat_template')}) — "
            "기본 모델·CPT 지점은 답 줄을 낼 수 없어 보기 문자 우도(render-1) 표로만",
        )
        return
    mode = p.thinking or "off"
    plan.gen_thinking, why = G.thinking_plan(decl, mode)
    if why == "thinking_cannot_be_disabled":
        plan.fail(
            "model.thinking_off",
            "thinking_cannot_be_disabled",
            "생각 모드가 기본으로 켜져 있고(thinking.default = on) 끄는 법이 선언되지 않았습니다(off_method = none)",
        )
    elif why == "cannot_enable":
        plan.fail(
            "model.thinking_off",
            "param_invalid",
            f"thinking = on 을 줬지만 이 체크포인트는 생각 모드를 켤 수 없습니다(선언 thinking = {th})",
        )
    plan.gen_max_tokens = G.GEN_MAX_THINK_V1 if mode == "on" else G.GEN_MAX_V1
    assert plan.model_dir is not None
    plan.gen_template = chat_template_text(plan.model_dir / "tokenizer")
    if plan.gen_template is None:
        plan.fail(
            "model.chat_template_present",
            "input_invalid",
            "채팅 틀 선언이 from_tokenizer 인데 체크포인트 토크나이저 파일에 틀이 없습니다(chat_template.jinja·tokenizer_config.json chat_template)",
        )
    if G.ans_inst_sha256() != G.ANS_INST_SHA256_V1:
        plan.fail(
            "render.ans_inst_same",
            "input_invalid",
            f"답 꼴 지시 {G.ANS_INST_ID} 사본의 sha256 {G.ans_inst_sha256()[:12]} 가 고정 기록 {G.ANS_INST_SHA256_V1[:12]} 와 다릅니다"
            "(정본 = trainset 강화학습 사용자 턴 꼬리 — 글을 바꾸면 세 도구가 같이)",
        )


def lik_chat_findings(plan: checks.Plan, p: Any) -> None:
    """우도 채점의 채팅 틀 렌더 render-3(eval.md §14.1 · §29 ②) — 등록부 선언 chat_template = from_tokenizer 체크포인트만.

    선언이 none·없음이면 아무것도 안 함(render-1/2 그대로 — 바이트 불변). from_tokenizer 면 model.render_declared · model.thinking_off ·
    model.chat_template_present 를 보고 plan.chat(chatlik.ChatLik)을 채움. easy(정답 BPB)의 채팅 틀 렌더(render-4)는 정하지 않아 거부."""
    from . import chatlik as CL  # noqa: PLC0415 — 채팅 틀 렌더 갈래에서만

    decl = _decl(plan)
    if decl.get("chat_template") != "from_tokenizer":
        return
    if plan.tier == "easy":
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            "채팅 틀 선언 from_tokenizer 체크포인트의 easy(정답 BPB)는 채팅 틀 렌더가 정해지지 않았습니다(render-4 — eval.md §14.1) — main 묶음만 render-3 으로 잽니다",
        )
        return
    th = decl.get("thinking")
    miss = [k for k in ("thinking",) if decl.get(k) in (None, "")]
    if isinstance(th, dict):
        miss += [f"thinking.{k}" for k in ("default", "off_method") if th.get(k) in (None, "")]
    if miss:
        plan.fail(
            "model.render_declared",
            "model_declaration_missing",
            f"체크포인트의 등록부 선언에서 빈 항목: {miss}",
        )
        return
    thinking, why = G.thinking_plan(decl, "off")
    if why == "thinking_cannot_be_disabled" or thinking is None:
        plan.fail(
            "model.thinking_off",
            "thinking_cannot_be_disabled",
            "생각 모드가 기본으로 켜져 있고(thinking.default = on) 끄는 법이 선언되지 않았습니다(off_method = none)",
        )
        return
    assert plan.model_dir is not None
    template = chat_template_text(plan.model_dir / "tokenizer")
    if template is None:
        plan.fail(
            "model.chat_template_present",
            "input_invalid",
            "채팅 틀 선언이 from_tokenizer 인데 체크포인트 토크나이저 파일에 틀이 없습니다(chat_template.jinja·tokenizer_config.json chat_template)",
        )
        return
    from .engines import hf  # noqa: PLC0415 — bos_prefix 는 파일만 읽음

    try:
        plan.chat = CL.make(
            plan.model_dir,
            template,
            thinking,
            hf.bos_prefix(plan.model_dir),
            fake=knobs.fake_engine(),
        )
    except ImportError as e:
        plan.fail(
            "env.engine_present",
            "engine_missing",
            f"채팅 틀 렌더(render-3)에 쓸 transformers 를 불러오지 못함 — {e}",
        )


def lock_versions(root: Path = checks.REPO_ROOT) -> dict[str, str] | None:
    p = root / LOCK
    if not p.is_file():
        return None
    doc = tomllib.loads(p.read_text(encoding="utf-8"))
    return {
        str(x.get("name")): str(x.get("version"))
        for x in doc.get("package") or []
        if x.get("name") in GEN_DISTS
    }


def env_findings(plan: checks.Plan, p: Any) -> list[str]:
    """env.engine_present · env.engine_pins · env.gpu · env.memory_estimate · env.engine_offline(생성 채점). 문제 글 목록을 돌려줌."""
    if knobs.fake_engine():
        from .engines import fakegen as FG  # noqa: PLC0415 — 시험 손잡이로만 고르는 엔진

        plan.engine_versions, eprobs = engine_status(("tokenizers",))
        try:
            plan.engine_versions["fake"] = FG.version_of(FG.parse_knob(os.environ.get(FAULT_ENV)))
        except ValueError as e:
            plan.fail("env.engine_present", "param_invalid", f"가짜 생성 엔진 손잡이 — {e}")
        if eprobs:
            plan.fail(
                "env.engine_present",
                "engine_missing",
                "가짜 엔진에 쓸 tokenizers 확인 실패: " + "; ".join(eprobs),
            )
        plan.notes.append(
            "가짜 생성 엔진(PMODEL_EVAL_ENGINE=fake) — GPU·잠금 판·오프라인 검사는 하지 않음, 산출물은 시험 표지가 붙음"
        )
        return eprobs
    from .engines import vllmgen as V  # noqa: PLC0415 — 표준 라이브러리만 쓰는 감싸개(엔진 import 없음)

    plan.engine_versions, eprobs = engine_status(GEN_DISTS)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
        return eprobs
    lock = lock_versions()
    if lock is None:
        plan.fail(
            "env.engine_pins",
            "engine_version_mismatch",
            f"이미지 잠금 파일 {LOCK} 이 없습니다",
        )
    else:
        for k in GEN_DISTS:
            have = plan.engine_versions.get(k, "").split("+", 1)[0]
            if have != lock.get(k):
                plan.fail(
                    "env.engine_pins",
                    "engine_version_mismatch",
                    f"설치된 {k} 판 {plan.engine_versions.get(k)} 가 이미지 잠금 파일의 {lock.get(k)} 과 다릅니다",
                )
    gpus = V.gpu_info()
    params_n = None
    try:
        wroot = plan.weights_root  # 비병합이면 기반(어댑터 산출에는 크기 칸이 없음 — eval.md §42)
        assert wroot is not None
        params_n = json.loads((wroot / "checkpoint.json").read_text(encoding="utf-8")).get("params")
    except (OSError, ValueError):
        pass
    need_mb = (
        int(params_n) * 2 / (1 << 20) * GPU_MEM_MARGIN_V1 if isinstance(params_n, int) else None
    )
    if not gpus:
        plan.fail("env.gpu", "gpu_unavailable", "보이는 GPU 가 없습니다(nvidia-smi)")
    elif need_mb is not None and max(g["total_mb"] for g in gpus) < need_mb:
        plan.fail(
            "env.memory_estimate",
            "gpu_memory_insufficient",
            f"장당 메모리 {max(g['total_mb'] for g in gpus)} MB < 모델 bf16 크기 × {GPU_MEM_MARGIN_V1} = {int(need_mb)} MB",
        )
    if V.network_mode() is None:
        plan.fail(
            "env.engine_offline",
            "engine_network_open",
            "루프백만 있는 네트워크 이름공간을 만들 수 없습니다(지금 이름공간에 망 장치가 있고 `unshare -rn` 이 안 됨)",
        )
    return []


# ═══════════════════════════ 실행 ═══════════════════════════


def engine_batch(p: Any) -> int:
    """엔진 배치(vllm.LLM max_num_seqs · 호출마다 넣는 문항 수) — 파라미터 engine_max_num_seqs 가 없으면 GEN_BATCH_V1(EV-ctx · eval.md §46)."""
    n = getattr(p, "engine_max_num_seqs", None)
    return G.GEN_BATCH_V1 if n is None else int(n)


def _engine(plan: checks.Plan, p: Any) -> Any:
    """생성 엔진을 띄움 — 배치 불변 모드 정책 p.batch_invariant(engines/bipolicy.py · eval.md §39): required 인데 엔진이 이 모델 구조는
    배치 불변 모드를 지원하지 않는다고 하면 engine_batch_invariant_unsupported 로 멈춤. 엔진의 bi_record 에 실제 상태가 남음."""
    from .engines import bipolicy as BI  # noqa: PLC0415
    from .engines import hf  # noqa: PLC0415 — encoder·bos_prefix 는 tokenizers 만 씀

    assert plan.model_dir is not None and plan.gen_thinking is not None
    prefix = hf.bos_prefix(plan.model_dir)
    try:
        if knobs.fake_engine():
            from .engines.fakegen import FakeGenerator  # noqa: PLC0415 — 시험 손잡이로만 고르는 엔진

            enc = hf.encoder(plan.model_dir / "tokenizer" / "tokenizer.json")
            eng = FakeGenerator(lambda t: [*prefix, *enc(t)], max_tokens=plan.gen_max_tokens)
            eng, rec = BI.start(eng.launch, p.batch_invariant)
            eng.apply_bi(rec)
            eng.bi_record = rec
            eng.set_template_kwargs(plan.gen_thinking.template_kwargs)
            return eng
        from .engines import vllmgen as V  # noqa: PLC0415

        mode = V.network_mode()
        if mode is None:
            raise Fail(
                "engine_network_open",
                "루프백만 있는 네트워크 이름공간을 만들 수 없습니다",
                item="env.engine_offline",
            )
        ad = plan.adapter_info
        if ad is None:
            return V.VllmGenerator(
                model_dir=plan.model_dir / "model",
                tokenizer_dir=plan.model_dir / "tokenizer",
                template_kwargs=plan.gen_thinking.template_kwargs,
                bos_prefix=prefix,
                batch=engine_batch(p),
                seed=p.ci_seed,
                max_tokens=plan.gen_max_tokens,
                mode=mode,
                batch_invariant=p.batch_invariant,
                max_model_len=p.engine_max_model_len,
            )
        # 비병합(eval.md §42.3): 가중치 = 기반 model/, config·생성 설정 = 어댑터 산출 model/, 토크나이저 = 어댑터 산출 tokenizer/
        assert plan.base_dir is not None
        return V.VllmGenerator(
            model_dir=plan.base_dir / "model",
            tokenizer_dir=plan.model_dir / "tokenizer",
            template_kwargs=plan.gen_thinking.template_kwargs,
            bos_prefix=prefix,
            batch=engine_batch(p),
            seed=p.ci_seed,
            max_tokens=plan.gen_max_tokens,
            mode=mode,
            batch_invariant=p.batch_invariant,
            max_model_len=p.engine_max_model_len,
            config_dir=plan.model_dir / "model",
            lora={
                "adapter_dir": plan.model_dir / "adapter",
                "scale": ad["scale"],
                "max_lora_rank": ad["max_lora_rank"],
            },
        )
    except BI.BatchInvariantUnsupportedError as e:
        raise Fail(
            "engine_batch_invariant_unsupported",
            f"엔진이 이 모델에서 배치 불변 계산 모드를 켤 수 없습니다 — {e.detail} "
            f"(파라미터 batch_invariant = {p.batch_invariant} — 측정 전용 단계만 best_effort 로 끄고 잴 수 있음)",
            item="engine.batch_invariant",
        ) from e


def _chunk_path(partial: Path, k: int) -> Path:
    return partial / f"gen_{k:06d}.jsonl"


def _load_chunk(path: Path, hashes: list[str]) -> list[G.Gen] | None:
    """다 쓴 묶음을 다시 읽음 — 줄 수·프롬프트 해시가 계획과 같을 때만(아니면 None — 다시 생성)."""
    try:
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return None
    if [r.get("prompt_hash") for r in rows] != hashes:
        return None
    return [G.Gen(str(r["text"]), int(r["n_tokens"]), bool(r["truncated"])) for r in rows]


def _write_chunk(path: Path, hashes: list[str], gens: list[G.Gen]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        "".join(
            json.dumps(
                {
                    "prompt_hash": h,
                    "text": g.text,
                    "n_tokens": g.n_tokens,
                    "truncated": g.truncated,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
            + "\n"
            for h, g in zip(hashes, gens, strict=True)
        ),
        encoding="utf-8",
    )
    os.replace(tmp, path)


def generate_resumable(
    eng: Any, prompts: list[str], partial: Path
) -> tuple[list[G.Gen], dict[str, int]]:
    """묶음(CHUNK_V1 문항)마다 생성 → 원자적 쓰기. 다 쓴 묶음은 건너뜀 → (생성 결과, {chunks, reused})."""
    import hashlib  # noqa: PLC0415

    chunk = CHUNK_V1
    if knobs.fake_engine() and getattr(eng, "cfg", {}).get("chunk"):  # 시험 손잡이(가짜 엔진만)
        chunk = int(eng.cfg["chunk"])
    partial.mkdir(parents=True, exist_ok=True)
    out: list[G.Gen] = []
    reused = 0
    n_chunks = 0
    for k, i in enumerate(range(0, len(prompts), chunk)):
        n_chunks += 1
        part = prompts[i : i + chunk]
        hashes = [hashlib.sha256(x.encode("utf-8")).hexdigest() for x in part]
        got = _load_chunk(_chunk_path(partial, k), hashes)
        if got is not None:
            out += got
            reused += 1
            continue
        gens = eng.generate(part)
        _write_chunk(_chunk_path(partial, k), hashes, gens)
        out += gens
    return out, {"chunks": n_chunks, "reused": reused}


def bundle_render(plan: checks.Plan) -> dict[str, Any]:
    import hashlib  # noqa: PLC0415

    assert plan.gen_template is not None and plan.gen_thinking is not None
    return {
        "id": G.RENDER_GEN,
        "chat_template_sha256": hashlib.sha256(plan.gen_template.encode("utf-8")).hexdigest(),
        "thinking": plan.gen_thinking.doc(),
        "ans_inst": G.ANS_INST_ID,
        "ans_inst_sha256": G.ans_inst_sha256(),
    }


def _adapter_check_loaded(plan: checks.Plan, eng: Any) -> dict[str, Any]:
    """엔진이 실은 LoRA 모듈 수 = 어댑터 파일 모듈 수인지(eval.md §42.3) — 다르면 engine_adapter_partial. 엔진이 셀 길이가 없으면
    modules_loaded = null 과 사유 글(판정은 동일성 점검 adaptercheck 의 행동 검사가 대신). → bundle adapter 기록."""
    from . import cli  # noqa: PLC0415

    ad = plan.adapter_info
    assert ad is not None
    if knobs.fake_engine():
        from .engines import fake as FK  # noqa: PLC0415

        n, note = FK.fake_modules(ad["n_modules"]), None
    else:
        n, note = eng.lora_modules, eng.lora_note
    if n is not None and n != ad["n_modules"]:
        raise Fail(
            "engine_adapter_partial",
            f"엔진 {eng.name} 이 어댑터의 대상 층 {ad['n_modules']} 가운데 {n} 에만 LoRA 를 실었습니다(이름 대응이 어긋나 조용히 빠진 층)",
            item="adapter.modules_loaded",
        )
    return cli.adapter_record(plan, engine=eng.name, modules=n, note=note)


def run_generate(
    bundle: dict[str, Any], out: Path, argv: list[str], t0: float, plan: checks.Plan, name: str
) -> dict[str, Any]:
    """cli.run_evaluate 의 생성 채점 갈래 — 시작 전 검사·봉인 확인·캐시 확인을 지난 plan 을 받음."""
    from . import cli, extrap  # noqa: PLC0415 — measures 짜임을 우도 갈래와 같이 씀
    from . import formrules as FR  # noqa: PLC0415
    from . import subscores as SUB  # noqa: PLC0415
    from ._vendor import keyindex  # noqa: PLC0415
    from .meaning import MEASURES_MEANING  # noqa: PLC0415
    from .runtime import peak_rss_mb, rights_min, rights_of, run_context_paths, write_json  # noqa: PLC0415

    p = plan.params
    assert p is not None and plan.model_dir is not None and plan.key is not None
    assert plan.gen_thinking is not None and plan.gen_template is not None
    base_rss = extrap.rss_now_mb()
    test_knobs = knobs.measure()
    eng = _engine(plan, p)
    tier = plan.tier or "main"
    pre = time.monotonic()
    fixed_rss = extrap.rss_now_mb()
    ad_rec = None
    try:
        if plan.adapter_info is not None:  # 비병합 — 적재 모듈 수 확인(eval.md §42.3)
            ad_rec = _adapter_check_loaded(plan, eng)
        msgs = [
            G.messages(
                it["prompt"]["question"],
                [o["text"] for o in it["prompt"]["options"]],
                plan.gen_thinking,
            )
            for it in plan.items
        ]
        render_many = getattr(eng, "render_many", None)
        prompts_all = render_many(msgs) if render_many else [eng.render(m) for m in msgs]
        lens = eng.count_many(prompts_all)
        max_len = int(
            json.loads((plan.model_dir / "model" / "config.json").read_text(encoding="utf-8"))[
                "max_position_embeddings"
            ]
        )
        keep: list[int] = []
        long_ids: list[str] = []
        for i, it in enumerate(plan.items):
            if lens[i] + plan.gen_max_tokens > max_len:
                long_ids.append(it["id"])
            else:
                keep.append(i)
        over = ctx_overflow([lens[i] for i in keep], [plan.items[i]["id"] for i in keep],
                            plan.gen_max_tokens, p.engine_max_model_len)  # fmt: skip
        if over:  # EV-ctx(eval.md §46) — 엔진 문맥 상한이 남긴 문항을 다 담지 못함: 생성 전에 멈춤(문항을 몰래 더 빼지 않음)
            need = max(n for _i, n in over)
            raise Fail(
                "param_invalid",
                f"engine_max_model_len {p.engine_max_model_len} 이 렌더 프롬프트 + 출력 상한 {plan.gen_max_tokens} 을 담지 못하는 문항이 {len(over)} 개입니다"
                f"(가장 긴 것 {need} 토큰 — 예 {[i for i, _n in over[:3]]}). 레시피 run 이 읽는 config 값"
                f"(31B 기준점은 eval.generation.reference_upper_engine.max_model_len)을 {need} 이상으로 고칩니다 — 생성은 하지 않았습니다",
                item="params.schema",
            )
        plan.kept = [plan.items[i] for i in keep]
        prompts = [prompts_all[i] for i in keep]
        drops = [{"item_id": i, "reason": "prompt_too_long"} for i in sorted(long_ids)]
        if plan.qc_plan is not None:
            drops = sorted(
                drops + [{"item_id": i, "reason": w} for i, w in plan.qc_plan.drops.items()],
                key=lambda x: x["item_id"],
            )
        plan.dropped = drops
        filter_s = time.monotonic() - pre
        partial = Path(out) / "_partial" / plan.key.split(":", 1)[-1] / PARTIAL_STAGE
        gens, part_info = generate_resumable(eng, prompts, partial)
        peak = eng.peak_gpu_mb()
        det = dict(eng.determinism)
        if ad_rec is not None:  # 비병합일 때만 결정 조건에 adapter 칸(eval.md §42.4)
            det["adapter"] = dict(ad_rec["engine"])
        bi_rec = dict(eng.bi_record)
        engine_info = {"name": eng.name, **eng.versions()}
    finally:
        eng.close()
    line = G.chat_line(plan.gen_template, plan.gen_thinking)
    rows = [
        G.gen_row(
            it,
            idx,
            prompts[idx],
            gens[idx],
            ci_seed=p.ci_seed,
            max_tokens=plan.gen_max_tokens,
            line=line,
        )
        for idx, it in enumerate(plan.kept)
    ]
    forms_on = plan.forms_dir is not None
    if forms_on:
        SUB.annotate_rows(rows, plan.forms_by_id)
    agg = S.aggregate(rows, plan.kept, tier, bootstrap_n=p.bootstrap_n, ci_seed=p.ci_seed)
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
        "harness_version": G.HARNESS_VERSION_GEN,
        "render": bundle_render(plan),
        "extract_ref": G.EXTRACT_REF,
        "gen_config": {"temperature": 0, "max_tokens": plan.gen_max_tokens, "seed": p.ci_seed},
        "seeds": [p.ci_seed],
        "scores": agg["scores"],
        "chance": agg["chance"],
        "dropped_items": plan.dropped,
    }
    if (
        bi_rec["policy"] != "required"
    ):  # 기본 정책이면 칸 자체가 없음(이 판 전과 같은 바이트 — eval.md §39)
        bundle_doc[BI_BUNDLE_KEY] = dict(bi_rec)
    qcp = plan.qc_plan
    if qcp is not None:
        bundle_doc["qc"] = qcp.bundle
    sub_doc: dict[str, Any] | None = None
    n_unmarked = 0
    if forms_on:
        assert p.forms is not None
        sub_doc, _n, n_unmarked = SUB.compute(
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
    wall = round(time.monotonic() - t0, 3)
    measures = cli._measures(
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
            k: sum(1 for v in qcp.drops.values() if v == k) for k in ("qc_excluded", "qc_unchecked")
        },
        fewshot=None,
        limit=p.limit,
        test_knobs=test_knobs,
        wall=wall,
        rss=peak_rss_mb(),
    )
    measures[GEN_MEASURE] = gen_measure(rows, plan, engine_info, part_info)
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
            fixed_seconds=max((pre - t0) - plan.read_seconds - filter_s, 0.0),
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
                *([rights_of(plan.base_m)] if plan.base_dir is not None else []),
            ),
            "measures": M.MEASURES_NAME,
        }
    )
    shutil.rmtree(partial.parent, ignore_errors=True)
    if test_knobs is None:
        keyindex.record(out, plan.key, final)
    return {checks.ROLE: final.relative_to(out).as_posix(), "cached": {checks.ROLE: False}}


def gen_measure(
    rows: list[dict[str, Any]], plan: checks.Plan, engine_info: dict[str, Any], part: dict[str, int]
) -> dict[str, Any]:
    assert plan.gen_thinking is not None
    return {
        "render": G.RENDER_GEN,
        "extract": G.EXTRACT_REF,
        "thinking": plan.gen_thinking.mode,
        "max_tokens": plan.gen_max_tokens,
        "denominator": "all_items",
        "overall": G.rates(rows),
        "by_task": G.rates_by_task(rows),
        "engine": engine_info,
        "batch": engine_batch(plan.params),
        "chunks": part,
    }


# ═══════════════════════════ 종료 검사 ═══════════════════════════


def results_problems(
    art: Path,
    suite_items: list[dict[str, Any]] | None,
    *,
    tier: str | None,
    bootstrap_n: int,
    ci_seed: int,
    bi_policy: str = "required",
) -> list[str]:
    import hashlib  # noqa: PLC0415

    try:
        rows = [
            json.loads(x)
            for x in (art / "results.jsonl").read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return [f"jsonl.parse_utf8: results.jsonl — {e}"]
    probs: list[str] = []
    for r in rows:
        if not isinstance(r, dict) or any(k not in r for k in checks.RESULT_KEYS):
            return ["results.required_fields: 키가 빠진 줄"]
        mo = r["model_output"]
        ex = (r.get("scoring_details") or {}).get("extract")
        if not (
            isinstance(mo, list)
            and len(mo) == 1
            and isinstance(mo[0], dict)
            and set(mo[0]) == checks.OUTPUT_KEYS
            and isinstance(ex, dict)
            and ex.get("path") in G.PATHS
            and ex.get("reason") in G.REASONS
        ):
            return [f"results.required_fields: {r['item_id']} 의 생성 출력·extract 꼴이 틀림"]
    keys = [(r["problem_idx"], r["repeat"]) for r in rows]
    if keys != sorted(keys) or len(set(keys)) != len(keys):
        probs.append("results.order: (problem_idx, repeat) 오름차순·중복 없음이 아님")
    if any(r["repeat"] != 0 for r in rows):
        probs.append("eval.rotations_complete: 생성 채점은 문항당 한 줄(repeat 0)이어야 함")
    try:
        bundle = json.loads((art / "bundle.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [*probs, f"results.bundle: bundle.json 을 읽지 못함 — {e}"]
    miss = [k for k in (*checks.BUNDLE_KEYS, *GEN_BUNDLE_KEYS) if k not in bundle]
    if miss:
        return [*probs, f"results.bundle: 키 없음 {miss}"]
    dropped = {d.get("item_id") for d in bundle.get("dropped_items") or []}
    if suite_items is not None and sorted({r["item_id"] for r in rows}) != sorted(
        it["id"] for it in suite_items if it["id"] not in dropped
    ):
        probs.append(
            "results.items_match_suite: item_id 집합 ≠ 평가 묶음 문항 id 집합 − dropped_items"
        )
    if sum(int(v["n"]) for v in bundle["scores"].values()) != len(rows):
        probs.append(f"results.bundle: Σ n ≠ results 줄 수 {len(rows)}(분모 = 채점 대상 전체)")
    rd = bundle.get("render") or {}
    if (
        rd.get("id") != G.RENDER_GEN
        or bundle.get("harness_version") != G.HARNESS_VERSION_GEN
        or bundle.get("extract_ref") != G.EXTRACT_REF
        or rd.get("ans_inst_sha256") != G.ans_inst_sha256()
    ):
        probs.append(
            f"eval.render_matches_tier: 생성 채점 묶음의 render.id·harness_version·extract_ref·ans_inst_sha256 이 "
            f"{G.RENDER_GEN}·{G.HARNESS_VERSION_GEN}·{G.EXTRACT_REF}·{G.ans_inst_sha256()[:12]} 가 아님"
        )
    by_id = {it["id"]: it for it in suite_items} if suite_items is not None else {}
    for r in rows:
        it = by_id.get(r["item_id"])
        if it is not None:
            want = G.user_turn(
                it["prompt"]["question"], [o["text"] for o in it["prompt"]["options"]]
            )
            if want not in r["prompt"]:
                probs.append(
                    f"eval.render_matches_tier: {r['item_id']} 의 prompt 에 render-7 사용자 턴이 없음"
                )
                break
        if r["prompt_hash"] != hashlib.sha256(r["prompt"].encode("utf-8")).hexdigest():
            probs.append(
                f"eval.render_matches_tier: {r['item_id']} 의 prompt_hash 가 prompt 와 다름"
            )
            break
        gc = r["gen_config"]
        if gc.get("temperature") != 0 or gc.get("max_tokens") != bundle["gen_config"].get(
            "max_tokens"
        ):
            probs.append(
                f"eval.render_matches_tier: {r['item_id']} 의 gen_config 가 bundle 과 다름(탐욕·같은 상한)"
            )
            break
    if suite_items is not None:
        probs += G.rescore_rows(rows, by_id)
        kept_items = [by_id[r["item_id"]] for r in rows if r["item_id"] in by_id]
        if len(kept_items) == len(rows):
            agg = S.aggregate(
                rows, kept_items, tier or "main", bootstrap_n=bootstrap_n, ci_seed=ci_seed
            )
            if agg["scores"] != bundle["scores"] or agg["chance"] != bundle["chance"]:
                probs.append(
                    "eval.rescore: results 에서 다시 센 점수·CI·우연 수준이 bundle.json 과 다름"
                )
    try:
        meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [*probs, f"eval.extract_recompute: measures 를 읽지 못함 — {e}"]
    gm = meas.get(GEN_MEASURE) or {}
    if gm.get("overall") != G.rates(rows) or gm.get("by_task") != G.rates_by_task(rows):
        probs.append(
            f"eval.extract_recompute: measure {GEN_MEASURE} 의 비율이 결과 줄에서 다시 센 것과 다름"
        )
    probs += bi_problems(bundle, meas.get("eval.determinism"), bi_policy)
    return probs


def bi_problems(bundle: dict[str, Any], det: Any, policy: str) -> list[str]:
    """eval.batch_invariant_recorded(eval.md §39): 배치 불변 정책·실제 상태가 bundle·measures 에 맞게 적혔나.

    required(기본) — bundle 에 칸이 없고 measures eval.determinism 에 정책·사유 칸이 없음(이 판 전과 같은 꼴).
    best_effort — bundle.batch_invariant = {batch_invariant: 참/거짓, policy: best_effort, reason: 끄면 엔진 글 · 켜면 null},
    measures eval.determinism 의 batch_invariant·batch_invariant_policy·batch_invariant_reason 이 그와 같음.
    """
    name = "eval.batch_invariant_recorded"
    rec = bundle.get(BI_BUNDLE_KEY)
    det = det if isinstance(det, dict) else {}
    if policy == "required":
        if rec is not None or "batch_invariant_policy" in det:
            return [
                f"{name}: 정책 required 인데 bundle 칸 {BI_BUNDLE_KEY} 또는 measures 정책 칸이 있음"
            ]
        return []
    if not (
        isinstance(rec, dict)
        and set(rec) == {"batch_invariant", "policy", "reason"}
        and isinstance(rec["batch_invariant"], bool)
        and rec["policy"] == policy
    ):
        return [
            f"{name}: 정책 {policy} 인데 bundle 칸 {BI_BUNDLE_KEY} 가 없거나 꼴이 틀림 — {rec!r}"
        ]
    off = not rec["batch_invariant"]
    if off != (isinstance(rec["reason"], str) and rec["reason"] != ""):
        return [f"{name}: 배치 불변을 껐으면 사유가 있고 켰으면 사유가 null 이어야 함 — {rec!r}"]
    want = {
        "batch_invariant": rec["batch_invariant"],
        "batch_invariant_policy": rec["policy"],
        "batch_invariant_reason": rec["reason"],
    }
    got = {k: det.get(k) for k in want}
    if got != want or (off and det.get("ok") is not False):
        return [
            f"{name}: measures eval.determinism {got} (ok {det.get('ok')}) 이 bundle {want} 와 다름"
        ]
    return []
