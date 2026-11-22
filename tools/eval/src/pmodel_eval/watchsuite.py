# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(P)
"""망각 감시 생성 채점 묶음(eval_suite) 짓기 — 순수 파이썬(docs/tools/eval.md §31 · 규칙 ws-1 = rules/watchsuite.json).

입력 = 일반 능력 감시 벤치 반입(qa_jsonl) **하나**(원천 하나) → 그 원천에서 망각 문항 규칙 fp-1 이 경보 평균에 넣는 벤치(in_alarm_avg = true —
원천마다 정확히 하나) 의 문항을 eval_suite 문항으로. 고르기는 probe.build 를 그대로 부른다(같은 기본 거름·MMLU-Pro 층화·제외 목록·벤치 배정 —
probe 의 그 벤치 문항과 같은 집합에서 출발). 그 위에 ws-1 이 하는 일: 질문 글 다듬기(question_cut 원천만) · 타입 검사에 걸리는 문항을 사유로 뺌 ·
보기 순서는 원천 그대로 · 과제 이름 = 벤치 이름(묶음 하나 = 벤치 하나 — sft 정식 판정·validity 의 「벤치 = 결과 묶음 하나」).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import probe as P

RULE_FILE = Path(__file__).resolve().parent / "rules" / "watchsuite.json"
LETTERS = "ABCDEFGHIJ"
#: 장부 dropped 의 칸(늘 모두 적음 — 센 0 과 안 센 칸을 구분하지 않아도 되게, 이 명령이 세는 사유 전부)
DROP_REASONS = (
    "not_choice",
    "triage_excluded",
    "not_stratified",
    "qc_excluded",
    "qc_unchecked",
    "unassigned",
    "qc_unit_failed",
    "other_bench",
    "origin_not_allowed",
    "stem_unparsed",
    "duplicate_options",
    "answer_in_question",
    "beyond_limit",
)
#: 고르기(fp-1) 단계의 사유 — probe.build 가 셈
SELECT_REASONS = (
    "not_choice",
    "triage_excluded",
    "not_stratified",
    "qc_excluded",
    "qc_unchecked",
    "unassigned",
    "qc_unit_failed",
)


@dataclass(frozen=True)
class Rule:
    doc: dict[str, Any]
    sha256: str

    @property
    def name(self) -> str:
        return str(self.doc["rule"])


def rule() -> Rule:
    raw = RULE_FILE.read_bytes()
    return Rule(json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest())


def ws(s: str) -> str:
    """공백 정규화 — suitecheck(item.answer_not_in_prompt)와 같은 식."""
    return " ".join(str(s).split())


def target_bench(src: str, fp: P.Rule | None = None) -> dict[str, Any] | None:
    """원천 → 그 원천의 경보 평균 벤치(fp-1 watch 규칙의 in_alarm_avg = true 벤치). 원천이 규칙에 없으면 None.
    원천마다 정확히 하나가 아니면 ValueError(규칙 결함)."""
    fp = fp or P.rule()
    for s in fp.doc["watch"]:
        if str(s["source"]) != src:
            continue
        hits = [b for b in s["benches"] if b.get("in_alarm_avg")]
        if len(hits) != 1:
            raise ValueError(
                f"규칙 {fp.name} 에서 원천 {src} 의 경보 평균 벤치가 {len(hits)}개 — 하나여야 함"
            )
        return dict(hits[0])
    return None


def known_sources(fp: P.Rule | None = None) -> list[str]:
    fp = fp or P.rule()
    return sorted(str(s["source"]) for s in fp.doc["watch"])


def cut_spec(src: str, r: Rule) -> dict[str, Any] | None:
    return next((dict(c) for c in r.doc.get("question_cut") or [] if c["source"] == src), None)


def cut_question(q: str, options: Sequence[str], spec: Mapping[str, Any]) -> str | None:
    """question_cut — 표지 줄(「### 선택지:」)이 정확히 하나이고 그 아래가 「(A) 보기0 (B) 보기1 …」(공백 정규화)로 시작하면 표지 줄 앞까지(끝 공백 뺌).
    아니면 None(stem_unparsed)."""
    pat = re.compile(r"(?:^|\n)[ \t]*" + re.escape(str(spec["marker"])) + r"[ \t]*(?:\n|$)")
    ms = list(pat.finditer(q))
    if len(ms) != 1:
        return None
    head, tail = q[: ms[0].start()].rstrip(), q[ms[0].end() :]
    if str(spec.get("verify")) == "options_listed":
        want = ws(" ".join(f"({LETTERS[j]}) {t}" for j, t in enumerate(options)))
        if not ws(tail).startswith(want):
            return None
    return head if head.strip() else None


def item_of(
    rec: Mapping[str, Any], bench: str, spec: Mapping[str, Any] | None, r: Rule
) -> tuple[dict[str, Any] | None, str | None]:
    """반입 기록(기본 거름 통과분) → (eval_suite 문항, None) 또는 (None, 사유). 보기 순서는 원천 그대로."""
    origin = (r.doc.get("origin_map") or {}).get(
        str((rec.get("metadata") or {}).get("origin_method"))
    )
    if origin not in ("human", "derived"):
        return None, "origin_not_allowed"
    q = str(rec["prompt"]["question"])
    raw_opts = list(rec["prompt"]["options"])
    texts = [str(o["text"]) for o in raw_opts]
    if spec is not None:
        cut = cut_question(q, texts, spec)
        if cut is None:
            return None, "stem_unparsed"
        q = cut
    if len(set(texts)) != len(texts):
        return None, "duplicate_options"
    ci = int(rec["answer"]["choice_index"])
    ans = texts[ci]
    if ws(ans) and ws(ans) in ws(q):
        return None, "answer_in_question"
    opts = [  # key = 원천 보기 자리(반입 src_pos — pbench holdout 과 같은 칸), 없으면 순번
        {"text": t, "key": o["src_pos"] if isinstance(o.get("src_pos"), int) else j}
        for j, (t, o) in enumerate(zip(texts, raw_opts, strict=True))
    ]
    exp = r.doc["exposure"]
    return {
        "id": str(rec["id"]),
        "task": bench,
        "item_origin": origin,
        "record_source": "human",
        "reviewed_by": None,
        "source": str(rec.get("source")),
        "source_doc_id": None,
        "unit_key": None,
        "group_id": str(rec.get("group_id") or rec["id"]),
        "prompt": {"question": q, "options": opts},
        "answer": {"choice_index": ci, "text": ans},
        "scoring": "choice",
        "exposure": {"question": str(exp["question"]), "source_text": str(exp["source_text"])},
    }, None


@dataclass
class Built:
    source: str
    bench: dict[str, Any]
    items: list[dict[str, Any]] = field(default_factory=list)
    subsets: Counter[str] = field(
        default_factory=Counter
    )  # 낸 문항의 원천 하위(fp-1 subset_field) 분포
    dropped: Counter[str] = field(default_factory=Counter)
    candidates: int = 0
    selected: int = 0  # fp-1 이 이 벤치에 배정한 문항 수(타입 거름 전) = probe 의 같은 벤치 문항 수(limit·길이 거름 전)
    cut: int = 0  # 질문 글을 다듬은 문항 수(낸 문항 가운데)
    bench_excluded: str | None = (
        None  # fp-1 이 이 벤치를 뺀 사유(qc_unit_failed 등) — 있으면 문항 0
    )


def build(
    recs: Sequence[Mapping[str, Any]],
    src: str,
    *,
    qc_drop: Callable[[Sequence[Mapping[str, Any]]], dict[str, str]] | None,
    checked_sources: Iterable[str] = (),
    qc_seed: str | None,
    qc_units: Mapping[str, bool | None] | None = None,
    limit: int | None = None,
    r: Rule | None = None,
) -> Built:
    """원천 하나의 반입 기록(id 순) → 묶음 문항(id 순). limit = 타입 거름 뒤 id 순 앞 N(표본)."""
    r = r or rule()
    fp = P.rule()
    bench = target_bench(src, fp)
    if bench is None:
        raise ValueError(
            f"원천 {src} 가 망각 문항 규칙 {fp.name} 에 없음(받는 원천: {known_sources(fp)})"
        )
    name = str(bench["name"])
    b = P.build(
        {src: recs},
        [],
        r=fp,
        qc_drop=qc_drop,
        checked_sources=checked_sources,
        qc_seed=qc_seed,
        qc_units=qc_units,
    )
    out = Built(source=src, bench=bench)
    out.candidates = len(recs)
    for k in SELECT_REASONS:
        out.dropped[k] += int(b.dropped.get(k, 0))
    out.bench_excluded = b.excluded.get(name) if b.excluded.get(name) != "input_not_given" else None
    by_id = {str(x["id"]): x for x in recs}
    src_rule = next(s for s in fp.doc["watch"] if str(s["source"]) == src)
    spec = cut_spec(src, r)
    picked: list[tuple[dict[str, Any], str]] = []
    for e in b.entries:  # (bench, item_id) 순
        if e.part != "forgetting_watch" or e.source != src:
            continue
        if e.bench != name:
            out.dropped["other_bench"] += 1
            continue
        out.selected += 1
        rec = by_id[e.item_id]
        it, why = item_of(rec, name, spec, r)
        if it is None:
            out.dropped[str(why)] += 1
            continue
        sub = P.field_of(rec, str(src_rule["subset_field"]))
        picked.append((it, "" if sub is None else str(sub)))
        if spec is not None and it["prompt"]["question"] != rec["prompt"]["question"]:
            out.cut += 1
    picked.sort(key=lambda x: x[0]["id"])
    if limit is not None and len(picked) > limit:
        out.dropped["beyond_limit"] += len(picked) - limit
        dropped_cut = sum(
            1
            for it, _s in picked[limit:]
            if spec is not None
            and it["prompt"]["question"] != by_id[it["id"]]["prompt"]["question"]
        )
        out.cut -= dropped_cut
        picked = picked[:limit]
    out.items = [it for it, _s in picked]
    out.subsets = Counter(s for _it, s in picked)
    return out


def position_counts(items: Sequence[Mapping[str, Any]]) -> list[int]:
    k = max((len(it["prompt"]["options"]) for it in items), default=0)
    pc = [0] * k
    for it in items:
        pc[int(it["answer"]["choice_index"])] += 1
    return pc


def suite_doc(
    built: Built, *, qc_seed: str | None, inputs: Sequence[Mapping[str, str]], r: Rule | None = None
) -> dict[str, Any]:
    """suite.json — types eval_suite 의 다섯 칸(tier·suite_rules_version·seed·tasks·inputs) + purpose·watch(이 묶음의 뜻)."""
    r = r or rule()
    fp = P.rule()
    name = str(built.bench["name"])
    return {
        "tier": str(r.doc["tier"]),
        "suite_rules_version": r.name,
        "seed": qc_seed,
        "tasks": {
            name: {
                "n": len(built.items),
                "scoring": "choice",
                "position_counts": position_counts(built.items),
            }
        }
        if built.items
        else {},
        "inputs": [dict(x) for x in inputs],
        "purpose": "forgetting_watch",
        "watch": {
            "rule": r.name,
            "rule_sha256": r.sha256,
            "select_rule": fp.name,
            "select_rule_sha256": fp.sha256,
            "source": built.source,
            "bench": name,
            "in_alarm_avg": True,
            "subset_rule": str(built.bench["subset_rule"]),
            "option_order": "source",
            "item_origin": dict(
                sorted(Counter(str(it["item_origin"]) for it in built.items).items())
            ),
        },
    }


def measure(
    built: Built, *, qc_content_ids: Sequence[str], r: Rule | None = None
) -> dict[str, Any]:
    r = r or rule()
    fp = P.rule()
    return {
        "rule": r.name,
        "rule_sha256": r.sha256,
        "select_rule": fp.name,
        "select_rule_sha256": fp.sha256,
        "source": built.source,
        "bench": str(built.bench["name"]),
        "items": len(built.items),
        "selected": built.selected,
        "question_cut": built.cut,
        "by_subset": dict(sorted(built.subsets.items())),
        "position_counts": position_counts(built.items),
        "item_origin": dict(sorted(Counter(str(it["item_origin"]) for it in built.items).items())),
        "options_per_item": dict(
            sorted(Counter(str(len(it["prompt"]["options"])) for it in built.items).items())
        ),
        "ledger": {
            "unit": "문항",
            "in": built.candidates,
            "out": len(built.items),
            "dropped": {k: int(built.dropped.get(k, 0)) for k in DROP_REASONS},
        },
        "qc": {"content_ids": list(qc_content_ids), "applied": bool(qc_content_ids)},
    }
