# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""pbench `final` — 채점형 후보(항목 단위 묶음) 사이의 근접 중복이 항목 묶음을 합치지 않는다(실데이터 표본 사고 2026-11-13).

사고: `pmodel run holdout_v01 --run final --limit 300` 이 postcheck(`group.closed`)에서 「항목 단위 묶음에 단위가 2개」로 실패했다.
서로 다른 두 법령의 같은 꼴 조문(예: 제2조 정의)에서 나온 `article_number` 후보 둘이 근접 중복 간선(§20.3 ③)으로 이어져
연구용 v0 의 항목 묶음 둘이 한 성분이 되었기 때문이다. 계약(§3.3 · §20.3 ④ · types `group.closed`)은 「항목 단위는 자기 하나가 묶음,
문서·기록 묶음으로도 번지지 않음」이다 — 그래서 근접 간선이 항목 묶음에 닿으면 **받아들인 간선으로는 세되 묶음을 합치지 않는다**.

입력은 전부 합성(지어낸 문자열) — 기출·2026 기출의 실제 글 없음.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import test_pbench_final_s1 as S1
import test_pbench_final_s2 as S2
import test_pbench_v4_te as V

TWIN_Q = (
    "가상채점문항센티널 쌍둥이 조문 정의 규정 이 법에서 사용하는 용어의 뜻은 다음과 같다 몇 조인가"
)
TWINS = ("law_art:statute:1:k1", "law_art:statute:1:k2")


def twin_cands(w: S2.NW) -> dict:
    """`law_art` 후보 둘(k1·k2 — 서로 다른 항목 묶음)의 질문을 같은 글로 바꾼 후보 산출물."""
    rows = [dict(r, prompt=dict(r["prompt"])) for r in w.fw.cand_rows]
    for r in rows:
        if r["id"] in TWINS:
            r["prompt"]["question"] = TWIN_Q

    def wc(d):
        S1.zwrite(d / "items" / "shard_000000.jsonl.zst", sorted(rows, key=lambda r: r["id"]))

    return S1.write_art(
        w.sw.root,
        "derive",
        "law-bench-candidates-twin",
        "bench_candidates",
        wc,
        parents=[{"role": "registry", "content_id": w.fw.v0["content_id"]}],
        params={"fixture": "test_pbench_final_item_near", "registry": w.fw.v0},
    )


@pytest.fixture(scope="module")
def tw(tmp_path_factory):
    w = S2.NW(tmp_path_factory.mktemp("final_item_near"))
    cands = twin_cands(w)
    run = w.full(w.params(candidates=[cands]))
    return SimpleNamespace(w=w, run=run, cands=cands)


def test_item_candidates_near_dup_do_not_merge_item_groups(tw):
    """근접 중복 후보 둘 — 실행은 postcheck 를 통과하고, 항목 묶음은 각자 하나(합쳐지지 않음)."""
    assert tw.run.rc == 0, tw.run.log[-1500:]
    units = S1.rows_of(tw.run.dir("id_registry"), "units")
    items = [u for u in units if u["kind"] == "item"]
    by_g: dict[str, int] = {}
    for u in items:
        by_g[u["group_id"]] = by_g.get(u["group_id"], 0) + 1
    assert items and max(by_g.values()) == 1, "항목 단위는 자기 하나가 묶음"
    g = {
        r["id"]: r["group_id"]
        for r in S1.rows_of(tw.run.dir("suite_final_aux"))
        if r["id"].startswith("law_art:")
    }
    if set(TWINS) <= set(g):
        assert g[TWINS[0]] != g[TWINS[1]]


def test_item_near_edge_is_accepted_and_counted_but_not_merged(tw):
    """간선은 근접 판정으로 받아들여지지만 항목 묶음은 안 합쳐진다 — 조용히 없애지 않고 `item_edges_not_merged` 로 센다."""
    assert tw.run.rc == 0, tw.run.log[-1500:]
    m = S1.mj(tw.run.dir("id_registry"))["pbench.final.near_dup"]
    assert m["accepted_edges"]["eval_eval"] >= 1, "후보 쌍이 받아들여져야 시험이 뜻이 있음"
    assert m["accepted_edges"]["item_edges_not_merged"] >= 1


def test_neg_item_groups_merged_is_caught_by_group_closed(tmp_path):
    """음성 대조 — 도구 소스에서 「항목 묶음은 합치지 않음」 규칙을 빼면 같은 실행이 `group.closed` 로 실패한다."""
    w = S2.NW(tmp_path / "w")
    cands = twin_cands(w)
    src = V.mutated_src(
        tmp_path,
        [("final.py", "        if a in no_merge or b in no_merge:\n", "        if False:\n")],
    )
    run = w.fw.run({**w.params(candidates=[cands]), "limit": 2}, src=src)
    print(f"\n[음성 대조] 규칙을 뺀 실행 rc={run.rc} 실패 항목={run.items_failed()}")
    assert run.rc != 0 and "group.closed" in run.items_failed()


