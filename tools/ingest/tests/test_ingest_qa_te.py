# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 늦은 import, 음성 대조 출력 증거, 한글 문장부호
"""QA 어댑터(p115·mrc016) 독립 골든·계약 시험(test-engineer, 계약 판 5).

- 합성 fixture `fixtures/make_synthetic_qa_te.py`(생성기 + 손으로 도출한 기대값 EXPECT)를 `register --params`(정식 진입)로 돌린다.
- 산출물을 독립 오라클(pmodel_testing.qa_oracle·artifacts·dialect)로 다시 재고, 어댑터 대응표(ingest.md §4.6)의 칸마다 기대값과 맞춘다.
- 교차 음성 대조: 제품 산출물을 일부러 깨뜨린 사본을 **제품 postcheck 와 오라클 양쪽**에 넣어 같은 검사 이름으로 잡히는지.
- 렌더 판 3 의 세 결함(표 뒤 빈 줄·`&D;`·표 칸 꺾쇠)을 제품 소스 사본을 옛 동작으로 되돌려 잡히는지(제품 음성 대조).

tool-builder 의 자기 시험(unit/test_r3_qa_adapters.py)과 겹치는 것은 다른 모양으로만 다시 본다(같은 단언을 되풀이하지 않음).
"""

from __future__ import annotations

import copy
import json
import shutil
import unicodedata

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import ingest_v3_lib as V
import pytest
from pmodel_testing import artifacts as A
from pmodel_testing import dialect
from pmodel_testing import origin_rules as R
from pmodel_testing import qa_oracle as O

MK = L.te_module()
TYPES = G.ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
ADAPTERS = ("p115", "mrc016")


@pytest.fixture(scope="module")
def te(tmp_path_factory):
    base = tmp_path_factory.mktemp("qa_te")
    corpus = MK.build(base / "corpus", "main")
    procs = {a: L.run_qa(a, corpus, base / "out") for a in ADAPTERS}
    return {"base": base, "corpus": corpus, "out": base / "out", "procs": procs}


def _ok(te, a):
    p = te["procs"][a]
    assert p.returncode == 0, f"{a} 종료코드 {p.returncode}\n{p.stdout[-2000:]}\n{p.stderr[-2000:]}"
    return L.arts(te["out"], a)


def _recs(te, a) -> dict[str, dict]:
    return {r["id"]: r for r in A.read_records(_ok(te, a)["qa"])}


def _docs(te, a) -> dict[str, dict]:
    return {d["id"]: d for d in A.read_documents(_ok(te, a)["text"])}


def _qm(te, a, kind="qa") -> dict:
    return G.measures(_ok(te, a)[kind])


# ═══════════════════════ 1. 독립 오라클이 제품 산출물을 다시 잰다 ═══════════════════════
@pytest.mark.parametrize("a", ADAPTERS)
def test_oracle_passes_product_artifacts(te, a):
    ar = _ok(te, a)
    params = MK.params(a)["params"]
    rep = O.check_qa_jsonl(
        ar["qa"],
        TYPES,
        text_art=ar["text"],
        qa_id_fields=params["qa_id_fields"],
        source=params["source"],
    )
    trep = A.check_text_jsonl(ar["text"], TYPES, with_extra=True, id_fields=params["id_fields"])
    rrep = A.check_raw_files(ar["raw"], TYPES, corpus_dir=te["corpus"], source_key=params["source"])
    probs = {
        **A.failures(rep),
        **{f"text:{k}": v for k, v in A.failures(trep).items()},
        **{f"raw:{k}": v for k, v in A.failures(rrep).items()},
    }
    assert not probs, json.dumps({k: v[:3] for k, v in probs.items()}, ensure_ascii=False, indent=1)


@pytest.mark.parametrize("a", ADAPTERS)
def test_qa_parents_and_manifest(te, a):
    """qa 의 parents = 같은 실행의 raw·text(둘 다 carries_rights), 권리는 raw 와 같음, provenance = 기록에서 유도, 계약 판 = tool.toml."""
    ar = _ok(te, a)
    mq, mr, mt = (G.manifest(ar[k]) for k in ("qa", "raw", "text"))
    roles = {p["role"]: p["content_id"] for p in mq["parents"]}
    assert roles == {"raw": mr["content_id"], "text": mt["content_id"]}, mq["parents"]
    assert mq["rights"] == mr["rights"] == mt["rights"]
    # 판 7(§12.2): qa·text 는 provenance_rule = record_origin — 제외 안 된 기록·문서의 origin_method 가 모두 같으면 그 값
    # (판 6 의 「human 고정」을 바꿈. 이 fixture 의 원천 origin_method = unknown 이라 unknown), raw 는 언제나 human.
    om = MK.params(a)["params"].get("origin_method")
    assert mq["provenance_class"] == R.derive_provenance(
        A.read_records(ar["qa"]), default=om, qa=True
    )
    assert mt["provenance_class"] == R.derive_provenance(
        A.read_documents(ar["text"]), default=om, qa=False
    )
    assert mr["provenance_class"] == "human"
    assert {m["contract_version"] for m in (mq, mr, mt)} == {
        V.tool_doc()["tool"]["contract_version"]
    }


