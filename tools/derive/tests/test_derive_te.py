# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""derive 수용 시험 DV-01~07(docs/tools/derive.md §11) — test-engineer. 합성 상류 + 하네스 tests/vslice/vslice_lib.py."""

from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _load("vslice_lib", REPO / "tests" / "vslice" / "vslice_lib.py")
mu = V.mu
pytestmark = pytest.mark.slow
LAW_KEYS = {
    "law:9900012025010199001",
    "law:9900022025020199002",
    "law:9900032025030199003",
    "law:9900042025040199004",
}


@pytest.fixture(scope="module")
def ch(tmp_path_factory) -> V.Chain:
    return V.Chain(
        mu.build(tmp_path_factory.mktemp("dv_up")), fixture_registry=True
    )  # pbench 와 떼어 시험


def _units(ch) -> set[tuple[str, str | None]]:
    return {(u["doc_id"], u["item_key"]) for u in V.registry_units(ch.ids()).values()}


def _distractor_set(ch) -> set[tuple[str, str]]:
    """보존 항목(registry item)마다 bench 와 같은 규칙으로 고른 오답 셋의 합집합 − 보존 항목(derive.md §3.1, D2-0189 ⑧)."""
    docs = {d["id"]: d for d in V.docs_of(ch.up, "law")}
    held = {
        (u["doc_id"], u["item_key"])
        for u in V.registry_units(ch.ids()).values()
        if u["kind"] == "item"
    }
    out = set()
    for doc_id, ans in held:
        elig = V.eligible_articles(docs[doc_id]["text"])
        others = sorted(
            (k for k in elig if k != ans),
            key=lambda c: hashlib.sha256(f"distract:0:{doc_id}#{ans}#{c}".encode()).hexdigest(),
        )[:3]
        out |= {(doc_id, k) for k in others}
    return out - held


def _expected_article_drops(ch) -> dict[str, int]:
    """train(law) 장부의 조문 사유별 수 — 적격 ①~⑥ 순서로 첫 사유 하나(derive.md §3.1)."""
    reg = _units(ch)
    dis = _distractor_set(ch)
    out: dict[str, int] = {}
    for d in V.docs_of(ch.up, "law"):
        if d["metadata"]["doc_kind"] != "law_main":
            continue
        arts = V.articles(d["text"])
        keys = [a["key"] for a in arts]
        titles = [a["title"] for a in arts if a["title"]]
        elig = set(V.eligible_articles(d["text"]))
        for a in arts:
            if not a["title"]:
                r = "no_title"
            elif not a["body"] or a["body"].startswith("삭제"):
                r = "deleted"
            elif keys.count(a["key"]) > 1:
                r = "duplicate_key"
            elif titles.count(a["title"]) > 1:
                r = "duplicate_title"
            elif a["title"] in V.GENERIC_TITLES_V1:
                r = "generic_title"
            elif a["key"] not in elig:
                r = "too_few_articles"
            elif (d["id"], a["key"]) in reg:
                r = "held_out"
            elif (d["id"], a["key"]) in dis or (
                a["key"]
                in f"「{d['metadata']['src']['법령명_한글']}」에서 「{a['title']}」을(를) 정한 조문은 무엇입니까?"
            ):
                r = "distractor_or_answer_in_prompt"
            else:
                continue
            out[r] = out.get(r, 0) + 1
    return out


