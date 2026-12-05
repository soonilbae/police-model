# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(K)
"""「원문과 같은 양」 지표 `cpt-len-1`(respgen.md §35.35 ③ — 구현 회차 R-qg-mass-b) — qverify measure `respgen.qverify.cpt_len`(`mode: cpt` run 만 · 보고 칸 · 거름에 쓰지 않음).

청크 c 마다 q_c = 그 청크의 채택 문항(처분 pass · pass_split)을 CPT 렌더 꼴로 센 토큰 합 · s_c = 청크 글 토큰 · 토크나이저 = qverify 소비 역할 `student`
(특수 토큰 없이 — BOS/EOS · 대화 틀 없음). 렌더 꼴의 정본은 mix 의 CPT 생성 문답 글(`blendmix._qa_text` · `cpt.qa_answer_render = span_sentence`) —
respgen 은 같은 글을 짓지 않고 조각 토큰을 더해 어림한다(경계 토큰 차이는 어림 밖 — 정확 값은 혼합 산출 measure 몫):

- 물음 조각 = meta.qa.question + 보기 줄(「\\nA. <보기 글>」 … — qverify 가 검증한 순서 그대로)
- 답 조각 = meta.qa.answer(= assistant 턴 — 보기 꼴이면 보기 문자 포함)
- 근거 조각 = meta.gen.answer.sentence — norm-1 뒤 답 조각에 들어 있지 않을 때만(mix 와 같은 조건)
- 꼬리표 상수 `k_label` = tok("물음: ") + tok("\\n답: ")(문항마다) · `k_label_evidence` = tok("\\n근거: ")(근거 조각이 있는 문항마다)
  — mix 꼬리표 글(blendmix.QA_Q · QA_A · QA_E)의 사본(사본 대조 시험)

`ratio_no_evidence` 는 근거 조각과 그 꼬리표를 뺀 비(사람 결정 ⑩ ② 전 병기). 다룬 청크 = 후보 산출 머리 chunk_status 의 청크 − 부칙(addenda) ·
보존(held_*) · prompt_too_long(excluded 로 따로 셈). chunk_status 가 없는 판 1 qgen 산출이면 칸 전체가 status not_computable(결측 — 0 이 아님).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from ._qagen import qakit as K

RULE = "cpt-len-1"
#: mix blendmix.QA_Q · QA_A · QA_E 의 사본(사본 대조 시험 — tests/test_qg_mass_b.py)
QA_Q, QA_A, QA_E = "물음: ", "답: ", "근거: "
LETTERS = "ABCDEFGHIJ"
#: 청크 비 칸(왼쪽 닫힘 · 샤드끼리 더할 수 있게 고정 — 「0」 은 q_c = 0 인 청크만)
BINS: tuple[tuple[str, float, float | None], ...] = (
    ("0-0.25", 0.0, 0.25),
    ("0.25-0.5", 0.25, 0.5),
    ("0.5-0.75", 0.5, 0.75),
    ("0.75-1", 0.75, 1.0),
    ("1-1.25", 1.0, 1.25),
    ("1.25-1.5", 1.25, 1.5),
    ("1.5-2", 1.5, 2.0),
    ("2-3", 2.0, 3.0),
    ("3+", 3.0, None),
)
BIN_NAMES = ("0", *(b[0] for b in BINS))
EXCLUDED_KEYS = ("addenda", "held", "prompt_too_long")


def bin_of(q: int, s: int) -> str:
    """청크 하나의 칸 — q = 0 이면 「0」, 아니면 비 q/s 가 [아래, 위) 인 칸(s = 0 이면 「3+」)."""
    if q == 0:
        return "0"
    if s <= 0:
        return "3+"
    r = q / s
    for name, lo, hi in BINS:
        if r >= lo and (hi is None or r < hi):
            return name
    return "3+"  # pragma: no cover — 칸이 모두 덮음


def pieces(rec: Mapping[str, Any]) -> tuple[str, str, str | None]:
    """채택 기록 하나 → (물음 조각, 답 조각, 근거 조각 | None) — mix `_qa_text`(span_sentence) 와 같은 재료·같은 조건."""
    meta = rec.get("meta") or {}
    g = meta.get("gen") or {}
    qa = meta.get("qa") or {}
    q = str(qa.get("question") or rec["messages"][0]["content"])
    opts = [str(o.get("text") if isinstance(o, Mapping) else o) for o in g.get("options") or []]
    q += "".join(f"\n{LETTERS[i]}. {o}" for i, o in enumerate(opts))
    a = str(qa.get("answer") or rec["messages"][-1]["content"])
    sent = str((g.get("answer") or {}).get("sentence") or "")
    ev = sent if sent and K.norm1(sent) not in K.norm1(a) else None
    return q, a, ev


def _q(xs: Sequence[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return round(s[min(len(s) - 1, int(q * (len(s) - 1) + 0.5))], 6)


def _ratio(a: int, b: int) -> float | None:
    return round(a / b, 6) if b else None


def measure(
    records: Sequence[Mapping[str, Any]],
    *,
    chunk_status: Mapping[str, Mapping[str, Any]] | None,
    chunks: Mapping[str, Mapping[str, Any]],
    facts: Sequence[Mapping[str, Any]],
    cap: int | None,
    count_many: Callable[[Sequence[str]], list[int]],
    tokenizer: str | None,
) -> dict[str, Any]:
    """§35.35 ③ 칸 — {rule, tokenizer, k_label, k_label_evidence, chunks, excluded, qa_tokens, src_tokens, ratio, qa_tokens_no_evidence, ratio_no_evidence,
    per_chunk{p10, p50, p90, zero_share}, bins, by_source, vs_plan{facts_per_chunk{p50, p90}, cap_hit, cap}}."""
    if not chunk_status:
        return {"rule": RULE, "status": "not_computable", "tokenizer": tokenizer,
                "why": "후보 산출 머리에 chunk_status 가 없음(qgen 판 1 산출) — 다룬 청크·제외 청크를 가를 수 없어 재지 않음(0 이 아님)"}  # fmt: skip
    excluded = dict.fromkeys(EXCLUDED_KEYS, 0)
    covered: list[str] = []
    src_of: dict[str, str] = {}
    for cid, v in sorted(chunk_status.items()):
        st = str(v.get("status"))
        if st.startswith("held_"):
            excluded["held"] += 1
        elif st in ("addenda", "prompt_too_long"):
            excluded[st] += 1
        else:
            covered.append(cid)
            src_of[cid] = str(
                v.get("source") or (chunks.get(cid) or {}).get("source") or "_no_source"
            )
    cov = set(covered)
    k_q, k_a, k_e = count_many([QA_Q, "\n" + QA_A, "\n" + QA_E])
    k_label = int(k_q) + int(k_a)
    texts: list[str] = []
    owner: list[tuple[str, str]] = []  # (청크 id, 조각 종류 q|e)
    for r in records:
        cid = str(((r.get("meta") or {}).get("gen") or {}).get("unit_id"))
        if cid not in cov:
            continue
        q, a, ev = pieces(r)
        texts += [q, a]
        owner += [(cid, "q"), (cid, "q")]
        if ev is not None:
            texts.append(ev)
            owner.append((cid, "e"))
    toks = count_many(texts) if texts else []
    n_items: Counter[str] = Counter()
    n_ev: Counter[str] = Counter()
    for r in records:
        cid = str(((r.get("meta") or {}).get("gen") or {}).get("unit_id"))
        if cid in cov:
            n_items[cid] += 1
            if pieces(r)[2] is not None:
                n_ev[cid] += 1
    q_main: Counter[str] = Counter()
    q_ev: Counter[str] = Counter()
    for (cid, kind), t in zip(owner, toks, strict=True):
        (q_main if kind == "q" else q_ev)[cid] += int(t)
    s_toks = count_many([str(chunks[c]["text"]) for c in covered]) if covered else []
    s_of = {c: int(t) for c, t in zip(covered, s_toks, strict=True)}
    q_of = {c: q_main[c] + k_label * n_items[c] + q_ev[c] + k_e * n_ev[c] for c in covered}
    q_noev = {c: q_main[c] + k_label * n_items[c] for c in covered}
    per = [(q_of[c] / s_of[c]) if s_of[c] else 0.0 for c in covered]
    bins = dict.fromkeys(BIN_NAMES, 0)
    for c in covered:
        bins[bin_of(q_of[c], s_of[c])] += 1
    by_src: dict[str, dict[str, Any]] = {}
    for c in covered:
        x = by_src.setdefault(src_of[c], {"chunks": 0, "qa_tokens": 0, "src_tokens": 0, "zero": 0})
        x["chunks"] += 1
        x["qa_tokens"] += q_of[c]
        x["src_tokens"] += s_of[c]
        x["zero"] += int(q_of[c] == 0)
    for x in by_src.values():
        x["ratio"] = _ratio(x["qa_tokens"], x["src_tokens"])
        x["zero_share"] = round(x.pop("zero") / x["chunks"], 6) if x["chunks"] else None
    planned = Counter(str(f.get("chunk_id")) for f in facts)
    fpc = [planned.get(c, 0) for c in covered]
    qa_sum, src_sum = sum(q_of.values()), sum(s_of.values())
    return {
        "rule": RULE, "tokenizer": tokenizer, "k_label": k_label, "k_label_evidence": int(k_e),
        "chunks": len(covered), "excluded": excluded,
        "qa_tokens": qa_sum, "src_tokens": src_sum, "ratio": _ratio(qa_sum, src_sum),
        "qa_tokens_no_evidence": sum(q_noev.values()), "ratio_no_evidence": _ratio(sum(q_noev.values()), src_sum),
        "per_chunk": {"p10": _q(per, 0.1), "p50": _q(per, 0.5), "p90": _q(per, 0.9),
                      "zero_share": round(sum(1 for c in covered if q_of[c] == 0) / len(covered), 6) if covered else None},
        "bins": bins,
        "by_source": dict(sorted(by_src.items())),
        "vs_plan": {"facts_per_chunk": {"p50": _q(fpc, 0.5), "p90": _q(fpc, 0.9)},
                    "cap_hit": sum(1 for n in fpc if cap is not None and n >= cap), "cap": cap,
                    "basis": "계획이 낸 사실 줄(facts — 코드 확인 탈락 포함) 청크별 수 · cap_hit = 그 수가 상한 profile.max_facts_per_chunk 이상인 다룬 청크 수"},
    }  # fmt: skip