@pytest.mark.parametrize("a", ADAPTERS)
def test_measure_sides_qa(te, a):
    """세 산출물 measures.json 키 = names, 쪽(raw_side·qa_side·both·나머지 text)이 아닌 값은 null, 자기 쪽은 값
    (자기 쪽 안 null 은 닫힌 목록 ②~⑥ — QA 어댑터는 attach·join·amend_tags·history_versions·out_of_scope 가 모두 없음)."""
    m = V.tool_doc()["measures"]
    names, raw_side, both, qa_side = (
        set(m["names"]),
        set(m["raw_side"]),
        set(m["both"]),
        set(m["qa_side"]),
    )
    text_side = names - raw_side - both - qa_side
    cond_null = {n for n in names if n.startswith(("ingest.attach_", "ingest.join_"))} | {
        "ingest.render_amend_tags_moved",
        "ingest.records_history_excluded",
        "ingest.records_out_of_scope_excluded",
    }
    # 판 7: ⑦ sample·extrapolated_full 은 sample = null 이면 null(§12.4 「null ⇔ sample = null」), ⑧ records_register_only_excluded
    # 는 register_only 를 쓰지 않으면 null(tool.toml measure null 규칙 ⑧ — 「해당 없음」은 0 이 아니라 null). 이 fixture 는 둘 다 안 씀.
    cond_null |= {
        "ingest.sample",
        "ingest.extrapolated_full",
        "ingest.records_register_only_excluded",
        "ingest.records_language_register_only",  # 판 10 ⑨: languages_allowed = null 이면 null
        "ingest.records_declared_excluded",  # 판 15(§21.2): record_exclusions 가 빔이면 null
        "ingest.qa_language_index",  # 판 11 ⑩: language_index = null 이면 null(qa 쪽인데 null 이 되는 유일한 예외)
        "ingest.qa_language_script",  # 판 12 ⑪: language_script_subsets = [] 이면 null
        "ingest.json_repairs",  # 판 13 ⑫: 어댑터가 bench_items 가 아니면 null(both)
        "ingest.qa_file_shapes",  # 판 13 ⑫: 어댑터가 bench_items 가 아니면 null(qa 쪽)
    }
    # 판 8 §13.6: QA 어댑터는 route_assignment = none·relevance_meta = none·meta_index 없음 → 새 measure 넷은 null.
    cond_null |= {
        "ingest.route_counts",
        "ingest.convert_counts",
        "ingest.relevance_tier_meta_counts",
        "ingest.meta_join",
    }
    probs = []
    for kind, mine in (("raw", raw_side), ("text", text_side), ("qa", qa_side)):
        ms = _qm(te, a, kind)
        if set(ms) != names:
            probs.append(
                f"{kind}: 키 집합 ≠ names (빠짐 {sorted(names - set(ms))[:5]}, 남음 {sorted(set(ms) - names)[:5]})"
            )
        for n in names:
            own = n in mine or n in both
            v = ms.get(n)
            if not own and v is not None:
                probs.append(f"{kind}: 자기 쪽 아닌 {n} = {v!r}")
            elif own and n in cond_null and v is not None:
                probs.append(f"{kind}: 해당 없음(②~⑥) {n} = {v!r} — null 이어야(0 아님)")
            elif own and n not in cond_null and v is None:
                probs.append(f"{kind}: 자기 쪽 {n} 가 null — 재야 함")
    assert not probs, "\n".join(probs)


# ═══════════════════════ 2. p115 골든(§4.6 표의 칸마다) ═══════════════════════
def test_p115_counts(te):
    e, mq, mt = MK.EXPECT["p115"], _qm(te, "p115"), _qm(te, "p115", "text")
    got = {
        "records_read": mq["ingest.records_read"],
        "records_parse_error": mq["ingest.records_parse_error"],
        "qa_records": mq["ingest.qa_records"],
        "documents": mt["ingest.documents"],
        "qa_by_kind": mq["ingest.qa_by_kind"],
        "qa_by_subset": mq["ingest.qa_by_subset"],
        "qa_by_context_mode": mq["ingest.qa_by_context_mode"],
        "qa_by_src_split": mq["ingest.qa_by_src_split"],
        "doc_ref_resolved": mq["ingest.qa_doc_ref_resolved"],
        "doc_ref_unresolved": mq["ingest.qa_doc_ref_unresolved"],
        "evidence_located": mq["ingest.qa_evidence_located"],
        "evidence_unlocated": mq["ingest.qa_evidence_unlocated"],
        "flag_counts": mq["ingest.qa_flag_counts"],
        "exclude_counts": mq["ingest.qa_exclude_reason_counts"],
        "label_cardinality_answer": mq["ingest.qa_label_cardinality"]["answer.label"],
        "without_output": mq["ingest.qa_records_without_output"],
    }
    want = {k: e[k] for k in got}
    assert got == want, {k: (got[k], want[k]) for k in got if got[k] != want[k]}
    assert mq["ingest.qa_items_read"] == mq["ingest.qa_records"]
    assert mt["ingest.documents_by_role"] == {"corpus": 3, "qa_context": 0}


def test_p115_documents(te):
    """SbL 원문 = corpus 문서(판례·재결례 둘 다), id 규칙 §3, metadata.src 에 본문 필드 없음, QA 파일 없는 SbL 도 문서."""
    docs = _docs(te, "p115")
    assert set(docs) == MK.EXPECT["p115"]["doc_ids"]
    for d in docs.values():
        assert d["metadata"]["doc_role"] == "corpus", d["id"]
    prec = docs["aihub_115:prec:800011"]
    assert prec["metadata"]["doc_kind"] == "p115_precedent" and prec["text"].startswith(
        "# 가상 운전 사건 [2098가11]\n"
    )
    assert not {"판시사항", "판결요지", "판례내용"} & set(prec["metadata"]["src"]), (
        "본문 필드가 metadata.src 에"
    )
    assert (
        prec["metadata"]["src"]["참조조문"] == "가상법 제3조"
        and prec["metadata"]["src"]["판례일련번호"] == 800011
    )
    adj = docs["aihub_115:adjud:800022"]
    assert adj["metadata"]["doc_kind"] == "p115_adjudication"
    assert [h for h in dialect.headings(adj["text"])] == [
        "# 가상 처분 취소청구 [2098누22]",
        "## 재결요지",
        "## 주문",
        "## 이유",
    ], "빈 필드(청구취지)는 절을 내지 않음"
    assert not {"재결요지", "주문", "청구취지", "이유"} & set(adj["metadata"]["src"])


def test_p115_boolean_mapping_and_src(te):
    recs = _recs(te, "p115")
    for sid, (label, pol) in MK.EXPECT["p115"]["polarity"].items():
        r = recs[f"qa:aihub_115:{sid}"]
        assert (r["kind"], r["answer"]["label"], r["answer"]["polarity"]) == (
            "boolean",
            label,
            pol,
        ), sid
        assert (
            r["prompt"]["context_mode"] == "ref"
            and r["prompt"]["options"] == []
            and r["prompt"]["instruction"] is None
        )
        assert r["metadata"]["src_split"] == "unknown" and r["group_id"] == "aihub_115:2098가11"
        assert r["metadata"]["src_item_id"] == sid and r["metadata"]["subset"] == "issue_qa"
    src = recs["qa:aihub_115:2098가11:1"]["metadata"]["src"]
    assert src["reference_rules"] == "가상법 제3조" and src["reference_court_case"] == "가상 99도1"
    assert (
        src["class_name"] == "형사"
        and src["instance_name"] == "가상하위"
        and src["keyword_tagg"] == ["가상어", "시험어"]
    )
    assert src["caseNo"] == "2098가11" and src["jdgmn"] == "가상 판시 요약"
    assert not {"jdgmnInfo", "Summary", "question", "answer", "summ_contxt", "summ_pass"} & set(
        src
    ), "prompt·answer·evidence 로 옮긴 필드는 src 에 다시 넣지 않음(§4.6)"
    # reference_rules 가 null 인 원천(누22) — 키는 있고 값 null(qa_id_fields nullable)
    assert "reference_rules" in recs["qa:aihub_115:2098누22:1"]["metadata"]["src"]
    assert recs["qa:aihub_115:2098누22:1"]["metadata"]["src"]["reference_rules"] is None


