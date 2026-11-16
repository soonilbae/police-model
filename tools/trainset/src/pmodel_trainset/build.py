# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(D·B·V)
"""`build` 의 몸 — 후보 → 경계·판정 → 채널(지시학습·강화학습)별 레코드 · 장부 · measures(docs/tools/trainset.md §4·§5·§6.3·§7·§8.2).

순수 함수 `build(...)` — 같은 입력(학습 뷰 문서·원 정제 제외 표·경계 재료·파라미터)이면 같은 결과. 사후 검사 `trainset.rederive` 가 그대로 다시 부른다.
구현 회차 2 범위: 문서 과제 T6·T7·T8(판례)·T9·T10 · 경계 B1~B7 · 강화학습 문턱(우연 정답률 < 0.25). 선호 쌍(T3′)은 회차 3 — 지금 `pref` 는 늘 0 줄.

장부 단위 = (과제, 채널) 마다 후보 하나. 강화학습이 없는 과제(T6·T7)는 지시학습 채널만. in = out + Σdropped 이 채널마다·전체 닫힌다.
"""

from __future__ import annotations

import hashlib
import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from . import boundary as B
from . import doctasks as D
from . import nearhash as NH
from ._vendor import pmodel_verify as V
from ._vendor.pmodel_verify import norms as VN

