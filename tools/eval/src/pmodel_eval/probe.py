# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(S·FQ·QU)
"""망각 문항(forgetting_probe) 짓기 — 순수 파이썬(docs/tools/eval.md §30 · cpt.md §15.8 · §15.8a · types.toml forgetting_probe).

규칙 판 `fp-1`(rules/probe.json — 바이트 정본, sha256 = probe.json 의 rule_sha256 이 아니라 measure eval.probe.rule_sha256):
- **일반 능력 감시**(part = forgetting_watch): 반입 벤치(qa_jsonl)마다 기본 거름(객관식·보기 둘 이상·정답 자리 안·triage 제외 없음) →
  (MMLU-Pro) 품질 확인 시트와 같은 층화 고르기(finalqc.build_bench — 같은 씨앗이면 같은 2,000) → 품질 확인 제외 목록 적용(qcuse.plan —
  전수 정책이면 통과분만, 표본 정책이면 제외 줄만 뺌) → 규칙의 벤치 조건(앞 벤치부터 첫 일치)에 배정. 법률 하위는 따로 벤치(in_alarm_avg = false).
- **개발 묶음 감시**(part = domain_watch): 열린 개발 묶음(eval_suite) 문항 전부 — group_id = pbench 분할 연결 성분(짝 비교의 묶음 재표집 단위).
- 렌더 = 체크포인트 렌더(채팅 틀 없음 → render-1 · from_tokenizer → render-3) — **evaluate 의 보기 문자 우도와 같은 계산**(scoring.score 와 같은
  프롬프트·이어쓰기·BOS 접두·순환): 줄 = (문항, 순환 r), 프롬프트 = 순환 r 로 돌린 보기, gold = (정답 + r) mod k.
- 줄 id = 「<bench>:<item_id>:<rotation>」, 줄 순서 = id 코드포인트 오름차순. 기준 로그 확률(ref_logprobs)은 엔진이 이 줄 순서로 잼(probeflow).
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import scoring as S

RULE_FILE = Path(__file__).resolve().parent / "rules" / "probe.json"
PARTS = ("forgetting_watch", "domain_watch")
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
DROP_REASONS = (
    "not_choice",
    "triage_excluded",
    "not_stratified",
    "qc_excluded",
    "qc_unchecked",
    "unassigned",
    "qc_unit_failed",
    "prompt_too_long",
    "beyond_limit",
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


# ═══════════════════════════ 조건 ═══════════════════════════


def field_of(rec: Mapping[str, Any], path: str) -> Any:
    cur: Any = rec
    for k in path.split("."):
        if not isinstance(cur, Mapping):
            return None
        cur = cur.get(k)
    return cur


def holds(rec: Mapping[str, Any], pred: Mapping[str, Any]) -> bool:
    v, op, want = field_of(rec, str(pred["field"])), str(pred["op"]), pred["value"]
    s = "" if v is None else str(v)
    if op == "eq":
        return s == str(want)
    if op == "ne":
        return s != str(want)
    if op == "contains":
        return str(want) in s
    if op == "not_contains":
        return str(want) not in s
    if op == "in":
        return s in [str(x) for x in want]
    if op == "not_in":
        return s not in [str(x) for x in want]
    if op == "prefix_not_in":
        return not any(s.startswith(str(x)) for x in want)
    raise ValueError(f"규칙 조건 op 를 모름: {op}")


def holds_all(rec: Mapping[str, Any], preds: Sequence[Mapping[str, Any]]) -> bool:
    return all(holds(rec, p) for p in preds)


def base_reason(rec: Mapping[str, Any]) -> str | None:
    """기본 거름 — 통과면 None, 아니면 사유(not_choice · triage_excluded)."""
    if (rec.get("triage") or {}).get("exclude_reason") is not None:
        return "triage_excluded"
    kind = (
        rec.get("kind") if "kind" in rec else rec.get("scoring")
    )  # 반입 기록 kind · 평가 묶음 문항 scoring
    if kind != "choice":
        return "not_choice"
    opts = ((rec.get("prompt") or {}).get("options")) or []
    c = (rec.get("answer") or {}).get("choice_index")
    if len(opts) < 2 or not isinstance(c, int) or not 0 <= c < len(opts):
        return "not_choice"
    if any(not isinstance(o, Mapping) or not isinstance(o.get("text"), str) for o in opts):
        return "not_choice"
    if not isinstance((rec.get("prompt") or {}).get("question"), str):
        return "not_choice"
    return None


# ═══════════════════════════ 문항 고르기 ═══════════════════════════


@dataclass
class Entry:
    part: str
    bench: str
    subset: str
    item_id: str
    group_id: str
    source: str
    question: str
    options: list[str]
    gold: int


@dataclass
class Built:
    entries: list[Entry] = field(default_factory=list)
    benches: dict[str, dict[str, Any]] = field(
        default_factory=dict
    )  # 이름 → {part, subset_rule, in_alarm_avg, qc_unit, source}
    excluded: dict[str, str] = field(default_factory=dict)  # 벤치 이름 → 사유
    dropped: Counter[str] = field(default_factory=Counter)
    by_source: dict[str, dict[str, int]] = field(default_factory=dict)
    candidates: int = 0


def _entry(rec: Mapping[str, Any], part: str, bench: str, subset: str, source: str) -> Entry:
    return Entry(
        part=part,
        bench=bench,
        subset=subset,
        item_id=str(rec["id"]),
        group_id=str(rec.get("group_id") or rec["id"]),
        source=source,
        question=str(rec["prompt"]["question"]),
        options=[str(o["text"]) for o in rec["prompt"]["options"]],
        gold=int(rec["answer"]["choice_index"]),
    )


def stratified_ids(
    recs: Sequence[Mapping[str, Any]], spec: Mapping[str, Any], seed: str
) -> set[str]:
    """품질 확인 시트(qcsheet bench)와 같은 고르기 — finalqc.build_bench(같은 단위·같은 씨앗이면 같은 문항)."""
    from . import finalqc as FQ  # noqa: PLC0415

    unit = {
        "unit": str(spec["unit"]),
        "mode": str(spec.get("mode", "full")),
        "stratified_n": int(spec["stratified_n"]),
        "subsets": None,
    }
    b = FQ.build_bench(recs, {}, units=[unit], seed=seed, r=FQ.rule())
    return {str(e["item_id"]) for e in b.entries}


def build(
    watch: Mapping[str, Sequence[Mapping[str, Any]]],
    dev: Sequence[Mapping[str, Any]],
    *,
    r: Rule,
    qc_drop: Callable[[Sequence[Mapping[str, Any]]], dict[str, str]] | None,
    checked_sources: Iterable[str] = (),
    qc_seed: str | None,
    qc_units: Mapping[str, bool | None] | None = None,
) -> Built:
    """watch = 원천 이름 → 반입 기록(id 순) · dev = 개발 묶음 문항(여러 묶음을 합친 것, id 순).
    qc_drop(후보 [{id, source}]) → {item_id: 사유} — 제외 목록이 없으면 None. checked_sources = 전수 정책(checked_only) 목록이 덮는 원천
    (층화를 건너뛰고 목록이 정한 집합을 씀). qc_units = 품질 확인 단위 → meets(false 인 단위의 벤치는 excluded_benches 로)."""
    out = Built()
    checked = set(checked_sources)
    qc_units = dict(qc_units or {})
    for src_rule in r.doc["watch"]:
        src = str(src_rule["source"])
        for b in src_rule["benches"]:
            out.benches[str(b["name"])] = {
                "part": "forgetting_watch",
                "subset_rule": str(b["subset_rule"]),
                "in_alarm_avg": bool(b["in_alarm_avg"]),
                "qc_unit": b.get("qc_unit"),
                "source": src,
            }
        recs = watch.get(src)
        if recs is None:
            for b in src_rule["benches"]:
                out.excluded[str(b["name"])] = "input_not_given"
            continue
        cnt = Counter()
        cands: list[Mapping[str, Any]] = []
        for rec in recs:
            out.candidates += 1
            why = base_reason(rec)
            if why:
                cnt[why] += 1
                continue
            cands.append(rec)
        strat = src_rule.get("stratified")
        if strat is not None and src not in checked:
            if not qc_seed:
                raise ValueError(f"{src} 의 층화 고르기에 qc_seed 가 필요합니다")
            keep = stratified_ids(cands, strat, qc_seed)
            cnt["not_stratified"] += sum(1 for x in cands if str(x["id"]) not in keep)
            cands = [x for x in cands if str(x["id"]) in keep]
        drops = qc_drop([{"id": x["id"], "source": src} for x in cands]) if qc_drop else {}
        for rec in cands:
            iid = str(rec["id"])
            if iid in drops:
                cnt[drops[iid]] += 1
                continue
            bench = next((b for b in src_rule["benches"] if holds_all(rec, b["when"])), None)
            if bench is None:
                cnt["unassigned"] += 1
                continue
            name = str(bench["name"])
            if qc_units.get(str(bench.get("qc_unit"))) is False:
                out.excluded[name] = "qc_unit_failed"
                cnt["qc_unit_failed"] += 1
                continue
            sub = field_of(rec, str(src_rule["subset_field"]))
            out.entries.append(
                _entry(rec, "forgetting_watch", name, "" if sub is None else str(sub), src)
            )
        out.dropped.update(cnt)
        out.by_source[src] = {"records": len(recs), **dict(sorted(cnt.items()))}
    d = r.doc["dev"]
    name = str(d["name"])
    out.benches[name] = {
        "part": str(d["part"]),
        "subset_rule": str(d["subset_rule"]),
        "in_alarm_avg": bool(d["in_alarm_avg"]),
        "qc_unit": None,
        "source": None,
    }
    if not dev:
        out.excluded[name] = "input_not_given"
    else:
        cnt = Counter()
        cands = []
        for it in dev:
            out.candidates += 1
            why = base_reason(it)
            if why:
                cnt[why] += 1
                continue
            cands.append(it)
        drops = (
            qc_drop([{"id": x["id"], "source": str(x.get("source"))} for x in cands])
            if qc_drop
            else {}
        )
        for it in cands:
            if str(it["id"]) in drops:
                cnt[drops[str(it["id"])]] += 1
                continue
            out.entries.append(
                _entry(it, str(d["part"]), name, str(it.get("task") or ""), str(it.get("source")))
            )
        out.dropped.update(cnt)
        out.by_source["dev"] = {"records": len(dev), **dict(sorted(cnt.items()))}
    for nm in [x["name"] for x in r.doc.get("not_included") or []]:
        out.excluded[str(nm)] = next(
            str(x["reason"]) for x in r.doc["not_included"] if x["name"] == nm
        )
    for nm in list(
        out.benches
    ):  # 문항이 하나도 안 남은 벤치는 빠진 벤치로(빈 벤치를 평균에 넣지 않음)
        if nm not in out.excluded and not any(e.bench == nm for e in out.entries):
            out.excluded[nm] = "no_items"
    out.entries.sort(key=lambda e: (e.bench, e.item_id))
    return out


def law_guard_problems(
    lines: Sequence[Mapping[str, Any]],
    benches: Mapping[str, Mapping[str, Any]],
    records: Mapping[str, Mapping[str, Any]],
    r: Rule,
) -> list[str]:
    """eval.probe_law_outside_avg — 경보 평균에 드는 벤치(in_alarm_avg = true)의 줄이 그 원천의 법 경계(law_guard)에 걸리면 실패.
    배정 코드와 따로 원천 기록을 다시 읽어 셈(법 과목이 망각 평균에 섞이는 결함을 잡는 독립 자)."""
    guards = {str(s["source"]): s.get("law_guard") or [] for s in r.doc["watch"]}
    bad: list[str] = []
    for ln in lines:
        b = benches.get(str(ln["bench"])) or {}
        if not b.get("in_alarm_avg") or b.get("part") != "forgetting_watch":
            continue
        rec = records.get(str(ln["item_id"]))
        if rec is None:
            continue
        g = guards.get(str(rec.get("source")))
        if g and holds_all(rec, g):
            bad.append(str(ln["item_id"]))
    if not bad:
        return []
    return [
        f"eval.probe_law_outside_avg: 경보 평균에 드는 벤치에 법 경계(law_guard)에 걸리는 문항 {len(set(bad))}개(예: {sorted(set(bad))[0]}) — 법률 하위는 in_alarm_avg = false 벤치로만"
    ]


# ═══════════════════════════ 렌더 → 토큰 ═══════════════════════════


def lines_of(
    e: Entry, encode: Callable[[str], list[int]], prefix: Sequence[int], chat: Any = None
) -> list[dict[str, Any]]:
    """문항 하나 → 줄(순환마다) — scoring.score 와 같은 프롬프트·이어쓰기·BOS 접두(render-1: `" " + 문자`, render-3: 앞 공백 없는 문자)."""
    k = len(e.options)
    out = []
    conts = (
        [S.LETTERS[j] for j in range(k)]
        if chat is not None
        else [" " + S.LETTERS[j] for j in range(k)]
    )
    opt_ids = [list(encode(c)) for c in conts]
    for r in range(k):
        opts = S.rotate(e.options, r)
        if chat is not None:
            p_ids = chat.ids(encode, chat.prompt(e.question, opts))
        else:
            p_ids = [*prefix, *encode(S.render(e.question, opts))]
        out.append(
            {
                "id": f"{e.bench}:{e.item_id}:{r}",
                "part": e.part,
                "bench": e.bench,
                "subset": e.subset,
                "item_id": e.item_id,
                "group_id": e.group_id,
                "rotation": r,
                "prompt_ids": [int(x) for x in p_ids],
                "option_ids": [list(x) for x in opt_ids],
                "gold": (e.gold + r) % k,
            }
        )
    return out


def too_long(lines: Sequence[Mapping[str, Any]], max_len: int) -> bool:
    return any(len(ln["prompt_ids"]) + len(o) > max_len for ln in lines for o in ln["option_ids"])


def line_sha(ln: Mapping[str, Any]) -> str:
    blob = json.dumps([ln["prompt_ids"], ln["option_ids"]], separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


# ═══════════════════════════ 점수 ═══════════════════════════


def pick(lps: Sequence[float]) -> int:
    return S.argmax_first(list(lps))


def baseline(
    lines: Sequence[Mapping[str, Any]], benches: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    """줄의 ref_logprobs → 벤치별 init 기준 정확도(문항 = 맞힌 순환 비율의 평균 — evaluate accuracy 와 같은 식)·경보 평균.
    measure eval.probe.baseline 과 종료 검사의 다시 셈이 같이 씀."""
    per: dict[tuple[str, str], list[float]] = {}
    for ln in lines:
        per.setdefault((str(ln["bench"]), str(ln["item_id"])), []).append(
            1.0 if pick(ln["ref_logprobs"]) == int(ln["gold"]) else 0.0
        )
    by: dict[str, list[float]] = {}
    strict: dict[str, list[float]] = {}
    for (b, _i), v in sorted(per.items()):
        by.setdefault(b, []).append(sum(v) / len(v))
        strict.setdefault(b, []).append(1.0 if all(x == 1.0 for x in v) else 0.0)
    out_b = {
        b: {
            "questions": len(v),
            "accuracy": sum(v) / len(v),
            "accuracy_strict": sum(strict[b]) / len(strict[b]),
        }
        for b, v in sorted(by.items())
    }
    alarm = [
        out_b[b]["accuracy"]
        for b in sorted(out_b)
        if (benches.get(b) or {}).get("in_alarm_avg")
        and (benches.get(b) or {}).get("part") == "forgetting_watch"
    ]
    dom = [
        out_b[b]["accuracy"]
        for b in sorted(out_b)
        if (benches.get(b) or {}).get("part") == "domain_watch"
    ]
    return {
        "by_bench": out_b,
        "forgetting_watch_avg": (sum(alarm) / len(alarm)) if alarm else None,
        "forgetting_watch_benches": [
            b
            for b in sorted(out_b)
            if (benches.get(b) or {}).get("in_alarm_avg")
            and (benches.get(b) or {}).get("part") == "forgetting_watch"
        ],
        "domain_watch_accuracy": dom[0] if len(dom) == 1 else None,
    }


# ═══════════════════════════ 꼴 검사(probe.shape · 경계) ═══════════════════════════


def shape_problems(doc: Any, lines: Sequence[Any]) -> list[str]:
    """types forgetting_probe 의 checks — record.required_fields·record.id_unique·record.order_by_id·probe.shape."""
    probs: list[str] = []
    for ln in lines:
        if not isinstance(ln, dict) or set(ln) != set(LINE_KEYS):
            probs.append(f"record.required_fields: 줄 키가 {list(LINE_KEYS)} 와 다름")
            return probs
    ids = [str(ln["id"]) for ln in lines]
    if len(set(ids)) != len(ids):
        probs.append("record.id_unique: 줄 id 중복")
    if ids != sorted(ids):
        probs.append("record.order_by_id: 줄 순서가 id 코드포인트 오름차순이 아님")
    for ln in lines:
        k = ln["option_ids"]
        bad = None
        if ln["part"] not in PARTS:
            bad = f"part {ln['part']!r} 가 닫힌 값 밖"
        elif not (
            isinstance(ln["prompt_ids"], list)
            and ln["prompt_ids"]
            and all(
                isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in ln["prompt_ids"]
            )
        ):
            bad = "prompt_ids 가 비지 않은 0 이상 정수 목록이 아님"
        elif not (
            isinstance(k, list)
            and len(k) >= 2
            and all(
                isinstance(o, list)
                and o
                and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in o)
                for o in k
            )
        ):
            bad = "option_ids 가 둘 이상이고 원소마다 비지 않은 정수 목록이 아님"
        elif not (isinstance(ln["gold"], int) and 0 <= ln["gold"] < len(k)):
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
        elif ln["id"] != f"{ln['bench']}:{ln['item_id']}:{ln['rotation']}":
            bad = "id 가 「<bench>:<item_id>:<rotation>」 꼴이 아님"
        if bad:
            probs.append(f"probe.shape: {ln.get('id')}: {bad}")
            break
    if not isinstance(doc, dict) or set(doc) != set(DOC_KEYS):
        probs.append(f"probe.shape: probe.json 키가 {list(DOC_KEYS)} 와 다름")
        return probs
    benches = doc["benches"]
    if not isinstance(benches, list) or any(
        not isinstance(b, dict) or set(b) != set(BENCH_KEYS) for b in benches
    ):
        probs.append(f"probe.shape: benches 원소 키가 {list(BENCH_KEYS)} 와 다름")
        return probs
    if doc["items"] != len(lines) or sum(int(b["items"]) for b in benches) != len(lines):
        probs.append(
            f"probe.shape: items {doc['items']} · benches items 합 {sum(int(b['items']) for b in benches)} · 줄 수 {len(lines)} 가 같지 않음"
        )
    have = {(b["name"], b["part"]) for b in benches}
    miss = sorted({(ln["bench"], ln["part"]) for ln in lines} - have)
    if miss:
        probs.append(f"probe.shape: 줄의 (bench, part) {miss[:3]} 가 benches 에 없음")
    per = Counter(str(ln["bench"]) for ln in lines)
    off = [b["name"] for b in benches if per.get(b["name"], 0) != b["items"]]
    if off:
        probs.append(f"probe.shape: benches items 가 그 벤치 줄 수와 다름 — {off[:3]}")
    if not isinstance(doc["excluded_benches"], list) or any(
        not isinstance(x, dict) or set(x) != {"name", "reason"} for x in doc["excluded_benches"]
    ):
        probs.append("probe.shape: excluded_benches 원소가 {name, reason} 이 아님")
    return probs


def vocab_problems(lines: Sequence[Mapping[str, Any]], vocab_size: int) -> list[str]:
    for ln in lines:
        ids = list(ln["prompt_ids"]) + [x for o in ln["option_ids"] for x in o]
        top = max(ids) if ids else -1
        if top >= vocab_size:
            return [
                f"probe.tokenizer_line_matches: {ln['id']} 의 토큰 id {top} ≥ 토크나이저 어휘 크기 {vocab_size}"
            ]
    return []