def test_p115_evidence(te):
    """근거 = Summary 의 summ_contxt·summ_pass(원천 순서, 빈 문자열 제외, src_field = 이름), 짝 문서 text 에서 **첫 출현**,
    못 찾으면 오프셋 null + evidence_unlocated, offset_method = searched(원천 오프셋 없음)."""
    recs, docs = _recs(te, "p115"), _docs(te, "p115")
    r = recs["qa:aihub_115:2098가11:1"]
    text = docs["aihub_115:prec:800011"]["text"]
    ev = r["evidence"]
    assert [(e["src_field"], e["text"]) for e in ev] == [
        ("summ_contxt", MK.EV1),
        ("summ_pass", MK.EV2),
        ("summ_pass", MK.EV3),
    ]
    assert text.count(MK.EV1) == 2 and ev[0]["start"] == text.index(MK.EV1), "첫 출현이 아님"
    assert text[ev[1]["start"] : ev[1]["end"]] == MK.EV2
    assert (
        ev[2]["start"] is None
        and ev[2]["end"] is None
        and "evidence_unlocated" in r["triage"]["flags"]
    )
    assert r["metadata"]["offset_method"] == "searched" and r["triage"]["exclude_reason"] is None
    # 짝 없는 기록의 근거는 오프셋이 없고 offset_method null
    r44 = recs["qa:aihub_115:2098도44:1"]
    assert (
        all(e["start"] is None for e in r44["evidence"])
        and r44["metadata"]["offset_method"] is None
    )


def test_p115_doc_ref_pairing(te):
    """짝 = 같은 디렉터리 SbL_<QA 파일 이름>(판례·재결례 모두). 짝 파일이 파싱 실패이거나 없으면 resolved=false·doc_id=null + flag."""
    recs = _recs(te, "p115")
    for sid, doc in MK.EXPECT["p115"]["pair"].items():
        r = recs[f"qa:aihub_115:{sid}"]
        dr = r["doc_ref"]
        assert dr["src_key"] == "caseNo" and dr["src_value"] == sid.split(":")[0], dr
        assert dr["doc_id"] == doc and dr["resolved"] is (doc is not None), (sid, dr)
        assert ("doc_ref_unresolved" in r["triage"]["flags"]) is (doc is None), (sid, r["triage"])
        assert "doc_ref_key_mismatch" not in r["triage"]["flags"], "사건번호가 같으면 mismatch 아님"


def test_p115_other_qa(te):
    recs = _recs(te, "p115")
    r = recs["qa:aihub_115:QA_88001"]
    assert (r["kind"], r["prompt"]["context_mode"], r["doc_ref"], r["evidence"]) == (
        "free",
        "none",
        None,
        [],
    )
    assert r["answer"]["text"] == "가상 회신 답입니다." and r["metadata"]["src_split"] == "none"
    assert r["group_id"] == "aihub_115:QA_88001" and r["metadata"]["subset"] == "other_qa"
    assert set(r["metadata"]["src"]) == {
        "id",
        "title",
        "commentary",
        "keyword",
        "reference_rules",
        "reference_court_case",
        "reference_general",
    }, "§4.6 other_qa metadata.src 목록"
    r2 = recs["qa:aihub_115:QA_88002"]
    assert r2["triage"]["exclude_reason"] == "answer_missing" and r2["answer"]["text"] is None


@pytest.mark.parametrize("a", ADAPTERS)
def test_embedded_contexts_without_items(te, a):
    """계약 판 6(text 쪽 measure): 문항이 없어 지문 문서를 내지 않은 QA 레코드 안 지문 단위 수 — 버린 원천 텍스트가 census 에 보이게."""
    name = "ingest.embedded_contexts_without_items"
    assert name in V.tool_doc()["measures"]["names"], (
        "계약 판 6 measure 가 tool.toml [measures] 에서 빠짐"
    )
    got = _qm(te, a, "text").get(name, "∅")
    assert got == MK.EXPECT[a]["embedded_without_items"], (
        f"{name} = {got!r}, 기대 {MK.EXPECT[a]['embedded_without_items']}"
    )


# ═══════════════════════ 3. mrc016 골든 ═══════════════════════
Q = MK.Q


def test_mrc016_counts(te):
    e, mq, mt = MK.EXPECT["mrc016"], _qm(te, "mrc016"), _qm(te, "mrc016", "text")
    got = {
        "records_read": mq["ingest.records_read"],
        "records_parse_error": mq["ingest.records_parse_error"],
        "qa_records": mq["ingest.qa_records"],
        "documents": mt["ingest.documents"],
        "embedded": mt["ingest.embedded_context_occurrences"],
        "doc_id_collisions": mt["ingest.doc_id_collisions_resolved"],
        "without_output": mq["ingest.qa_records_without_output"],
        "qa_by_kind": mq["ingest.qa_by_kind"],
        "qa_by_src_split": mq["ingest.qa_by_src_split"],
        "split_conflict_docs": mq["ingest.qa_split_conflict_docs"],
        "verifiable": mq["ingest.qa_verifiable_by_kind"],
        "qa_per_doc": mq["ingest.qa_per_doc"],
        "position_hist": mq["ingest.qa_answer_position_hist"],
        "label_cardinality_answer": mq["ingest.qa_label_cardinality"]["answer.label"],
        "source_offset_invalid": mq["ingest.qa_source_offset_invalid"],
        "span_verified": mq["ingest.qa_span_verified"],
        "evidence": {
            "located": mq["ingest.qa_evidence_located"],
            "unlocated": mq["ingest.qa_evidence_unlocated"],
        },
    }
    want = {k: e[k] for k in got}
    assert got == want, {k: (got[k], want[k]) for k in got if got[k] != want[k]}
    assert mt["ingest.documents_by_role"] == {"corpus": 0, "qa_context": e["documents"]}
    assert mq["ingest.qa_dup_groups"] == 1 and mq["ingest.qa_doc_ref_resolved"] == e["qa_records"]
    # 정의상 같은 수: 방법별 수(스팬·근거) = 확인한 스팬 + 찾은 근거
    assert (
        sum(mq["ingest.qa_offsets_by_method"].values())
        == mq["ingest.qa_span_verified"] + mq["ingest.qa_evidence_located"]
    )
    excluded = sum(
        1
        for r in _recs(te, "mrc016").values()
        if r["triage"]["exclude_reason"] == "span_relocate_failed"
    )
    assert mq["ingest.qa_span_relocate_failed"] >= excluded


