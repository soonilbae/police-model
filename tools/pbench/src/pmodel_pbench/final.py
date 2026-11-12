# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·H·D·N·Q·T)
"""`final` — 봉인 시험 묶음 0.1판 S1(docs/tools/pbench.md §20, 사람 저작 갈래).

2026 기출(`final_heldout`)·2022~2025 기출 gate 고정 목록(`final_aux`)·채점형 과제(`scored`) 묶음 셋, id_registry v0.1, 차단목록 v0.1,
겹침 보고(contam), 봉인 문항 근접 색인(near_index — S1 은 정규화 글 해시 열쇠만, MinHash 밴드는 S2).

S1 의 간선 = 연구용 v0 의 묶음 ∪ 평가 목록의 묶음 ∪ 줄기+정렬 보기 열쇠(§16.3 r2, 평가 문항끼리·평가 문항 ↔ 학습 쪽 도메인 QA).
근접 중복(길이 적응 Jaccard)·같은 지문 간선·KMMLU ↔ 기출은 S2(`near_dup` 값이 있으면 `param_value_not_implemented`).

gate 목록은 §19.4 ①~④ 와 **같은 함수**(devsuite.components·assign_exam)로 다시 구해 고정 기록 sha256 과 대조한다 — 묶음이 v0.1 에서 합쳐져도 gate 는 바뀌지 않는다.
문항 글은 어느 산출에도 싣지 않는 파일(contam·near_index·blocklist)에는 해시·id 만 쓴다.
"""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from . import _frame as F
from . import devsuite as D
from . import holdout as H
from . import norm as N
from . import qaunits as Q
from . import typechecks as T

FINAL_RULES_VERSION = 1
REGISTRY_RULES_VERSION = 3  # v0 연구용 = 2(study.RULES_VERSION) → v0.1
SUITE_PURPOSE = "final"
SUITE_NAMES = ("final_heldout", "final_aux", "scored")
LEDGER_DROPS = (
    "external_not_choice",
    "external_not_human",
    "external_excluded",
    "not_sealed",
    "context_answer_in_prompt",
    "scored_not_taken",
    "sample_not_taken",
)
NEAR_STAGE = "s1-exact-key-only"
INDEX_RULES = {
    "tmpl": None,
    "norm": N.NORM_VERSION,
    "shingle": None,
    "bands": None,
    "rows": None,
    "stage": NEAR_STAGE,
}


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def eval_ref(unit_id: str) -> str:
    """prep §17.7 — sha256(평가 unit_id) 앞 12자. 평가 문항을 글 없이 가리킴."""
    return sha(unit_id)[:12]


def compare_key(question: str, options: list[str], *, exam: bool) -> str:
    """§20.3 ③ 대조 글의 정규화 해시 — 기출 = 줄기 + 정렬한 보기(norm-1), 그 밖 = 질문. S1 은 정확 일치 열쇠로만 씀."""
    if exam:
        text = N.norm(question) + Q.Q_SEP + Q.OPT_SEP.join(sorted(N.norm(o) for o in options))
    else:
        text = N.norm(question)
    return "sha256:" + sha(text)


def item_unit_id(it: dict[str, Any]) -> str:
    """eval_ref 의 재료 — 외부 문항은 평가 목록의 record 단위 id, 채점형 후보 문항은 문항 id(평가 목록 밖이라 단위가 따로 없고 id 가 과제까지 담아 유일함)."""
    return f"record:{it['id']}" if it.get("_role_kind") == "external" else str(it["id"])


class _UF:
    """문자열 노드 union-find(결정적 — 대표는 사전순 최소)."""

    def __init__(self) -> None:
        self.p: dict[str, str] = {}

    def add(self, x: str) -> None:
        self.p.setdefault(x, x)

    def find(self, x: str) -> str:
        self.add(x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a: str, b: str) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        lo, hi = sorted((ra, rb))
        self.p[hi] = lo
        return True


# ═════════════════════════ 입력 읽기(산출물 → 메모리) ═════════════════════════
def read_domain(
    inputs: list[F.Input], wanted: set[str]
) -> tuple[dict[str, list[tuple[str, str]]], list[str], int]:
    """학습 쪽 도메인 QA(qa_domain) — 평가 열쇠(wanted)와 줄기+정렬 보기 열쇠가 같은 기록만 (열쇠 → [(기록 id, 원천)]). 글은 메모리에서 열쇠로만 쓰고 담지 않음.
    반환 = (적중, 원천 이름들, 읽은 기록 수)."""
    hits: dict[str, list[tuple[str, str]]] = defaultdict(list)
    sources: set[str] = set()
    n = 0
    for inp in inputs:
        for r in F.iter_shards(inp.dir / "records"):
            n += 1
            sources.add(str(r.get("source")))
            k = Q.question_key(r)
            if k is not None and k in wanted:
                hits[k].append((str(r["id"]), str(r.get("source"))))
    return dict(hits), sorted(sources), n


