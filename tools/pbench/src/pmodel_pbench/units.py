# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·K·T·U·H·N·C·P)
"""`ids` — 보존 단위 고르기·묶음 닫기(docs/tools/pbench.md §3, 공통 §A3·§A7).

고르는 규칙은 메타데이터(선고일자·소관부처)와 헤딩 구조(조문)만 쓴다. 묶음을 잇는 일에만 원심판결·연관판결 구간과 본문 해시(dup_group)를 읽는다.
"""

from __future__ import annotations

import hashlib
import re
import time
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from . import _frame as F
from . import articles
from . import qaunits as QU
from .params import REGROUP_KEYS

#: 단위 규칙 표(doc_kind → 단위 열쇠 필드, metadata.src). 정본 이름은 sources.toml 의 id_fields(대조 시험 PB-13)
UNIT_RULES: dict[str, str] = {
    "law_main": "법령키",
    "law_addenda": "법령키",
    "law_annex": "법령키",
    "precedent": "판례정보일련번호",
}
#: 표본 단위(공통 §A7 — 보존 단위가 없는 원천도 표본은 단위로 묶음). UNIT_RULES ⊆ 이 표
SAMPLE_FIELDS: dict[str, str] = {
    **UNIT_RULES,
    "admrul_main": "행정규칙일련번호",
    "admrul_addenda": "행정규칙일련번호",
    "admrul_annex": "행정규칙일련번호",
}
RULES_VERSION = 1
REGISTRY_VERSION = "v0"
PURPOSE = "wiring"
USED_REGROUP_KEYS = (
    "doc_id",
    "case_key",
    "context_hash",
)  # 판 1 이 실제로 쓰는 키(question_near_dup 는 QA 입력이 있을 때만)
DANGI_OFFSET = 2333
DANGI_MIN_YEAR = 4000
YEAR_RANGE = (1900, 2100)
#: 사건번호 꼴(사실표 측정 스크립트 scripts/research/2026-10-23_vslice/case_key.py 의 CN 을 고정)
CASE_NO = re.compile(r"\d{2,4}[가-힣]{1,5}\d{1,7}")
SECTION = r"### {name}\n\n(.*?)(?:\n### |\n## |\Z)"
ORIGIN_SECTION = re.compile(SECTION.format(name="원심판결"), re.S)
#: 원심 구간인데 이름이 「원심판결」이 아닌 것(예: `### 원판결`) — 잇지 않고 unparsed 로만 셈(계약은 `### 원심판결` 만 잇는다)
OTHER_ORIGIN_SECTION = re.compile(r"^### (원판결|제1심판결|원심결정)\s*$", re.M)
RELATED_SECTION = re.compile(SECTION.format(name="연관판결"), re.S)
SIZE_BINS = ("1", "2", "3–5", "6–10", ">10")  # noqa: RUF001 — 계약 문안(pbench.md §8)의 구간 이름


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def norm_case(s: str) -> str:
    return unicodedata.normalize("NFC", "".join(str(s).split()))


def norm_court(s: str | None) -> str:
    c = unicodedata.normalize("NFC", "".join(str(s or "").split()))
    return c.replace("고법", "고등법원").replace("지법", "지방법원")


def convert_date(v: Any) -> tuple[int | None, str]:
    """선고일자(YYYYMMDD 정수) → (서기 YYYYMMDD | None, 상태 ok·undated·dangi·out_of_range·dangi_out_of_range)."""
    if v is None or v == "":
        return None, "undated"
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None, "undated"
    year, rest = divmod(n, 10000)
    state = "ok"
    if year >= DANGI_MIN_YEAR:
        year -= DANGI_OFFSET
        state = "dangi"
    if not YEAR_RANGE[0] <= year < YEAR_RANGE[1]:
        return None, "dangi_out_of_range" if state == "dangi" else "out_of_range"
    return year * 10000 + rest, state


def cutoff_of(time_split_after: str) -> int:
    y, m = time_split_after.split("-")
    return int(y) * 10000 + int(m) * 100 + 1


