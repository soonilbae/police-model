# SPDX-License-Identifier: Apache-2.0
"""채점 규칙(docs/tools/eval.md §3 ②~⑤·⑧) — 순수 파이썬. 엔진은 `Scorer`(이어쓰기 로그 확률)만 주입받는다.

- 렌더(tier 마다 하나 — eval.md §3 ②·§15): main(보기 문자 우도)은 `render-1` = `질문: {question}\\n` + 보기마다
  `{문자}. {보기}\\n` + `답:`, easy(정답 BPB)는 `render-2` = `질문: {question}\\n답:` (보기 목록 없음 — D2-0428 ②).
  닫힌 책·0-shot. 봉인 tier(final_aux·final_heldout)는 main 과 같은 채점이라 `render-1`.
- few-shot(eval.md §16, `fewshot.py`): 과제마다 예시 덩어리 글(`fewshot_prefix[task]`)이 시험 렌더 앞에 그대로 붙음 — 시험 렌더 함수는 그대로,
  BOS 접두는 전체 맨 앞 한 번. 닫힌 책(`fewshot_prefix = None`)은 바이트가 이 판 전과 같음.
- 보기 문자 우도(main): 보기마다 이어쓰기 `" " + 문자` 의 로그 확률 합(프롬프트 id + 이어쓰기 id 를 따로 인코딩해 이음).
  가장 큰 것(같으면 앞 자리)이 고른 답. 보기 순환: r = 0…k−1, 순환 r 의 j 번째 자리 = 원래 보기 (j − r) mod k
  (정답 자리 c → (c + r) mod k). results 한 줄 = (문항, 순환).
- 정답 BPB(easy): 이어쓰기 `" " + 정답 문자열` 의 음의 로그 확률 합 ÷ (ln 2 × 이어쓰기 UTF-8 바이트 수).
- 집계: 과제별 평균과 문항 단위 재표집 부트스트랩 95% 백분위 CI(반복 bootstrap_n, 시드 `random.Random(f"{ci_seed}:{과제}")`).
  main 문항 점수 = 맞힌 순환 비율(accuracy), 모든 순환에서 맞힘 = accuracy_strict. easy 과제 점수 = 문항 BPB 평균.
"""

from __future__ import annotations

import hashlib
import math
import random
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Protocol

RENDER_MAIN = "render-1"  # 보기 문자 우도(main·봉인 tier) — 바이트 불변(D2-0428 ② main 불변 시험)
RENDER_EASY = "render-2"  # 정답 BPB(easy) — 보기 목록 없음. 번호는 프롬프트 모양마다 하나, 한 번호의 뜻은 안 바꿈
HARNESS_VERSION = "eval-2"  # eval-1 → eval-2: easy 렌더 판 올림(D2-0428 ②)
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LN2 = math.log(2.0)


class Scorer(Protocol):
    def logprobs(
        self, requests: Sequence[tuple[list[int], list[int]]]
    ) -> list[tuple[float, int, bool]]:
        """(프롬프트 id, 이어쓰기 id) 마다 (이어쓰기 로그 확률 합, 이어쓰기 토큰 수, 모든 토큰이 argmax 인가)."""
        ...


def render_id(tier: str | None) -> str:
    """tier → 렌더 이름(easy = render-2, 그 밖 = render-1). bundle.json render.id·eval.render_matches_tier 가 같이 씀."""
    return RENDER_EASY if tier == "easy" else RENDER_MAIN


def render(question: str, options: Sequence[str]) -> str:
    """render-1(main) — 보기 목록 포함. 바이트 불변."""
    lines = [f"질문: {question}"] + [f"{LETTERS[i]}. {o}" for i, o in enumerate(options)]
    return "\n".join(lines) + "\n답:"


def render_easy(question: str) -> str:
    """render-2(easy) — 보기 목록 없음. 이어쓰기는 `" " + 정답 문자열`."""
    return f"질문: {question}\n답:"


def rotate(options: Sequence[Any], r: int) -> list[Any]:
    k = len(options)
    return [options[(j - r) % k] for j in range(k)]


def argmax_first(values: Sequence[float]) -> int:
    best = 0
    for i in range(1, len(values)):
        if values[i] > values[best]:
            best = i
    return best


def _row(
    item: dict[str, Any],
    idx: int,
    r: int,
    prompt: str,
    outs: list[dict[str, Any]],
    expected: str,
    extracted: str | None,
    reward: float,
    metric: str,
    ci_seed: int,
    condition: Mapping[str, Any] | None = None,
    chat_line: str | None = None,
) -> dict[str, Any]:
    return {
        "problem_idx": idx,
        "repeat": r,
        "reward": reward,
        "item_id": item["id"],
        "native_id": item.get("native_id") or item["id"],
        "task": item["task"],
        "prompt": prompt,
        "prompt_hash": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "chat_line": chat_line,
        "gen_config": {"temperature": None, "top_p": None, "max_tokens": 0, "seed": ci_seed},
        "condition": dict(condition) if condition is not None else {"mode": "closed"},
        "model_output": outs,
        "expected_answer": expected,
        "extracted_answer": extracted,
        "scoring_details": {"judge": None, "rotation": r},
        "metadata": {"category": item["task"], "metric": metric},
    }