def test_mrc016_documents(te):
    """지문 문서 = 문항이 있는 문단만(§11.7 ④), 한 벌로 접음(TL·VL 같은 문단 = 한 문서), 같은 키 다른 문자열 = :2, 제목 없음 = `# [doc_id]`."""
    docs = _docs(te, "mrc016")
    assert set(docs) == MK.EXPECT["mrc016"]["doc_ids"]
    assert not any(d.endswith((":P2", ":P101")) for d in docs), "문항 없는 문단이 문서가 됨"
    assert all(
        d["metadata"]["doc_role"] == "qa_context" and d["metadata"]["doc_kind"] == "mrc016_context"
        for d in docs.values()
    )
    assert docs["aihub_mrc016:E3:P31"]["text"].startswith("# [E3]\n\n")
    assert docs["aihub_mrc016:E6:P61"]["text"].endswith(MK.C_E6) and docs["aihub_mrc016:E6:P61:2"][
        "text"
    ].endswith(MK.C_E6_VL)
    src = docs["aihub_mrc016:E1:P1"]["metadata"]["src"]
    assert src == {
        "doc_id": "E1",
        "doc_title": "공고 문서",
        "doc_source": "가상시청",
        "doc_published": 20980101,
        "class": "가상 분류체계",
        "code": "가상행정",
        "created": "20980101000000",
        "context_id": "P1",
    }


def test_mrc016_kind_mapping(te):
    """is_impossible = true 가 하위보다 먼저(span 파일의 Q103 → unanswerable), span_extraction_how·tableqa → span."""
    recs = _recs(te, "mrc016")
    for rid, k in MK.EXPECT["mrc016"]["kinds"].items():
        assert recs[rid]["kind"] == k, (rid, recs[rid]["kind"])
    assert (
        recs[Q + "Q103"]["metadata"]["subset"] == "span_extraction"
        and recs[Q + "Q103"]["metadata"]["src"]["qa_type"] == 1
    )
    assert all(
        r["prompt"]["context_mode"] == "embedded" and r["group_id"] == r["doc_ref"]["doc_id"]
        for r in recs.values()
    )
    assert all(
        r["doc_ref"]["src_key"] == "doc_id"
        and r["doc_ref"]["src_value"] == r["metadata"]["src"]["doc_id"]
        for r in recs.values()
    )


def test_mrc016_choice_options_kept_in_source_order(te):
    """보기 = 원천 순서·src_pos 0..n-1(섞지 않음), choice_index = NFC 로 같은 첫 보기, 정답이 첫 보기여도 그대로 0."""
    recs = _recs(te, "mrc016")
    for rid, ci in MK.EXPECT["mrc016"]["choice_index"].items():
        assert recs[rid]["answer"]["choice_index"] == ci, (rid, recs[rid]["answer"])
    assert [(o["src_pos"], o["text"]) for o in recs[Q + "Q701"]["prompt"]["options"]] == list(
        enumerate(["사과", "배", "감", "귤"])
    )
    assert [o["text"] for o in recs[Q + "Q702"]["prompt"]["options"]] == ["감", "배"], (
        "첫 보기 정답을 섞음"
    )
    assert recs[Q + "Q704"]["prompt"]["options"][0]["text"] == "한글" and unicodedata.is_normalized(
        "NFC", recs[Q + "Q704"]["prompt"]["options"][0]["text"]
    )
    assert recs[Q + "Q703"]["triage"]["exclude_reason"] == "answer_not_in_options"


def test_mrc016_boolean(te):
    recs = _recs(te, "mrc016")
    for rid, (label, pol) in MK.EXPECT["mrc016"]["polarity"].items():
        assert (recs[rid]["answer"]["label"], recs[rid]["answer"]["polarity"]) == (label, pol), rid
    assert (
        recs[Q + "Q604"]["triage"]["exclude_reason"] == "answer_missing"
        and recs[Q + "Q604"]["answer"]["label"] is None
    )


def test_mrc016_span_offsets(te):
    """§4.5: 렌더 text 기준 코드포인트. 같은 답이 두 번 → 원천 오프셋이 가리킨 출현(mapped), 원천 오프셋이 어긋나면 원천 위치가
    가까운 출현(searched), NFD 원천의 답 → NFC 스팬(mapped), NFC 답 ≠ NFD 원천 → searched, 출현 없음 → 제외."""
    recs, docs = _recs(te, "mrc016"), _docs(te, "mrc016")
    t1 = docs["aihub_mrc016:E1:P1"]["text"]
    o1 = t1.index("가상 축제")
    o2 = t1.index("가상 축제", o1 + 1)

    def sp(rid):
        r = recs[Q + rid]
        return [(s["start"], s["end"], s["text"]) for s in r["answer"]["spans"]], r["metadata"][
            "offset_method"
        ]

    assert sp("Q101") == ([(o1, o1 + 5, "가상 축제")], "mapped")
    assert sp("Q102") == ([(o2, o2 + 5, "가상 축제")], "mapped"), (
        "둘째 출현을 가리킨 원천 오프셋을 첫 출현으로 옮김"
    )
    assert sp("Q104") == ([(o2, o2 + 5, "가상 축제")], "searched"), (
        "어긋난 오프셋 → 원천 위치가 가까운 출현이어야 함"
    )
    assert recs[Q + "Q104"]["metadata"]["src"]["answer_start"] == MK.I2 + 2, (
        "원천 오프셋은 metadata.src 에 원래 값"
    )
    t2 = docs["aihub_mrc016:E2:P21"]["text"]
    k = t2.index("한마당")
    assert sp("Q201") == ([(k, k + 3, "한마당")], "mapped")
    assert sp("Q203") == ([(k, k + 3, "한마당")], "searched")
    assert (
        sp("Q202") == ([], None)
        and recs[Q + "Q202"]["triage"]["exclude_reason"] == "span_relocate_failed"
    )
    assert recs[Q + "Q202"]["answer"]["text"] == "없는 말", "답 문자열은 남김(제외는 삭제가 아님)"