def test_dv_01_heading_variants_and_drop_reasons(ch) -> None:
    """DV-01: 헤딩 꼴 넷(붙임·한 칸·두 칸·제목 없음)을 모두 읽고, 제목 없음·삭제·중복 열쇠·중복 제목·범용 제목·적격 4 미만을 사유별로 셈."""
    tr = ch.train("law")
    keys = {(r["meta"]["source_doc_id"], r["meta"]["unit_key"]) for r in V.rows(tr, "records")}
    assert ("law:9900022025020199002", "제3조") in keys or (
        "law:9900022025020199002",
        "제3조",
    ) in _units(ch), "두 칸 헤딩을 못 읽음"
    lg = V.measures(tr)["derive.ledger"]
    want = _expected_article_drops(ch)
    dr = dict(lg.get("dropped") or {})
    dr["distractor_or_answer_in_prompt"] = dr.pop("distractor_of_held_out", 0) + dr.pop(
        "answer_in_prompt", 0
    )  # 둘의 선후는 계약에 없음 — 합으로 봄
    got = {k: v for k, v in dr.items() if k in want}
    assert got == want, f"사유별 수 — 제품 {got} · 계약 문안 {want}"
    for r in (
        "no_title",
        "deleted",
        "duplicate_key",
        "duplicate_title",
        "generic_title",
        "too_few_articles",
    ):
        assert want.get(r, 0) >= 1 or r in ("deleted", "too_few_articles"), (
            f"fixture 가 사유 {r} 를 지나지 않음"
        )
    n_heads = sum(
        len(V.articles(d["text"]))
        for d in V.docs_of(ch.up, "law")
        if d["metadata"]["doc_kind"] == "law_main"
    )
    art_in = (
        (lg.get("by_task") or {}).get("article_number", {}).get("in")
        if isinstance(lg.get("by_task"), dict)
        else None
    )
    print("헤딩 수(독립):", n_heads, "제품 장부 in:", lg.get("in"), art_in)
    assert lg["in"] >= n_heads


def test_dv_02_distractors_and_shuffle(ch, tmp_path) -> None:
    """DV-02: 오답은 같은 법령의 다른 적격 조(정답과 겹치지 않음) — 계약 sha256 규칙 그대로, 같은 seed → 같은 보기 순서, seed 바꾸면 달라짐."""
    docs = {d["id"]: d for d in V.docs_of(ch.up, "law")}
    items = [i for i in V.rows(ch.bench("law"), "items") if i["task"] == "article_number"]
    assert items, "조문 문항 0"
    for it in items:
        d = docs[it["source_doc_id"]]
        elig = V.eligible_articles(d["text"])
        ans = it["unit_key"]
        others = sorted(
            (k for k in elig if k != ans),
            key=lambda c: hashlib.sha256(f"distract:0:{d['id']}#{ans}#{c}".encode()).hexdigest(),
        )[:3]
        want = sorted(
            [ans, *others],
            key=lambda o: hashlib.sha256(f"shuffle:0:{it['id']}:{o}".encode()).hexdigest(),
        )
        got = [o["text"] for o in it["prompt"]["options"]]
        assert got == want, (it["id"], got, want)
        assert it["answer"]["text"] == ans and got[it["answer"]["choice_index"]] == ans
        title = next(a["title"] for a in V.articles(d["text"]) if a["key"] == ans)
        assert (
            it["prompt"]["question"]
            == f"「{d['metadata']['src']['법령명_한글']}」에서 「{title}」을(를) 정한 조문은 무엇입니까?"
        )
        keymap = {o["text"]: o["key"] for o in it["prompt"]["options"]}
        assert keymap[ans] == 0 and sorted(keymap[x] for x in others) == [1, 2, 3]
    r = V.run_tool(
        "derive",
        "bench",
        ch.derive_params("law", seed=1),
        out=ch.out,
        outputs={"candidates": "law-bench-seed1"},
    )
    s1 = {
        i["id"]: [o["text"] for o in i["prompt"]["options"]]
        for i in V.rows(r.need("candidates"), "items")
    }
    s0 = {i["id"]: [o["text"] for o in i["prompt"]["options"]] for i in items}
    print("음성 대조(seed 1): 순서가 바뀐 문항 수", sum(s1.get(k) != v for k, v in s0.items()))
    assert any(s1.get(k) != v for k, v in s0.items())