def score(
    items: Sequence[dict[str, Any]],
    tier: str,
    scorer: Scorer,
    encode: Callable[[str], list[int]],
    *,
    ci_seed: int,
    prefix: Sequence[int] = (),
    fewshot_prefix: Mapping[str, str] | None = None,
    condition: Mapping[str, Any] | None = None,
    chat: Any = None,
) -> list[dict[str, Any]]:
    """문항(id 순) → results 줄((problem_idx, repeat) 순). tier easy = BPB, 그 밖 = 보기 문자 우도 + 순환.

    `fewshot_prefix` = 과제 → 예시 덩어리 글(few-shot 일 때만 — 없으면 닫힌 책), `condition` = results 줄의 condition 칸.
    `chat` = chatlik.ChatLik(render-3 — 채팅 틀 보기 우도, main 만): 있으면 프롬프트 = 틀 렌더, 이어쓰기 = 앞 공백 없는 보기 문자,
    줄 chat_line 칸이 차고 BOS 접두는 틀 글이 이미 가졌으면 다시 붙이지 않음. 없으면 render-1/2 — 바이트 그대로.
    """
    reqs: list[tuple[list[int], list[int]]] = []
    plan: list[
        tuple[int, int, str, list[str], str]
    ] = []  # (문항 idx, 순환, prompt, 이어쓰기들, 기대 답)
    for idx, it in enumerate(items):
        opts = [o["text"] for o in it["prompt"]["options"]]
        k = len(opts)
        c = int(it["answer"]["choice_index"])
        lead = "" if fewshot_prefix is None else fewshot_prefix[it["task"]]
        if tier == "easy":
            prompt = lead + render_easy(it["prompt"]["question"])
            conts = [" " + it["answer"]["text"]]
            plan.append((idx, 0, prompt, conts, it["answer"]["text"]))
        elif chat is not None:  # render-3(채팅 틀 보기 우도) — 이어쓰기 = 앞 공백 없는 보기 문자
            for r in range(k):
                prompt = chat.prompt(it["prompt"]["question"], rotate(opts, r))
                conts = [LETTERS[j] for j in range(k)]
                plan.append((idx, r, prompt, conts, LETTERS[(c + r) % k]))
        else:
            for r in range(k):
                prompt = lead + render(it["prompt"]["question"], rotate(opts, r))
                conts = [" " + LETTERS[j] for j in range(k)]
                plan.append((idx, r, prompt, conts, LETTERS[(c + r) % k]))
        for _i, _r, prompt, conts, _e in plan[-(1 if tier == "easy" else k) :]:
            # BOS 접두(checkpoint.json bos.prefix_ids — 프롬프트 머리에 한 번, D2-0418)
            p_ids = chat.ids(encode, prompt) if chat is not None else [*prefix, *encode(prompt)]
            reqs += [(p_ids, encode(cont)) for cont in conts]
    res = scorer.logprobs(reqs)
    line = chat.line() if chat is not None else None
    rows, pos = [], 0
    for idx, r, prompt, conts, expected in plan:
        got = res[pos : pos + len(conts)]
        pos += len(conts)
        outs = [
            {"continuation": c, "sum_logits": s, "num_tokens": n, "is_greedy": g}
            for c, (s, n, g) in zip(conts, got, strict=True)
        ]
        if tier == "easy":
            reward = bpb(outs[0]["sum_logits"], outs[0]["continuation"])
            rows.append(
                _row(
                    items[idx],
                    idx,
                    r,
                    prompt,
                    outs,
                    expected,
                    None,
                    reward,
                    "bpb",
                    ci_seed,
                    condition,
                )
            )
        else:
            pick = LETTERS[argmax_first([o["sum_logits"] for o in outs])]
            rows.append(
                _row(
                    items[idx],
                    idx,
                    r,
                    prompt,
                    outs,
                    expected,
                    pick,
                    1.0 if pick == expected else 0.0,
                    "accuracy",
                    ci_seed,
                    condition,
                    line,
                )
            )
    return rows