@dataclass
class Doc:
    id: str
    source: str
    kind: str
    input_idx: int
    unit_value: str | None  # UNIT_RULES 의 필드 값(단위 종류가 아니면 None)
    sample_key: str  # 표본 단위 열쇠(SAMPLE_FIELDS — 없으면 문서 id)
    dup_group: str | None
    law_name: str | None = None
    ministries: tuple[str, ...] = ()
    eligible: tuple[str, ...] = ()
    date_raw: Any = None
    court: str | None = None
    case_nos: tuple[str, ...] = ()
    origin_refs: tuple[
        tuple[str, tuple[str, ...]], ...
    ] = ()  # (법원, 사건번호들) — 원심판결 줄마다
    origin_unparsed: int = 0
    related_refs: tuple[tuple[str, str], ...] = ()  # (법원, 사건번호)
    related_unparsed: int = 0
    duty_ref: str | None = None  # 판례의 원천 참조조문 문자열(판 4 직무 판례 대조용)
    excluded: bool = (
        False  # metadata.triage.exclude_reason 이 있음(판 4 — QA ↔ 문서 지문 해시 간선에서만 거름)
    )


def summarize(rec: dict[str, Any], input_idx: int) -> Doc:
    meta = rec.get("metadata") or {}
    kind = str(meta.get("doc_kind") or "")
    src = meta.get("src") or {}
    unit_field = UNIT_RULES.get(kind)
    unit_value = None if unit_field is None else str(src.get(unit_field))
    sf = SAMPLE_FIELDS.get(kind)
    sample_key = (
        str(src.get(sf)) if sf is not None and src.get(sf) not in (None, "") else str(rec["id"])
    )
    d = Doc(
        rec["id"],
        rec["source"],
        kind,
        input_idx,
        unit_value,
        sample_key,
        (meta.get("triage") or {}).get("dup_group"),
    )
    d.excluded = bool((meta.get("triage") or {}).get("exclude_reason"))
    text = rec.get("text") or ""
    if kind == "law_main":
        d.law_name = src.get("법령명_한글")
        d.ministries = tuple(
            x.strip() for x in str(src.get("소관부처") or "").split(",") if x.strip()
        )
        d.eligible = tuple(articles.eligible_keys(text))
    elif kind == "precedent":
        d.date_raw = src.get("선고일자")
        d.duty_ref = src.get("참조조문") if isinstance(src.get("참조조문"), str) else None
        d.court = norm_court(src.get("법원명"))
        d.case_nos = tuple(
            m
            for part in str(src.get("사건번호") or "").split(",")
            for m in CASE_NO.findall(norm_case(part))
        )
        refs, unparsed = [], 0
        for sec in ORIGIN_SECTION.findall(text):
            for line in (x for x in sec.split("\n") if x.strip()):
                nos = tuple(CASE_NO.findall(norm_case(line)))
                court = norm_court(re.split(r"\d", line, maxsplit=1)[0])
                if nos and court:
                    refs.append((court, nos))
                else:
                    unparsed += 1
        unparsed += len(OTHER_ORIGIN_SECTION.findall(text))
        d.origin_refs, d.origin_unparsed = tuple(refs), unparsed
        rel, runp = [], 0
        for sec in RELATED_SECTION.findall(text):
            for part in sec.strip().split("-"):
                p = [x.strip() for x in part.split(",")]
                nos = CASE_NO.findall(norm_case(p[1])) if len(p) >= 2 else []
                if len(p) >= 2 and nos and norm_court(p[0]):
                    rel += [(norm_court(p[0]), n) for n in nos]
                elif part.strip():
                    runp += 1
        d.related_refs, d.related_unparsed = tuple(rel), runp
    return d


def k_for(d: Doc, s: Any) -> int:
    police = any(m in s.police_ministries for m in d.ministries)
    return s.police_statute_max if police else s.per_statute


def is_police(d: Doc, s: Any) -> bool:
    return any(m in s.police_ministries for m in d.ministries)


def pick_items(d: Doc, seed: int, s: Any) -> list[str]:
    k = k_for(d, s)
    return sorted(d.eligible, key=lambda key: sha(f"holdout:{seed}:{d.unit_value}#{key}"))[:k]


class UF:
    def __init__(self, n: int) -> None:
        self.p = list(range(n))

    def find(self, a: int) -> int:
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a: int, b: int) -> bool:
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        self.p[max(a, b)] = min(a, b)
        return True