def test_dv_03_holding_segmentation(ch) -> None:
    """DV-03: 판시사항 다항목(`가.`·`[1]`) 분절, 표지 둘인 항목 제외, 정답 낱말이 쟁점에 든 항목 제외."""
    got = {
        (i["source_doc_id"], i["unit_key"], i["answer"]["text"])
        for i in V.rows(ch.bench("precedent"), "items")
    }
    assert got == {
        ("prec:990001", "판시사항#1", "소극"),
        ("prec:990001", "판시사항#2", "적극"),
        ("prec:990012", "판시사항#1", "소극"),
        ("prec:990012", "판시사항#4", "소극"),
    }, sorted(got)
    tr = {
        (r["meta"]["source_doc_id"], r["meta"]["unit_key"])
        for r in V.rows(ch.train("precedent"), "records")
    }
    assert tr == {("prec:990004", "판시사항#2"), ("prec:990011", "판시사항#1")}, sorted(tr)
    lg = V.measures(ch.train("precedent"))["derive.ledger"]["dropped"]
    assert lg.get("multi_marker", 0) >= 1 and lg.get("no_marker", 0) >= 2, lg
    lb = V.measures(ch.bench("precedent"))["derive.ledger"]["dropped"]
    assert lb.get("answer_in_prompt", 0) >= 1 and lb.get("too_short", 0) >= 1, lb
    q = next(i for i in V.rows(ch.bench("precedent"), "items") if i["unit_key"] == "판시사항#1")
    assert q["prompt"]["question"].startswith("다음 판시사항의 쟁점에 대한 판단은 무엇입니까?\n")
    assert sorted(o["text"] for o in q["prompt"]["options"]) == ["소극", "적극"]
    # 음성 대조(시험 분기): 분절을 끄면 「가. …(소극) 나. …(적극)」가 한 항목 — 표지 둘이라 multi_marker 로 빠짐
    whole = V._section(
        next(d for d in V.docs_of(ch.up, "precedent") if d["id"] == "prec:990001")["text"],
        "판시사항",
    )
    print("음성 대조(분절 끔):", V.polarity_eligible(whole))
    assert V.polarity_eligible(whole) is None


def test_dv_04_bench_and_train_disjoint(ch) -> None:
    """DV-04: bench 는 보존 단위에서만, train 은 보존 단위 밖에서만 — 두 산출물의 (문서, 열쇠) 서로소."""
    reg = _units(ch)
    regdocs = {d for d, k in reg if k is None}
    bench = {
        (i["source_doc_id"], i["unit_key"])
        for s in ("law", "precedent")
        for i in V.rows(ch.bench(s), "items")
    }
    train = {
        (r["meta"]["source_doc_id"], r["meta"]["unit_key"])
        for s in ("law", "precedent")
        for r in V.rows(ch.train(s), "records")
    }
    assert not (bench & train)
    assert all((d, k) in reg or d in regdocs for d, k in bench), sorted(
        x for x in bench if x not in reg and x[0] not in regdocs
    )
    assert not [x for x in train if x in reg or x[0] in regdocs]