def test_mrc016_unanswerable(te):
    """답 없음: spans = [], 그럴듯한 오답은 plausible_spans. 못 찾으면 flag 만(제외 아님, §4.5 ④). 원천 오프셋 없으면 시도하지 않음."""
    recs, docs = _recs(te, "mrc016"), _docs(te, "mrc016")
    r = recs[Q + "Q801"]
    t = docs["aihub_mrc016:E8:P81"]["text"]
    k = t.index("가상 이사")
    assert r["answer"]["unanswerable"] is True and r["answer"]["spans"] == []
    assert (
        r["answer"]["plausible_spans"] == [{"start": k, "end": k + 5, "text": "가상 이사"}]
        and r["triage"]["flags"] == []
    )
    r2 = recs[Q + "Q802"]
    assert r2["answer"]["plausible_spans"] == [] and r2["triage"]["flags"] == [
        "span_relocate_failed"
    ]
    assert r2["triage"]["exclude_reason"] is None and r2["metadata"]["offset_method"] is None
    r3 = recs[Q + "Q803"]
    assert r3["triage"]["exclude_reason"] is None and r3["answer"]["unanswerable"] is True
    r103 = recs[Q + "Q103"]
    t1 = docs["aihub_mrc016:E1:P1"]["text"]
    assert r103["answer"]["plausible_spans"] == [
        {"start": t1.index("봄"), "end": t1.index("봄") + 1, "text": "봄"}
    ]


def test_mrc016_table_paragraph(te):
    """표 HTML 이 든 문단 → GFM 표(블록 앞뒤 빈 줄), 칸 안 답은 그 칸 위치로, 칸을 넘는 답은 못 찾아 제외."""
    recs, docs = _recs(te, "mrc016"), _docs(te, "mrc016")
    t = docs["aihub_mrc016:E5:P51"]["text"]
    assert _table_problems(t) == [], _table_problems(t)
    r = recs[Q + "Q501"]
    s = r["answer"]["spans"][0]
    assert (
        t[s["start"] : s["end"]] == "3억 원"
        and "| 가상 사업 | 3억 원 |" in t.split("\n")[t[: s["start"]].count("\n")]
    )
    assert recs[Q + "Q503"]["triage"]["exclude_reason"] == "span_relocate_failed"


def _table_problems(t: str) -> list[str]:
    """렌더 판 3 의 세 결함을 한 문단에서: 표 행이 그대로(`&D` 에 `;` 없음, 꺾쇠 칸 글자 보존), 표 앞뒤 빈 줄, 방언 위반 없음."""
    p = []
    lines = t.split("\n")
    for row in MK.TABLE_ROWS:
        if row not in lines:
            p.append(f"표 행 없음 {row!r}")
    if "R&D;" in t:
        p.append("`&D` 뒤에 원천에 없던 `;`")
    if "<ABC 가상 꺾쇠>" not in t:
        p.append("칸 안 꺾쇠 글자가 사라짐")
    rows = [i for i, ln in enumerate(lines) if ln.startswith("|")]
    if rows and (lines[rows[0] - 1] != "" or lines[rows[-1] + 1] != ""):
        p.append("표 앞뒤에 빈 줄이 없음")
    vs = dialect.check_md_v1(t)
    p += [
        f"{v.kind}: {v}"
        for v in dialect.strict(vs)
        + [v for v in dialect.extra(vs) if v.kind == "table_unseparated"]
    ]
    return p


def test_mrc016_split_conflict_and_dup(te):
    """같은 원천 doc_id 를 가리키는 기록이 train·val 양쪽 → 그 기록 모두 split_conflict(문맥이 달라도 doc_id 로).
    정확 중복(같은 kind·질문·답·지문 문서) → 같은 dup_group, 대표를 고르지 않음(둘 다 남음)."""
    recs = _recs(te, "mrc016")
    e = MK.EXPECT["mrc016"]
    assert (
        sorted(k for k, r in recs.items() if "split_conflict" in r["triage"]["flags"])
        == e["split_conflict_ids"]
    )
    a, b = e["dup_pair"]
    assert (
        recs[a]["triage"]["dup_group"]
        and recs[a]["triage"]["dup_group"] == recs[b]["triage"]["dup_group"]
    )
    assert sum(1 for r in recs.values() if r["triage"]["dup_group"]) == 2
    for rid, doc in e["doc_of"].items():
        assert recs[rid]["doc_ref"]["doc_id"] == doc, rid
    for rid, reason in e["exclude"].items():
        assert recs[rid]["triage"]["exclude_reason"] == reason, rid
    assert sum(1 for r in recs.values() if r["triage"]["exclude_reason"]) == len(e["exclude"])


def test_mrc016_qa_src_keeps_source_offsets(te):
    recs = _recs(te, "mrc016")
    src = recs[Q + "Q701"]["metadata"]["src"]
    assert {
        "qa_type",
        "question_id",
        "is_impossible",
        "answer_start",
        "clue_start",
        "doc_id",
        "context_id",
    } <= set(src)
    assert src["answer_start"] is None and src["clue_start"] == MK.C_E7.index("정답은")
    ev = recs[Q + "Q701"]["evidence"]
    assert ev[0]["src_field"] == "clue_text" and ev[0]["text"] == "정답은 감이다."
    assert (
        recs[Q + "Q702"]["evidence"][0]["start"] is None
        and "evidence_unlocated" in recs[Q + "Q702"]["triage"]["flags"]
    )


# ═══════════════════════ 4. 교차 음성 대조: 제품 postcheck 와 오라클이 같은 이름으로 ═══════════════════════
def _mut(rid, fn):
    def f(recs):
        fn(next(r for r in recs if r["id"] == rid))

    return f


