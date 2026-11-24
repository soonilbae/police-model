# SPDX-License-Identifier: Apache-2.0
"""생성 채점 vLLM 감싸개의 채팅 틀 턴 끝 멈춤 토큰(eval.md §40 — 2026-11-24 Gemma-4-12B-it 「thought」 꼬리 추출 실패).

- turn_end_stop: [user, assistant(탐침)] 렌더에서 탐침 뒤 첫 특수 토큰 — eos 와 다를 때만 더함(Gemma-4 꼴), 같으면 없음(Qwen 지시 꼴)
- 작업 프로세스 요청 인자: 더한 것이 없으면 이 판 전과 글자 같은 인자(stop_token_ids 칸 자체가 없음)
- 부르는 쪽 결정 조건: 더했을 때만 turn_end_stop 칸, 옛 작업 프로세스 답(turn_end 없음)·eos 와 같음이면 옛 칸 그대로
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from pmodel_eval.engines import vllmgen as V  # noqa: E402, N812

# ─── 합성 틀·토크나이저(실제 체크포인트 대조는 eval.md §40 의 CPU 확인 ㉠) ───

GEMMA_SPECIAL = {
    1: "<eos>",
    2: "<bos>",
    100: "<|channel>",
    101: "<channel|>",
    105: "<|turn>",
    106: "<turn|>",
}
QWEN_SPECIAL = {151643: "<|endoftext|>", 151644: "<|im_start|>", 151645: "<|im_end|>"}


def _encoder(special: dict[int, str]):
    by_text = {v: k for k, v in special.items()}

    def enc(text: str) -> list[int]:
        out: list[int] = []
        i = 0
        while i < len(text):
            for s, k in by_text.items():
                if text.startswith(s, i):
                    out.append(k)
                    i += len(s)
                    break
            else:
                out.append(1000 + ord(text[i]))  # 보통 글자 — 특수 토큰 아님
                i += 1
        return out

    return enc


def _gemma_render(msgs):
    out = "<bos>"
    for m in msgs:
        role = "model" if m["role"] == "assistant" else m["role"]
        out += f"<|turn>{role}\n{m['content']}<turn|>\n"
    return out


def _qwen_render(msgs):
    return "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in msgs)


def test_gemma_like_turn_end_added():
    rec = V.turn_end_stop(_gemma_render, _encoder(GEMMA_SPECIAL), GEMMA_SPECIAL, 1)
    assert rec == {"token": "<turn|>", "id": 106, "stop_ids": [106], "reason": "added"}


def test_qwen_instruct_like_same_as_eos_adds_nothing():
    rec = V.turn_end_stop(_qwen_render, _encoder(QWEN_SPECIAL), QWEN_SPECIAL, 151645)
    assert rec["stop_ids"] == [] and rec["reason"] == "same_as_eos" and rec["id"] == 151645


def test_eos_differs_from_turn_end_adds_turn_end():
    """토크나이저 eos 가 문서 끝(<|endoftext|>)이고 틀 턴 끝이 <|im_end|> 인 체크포인트(기반 토크나이저 꼴)도 같은 규칙으로 더함."""
    rec = V.turn_end_stop(_qwen_render, _encoder(QWEN_SPECIAL), QWEN_SPECIAL, 151643)
    assert rec["stop_ids"] == [151645] and rec["token"] == "<|im_end|>"


def test_template_failures_add_nothing():
    def boom(_msgs):
        raise ValueError("assistant 없음")

    rec = V.turn_end_stop(boom, _encoder(GEMMA_SPECIAL), GEMMA_SPECIAL, 1)
    assert rec["stop_ids"] == [] and rec["reason"] == "render_failed: ValueError"
    rec = V.turn_end_stop(lambda m: "<bos>빈 틀", _encoder(GEMMA_SPECIAL), GEMMA_SPECIAL, 1)
    assert rec["stop_ids"] == [] and rec["reason"] == "probe_missing"
    rec = V.turn_end_stop(lambda m: m[-1]["content"], _encoder(GEMMA_SPECIAL), GEMMA_SPECIAL, 1)
    assert rec["stop_ids"] == [] and rec["reason"] == "nothing_after_turn"
    # 탐침 뒤가 보통 글자(특수 토큰 아님) — 멈춤으로 쓰지 않음
    rec = V.turn_end_stop(
        lambda m: m[-1]["content"] + "\n끝", _encoder(GEMMA_SPECIAL), GEMMA_SPECIAL, 1
    )
    assert rec["stop_ids"] == [] and rec["reason"] == "not_special"


# ─── 작업 프로세스 요청 인자 ───

#: 이 판 전 _Worker.generate 의 SamplingParams 인자(글자 그대로 — 더한 것이 없으면 이것과 같아야 끝난 Qwen 산출의 생성 요청이 같음)
OLD_KW = {"temperature": 0.0, "top_p": 1.0, "max_tokens": 2048, "seed": 0, "n": 1}


def _worker(stop_ids: list[int]):
    w = V._Worker.__new__(V._Worker)
    w.max_new, w.seed = 2048, 0
    w.turn_end = {"token": None, "id": None, "stop_ids": stop_ids, "reason": None}
    return w


def test_sampling_kwargs_unchanged_without_turn_end():
    assert _worker([]).sampling_kwargs() == OLD_KW


def test_sampling_kwargs_with_turn_end():
    assert _worker([106]).sampling_kwargs() == {**OLD_KW, "stop_token_ids": [106]}


def test_generate_passes_kwargs(monkeypatch):
    got: dict = {}

    class _Out:
        def __init__(self):
            self.text, self.token_ids, self.finish_reason = "답: A", [1, 2, 106], "stop"

    class _Req:
        outputs = [_Out()]

    class _Llm:
        def generate(self, reqs, sp, use_tqdm):
            return [_Req() for _ in reqs]

    w = _worker([106])
    w.SamplingParams = lambda **kw: got.update(kw) or kw
    w.llm = _Llm()
    monkeypatch.setattr(w, "ids", lambda p: [5], raising=False)
    out = w.generate(["p"])
    assert got["stop_token_ids"] == [106]
    assert out == [{"text": "답: A", "n_tokens": 3, "truncated": False}]


# ─── 부르는 쪽 결정 조건 칸(가짜 작업 프로세스) ───


def _gen(monkeypatch, tmp_path, kind: str):
    log = tmp_path / f"launch-{kind}.txt"
    worker = str(HERE / "fake_vllm_worker.py")
    monkeypatch.setattr(V, "worker_command", lambda: [sys.executable, worker, kind, str(log)])
    return V.VllmGenerator(
        model_dir=tmp_path,
        tokenizer_dir=tmp_path,
        template_kwargs={},
        bos_prefix=[],
        batch=4,
        seed=0,
        max_tokens=8,
        mode="current",
    )


OLD_FIELDS = {
    "engine", "temperature", "seed", "batch", "tensor_parallel", "prefix_caching",
    "batch_invariant", "ok", "scope",
}  # fmt: skip


def test_determinism_records_added_turn_end(monkeypatch, tmp_path):
    eng = _gen(monkeypatch, tmp_path, "turnend")
    try:
        assert eng.determinism["turn_end_stop"] == {"token": "<turn|>", "id": 106}
        assert set(eng.determinism) == OLD_FIELDS | {"turn_end_stop"}
    finally:
        eng.close()


def test_determinism_unchanged_when_nothing_added(monkeypatch, tmp_path):
    for kind in ("turneos", "ok"):  # eos 와 같음 · 옛 작업 프로세스 답(turn_end 칸 없음)
        eng = _gen(monkeypatch, tmp_path, kind)
        try:
            assert set(eng.determinism) == OLD_FIELDS, kind
        finally:
            eng.close()