def test_dv_04_leak_with_mutated_registry(ch, tmp_path) -> None:
    """DV-04 음성 대조(VL-03 과 같은 짝): registry 에서 단위 하나를 지운 사본으로 정제·파생 → 그 단위의 학습 레코드가 생김을
    원래 registry 로 다시 대조해 잡음(독립 검사) + mix precheck 가 원래 registry 로 거부."""
    victim = V.leak_victim(ch.up, ch.ids())  # 다른 보존 항목의 오답 조가 아닌 것(조율자 지적 ②)

    def drop(p: Path) -> None:
        us = [u for u in V.rows(p, "units") if (u["doc_id"], u["item_key"]) != victim]
        V.write_rows(p, "units", us)
        rj = V.read_json(p / "registry.json")
        rj["counts"]["item_sample"] -= 1
        (p / "registry.json").write_text(
            V.json.dumps(rj, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    assert not ch.out.resolve().is_relative_to((REPO / "output").resolve())
    reg2 = V.recommit(ch.ids(), drop, name="id-registry-drop1", out=ch.out)
    clean_params = ch.clean_params("law", registry=V.art(reg2))
    sample = V.run_tool(
        "prep",
        "clean",
        {**clean_params, "limit": 100000},
        out=ch.out,
        outputs={"clean": "law-clean-drop1"},
    ).need("clean")
    cl = V.run_tool(
        "prep",
        "clean",
        {**clean_params, "full_run_approval": f"D2-0001@{sample.name}"},
        out=ch.out,
        outputs={"clean": "law-clean-drop1"},
    ).need("clean")
    params = ch.derive_params("law", clean=V.art(cl), registry=V.art(reg2))
    import prep_fixture as pf

    params["marks"] = V.art(pf.make_empty_marks(ch.out, [cl]))
    tr = V.run_tool(
        "derive",
        "train",
        params,
        out=ch.out,
        outputs={"training": "law-train-drop1"},
    )
    leaked = [
        r["id"]
        for r in V.rows(tr.need("training"), "records")
        if (r["meta"]["source_doc_id"], r["meta"]["unit_key"]) in _units(ch)
    ]
    print("음성 대조(단위 하나 지운 registry): 원래 registry 로 본 누출 레코드", leaked)
    assert leaked == [f"article_number:{victim[0]}:{victim[1]}"]


def test_dv_05_registry_same(ch) -> None:
    """DV-05: clean 의 registry 와 다른 registry → inputs.registry_same 거부(끝 코드 2)."""
    reg5 = V.make_fixture_registry(ch.up, name="id-registry-seed5", seed=5)
    r = V.run_tool(
        "derive",
        "bench",
        ch.derive_params("law", registry=V.art(reg5)),
        out=ch.out,
        outputs={"candidates": "law-bench-other-reg"},
    )
    assert (
        r.rc == 2
        and "input_invalid" in r.failure_errors()
        and "inputs.registry_same" in r.failure_items()
    ), r.brief()


def test_dv_06_deterministic(ch, tmp_path) -> None:
    """DV-06: 같은 입력 두 번(다른 출력 루트) → content_id 같음."""
    c2 = V.Chain(mu.build(tmp_path / "twin"), fixture_registry=True)
    for s in ("law", "precedent"):
        assert V.manifest(c2.bench(s))["content_id"] == V.manifest(ch.bench(s))["content_id"]
        assert V.manifest(c2.train(s))["content_id"] == V.manifest(ch.train(s))["content_id"]


def test_dv_07_rights_by_command(tmp_path) -> None:
    """DV-07: train = deny 원천의 clean 으로 train → rights_action_denied, bench 는 evaluate 가 allow 면 통과."""
    up = mu.build(
        tmp_path / "deny",
        denied_rights={"download": "allow", "store": "allow", "evaluate": "allow"},
    )
    denied = V.Chain(up)
    assert not denied.out.resolve().is_relative_to((REPO / "output").resolve())
    # prep2는 train=deny 입력을 먼저 거부한다. 이 상류 경계도 보존한다.
    blocked = V.run_tool(
        "prep",
        "clean",
        {**denied.clean_params("synth_denied"), "limit": 100000},
        out=denied.out,
        outputs={"clean": "denied-clean"},
    )
    assert blocked.rc == 2 and "rights.train_allowed" in blocked.failure_items()
    # derive 경계는 별도 합성 clean 사본의 권리로 독립 검사한다.
    allowed = mu.build(tmp_path / "allow", denied_rights=dict.fromkeys(V.mf.RIGHT_ACTIONS, "allow"))
    c = V.Chain(allowed)
    assert not c.out.resolve().is_relative_to((REPO / "output").resolve())
    clean = c.clean("synth_denied")
    rights = {**V.manifest(clean)["rights"], "train": "deny", "evaluate": "allow"}
    deny_clean = V.recommit(
        clean,
        lambda _p: None,
        out=c.out,
        name="synth-denied-clean-fixture",
        fields={"rights": rights},
    )
    params = c.derive_params("synth_denied", clean=V.art(deny_clean))
    import prep_fixture as pf

    params["marks"] = V.art(pf.make_empty_marks(c.out, [deny_clean]))
    tr = V.run_tool(
        "derive", "train", params, out=c.out, outputs={"training": "synth-denied-train"}
    )
    assert (
        tr.rc == 2
        and "rights_action_denied" in tr.failure_errors()
        and "rights.train_allowed" in tr.failure_items()
    ), tr.brief()
    assert tr.art_dir("training") is None
    b = V.run_tool(
        "derive", "bench", params, out=c.out, outputs={"candidates": "synth-denied-bench"}
    )
    assert b.rc == 0, b.brief()


def test_dv_common(ch) -> None:
    """공통: 레코드 꼴(messages·meta·id), postcheck 단독 재검사, 장부 보존식, 절대경로 없음, parents·rights."""
    for s in ("law", "precedent"):
        for d, kind in ((ch.bench(s), "candidates"), (ch.train(s), "training")):
            assert V.run_postcheck("derive", d, out=ch.out).rc == 0
            assert V.ledger_problems(V.measures(d), "derive") == []
            assert V.no_abs_paths(d) == []
            expected_parents = {"clean", "registry"}
            if V.manifest(ch.clean(s)).get("contract_version", 1) >= 2:
                expected_parents.add("marks")
            assert set(V.parents_by_role(d)) == expected_parents
            assert V.manifest(d)["rights"] == V.manifest(ch.clean(s))["rights"], kind
        for r in V.rows(ch.train(s), "records"):
            u, a = r["messages"]
            assert (
                u["role"] == "user" and a["role"] == "assistant" and u["content"].endswith("\n답:")
            )
            letter = a["content"].split(".")[0]
            assert (
                a["content"] == f"{letter}. {r['meta']['qa']['answer']}"
                and f"\n{letter}. {r['meta']['qa']['answer']}\n" in u["content"] + "\n"
            )
            assert (
                r["id"] == f"{r['task_name']}:{r['meta']['source_doc_id']}:{r['meta']['unit_key']}"
            )
            assert r["meta"]["split"] == "train" and r["meta"]["rule_version"] == "derive-1"
            assert r["meta"]["group_id"] == f"doc:{r['meta']['source_doc_id']}"


def test_dv_08_distractors_of_held_items_not_trained(ch) -> None:
    """DV-08(D2-0189 ⑧ 소거 단서 차단): 보존 문항의 오답 보기 조가 train 산출물의 정답으로 나오지 않음,
    dropped.distractor_of_held_out = 보존 문항 × 3(겹친 조·보존 조 제외 — 정답이 질문에 새는 조와 겹치면 그쪽으로 셀 수 있음).
    음성 대조(시험 분기): 이 거름이 없으면 그 조들이 학습 정답이 됨 — fixture 가 그 차이를 가름."""
    dis = _distractor_set(ch)
    tr = {
        (r["meta"]["source_doc_id"], r["meta"]["unit_key"])
        for r in V.rows(ch.train("law"), "records")
    }
    assert not (tr & dis), sorted(tr & dis)[:5]
    lg = V.measures(ch.train("law"))["derive.ledger"]["dropped"]
    aip = {("law:9900022025020199002", "제6조")} & dis
    assert lg.get("distractor_of_held_out") in (len(dis), len(dis) - len(aip)), (
        lg.get("distractor_of_held_out"),
        len(dis),
    )
    art = V.measures(ch.train("law"))["derive.article"]
    assert art["distractor_excluded"] == lg.get("distractor_of_held_out"), art
    # 음성 대조: 거름이 없다면 학습에 들어갔을 조(적격·비보존·정답이 질문에 안 샘)
    docs = {d["id"]: d for d in V.docs_of(ch.up, "law")}
    would = {(d, k) for d, k in dis if k in V.eligible_articles(docs[d]["text"])} - aip
    print("음성 대조(거름 끔): 학습 정답이 됐을 오답 조", len(would))
    assert would


def test_dv_measures_null_when_task_not_run(ch) -> None:
    """D2-0189 ⑨: 돌지 않은 과제의 measure 는 null(0 이 아님) — 법령 입력에는 극성이 null, 판례 입력에는 조문이 null."""
    ml, mp = V.measures(ch.train("law")), V.measures(ch.train("precedent"))
    assert ml["derive.polarity"] is None and mp["derive.article"] is None, (
        ml["derive.polarity"],
        mp["derive.article"],
    )
    assert "holding_polarity" not in (ml["derive.items"] or {}) and "article_number" not in (
        mp["derive.items"] or {}
    )