def too_long_ids(
    items: Sequence[dict[str, Any]],
    tier: str,
    encode: Callable[[str], list[int]],
    max_len: int,
    prefix: Sequence[int] = (),
    fewshot_prefix: Mapping[str, str] | None = None,
    chat: Any = None,
) -> set[str]:
    """렌더한 프롬프트(few-shot 이면 예시 덩어리 포함) + 이어쓰기 토큰 수가 max_len 을 넘는 순환이 하나라도 있는 문항 id
    (자르지 않고 뺌 — eval.md §3 ⑧·§16.3 6). `chat`(render-3)이면 틀 렌더 프롬프트·앞 공백 없는 보기 문자로 셈."""
    out: set[str] = set()
    for it in items:
        lead = "" if fewshot_prefix is None else fewshot_prefix[it["task"]]
        opts = [o["text"] for o in it["prompt"]["options"]]
        k = len(opts)
        if chat is not None and tier != "easy":
            q = it["prompt"]["question"]
            if any(
                len(chat.ids(encode, chat.prompt(q, rotate(opts, r)))) + len(encode(LETTERS[j]))
                > max_len
                for r in range(k)
                for j in range(k)
            ):
                out.add(it["id"])
            continue
        if tier == "easy":
            pairs = [(lead + render_easy(it["prompt"]["question"]), [" " + it["answer"]["text"]])]
        else:
            pairs = [
                (
                    lead + render(it["prompt"]["question"], rotate(opts, r)),
                    [" " + LETTERS[j] for j in range(k)],
                )
                for r in range(k)
            ]
        if any(
            len(prefix) + len(encode(p)) + len(encode(c)) > max_len for p, cs in pairs for c in cs
        ):
            out.add(it["id"])
    return out


def bpb(sum_logits: float, continuation: str) -> float:
    return -sum_logits / (LN2 * len(continuation.encode("utf-8")))


def bootstrap_ci(values: Sequence[float], n: int, seed: str) -> tuple[float | None, float | None]:
    if not values:
        return None, None
    rng = random.Random(seed)
    m = len(values)
    means = sorted(math.fsum(rng.choices(values, k=m)) / m for _ in range(n))
    return means[int(0.025 * (n - 1))], means[int(round(0.975 * (n - 1)))]


def aggregate(
    rows: Sequence[dict[str, Any]],
    items: Sequence[dict[str, Any]],
    tier: str,
    *,
    bootstrap_n: int,
    ci_seed: int,
) -> dict[str, Any]:
    """results 줄 → {scores{과제}, chance, overall, by_task(노출 표지별 포함)} — bundle·measures·rescore 가 같이 씀."""
    per_item: dict[int, list[float]] = {}
    for row in rows:
        per_item.setdefault(row["problem_idx"], []).append(float(row["reward"]))
    by_task: dict[str, list[int]] = {}
    for idx in sorted(per_item):
        by_task.setdefault(items[idx]["task"], []).append(idx)
    easy = tier == "easy"

    def item_score(idx: int) -> float:
        v = per_item[idx]
        return sum(v) / len(v)

    def block(idxs: list[int], seed: str) -> dict[str, Any]:
        vals = [item_score(i) for i in idxs]
        lo, hi = bootstrap_ci(vals, bootstrap_n, seed)
        mean = sum(vals) / len(vals) if vals else None
        if easy:
            return {"n": len(idxs), "bpb": mean, "ci_low": lo, "ci_high": hi}
        strict = [1.0 if all(x == 1.0 for x in per_item[i]) else 0.0 for i in idxs]
        return {
            "n": len(idxs),
            "accuracy": mean,
            "accuracy_strict": sum(strict) / len(strict) if strict else None,
            "ci_low": lo,
            "ci_high": hi,
        }

    scores = {t: block(ix, f"{ci_seed}:{t}") for t, ix in sorted(by_task.items())}
    overall = block(sorted(per_item), f"{ci_seed}:__all__")
    detail: dict[str, Any] = {}
    for t, ix in sorted(by_task.items()):
        groups: dict[str, list[int]] = {}
        for i in ix:
            groups.setdefault(str((items[i].get("exposure") or {}).get("source_text")), []).append(
                i
            )
        detail[t] = {
            **scores[t],
            "by_exposure": {g: block(gi, f"{ci_seed}:{t}:{g}") for g, gi in sorted(groups.items())},
        }
    chance = None
    if not easy and per_item:
        ks = [1.0 / len(items[i]["prompt"]["options"]) for i in sorted(per_item)]
        chance = sum(ks) / len(ks)
    return {"scores": scores, "chance": chance, "overall": overall, "by_task": detail}


def rescore_rows(rows: Sequence[dict[str, Any]]) -> list[str]:
    """eval.rescore 의 줄 단위 몫 — sum_logits 로 고른 답·reward 를 다시 계산해 줄과 같음."""
    probs = []
    for row in rows:
        outs = row["model_output"]
        if row["metadata"]["metric"] == "bpb":
            want = bpb(outs[0]["sum_logits"], outs[0]["continuation"])
            if want != row["reward"]:
                probs.append(
                    f"eval.rescore: {row['item_id']} BPB {row['reward']} ≠ 다시 계산 {want}"
                )
        else:
            pick = LETTERS[argmax_first([o["sum_logits"] for o in outs])]
            if (
                pick != row["extracted_answer"]
                or (1.0 if pick == row["expected_answer"] else 0.0) != row["reward"]
            ):
                probs.append(
                    f"eval.rescore: {row['item_id']} 순환 {row['repeat']} 의 고른 답·reward 가 sum_logits 와 맞지 않음"
                )
        if len(probs) >= 3:
            break
    return probs