#: 강화학습 우연 정답률 문턱(계약 §6.3 계약 상수 — 바꾸려면 계약 판)
CHANCE_MAX = 0.25
#: 열린 답(정확 일치) 과제의 우연 정답률(계약 §6.1 「열린 답이라 ≈ 0」)
CHANCE_OPEN = 0.0
#: 장부 dropped 의 이름(고정 순서 — 값 0 도 「재어 보니 0」으로 적음)
DROP_NAMES = B.BOUNDARY_DROPS + D.JUDGE_DROPS + D.RL_DROPS
#: 표본 단위(공통 §A7 — derive tasks.SAMPLE_FIELDS 와 같은 표)
SAMPLE_FIELDS = {
    "law_main": "법령키", "law_addenda": "법령키", "law_annex": "법령키", "precedent": "판례정보일련번호",
    "admrul_main": "행정규칙일련번호", "admrul_addenda": "행정규칙일련번호", "admrul_annex": "행정규칙일련번호",
}  # fmt: skip


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sample_docs(
    docs: list[dict[str, Any]], limit: int | None, input_is_sample: bool
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """derive tasks.sample_docs 와 같은 규칙 — 원천 단위(법령키·판례 일련번호) 해시 순 앞 N."""
    if limit is None:
        return docs, None

    def ukey(d: Mapping[str, Any]) -> str:
        meta = d.get("metadata") or {}
        f = SAMPLE_FIELDS.get(str(meta.get("doc_kind")))
        v = (meta.get("src") or {}).get(f) if f else None
        return str(v) if v not in (None, "") else str(d["id"])

    keys = sorted({ukey(d) for d in docs})
    if input_is_sample:
        return docs, {"limit": limit, "units_in": len(keys), "units_taken": len(keys)}
    take = set(sorted(keys, key=lambda k: sha("sample:" + k))[:limit])
    return [d for d in docs if ukey(d) in take], {
        "limit": limit,
        "units_in": len(keys),
        "units_taken": len(take),
    }


@dataclass
class Built:
    sft: list[dict[str, Any]] = field(default_factory=list)
    rl: list[dict[str, Any]] = field(default_factory=list)
    pref: list[dict[str, Any]] = field(default_factory=list)
    ran: set[str] = field(default_factory=set)
    found: Counter[str] = field(default_factory=Counter)
    #: (과제, 채널) → 이름 → 수
    dropped: dict[tuple[str, str], Counter[str]] = field(
        default_factory=lambda: defaultdict(Counter)
    )
    near_how: Counter[str] = field(default_factory=Counter)
    #: 강화학습 과제 → 우연 정답률(돌았는데 강화학습 후보가 0 이면 None)
    chance_of: dict[str, float | None] = field(default_factory=dict)
    sample: dict[str, Any] | None = None


def _meta(c: D.Cand, task_extra: Mapping[str, Any]) -> dict[str, Any]:
    qa: dict[str, Any] = {"question": c.question, "answer": c.answer}
    if c.title is not None and D.TASKS[c.task]["form"] == "mcq":
        qa["title"] = c.title
    task = {
        "family": D.TASKS[c.task]["family"],
        "form": D.TASKS[c.task]["form"],
        "share_tags": [],
        **task_extra,
    }
    return {
        "source": c.source,
        "source_doc_id": c.doc_id,
        "unit_key": c.unit_key,
        "group_id": f"doc:{c.doc_id}",
        "split": "train",
        "rule_version": D.RULE_VERSION,
        "qa": qa,
        "task": task,
        "qa_ref": None,
        "context": {"doc_id": c.doc_id, "mode": c.context_mode, "chars": c.context_chars},
        "exposure_key": f"{c.doc_id}#{c.unit_key}",
    }


def sft_record(c: D.Cand) -> dict[str, Any]:
    extra: dict[str, Any] = {}
    if c.polarity is not None:
        extra["polarity"] = c.polarity
    return {
        "id": c.rid,
        "task_name": c.task,
        "messages": [
            {"role": "user", "content": c.sft_user},
            {"role": "assistant", "content": c.sft_assistant},
        ],
        "meta": _meta(c, extra),
    }


def rl_record(c: D.Cand, chance: float) -> dict[str, Any]:
    spec = D.TASKS[c.task]["rl"]
    info = V.REGISTRY[spec["ref"]]
    meta = _meta(c, {"chance": chance})
    meta["context"] = (
        {"doc_id": c.doc_id, "mode": "none", "chars": 0}
        if c.context_mode == "none"
        else {"doc_id": c.doc_id, "mode": c.context_mode, "chars": c.context_chars}
    )
    meta["reward"] = {
        "verifier_ref": info.ref,
        "verifier_sha256": info.source_sha256,
        "family": info.family,
        "expected": c.rl_expected,
        "args": dict(spec["args"]),
    }
    return {
        "id": c.rid,
        "task_name": c.task,
        "messages": [{"role": "user", "content": str(c.rl_user)}],
        "meta": meta,
    }


def set_chance(expected: list[list[str]]) -> float:
    """집합 과제의 우연 정답률 — 「가장 흔한 집합을 늘 답함」 전략의 기대 F1(계약 §6.3). 같은 수면 열쇠 글 순으로 앞."""
    if not expected:
        return 0.0
    keysets = [frozenset(VN.item_keys(e, "article")) for e in expected]
    cnt = Counter(keysets)
    top = min(cnt, key=lambda s: (-cnt[s], sorted(s)))
    return round(sum(VN.f1(set(top), set(s)) for s in keysets) / len(keysets), 6)


def in_prompt(answer: str, prompt: str) -> bool:
    """정규화(norm-1)한 정답 글이 정규화한 프롬프트에 있나 — 빈 정답은 거짓."""
    a = NH.norm(answer)
    return bool(a) and a in NH.norm(prompt)


def candidates(
    docs: Iterable[Mapping[str, Any]], tasks: set[str], seed: int, bd: B.Boundary
) -> Iterable[tuple[D.Cand, set[str]]]:
    """(후보, 그 문서의 B1′ 조 열쇠) — 법령 문서는 보존 조(v0·v0.1)의 오답 보기를 다시 골라 둠."""
    for doc in docs:
        kind = (doc.get("metadata") or {}).get("doc_kind")
        if kind == "precedent":
            for c in D.precedent_cands(doc, tasks):
                yield c, set()
        elif kind == "law_main":
            did = str(doc["id"])
            held = bd.held.held_items_of(
                did
            )  # B1′ = 보존 목록(v0)의 조문 문항 — derive 평가 후보와 같은 목록
            wrong = D.held_wrong_of(did, str(doc.get("text") or ""), held) if held else set()
            for c in D.law_cands(doc, tasks, seed):
                yield c, wrong


def build(
    docs: list[dict[str, Any]],
    orig_excluded: Mapping[str, str | None],
    bd: B.Boundary,
    tasks: list[str],
    *,
    seed: int,
    limit: int | None,
    input_is_sample: bool,
) -> Built:
    """docs = 학습 뷰 문서(prepview train=True — 표시로 빠진 문서는 labels.exclude_reason 이 참). orig_excluded = 원 정제 산출의 제외 사유 표."""
    o = Built()
    docs, o.sample = sample_docs(sorted(docs, key=lambda d: d["id"]), limit, input_is_sample)
    want = set(tasks)
    kinds = {str((d.get("metadata") or {}).get("doc_kind")) for d in docs}
    o.ran = {t for t in want if D.TASKS[t]["kind"] in kinds}
    view_out = {
        str(d["id"]) for d in docs if (d.get("labels") or {}).get("exclude_reason") is not None
    }
    rl_keep: dict[str, list[D.Cand]] = defaultdict(list)
    for c, wrong in candidates(docs, want, seed, bd):
        o.found[c.task] += 1
        has_rl = D.TASKS[c.task]["rl"] is not None
        chans = ("sft", "rl") if has_rl else ("sft",)
        why: str | None
        if orig_excluded.get(c.doc_id) is not None:
            why = "excluded_upstream"
        else:
            why = bd.by_unit(c.doc_id, c.unit_key, wrong) or c.reason
        if why is None:
            why, how = bd.by_text(c.question, c.answer, c.title, c.options)
            if how is not None:
                o.near_how[how] += 1
        if why is None and c.doc_id in view_out:
            why = "marked"
        if why is not None:
            for ch in chans:
                o.dropped[(c.task, ch)][why] += 1
            continue
        o.sft.append(sft_record(c))
        if not has_rl:
            continue
        if c.rl_reason is not None:
            o.dropped[(c.task, "rl")][c.rl_reason] += 1
        elif in_prompt(D.answer_text(c.rl_expected), str(c.rl_user)):
            o.dropped[(c.task, "rl")]["rl_answer_in_prompt"] += 1
        else:
            rl_keep[c.task].append(c)
    for task in sorted(rl_keep):
        cs = rl_keep[task]
        spec = D.TASKS[task]["rl"]
        chance = (
            set_chance([c.rl_expected for c in cs]) if spec["ref"] == "set-f1-1" else CHANCE_OPEN
        )
        o.chance_of[task] = chance
        if chance >= CHANCE_MAX:
            o.dropped[(task, "rl")]["chance_too_high"] += len(cs)
            continue
        o.rl += [rl_record(c, chance) for c in cs]
    for t in o.ran:
        if D.TASKS[t]["rl"] is not None and t not in o.chance_of:
            o.chance_of[t] = None
    o.sft.sort(key=lambda r: r["id"])
    o.rl.sort(key=lambda r: r["id"])
    return o


def _quantiles(xs: list[int]) -> dict[str, Any]:
    if not xs:
        return {"min": None, "p50": None, "max": None}
    return {"min": min(xs), "p50": statistics.median_low(xs), "max": max(xs)}


def measures(o: Built, tasks: list[str], verifier_refs: Iterable[str]) -> dict[str, Any]:
    """build 의 measures(계약 §8.2) — 돌지 않은 과제는 키 없음, 해당 과제가 하나도 돌지 않은 칸은 null(재지 않음)."""
    ran = [t for t in tasks if t in o.ran]
    chans = {t: (("sft", "rl") if D.TASKS[t]["rl"] is not None else ("sft",)) for t in ran}
    by_input = {}
    for t in ran:
        for ch in chans[t]:
            drop = o.dropped.get((t, ch), Counter())
            n_out = sum(1 for r in (o.sft if ch == "sft" else o.rl) if r["task_name"] == t)
            by_input[f"{t}.{ch}"] = {
                "in": int(o.found.get(t, 0)),
                "out": n_out,
                "dropped": {n: int(drop.get(n, 0)) for n in DROP_NAMES},
            }
    total_drop: Counter[str] = Counter()
    for v in by_input.values():
        total_drop.update(v["dropped"])
    ledger = {
        "in": sum(v["in"] for v in by_input.values()),
        "out": sum(v["out"] for v in by_input.values()),
        "dropped": {n: int(total_drop.get(n, 0)) for n in DROP_NAMES},
        "by_input": by_input,
    }
    items = {}
    for t in ran:
        sft_drop = o.dropped.get((t, "sft"), Counter())
        rl_drop = o.dropped.get((t, "rl"), Counter())
        held = {n: int(v) for n, v in sorted(sft_drop.items()) if v}
        if D.TASKS[t]["rl"] is not None:
            held |= {f"rl:{n}": int(rl_drop[n]) for n in D.RL_DROPS if rl_drop.get(n)}
        items[t] = {
            "candidates": int(o.found.get(t, 0)),
            "sft": sum(1 for r in o.sft if r["task_name"] == t),
            "rl": sum(1 for r in o.rl if r["task_name"] == t) if D.TASKS[t]["rl"] else None,
            "pref": None,
            "held": held,
        }
    pol_tasks = [t for t in ran if D.TASKS[t]["form"] == "polarity"]
    polarity = (
        {
            t: dict(
                sorted(
                    Counter(
                        r["meta"]["task"]["polarity"] for r in o.sft if r["task_name"] == t
                    ).items()
                )
            )
            for t in pol_tasks
        }
        if pol_tasks
        else None
    )
    mcq_tasks = [t for t in ran if D.TASKS[t]["form"] == "mcq"]
    answer_position = (
        {
            t: dict(
                sorted(
                    Counter(
                        r["messages"][-1]["content"][:1] for r in o.sft if r["task_name"] == t
                    ).items()
                )
            )
            for t in mcq_tasks
        }
        if mcq_tasks
        else None
    )
    ctx: dict[str, list[int]] = defaultdict(list)
    for r in o.sft:
        c = r["meta"]["context"]
        ctx[c["mode"]].append(int(c["chars"]))
    boundary = {name: 0 for name in B.BOUNDARY_OF.values()}
    by_task: dict[str, dict[str, int]] = {}
    for t in ran:
        drop = o.dropped.get((t, "sft"), Counter())
        by_task[t] = {n: int(drop.get(n, 0)) for n in B.BOUNDARY_OF}
        for n, code in B.BOUNDARY_OF.items():
            boundary[code] += int(drop.get(n, 0))
    boundary["excluded_upstream"] = sum(
        int(o.dropped.get((t, "sft"), Counter()).get("excluded_upstream", 0)) for t in ran
    )
    boundary["near_how"] = dict(sorted(o.near_how.items()))
    boundary["by_task"] = by_task
    # 지문 없는 꼴에서 정답이 질문(meta.qa.question — 보기 줄은 빼고: 4지 보기에는 정답이 늘 있음)에 든 수(계약 §5.1 — 셈만)
    aip = {
        t: sum(
            1
            for r in o.sft
            if r["task_name"] == t
            and r["meta"]["context"]["mode"] == "none"
            and in_prompt(r["meta"]["qa"]["answer"], r["meta"]["qa"]["question"])
        )
        for t in ran
    }
    vcount = Counter(r["meta"]["reward"]["verifier_ref"] for r in o.rl)
    rl_ran = [t for t in ran if D.TASKS[t]["rl"] is not None]
    return {
        "trainset.items": items,
        "trainset.ledger": ledger,
        "trainset.polarity": polarity,
        "trainset.chance": {t: o.chance_of.get(t) for t in rl_ran} if rl_ran else None,
        "trainset.answer_position": answer_position,
        "trainset.share_tags": dict(
            sorted(
                Counter(n for r in o.sft + o.rl for n in r["meta"]["task"]["share_tags"]).items()
            )
        ),
        "trainset.context": {
            m: {"n": len(v), "chars": _quantiles(v)} for m, v in sorted(ctx.items())
        },
        "trainset.boundary": boundary,
        "trainset.verifiers": {ref: int(vcount.get(ref, 0)) for ref in sorted(set(verifier_refs))}
        if rl_ran
        else None,
        "trainset.evidence_chars": None,  # 근거 발췌를 싣는 과제(T1 — 회차 3)가 이 판에 없음
        "trainset.answer_in_prompt": aip,
        "trainset.rule_calc": None,  # 규칙 계산 과제(T14 — 회차 5)
        "trainset.pairs": None,  # 선호 쌍(T3′ — 회차 3)
        "trainset.review": None,  # 검수 관문(T12·T14 — 회차 4·5)
    }