CROSS = [
    (
        "kind_shape: span 의 spans 비움",
        "mrc016",
        _mut(
            Q + "Q501",
            lambda r: (r["answer"].update(spans=[]), r["metadata"].update(offset_method=None)),
        ),
        "qa.kind_shape",
    ),
    (
        "positions: 보기 src_pos 뒤바꿈",
        "mrc016",
        _mut(
            Q + "Q701",
            lambda r: (
                r["prompt"]["options"][0].update(src_pos=1),
                r["prompt"]["options"][1].update(src_pos=0),
            ),
        ),
        "qa.positions_complete",
    ),
    (
        "spans: 한 글자 밀림",
        "mrc016",
        _mut(
            Q + "Q101",
            lambda r: r["answer"]["spans"][0].update(
                start=r["answer"]["spans"][0]["start"] + 1, end=r["answer"]["spans"][0]["end"] + 1
            ),
        ),
        "qa.spans_match_doc",
    ),
    (
        "doc_ref: embedded 미해결",
        "mrc016",
        _mut(Q + "Q601", lambda r: r["doc_ref"].update(resolved=False, doc_id=None)),
        "qa.doc_ref_shape",
    ),
    (
        "doc_ref: 없는 문서",
        "mrc016",
        _mut(Q + "Q601", lambda r: r["doc_ref"].update(doc_id="aihub_mrc016:NO:NO")),
        "qa.doc_ref_resolves",
    ),
    (
        "enums: 모르는 kind",
        "mrc016",
        _mut(Q + "Q601", lambda r: r.update(kind="essay")),
        "qa.enums",
    ),
    (
        "enums: 모르는 flag",
        "mrc016",
        _mut(Q + "Q601", lambda r: r["triage"]["flags"].append("weird")),
        "qa.enums",
    ),
    (
        "NFC: 질문 NFD",
        "mrc016",
        _mut(
            Q + "Q601",
            lambda r: r["prompt"].update(question=unicodedata.normalize("NFD", "가상 질문")),
        ),
        "text.nfc",
    ),
    (
        "식별 필드 없음",
        "mrc016",
        _mut(Q + "Q601", lambda r: r["metadata"]["src"].pop("question_id")),
        "qa.source_identity",
    ),
    (
        "모양: answer.grades 키 없음",
        "mrc016",
        _mut(Q + "Q601", lambda r: r["answer"].pop("grades")),
        "qa_record.required_fields",
    ),
    ("순서 뒤집기", "mrc016", lambda recs: recs.reverse(), "qa_record.order_by_id"),
    (
        "id 중복",
        "mrc016",
        lambda recs: recs.insert(1, copy.deepcopy(recs[0])),
        "qa_record.id_unique",
    ),
    (
        "ref 짝: resolved 인데 doc_id null",
        "p115",
        _mut("qa:aihub_115:2098누22:1", lambda r: r["doc_ref"].update(doc_id=None)),
        "qa.doc_ref_shape",
    ),
    (
        "근거 오프셋 틀림",
        "p115",
        _mut("qa:aihub_115:2098누22:1", lambda r: r["evidence"][0].update(start=0)),
        "qa.spans_match_doc",
    ),
]
PRODUCT_NAME = {"qa_record.id_rule": "ingest.qa_id_rule"}


@pytest.mark.parametrize(("name", "a", "mutate", "want"), CROSS, ids=[c[0] for c in CROSS])
def test_cross_negative_product_and_oracle(te, tmp_path, name, a, mutate, want):
    ar = _ok(te, a)
    qa = tmp_path / "qa"
    shutil.copytree(ar["qa"], qa)
    recs = A.read_records(ar["qa"])
    mutate(recs)
    for f in (qa / "records").iterdir():
        f.unlink()
    G.write_zst_lines(qa / "records" / "shard_000000.jsonl.zst", recs)
    params = MK.params(a)["params"]
    orc = A.failures(
        O.check_qa_jsonl(
            qa,
            TYPES,
            text_art=ar["text"],
            qa_id_fields=params["qa_id_fields"],
            source=params["source"],
        )
    )
    prod = L.product_postcheck_qa(
        qa, adapter=a, corpus=te["corpus"], raw_dir=ar["raw"], text_dir=ar["text"]
    )
    pname = PRODUCT_NAME.get(want, want)
    print(
        f"교차 음성 대조[{name}] 오라클 → {sorted(orc)} / 제품 → {[p.split(':')[0] for p in prod]}"
    )
    assert want in orc, f"오라클이 못 잡음: {sorted(orc)}"
    assert any(p.startswith(pname + ":") for p in prod), (
        f"제품 postcheck 가 {pname} 로 못 잡음:\n" + "\n".join(prod[:8])
    )


def test_cross_negative_embedded_role(te, tmp_path):
    """지문 문서의 doc_role 을 corpus 로 바꾼 text 사본 → 제품·오라클 모두 qa.embedded_context_role."""
    ar = _ok(te, "mrc016")
    text = tmp_path / "text"
    shutil.copytree(ar["text"], text)
    docs = A.read_documents(ar["text"])
    for d in docs:
        if d["id"] == "aihub_mrc016:E1:P1":
            d["metadata"]["doc_role"] = "corpus"
    for f in (text / "documents").iterdir():
        f.unlink()
    G.write_zst_lines(text / "documents" / "shard_000000.jsonl.zst", docs)
    params = MK.params("mrc016")["params"]
    orc = A.failures(
        O.check_qa_jsonl(ar["qa"], TYPES, text_art=text, qa_id_fields=params["qa_id_fields"])
    )
    prod = L.product_postcheck_qa(
        ar["qa"], adapter="mrc016", corpus=te["corpus"], raw_dir=ar["raw"], text_dir=text
    )
    print(
        "교차 음성 대조[지문 문서 corpus] 오라클 →",
        sorted(orc),
        "/ 제품 →",
        [p.split(":")[0] for p in prod],
    )
    assert "qa.embedded_context_role" in orc and len(orc["qa.embedded_context_role"]) == 5, (
        orc
    )  # E1:P1 의 기록 다섯
    assert any(p.startswith("qa.embedded_context_role:") for p in prod), prod


def test_product_postcheck_passes_unmodified(te):
    """대조군: 고치지 않은 사본은 제품 postcheck 를 통과(위 음성 대조가 사본 만들기 때문에 실패한 것이 아님을 보임)."""
    for a in ADAPTERS:
        ar = _ok(te, a)
        prod = L.product_postcheck_qa(
            ar["qa"], adapter=a, corpus=te["corpus"], raw_dir=ar["raw"], text_dir=ar["text"]
        )
        assert prod == [], prod


# ═══════════════════════ 5. 원천 문항 id 겹침(§3) ═══════════════════════
@pytest.fixture(scope="module")
def te_collide(tmp_path_factory):
    base = tmp_path_factory.mktemp("qa_te_collide")
    corpus = MK.build(base / "corpus", "collide")
    return {
        "corpus": corpus,
        "out": base / "out",
        "procs": {a: L.run_qa(a, corpus, base / "out") for a in ADAPTERS},
    }


@pytest.mark.parametrize(
    ("a", "base_id", "n"), [("p115", "qa:aihub_115:QA_88001", 2), ("mrc016", Q + "Q901", 3)]
)
def test_source_item_id_collision(te_collide, a, base_id, n):
    """같은 원천 문항 id → 원천 순서로 둘째부터 `:2`·`:3`, qa_id_collisions_resolved = 겹친 수. postcheck 를 통과해야 함."""
    p = te_collide["procs"][a]
    assert p.returncode == 0, f"{a} 종료코드 {p.returncode}\n{p.stdout[-1500:]}"
    ar = L.arts(te_collide["out"], a)
    ids = sorted(r["id"] for r in A.read_records(ar["qa"]))
    want = [base_id] + [f"{base_id}:{k}" for k in range(2, n + 1)]
    assert [i for i in ids if i.startswith(base_id)] == want
    assert G.measures(ar["qa"])["ingest.qa_id_collisions_resolved"] == n - 1


