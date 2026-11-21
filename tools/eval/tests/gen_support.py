# SPDX-License-Identifier: Apache-2.0
"""생성 채점(render-7 · extract-2)·하네스 관문(validity) 시험 재료 — 합성 문항만(실제 기출·봉인 문항 글 없음).

- 지시 모델 꼴 가짜 체크포인트(채팅 틀 선언 from_tokenizer · 토크나이저 파일에 틀 글) · 기본 모델 꼴(chat_template none)
- 합성 4지 문항: 질문에 시험용 정답 힌트 ⟦X⟧(가짜 생성 엔진이 읽음 — 실제 문항에는 없음), 정답 자리 = i mod 4(고르게)
- 합성 결과 묶음(eval_results) — 렌더·고른 답을 마음대로 정해 관문의 갈래(render-3 우도·옛 판·줄 빠짐)를 시험
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fewshot_support as FSUP  # noqa: E402

FX, KF, M = FSUP.FX, FSUP.KF, FSUP.M
LINE = FSUP.LINE
LETTERS = "ABCDEFGHIJ"
TEMPLATE = "{% for m in messages %}<|{{ m.role }}|>{{ m.content }}{% endfor %}<|assistant|>"
DECL_OFF_KWARG = {
    "arch": "qwen3",
    "chat_template": "from_tokenizer",
    "license": "Apache-2.0",
    "released": "2025-04-29",
    "thinking": {"default": "on", "off_method": "template_kwarg", "off_value": "enable_thinking"},
}
DECL_SYSTEM = {
    **DECL_OFF_KWARG,
    "thinking": {"default": "on", "off_method": "system_prompt", "off_value": "/no_think"},
}
DECL_NONE = {
    **DECL_OFF_KWARG,
    "thinking": {"default": "none", "off_method": "none", "off_value": None},
}
DECL_BASE = {**DECL_NONE, "chat_template": "none"}


def make_model(
    out: Path,
    *,
    name: str = "instruct",
    decl: dict[str, Any] | None = None,
    init: dict[str, Any] | None = None,
    max_pos: int = 4096,
    template: str | None = TEMPLATE,
) -> Path:
    """바이트 토크나이저 가짜 체크포인트 — 등록부 선언(declaration)·계보(init)·채팅 틀을 고를 수 있음."""
    decl = DECL_OFF_KWARG if decl is None else decl
    init = (
        {"mode": "pretrained", "repo": "fx/instruct", "revision": "0" * 40}
        if init is None
        else init
    )

    def write(p: Path) -> None:
        (p / "model").mkdir()
        (p / "model" / "config.json").write_text(
            json.dumps(
                {
                    "architectures": ["Qwen3ForCausalLM"],
                    "model_type": "qwen3",
                    "vocab_size": 258,
                    "hidden_size": 32,
                    "num_hidden_layers": 1,
                    "max_position_embeddings": max_pos,
                }
            )  # fmt: skip
        )
        hdr = json.dumps({"__metadata__": {"format": "pt"}}).encode()
        (p / "model" / "model.safetensors").write_bytes(struct.pack("<Q", len(hdr)) + hdr)
        (p / "tokenizer").mkdir()
        (p / "tokenizer" / "tokenizer.json").write_text(
            json.dumps(FX.tokenizer_json(), ensure_ascii=False)
        )
        tc: dict[str, Any] = {"eos_token": "<|im_end|>"}
        if template is not None:
            tc["chat_template"] = template
        (p / "tokenizer" / "tokenizer_config.json").write_text(json.dumps(tc, ensure_ascii=False))
        ids = list("경찰 x".encode())
        h = hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()
        audit = {"line": LINE, "doc_sep_id": 257, "probes": [{"text": "경찰 x", "ids_sha256": h}]}
        (p / "tokenizer-audit.json").write_text(json.dumps(audit, ensure_ascii=False))
        (p / "checkpoint.json").write_text(
            json.dumps(
                {
                    "format": "hf",
                    "arch": "qwen3",
                    "model_family": "tiny-test",
                    "params": 140_000,
                    "dtype": "bf16",
                    "init": init,
                    "tokenizer_line": LINE,
                    "step": 0,
                    "tokens_seen": 0,
                    "bos": {"add_bos_token": False, "conflict": False, "prefix_ids": []},
                    "declaration": decl,
                },
                ensure_ascii=False,
            )  # fmt: skip
        )

    return FX.commit(
        out,
        tool="ckpt",
        name=name,
        type_="checkpoint_hf",
        params={"fx": True, "decl": decl, "init": init, "max_pos": max_pos, "tpl": template},
        write=write,
        parents=[],
        tokenizer_line=LINE,
        command="import",
    )


def gen_items(
    n: int = 16, *, task: str = "bench_x", k: int = 4, hint: bool = True
) -> list[dict[str, Any]]:
    out = []
    for i in range(n):
        c = i % k
        opts = [f"가상 보기 {i}-{j}" for j in range(k)]
        q = f"가상 문항 {i}: 가상 규칙에 맞는 것은?" + (f" ⟦{LETTERS[c]}⟧" if hint else "")
        out.append(
            {
                "id": f"{task}:g{i:03d}",
                "task": task,
                "item_origin": "derived",
                "record_source": "synthetic",
                "reviewed_by": None,
                "source": "bench",
                "source_doc_id": f"g{i:03d}",
                "unit_key": "u1",
                "group_id": f"grp{i}",
                "prompt": {
                    "question": q,
                    "options": [{"text": o, "key": str(j)} for j, o in enumerate(opts)],
                },
                "answer": {"choice_index": c, "text": opts[c]},
                "scoring": "choice",
                "exposure": {"question": "blocked", "source_text": "external"},
            }
        )
    return out


def gen_params(out: Path, suite: Path, model: Path, **extra: Any) -> dict[str, Any]:
    return FSUP.eval_params(out, suite, model, engine="vllm", scoring=["generate_parse"], **extra)


def run_eval(tmp: Path, out: Path, params: dict, tag: str, env: dict | None = None):
    return FSUP.run_eval(tmp, out, params, tag, env)


VALUES = {"chance_margin_pp": 5, "position_margin_pp": 15, "render_gap_pp": 10, "denominator": "all_items",
          "public_reference": []}  # fmt: skip


def validity_params(
    out: Path, model: Path, *, likelihood=(), generation=(), **extra: Any
) -> dict[str, Any]:
    p: dict[str, Any] = {
        "model": FX.ref(out, model),
        "validity": {**VALUES, **extra.pop("values", {})},
        "bootstrap_n": 200,
    }
    if likelihood:
        p["likelihood"] = [FX.ref(out, a) for a in likelihood]
    if generation:
        p["generation"] = [FX.ref(out, a) for a in generation]
    p.update(extra)
    return p


def run_validity(tmp: Path, out: Path, params: dict, tag: str, precheck_only: bool = False):
    b = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"validity": f"val-{tag}"},
        "params": params,
    }
    r = KF.run_tool(
        "eval", "validity", b, out, tmp / "runs" / tag, python=Path(sys.executable), env={},
        extra=["--precheck-only"] if precheck_only else None,
    )  # fmt: skip
    art = None
    if r.returncode == 0 and not precheck_only:
        art = out / KF.status(tmp / "runs" / tag, sample=False)["validity"]
    return r, art


def make_results(
    out: Path,
    *,
    suite: Path,
    model: Path,
    items: list[dict[str, Any]],
    picks: list[str | None],
    render: str,
    name: str,
    harness: str | None = None,
    drop_rows: int = 0,
    chance: float | None = None,
) -> Path:
    """합성 eval_results — picks[i] = 문항 i 의 고른 글자(None = 추출 실패). 생성(render-7)이면 문항당 한 줄·extract 칸,
    우도(render-1·render-3)면 문항당 한 줄(순환 하나 — 관문 계산만 보는 합성)."""
    gen = render == "render-7"
    rows = []
    for i, (it, pk) in enumerate(zip(items, picks, strict=True)):
        exp = LETTERS[it["answer"]["choice_index"]]
        rows.append(
            {
                "problem_idx": i,
                "repeat": 0,
                "reward": 1.0 if pk == exp else 0.0,
                "item_id": it["id"],
                "native_id": it["id"],
                "task": it["task"],
                "prompt": "합성",
                "prompt_hash": "0" * 64,
                "chat_line": None,
                "gen_config": {
                    "temperature": 0 if gen else None,
                    "top_p": None,
                    "max_tokens": 2048 if gen else 0,
                    "seed": 0,
                },
                "condition": {"mode": "closed"},
                "model_output": [
                    {
                        "continuation": f"답: {pk}",
                        "sum_logits": None,
                        "num_tokens": 3,
                        "is_greedy": True,
                    }
                ],
                "expected_answer": exp,
                "extracted_answer": pk,
                "scoring_details": {
                    "judge": None,
                    "rotation": 0,
                    **(
                        {
                            "extract": {"path": "answer_line", "reason": "ok" if pk else "none"},
                            "truncated": False,
                        }
                        if gen
                        else {}
                    ),
                },
                "metadata": {"category": it["task"], "metric": "accuracy"},
            }  # fmt: skip
        )
    rows = rows[: len(rows) - drop_rows] if drop_rows else rows
    acc = sum(r["reward"] for r in rows) / len(rows)
    sc = {it_task: {"n": len(rows), "accuracy": acc, "accuracy_strict": acc, "ci_low": None, "ci_high": None}
          for it_task in sorted({r["task"] for r in rows})}  # fmt: skip
    bundle: dict[str, Any] = {
        "derivation_key": "k", "eval_suite_content_id": M.read_manifest(suite)["content_id"],
        "model_content_id": M.read_manifest(model)["content_id"],
        "harness_version": harness or ("eval-3" if gen else "eval-2"),
        "render": {"id": render, **({"thinking": {"mode": "off", "method": "template_kwarg", "value": "enable_thinking"}}
                                     if gen else {})},
        "seeds": [0], "scores": sc, "chance": 0.25 if chance is None else chance, "dropped_items": [],
    }  # fmt: skip
    if gen:
        bundle["extract_ref"] = "extract-2"
        bundle["gen_config"] = {"temperature": 0, "max_tokens": 2048, "seed": 0}
    meas = {"eval.ledger": {"unit": "문항", "in": len(items), "out": len(items), "dropped": {"beyond_limit": 0, "prompt_too_long": 0}},
            "eval.accuracy": acc}  # fmt: skip

    def write(p: Path) -> None:
        (p / "results.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
            encoding="utf-8",
        )
        (p / "bundle.json").write_text(
            json.dumps(bundle, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )
        (p / "eval_trace.jsonl").write_text("", encoding="utf-8")

    return FX.commit(
        out,
        tool="eval",
        name=name,
        type_="eval_results",
        params={
            "limit": None,
            "synthetic": name,
            "suite": FX.ref(out, suite),
            "model": FX.ref(out, model),
        },
        write=write,
        parents=[
            {"role": "suite", "content_id": bundle["eval_suite_content_id"]},
            {"role": "model", "content_id": bundle["model_content_id"]},
        ],  # fmt: skip
        measures=meas,
        command="evaluate",
    )
