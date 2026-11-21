# vendored from: packages/pmodel-train/src/pmodel_train/probescore.py
# sha256: 0b61543ed43c9bbcbca3038f51c36aaf33994b51682f71f6c855b5e4930dc81d
# SPDX-License-Identifier: Apache-2.0
"""망각 문항 순전파 채점 — 공용 학습 엔진 사본(tr-2, docs/tools/sft.md §11 ⑨·§8.1 ③·§17). 원본 = tools/cpt/src/pmodel_cpt/engines/watch.py 의
`Watcher._score`(cpt.md §15.8 — 구현 회차 C5)를 읽어 함수 하나로 옮김(cpt 소스 불변 — 판정·경보·결과 파일은 도구 몫이라 옮기지 않음).

채점 = eval 의 보기 문자 우도와 같은 계산: 묶음 계획(forget.build_batches — 도구 프로세스가 미리 짜서 파일로 넘김)의 순전파 줄을 오른쪽 채움으로
돌려 프롬프트 줄은 마지막 위치 분포에서 보기 토큰 값을, 전체 줄은 이어쓰기 토큰 로그 확률 합을 읽는다(eval engines/hf.HFScorer.logprobs 와 같은 순서).
순전파는 학습과 같은 뿌리 모듈·같은 자료형(한 장 = autocast bf16, 분할 = FSDP 혼합 정밀)으로, **캐시를 끈** 호출(lossfn._forward_kw)이다.
분할이면 묶음을 순위마다 나눠 돌리고(모든 순위가 같은 횟수 — 모자란 순위는 버리는 순전파) 결과를 모음. torch 는 함수 안에서만 import 한다.
"""

from __future__ import annotations

from typing import Any

from .forget import lps_of_requests


def score(
    root: Any,
    model: Any,
    plan: dict[str, Any],
    tokens_path: str,
    n_opts: list[int],
    *,
    dev: Any,
    autocast: bool,
    rank: int = 0,
    world: int = 1,
    sharded: bool = False,
) -> list[list[float]]:
    """모든 순위가 부름. plan = build_batches 의 rows·batches·req_line·req_opt + n_tokens · tokens_path = 이은 토큰 int32 파일 ·
    n_opts = 줄마다 보기 수. root = 학습 뿌리(make_lm 의 감싼 모듈이면 logits=True 경로). 반환 = 줄마다 보기 로그 확률(모든 순위에 같은 값)."""
    import inspect  # noqa: PLC0415

    import torch  # noqa: PLC0415

    from .lossfn import _forward_kw  # noqa: PLC0415

    rows, batches = plan["rows"], plan["batches"]
    n_tok = int(plan["n_tokens"])
    toks = torch.from_file(tokens_path, shared=False, size=n_tok, dtype=torch.int32)
    wrapped = root is not model
    keep_logits = "logits_to_keep" in inspect.signature(model.forward).parameters
    mine = batches[rank::world]
    n_iter = -(-len(batches) // world)
    out: dict[int, float] = {}
    was = root.training
    root.eval()
    try:
        with torch.no_grad():
            for i in range(n_iter):
                real = i < len(mine)
                bt = mine[i] if real else (mine[0] if mine else batches[0])
                chunk = [rows[r] for r in bt]
                width = max(int(r[1]) for r in chunk)
                x = torch.zeros((len(chunk), width), dtype=torch.long)
                for j, r in enumerate(chunk):
                    off, ln = int(r[0]), int(r[1])
                    x[j, :ln] = toks[off : off + ln].to(torch.long)
                start = min(int(r[2]) - 1 for r in chunk) if keep_logits else 0
                keep = torch.arange(start, width, device=dev) if keep_logits else None
                with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=autocast):
                    if wrapped:
                        logits = root(x.to(dev), keep=keep, logits=True)
                    else:
                        kw = _forward_kw(x.to(dev), None)
                        if keep is not None:
                            kw["logits_to_keep"] = keep
                        logits = root(**kw).logits
                if not real:
                    continue
                logits = logits.float()
                pr = [(j, r) for j, r in enumerate(chunk) if r[3] is not None]
                if pr:
                    ri = torch.tensor([j for j, _ in pr], device=dev)
                    last = torch.tensor([int(r[1]) - 1 - start for _, r in pr], device=dev)
                    lp = torch.log_softmax(logits[ri, last], dim=-1)
                    pick = [(k, t) for k, (_, r) in enumerate(pr) for t in r[3]]
                    vals = lp[
                        torch.tensor([k for k, _ in pick], device=dev),
                        torch.tensor([t for _, t in pick], device=dev),
                    ].tolist()
                    n = 0
                    for _k, (_, r) in enumerate(pr):
                        for q in r[4]:
                            out[int(q)] = float(vals[n])
                            n += 1
                for j, r in enumerate(chunk):
                    if r[3] is not None:
                        continue
                    pl, ln = int(r[2]), int(r[1])
                    c = x[j, pl:ln].to(dev)
                    pos = torch.arange(pl - 1 - start, ln - 1 - start, device=dev)
                    rr = torch.log_softmax(logits[j, pos], dim=-1)
                    out[int(r[4][0])] = float(rr.gather(-1, c[:, None]).sum())
    finally:
        root.train(was)
    if sharded:
        import torch.distributed as dist  # noqa: PLC0415

        got: list[Any] = [None] * world
        dist.all_gather_object(got, out)
        for g in got:
            out.update(g)
    vals = [out[q] for q in range(len(plan["req_line"]))]
    return lps_of_requests(len(n_opts), plan["req_line"], plan["req_opt"], vals, n_opts)