def read_marks(inp: F.Input) -> tuple[dict[str, Counter[str]], dict[str, Any]]:
    """prep cross 의 표시 겹 — eval_ref → {item·item_answer·passage: 학습 쪽 표시 수}. 표시가 없는 평가 문항은 항목이 없음(0 = 검사했으나 표시 없음)."""
    got: dict[str, Counter[str]] = defaultdict(Counter)
    for r in F.iter_shards(inp.dir / "marks"):
        ev = r.get("eval")
        if not isinstance(ev, dict):
            continue
        for ref in ev.get("eval_refs") or []:
            got[str(ref)][str(ev.get("kind"))] += 1
    try:
        hdr = F.read_json(inp.dir / "marks.json")
    except (OSError, ValueError):
        hdr = {}
    return got, hdr


def read_other_blocklists(inputs: list[F.Input]) -> tuple[list[dict[str, Any]], list[str]]:
    """개발 묶음 차단목록의 파생 층 줄(같은 열쇠는 한 줄 — 가장 작은 item_id) + id 층 단위 id 전부(복사하지 않고 덮임 검사에만 씀)."""
    merged: dict[str, dict[str, Any]] = {}
    unit_ids: set[str] = set()
    for inp in inputs:
        for r in F.iter_shards(inp.dir / "derived"):
            k = r["key"]
            if k not in merged or r["item_id"] < merged[k]["item_id"]:
                merged[k] = {"key": k, "kind": r["kind"], "item_id": r["item_id"]}
        unit_ids |= {r["unit_id"] for r in F.iter_shards(inp.dir / "ids")}
    return sorted(merged.values(), key=lambda x: x["key"]), sorted(unit_ids)


# ═════════════════════════ 외부 문항 계획 ═════════════════════════
def classify_sources(
    ext: list[tuple[str, list[dict[str, Any]]]], final_sources: list[str]
) -> tuple[dict[str, str], list[str]]:
    """원천 → final | exam | contrast. exam = 시행 연도를 읽을 수 있는 원천(2022~2025 기출), contrast = 대조만(KMMLU-Redux 등).
    한 원천에 연도를 읽는 기록과 못 읽는 기록이 섞이면 문제로 돌려줌(조용히 한쪽으로 묶지 않음)."""
    kinds: dict[str, str] = {}
    problems: list[str] = []
    seen: dict[str, list[bool]] = defaultdict(list)
    for _role, rows in ext:
        for r in rows:
            seen[str(r.get("source"))].append(D.exam_year(r) is not None)
    for src, flags in seen.items():
        if src in final_sources:
            kinds[src] = "final"
        elif all(flags):
            kinds[src] = "exam"
        elif not any(flags):
            kinds[src] = "contrast"
        else:
            kinds[src] = "mixed"
            problems.append(
                f"원천 {src!r} 에 시행 연도를 읽는 기록 {sum(flags)} 개와 못 읽는 기록 {len(flags) - sum(flags)} 개가 섞임(조용히 한쪽으로 묶지 않음)"
            )
    return kinds, problems


@dataclass
class Plan:
    items: list[dict[str, Any]]  # 적격 외부 문항(비공개 키 `_…` 포함)
    kinds: dict[str, str]
    exam: dict[str, Any] | None  # D.assign_exam 결과(2022~2025 기출) — 없으면 None
    gate_ids: list[str]
    gate_sha: str | None
    dev_side: dict[str, str]  # 개발 쪽(gate 가 아닌 기출) 문항 id → main | pool
    graph_recs: list[
        tuple[str, str, str | None]
    ]  # (기록 id, 원천, 줄기+보기 열쇠) — 적격 아닌 기록도 포함
    by_input: dict[str, dict[str, Any]]
    n_final: int