@dataclass
class Result:
    units: list[dict[str, Any]]
    counts: dict[str, int]
    measures: dict[str, Any]
    ledger: dict[str, Any]
    sample: dict[str, Any] | None
    components: dict[str, list[str]] = field(default_factory=dict)  # group_id → unit_ids(재검사용)
    fixed_at: float | None = None
    fixed_rss_mb: float | None = None
    docs: list[Any] = field(
        default_factory=list
    )  # 이 실행이 본 문서 목록(표본이면 고른 문서) — 판 4 study.build 가 이어서 씀


def link(docs: list[Doc], regroup: tuple[str, ...]) -> tuple[UF, dict[str, int]]:
    """§3.3 간선으로 문서끼리 잇는다. 반환 = (union-find, case_links·context_hash_edges 셈)."""
    uf = UF(len(docs))
    st: Counter[str] = Counter()
    if "doc_id" in regroup:
        by_unit: dict[tuple[int, str], int] = {}
        for i, d in enumerate(docs):
            if d.unit_value is not None:
                k = (d.input_idx, d.unit_value)
                if k in by_unit:
                    uf.union(by_unit[k], i)
                else:
                    by_unit[k] = i
    if "case_key" in regroup:
        by_key: dict[tuple[str, str], list[int]] = defaultdict(list)
        by_no: dict[str, list[int]] = defaultdict(list)
        for i, d in enumerate(docs):
            if d.kind == "precedent":
                for n in d.case_nos:
                    by_key[(d.court or "", n)].append(i)
                    by_no[n].append(i)
        for ids in by_key.values():
            for j in ids[1:]:
                uf.union(ids[0], j)

        def ref(i: int, court: str, no: str) -> None:
            cands = [j for j in by_no.get(no, []) if j != i]
            same = [j for j in cands if docs[j].court == court]
            # 참조 하나마다: 법원까지 같은 판례가 있으면 linked, 번호만 같고 법원이 다른 판례는 그 수만큼 court_mismatch(이으면 안 되는 쌍 —
            # 사실표 §3 「번호는 맞는데 법원 불일치」와 같은 단위), 번호가 코퍼스에 없으면 not_in_corpus
            if same:
                st["linked"] += 1
                for j in same:
                    uf.union(i, j)
            st["court_mismatch"] += len(cands) - len(same)
            if not cands:
                st["not_in_corpus"] += 1

        for i, d in enumerate(docs):
            for court, nos in d.origin_refs:
                for no in nos:
                    ref(i, court, no)
            for court, no in d.related_refs:
                ref(i, court, no)
            st["unparsed"] += d.origin_unparsed + d.related_unparsed
    edges = 0
    if "context_hash" in regroup:
        by_hash: dict[str, int] = {}
        for i, d in enumerate(docs):
            if d.dup_group:
                if d.dup_group in by_hash:
                    edges += uf.union(by_hash[d.dup_group], i)
                else:
                    by_hash[d.dup_group] = i
    links = {
        k: int(st.get(k, 0)) for k in ("linked", "court_mismatch", "not_in_corpus", "unparsed")
    }
    return uf, {**links, "context_hash_edges": edges}


def _bin(n: int) -> str:
    return "1" if n == 1 else "2" if n == 2 else "3–5" if n <= 5 else "6–10" if n <= 10 else ">10"  # noqa: RUF001


def qualifies(d: Doc, params: Any, cutoff: int) -> dict[str, bool]:
    q = {"time_split": False, "item_sample": False, "police": False}
    if d.kind == "precedent":
        dt, _ = convert_date(d.date_raw)
        q["time_split"] = dt is not None and dt >= cutoff
    if d.kind == "law_main":
        n = min(len(d.eligible), k_for(d, params.item_sampling))
        q["item_sample"] = n > 0
        q["police"] = n > 0 and is_police(d, params.item_sampling)
    arts = getattr(params, "duty_precedent_articles", None)
    if arts and d.kind == "precedent":  # 판 4 — 직무 판례 후보가 표본에 하나는 들게(보존 바닥)
        from .study import cites  # noqa: PLC0415 — 순환 import 를 피함

        q["duty"] = cites(d.duty_ref, list(arts))
    return q