# ═════════════════════════ 함수 수준 — 항목 묶음만 합치지 않고 문서·기록 묶음은 그대로 합친다 ═════════════════════════
def _u(kind: str, doc: str, group: str, key: str | None = None) -> dict:
    return {
        "unit_id": f"{kind}:{doc}" + (f"#{key}" if key else ""),
        "kind": kind,
        "source": "s",
        "doc_id": doc,
        "item_key": key,
        "group_id": group,
        "reason": "item_sample" if kind == "item" else "time_split",
        "train_policy": "exclude_item" if kind == "item" else "exclude_doc",
    }


V0 = [
    _u("item", "law:1", "group:1#제2조", "제2조"),  # 항목 묶음 둘 — 서로 다른 법령의 같은 꼴 조문
    _u("item", "law:2", "group:2#제2조", "제2조"),
    _u("doc", "case:1", "group:case1"),  # 문서 묶음 둘 — 이 쪽은 근접 중복으로 합쳐지는 것이 맞음
    _u("doc", "case:2", "group:case2"),
    _u("record", "qa:v0:1", "group:case1"),  # v0 안 학습 쪽 기록(문서 묶음 안)
]
ITEM_A, ITEM_B = "v0|group:1#제2조", "v0|group:2#제2조"


def test_build_graph_merges_doc_groups_but_never_item_groups():
    from pmodel_pbench import final as FN

    g, _ = FN.build_graph(
        V0,
        [],
        [],
        {},
        near_ee=[(ITEM_A, ITEM_B), ("v0|group:case1", "v0|group:case2")],
        near_ed=[
            (ITEM_A, "qa:v0:1")
        ],  # 항목 묶음 ↔ v0 안 기록(문서 묶음) — 항목이 문서 묶음으로 번지지 않음
    )
    assert g.comp_of[ITEM_A] == "group:1#제2조" and g.comp_of[ITEM_B] == "group:2#제2조"
    assert g.comp_of["v0|group:case1"] == g.comp_of["v0|group:case2"] == "group:case1"
    assert g.edges["near_dup_merges"] == 1 and g.edges["near_dup_item_edges_not_merged"] == 2


def test_neg_build_graph_without_item_rule_merges_item_groups(monkeypatch):
    """음성 대조 — 항목 노드 집합을 비우면(규칙을 뺀 모양) 항목 묶음 둘이 한 성분이 된다(= 실데이터 사고의 모양)."""
    from pmodel_pbench import final as FN

    monkeypatch.setattr(FN, "item_only_nodes", lambda _u: set())
    g, _ = FN.build_graph(V0, [], [], {}, near_ee=[(ITEM_A, ITEM_B)], near_ed=[])
    assert g.comp_of[ITEM_A] == g.comp_of[ITEM_B]


def test_item_only_nodes_excludes_mixed_groups():
    from pmodel_pbench import final as FN

    mixed = [
        *V0,
        _u("record", "qa:v0:2", "group:1#제2조"),
    ]  # 항목 묶음에 기록이 섞이면(비정상) 항목 전용이 아님
    assert FN.item_only_nodes(V0) == {ITEM_A, ITEM_B}
    assert FN.item_only_nodes(mixed) == {ITEM_B}


def test_indep_groups_agrees_with_build_graph_on_item_edges():
    """postcheck 의 독립 재셈(`indep_groups`)도 같은 규칙 — 산출(build_graph)과 묶음 id 가 같다."""
    from pmodel_pbench import final as FN
    from pmodel_pbench import finalchecks as FC

    ee = [(ITEM_A, ITEM_B), ("v0|group:case1", "v0|group:case2")]
    g, _ = FN.build_graph(V0, [], [], {}, near_ee=ee, near_ed=[])
    comp, _dom = FC.indep_groups(V0, [], [], [], {"ee": ee, "ed": []}, None)
    for n in (ITEM_A, ITEM_B, "v0|group:case1", "v0|group:case2"):
        assert comp[n] == g.comp_of[n], n


def test_cell_metrics_item_rule_matches_build_graph_and_negative_control():
    """`overlap` 표와 `final` 의 measure 가 쓰는 `cell_metrics` 도 같은 규칙 — 항목 후보 쌍은 합쳐진 문항으로 세지 않는다(PB-107 과 같은 근거)."""
    from pmodel_pbench import near as NR

    recs = [
        NR.Rec("cand", "c1", "law", "cand:law_art", TWIN_Q, []),
        NR.Rec("cand", "c2", "law", "cand:law_art", TWIN_Q, []),
    ]
    nd = SimpleNamespace(**S2.ND)
    sc = NR.scan(recs, None, tmpl=False, nd=nd)
    ee, ed = NR.accepted(sc, 20, 60, 0.8)
    assert ee == [(0, 1)]
    name = {"c1": ITEM_A, "c2": ITEM_B}

    def cm(no_merge):
        return NR.cell_metrics(
            sc,
            ee,
            ed,
            node_name=lambda n: name[n.rid],
            dom_name=lambda rid: f"dom|{rid}",
            base_comp=lambda n: n,
            task_of={0: "law_art", 1: "law_art"},
            no_merge=no_merge,
        )

    ok, bad = cm({ITEM_A, ITEM_B}), cm(set())
    assert ok["merged_items"] == 0 and ok["by_pair"], "간선은 받아들인 것으로 셈"
    assert bad["merged_items"] == 2, "음성 대조: 규칙이 없으면 두 후보가 한 성분으로 합쳐진 문항"