# ═══════════════════════ 6. 렌더 판 3 세 결함의 제품 음성 대조 ═══════════════════════
RENDER_MUTATIONS = [
    (
        "표 칸 참조에 ; 를 더함(옛 동작)",
        "pmodel_ingest/adapters/common.py",
        "return self._frag[a:a + k] if self._frag[a:a + k] == text[:k] else text",
        "return text",
        None,
    ),
    (
        "표 칸 꺾쇠를 태그로 지움(옛 동작)",
        "pmodel_ingest/adapters/common.py",
        None,
        None,
        "_te_s, _te_e = _TableParser.handle_starttag, _TableParser.handle_endtag\n"
        "def _te_drop_s(self, tag, attrs):\n    return None if tag not in TABLE_MARKUP_TAGS else _te_s(self, tag, attrs)\n"
        "def _te_drop_e(self, tag):\n    return None if tag not in TABLE_MARKUP_TAGS else _te_e(self, tag)\n"
        "_TableParser.handle_starttag, _TableParser.handle_endtag = _te_drop_s, _te_drop_e\n",
    ),
    (
        "블록 사이 빈 줄 없음",
        "pmodel_ingest/adapters/common.py",
        '    return "\\n\\n".join(out)\n\n\ndef trim_blank',
        '    return "\\n".join(out)\n\n\ndef trim_blank',
        None,
    ),
]


@pytest.mark.parametrize(
    ("name", "rel", "old", "new", "append"), RENDER_MUTATIONS, ids=[m[0] for m in RENDER_MUTATIONS]
)
def test_negative_render_v3_defects(tmp_path, name, rel, old, new, append):
    if append is not None:
        src = V.mutated_src_append(tmp_path, rel, append)
    else:
        src = V.mutated_src(tmp_path, rel, old, new)
        if src is None:
            pytest.skip(f"대상 문자열이 제품 소스에서 사라짐({rel}) — 음성 대조를 다시 지어야 함")
    corpus = MK.build(tmp_path / "corpus", "main")
    r = L.run_qa("mrc016", corpus, tmp_path / "out", src=src)
    text = None
    if r.returncode == 0:
        text = {d["id"]: d for d in A.read_documents(L.arts(tmp_path / "out", "mrc016")["text"])}[
            "aihub_mrc016:E5:P51"
        ]["text"]
    probs = (
        _table_problems(text)
        if text is not None
        else [f"실행 실패 {r.returncode}: {(r.stdout + r.stderr)[-300:]}"]
    )
    print(f"제품 음성 대조[{name}] →", probs[:4])
    assert probs, f"{name}: 옛 동작으로 되돌려도 결함이 잡히지 않음"