def _closure_pairs(docs: list[Doc], params: Any, cutoff: int) -> list[tuple[Doc, list[Doc]]]:
    """(시점 분리 문서, 그 문서의 성분 — 둘 이상일 때만). 성분은 docs 안에서만 잇는다."""
    regroup = tuple(k for k in USED_REGROUP_KEYS if k in params.regroup_keys)
    uf, _ = link(docs, regroup)
    comps: dict[int, list[Doc]] = defaultdict(list)
    for i, d in enumerate(docs):
        comps[uf.find(i)].append(d)
    out = []
    for i, d in enumerate(docs):
        if qualifies(d, params, cutoff)["time_split"] and len(comps[uf.find(i)]) > 1:
            out.append((d, comps[uf.find(i)]))
    return out


def _group_floor(all_docs: list[Doc], taken: set[tuple[int, str]], params: Any, cutoff: int) -> int:
    """묶음 닫기 갈래의 바닥(공통 §A3, D2-0189 ⑦): 표본에 group_closure 가 없으면 단위 둘 이상인 묶음을 가진 시점 분리 단위 중
    sha256("sample:"+열쇠) 가 가장 작은 하나와 그 묶음 전체(전체 입력에서 이은 성분)를 더함. 반환 = 더한 단위 수."""
    sampled = [d for d in all_docs if (d.input_idx, d.sample_key) in taken]
    if _closure_pairs(sampled, params, cutoff):
        return 0
    cands = _closure_pairs(all_docs, params, cutoff)
    if not cands:
        return 0
    _d, comp = min(cands, key=lambda x: sha("sample:" + x[0].sample_key))
    before = len(taken)
    taken |= {(x.input_idx, x.sample_key) for x in comp}
    return len(taken) - before


def take_sample(
    all_docs: list[Doc], n_inputs: int, params: Any, cutoff: int
) -> tuple[set[tuple[int, str]], dict[str, Any]]:
    """공통 §A3 — 입력마다 sha256("sample:"+단위 열쇠) 앞 N + 보존 바닥(시점 분리·항목 표집·경찰 소관·묶음 닫기 갈래마다 ≥ 1). floor_added = 더한 단위 수."""
    limit = params.limit
    keys: dict[int, set[str]] = defaultdict(set)
    for d in all_docs:
        if d.kind in UNIT_RULES:  # 행정규칙처럼 단위가 아닌 문서는 비율 분자에서 뺌(판 2)
            keys[d.input_idx].add(d.sample_key)
    taken: set[tuple[int, str]] = set()
    for i in range(n_inputs):
        taken |= {(i, k) for k in sorted(keys[i], key=lambda k: sha("sample:" + k))[:limit]}
    qual: dict[str, set[tuple[int, str]]] = defaultdict(set)
    for d in all_docs:
        for rule, ok in qualifies(d, params, cutoff).items():
            if ok:
                qual[rule].add((d.input_idx, d.sample_key))
    floor = 0
    for rule in ("time_split", "item_sample", "police", "duty"):
        if qual[rule] and not (qual[rule] & taken):
            taken.add(min(qual[rule], key=lambda u: sha("sample:" + u[1])))
            floor += 1
    floor += _group_floor(all_docs, taken, params, cutoff)
    units_in = sum(len(v) for v in keys.values())
    return taken, {
        "limit": limit,
        "units_in": units_in,
        "units_taken": len(taken),
        "floor_added": floor,
    }