def plan_external(ext: list[tuple[str, list[dict[str, Any]]]], p: Any) -> Plan:
    """적격 문항·갈래·gate 배정. precheck 와 build 가 같은 함수를 부른다(gate 목록 대조가 build 와 같은 값을 보게)."""
    kinds, _bad = classify_sources(ext, list(p.final_heldout_sources))
    items: list[dict[str, Any]] = []
    by_input: dict[str, dict[str, Any]] = {}
    graph: list[tuple[str, str, str | None]] = []
    for role, rows in ext:
        by_input[role] = {"in": len(rows), "out": 0, "dropped": Counter()}
        for r in rows:
            src = str(r.get("source"))
            graph.append((str(r["id"]), src, Q.question_key(r)))
            it, why = H.external_item(r)
            if it is None:
                by_input[role]["dropped"][str(why)] += 1
                continue
            branch = kinds[src]
            if branch == "mixed":
                raise F.Fail(
                    "input_invalid",
                    f"원천 {src!r} 에 시행 연도를 읽는 기록과 못 읽는 기록이 섞임",
                    "inputs.external_roles",
                )
            it["_qkey"] = Q.question_key(r)
            it["_year"] = D.exam_year(r)
            it["_ctx"] = D.wants_context(r)
            it["_ref_doc"] = D.ref_doc_id(r)
            it["_role"] = role
            it["_role_kind"] = "external"
            it["_branch"] = branch
            it["_orig_q"] = it["prompt"]["question"]
            it["exposure"] = {"question": "blocked", "source_text": "external"}
            tb = getattr(p, "task_by", None)
            if tb:
                val = D.field_value(r, tb)
                if val is None:
                    raise F.Fail(
                        "input_invalid",
                        f"{r.get('id')}: metadata.src.{tb} 가 없거나 비어 있음(조용히 기타로 묶지 않음)",
                        "params.dev_fields",
                    )
                it["task"] = f"{H.EXTERNAL_TASK_PREFIX}{src}:{val}"
            else:
                it["task"] = f"{H.EXTERNAL_TASK_PREFIX}{src}"
            items.append(it)
    exam_items = [it for it in items if it["_branch"] == "exam"]
    exam = None
    gate_ids: list[str] = []
    dev_side: dict[str, str] = {}
    if exam_items:
        comp = D.components(exam_items)
        exam = D.assign_exam(exam_items, comp, p.exam_split.gate, p.exam_split.tune, p.seed)
        gate_ids = list(exam["gate_ids"])
        gates = set(gate_ids)
        for it in exam_items:
            if it["id"] not in gates:
                dev_side[it["id"]] = str(exam["side"][comp[it["id"]]])
    return Plan(
        items=items,
        kinds=kinds,
        exam=exam,
        gate_ids=gate_ids,
        gate_sha=D.ids_sha256(gate_ids) if exam_items else None,
        dev_side=dev_side,
        graph_recs=graph,
        by_input=by_input,
        n_final=sum(1 for it in items if it["_branch"] == "final"),
    )


# ═════════════════════════ 묶음 그래프 · v0.1 ═════════════════════════
@dataclass
class Graph:
    comp_of: dict[str, str]  # 노드(`v0|<묶음>`·`ev|<묶음>`·`dom|<기록 id>`) → 성분 id
    edges: dict[str, int]
    members: dict[str, list[str]] = field(default_factory=dict)  # 성분 id → 노드들


def build_graph(
    v0_units: list[dict[str, Any]],
    eval_units: list[dict[str, Any]],
    graph_recs: list[tuple[str, str, str | None]],
    dom_hits: dict[str, list[tuple[str, str]]],
) -> tuple[Graph, dict[str, str]]:
    """간선 = v0 묶음(노드) ∪ 평가 목록 묶음(노드) ∪ 줄기+정렬 보기 열쇠(평가 문항끼리·평가 ↔ 학습 쪽 도메인 QA). 성분 id = 구성 묶음 id 의 사전순 최소.
    반환의 둘째 = 평가 기록 id → 평가 목록 묶음 id."""
    uf = _UF()
    v0_rec = {u["doc_id"]: u["group_id"] for u in v0_units if u["kind"] == "record"}
    for u in v0_units:
        uf.add(f"v0|{u['group_id']}")
    ev_group = {u["doc_id"]: u["group_id"] for u in eval_units if u["kind"] == "record"}
    for u in eval_units:
        uf.add(f"ev|{u['group_id']}")
    by_key: dict[str, list[str]] = defaultdict(list)
    for rid, _src, k in graph_recs:
        if k is not None and rid in ev_group:
            by_key[k].append(f"ev|{ev_group[rid]}")
    n_keys = 0
    for k, nodes in by_key.items():
        for rid, _src in dom_hits.get(k, []):
            nodes.append(f"v0|{v0_rec[rid]}" if rid in v0_rec else f"dom|{rid}")
        if len(set(nodes)) > 1:
            n_keys += 1
        for n in nodes[1:]:
            uf.union(nodes[0], n)
    members: dict[str, list[str]] = defaultdict(list)
    for n in sorted(uf.p):
        members[uf.find(n)].append(n)

    def gid(n: str) -> str:
        return "group:" + n[4:] if n.startswith("dom|") else n.split("|", 1)[1]

    comp_of: dict[str, str] = {}
    out_members: dict[str, list[str]] = {}
    for ns in members.values():
        cid = min(gid(n) for n in ns)
        out_members[cid] = ns
        for n in ns:
            comp_of[n] = cid
    edges = {
        "v0_groups": len({u["group_id"] for u in v0_units}),
        "eval_groups": len({u["group_id"] for u in eval_units}),
        "r2_key_classes_merging": n_keys,
    }
    return Graph(comp_of, edges, out_members), ev_group