# ═══════════════════════ 7. 저장소 레시피 그대로(--source 없이) 다섯 원천 ═══════════════════════
def test_recipe_all_enabled_sources_e2e(tmp_path):
    """회차 3 에서 골든 하네스가 세 원천으로 좁혀졌으므로(ingest_golden_lib.run_register 의 --source 셋), 「--source 없이 =
    sources.use 가 true 이고 구현된 원천 전부」를 합성 corpus 로 따로 본다: 세 원천 합성 + QA 합성을 sources.toml location 자리에."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "make_synthetic", G.FIXTURES / "make_synthetic.py"
    )
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    corpus = ms.build(tmp_path / "corpus")
    qa_tmp = MK.build(tmp_path / "qa_src", "main")
    st = G.sources_toml()
    for key, sub in (("aihub_115", MK.P115_DIR), ("aihub_mrc016", MK.M016_DIR)):
        dst = corpus / st[key]["location"][0].rsplit("/", 1)[0]
        shutil.copytree(qa_tmp / sub, dst)
    # 판 7 회차 4b: 레시피에 새 run 다섯(형사·행정·019·신뢰성·뉴스)이 켜짐 → 그 합성 원천도 location 자리에(news 는 split_index 해시를
    # 합성 members.tsv 의 것으로 — §12.6 해시 고정). 산출물: 신뢰성은 text 없음(tool.toml produces_text 밖).
    import ingest_v3_lib as V3

    v7 = importlib.util.spec_from_file_location("v7lib", G.FIXTURES / "v7_te" / "v7lib.py")
    v7m = importlib.util.module_from_spec(v7)
    v7.loader.exec_module(v7m)
    v7m.r4b_module().build(corpus)
    # 판 8(H15, ingest.md §13.8): PDF 원천 run 넷(kci·police_manual·police_textbook·police_investigation_textbook)도 켜짐 →
    # 합성 PDF 원천(fixtures/h15/make_h15.py)을 location 자리에, kci 의 meta_index.sha256 은 합성 sqlite 의 해시로(§13.4 ① 해시 고정).
    import ingest_h15_lib as H15

    H15.MK.build_police(corpus)
    _rel, kci_sha = H15.MK.build_kci(corpus)
    kci_edit = H15.kci_sha_edit(kci_sha)
    # 판 9(ingest.md §14.5): 레시피에 hf_* 13 run 이 켜짐(config sources.use 가 true·register_only) → 합성 원천(fixtures/v9_te/make_v9.py)을
    # sources.toml location 자리에(파일 이름·와일드카드 자리는 같고 디렉터리만 다름).
    import v9_lib as V9

    for hf_key in V9.MK.SOURCES:
        V9.MK.build(corpus, hf_key, locations=st[hf_key]["location"])
    # 판 13(ingest.md §18): 평가 자료 9 run(bench_items)도 켜짐 → 합성 원천(fixtures/v13_dev/make_v13.py)을 location 자리에(표본 전용 잠금 없음)
    v13 = importlib.util.spec_from_file_location("make_v13", G.FIXTURES / "v13_dev" / "make_v13.py")
    v13m = importlib.util.module_from_spec(v13)
    v13.loader.exec_module(v13m)
    v13m.build_all(corpus)
    # 판 14(ingest.md §19, 묶음 A): 문서 모양 4 run(json_records)·등록만 2 run(register_files)·경찰 문서 PDF 3 run 도 켜짐 → 합성 원천을 location 자리에
    import v14_lib as V14

    for k14 in (*V14.SYNTH_KEYS_DOC, *V14.SYNTH_KEYS_REG):
        V14.build_synthetic(corpus, k14)
    # 판 16(ingest.md §19, 묶음 B): QA 모양·대화·151 열한 run 도 켜짐 → 합성 원천(v16_data — 지어낸 글)을 location 자리에
    import v16_data as V16D
    import v16_lib as V16

    b_world = V16D.b_world(G.ROOT / "recipes" / "police")
    for _files16, _pre16 in b_world.values():
        V16.put(corpus, _files16)
    pdf = H15.MK.POLICE_FILES[0][2]
    for k14 in ("police_whitepaper", "police_offense_directive", "police_journal"):
        for g14 in st[k14]["location"]:
            pp = corpus / g14.replace("*", "합성")
            pp.parent.mkdir(parents=True, exist_ok=True)
            pp.write_bytes(pdf)
    # 판 11(ingest.md §16.4): smoltalk2 의 language_index 는 Aya 두 parquet 의 sha256 을 원천 항목에 박는다 → 합성 Aya 파일의 sha256 으로 바꿔 쓴다.
    import hashlib

    li = st["hf_smoltalk2_qwen3"]["language_index"]

    def li_edit(t: str) -> str:
        for rel, real in zip(li["paths"], li["sha256"], strict=True):
            t = t.replace(real, hashlib.sha256((corpus / rel).read_bytes()).hexdigest())
        return t

    def no_exclusions(t: str) -> str:
        # 판 15(§21.1): bench_kbl 행의 record_exclusions(실제 형법 변호사시험 2019·2020 의 73 줄)는 합성 원천의 문항과 맞지 않으므로 이 e2e 의 사본에서는 뺀다
        # (기록 제외 자체는 test_v15_exclusions 가 KBL 꼴 합성으로 본다).
        import re

        out, n = re.subn(r"(?ms)^record_exclusions\s*=\s*\[.*?^\]\s*$", "", t)
        assert n == 1, "sources.toml 에서 record_exclusions 배열을 찾지 못함"
        return out

    rec = V3.copy_recipe(
        tmp_path / "recipe",
        sources_edit=lambda t: no_exclusions(li_edit(kci_edit(v7m.news_sha_edit(t)))),
    )
    # 판 11(§16.2): hf_* 13 run 은 표본 전용 잠금 — 같은 출력 루트에 표본(files:1)을 먼저 돌려 raw id 12자를 승인 값으로 config.local.yaml 에 적고 전체를 돈다.
    hf_keys = [
        *V9.MK.SOURCES,
        *V14.SYNTH_KEYS_DOC,
        *b_world,
    ]  # 판 14 의 json_records 4 run·판 16 의 B 열한 run 도 같은 잠금(§19.4) — register_files 둘은 잠그지 않음
    no_rows = {k for k in hf_keys if k in V9.MK.SOURCES and V9.MK.SOURCES[k]["adapter"] == "oasst2"}
    # 판 12 ⑥: 파일이 하나뿐인 원천의 files:1 은 실질 전체 표본이라 승인이 필요 → 원천마다 부분 표본(파일 하나 + 행 1, 행 상한이 없는 oasst2·register_files 는 파일 하나)
    for k in hf_keys:
        shape = b_world[k][1] if k in b_world else "files:1" if k in no_rows else "files:1,rows:1"
        args = [
            "--recipe",
            str(rec),
            "--out",
            str(tmp_path / "out"),
            "--sample",
            shape,
            "--source",
            k,
        ]
        rs = G.run_register(corpus, tmp_path / "out", tmp_path / "work", recipe=rec, args=args)
        assert rs.returncode == 0, (
            f"표본 {k} {rs.returncode}\n{rs.stdout[-2500:]}\n{rs.stderr[-1500:]}"
        )
    ids = {k: L.sample_raw_id(tmp_path / "out", k) for k in hf_keys}
    assert all(ids.values()), ids
    (rec / "config.local.yaml").write_text(
        "sources:\n  full_run_approval:\n"
        + "".join(f"    {k}: D2-0254@{v}\n" for k, v in ids.items()),
        encoding="utf-8",
    )
    r = G.run_register(corpus, tmp_path / "out", tmp_path / "work", recipe=rec)
    assert r.returncode == 0, f"{r.returncode}\n{r.stdout[-2500:]}\n{r.stderr[-1500:]}"
    names = set(G.find_artifacts(tmp_path / "out"))
    want = (
        {f"{s}-{k}" for s in ("law", "precedent", "admrul") for k in ("raw", "text")}
        | {
            f"{s}-{k}"
            for s in (
                "aihub-115",
                "aihub-mrc016",
                "aihub-criminal",
                "aihub-admin",
                "aihub-019",
                "aihub-news-mrc",
            )
            for k in ("raw", "text", "qa")
        }
        | {"aihub-trustbench-raw", "aihub-trustbench-qa"}
        | {
            "kci-raw",
            "police-manual-raw",
            "police-textbook-raw",
            "police-investigation-textbook-raw",
        }
        # 판 9: 13 원천 — raw 는 전부, text 는 replay·hf_sft_pairs 어댑터만(tool.toml produces_text), qa 는 QA 어댑터 다섯(produces_qa)
        | {f"{k.replace('_', '-')}-raw" for k in V9.MK.SOURCES}
        | {
            f"{k.replace('_', '-')}-text"
            for k, v in V9.MK.SOURCES.items()
            if v["adapter"] in ("replay", "hf_sft_pairs")
        }
        | {
            f"{k.replace('_', '-')}-qa"
            for k, v in V9.MK.SOURCES.items()
            if v["adapter"] in V9.MK.QA_ADAPTERS
        }
        # 판 13: 평가 자료 9행 — bench_items 는 raw·text·qa 셋(지문이 없는 원천의 text 는 빈 산출물)
        | {f"{k.replace('_', '-')}-{r}" for k in v13m.SOURCES for r in ("raw", "text", "qa")}
        # 판 14: 문서 모양 4 run 은 raw·text(qa 없음), 등록만 2 run 은 raw 만, 경찰 문서 PDF 3 run 은 raw 만
        | {f"{k.replace('_', '-')}-{r}" for k in V14.SYNTH_KEYS_DOC for r in ("raw", "text")}
        | {
            f"{k.replace('_', '-')}-raw"
            for k in (
                *V14.SYNTH_KEYS_REG,
                "police_whitepaper",
                "police_offense_directive",
                "police_journal",
            )
        }
        # 판 16: 묶음 B 열한 run — raw·text·qa 셋(지식·공감 대화의 text 는 문서가 없어 빈 산출물)
        | {f"{k.replace('_', '-')}-{r}" for k in b_world for r in ("raw", "text", "qa")}
    )
    assert names == want, f"빠짐 {sorted(want - names)}, 남음 {sorted(names - want)}"
    assert not any(n.startswith(("law-qa", "precedent-qa", "admrul-qa")) for n in names), (
        "QA 없는 원천이 -qa 를 냄"
    )