def build(
    per_input: list[list[Doc]],
    sources: list[str],
    params: Any,
    qa: list[list[QU.Rec]] | None = None,
) -> Result:
    """qa = 평가 전용 원천의 문항 기록(입력마다 한 목록, 계약 판 3 §16) — 없으면 판 2 까지와 똑같이 돈다."""
    qa = qa or []
    cutoff = cutoff_of(params.time_split_after) if params.time_split_after else 0
    all_docs = [d for docs in per_input for d in docs]
    sample = None
    fixed_at = fixed_rss = None
    qtaken: set[str] | None = None
    if params.limit is not None:
        taken, sample = take_sample(all_docs, len(per_input), params, cutoff)
        if qa:  # §16.4 표본: qa 입력도 입력마다 단위 열쇠 해시 순 앞 N + 묶음 바닥
            qtaken, qfloor = QU.sample_take(
                qa, params.limit, UF, tuple(k for k in params.regroup_keys if k in QU.QA_KEYS)
            )
            sample["units_in"] += sum(len(x) for x in qa)
            sample["units_taken"] += len(qtaken)
            sample["floor_added"] += qfloor
        fixed_at, fixed_rss = time.monotonic(), F.peak_rss_mb()
        docs = [d for d in all_docs if (d.input_idx, d.sample_key) in taken]
    else:
        docs = all_docs
    regroup = tuple(k for k in USED_REGROUP_KEYS if k in params.regroup_keys)
    uf, links = link(docs, regroup)
    date_st: Counter[str] = Counter()
    time_docs: set[int] = set()
    for i, d in enumerate(docs):
        if d.kind != "precedent":
            continue
        dt, st = convert_date(d.date_raw)
        date_st[st] += 1
        if dt is not None and dt >= cutoff:
            time_docs.add(i)
    comps: dict[int, list[int]] = defaultdict(list)
    for i in range(len(docs)):
        comps[uf.find(i)].append(i)
    units: list[dict[str, Any]] = []
    held_comps = {uf.find(i) for i in time_docs}
    for root in sorted(held_comps):
        members = comps[root]
        # 성분 id = 성분 안 단위 열쇠(UNIT_RULES 필드 값 — 판례정보일련번호·법령키, 없으면 문서 id)의 코드포인트 최솟값(§3.3)
        gid = "group:" + min(docs[i].unit_value or docs[i].id for i in members)
        for i in members:
            d = docs[i]
            units.append(
                {
                    "unit_id": f"doc:{d.id}",
                    "kind": "doc",
                    "source": d.source,
                    "doc_id": d.id,
                    "item_key": None,
                    "group_id": gid,
                    "reason": "time_split" if i in time_docs else "group_closure",
                    "train_policy": "exclude_doc",
                }
            )
    police = {"statutes": 0, "items": 0}
    s = params.item_sampling
    for d in docs:  # 문서가 없으면(qa 만 입력) 돌지 않음
        if d.kind != "law_main":
            continue
        pol = is_police(d, s)
        police["statutes"] += pol
        for key in pick_items(d, params.seed, s):
            uid = f"item:{d.id}#{key}"
            police["items"] += pol
            units.append(
                {
                    "unit_id": uid,
                    "kind": "item",
                    "source": d.source,
                    "doc_id": d.id,
                    "item_key": key,
                    "group_id": f"group:{d.unit_value}#{key}",  # 항목 = 자기 하나가 묶음(§3.3)
                    "reason": "item_sample",
                    "train_policy": "exclude_item",
                }
            )
    qa_units: dict[str, Any] | None = None
    qa_ledger: dict[str, Any] = {}
    if qa:
        qunits, qa_units, qa_ledger = QU.build_units(qa, params, UF, qtaken)
        units += qunits
    units.sort(key=lambda u: u["unit_id"])
    counts = {r: 0 for r in (("time_split", "item_sample", "group_closure") if per_input else ())}
    if qa:
        counts.update({QU.REASON_EVAL: 0, QU.REASON_FINAL: 0})
    for u in units:
        counts[u["reason"]] += 1
    groups: dict[str, list[str]] = defaultdict(list)
    for u in units:
        groups[u["group_id"]].append(u["unit_id"])
    hist = dict.fromkeys(SIZE_BINS, 0)
    for us in groups.values():
        hist[_bin(len(us))] += 1
    in_units = {u["doc_id"] for u in units}
    by_input: dict[str, dict[str, Any]] = {}
    for i in range(len(per_input)):
        mine = [d for d in docs if d.input_idx == i]
        out = sum(d.id in in_units for d in mine)
        nak = sum(d.kind not in UNIT_RULES and d.id not in in_units for d in mine)
        by_input[f"text[{i}]"] = {
            "in": len(mine),
            "out": out,
            "dropped": {"not_a_unit_kind": nak, "not_selected": len(mine) - out - nak},
        }
    by_input.update(qa_ledger)
    ledger = {
        "in": sum(v["in"] for v in by_input.values()),
        "out": sum(v["out"] for v in by_input.values()),
        "dropped": {
            k: sum(v["dropped"][k] for v in by_input.values())
            for k in ("not_a_unit_kind", "not_selected")
        },
        "by_input": by_input,
    }
    by_source = dict.fromkeys(sorted(set(sources)), 0)
    by_policy = {"exclude_doc": 0, "exclude_item": 0}
    by_kind = {"doc": 0, "item": 0, "record": 0}
    for u in units:
        by_source[u["source"]] = by_source.get(u["source"], 0) + 1
        by_policy[u["train_policy"]] += 1
        by_kind[u["kind"]] += 1
    measures = {
        "pbench.units": {
            "by_kind": by_kind,
            "by_reason": dict(counts),
            "by_source": by_source,
            "by_policy": by_policy,
        },
        "pbench.qa_units": qa_units,
        "pbench.undated": date_st["undated"],
        "pbench.dangi_converted": date_st["dangi"] + date_st["dangi_out_of_range"],
        "pbench.date_out_of_range": date_st["out_of_range"] + date_st["dangi_out_of_range"],
        "pbench.police_stratum": police,
        "pbench.case_links": {
            k: links[k] for k in ("linked", "court_mismatch", "not_in_corpus", "unparsed")
        },
        "pbench.groups": {
            "components": len(groups),
            "multi_unit": sum(len(v) > 1 for v in groups.values()),
            "size_hist": hist,
            "context_hash_edges": links["context_hash_edges"],
        },
    }
    return Result(
        units,
        counts,
        measures,
        ledger,
        sample,
        dict(groups),
        fixed_at=fixed_at,
        fixed_rss_mb=fixed_rss,
        docs=docs,
    )


