# SPDX-License-Identifier: Apache-2.0
"""test_hf_batching.py 가 train-hf 파이썬으로 따로 돌리는 GPU 시험(합성 작은 모델 — 평가 문항 없음).

인자: <도구 src 경로> <임시 디렉터리>. 종료 코드 77 = GPU 없음(시험이 건너뜀), 0 = 통과, 그 밖 = 실패(AssertionError 등).
옛 알고리즘(요청마다 프롬프트+이어쓰기 전체를 BATCH_V1 개씩 오른쪽 채움 순전파 + 전 위치 log_softmax, 이 판 전 master 의
`HFScorer.logprobs`)을 그대로 이 파일에 얼려 두고 새 구현과 견준다.
"""

from __future__ import annotations

import os
import random
import sys

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

REL_TOL = 1e-5  # 상대 허용오차(docs: 배치 모양 바뀜에 따른 fp32 마지막 자리 차이만 허용)


def reference_logprobs(scorer, requests, batch):
    """이 판 전 master hf.py 의 logprobs 본문 그대로(얼린 사본)."""
    import torch  # noqa: PLC0415 — torch 는 함수 안에서만

    out = []
    for b in range(0, len(requests), batch):
        chunk = requests[b : b + batch]
        seqs = [p + c for p, c in chunk]
        width = max(len(s) for s in seqs)
        x = torch.zeros((len(seqs), width), dtype=torch.long)
        for i, s in enumerate(seqs):
            x[i, : len(s)] = torch.tensor(s, dtype=torch.long)
        with torch.no_grad():
            logits = scorer.model(input_ids=x.to(scorer.dev)).logits.float()
            lp = torch.log_softmax(logits, dim=-1)
        for i, (p, c) in enumerate(chunk):
            pos = torch.arange(len(p) - 1, len(p) + len(c) - 1, device=scorer.dev)
            tgt = torch.tensor(c, dtype=torch.long, device=scorer.dev)
            rows = lp[i, pos]
            total = float(rows.gather(-1, tgt[:, None]).sum())
            greedy = bool((rows.argmax(-1) == tgt).all())
            out.append((total, len(c), greedy))
    return out


def make_requests(vocab: int, seed: int):
    rng = random.Random(seed)

    def ids(n):
        return [rng.randrange(10, vocab) for _ in range(n)]

    reqs = []
    for _ in range(14):  # main 꼴 — 한 프롬프트 + 한 토큰 이어쓰기 4개(길이 제각각)
        p = ids(rng.randrange(5, 60))
        reqs += [(p, [t]) for t in ids(4)]
    for _ in range(10):  # easy 꼴 — 여러 토큰 이어쓰기
        reqs.append((ids(rng.randrange(5, 40)), ids(rng.randrange(1, 12))))
    reqs.append((ids(7), []))  # 빈 이어쓰기(옛 구현: 합 0·토큰 0·greedy True)
    reqs.append((ids(9), ids(1)))  # 프롬프트 하나에 한 토큰 하나
    shared = ids(11)
    reqs += [
        (shared, [5]),
        (shared, [6, 7]),
        (shared, [8]),
    ]  # 같은 프롬프트에 한 토큰·여러 토큰 섞임
    rng.shuffle(reqs)  # 같은 프롬프트가 요청 순서에서 떨어져 있어도 합침
    return reqs


def main() -> int:
    src, tmp = sys.argv[1], sys.argv[2]
    sys.path.insert(0, src)
    import torch  # noqa: PLC0415 — torch 는 함수 안에서만

    if not torch.cuda.is_available():
        return 77
    import transformers  # noqa: PLC0415 — 같음
    from pmodel_eval.engines import hf  # noqa: PLC0415, I001 — sys.path 삽입 뒤라야 import 됨

    vocab = 700
    torch.manual_seed(0)
    cfg = transformers.LlamaConfig(
        vocab_size=vocab,
        hidden_size=64,
        intermediate_size=128,
        num_hidden_layers=2,
        num_attention_heads=4,
        num_key_value_heads=2,
        max_position_embeddings=512,
    )
    transformers.AutoModelForCausalLM.from_config(cfg).save_pretrained(tmp)

    scorer = hf.HFScorer(__import__("pathlib").Path(tmp), seed=0, deterministic=True)
    reqs = make_requests(vocab, 3)
    ref = reference_logprobs(scorer, reqs, hf.BATCH_V1)
    new = scorer.logprobs(reqs)

    assert len(new) == len(reqs)
    # 같은 모델·같은 결정 조건에서 두 번 → 바이트 같음
    assert scorer.logprobs(reqs) == new, "새 구현이 두 번 돌려 다름"
    worst = 0.0
    for q, ((_p, c), r, n) in enumerate(zip(reqs, ref, new, strict=True)):
        assert n[1] == r[1] == len(c), (q, n, r)  # 토큰 수
        assert n[2] == r[2], (q, "greedy", n, r)
        denom = max(abs(r[0]), 1e-12)
        worst = max(worst, abs(n[0] - r[0]) / denom if r[0] != 0.0 else abs(n[0]))
    assert worst <= REL_TOL, f"상대 차이 {worst:.3e} > {REL_TOL}"
    # 고른 답이 안 바뀜: 같은 프롬프트의 한 토큰 이어쓰기들에서 최댓값 자리(같으면 앞 자리)
    by_prompt: dict[tuple[int, ...], list[int]] = {}
    for q, (p, c) in enumerate(reqs):
        if len(c) == 1:
            by_prompt.setdefault(tuple(p), []).append(q)

    def pick(res, qs):
        best = qs[0]
        for q in qs[1:]:
            if res[q][0] > res[best][0]:
                best = q
        return best

    flips = sum(pick(ref, qs) != pick(new, qs) for qs in by_prompt.values() if len(qs) > 1)
    assert flips == 0, f"고른 답이 바뀐 프롬프트 {flips}"
    # 요청 순서를 바꿔도 같은 요청은 (허용오차 안) 같은 값 — 결과가 요청 번호에 묶여 있음
    perm = list(range(len(reqs)))
    random.Random(9).shuffle(perm)
    again = scorer.logprobs([reqs[i] for i in perm])
    for j, i in enumerate(perm):
        assert again[j][1] == new[i][1] and again[j][2] == new[i][2]
        assert abs(again[j][0] - new[i][0]) <= REL_TOL * max(abs(new[i][0]), 1e-12) + 1e-12
    # logits_to_keep 를 못 받는 모델 길(전 위치 logits)도 같은 값 — 다른 모양이라 허용오차 안
    assert scorer.keep_logits is True
    scorer.keep_logits = False
    full = scorer.logprobs(reqs)
    scorer.keep_logits = True
    for a, b in zip(full, new, strict=True):
        assert a[1] == b[1] and a[2] == b[2]
        assert abs(a[0] - b[0]) <= REL_TOL * max(abs(b[0]), 1e-12) + 1e-12
    sys.stdout.write(f"ok worst_rel={worst:.3e} requests={len(reqs)}" + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