def build_v01(
    v0_units: list[dict[str, Any]],
    graph: Graph,
    dom_hits: dict[str, list[tuple[str, str]]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """v0 단위 전부(같은 id·사유·정책, 묶음 id 는 합쳐지면 바뀜) + 평가·봉인 문항과 한 성분이 된 학습 쪽 기록(사유 group_closure·정책 exclude_item)."""
    comp_of = graph.comp_of
    units: list[dict[str, Any]] = []
    pol_by_comp: dict[str, set[str]] = defaultdict(set)
    docs_by_comp: set[str] = set()
    for u in v0_units:
        cid = comp_of[f"v0|{u['group_id']}"]
        units.append({**u, "group_id": cid})
        pol_by_comp[cid].add(u["train_policy"])
        if u["kind"] == "doc" and u["train_policy"] == "exclude_doc":
            docs_by_comp.add(cid)
    src_of: dict[str, str] = {}
    for rows in dom_hits.values():
        for rid, s in rows:
            src_of[rid] = s
    added: list[dict[str, Any]] = []
    for n, cid in sorted(comp_of.items()):
        if not n.startswith("dom|"):
            continue
        members = graph.members[cid]
        if not any(m.startswith("ev|") for m in members):
            continue  # 평가 문항과 닿지 않은 학습 쪽 기록은 단위가 되지 않음(학습 쪽)
        rid = n[4:]
        pol = "exclude_doc" if cid in docs_by_comp else "exclude_item"
        added.append(
            {
                "unit_id": f"record:{rid}",
                "kind": "record",
                "source": src_of[rid],
                "doc_id": rid,
                "item_key": None,
                "group_id": cid,
                "reason": "group_closure",
                "train_policy": pol,
            }
        )
    units += added
    units.sort(key=lambda u: u["unit_id"])
    conflicts = sum(1 for ps in pol_by_comp.values() if len(ps) > 1)
    old_group = {u["unit_id"]: u["group_id"] for u in v0_units}
    meas = {
        "units": len(added),
        "by_source": dict(sorted(Counter(u["source"] for u in added).items())),
        "by_reason": {"group_closure": len(added)} if added else {},
        "records_with_derived": None,  # 계약에 뜻이 적혀 있지 않아 재지 않음(보고에 계약 질문으로)
        "near_dup_applied": False,
        "policy_conflicts": conflicts,
        "groups_changed": sum(
            1
            for u in units
            if u["unit_id"] in old_group and old_group[u["unit_id"]] != u["group_id"]
        ),
    }
    return units, meas


def registry_header(
    v0_header: dict[str, Any],
    units: list[dict[str, Any]],
    dom_sources: list[str],
    p: Any,
    inputs_meta: list[dict[str, str]],
) -> dict[str, Any]:
    return {
        "version": "v0.1",
        "purpose": "study",
        "rules_version": REGISTRY_RULES_VERSION,
        "seed": p.seed,
        "regroup_keys": list(p.regroup_keys),
        "sources": sorted(set(v0_header.get("sources") or []) | set(dom_sources)),
        "inputs": inputs_meta,
        "counts": dict(sorted(Counter(u["reason"] for u in units).items())),
    }


def group_stats(units: list[dict[str, Any]]) -> dict[str, Any]:
    sizes = Counter(u["group_id"] for u in units)
    hist = {"1": 0, "2": 0, "3–5": 0, "6–10": 0, ">10": 0}
    for n in sizes.values():
        hist[
            "1" if n == 1 else "2" if n == 2 else "3–5" if n <= 5 else "6–10" if n <= 10 else ">10"
        ] += 1
    return {
        "components": len(sizes),
        "multi_unit": sum(1 for n in sizes.values() if n > 1),
        "size_hist": hist,
        "context_hash_edges": None,  # S1 은 같은 지문 간선을 더하지 않음(재지 않음)
    }


# ═════════════════════════ 묶음(suite) 짓기 ═════════════════════════
def _clean(it: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in it.items() if not k.startswith("_")}


def sample_take(rows: list[dict[str, Any]], comp_of_item: dict[str, str], limit: int) -> set[str]:
    """§20.10 — 갈래(묶음 하나·채점형 과제마다) 안에서 성분을 sha256("sample:<성분 id>") 순 앞 limit 개(바닥 ≥ 1 — limit ≥ 1)."""
    by_comp: dict[str, list[str]] = defaultdict(list)
    for it in rows:
        by_comp[comp_of_item[it["id"]]].append(it["id"])
    keep = sorted(by_comp, key=lambda c: (sha(f"sample:{c}"), c))[:limit]
    return {i for c in keep for i in by_comp[c]}


def positions(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """§4.2 정답 위치 균형(balanced_cyclic) — 과제마다 id 순으로 i % 보기 수 자리에."""
    by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in sorted(items, key=lambda x: x["id"]):
        by_task[it["task"]].append(it)
    out: list[dict[str, Any]] = []
    for t in sorted(by_task):
        out += [H.place(x, i % len(x["prompt"]["options"])) for i, x in enumerate(by_task[t])]
    return sorted(out, key=lambda x: x["id"])


def suite_header(
    tier: str,
    rows: list[dict[str, Any]],
    p: Any,
    inputs_meta: list[dict[str, str]],
    *,
    note: dict[str, Any],
) -> dict[str, Any]:
    by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for x in rows:
        by_task[x["task"]].append(x)
    tasks = {}
    for t in sorted(by_task):
        k = max(len(x["prompt"]["options"]) for x in by_task[t])
        counts = [0] * k
        for x in by_task[t]:
            counts[x["answer"]["choice_index"]] += 1
        tasks[t] = {"n": len(by_task[t]), "scoring": "choice", "position_counts": counts}
    human = sum(1 for x in rows if x["item_origin"] in ("human", "derived"))
    gen = Counter(
        (x.get("gen") or {}).get("model") for x in rows if x["item_origin"] == "generated"
    )
    return {
        "tier": tier,
        "suite_rules_version": H.SUITE_RULES_VERSION,
        "seed": p.seed,
        "purpose": SUITE_PURPOSE,
        "tasks": tasks,
        "inputs": inputs_meta,
        "origins": {
            "human": human,
            "generated": sum(gen.values()),
            "generated_by_model": {
                str(k): v for k, v in sorted(gen.items(), key=lambda kv: str(kv[0]))
            },
        },
        "final": {"rules_version": FINAL_RULES_VERSION, **note},
    }


@dataclass
class FinalBuilt:
    suites: dict[str, list[dict[str, Any]]]
    suite_json: dict[str, dict[str, Any]]
    units: list[dict[str, Any]]
    reg_header: dict[str, Any]
    ids: list[dict[str, Any]]
    derived: list[dict[str, Any]]
    blocklist_json: dict[str, Any]
    contam_rows: list[dict[str, Any]]
    contam_json: dict[str, Any]
    near_rows: list[dict[str, Any]]
    near_json: dict[str, Any]
    measures: dict[str, Any]
    ledger: dict[str, Any]
    sample: dict[str, Any] | None
    graph: Graph | None = None
    plan: Plan | None = None
    fixed_at: float | None = None
    fixed_rss_mb: float | None = None


def build(
    *,
    ext: list[tuple[str, list[dict[str, Any]]]],
    cands: list[tuple[str, list[dict[str, Any]]]],
    v0_units: list[dict[str, Any]],
    v0_header: dict[str, Any],
    eval_units: list[dict[str, Any]],
    dom_hits: dict[str, list[tuple[str, str]]],
    dom_sources: list[str],
    marks: dict[str, Counter[str]],
    other_derived: list[dict[str, Any]],
    docs: dict[str, str] | None,
    p: Any,
    inputs_meta: list[dict[str, str]],
    inputs_are_sample: bool,
) -> FinalBuilt:
    plan = plan_external(ext, p)
    graph, ev_group = build_graph(v0_units, eval_units, plan.graph_recs, dom_hits)
    comp_of = graph.comp_of
    v0_items = {(u["doc_id"], u["item_key"]): u for u in v0_units if u["kind"] == "item"}
    v0_docs = {u["doc_id"]: u for u in v0_units if u["kind"] == "doc"}
    gates = set(plan.gate_ids)
    by_input = plan.by_input
    drops: dict[str, Counter[str]] = {r: v["dropped"] for r, v in by_input.items()}

    # ── 외부 문항 → 갈래
    pools: dict[str, list[dict[str, Any]]] = {"final_heldout": [], "final_aux": []}
    for it in plan.items:
        b = it["_branch"]
        if b == "final":
            pools["final_heldout"].append(it)
        elif b == "exam" and it["id"] in gates:
            pools["final_aux"].append(it)
        else:
            drops[it["_role"]]["not_sealed"] += 1
    for it in plan.items:
        if it["id"] not in ev_group:
            raise F.Fail(
                "input_invalid",
                f"{it['id']}: 평가 목록(registry_eval)에 record 단위가 없음",
                "inputs.external_registered",
            )
        it["group_id"] = comp_of[f"ev|{ev_group[it['id']]}"]

    # ── 후보(채점형) 문항
    cand_by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for role, rows in cands:
        by_input[role] = {"in": len(rows), "out": 0, "dropped": Counter()}
        drops[role] = by_input[role]["dropped"]
        for r in rows:
            row = {k: r[k] for k in T.CAND_KEYS}
            if isinstance(r.get("title"), str) and r["title"].strip():
                row["title"] = r["title"]
            row["reviewed_by"] = None
            row["exposure"] = H.exposure_for(r, v0_items, v0_docs)
            node = f"v0|{r['group_id']}"
            if node not in comp_of:
                raise F.Fail(
                    "input_invalid",
                    f"{r['id']}: group_id {r['group_id']!r} 가 연구용 보존 목록에 없음",
                    "inputs.candidates_registry_same",
                )
            row["group_id"] = comp_of[node]
            row["_role"] = role
            row["_role_kind"] = "candidate"
            row["_orig_q"] = row["prompt"]["question"]
            cand_by_task[row["task"]].append(row)
    scored: list[dict[str, Any]] = []
    for task, rows in sorted(cand_by_task.items()):
        by_comp: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for x in rows:
            by_comp[x["group_id"]].append(x)
        taken = 0
        for c in sorted(by_comp, key=lambda c: (sha(f"scored:{p.seed}:{task}:{c}"), c)):
            if taken >= p.scored_min_items:
                for x in by_comp[c]:
                    drops[x["_role"]]["scored_not_taken"] += 1
                continue
            scored += by_comp[c]
            taken += len(by_comp[c])
    pools["scored"] = scored

    # ── 표본(§20.10) — 갈래마다 성분 앞 N 개
    sample = None
    if p.limit is not None and inputs_are_sample:  # 입력이 표본이면 전부(공통 §A3)
        n_comp = len({it["group_id"] for rows in pools.values() for it in rows})
        sample = {"limit": p.limit, "units_in": n_comp, "units_taken": n_comp}
    elif p.limit is not None:
        all_comp = {it["id"]: it["group_id"] for rows in pools.values() for it in rows}
        total_units = len({c for c in all_comp.values()})
        keep: set[str] = set()
        for name, rows in pools.items():
            if name == "scored":
                by_t: dict[str, list[dict[str, Any]]] = defaultdict(list)
                for it in rows:
                    by_t[it["task"]].append(it)
                for rr in by_t.values():
                    keep |= sample_take(rr, all_comp, p.limit)
            else:
                keep |= sample_take(rows, all_comp, p.limit)
        for name, rows in pools.items():
            for it in rows:
                if it["id"] not in keep:
                    drops[it["_role"]]["sample_not_taken"] += 1
            pools[name] = [it for it in rows if it["id"] in keep]
        taken_units = len({it["group_id"] for rows in pools.values() for it in rows})
        sample = {"limit": p.limit, "units_in": total_units, "units_taken": taken_units}

    # ── 지문 접기(§20.3 ②) — 정답 글이 든 문항은 싣지 않고 셈
    leaked = {n: 0 for n in SUITE_NAMES}
    for name in ("final_heldout", "final_aux"):
        kept = []
        for it in pools[name]:
            if it["_ctx"]:
                did = it["_ref_doc"]
                bad = D.context_problem(
                    {
                        "id": it["id"],
                        "prompt": {"context_mode": "embedded"},
                        "doc_ref": {"doc_id": did, "resolved": did is not None},
                    },
                    docs,
                )
                if bad is not None:
                    raise F.Fail("input_invalid", bad, "inputs.context_docs")
                it["prompt"] = {
                    **it["prompt"],
                    "question": D.fold_context(docs[did], it["prompt"]["question"]),  # type: ignore[index]
                }
                it["_ctx_folded"] = True
                if D.context_leak(it):
                    leaked[name] += 1
                    drops[it["_role"]]["context_answer_in_prompt"] += 1
                    continue
            kept.append(it)
        pools[name] = kept

    # ── 보기 위치: 기출은 원천 그대로, 채점형은 균형 배치
    suites: dict[str, list[dict[str, Any]]] = {
        "final_heldout": sorted(pools["final_heldout"], key=lambda x: x["id"]),
        "final_aux": sorted(pools["final_aux"], key=lambda x: x["id"]),
        "scored": positions(pools["scored"]),
    }
    # 묶음 → 문항 분포(같은 성분에 든 봉인 갈래)
    suites_of_comp: dict[str, set[str]] = defaultdict(set)
    for name, rows in suites.items():
        for it in rows:
            suites_of_comp[it["group_id"]].add(name)
    cross_tier = {c for c, s in suites_of_comp.items() if len(s) > 1}

    for rows in suites.values():
        for it in rows:
            by_input[it["_role"]]["out"] += 1

    # ── 차단목록 v0.1(원문 질문으로)
    units, v01 = build_v01(v0_units, graph, dom_hits)
    orig_items = [
        {**it, "prompt": {**it["prompt"], "question": it["_orig_q"]}}
        for rows in suites.values()
        for it in rows
    ]
    mine, collisions, without_title = H.derived_layer(orig_items)
    merged = {r["key"]: dict(r) for r in mine}
    from_other = 0
    other_collisions = 0
    for r in other_derived:
        k = r["key"]
        if k in merged:
            other_collisions += 1
            merged[k]["item_id"] = min(merged[k]["item_id"], r["item_id"])
        else:
            merged[k] = dict(r)
            from_other += 1
    derived = sorted(merged.values(), key=lambda x: x["key"])
    ids = [
        {
            "unit_id": u["unit_id"],
            "doc_id": u["doc_id"],
            "item_key": u["item_key"],
            "train_policy": u["train_policy"],
        }
        for u in units
    ]
    has_title = any(r["kind"] == "title_answer" for r in derived)
    blocklist_json = {
        "norm_version": N.NORM_VERSION,
        "key_rule": N.KEY_RULE + (N.TITLE_KEY_RULE if has_title else ""),
        "layers": {"ids": len(ids), "derived": len(derived)},
        "inputs": inputs_meta,
    }

    # ── contam · near_index
    contam_rows: list[dict[str, Any]] = []
    near_rows: list[dict[str, Any]] = []
    train_hit_items = {n: 0 for n in SUITE_NAMES}
    for name, rows in suites.items():
        for it in rows:
            ref = eval_ref(item_unit_id(it))
            ext_item = it.get("_role_kind") == "external"
            hits = None
            if ext_item:
                c = marks.get(ref, Counter())
                hits = {
                    "item": int(c.get("item", 0)),
                    "item_answer": int(c.get("item_answer", 0)),
                    "passage": int(c.get("passage", 0)),
                    "citation": None,
                }
                if any(v for k, v in hits.items() if k != "citation"):
                    train_hit_items[name] += 1
            contam_rows.append(
                {
                    "eval_ref": ref,
                    "suite": name,
                    "origin": it["item_origin"],
                    "train_hits": hits,
                    "kmmlu_hit": None,
                    "cross_tier": it["group_id"] in cross_tier,
                }
            )
            opts = [o["text"] for o in it["prompt"]["options"]]
            exam_like = ext_item
            q0 = it["_orig_q"]
            near_rows.append(
                {
                    "eval_ref": ref,
                    "suite": name,
                    "len_norm": len(N.norm(q0)),
                    "exact_key": compare_key(q0, opts, exam=exam_like),
                    "bands": [],
                }
            )
    contam_rows.sort(key=lambda r: (r["eval_ref"], r["suite"]))
    near_rows.sort(key=lambda r: (r["eval_ref"], r["suite"]))
    sealed_comps = set(suites_of_comp)
    dev_conf = sorted(
        (
            {"item_id": i, "dev_suite": s}
            for i, s in plan.dev_side.items()
            if comp_of[f"ev|{ev_group[i]}"] in sealed_comps
        ),
        key=lambda x: x["item_id"],
    )
    contam_json = {
        "rules": {"eval_ref": "sha256(unit_id)[:12]", "stage": NEAR_STAGE, "citation": None},
        "dev_conflicts": dev_conf,
        "kmmlu_hits": None,  # S2(KMMLU-Redux ↔ 기출) — 재지 않음(0 아님)
        "inputs": inputs_meta,
    }
    near_json = {"rules": INDEX_RULES, "inputs": inputs_meta, "counts": {"items": len(near_rows)}}

    # ── 거대 성분 · measures · ledger
    giant = {"max_share": None, "task": None, "n": None, "component": None}
    for rows in suites.values():
        by_t: dict[str, Counter[str]] = defaultdict(Counter)
        for it in rows:
            by_t[it["task"]][it["group_id"]] += 1
        for t, c in by_t.items():
            tot = sum(c.values())
            comp, n = max(c.items(), key=lambda kv: (kv[1], kv[0]))
            share = round(
                n / tot, 6
            )  # 재셈(finalpost.giant)과 같은 반올림 — 같은 몫이면 먼저 만난 과제
            if giant["max_share"] is None or share > giant["max_share"]:
                giant = {"max_share": share, "task": t, "n": n, "component": comp}
    giant_out = {k: giant[k] for k in ("max_share", "task", "n")}
    tiers = {"final_heldout": "final_heldout", "final_aux": "final_aux", "scored": p.scored_tier}
    suite_json: dict[str, dict[str, Any]] = {}
    for name, rows in suites.items():
        suite_json[name] = suite_header(
            tiers[name],
            rows,
            p,
            inputs_meta,
            note={
                "branch": name,
                "gate_ids_sha256": plan.gate_sha if name == "final_aux" else None,
                "near_dup_applied": False,
            },
        )
    total_drop: Counter[str] = Counter()
    for v in by_input.values():
        total_drop.update(v["dropped"])
    for v in by_input.values():
        v["dropped"] = dict(v["dropped"])
    ledger = {
        "in": sum(v["in"] for v in by_input.values()),
        "out": sum(v["out"] for v in by_input.values()),
        "dropped": {n: int(total_drop.get(n, 0)) for n in LEDGER_DROPS}
        | {n: int(c) for n, c in total_drop.items() if n not in LEDGER_DROPS},
        "by_input": by_input,
    }
    origins = {
        n: dict(Counter(it["item_origin"] for it in rows))
        | {
            k: 0
            for k in ("human", "derived", "generated")
            if k not in {it["item_origin"] for it in rows}
        }
        for n, rows in suites.items()
    }
    gstats = group_stats(units) | {"edges": graph.edges}
    measures = {
        "pbench.final.suites": {
            n: {
                "n": len(rows),
                "by_task": dict(sorted(Counter(it["task"] for it in rows).items())),
                "by_year": (
                    dict(
                        sorted(
                            Counter(
                                str(it["_year"]) for it in rows if it.get("_year") is not None
                            ).items()
                        )
                    )
                    if n != "scored"
                    else None
                ),
                "position_counts": {
                    t: v["position_counts"] for t, v in suite_json[n]["tasks"].items()
                },
            }
            for n, rows in suites.items()
        },
        "pbench.final.gate_ids_sha256": plan.gate_sha,
        "pbench.final.context_answer_in_prompt": leaked,
        "pbench.final.cross_tier_components": len(cross_tier),
        "pbench.final.origins": origins,
        "pbench.v01_added": v01,
        "pbench.groups": gstats,
        "pbench.giant_component": giant_out,
        "pbench.contam": {
            "train_hit_items": train_hit_items,
            "kmmlu_hits": None,
            "dev_conflicts": len(dev_conf),
        },
        "pbench.blocklist": {
            "ids": len(ids),
            "derived": len(derived),
            "key_collisions": collisions,
            "by_kind": {
                k: sum(1 for r in derived if r["kind"] == k)
                for k in ("question", "question_answer", "title_answer")
            },
            "without_title": without_title,
            "from_other": from_other,
            "other_collisions": other_collisions,
        },
    }
    return FinalBuilt(
        suites={n: [_clean(x) for x in rows] for n, rows in suites.items()},
        suite_json=suite_json,
        units=units,
        reg_header=registry_header(v0_header, units, dom_sources, p, inputs_meta),
        ids=ids,
        derived=derived,
        blocklist_json=blocklist_json,
        contam_rows=contam_rows,
        contam_json=contam_json,
        near_rows=near_rows,
        near_json=near_json,
        measures=measures,
        ledger=ledger,
        sample=sample,
        graph=graph,
        plan=plan,
    )
