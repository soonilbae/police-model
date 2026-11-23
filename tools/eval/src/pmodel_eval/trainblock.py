# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(N)
"""규칙 `tb-1` — 외부 벤치 차단 목록의 파생 층 열쇠 짓기(docs/tools/eval.md §21.2.3 ①~④ · §34.3 — 순수 함수, 입출력 없음).

열쇠 = pbench 차단 목록과 같은 두 가지(`blocknorm` = pbench `norm.py` 의 바이트 사본 — 시험이 pbench·mix 사본과 대조):
  question        = sha256(norm-1(질문 글))
  question_answer = sha256(norm-1(질문 글) + "␞" + norm-1(정답 글))
`title_answer` 는 짓지 않는다(반입 기록에 생산자가 따로 적은 제목 칸이 없음).

1. 벤치 문항(반입 qa_jsonl 의 **모든 기록** — 원천 제외 표시가 있어도 넣음, 보수 쪽):
   - 질문 글: `kind = dialogue` 면 첫 사용자 발화(mix 규칙 bm-1 과 같은 자리), 아니면 `prompt.question` → 비면 `prompt.instruction`.
     정규화 뒤 빈 글은 질문이 없는 것으로 셈(빈 글의 열쇠는 문장 부호·공백뿐인 학습 발화를 모두 막음 — 설계 범위 안의 결정).
     질문이 없으면 열쇠 없이 `no_question`(원천 제외 표시가 없는 기록) / `no_question_excluded`(있는 기록).
   - 정답 글: `answer.text`(보기 꼴은 정답 보기 글 — pbench `final` 이 외부 문항에서 파생 줄을 짓는 읽기), 비고 보기 꼴이면 `prompt.options[choice_index].text`.
     없으면(지시 따르기 등) 질문 열쇠만 짓고 `no_answer` 로 셈.
   - **흔한 질문**: 한 원천 안에서 같은 정규화 질문이 정규화 정답이 다른 기록 둘 이상에 나오면 그 질문은 `question` 열쇠를 짓지 않고
     `question_answer` 만(정답 없는 기록은 이 규칙 밖 — 질문 열쇠가 유일한 열쇠라 되풀이돼도 지음). `generic_question_keys` = 줄인 질문 열쇠 수.
2. 묶음 문항(held_suite 줄의 `block_view{question, answer}`): 모두 두 열쇠(흔한 질문 규칙 없음), `answer` 가 null 이면 질문 열쇠만.
   같은 문항 id 의 여러 줄(줄 과제마다 한 줄)은 같은 글이라 한 번만 셈.
3. 같은 열쇠는 한 줄 — item_id 가 가장 작은 것(item_id = 반입 기록 id 또는 묶음 문항 id). 되풀이 수 = `key_collisions`.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import blocknorm as N

RULE = "tb-1"
KINDS = ("question", "question_answer")
QUESTION_FROM = ("question", "instruction", "dialogue")


def _text(x: Any) -> str | None:
    return x if isinstance(x, str) and x != "" else None


def question_of(rec: Mapping[str, Any]) -> tuple[str | None, str | None]:
    """(질문 글, 어디서 — question|instruction|dialogue). 정규화 뒤 빈 글이면 (None, None)."""
    q: str | None = None
    how: str | None = None
    if rec.get("kind") == "dialogue":
        dlg = rec.get("dialogue") or {}
        for m in (dlg.get("messages") if isinstance(dlg, Mapping) else None) or []:
            if isinstance(m, Mapping) and m.get("role") == "user" and _text(m.get("text")):
                q, how = str(m["text"]), "dialogue"
                break
    else:
        pr = rec.get("prompt") or {}
        if _text(pr.get("question")) is not None:
            q, how = str(pr["question"]), "question"
        elif _text(pr.get("instruction")) is not None:
            q, how = str(pr["instruction"]), "instruction"
    if q is None or N.norm(q) == "":
        return None, None
    return q, how


def answer_of(rec: Mapping[str, Any]) -> str | None:
    """정답 글 — answer.text, 비면 보기 꼴의 정답 보기 글. 정규화 뒤 빈 글이면 None."""
    an = rec.get("answer") or {}
    a = _text(an.get("text"))
    if a is None:
        ci = an.get("choice_index")
        opts = (rec.get("prompt") or {}).get("options") or []
        if type(ci) is int and 0 <= ci < len(opts) and isinstance(opts[ci], Mapping):
            a = _text(opts[ci].get("text"))
    if a is None or N.norm(a) == "":
        return None
    return a


def _excluded(rec: Mapping[str, Any]) -> bool:
    return (rec.get("triage") or {}).get("exclude_reason") is not None


def quartiles(xs: Sequence[int]) -> list[int] | None:
    """[25%, 50%, 75%, 최대] — 가까운 순위(nearest-rank) 정수. 값이 없으면 None(0 이 아님)."""
    if not xs:
        return None
    s = sorted(xs)
    n = len(s)
    return [s[max(0, -(-n * p // 100) - 1)] for p in (25, 50, 75)] + [s[-1]]


@dataclass
class SourceStat:
    records: int = 0
    keys: dict[str, int] = field(default_factory=lambda: dict.fromkeys(KINDS, 0))
    question_from: dict[str, int] = field(default_factory=lambda: dict.fromkeys(QUESTION_FROM, 0))
    no_question: int = 0
    no_question_excluded: int = 0
    no_answer: int = 0
    generic_question_keys: int = 0
    question_chars_quartiles: list[int] | None = None

    def doc(self) -> dict[str, Any]:
        return {
            "records": self.records,
            "keys": dict(self.keys),
            "question_from": dict(self.question_from),
            "no_question": self.no_question,
            "no_question_excluded": self.no_question_excluded,
            "no_answer": self.no_answer,
            "generic_question_keys": self.generic_question_keys,
            "question_chars_quartiles": self.question_chars_quartiles,
        }


def source_rows(
    records: Sequence[Mapping[str, Any]],
) -> tuple[list[tuple[str, str, str]], SourceStat]:
    """반입 하나(원천 하나)의 (열쇠, kind, item_id) 줄(같은 열쇠 여러 번 그대로)과 셈."""
    st = SourceStat()
    entries: list[tuple[str, str, str | None, str]] = []  # (id, 질문, 정답|None, 정규화 질문)
    lens: list[int] = []
    for r in records:
        st.records += 1
        q, how = question_of(r)
        if q is None:
            if _excluded(r):
                st.no_question_excluded += 1
            else:
                st.no_question += 1
            continue
        assert how is not None
        st.question_from[how] += 1
        qn = N.norm(q)
        lens.append(len(qn))
        entries.append((str(r["id"]), q, answer_of(r), qn))
    answers: dict[str, set[str]] = defaultdict(set)
    for _id, _q, a, qn in entries:
        if a is not None:
            answers[qn].add(N.norm(a))
    generic = {qn for qn, s in answers.items() if len(s) >= 2}
    st.generic_question_keys = len(generic)
    rows: list[tuple[str, str, str]] = []
    for iid, q, a, qn in entries:
        if a is None:
            st.no_answer += 1
            rows.append((N.key_question(q), "question", iid))
            continue
        if qn not in generic:
            rows.append((N.key_question(q), "question", iid))
        rows.append((N.key_question_answer(q, a), "question_answer", iid))
    for kind in KINDS:
        st.keys[kind] = len({k for k, kd, _i in rows if kd == kind})
    st.question_chars_quartiles = quartiles(lens)
    return rows, st


def suite_rows(
    lines: Sequence[Mapping[str, Any]],
) -> tuple[list[tuple[str, str, str]], dict[str, Any]]:
    """묶음 하나의 줄(같은 문항 id 의 여러 줄은 한 번)과 셈 {items, keys{…}, no_question}."""
    seen: set[tuple[str, str, str | None]] = set()
    rows: list[tuple[str, str, str]] = []
    ids: set[str] = set()
    no_q = 0
    for ln in lines:
        bv = ln.get("block_view") or {}
        iid = str(ln.get("id"))
        q = _text(bv.get("question")) if isinstance(bv, Mapping) else None
        a = _text(bv.get("answer")) if isinstance(bv, Mapping) else None
        if iid in ids and (iid, q or "", a) in seen:
            continue
        ids.add(iid)
        seen.add((iid, q or "", a))
        if q is None or N.norm(q) == "":
            no_q += 1
            continue
        rows.append((N.key_question(q), "question", iid))
        if a is not None and N.norm(a) != "":
            rows.append((N.key_question_answer(q, a), "question_answer", iid))
    keys = {kind: len({k for k, kd, _i in rows if kd == kind}) for kind in KINDS}
    return rows, {"items": len(ids), "keys": keys, "no_question": no_q}


def merge(row_sets: Sequence[Sequence[tuple[str, str, str]]]) -> tuple[list[dict[str, str]], int]:
    """같은 열쇠는 한 줄(item_id 가 가장 작은 것) — (열쇠 순 줄, 되풀이 수)."""
    best: dict[str, tuple[str, str]] = {}
    n = 0
    for rows in row_sets:
        for key, kind, iid in rows:
            n += 1
            old = best.get(key)
            if old is None or iid < old[1]:
                best[key] = (kind, iid)
    out = [{"key": k, "kind": v[0], "item_id": v[1]} for k, v in sorted(best.items())]
    return out, n - len(out)


@dataclass
class Built:
    derived: list[dict[str, str]]
    by_source: dict[str, SourceStat]
    by_suite: dict[str, dict[str, Any]]
    key_collisions: int


def build(
    benches: Sequence[tuple[str, Sequence[Mapping[str, Any]]]],
    suites: Sequence[tuple[str, Sequence[Mapping[str, Any]]]],
) -> Built:
    """benches = [(원천, 기록)] · suites = [(과제, 줄)] → 파생 층 줄 + 셈."""
    sets: list[list[tuple[str, str, str]]] = []
    by_source: dict[str, SourceStat] = {}
    by_suite: dict[str, dict[str, Any]] = {}
    for src, recs in benches:
        rows, st = source_rows(recs)
        sets.append(rows)
        by_source[src] = st
    for task, lines in suites:
        rows, st2 = suite_rows(lines)
        sets.append(rows)
        by_suite[task] = st2
    derived, coll = merge(sets)
    return Built(derived, by_source, by_suite, coll)


def recount(
    benches: Sequence[tuple[str, Sequence[Mapping[str, Any]]]],
    suites: Sequence[tuple[str, Sequence[Mapping[str, Any]]]],
) -> dict[str, tuple[str, str]]:
    """종료 검사 eval.trainblock_covers 의 다시 셈 — `build` 를 부르지 않고 규칙 1~3 을 따로 적은 것. {열쇠: (kind, item_id)}."""
    want: dict[str, tuple[str, str]] = {}

    def put(key: str, kind: str, iid: str) -> None:
        if key not in want or iid < want[key][1]:
            want[key] = (kind, iid)

    for _src, recs in benches:
        pairs: list[tuple[str, str, str | None]] = []
        for r in recs:
            q, _how = question_of(r)
            if q is not None:
                pairs.append((str(r["id"]), q, answer_of(r)))
        seen_ans: Counter[str] = Counter(
            N.norm(q) for q, an in {(N.norm(q), N.norm(a)) for _i, q, a in pairs if a is not None}
        )
        for iid, q, a in pairs:
            if a is None or seen_ans[N.norm(q)] < 2:
                put(N.key_question(q), "question", iid)
            if a is not None:
                put(N.key_question_answer(q, a), "question_answer", iid)
    for _task, lines in suites:
        for ln in lines:
            bv = ln.get("block_view") or {}
            q, a = _text(bv.get("question")), _text(bv.get("answer"))
            if q is None or N.norm(q) == "":
                continue
            put(N.key_question(q), "question", str(ln["id"]))
            if a is not None and N.norm(a) != "":
                put(N.key_question_answer(q, a), "question_answer", str(ln["id"]))
    return want


def measure(b: Built, *, registry: str | None) -> dict[str, Any]:
    return {
        "rule": RULE,
        "norm_version": N.NORM_VERSION,
        "by_source": {k: v.doc() for k, v in sorted(b.by_source.items())},
        "by_suite": {k: dict(v) for k, v in sorted(b.by_suite.items())},
        "registry": registry,
        "key_collisions": b.key_collisions,
        "derived_total": len(b.derived),
        "by_kind": {kind: sum(1 for r in b.derived if r["kind"] == kind) for kind in KINDS},
    }


def header(b: Built, inputs: Sequence[Mapping[str, str]]) -> dict[str, Any]:
    """blocklist.json — types 그대로 네 칸."""
    return {
        "norm_version": N.NORM_VERSION,
        "key_rule": N.KEY_RULE,
        "layers": {"ids": 0, "derived": len(b.derived)},
        "inputs": [dict(x) for x in inputs],
    }