def read_inputs(
    inputs: list[F.Input], qa_inputs: list[F.Input] | None = None
) -> tuple[list[list[Doc]], list[str]] | tuple[list[list[Doc]], list[str], list[list[QU.Rec]]]:
    """text 입력 → (문서 요약 목록, 원천). qa_inputs 를 주면 (…, 기록 요약 목록)을 더하고 원천에 qa 원천을 합침(계약 판 3)."""
    per_input, sources = [], []
    for i, inp in enumerate(inputs):
        docs = [summarize(r, i) for r in F.iter_shards(inp.dir / "documents")]
        per_input.append(docs)
        sources += sorted({d.source for d in docs})
    if qa_inputs is None:
        return per_input, sources
    qa = QU.read_inputs(qa_inputs)
    for recs in qa:
        sources += sorted({r.source for r in recs})
    return per_input, sources, qa


def registry_header(
    params: Any, inputs: list[F.Input], sources: list[str], counts: dict[str, int]
) -> dict[str, Any]:
    has_text = any(inp.role.startswith("text[") for inp in inputs)
    has_qa = any(inp.role.startswith("qa[") for inp in inputs)
    has_dom = any(inp.role.startswith("qa_domain[") for inp in inputs)
    from .study import QA_DOMAIN_KEYS  # noqa: PLC0415 — 순환 import 를 피함

    used = [
        k
        for k in REGROUP_KEYS
        if k in params.regroup_keys
        and (
            (has_text and k in USED_REGROUP_KEYS)
            or (has_qa and k in QU.QA_KEYS)
            or (has_dom and k in QA_DOMAIN_KEYS)
        )
    ]
    from . import study as S  # noqa: PLC0415

    def role(inp: F.Input) -> str:
        return (
            "qa_domain"
            if inp.role.startswith("qa_domain[")
            else "qa"
            if inp.role.startswith("qa[")
            else "text"
        )

    return {
        "version": REGISTRY_VERSION,
        # qa 만 입력인 run = 단위가 사람이 정한 권리·쓰임만으로 정해져 판정용 평가 문항 목록이 될 수 있음(§16.4). text 가 있으면 보존 규칙이 사람 확정 전 — 배선 판.
        # 판 4: 도메인 QA 입력(qa_domain)이 있는 run = 연구용 보존 목록(study, rules_version 2, §17.1)
        "purpose": S.PURPOSE if has_dom else (PURPOSE if has_text else "study"),
        "rules_version": S.RULES_VERSION if has_dom else RULES_VERSION,
        "seed": params.seed,
        "regroup_keys": used,
        "sources": sorted(set(sources)),
        "inputs": [{"role": role(inp), "content_id": inp.content_id} for inp in inputs],
        "counts": dict(counts),
    }
