# vendored from: packages/pmodel-train/src/pmodel_train/forget.py
# sha256: 199891ef540731d965f444ede7f837c4f21b0bc8d6fb4a85cb8f63bffb0ffbd4
# SPDX-License-Identifier: Apache-2.0
"""망각 문항 채점의 순수 계산 — 공용 학습 엔진 사본(tr-2, docs/tools/sft.md §11 ⑨·§17). 원본 = tools/cpt/src/pmodel_cpt/forget.py
(cpt.md §15.8·§15.8a·§15.9 ⑤b — 구현 회차 C5)를 읽어 옮기고 `read_probe`(도구 runtime 의 샤드 읽기에 기댐 — 도구가 둠)만 뺐다. cpt 소스 불변.
이 파일의 식·문구는 cpt 사본과 같다(시험이 두 결과를 대조 — 두 도구의 같은 채점).
tr-8(cpt.md §15.38): 점검 ⑤b 두 겹 — (ⅰ) check_5b(eval 동형 채점 대 기준 점수 · 문턱 그대로) · (ⅱ) check_5b_train(학습 경로 채점 건전성).

--- 원본 머리글 ---

받는 재료 = eval 의 망각 문항(forgetting_probe — types.toml): 줄 = (문항, 순환) `{id, part, bench, subset, item_id, group_id, rotation, prompt_ids,
option_ids, gold, ref_logprobs}` · probe.json `{benches, excluded_benches, tokenizer_line, render, init, batch, items}`. **이 도구는 렌더하지 않는다** —
`prompt_ids` 뒤 `option_ids[j]` 의 로그 확률 합만 엔진(engines/probescore)이 세고, 여기서 점수·경보를 낸다(eval.md §30 「cpt C5 에 넘기는 것」):

  고른 보기 = 로그 확률 합이 가장 큰 자리(같으면 앞 자리 — eval scoring.argmax_first) → 문항 점수 = 맞힌 순환 비율 → 벤치 정확도 = 문항 평균
  → 경보 평균 = part = forgetting_watch · in_alarm_avg = true 벤치 정확도의 단순 평균(eval probe.baseline 의 forgetting_watch_avg 와 같은 식)
  → 개발 기출 = part = domain_watch 줄(벤치가 여럿이면 문항을 모두 모아 평균), 짝 비교의 재표집 단위 = group_id.

배치 구성(점검 ⑤b — eval 과 같은 합산 순서): 줄 id 순으로 `batch.chunk_lines` 줄씩 한 묶음 → 묶음 안 요청(줄마다 보기 순) → 순전파 줄
(한 토큰 이어쓰기는 같은 프롬프트끼리 한 줄) → (줄 길이, 첫 요청 번호) 순 → `batch.rows_per_batch` 줄씩 오른쪽 채움. `plan_rows` 는 eval
`engines/hf.plan_rows` 의 사본이고(도구끼리 import 하지 않음 — 시험이 두 결과를 대조), `tokenizer_line_problems`·`vocab_problems` 도 eval
probeflow·probe 의 같은 식을 옮겨 둔 것이다.

재표집(설계 범위 — §15.8 「반복 1,000 · seed 고정」): 표준 라이브러리 `random.Random(씨앗)` 의 `choices` · 씨앗 = sha256(「cpt-watch-1|<경보 종류>|<토큰>」)
앞 8바이트 · 구간 = eval stats `ci-1` 과 같은 꼴(정렬한 재표본 값의 아래·위 k 번째, k = ⌊(α/2)(B+1)⌋ — 양 꼬리 수가 같음).
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

PART_FORGET = "forgetting_watch"
PART_DOMAIN = "domain_watch"
PARTS = (PART_FORGET, PART_DOMAIN)
LINE_KEYS = (
    "id",
    "part",
    "bench",
    "subset",
    "item_id",
    "group_id",
    "rotation",
    "prompt_ids",
    "option_ids",
    "gold",
    "ref_logprobs",
)
DOC_KEYS = ("benches", "excluded_benches", "tokenizer_line", "render", "init", "batch", "items")
BENCH_KEYS = ("name", "part", "subset_rule", "items", "in_alarm_avg", "qc_ref")
#: 배치 구성 칸 가운데 이 도구가 따르는 것(eval probeflow.batch_doc — 엔진 hf · 한 토큰 이어쓰기 합침). 다른 꼴이면 받지 않음
BATCH_ENGINE = "hf"
#: 재표집 반복(§15.8 설계 범위) · 구간 수준(일반 경보 — §15.8 「95% 구간」 고정)
BOOT_REPS = 1000
FORGET_CI_LEVEL = 0.95
#: 점검 ⑤b 통과 조건(§15.9 표 — 정답 판정 일치율 · 평균 차 %p) · 동점으로 세는 우도 차
AGREE_MIN = 0.99
AVG_DIFF_MAX_PP = 0.2
TIE_EPS = 1e-6
#: 사람에게 보이는 부분 이름
PART_KO = {PART_FORGET: "일반 능력 감시", PART_DOMAIN: "개발 기출 감시"}
#: 재표집 씨앗 이름표(판을 바꾸면 이름도)
SEED_TAG = "cpt-watch-1"


# ══════════════════════════ 읽기 · 꼴 ══════════════════════════


def _int_list(v: Any) -> bool:
    return (
        isinstance(v, list)
        and bool(v)
        and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in v)
    )


def shape_problems(doc: Any, lines: Sequence[Any]) -> list[str]:
    """받는 쪽이 쓰는 칸의 꼴(types forgetting_probe 의 probe.shape 가운데 이 도구가 기대는 것 — 생산자 검사를 믿되 받는 쪽 전제는 다시 봄)."""
    probs: list[str] = []
    if not isinstance(doc, dict) or set(doc) != set(DOC_KEYS):
        return [f"probe.json 키가 {list(DOC_KEYS)} 와 다름"]
    benches = doc.get("benches")
    if not isinstance(benches, list) or any(
        not isinstance(b, dict) or set(b) != set(BENCH_KEYS) for b in benches
    ):
        return [f"probe.json benches 원소 키가 {list(BENCH_KEYS)} 와 다름"]
    names = [b["name"] for b in benches]
    if len(set(names)) != len(names):
        probs.append("probe.json benches 의 이름이 겹침(이 도구는 벤치 이름으로 묶음)")
    if not lines:
        return [*probs, "망각 문항 줄이 없음"]
    ids = []
    for ln in lines:
        if not isinstance(ln, dict) or set(ln) != set(LINE_KEYS):
            return [*probs, f"줄 키가 {list(LINE_KEYS)} 와 다름"]
        k = ln["option_ids"]
        bad = None
        if ln["part"] not in PARTS:
            bad = f"part {ln['part']!r} 가 닫힌 값 밖"
        elif not _int_list(ln["prompt_ids"]):
            bad = "prompt_ids 가 비지 않은 0 이상 정수 목록이 아님"
        elif not (isinstance(k, list) and len(k) >= 2 and all(_int_list(o) for o in k)):
            bad = "option_ids 가 둘 이상이고 원소마다 비지 않은 정수 목록이 아님"
        elif not (
            isinstance(ln["gold"], int)
            and not isinstance(ln["gold"], bool)
            and 0 <= ln["gold"] < len(k)
        ):
            bad = "0 ≤ gold < 보기 수 가 아님"
        elif not (
            isinstance(ln["ref_logprobs"], list)
            and len(ln["ref_logprobs"]) == len(k)
            and all(
                isinstance(x, (int, float))
                and not isinstance(x, bool)
                and x == x
                and abs(x) != float("inf")
                for x in ln["ref_logprobs"]
            )
        ):
            bad = "ref_logprobs 길이가 보기 수와 다르거나 유한한 수가 아님"
        if bad:
            return [*probs, f"{ln.get('id')}: {bad}"]
        ids.append(str(ln["id"]))
    if len(set(ids)) != len(ids) or ids != sorted(ids):
        probs.append("줄 id 가 겹치거나 코드포인트 오름차순이 아님(배치 구성이 id 순을 전제)")
    have = {(b["name"], b["part"]) for b in benches}
    miss = sorted({(ln["bench"], ln["part"]) for ln in lines} - have)
    if miss:
        probs.append(f"줄의 (bench, part) {miss[:3]} 가 probe.json benches 에 없음")
    if doc.get("items") != len(lines):
        probs.append(f"probe.json items {doc.get('items')} ≠ 줄 수 {len(lines)}")
    return probs


def batch_of(doc: Mapping[str, Any]) -> tuple[dict[str, int] | None, list[str]]:
    """probe.json.batch → (rows_per_batch·chunk_lines, 문제). 이 도구가 따를 수 있는 꼴(엔진 hf · 한 토큰 이어쓰기 합침)만 받음."""
    b = doc.get("batch")
    if not isinstance(b, dict):
        return None, ["probe.json batch 가 객체가 아님"]
    probs = []
    if b.get("engine") != BATCH_ENGINE:
        probs.append(f"batch.engine = {b.get('engine')!r} — 이 도구는 hf 의 배치 구성만 따름")
    if b.get("single_token_merge") is not True:
        probs.append(
            "batch.single_token_merge 가 true 가 아님 — 이 도구는 한 토큰 이어쓰기를 합치는 구성만 따름"
        )
    out = {}
    for k in ("rows_per_batch", "chunk_lines"):
        v = b.get(k)
        if not (isinstance(v, int) and not isinstance(v, bool) and v >= 1):
            probs.append(f"batch.{k} = {v!r} 가 1 이상 정수가 아님")
        else:
            out[k] = v
    return (out if not probs else None), probs


def vocab_problems(lines: Sequence[Mapping[str, Any]], vocab_size: int) -> list[str]:
    """eval probe.vocab_problems 의 사본 — 모든 토큰 id < 어휘 크기."""
    for ln in lines:
        ids = list(ln["prompt_ids"]) + [x for o in ln["option_ids"] for x in o]
        top = max(ids) if ids else -1
        if top >= vocab_size:
            return [
                f"probe.tokenizer_line_matches: {ln['id']} 의 토큰 id {top} ≥ 토크나이저 어휘 크기 {vocab_size}"
            ]
    return []


def vocab_size_of(model_dir: Path) -> int:
    """eval probeflow._vocab_size 와 같은 식 — 체크포인트 tokenizer/tokenizer.json 의 어휘 크기(더한 토큰 포함)."""
    from tokenizers import Tokenizer  # noqa: PLC0415 — 가벼운 의존(공통 §A8)

    return int(
        Tokenizer.from_file(str(model_dir / "tokenizer" / "tokenizer.json")).get_vocab_size(
            with_added_tokens=True
        )
    )


def tokenizer_line_problems(
    doc: Any,
    lines: Sequence[Mapping[str, Any]],
    art_m: Mapping[str, Any] | None,
    model_dir: Path,
    model_m: Mapping[str, Any],
) -> list[str]:
    """probe.tokenizer_line_matches(소비자 requires) — eval probeflow.tokenizer_line_problems 의 사본(같은 식 · 같은 문구):
    probe.json.tokenizer_line = 산출 manifest tokenizer_line = 받는 체크포인트 manifest tokenizer_line, probe.json.init = 체크포인트 content_id,
    모든 토큰 id < 그 토크나이저 어휘 크기."""
    tag = "probe.tokenizer_line_matches"
    want = model_m.get("tokenizer_line")
    got = doc.get("tokenizer_line") if isinstance(doc, dict) else None
    probs = []
    if got != want or (art_m is not None and art_m.get("tokenizer_line") != want):
        probs.append(
            f"{tag}: 망각 문항의 토크나이저 계보 {str(got)[:20]}…(manifest {str((art_m or {}).get('tokenizer_line'))[:20]}…)가 "
            f"체크포인트 {str(want)[:20]}… 와 다름 — 다른 토크나이저로 렌더한 문항은 받지 않음"
        )
    if isinstance(doc, dict) and doc.get("init") != model_m.get("content_id"):
        probs.append(f"{tag}: probe.json.init 이 체크포인트 content_id 와 다름")
    try:
        probs += vocab_problems(lines, vocab_size_of(model_dir))
    except (ImportError, OSError, ValueError) as e:
        probs.append(f"{tag}: 체크포인트 토크나이저 어휘 크기를 읽지 못함 — {e}")
    return probs


# ══════════════════════════ 배치 구성(eval 사본) ══════════════════════════


@dataclass(frozen=True)
class Row:
    """eval engines/hf.Row 의 사본 — `targets` 가 있으면 프롬프트 줄(요청 index[k] 의 한 토큰 이어쓰기 = targets[k]), 없으면 전체 줄."""

    seq: list[int]
    prompt_len: int
    index: list[int]
    targets: list[int] | None


def plan_rows(requests: Sequence[tuple[list[int], list[int]]]) -> list[Row]:
    """eval engines/hf.plan_rows 의 사본(바이트 같은 동작 — 시험 test_plan_rows_same_as_eval 이 대조). 이어쓰기가 정확히 한 토큰인 요청은
    프롬프트(토큰 열이 같은 것)마다 한 줄로 합치고, 나머지는 요청마다 한 줄. 줄 순서 = (줄 길이, 첫 요청 번호)."""
    shared: dict[tuple[int, ...], Row] = {}
    rows: list[Row] = []
    for q, (p, c) in enumerate(requests):
        if len(c) == 1:
            key = tuple(p)
            row = shared.get(key)
            if row is None:
                row = Row(list(p), len(p), [], [])
                shared[key] = row
                rows.append(row)
            row.index.append(q)
            assert row.targets is not None
            row.targets.append(c[0])
        else:
            rows.append(Row([*p, *c], len(p), [q], None))
    rows.sort(key=lambda r: len(r.seq))
    return rows


def build_batches(
    lines: Sequence[Mapping[str, Any]], *, rows_per_batch: int, chunk_lines: int
) -> dict[str, Any]:
    """줄 → 순전파 묶음 계획(엔진이 그대로 돎). 반환 {tokens: 모든 줄 seq 를 이은 정수 목록, rows: [[off, len, prompt_len, targets|None, reqs]],
    batches: [[행 번호…]], batch_chunk: [배치마다 묶음 번호](tr-8 — 점검 ⑤b (ⅰ) 이 묶음을 통째로 순위에 나눔), req_line, req_opt}.
    요청 번호는 줄 id 순·보기 순의 전역 번호(묶음마다 이어 셈)."""
    tokens: list[int] = []
    rows: list[list[Any]] = []
    batches: list[list[int]] = []
    batch_chunk: list[int] = []
    req_line: list[int] = []
    req_opt: list[int] = []
    for c0 in range(0, len(lines), chunk_lines):
        part = lines[c0 : c0 + chunk_lines]
        base = len(req_line)
        reqs = []
        for li, ln in enumerate(part, start=c0):
            for j, o in enumerate(ln["option_ids"]):
                reqs.append((list(ln["prompt_ids"]), list(o)))
                req_line.append(li)
                req_opt.append(j)
        planned = plan_rows(reqs)
        ids = []
        for r in planned:
            ids.append(len(rows))
            rows.append(
                [len(tokens), len(r.seq), r.prompt_len, r.targets, [base + q for q in r.index]]
            )
            tokens.extend(r.seq)
        for b in range(0, len(ids), rows_per_batch):
            batches.append(ids[b : b + rows_per_batch])
            batch_chunk.append(c0 // chunk_lines)
    return {
        "tokens": tokens,
        "rows": rows,
        "batches": batches,
        "batch_chunk": batch_chunk,
        "req_line": req_line,
        "req_opt": req_opt,
    }


def lps_of_requests(
    n_lines: int,
    req_line: Sequence[int],
    req_opt: Sequence[int],
    vals: Sequence[float],
    n_opts: Sequence[int],
) -> list[list[float]]:
    """요청별 로그 확률 → 줄별 보기 로그 확률 목록."""
    out = [[0.0] * n_opts[i] for i in range(n_lines)]
    for q, v in enumerate(vals):
        out[req_line[q]][req_opt[q]] = float(v)
    return out


# ══════════════════════════ 점수 ══════════════════════════


def argmax_first(values: Sequence[float]) -> int:
    """eval scoring.argmax_first 와 같은 식 — 가장 큰 값의 자리(같으면 앞 자리)."""
    best = 0
    for i in range(1, len(values)):
        if values[i] > values[best]:
            best = i
    return best


def line_meta(lines: Sequence[Mapping[str, Any]]) -> list[list[Any]]:
    """판정에 쓰는 줄 칸만 [bench, part, item_id, group_id, gold, 보기 수] — 엔진 순위 프로세스로 넘기는 가벼운 꼴."""
    return [
        [
            str(ln["bench"]),
            str(ln["part"]),
            str(ln["item_id"]),
            str(ln["group_id"]),
            int(ln["gold"]),
            len(ln["option_ids"]),
        ]
        for ln in lines
    ]


def bench_meta(doc: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(b["name"]): {
            "part": b["part"],
            "in_alarm_avg": bool(b["in_alarm_avg"]),
            "items": b["items"],
        }
        for b in doc.get("benches") or []
    }


def item_scores(
    meta: Sequence[Sequence[Any]], picks: Sequence[int]
) -> dict[tuple[str, str], float]:
    """(벤치, 문항) → 맞힌 순환 비율."""
    per: dict[tuple[str, str], list[float]] = {}
    for m, k in zip(meta, picks, strict=True):
        per.setdefault((m[0], m[2]), []).append(1.0 if int(k) == int(m[4]) else 0.0)
    return {key: sum(v) / len(v) for key, v in per.items()}


def item_groups(meta: Sequence[Sequence[Any]]) -> dict[tuple[str, str], str]:
    return {(m[0], m[2]): m[3] for m in meta}


def _seed(kind: str, tokens: int) -> int:
    return int.from_bytes(
        hashlib.sha256(f"{SEED_TAG}|{kind}|{tokens}".encode()).digest()[:8], "big"
    )


def ci_bounds(values: Sequence[float], level: float) -> list[float]:
    """eval stats ci-1 과 같은 꼴 — 정렬한 재표본의 아래·위 k 번째, k = ⌊(α/2)(B+1)⌋, α = 1 − level(분수로)."""
    alpha = Fraction(1) - Fraction(str(level)).limit_denominator(100000)
    s = sorted(values)
    b = len(s)
    k = (b + 1) * alpha.numerator // (2 * alpha.denominator)
    if k < 1:
        raise ValueError(f"재표본 수 {b} 가 구간 수준 {level} 에 비해 적음(꼬리 수 0)")
    return [s[k - 1], s[b - k]]


def forgetting_point(
    base: Mapping[tuple[str, str], float],
    now: Mapping[tuple[str, str], float],
    benches: Mapping[str, Mapping[str, Any]],
    tokens: int,
) -> dict[str, Any]:
    """한 지점의 일반 능력 감시 값(§15.8): avg(경보 평균 — in_alarm_avg 벤치 정확도의 단순 평균) · drop_pp(기준점 − 지금, %p) ·
    ci(문항 단위 짝 재표집 — 벤치 안에서 문항을 다시 뽑아 벤치마다 평균 차, 벤치 평균, 95%) · by_bench(평균 밖 벤치 포함)."""
    fw = sorted(b for b, v in benches.items() if v["part"] == PART_FORGET)
    alarm = [b for b in fw if benches[b]["in_alarm_avg"]]
    keys = {b: sorted(k for k in base if k[0] == b) for b in fw}
    by = {}
    for b in fw:
        ks = keys[b]
        if not ks:
            continue
        a0 = sum(base[k] for k in ks) / len(ks)
        a1 = sum(now[k] for k in ks) / len(ks)
        by[b] = {
            "acc": a1,
            "base": a0,
            "diff_pp": (a1 - a0) * 100,
            "questions": len(ks),
            "in_alarm_avg": benches[b]["in_alarm_avg"],
        }
    used = [b for b in alarm if b in by]
    if not used:
        return {
            "tokens": tokens,
            "avg": None,
            "drop_pp": None,
            "ci": None,
            "by_bench": by,
            "benches_in_avg": [],
        }
    avg = sum(by[b]["acc"] for b in used) / len(used)
    base_avg = sum(by[b]["base"] for b in used) / len(used)
    diffs = {b: [base[k] - now[k] for k in keys[b]] for b in used}
    rng = random.Random(_seed(PART_FORGET, tokens))
    reps = []
    for _ in range(BOOT_REPS):
        acc = 0.0
        for b in used:
            d = diffs[b]
            acc += sum(rng.choices(d, k=len(d))) / len(d)
        reps.append(acc / len(used) * 100)
    return {
        "tokens": tokens,
        "avg": avg,
        "drop_pp": (base_avg - avg) * 100,
        "ci": ci_bounds(reps, FORGET_CI_LEVEL),
        "by_bench": by,
        "benches_in_avg": used,
    }


def domain_point(
    base: Mapping[tuple[str, str], float],
    now: Mapping[tuple[str, str], float],
    groups: Mapping[tuple[str, str], str],
    benches: Mapping[str, Mapping[str, Any]],
    tokens: int,
    level: float,
) -> dict[str, Any] | None:
    """한 지점의 개발 기출 값(§15.8a): acc(지금 문항 평균) · diff_pp(짝지은 차 지금 − init 의 평균, %p) · ci(묶음 = group_id 재표집 — 뽑힌 묶음의
    문항 차 합 ÷ 문항 수, 수준 level). 개발 기출 부분이 없으면 None."""
    dom = {b for b, v in benches.items() if v["part"] == PART_DOMAIN}
    ks = sorted(k for k in base if k[0] in dom)
    if not ks:
        return None
    by_g: dict[str, list[float]] = {}
    for k in ks:
        by_g.setdefault(groups[k], []).append(now[k] - base[k])
    gl = [(sum(v), len(v)) for _, v in sorted(by_g.items())]
    rng = random.Random(_seed(PART_DOMAIN, tokens))
    reps = []
    for _ in range(BOOT_REPS):
        s = n = 0.0
        for t, c in rng.choices(gl, k=len(gl)):
            s += t
            n += c
        reps.append(s / n * 100)
    return {
        "tokens": tokens,
        "acc": sum(now[k] for k in ks) / len(ks),
        "base": sum(base[k] for k in ks) / len(ks),
        "diff_pp": sum(now[k] - base[k] for k in ks) / len(ks) * 100,
        "ci": ci_bounds(reps, level),
        "questions": len(ks),
        "groups": len(gl),
    }


# ══════════════════════════ 판정 ══════════════════════════


#: 문턱 비교의 부동소수 여유(%p — tr-5, sft S4 segment.over 를 옮김) — 「넘으면」 판정이 문턱과 같은 값(예 0.50 − 0.48 = 0.020000000000000018 → 하락 2.0)을
#: 넘음으로 읽지 않게(sft.md §19 「하락 2.0 정확히 = 통과」·「격차 5.0 정확히 = 통과」 · cpt.md §15.27). 문항 수 수만 개에서도 실제 차이 1 문항 ≫ 1e-9 %p
OVER_EPS_PP = 1e-9


def over(value: float | None, threshold: float) -> bool:
    """value > threshold(부동소수 여유 OVER_EPS_PP) — 값이 없으면 넘지 않음."""
    return value is not None and value - threshold > OVER_EPS_PP


def forgetting_alarmed(pt: Mapping[str, Any], alarm: Mapping[str, Any]) -> bool:
    """§15.8 판정 — 지점 토큰 > after_tokens 이고 하락 > drop_pp 이고(ci_excludes_zero 면) 구간이 0 을 덮지 않음. 인정 값은 여기서 보지 않음.
    하락 문턱 비교는 over(tr-5 — 부동소수 여유 1e-9 %p · cpt 는 C6 에서 이 판을 씀)."""
    if pt.get("drop_pp") is None or pt["tokens"] <= alarm["after_tokens"]:
        return False
    if not over(pt["drop_pp"], float(alarm["drop_pp"])):
        return False
    if alarm["ci_excludes_zero"]:
        lo, hi = pt["ci"]
        return lo > 0 or hi < 0
    return True


def domain_flags(
    points: Sequence[Mapping[str, Any]], alarm: Mapping[str, Any] | None
) -> list[dict[str, Any]]:
    """지점마다 {judged(토큰 > after_tokens), low(judged 이고 구간 상한 < 0)} — alarm 이 None 이면 둘 다 None(판정 기준 없음)."""
    out = []
    for pt in points:
        if alarm is None:
            out.append({"judged": None, "low": None})
            continue
        judged = pt["tokens"] > alarm["after_tokens"]
        out.append({"judged": judged, "low": bool(judged and pt["ci"][1] < 0)})
    return out


def domain_alarm_at(
    points: Sequence[Mapping[str, Any]], alarm: Mapping[str, Any], ack: int | None
) -> int | None:
    """§15.8a — 판정 지점(토큰 > after_tokens)을 토큰 순으로, 인정 지점(ack) 뒤부터 센 연속 「뚜렷이 낮음」이 consecutive 에 닿는 첫 지점의 토큰."""
    run = 0
    for pt, fl in zip(points, domain_flags(points, alarm), strict=True):
        if not fl["judged"] or (ack is not None and pt["tokens"] <= ack):
            continue
        run = run + 1 if fl["low"] else 0
        if run >= alarm["consecutive"]:
            return pt["tokens"]
    return None


def forgetting_alarm_at(
    points: Sequence[Mapping[str, Any]], alarm: Mapping[str, Any], ack: int | None
) -> int | None:
    for pt in points:
        if (ack is None or pt["tokens"] > ack) and forgetting_alarmed(pt, alarm):
            return pt["tokens"]
    return None


def _pp(x: float | None) -> str:
    return "없음" if x is None else f"{x:.2f}"


def forgetting_message(pt: Mapping[str, Any], base_avg: float | None) -> str:
    by = "; ".join(
        f"{b} {v['base'] * 100:.1f}→{v['acc'] * 100:.1f}%{'' if v['in_alarm_avg'] else '(평균 밖)'}"
        for b, v in sorted(pt["by_bench"].items())
    )
    lo, hi = pt["ci"]
    return (
        f"{pt['tokens']} 토큰 지점에서 일반 능력 망각 경보: 경보 평균이 학습 전(기준점) {_pp(None if base_avg is None else base_avg * 100)}% → 지금 "
        f"{pt['avg'] * 100:.2f}%(하락 {pt['drop_pp']:.2f}%p, 95% 구간 [{lo:.2f}, {hi:.2f}]). 벤치별: {by}. 그 지점까지의 재개 상태를 부분 산출 폴더에 쓰고 멈췄습니다. "
        f"사람이 보고 ① 계속: config.local.yaml 에 cpt.training.forgetting_alarm.acknowledged_until_tokens: {pt['tokens']} 를 적고 같은 명령을 다시 돌림 "
        "② 멈춤: 설정(학습률·되새김 등)을 바꿔 새 학습"
    )


def domain_message(
    points: Sequence[Mapping[str, Any]], at: int, n: int, level: float = FORGET_CI_LEVEL
) -> str:
    seq = [p for p in points if p["tokens"] <= at][-n:]
    vals = ", ".join(
        f"{p['tokens']} 토큰 {p['diff_pp']:.2f}%p [{p['ci'][0]:.2f}, {p['ci'][1]:.2f}]" for p in seq
    )
    return (
        f"{at} 토큰 지점에서 개발 기출 정확도가 학습 전보다 뚜렷이 낮은 지점이 연속 {n} 번 나왔습니다(지점별 차·{level * 100:g}% 구간: {vals}). "
        "그 지점까지의 재개 상태를 부분 산출 폴더에 쓰고 멈췄습니다. 사람이 보고 ① 계속: config.local.yaml 에 "
        f"cpt.training.domain_alarm.acknowledged_until_tokens: {at} 를 적고 같은 명령 ② 멈춤: 학습률·되새김 비율 등을 바꿔 새 학습"
    )


# ══════════════════════════ 점검 ⑤b ══════════════════════════
#
# 두 겹(cpt.md §15.38 — tr-8): (ⅰ) eval 동형 채점 — init 을 probe.json.batch 가 적은 자료형·장치 꼴(eval 이 기준 점수를 잰 꼴)로 따로 올려 잰 값과
# 기준 점수의 대조(check_5b · 문턱 AGREE_MIN · AVG_DIFF_MAX_PP 그대로) · (ⅱ) 학습 경로 채점 건전성 — 같은 init 을 학습 경로 자료형(bf16 몸통 · 머리 fp32)으로
# 잰 값(= 경보 기준점)과 같은 기준 점수의 대조(check_5b_train — 부분별 일치율 · 기준 간격 큰 줄의 뒤집힘만 판정, 평균 차 · 균형은 보고만).


def _gap(v: Sequence[float]) -> float:
    s = sorted(v, reverse=True)
    return s[0] - s[1]


#: (ⅰ) 이 따를 수 있는 eval 채점 꼴(probe.json.batch.dtype · device — eval probeflow.batch_doc 이 적음). 다른 값이면 받지 않음(input_invalid)
EVAL_DTYPES = ("float32",)
EVAL_DEVICES = ("single",)
#: (ⅱ) 학습 경로 채점 건전성 문턱(cpt.md §15.38 ⑤ — 계약 상수, 바꾸면 계약 판 올림): 부분별 일치율 하한 · 큰 간격(기준 쪽 1·2 위 우도 차, nat) ·
#: 큰 간격 줄의 뒤집힘 허용 = max(TRAIN_BIG_FLIP_MIN 줄, 부분 줄의 TRAIN_BIG_FLIP_SHARE)
TRAIN_AGREE_MIN = 0.90
TRAIN_BIG_GAP_NAT = 1.0
TRAIN_BIG_FLIP_SHARE = 0.02  # 〔2026-12-02 D2-0915·0916 — cpt.md §15.43 (가)〕 0.001 → 0.02 임시값: Gemma-4-12B-it 의 bf16 잡음(큰 간격 뒤집힘 0.20~0.67%)이 0.1% 를 넘음 — (다) 평문 bf16 비트 대조 전까지
TRAIN_BIG_FLIP_MIN = 1


def eval_form_of(doc: Mapping[str, Any]) -> tuple[dict[str, str] | None, list[str]]:
    """probe.json.batch → (eval 채점 꼴 {dtype, device}, 문제). 점검 ⑤b (ⅰ) 이 기준 점수와 같은 꼴로 init 을 따로 올려 재는 데 씀 — 이 도구가 모르는 값이면 문제."""
    b = doc.get("batch")
    if not isinstance(b, dict):
        return None, ["probe.json batch 가 객체가 아님"]
    probs = []
    if b.get("dtype") not in EVAL_DTYPES:
        probs.append(
            f"batch.dtype = {b.get('dtype')!r} — 이 도구는 eval 채점 자료형 {list(EVAL_DTYPES)} 만 따라 잼(점검 ⑤b (ⅰ))"
        )
    if b.get("device") not in EVAL_DEVICES:
        probs.append(
            f"batch.device = {b.get('device')!r} — 이 도구는 eval 채점 장치 꼴 {list(EVAL_DEVICES)} 만 따라 잼(점검 ⑤b (ⅰ))"
        )
    return (None if probs else {"dtype": b["dtype"], "device": b["device"]}), probs


def check_5b(
    meta: Sequence[Sequence[Any]],
    tool_lps: Sequence[Sequence[float]],
    ref_lps: Sequence[Sequence[float]],
    benches: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """점검 ⑤b (ⅰ)(§15.9 · §15.38 — eval 동형 채점): init 을 eval 과 같은 자료형으로 잰 보기 로그 확률과 probe 의 ref_logprobs 대조.
    agree = 줄(문항 · 순환) 단위 고른 보기 일치율(부분마다) ≥ AGREE_MIN · 경보 평균 차 · 개발 기출 정확도 차 ≤ AVG_DIFF_MAX_PP(%p) · ties = 어느 한쪽의
    1·2 위 우도 차가 TIE_EPS 미만인 줄 수(보고). 부분이 없으면 그 부분 칸은 None."""
    tp = [argmax_first(v) for v in tool_lps]
    rp = [argmax_first(v) for v in ref_lps]
    parts: dict[str, dict[str, Any]] = {}
    for part in PARTS:
        idx = [i for i, m in enumerate(meta) if m[1] == part]
        if not idx:
            continue
        agree = sum(1 for i in idx if tp[i] == rp[i]) / len(idx)
        parts[part] = {"lines": len(idx), "agree_share": agree}
    avg_diff, dom_diff = _avg_diffs(meta, tp, rp, benches, parts)
    ties = sum(
        1 for a, b in zip(tool_lps, ref_lps, strict=True) if _gap(a) < TIE_EPS or _gap(b) < TIE_EPS
    )
    agree_all = sum(1 for a, b in zip(tp, rp, strict=True) if a == b) / len(tp) if tp else None
    problems = []
    for part, v in parts.items():
        if v["agree_share"] < AGREE_MIN:
            problems.append(
                f"{PART_KO[part]} 정답 판정 일치율 {v['agree_share']:.4f} < {AGREE_MIN}"
            )
    if avg_diff is not None and abs(avg_diff) > AVG_DIFF_MAX_PP:
        problems.append(f"경보 평균 차 {avg_diff:.2f}%p > {AVG_DIFF_MAX_PP}%p")
    if dom_diff is not None and abs(dom_diff) > AVG_DIFF_MAX_PP:
        problems.append(f"개발 기출 정확도 차 {dom_diff:.2f}%p > {AVG_DIFF_MAX_PP}%p")
    return {
        "unit": "line",
        "lines": len(tp),
        "agree_share": agree_all,
        "by_part": parts,
        "avg_diff_pp": avg_diff,
        "domain_diff_pp": dom_diff,
        "ties": ties,
        "tie_eps": TIE_EPS,
        "agree_min": AGREE_MIN,
        "avg_diff_max_pp": AVG_DIFF_MAX_PP,
        "pass": not problems,
        "problems": problems,
    }


def _avg_diffs(
    meta: Sequence[Sequence[Any]],
    tp: Sequence[int],
    rp: Sequence[int],
    benches: Mapping[str, Mapping[str, Any]],
    parts: Mapping[str, Any],
) -> tuple[float | None, float | None]:
    """(경보 평균 차 %p, 개발 기출 정확도 차 %p) — 도구 쪽 고른 보기 대 기준 쪽 고른 보기. 그 부분이 없으면 None."""
    t_items, r_items = item_scores(meta, tp), item_scores(meta, rp)
    f_t = forgetting_point(r_items, t_items, benches, 0) if PART_FORGET in parts else None
    d_t = (
        domain_point(r_items, t_items, item_groups(meta), benches, 0, FORGET_CI_LEVEL)
        if PART_DOMAIN in parts
        else None
    )
    avg_diff = (
        None if f_t is None or f_t["avg"] is None else 0.0 - f_t["drop_pp"]
    )  # 0.0 − 로 「−0.0」 표기를 피함
    return avg_diff, (None if d_t is None else d_t["diff_pp"])


def big_flip_allowed(lines: int) -> float:
    """(ⅱ) 큰 간격 줄의 뒤집힘 허용 = max(TRAIN_BIG_FLIP_MIN, 부분 줄 × TRAIN_BIG_FLIP_SHARE) — 분수로 나와도 그대로 비교(0.1% 를 내림하지 않음)."""
    return max(float(TRAIN_BIG_FLIP_MIN), lines * TRAIN_BIG_FLIP_SHARE)


def check_5b_train(
    meta: Sequence[Sequence[Any]],
    tool_lps: Sequence[Sequence[float]],
    ref_lps: Sequence[Sequence[float]],
    benches: Mapping[str, Mapping[str, Any]],
    *,
    dtype: str,
) -> dict[str, Any]:
    """점검 ⑤b (ⅱ)(§15.38 — 학습 경로 채점 건전성): 같은 init 을 학습 경로 자료형(dtype — 사람이 읽는 이름, 예 「bf16 · 머리 fp32」)으로 잰 값 대 기준 점수.
    부분마다 lines · agree_share · flips(고른 보기가 다른 줄) · flips_big_gap(그 가운데 기준 쪽 1·2 위 간격 ≥ TRAIN_BIG_GAP_NAT) · right_to_wrong(기준은 정답,
    도구는 오답) · wrong_to_right(반대). 판정 = 부분마다 agree_share ≥ TRAIN_AGREE_MIN 이고 flips_big_gap ≤ big_flip_allowed(lines).
    평균 차 · 뒤집힘 비율 · 균형은 보고만(자료형 잡음 — §15.38 ③)."""
    tp = [argmax_first(v) for v in tool_lps]
    rp = [argmax_first(v) for v in ref_lps]
    parts: dict[str, dict[str, Any]] = {}
    for part in PARTS:
        idx = [i for i, m in enumerate(meta) if m[1] == part]
        if not idx:
            continue
        flips = [i for i in idx if tp[i] != rp[i]]
        gold = {i: int(meta[i][4]) for i in flips}
        parts[part] = {
            "lines": len(idx),
            "agree_share": (len(idx) - len(flips)) / len(idx),
            "flips": len(flips),
            "flips_big_gap": sum(1 for i in flips if _gap(ref_lps[i]) >= TRAIN_BIG_GAP_NAT),
            "right_to_wrong": sum(1 for i in flips if rp[i] == gold[i] and tp[i] != gold[i]),
            "wrong_to_right": sum(1 for i in flips if tp[i] == gold[i] and rp[i] != gold[i]),
        }
    avg_diff, dom_diff = _avg_diffs(meta, tp, rp, benches, parts)
    problems = _train_problems(parts)
    return {
        "dtype": dtype,
        "by_part": parts,
        "avg_diff_pp": avg_diff,
        "domain_diff_pp": dom_diff,
        "agree_min": TRAIN_AGREE_MIN,
        "big_gap_nat": TRAIN_BIG_GAP_NAT,
        "big_flip_rule": f"max({TRAIN_BIG_FLIP_MIN} 줄, 부분 줄의 {TRAIN_BIG_FLIP_SHARE * 100:g}%)",
        "pass": not problems,
        "problems": problems,
    }


def _train_problems(parts: Mapping[str, Mapping[str, Any]]) -> list[str]:
    if not parts:
        return ["학습 경로 채점 부분이 없음"]
    probs = []
    for part, v in parts.items():
        a, big, n = v.get("agree_share"), v.get("flips_big_gap"), v.get("lines")
        if a is None or a < TRAIN_AGREE_MIN:
            probs.append(
                f"{PART_KO.get(part, part)} 학습 경로 일치율 {_r(a, 4)} < {TRAIN_AGREE_MIN}"
            )
        if big is None or n is None or big > big_flip_allowed(int(n)):
            allowed = None if n is None else big_flip_allowed(int(n))
            probs.append(
                f"{PART_KO.get(part, part)} 기준 간격 ≥ {TRAIN_BIG_GAP_NAT} nat 줄의 뒤집힘 {big} > 허용 {_r(allowed, 2)}"
            )
    return probs


def check_5b_pass(r: Mapping[str, Any]) -> bool:
    """⑤b (ⅰ) 판정을 기록한 수(부분별 일치율·평균 차)에서 다시 냄 — 출발 점검 사후 검사 cpt.preflight_recompute 가 씀."""
    parts = r.get("by_part") or {}
    if not parts:
        return False
    if any(v.get("agree_share") is None or v["agree_share"] < AGREE_MIN for v in parts.values()):
        return False
    for k in ("avg_diff_pp", "domain_diff_pp"):
        v = r.get(k)
        if v is not None and abs(v) > AVG_DIFF_MAX_PP:
            return False
    return True


def check_5b_train_pass(tp: Mapping[str, Any] | None) -> bool:
    """⑤b (ⅱ) 판정을 기록한 수(부분별 일치율 · 큰 간격 뒤집힘 · 줄 수)에서 다시 냄. 기록이 없으면 통과 아님(없음 ≠ 통과)."""
    if not isinstance(tp, Mapping):
        return False
    return not _train_problems(tp.get("by_part") or {})


def check_5b_both_pass(r: Mapping[str, Any]) -> bool:
    """⑤b 두 겹 — (ⅰ)(기록한 수) 통과이고 (ⅱ)(train_path 의 기록한 수) 통과."""
    return check_5b_pass(r) and check_5b_train_pass(r.get("train_path"))


def _r(x: Any, nd: int) -> str:
    return "없음" if x is None else f"{x:.{nd}f}"


def check_5b_message(r: Mapping[str, Any]) -> str:
    """(ⅰ) 이 어긋났을 때 — 평가 조건 불일치(망각 문항의 init · 배치 구성 · 자료형)."""
    return (
        f"eval 과 같은 자료형({r.get('dtype') or '기록 없음'})으로 잰 값이 기준 점수와 다릅니다(정답 판정 일치율 {_r(r.get('agree_share'), 4)}·"
        f"경보 평균 차 {_r(r.get('avg_diff_pp'), 2)}%p·개발 기출 차 {_r(r.get('domain_diff_pp'), 2)}%p — {'; '.join(r.get('problems') or [])}). "
        "망각 문항이 이 init 으로 만들어졌는지, 배치 구성 · 자료형이 같은지 확인합니다"
    )


def check_5b_train_message(tp: Mapping[str, Any] | None) -> str:
    """(ⅱ) 가 어긋났을 때 — 학습 경로 채점 결함(분할 · 혼합 정밀 · LoRA 감쌈)."""
    tp = tp or {}
    probs = list(tp.get("problems") or []) or _train_problems(tp.get("by_part") or {})
    return (
        f"학습 경로 채점({tp.get('dtype') or '기록 없음'})이 기준 간격이 큰 줄에서 갈립니다(자료형 잡음이 아님 — {'; '.join(probs)}). "
        "분할 · 혼합 정밀 · LoRA 감쌈 경로의 채점 결함이라 도구 결함으로 보고합니다"
    )


def check_5b_messages(r: Mapping[str, Any]) -> str:
    """두 겹 가운데 어긋난 것의 문구(둘 다면 둘 다 — (ⅰ) 먼저)."""
    out = []
    if not check_5b_pass(r):
        out.append("(ⅰ) " + check_5b_message(r))
    if not check_5b_train_pass(r.get("train_path")):
        out.append("(ⅱ) " + check_5b_train_message(r.get("train_path")))
    return " / ".join(out)


# ══════════════════════════ 지점 묶음 → measures ══════════════════════════


class Book:
    """기준점·지점 고른 보기 → 지점 값(재표집 결과를 지점마다 한 번만 셈). 엔진(판정)과 도구(measures)가 같은 클래스를 씀."""

    def __init__(
        self,
        meta: Sequence[Sequence[Any]],
        benches: Mapping[str, Mapping[str, Any]],
        base_picks: Sequence[int],
        domain_level: float,
    ) -> None:
        self.meta, self.benches, self.level = meta, benches, domain_level
        self.base = item_scores(meta, base_picks)
        self.groups = item_groups(meta)
        self.f: dict[int, dict[str, Any]] = {}
        self.d: dict[int, dict[str, Any] | None] = {}

    def add(self, tokens: int, picks: Sequence[int]) -> None:
        if tokens in self.f:
            return
        now = item_scores(self.meta, picks)
        self.f[tokens] = forgetting_point(self.base, now, self.benches, tokens)
        self.d[tokens] = domain_point(self.base, now, self.groups, self.benches, tokens, self.level)

    def fpoints(self) -> list[dict[str, Any]]:
        return [self.f[t] for t in sorted(self.f)]

    def dpoints(self) -> list[dict[str, Any]]:
        return [self.d[t] for t in sorted(self.d) if self.d[t] is not None]  # type: ignore[misc]

    def alarm(
        self, fa: Mapping[str, Any] | None, da: Mapping[str, Any] | None, upto: int
    ) -> dict[str, Any] | None:
        """토큰 ≤ upto 지점 가운데 첫 경보(사람 인정 값 뒤만 — 켜진 경보만). 같은 지점이면 일반 능력 먼저."""
        fp = [p for p in self.fpoints() if p["tokens"] <= upto]
        dp = [p for p in self.dpoints() if p["tokens"] <= upto]
        hits = []
        if fa is not None and fa.get("enabled"):
            t = forgetting_alarm_at(fp, fa, fa.get("acknowledged_until_tokens"))
            if t is not None:
                pt = next(p for p in fp if p["tokens"] == t)
                hits.append((t, 0, "forgetting_alarm", forgetting_message(pt, self.base_avg())))
        if da is not None and da.get("enabled") and dp:
            t = domain_alarm_at(dp, da, da.get("acknowledged_until_tokens"))
            if t is not None:
                hits.append(
                    (
                        t,
                        1,
                        "domain_alarm",
                        domain_message(dp, t, int(da["consecutive"]), self.level),
                    )
                )
        if not hits:
            return None
        t, _o, kind, msg = min(hits)
        return {"tokens": t, "kind": kind, "message": msg}

    def base_avg(self) -> float | None:
        fw = [b for b, v in self.benches.items() if v["part"] == PART_FORGET and v["in_alarm_avg"]]
        accs = []
        for b in sorted(fw):
            ks = [k for k in self.base if k[0] == b]
            if ks:
                accs.append(sum(self.base[k] for k in ks) / len(ks))
        return sum(accs) / len(accs) if accs else None


def measures_of(
    book: Book,
    fa: Mapping[str, Any] | None,
    da: Mapping[str, Any] | None,
    check: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """measure cpt.forgetting_watch · cpt.domain_watch(§15.8·§15.8a) — 경보·인정과 무관하게 같은 값(인정 값을 보지 않음).
    domain_watch 의 judged·low·alarm_at 은 경보 설정(after_tokens·consecutive·ci_level)으로 셈 — 설정이 없으면 null(판정 기준 없음)."""
    fpts = book.fpoints()
    base_by = {}
    for b, v in sorted(book.benches.items()):
        if v["part"] != PART_FORGET:
            continue
        ks = [k for k in book.base if k[0] == b]
        if ks:
            base_by[b] = {
                "acc": sum(book.base[k] for k in ks) / len(ks),
                "questions": len(ks),
                "in_alarm_avg": v["in_alarm_avg"],
            }
    fw = {
        "points": [{k: p[k] for k in ("tokens", "avg", "drop_pp", "ci", "by_bench")} for p in fpts],
        "baseline": {
            "avg": book.base_avg(),
            "by_bench": base_by,
            "benches_in_avg": sorted(b for b, v in base_by.items() if v["in_alarm_avg"]),
            "probe_vs_eval": dict(check) if check is not None else None,
        },
        "ci_level": FORGET_CI_LEVEL,
        "boot_reps": BOOT_REPS,
    }
    dpts = book.dpoints()
    dom_keys = [k for k in book.base if book.benches.get(k[0], {}).get("part") == PART_DOMAIN]
    if not dom_keys:
        dw = {"part_present": False, "points": [], "baseline": None, "alarm_at": None}
    else:
        flags = domain_flags(dpts, da)
        dw = {
            "part_present": True,
            "points": [
                {
                    "tokens": p["tokens"],
                    "acc": p["acc"],
                    "diff_pp": p["diff_pp"],
                    "ci": p["ci"],
                    "judged": f["judged"],
                    "low": f["low"],
                }
                for p, f in zip(dpts, flags, strict=True)
            ],
            "baseline": {
                "acc": sum(book.base[k] for k in dom_keys) / len(dom_keys),
                "questions": len(dom_keys),
                "groups": len({book.groups[k] for k in dom_keys}),
            },
            "alarm_at": domain_alarm_at(dpts, da, None) if da is not None else None,
            "ci_level": book.level,
            "boot_reps": BOOT_REPS,
        }
    return {"cpt.forgetting_watch": fw, "cpt.domain_watch": dw}
