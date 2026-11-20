# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 두 글자 별칭(FQ·ST)
"""최종 평가 품질 확인 시트 짓기 — 순수 함수(docs/tools/eval.md §24.7 · 규칙 `fq-1` = rules/finalqc.json).

범위 셋: polqa(기출 — 2026 전 기록 + 고정 gate 목록) · held(떼어 둔 몫 묶음 하나) · bench(평가 전용 반입 하나 — 단위별 표본·전수).
행 = 원천 칸 그대로 — 정답 모르고 풀 칸(rows)과 정답 열쇠(key)를 가름. 행 순서 = sha256(fqc:<범위>:<seed>:<문항 id>),
row_id = r<5자리>-<sha256(문항 id) 앞 6>. 기계 선거름(pre_*)은 bench 범위만(빼기만 — 살리는 규칙 아님).
입출력 없음 — 읽기·쓰기는 qcflow.py.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import stats as ST

RULE_FILE = Path(__file__).resolve().parent / "rules" / "finalqc.json"
SCOPES = ("polqa", "held", "bench")


@dataclass(frozen=True)
class Rule:
    doc: dict[str, Any]
    sha256: str

    @property
    def name(self) -> str:
        return str(self.doc["rule"])

    @property
    def families(self) -> Mapping[str, Mapping[str, Any]]:
        return self.doc["families"]

    @property
    def check_names(self) -> list[str]:
        return list(self.doc["check_names"])

    @property
    def judges(self) -> list[str]:
        return list(self.doc["judges"])

    def codes(self, kind: str) -> list[str]:
        return list(self.doc["codes"][kind])

    @property
    def window(self) -> int:
        return int(self.doc["leak_window"])


@lru_cache(maxsize=1)
def rule() -> Rule:
    raw = RULE_FILE.read_bytes()
    return Rule(json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest())


# ═══════════════════════════ 공용 작은 함수 ═══════════════════════════


def sha_ids(ids: Iterable[str]) -> str:
    """정렬한 id 를 개행으로 이은 글의 sha256(pbench gate_ids_sha256 과 같은 식)."""
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


def order_key(scope: str, seed: str, item_id: str) -> str:
    return hashlib.sha256(f"fqc:{scope}:{seed}:{item_id}".encode()).hexdigest()


def row_id(i: int, item_id: str) -> str:
    return f"r{i:05d}-{hashlib.sha256(item_id.encode('utf-8')).hexdigest()[:6]}"


def squeeze(s: str) -> str:
    """NFC + 모든 공백 지움 — 글 누출 대조의 정규화(§24.6 ①)."""
    return "".join(ch for ch in unicodedata.normalize("NFC", s) if not ch.isspace())


def _opt_norm(s: str) -> str:
    return squeeze(s).casefold()


def strings_of(obj: Any) -> Iterable[str]:
    """값 안의 모든 문자열(키 제외) — 깊이 무관."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, Mapping):
        for v in obj.values():
            yield from strings_of(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from strings_of(v)


def windows(s: str, w: int) -> Iterable[str]:
    t = squeeze(s)
    return (t[i : i + w] for i in range(len(t) - w + 1))


def checks_for(family: str, extra: Sequence[str], r: Rule) -> list[str]:
    want = set(r.families[family]["checks"]) | set(extra)
    return [c for c in r.check_names if c in want]


# ═══════════════════════════ qa 기록 → 행 ═══════════════════════════


def options_of(rec: Mapping[str, Any]) -> list[dict[str, Any]]:
    return sorted(
        ((rec.get("prompt") or {}).get("options") or []), key=lambda o: o.get("src_pos", 0)
    )


def qa_prompt(rec: Mapping[str, Any], docs: Mapping[str, str]) -> dict[str, Any]:
    """정답 모르고 풀 칸 — 질문·보기 글(원천 순서)·지문(doc_ref 문서 글)·지시문. 정답·표지 칸은 싣지 않음."""
    pr = rec.get("prompt") or {}
    ref = rec.get("doc_ref") or None
    ctx = None
    if ref and ref.get("resolved"):
        did = str(ref.get("doc_id"))
        if did not in docs:
            raise KeyError(did)
        ctx = docs[did]
    return {
        "question": pr.get("question"),
        "options": [str(o.get("text") or "") for o in options_of(rec)],
        "context": ctx,
        "instruction": pr.get("instruction"),
    }


def needs_doc(rec: Mapping[str, Any]) -> str | None:
    ref = rec.get("doc_ref") or None
    return str(ref.get("doc_id")) if ref and ref.get("resolved") else None


def qa_gold(rec: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "answer": rec.get("answer"),
        "evidence": rec.get("evidence") or [],
        # 원천 칸 그대로(채점기 매개변수 등 — 열쇠를 연 뒤 점검 재료, data-engineer 지적)
        "src": (rec.get("metadata") or {}).get("src") or {},
    }


def gold_pos(rec: Mapping[str, Any]) -> int | None:
    """객관식 정답 보기의 원천 자리 — choice_index, 없으면 정답 글과 같은 보기(정규화)."""
    opts = options_of(rec)
    ans = rec.get("answer") or {}
    ci = ans.get("choice_index")
    if isinstance(ci, int) and 0 <= ci < len(opts):
        return int(opts[ci].get("src_pos", ci))
    txt = ans.get("text")
    if isinstance(txt, str):
        hits = [o for o in opts if _opt_norm(str(o.get("text") or "")) == _opt_norm(txt)]
        if len(hits) == 1:
            return int(hits[0].get("src_pos", 0))
    return None


def pre_code(rec: Mapping[str, Any], family: str, r: Rule) -> str | None:
    """기계 선거름(§24.7 ③) — 규칙 순서대로 처음 걸린 코드(빼기만)."""
    pr = rec.get("prompt") or {}
    opts = [str(o.get("text") or "") for o in options_of(rec)]
    ans = rec.get("answer") or {}
    for code in r.doc["pre_order"]:
        if code == "pre_no_question":
            if (
                not str(pr.get("question") or "").strip()
                and not str(pr.get("instruction") or "").strip()
            ):
                return code
        elif code == "pre_empty_option":
            if any(not o.strip() for o in opts):
                return code
        elif code == "pre_dup_options":
            ns = [_opt_norm(o) for o in opts]
            if len(set(ns)) != len(ns):
                return code
        elif code == "pre_answer_outside":
            if family != "mcq" or not opts:
                continue
            ci = ans.get("choice_index")
            if isinstance(ci, int):
                if not 0 <= ci < len(opts):
                    return code
                continue
            grades = ans.get("grades") or []
            if grades:
                if any(g.get("src_pos") not in range(len(opts)) for g in grades):
                    return code
                continue
            txt = ans.get("text")
            if not isinstance(txt, str) or _opt_norm(txt) not in {_opt_norm(o) for o in opts}:
                return code
    return None


def near_option_pairs(rec: Mapping[str, Any], ratio: float) -> list[list[int]]:
    """정답 보기와 글자가 근접한 보기 쌍(열쇠 쪽에만 — 정답을 드러내므로 rows 에 싣지 않음)."""
    gp = gold_pos(rec)
    if gp is None:
        return []
    opts = options_of(rec)
    gold = next((o for o in opts if o.get("src_pos") == gp), None)
    if gold is None:
        return []
    a = _opt_norm(str(gold.get("text") or ""))
    out = []
    for o in opts:
        if o.get("src_pos") == gp:
            continue
        b = _opt_norm(str(o.get("text") or ""))
        if a and b and difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= ratio:
            out.append([gp, int(o.get("src_pos", 0))])
    return out


# ═══════════════════════════ 짓기 결과 ═══════════════════════════


@dataclass
class Built:
    scope: str  # polqa · held:<과제> · bench:<원천>
    sealed: bool
    entries: list[dict[str, Any]] = field(
        default_factory=list
    )  # {item_id, source, unit, family, checks, prompt, meta, gold, pre}
    units: dict[str, dict[str, Any]] = field(default_factory=dict)
    pre_excluded: list[dict[str, str]] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


def entry(
    item_id: str,
    source: str,
    unit: str,
    family: str,
    checks: list[str],
    prompt: Mapping[str, Any],
    meta: Mapping[str, Any],
    gold: Mapping[str, Any],
    pre: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "source": source,
        "unit": unit,
        "family": family,
        "checks": checks,
        "prompt": dict(prompt),
        "meta": dict(meta),
        "gold": dict(gold),
        "pre": dict(pre or {}),
    }


def unit_doc(
    source: str,
    mode: str,
    pool: int,
    requested: int,
    drawn: int,
    pre: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    return {
        "source": source,
        "mode": mode,
        "pool": pool,
        "pre_excluded": dict(sorted((pre or {}).items())),
        "requested": requested,
        "drawn": drawn,
    }


# ═══════════════════════════ polqa ═══════════════════════════


def build_polqa(
    records: Iterable[Mapping[str, Any]],
    docs: Mapping[str, str],
    *,
    gate_ids: Sequence[str],
    heldout_sources: Sequence[str],
    r: Rule,
) -> Built:
    """2026 원천 기록 전부 + gate 목록 기록 — 선거름 없음(봉인 묶음 ⊆ 시트, eval.qc_covers_gate)."""
    b = Built("polqa", True)
    fam = r.doc["polqa"]["family"]
    chk = checks_for(fam, r.doc["polqa"]["extra_checks"], r)
    gate = set(gate_ids)
    pool: Counter[str] = Counter()
    found_gate: set[str] = set()
    for rec in records:
        src = str(rec.get("source"))
        pool[src] += 1
        iid = str(rec["id"])
        if src in heldout_sources:
            unit = src
        elif iid in gate:
            unit = src
            found_gate.add(iid)
        else:
            continue
        b.entries.append(
            entry(
                iid,
                src,
                unit,
                fam,
                chk,
                qa_prompt(rec, docs),
                {"subset": (rec.get("metadata") or {}).get("subset"), "kind": rec.get("kind")},
                qa_gold(rec),
            )
        )
    by_unit = Counter(e["unit"] for e in b.entries)
    for src in sorted(pool):
        if src in heldout_sources:
            b.units[src] = unit_doc(src, "full", pool[src], pool[src], by_unit[src])
        elif by_unit[src] or src not in heldout_sources:
            b.units[src] = unit_doc(src, "fixed_list", pool[src], len(gate), by_unit[src])
    b.extra["gate_missing"] = sorted(gate - found_gate)
    return b


# ═══════════════════════════ held ═══════════════════════════


def build_held(
    header: Mapping[str, Any],
    lines: Sequence[Mapping[str, Any]],
    *,
    held_rule: Mapping[str, Any],
    calc_rules: Mapping[str, Mapping[str, Any]] | None,
    base_window: Mapping[str, str] | None,
    seed: str,
    per_rule: int | None,
    r: Rule,
) -> Built:
    """묶음 문항마다 한 행(줄 과제가 둘이면 한 행에 두 정답). 기한 계산 = 규칙 행 + 규칙마다 표본 per_rule."""
    task = str(header["task"])
    scope = f"held:{task}"
    spec = r.doc["held_tasks"][task]
    b = Built(scope, False)
    by_id: dict[str, list[Mapping[str, Any]]] = {}
    for ln in lines:
        by_id.setdefault(str(ln["id"]), []).append(ln)
    instr = {
        t: str(v.get("instruction") or "") for t, v in (held_rule.get("line_tasks") or {}).items()
    }
    fam = spec["family"]
    chk = checks_for(fam, spec["extra_checks"], r)

    def held_entry(iid: str, lns: Sequence[Mapping[str, Any]], unit: str) -> dict[str, Any]:
        lns = sorted(lns, key=lambda x: str(x["task"]))
        texts: list[str] = []
        ctxs: list[str] = []
        for x in lns:
            t = str((x.get("prompt") or {}).get("text") or "")
            if t not in texts:
                texts.append(t)
            c = (x.get("context") or {}).get("text") if x.get("context") else None
            if c is not None and c not in ctxs:
                ctxs.append(str(c))
        ins = [instr.get(str(x["task"]), "") for x in lns]
        return entry(
            iid,
            scope,
            unit,
            fam,
            chk,
            {
                "question": "\n\n".join(texts),
                "options": [],
                "context": "\n\n".join(ctxs) if ctxs else None,
                "instruction": "\n".join(i for i in ins if i) or None,
            },
            {"line_tasks": [str(x["task"]) for x in lns]},
            {
                "expected": {str(x["task"]): x.get("expected") for x in lns},
                "gold": {str(x["task"]): x.get("gold") for x in lns},
            },
            # 묶음 표지는 열쇠 쪽에만 — 법령 근거 찾기의 group_id 는 정답 조(law:<법령 조>), 기한 계산은 규칙 id(D2-0571 ② 와 같은 이유)
            {"group_id": lns[0].get("group_id"), "stratum": lns[0].get("stratum")},
        )

    if task != "deadline":
        for iid in sorted(by_id):
            b.entries.append(held_entry(iid, by_id[iid], task))
        b.units[task] = unit_doc(scope, "full", len(by_id), len(by_id), len(by_id))
        return b
    assert per_rule is not None and calc_rules is not None
    rfam = spec["rule_family"]
    rchk = checks_for(rfam, [], r)
    by_rule: dict[str, list[str]] = {}
    for iid, lns in by_id.items():
        rid = str((lns[0].get("src") or {}).get("rule_id"))
        by_rule.setdefault(rid, []).append(iid)
    for rid in sorted(by_rule):
        cr = calc_rules.get(rid)
        if cr is None:
            raise KeyError(rid)
        b.entries.append(
            entry(
                f"calc:{rid}",
                scope,
                "deadline_rules",
                rfam,
                rchk,
                {
                    "question": rule_text(cr, base_window),
                    "options": [],
                    "context": None,
                    "instruction": None,
                },
                {
                    "rule_id": rid,
                    "base_window": dict(base_window) if base_window else None,
                    "items": len(by_rule[rid]),
                },
                {"rule": cr},
            )
        )
        ranked = sorted(by_rule[rid], key=lambda i: (order_key(scope, seed, i), i))
        for iid in ranked[:per_rule]:
            b.entries.append(held_entry(iid, by_id[iid], "deadline_calc"))
    n_rules = len(by_rule)
    drawn = sum(min(per_rule, len(v)) for v in by_rule.values())
    b.units["deadline_rules"] = unit_doc(scope, "full", n_rules, n_rules, n_rules)
    b.units["deadline_calc"] = unit_doc(scope, "sample", len(by_id), per_rule * n_rules, drawn)
    b.extra["rule_items"] = {rid: sorted(v) for rid, v in sorted(by_rule.items())}
    return b


_UNIT_KO = {"day": "일", "week": "주", "month": "월", "year": "년"}


def rule_text(cr: Mapping[str, Any], base_window: Mapping[str, str] | None) -> str:
    """규칙 행의 판정 재료(규칙표 사본의 뜻 칸) — 판정자가 시행 시점·계산 근거를 대조."""
    cites = "; ".join(
        f"{c[0]}: {c[1]} {c[2]}" + (f" 제{c[3]}항" if c[3] is not None else "")
        for c in cr.get("cites") or []
    )
    win = f"{base_window.get('from')} ~ {base_window.get('to')}" if base_window else "알 수 없음"
    return "\n".join(
        [
            f"규칙: {cr.get('period_name')} {cr.get('value')}{_UNIT_KO.get(str(cr.get('unit')), str(cr.get('unit')))}",
            f"기산점: {cr.get('start_kind')} · 초일: {cr.get('first_day')} · 말일: {cr.get('end_rule')}",
            f"근거: {cites}",
            f"평가 기산일 창: {win}",
        ]
    )


# ═══════════════════════════ bench ═══════════════════════════


def bench_family(rec: Mapping[str, Any], r: Rule) -> str | None:
    src = str(rec.get("source"))
    kind = str(rec.get("kind"))
    ov = (r.doc.get("bench_family_override") or {}).get(src) or {}
    if kind in ov:
        return ov[kind]
    return (r.doc.get("bench_kind_family") or {}).get(kind)


def unit_of(subset: str, units: Sequence[Mapping[str, Any]]) -> str | None:
    for u in units:
        if u.get("subsets") is None or subset in u["subsets"]:
            return str(u["unit"])
    return None


def build_bench(
    records: Iterable[Mapping[str, Any]],
    docs: Mapping[str, str],
    *,
    units: Sequence[Mapping[str, Any]],
    seed: str,
    r: Rule,
) -> Built:
    """단위마다 — 꼴이 있는 기록(triage 제외 뺌) → 선거름 → sample(층 = 하위 칸, lr-1 비례 배분, 층 안 sha256 순 앞) · full(stratified_n 이면 먼저 층화)."""
    recs = list(records)
    source = str(recs[0]["source"]) if recs else "bench"
    scope = f"bench:{source}"
    b = Built(scope, False)
    pool: dict[str, list[Mapping[str, Any]]] = {str(u["unit"]): [] for u in units}
    unassigned: Counter[str] = Counter()
    unmapped: Counter[str] = Counter()
    triaged = 0
    for rec in recs:
        if (rec.get("triage") or {}).get("exclude_reason") is not None:
            triaged += 1
            continue
        sub = str((rec.get("metadata") or {}).get("subset"))
        u = unit_of(sub, units)
        if u is None:
            unassigned[sub] += 1
            continue
        if bench_family(rec, r) is None:
            unmapped[str(rec.get("kind"))] += 1
            continue
        pool[u].append(rec)
    extra_by_unit = r.doc.get("unit_extra_checks") or {}
    for u in units:
        name = str(u["unit"])
        cand: list[Mapping[str, Any]] = []
        pre: Counter[str] = Counter()
        for rec in pool[name]:
            code = pre_code(rec, str(bench_family(rec, r)), r)
            if code:
                pre[code] += 1
                b.pre_excluded.append(
                    {"item_id": str(rec["id"]), "source": source, "unit": name, "code": code}
                )
            else:
                cand.append(rec)
        target = u.get("n") if u["mode"] == "sample" else u.get("stratified_n")
        if target is None:
            picked = cand
            requested = len(cand)
        else:
            picked = stratified(cand, int(target), scope, seed)
            requested = int(target)
        for rec in picked:
            fam = str(bench_family(rec, r))
            b.entries.append(
                entry(
                    str(rec["id"]),
                    source,
                    name,
                    fam,
                    checks_for(fam, extra_by_unit.get(name, []), r),
                    qa_prompt(rec, docs),
                    {"subset": (rec.get("metadata") or {}).get("subset"), "kind": rec.get("kind")},
                    qa_gold(rec),
                    {"near_option_pairs": near_option_pairs(rec, float(r.doc["near_option_ratio"]))}
                    if fam == "mcq"
                    else {},
                )
            )
        b.units[name] = unit_doc(
            source, str(u["mode"]), len(pool[name]), requested, len(picked), pre
        )
    b.pre_excluded.sort(key=lambda x: x["item_id"])
    b.extra = {
        "unassigned": dict(sorted(unassigned.items())),
        "family_unmapped": dict(sorted(unmapped.items())),
        "triage_excluded": triaged,
    }
    return b


def stratified(
    cand: Sequence[Mapping[str, Any]], n: int, scope: str, seed: str
) -> list[Mapping[str, Any]]:
    groups: dict[str, list[Mapping[str, Any]]] = {}
    for rec in cand:
        groups.setdefault(str((rec.get("metadata") or {}).get("subset")), []).append(rec)
    quota = ST.largest_remainder(groups, n, len(cand))
    out: list[Mapping[str, Any]] = []
    for g in sorted(groups):
        ranked = sorted(
            groups[g], key=lambda x: (order_key(scope, seed, str(x["id"])), str(x["id"]))
        )
        out += ranked[: quota[g]]
    return out


# ═══════════════════════════ 마무리 — 행 순서·row_id·머리·measure ═══════════════════════════


def finish(b: Built, seed: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(rows, key) — 행 순서 = sha256(fqc:<범위>:<seed>:<문항 id>). rows 에는 원 문항 id 가 없다(사람 결정 D2-0571 ② — 원천 id 가 정답을
    드러내는 벤치가 있음: KoBBQ 의 -amb-·-dis-). row_id ↔ 문항 id 대응은 열쇠(key)에만."""
    ents = sorted(b.entries, key=lambda e: (order_key(b.scope, seed, e["item_id"]), e["item_id"]))
    rows, keys = [], []
    for i, e in enumerate(ents, 1):
        rid = row_id(i, e["item_id"])
        rows.append(
            {
                "row_id": rid,
                "source": e["source"],
                "unit": e["unit"],
                "family": e["family"],
                "checks": e["checks"],
                "prompt": e["prompt"],
                "meta": e["meta"],
            }
        )
        keys.append({"row_id": rid, "item_id": e["item_id"], "gold": e["gold"], "pre": e["pre"]})
    return rows, keys


def truncate(
    b: Built, rows: list[dict[str, Any]], keys: list[dict[str, Any]], limit: int | None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """표본 실행: 열린 범위 = 행 순서 앞 limit 행, 봉인 범위 = 행·열쇠 없음(셈만 — §24.3 ⑤). drawn 은 남은 행으로 다시 셈."""
    if limit is None:
        return rows, keys, b.units
    if b.sealed:
        rows, keys = [], []
    else:
        rows, keys = rows[:limit], keys[:limit]
    left = Counter(x["unit"] for x in rows)
    units = {u: {**d, "drawn": left[u]} for u, d in b.units.items()}
    return rows, keys, units


def header_doc(
    b: Built,
    *,
    seed: str,
    r: Rule,
    rows: Sequence[Mapping[str, Any]],
    units: Mapping[str, Mapping[str, Any]],
    ref_texts: Mapping[str, Any],
    inputs: Sequence[Mapping[str, str]],
) -> dict[str, Any]:
    return {
        "scope": b.scope,
        "rule": r.name,
        "rule_sha256": r.sha256,
        "seed": seed,
        "sealed": b.sealed,
        "ref_texts": dict(ref_texts),
        "units": {k: dict(v) for k, v in sorted(units.items())},
        "pre_excluded_items": list(b.pre_excluded),
        "rows": len(rows),
        "rule_rows": sum(1 for x in rows if x["family"] == "rule"),
        "calc_rows": sum(1 for x in rows if x["family"] == "calc"),
        "inputs": [dict(x) for x in inputs],
    }


def measure_doc(
    header: Mapping[str, Any],
    rows: Sequence[Mapping[str, Any]],
    b: Built,
    *,
    fingerprint_windows: int | None,
    limit: int | None,
    rows_full: int,
) -> dict[str, Any]:
    by_unit = {
        u: {
            "pool": d["pool"],
            "pre_excluded": d["pre_excluded"],
            "mode": d["mode"],
            "requested": d["requested"],
            "drawn": d["drawn"],
        }
        for u, d in header["units"].items()
    }
    return {
        "scope": header["scope"],
        "rows": header["rows"],
        "by_unit": by_unit,
        "by_family": dict(sorted(Counter(str(x["family"]) for x in rows).items())),
        "rule_rows": header["rule_rows"],
        "calc_rows": header["calc_rows"],
        "law_ref": dict(header["ref_texts"]),
        "sealed": header["sealed"],
        "fingerprint_windows": fingerprint_windows,
        "bench_pool": dict(b.extra) if header["scope"].startswith("bench:") else None,
        "sample": {"limit": limit, "rows_full": rows_full} if limit is not None else None,
    }


# ═══════════════════════════ 지문 파일(봉인 범위 — §24.6 ③) ═══════════════════════════


#: 공백 없는 ASCII 한 토큰(규칙 id·코드·날짜·id 꼴) — 문항 글이 아니라 누출 대조에서 뺌(규칙 id 가 목록·measure 에 실려 거짓 양성이 됨)
_TOKEN = re.compile(r"^[\x21-\x7e]+$")


def sheet_strings(
    rows: Sequence[Mapping[str, Any]], keys: Sequence[Mapping[str, Any]]
) -> Iterable[str]:
    """누출 대조·지문 재료 — 행 prompt 와 열쇠 gold 의 글(식별자 토큰 제외)."""
    for x in rows:
        yield from (s for s in strings_of(x.get("prompt")) if not _TOKEN.match(s))
    for k in keys:
        yield from (s for s in strings_of(k.get("gold")) if not _TOKEN.match(s))


def window_hash(w: str, nbytes: int) -> bytes:
    return hashlib.sha256(w.encode("utf-8")).digest()[:nbytes]


def fingerprint(
    rows: Sequence[Mapping[str, Any]],
    keys: Sequence[Mapping[str, Any]],
    ref_docs: Iterable[str],
    r: Rule,
) -> bytes:
    """행·열쇠 글의 20자 창 해시(8바이트 접두, 정렬·중복 없음) — 기준 법령 글에 같은 창이 있는 것은 뺌."""
    w = r.window
    wins = {x for s in sheet_strings(rows, keys) for x in windows(s, w)}
    for text in ref_docs:
        if not wins:
            break
        t = squeeze(text)
        wins.difference_update(t[i : i + w] for i in range(len(t) - w + 1))
    n = int(r.doc["fingerprint_prefix_bytes"])
    return b"".join(sorted({window_hash(x, n) for x in wins}))
