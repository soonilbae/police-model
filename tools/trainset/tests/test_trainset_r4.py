# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭
"""trainset 구현 회차 4 자기 시험(최소) — 019 T4(주문 라벨)·T5(죄명)·T8(참조조문) · 해석례 극성 T12 · `sheet`(interp_polarity) · 검수 관문.

계약 수용 시험(TS-07·TS-10·TS-21 정식 판)·골든·음성 대조 묶음은 test-engineer 몫. 여기는 끝 조건을 스스로 확인하는 최소 묶음.
글은 모두 지어낸 가상 사건·가상 질의(실데이터 없음).
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest
import trainset_qafix as Q
import trainset_testlib as L
from pmodel_trainset import checks as C
from pmodel_trainset import disposal as DP
from pmodel_trainset import interp as IP
from pmodel_trainset import review as RV
from pmodel_trainset._vendor import pmodel_verify as V

S019 = "aihub_019"
CRIM = "aihub_criminal"


def jdoc(k: str, *, head: bool = True) -> dict[str, Any]:
    body = (
        f"# [가상{k}]\n\n가상지방법원 판결\n\n가상죄명 사건\n\n주 문\n\n피고인의 항소를 기각한다.\n\n이 유\n\n1. 가상 이유 {k} 이다.\n\n"
        "2. 그러므로 주문과 같이 판결한다."
        if head
        else f"# [가상{k}]\n\n주문 줄이 없는 가상 판결 {k}.\n\n이유\n\n가상 이유."
    )
    return Q._doc(f"{S019}:judgment:J{k}", S019, "p019_judgment", body)  # noqa: SLF001


def rec019(
    k: str, cf: str, dc: list[str], case: str, facts: list[str], refs: list[str], doc: bool = True
) -> dict[str, Any]:
    src = {"caseField": cf, "disposalcontent": dc, "disposalform": "10", "caseNm": case,
           "facts": {"bsisFacts": facts}, "relateLaword": refs}  # fmt: skip
    labels = [{"field": "disposalform", "value": "10"}] + [
        {"field": "relateLaword", "value": x} for x in refs
    ]
    return Q.qa_rec(f"qa:{S019}:Q{k}", S019, "label", "judgment", doc_id=f"{S019}:judgment:J{k}" if doc else None, src=src,
                    answer={"labels": labels})  # fmt: skip


def world019() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    docs = [jdoc(k) for k in ("1", "2", "3", "4", "5", "8")] + [jdoc("6", head=False)]
    recs = [
        rec019("1", "2", ["피고인의 항소를 기각한다."], "가상절도,가상사기", ["피고인은 가상 물건을 가져갔다."], ["형법 제329조", "형법 제347조"]),
        rec019("2", "1", ["피고는 원고에게 1,000원을 지급하라.", "소송비용은 피고가 부담한다."], "가상대여금", ["원고는 돈을 빌려주었다."], ["민법 제598조"]),
        rec019("3", "3", ["원고의 항소를 기각한다.", "따라서 원고의 주장은 이유 없다."], "가상처분취소", ["원고는 처분을 받았다."], ["행정소송법 제8조"]),
        rec019("4", "2", ["피고인을 징역 1년에 처한다."], "가상사기", ["피고인은 가상사기 범행을 하였다."], ["형법 제347조"]),
        rec019("5", "2", ["피고인을 벌금 100만원에 처한다."], "가상폭행", [], ["형법 제260조"]),
        rec019("6", "2", ["피고인의 항소를 기각한다."], "가상횡령", ["피고인은 맡은 돈을 썼다."], ["형법 제355조"]),
        rec019("7", "2", ["피고인의 항소를 기각한다."], "가상배임", ["피고인은 임무를 어겼다."], ["형법 제355조"], doc=False),
        rec019("8", "2", ["피고인의 항소를 기각한다."], "가상절도", ["피고인은 가상 물건을 훔쳤다."], ["형법 제329조"]),
    ]  # fmt: skip
    return docs, recs


def idoc(k: str, q: str, a: str) -> dict[str, Any]:
    return Q._doc(
        f"{CRIM}:interp:I{k}",
        CRIM,
        "lawqa_interp",
        f"# 해석례 I{k}\n\n## 질의요지\n\n{q}\n\n## 회답\n\n{a}\n\n## 이유\n\n가상 이유.",
    )  # noqa: SLF001


def world_interp() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    docs = [
        idoc("1", "가상법에 따라 가상청장은 가상 허가를 취소할 수 있는지?", "가상청장은 가상법에 따라 가상 허가를 취소할 수 있습니다.\n\n그 밖의 설명."),
        idoc("2", "가상 시설이 가상법 제2조의 가상 대상에 해당하는지?", "가상 시설은 가상법 제2조의 가상 대상에 해당하지 않습니다."),
        idoc("3", "가상 신고는 언제까지 하여야 하는지?", "가상 신고는 사유가 생긴 날부터 30일 이내에 하여야 합니다."),
        idoc("4", "가상 위원회는 가상 심의를 생략할 수 있는지?", "가상 위원회는 가상 심의를 생략할 수 없습니다."),
    ]  # fmt: skip

    def r(rid: str, sub: str, k: str) -> dict[str, Any]:
        kind = "free" if sub == "interp_qa" else "summary"
        return Q.qa_rec(f"qa:{CRIM}:{rid}", CRIM, kind, sub, question="가상 질문입니까?", instruction="가상 지시.",
                        answer={"text": "가상 답입니다."}, doc_id=f"{CRIM}:interp:I{k}")  # fmt: skip

    recs = [
        r("H1", "interp_qa", "1"),
        r("H2", "interp_qa", "2"),
        r("H3", "interp_qa", "3"),
        r("H4", "interp_qa", "4"),
        r("H5", "interp_sum", "4"),
    ]
    return docs, recs


def make_world(out: Path) -> dict[str, Any]:
    units = [*L._units(False), {"unit_id": f"record:qa:{S019}:Q8", "kind": "record", "source": S019, "doc_id": f"qa:{S019}:Q8",  # noqa: SLF001
             "item_key": None, "group_id": "group:Q8", "reason": "case_reserve", "train_policy": "exclude_item"}]  # fmt: skip
    head = {"version": "v0", "purpose": "study", "rules_version": "fixture", "seed": 0, "regroup_keys": [], "sources": ["aihub_019", "aihub_115", "law", "precedent"],
            "inputs": [], "counts": {"units": len(units)}}  # fmt: skip
    reg = L.write_artifact(out, tool="pbench", name="id-registry-study-v0", type_="id_registry",
                           shards={"units": sorted(units, key=lambda u: u["unit_id"])}, jsons={"registry.json": head})  # fmt: skip
    regf = L.write_artifact(out, tool="pbench", name="id-registry-v01", type_="id_registry",
                            shards={"units": sorted(units, key=lambda u: u["unit_id"])}, jsons={"registry.json": dict(head, version="v0.1")})  # fmt: skip
    cl, qa = {}, {}
    for src, (docs, recs) in ((S019, world019()), (CRIM, world_interp())):
        cl[src] = L.clean(out, src.replace("_", "-"), docs, reg)
        qa[src] = Q.qa_artifact(out, src, recs, cl[src])
    mk = Q.qa_marks(
        out, [c["content_id"] for c in cl.values()] + [q["content_id"] for q in qa.values()], []
    )
    bl = L.blocklist(out, "blocklist-v01", ids=[], derived=[])
    common = {
        "marks": mk,
        "registry": reg,
        "registry_final": regf,
        "blocklist": bl,
        "near_index": Q.near_index_qa(out),
    }
    p019 = L.build_params({**common, "verifiers": L.verifier_bundle(out), "clean": cl[S019], "qa": qa[S019]},
                          ["disposition_labels", "charge_names", "reference_articles"])  # fmt: skip
    pint = L.build_params(
        {**common, "verifiers": L.verifier_bundle(out), "clean": cl[CRIM], "qa": qa[CRIM]},
        ["interp_qa", "interp_polarity"],
    )
    sheet = {**common, "frame": "interp_polarity", "sheet_qa": [qa[CRIM]], "sheet_clean": [cl[CRIM]],
             "interp_polarity_gate": pint["interp_polarity_gate"], "near_dup": pint["near_dup"]}  # fmt: skip
    return {"019": p019, "interp": pint, "sheet": sheet}


@pytest.fixture(scope="module")
def w4(tmp_path_factory):
    out = tmp_path_factory.mktemp("r4") / "output"
    return out, make_world(out)


def by_task(out: Path, rel: str) -> dict[str, list[dict[str, Any]]]:
    got: dict[str, list[dict[str, Any]]] = {}
    for r in L.records(out, rel):
        got.setdefault(r["task_name"], []).append(r)
    return got


# ───────────────────────────── 단위 ─────────────────────────────


def test_disposal_table_reads_sentences_only():
    assert DP.labels_of(
        ["피고인을 징역 2년 및 벌금 100만원에 처한다.", "소송비용은 피고인이 부담한다."]
    ) == (["징역", "벌금"], [])
    labs, miss = DP.labels_of(["원고의 항소를 기각한다.", "따라서 원고의 주장은 이유 없다."])
    assert labs == ["항소기각"] and miss == ["따라서 원고의 주장은 이유 없다"]
    # 「공소외」 는 공소기각이 아님 · 무죄를 선고한 원심을 말하는 이유 문장은 무죄 라벨이 아님
    assert DP.labels_of(["피고인 2(대법원 판결의 공소외 1)의 항소를 기각한다."])[0] == ["항소기각"]
    assert DP.labels_of(["무죄를 선고한 원심 판단은 정당하다."])[0] == []
    assert (
        DP.locate("머리\n주 문\n가\n이 유\n나") == (1, 3) and DP.locate("주문 없음\n이유") is None
    )


def test_interp_rule_cases():
    yes = IP.judge("가상청장은 허가를 취소할 수 있는지?", "가상청장은 허가를 취소할 수 있습니다.")
    no = IP.judge(
        "가상 시설이 대상에 해당하는지?", "가상 시설은 대상에 해당하지 않는다고 할 것입니다."
    )
    assert yes[:2] == (IP.YES, "수 있다") and no[:2] == (IP.NO, "지 않다")
    assert (
        IP.judge("가상 신고는 언제까지 하여야 하는지?", "30일 이내에 하여야 합니다.")[0] is None
    )  # 의문사
    assert (
        IP.judge("적용이 배제되는지?", "그 원칙이 적용됩니다.")[0] is None
    )  # 물음과 답의 술어가 다름
    assert IP.judge("실시할 수 있는지?", "실시할 수 없는 것은 아닙니다.")[0] is None  # 이중 부정
    assert (
        IP.judge("가. 할 수 있는지? 나. 할 수 있는지?", "할 수 있습니다.")[0] is None
    )  # 하위 물음


# ───────────────────────────── 019 ─────────────────────────────


def test_019_tasks(w4):
    out, p = w4
    rc, st, log = L.run("build", p["019"], out, out.parent / "run-019")
    assert rc == 0, log
    got = by_task(out, st["sft"])
    t4 = {r["meta"]["qa_ref"]["qa_id"]: r for r in got["disposition_labels"]}
    assert t4[f"qa:{S019}:Q1"]["messages"][1]["content"] == "항소기각"
    assert t4[f"qa:{S019}:Q2"]["messages"][1]["content"] == "이행명령"
    user = t4[f"qa:{S019}:Q1"]["messages"][0]["content"]
    assert (
        "가상죄명 사건" not in user and "피고인의 항소를 기각한다" not in user and "이 유" in user
    )  # 문서 머리·주문 구간을 지움(TS-13)
    led = C.F.read_json(out / st["sft"] / "measures.json")["trainset.ledger"]["by_input"]
    d4 = led["disposition_labels.sft"]["dropped"]
    assert (
        d4["disposal_unmapped"] == 1
        and d4["disposal_unlocated"] == 1
        and d4["doc_ref_unresolved"] == 1
        and d4["held_out"] == 1
    )
    t5 = {r["meta"]["qa_ref"]["qa_id"]: r for r in got["charge_names"]}
    assert t5[f"qa:{S019}:Q1"]["messages"][1]["content"] == "가상절도, 가상사기"
    assert t5[f"qa:{S019}:Q1"]["messages"][0]["content"].endswith("피고인은 가상 물건을 가져갔다.")
    assert f"qa:{S019}:Q2" not in t5  # 형사만
    assert led["charge_names.sft"]["dropped"]["facts_unlocated"] == 1
    rl = {
        r["meta"]["qa_ref"]["qa_id"]: r
        for r in L.records(out, st["rl"])
        if r["task_name"] == "charge_names"
    }
    assert (
        f"qa:{S019}:Q4" not in rl and led["charge_names.rl"]["dropped"]["rl_answer_in_prompt"] == 1
    )  # 사실에 정답 죄명
    t8 = {r["meta"]["qa_ref"]["qa_id"]: r for r in got["reference_articles"]}
    assert t8[f"qa:{S019}:Q1"]["messages"][1]["content"] == "형법 제329조, 형법 제347조"
    rl8 = [r for r in L.records(out, st["rl"]) if r["task_name"] == "reference_articles"]
    assert rl8 and all(
        V.REGISTRY["set-f1-1"].gold(r["meta"]["reward"]["expected"], r["meta"]["reward"]["args"])
        for r in rl8
    )


def test_019_label_ignores_disposalform(w4):
    """TS-07 의 자기 확인 — disposalform 을 바꿔도 라벨이 같음(원천 코드를 읽지 않음)."""
    _out, _p = w4
    docs, recs = world019()
    a = DP.labels_of(recs[0]["metadata"]["src"]["disposalcontent"])
    recs[0]["metadata"]["src"]["disposalform"] = "1"
    assert DP.labels_of(recs[0]["metadata"]["src"]["disposalcontent"]) == a


# ───────────────────────────── 해석례 극성 · 관문 · 시트 ─────────────────────────────


def test_interp_pending_holds_all(w4):
    out, p = w4
    rc, st, log = L.run("build", p["interp"], out, out.parent / "run-int-pending")
    assert rc == 0, log
    assert "interp_polarity" not in by_task(out, st["sft"])  # TS-10 — 산출 0
    m = C.F.read_json(out / st["sft"] / "measures.json")
    d = m["trainset.ledger"]["by_input"]["interp_polarity.sft"]
    assert (
        d["out"] == 0 and d["dropped"]["review_pending"] == 3
    )  # 판정을 지난 셋(I1·I2·I4)이 관문에서
    assert (
        d["dropped"]["polarity_undetermined"] == 1 and d["dropped"]["doc_ref_repeat"] == 1
    )  # I3(의문사) · H5(I4 의 둘째 기록)
    assert m["trainset.review"]["interp_polarity"]["status"] == "pending"


def test_sheet_and_gate(w4, tmp_path):
    out, p = w4
    rc, st, log = L.run("sheet", p["sheet"], out, out.parent / "run-sheet")
    assert rc == 0, log
    d = out / st["sheet"]
    assert not RV.sheet_fields(d)
    head, rows, keys = RV.read_sheet(d)
    assert head["model"] is None and head["counts"]["accepted"] == len(rows) == 3
    assert {k["polarity"] for k in keys} == {IP.YES, IP.NO} and all(
        set(r) == set(RV.SHEET_ROW_KEYS) for r in rows
    )
    cid = C.F.read_json(d / "manifest.json")["content_id"]
    sheet_ref = {
        "ref": "art://trainset/sheet",
        "content_id": cid,
        "path": "<output>/" + st["sheet"],
    }

    def form(lines: list[tuple[str, str, str]]) -> Path:
        f = tmp_path / f"form-{len(list(tmp_path.iterdir()))}.tsv"
        f.write_text(
            "row_id\tverdict\terror_kind\treviewer\n"
            + "".join(f"{a}\t{b}\t\t{c}\n" for a, b, c in lines),
            encoding="utf-8",
        )
        return f

    good = [(k["row_id"], k["polarity"], who) for who in ("갑", "을") for k in keys]

    def params(f: Path, **kw: Any) -> dict[str, Any]:
        g = dict(
            p["interp"]["interp_polarity_gate"],
            filled_path=str(f),
            filled_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
            **kw,
        )
        return dict(p["interp"], interp_sheet=sheet_ref, interp_polarity_gate=g)

    ok = params(form(good))
    rc, st2, log = L.run("build", ok, out, out.parent / "run-int-ok")
    assert rc == 0, log
    t12 = by_task(out, st2["sft"])["interp_polarity"]
    assert sorted(r["messages"][1]["content"].split("\n")[0] for r in t12) == sorted(
        [IP.YES, IP.NO, IP.NO]
    )
    # 기준 미달 → 그 과제만 보류(실행은 계속)
    bad = [(a, IP.NO if b == IP.YES else IP.YES, c) if c == "을" else (a, b, c) for a, b, c in good]
    rc, st3, log = L.run("build", params(form(bad)), out, out.parent / "run-int-fail")
    assert rc == 0, log
    assert "interp_polarity" not in by_task(out, st3["sft"])
    assert (
        C.F.read_json(out / st3["sft"] / "measures.json")["trainset.review"]["interp_polarity"][
            "status"
        ]
        == "failed"
    )
    # sha·행 집합·검수자 수가 어긋나면 review_mismatch(TS-21)
    f = form(good)
    wrong_sha = dict(
        ok,
        interp_polarity_gate=dict(
            ok["interp_polarity_gate"], filled_path=str(f), filled_sha256="0" * 64
        ),
    )
    assert any(x.error == "review_mismatch" for x in C.precheck("build", wrong_sha, out))
    assert any(
        x.error == "review_mismatch" for x in C.precheck("build", params(form(good[:-1])), out)
    )
    assert any(
        x.error == "review_mismatch"
        for x in C.precheck("build", params(form(good), reviewers=3), out)
    )
