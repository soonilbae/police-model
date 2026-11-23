# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭
"""규칙 `ov-1`(overlap.py)을 지시학습 혼합(sft·sft-instruct-start)에 붙이는 이음 — 입력 읽기·시작 전 검사·거름·measure·사후 재셈
(사람 결정 D2-0654 ④ · docs/tools/mix.md §35).

입력 두 역할(선택 · 여럿 · 권리를 나르지 않음):
  bench_qa   = 평가 전용 벤치 반입 qa_jsonl — eval `trainblock`(덧붙는 차단 목록 blocklist-ext)이 쓴 반입과 **같은 목록**
  bench_text = 그 반입들의 지문 문서(text_jsonl — qa 기록 doc_ref 가 가리킴, 반입 manifest 의 parent 역할 text)
덧붙는 차단 목록에 eval `trainblock` 산출이 있으면 bench_qa 는 필수이고 그 산출의 bench_qa parent 와 같아야 한다(정확 일치 열쇠와 13 어절
겹침이 같은 벤치를 덮게 — 빠지면 시작 전 거부).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from . import artifacts as A
from . import checks
from . import overlap as OV
from .shards import iter_shards

ROLES = ("bench_qa", "bench_text")
TYPES = {"bench_qa": "qa_jsonl", "bench_text": "text_jsonl"}
REASON = "bench_overlap"
MEASURE = "mix.bench_overlap"
#: 규칙 상수(ov-1 판 — 바꾸면 규칙 판을 올림, measure 에 적힘). 근거 = 실데이터 건조 셈(mix.md §35.3).
#: 과다 차단을 막는 장치는 원천 지식 예외(source_exempt — 학습 원천 말뭉치에 나오는 슁글)이고, 빈도 문턱 둘은 실측으로 꺼 둠
#: 벤치 안 흔한 구 빼기 — 끔(None). 학습 쪽 빠짐에 거의 영향이 없고(실측) KoBBQ 처럼 틀 글을 공유하는 벤치의
#: 지문 슁글을 색인에서 지워 막는 몫을 낮춤(실벤치 렌더 시험 지문 + 발문 212/300 → 291/300, mix.md §35.2 ③)
BENCH_COMMON_MIN: int | None = None
#: 학습 안 흔한 구 빼기 — 끔(None). 원천 지식 예외(학습 원천 말뭉치에 나오는 슁글)가 정형 문구를 이미 덮고(실측 68 → 63 건), 켜면 같은 벤치
#: 문항이 학습 기록 여럿에 되풀이된 유출을 통과시킴(mix.md §35.2 ③)
TRAIN_COMMON_MIN: int | None = None


def _f(item: str, error: str, msg: str) -> checks.Finding:
    return checks.Finding(item, error, msg)


def ext_bench_parents(blocklist_add: Iterable[Any]) -> dict[str, set[str]]:
    """덧붙는 차단 목록 가운데 eval trainblock 산출(measure `eval.trainblock` 가 있음) → 그 산출의 bench_qa parent content_id 집합."""
    out: dict[str, set[str]] = {}
    for x in blocklist_add:
        if "eval.trainblock" in (A.read_measures(x.dir) or {}):
            out[x.name] = {
                str(pp.get("content_id"))
                for pp in x.manifest.get("parents") or []
                if pp.get("role") == "bench_qa"
            }
    return out


def findings(ctx: Any) -> list[checks.Finding]:
    """시작 전 검사 — inputs.bench_overlap_matches_ext · inputs.bench_eval_only · inputs.bench_passages(parent 쪽)."""
    f: list[checks.Finding] = []
    qa = ctx.of("bench_qa")
    text = ctx.of("bench_text")
    have = [x.manifest["content_id"] for x in qa]
    for name, ext in sorted(ext_bench_parents(ctx.of("blocklist_add")).items()):
        if set(have) != ext:
            f.append(
                _f(
                    "inputs.bench_overlap_matches_ext",
                    "input_invalid",
                    f"외부 벤치 차단 목록 `{name}` 이 쓴 벤치 반입 {len(ext)} 개와 13 어절 겹침 대조 재료(bench_qa) {len(set(have))} 개가 다릅니다"
                    f"(빠짐 {len(ext - set(have))} · 더함 {len(set(have) - ext)}) — 혼합의 bench_qa 를 그 목록의 bench_qa 와 같게 적습니다"
                    "(정확 일치와 13 어절 겹침이 같은 벤치를 덮어야 함 — 사람 결정 D2-0654 ④)",
                )
            )
    if len(have) != len(set(have)):
        f.append(
            _f(
                "inputs.bench_overlap_matches_ext",
                "input_invalid",
                "bench_qa 에 같은 반입이 두 번 있습니다 — 한 번만 적습니다",
            )
        )
    if len(qa) > OV.MAX_BENCHES:
        f.append(
            _f(
                "inputs.bench_overlap_matches_ext",
                "input_invalid",
                f"bench_qa 가 {len(qa)} 개 — 규칙 ov-1 은 {OV.MAX_BENCHES} 개까지(색인 벤치 비트)",
            )
        )
    for x in [*qa, *text]:
        rt = x.manifest.get("rights") or {}
        if rt.get("train", "deny") != "deny":
            f.append(
                _f(
                    "inputs.bench_eval_only",
                    "input_invalid",
                    f"학습에 쓰는 원천을 13 어절 겹침 대조 재료에 넣었습니다 — {x.key}({x.name}) rights.train = {rt.get('train')}. "
                    "평가 전용 반입 산출(권리 train = deny)만 넣습니다 — 학습 원천을 넣으면 그 원천과 겹치는 학습 기록이 통째로 빠집니다",
                )
            )
    texts_of_qa = {
        str(pp.get("content_id"))
        for x in qa
        for pp in x.manifest.get("parents") or []
        if pp.get("role") == "text"
    }
    for x in text:
        if x.manifest["content_id"] not in texts_of_qa:
            f.append(
                _f(
                    "inputs.bench_passages",
                    "input_invalid",
                    f"bench_text {x.key}({x.name}) 가 어느 bench_qa 반입의 지문 문서(parent 역할 text)도 아닙니다 — 그 반입의 text 산출만 적습니다",
                )
            )
    return f


def passages(ctx: Any) -> dict[str, str]:
    """bench_text 문서 {문서 id: 글}."""
    out: dict[str, str] = {}
    for x in ctx.of("bench_text"):
        for r in iter_shards(Path(x.dir) / "documents"):
            out[str(r["id"])] = str(r.get("text") or "")
    return out


def build(ctx: Any) -> tuple[OV.Index | None, list[checks.Finding]]:
    """벤치 색인 짓기 — bench_qa 가 없으면 (None, []). 지문을 못 찾은 기록이 있으면 inputs.bench_passages."""
    qa = ctx.of("bench_qa")
    if not qa:
        return None, []
    psg = passages(ctx)
    ix = OV.Index()
    missing: Counter[str] = Counter()
    example: dict[str, str] = {}
    for x in qa:
        for r in iter_shards(Path(x.dir) / "records"):
            try:
                ix.add_record(str(r.get("source")), r, psg)
            except KeyError:
                missing[x.key] += 1
                example.setdefault(x.key, str((r.get("doc_ref") or {}).get("doc_id"))[:80])
    ix.seal(BENCH_COMMON_MIN)
    f = [
        _f(
            "inputs.bench_passages",
            "input_invalid",
            f"bench_qa {k} 의 기록 {n} 건이 가리키는 지문 문서를 bench_text 에서 찾지 못했습니다(예 {example[k]}) — "
            "그 반입의 text 산출(manifest parent 역할 text)을 bench_text 에 적습니다",
        )
        for k, n in sorted(missing.items())
    ]
    return ix, f


def note(ctx: Any, key: tuple[str, str], rec: Mapping[str, Any]) -> None:
    if ctx.ov is not None:
        ctx.ov_dec.note(key, ctx.ov.hits(OV.train_text_tokens(rec)))


def not_applied() -> dict[str, Any]:
    return {
        "rule": OV.RULE,
        "applied": False,
        "reason": "bench_qa 입력 없음 — 13 어절 겹침 대조를 하지 않음(덧붙는 차단 목록에 eval trainblock 산출이 있으면 시작 전 거부)",
    }


def source_exempt(
    ix: OV.Index, dec: OV.Decision, corpora: Iterable[tuple[str, Iterable[str]]]
) -> tuple[set[tuple[int, ...]], dict[str, int]]:
    """원천 지식 예외(D2-0546 — 원천 문서는 막지 않음): 학습 기록 적중 슁글 가운데 학습 입력의 원천 말뭉치(text 계열 parent —
    정제 문서·조각)에 나오는 것. corpora = [(parent content_id, 문서 글들)] — 같은 parent 는 호출자가 한 번만."""
    wanted = dec.hit_grams()
    got: set[tuple[int, ...]] = set()
    n_corp = n_docs = 0
    for _cid, texts in corpora:
        n_corp += 1
        if not wanted:
            continue

        def counted(ts: Iterable[str]) -> Iterable[str]:
            nonlocal n_docs
            for t in ts:
                n_docs += 1
                yield t

        got |= OV.source_hits(ix, wanted, counted(texts))
    return got, {"source_corpora": n_corp, "source_docs": n_docs}


def apply(ctx: Any, corpora: Iterable[tuple[str, Iterable[str]]]) -> dict[str, Any]:
    """남은 적중이 있는 기록(앞 거름을 통과한 것만)을 REASON 으로 뺌 → measure 값."""
    ix: OV.Index | None = ctx.ov
    if ix is None:
        return not_applied()
    src, cst = source_exempt(ix, ctx.ov_dec, corpora)
    drop, n_train_common = ctx.ov_dec.decide(TRAIN_COMMON_MIN, src)
    by_src: Counter[str] = Counter()
    by_in: Counter[str] = Counter()
    by_bench: Counter[str] = Counter()
    passage_only = 0
    n = 0
    for r in ctx.recs:
        left = drop.get((r.inp, r.rid))
        if left is None or r.why is not None:
            continue
        r.why = REASON
        n += 1
        by_src[r.source] += 1
        by_in[r.inp] += 1
        for b in sorted({b for g in left for b in ix.benches_of(g)}):
            by_bench[b] += 1
        passage_only += not any(ix.outside_passage(g) for g in left)
    return {
        "rule": OV.RULE,
        "applied": True,
        "reason": None,
        "token_rule": OV.TOKEN_RULE,
        "ngram": OV.NGRAM,
        "bench_common_min": BENCH_COMMON_MIN,
        "train_common_min": TRAIN_COMMON_MIN,
        "benches": {b: ix.stats[b].doc() for b in sorted(ix.stats)},
        "index_shingles": len(ix.grams),
        "bench_common_shingles": ix.common_bench,
        "records_seen": ctx.ov_dec.records_seen,
        "records_hit": len(ctx.ov_dec.hits),
        **cst,
        "hit_shingles": len(ctx.ov_dec.hit_grams()),
        "source_exempt_shingles": len(src),
        "train_common_shingles": n_train_common if TRAIN_COMMON_MIN is not None else None,
        "records_left_hit": len(drop),
        "dropped": n,
        "dropped_passage_only": passage_only,
        "dropped_by_input": dict(sorted(by_in.items())),
        "dropped_by_input_source": dict(sorted(by_src.items())),
        "dropped_by_bench": dict(sorted(by_bench.items())),
    }


def recount(
    ctx: Any,
    learning_rows: Iterable[tuple[str, Iterable[Mapping[str, Any]]]],
    corpora: Iterable[tuple[str, Iterable[str]]],
) -> tuple[set[tuple[str, str]] | None, dict[str, Any], list[str]]:
    """사후 재셈 — 색인을 입력에서 다시 짓고 학습 입력을 다시 흘려 읽어 (뺄 기록 열쇠 집합 | None(대조 안 함), 다시 센 칸, 문제)."""
    ix, fs = build(ctx)
    if ix is None:
        return None, {}, []
    dec = OV.Decision()
    for key, rows in learning_rows:
        for r in rows:
            dec.note((key, str(r.get("id"))), ix.hits(OV.train_text_tokens(r)))
    src, cst = source_exempt(ix, dec, corpora)
    drop, n_common = dec.decide(TRAIN_COMMON_MIN, src)
    again = {
        "index_shingles": len(ix.grams),
        "bench_common_shingles": ix.common_bench,
        "records_seen": dec.records_seen,
        "records_hit": len(dec.hits),
        **cst,
        "hit_shingles": len(dec.hit_grams()),
        "source_exempt_shingles": len(src),
        "train_common_shingles": n_common if TRAIN_COMMON_MIN is not None else None,
        "records_left_hit": len(drop),
    }
    return set(drop), again, [x.message for x in fs]
