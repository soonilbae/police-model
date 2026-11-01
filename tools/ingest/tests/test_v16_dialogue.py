# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 16 묶음 B — `dialogue_records`(009 멀티세션·045 지식검색·046 공감) 독립 시험(test-engineer) — N5.

역할 대응 닫힌 표(§19.3): `speaker`·`질문자` → user, `listener`·`전문가` → assistant, 009 는 personaInfo 의 apprentice/wizard 가 가리키는 화자 값,
표 밖 = other(+`qa_role_unmapped` 셈). 기록 = 세션(대화방) 하나, `doc_ref` 없음, 참조 문서가 있으면 embedded + 메시지 refs.
045 `reference_date`(엑셀 일련번호) → 1899-12-30 을 0일로 한 ISO 날짜(이미 날짜 꼴이면 그대로). 참조문은 config `qa.knowledge_dialog_reference_text` 가 정함.
"""

from __future__ import annotations

import datetime
import json
import shutil

import pytest
import v16_data as D
import v16_lib as X
from pmodel_core.recipe import read_base_config


@pytest.fixture(scope="module")
def recipe(tmp_path_factory):
    return X.make_recipe(tmp_path_factory.mktemp("v16rdlg") / "recipe")


def _full(recipe, tmp_path_factory, key, files, **kw):
    corpus = X.put(tmp_path_factory.mktemp("v16c_" + key) / "corpus", files)
    return X.ok(X.run_full(recipe, key, corpus, **kw))


def _roles(rec) -> list[str]:
    return [m["role"] for m in rec["dialogue"]["messages"]]


# ═══════════════════ 009 멀티세션 ═══════════════════
@pytest.fixture(scope="module")
def tech(recipe, tmp_path_factory):
    return _full(
        recipe, tmp_path_factory, "aihub_tech_multisession", D.build_tech(recipe), pre="files:1"
    )


def test_tech_one_record_per_dialogue_file_with_roles_from_persona_info(tech):
    recs = X.by_item(tech)
    assert set(recs) == {"TECH-001", "TECH-002", "TECH-003", "TECH-004"}
    assert all(x["kind"] == "dialogue" and x["doc_ref"] is None for x in recs.values())
    assert _roles(recs["TECH-001"]) == ["user", "assistant", "user", "assistant"]
    # 뒤집힌 파일: apprentice 의 speakerType 이 speaker2 — 첫 발화(speaker1)가 wizard 쪽 = assistant. 고정 대응(speaker1=user)이면 여기서 걸린다
    assert _roles(recs["TECH-002"]) == ["assistant", "user", "other"], (
        "009 는 personaInfo 가 가리키는 화자 값으로 대응, 표 밖(speaker7) = other"
    )
    assert _roles(recs["TECH-003"]) == ["user", "assistant"] and _roles(recs["TECH-004"]) == [
        "user",
        "assistant",
    ]
    assert recs["TECH-001"]["dialogue"]["conversation_id"] == "m1"


def test_tech_messages_keep_order_text_and_session(tech):
    m = X.by_item(tech)["TECH-001"]["dialogue"]["messages"]
    assert [x["text"] for x in m] == [
        "첫 질문입니다",
        "첫 답변입니다",
        "둘째 세션 질문",
        "둘째 세션 답변",
    ]
    assert [x["pos"] for x in m] == [0, 1, 2, 3] and [x["session"] for x in m] == [1, 1, 2, 2]
    assert [x["speaker"] for x in m] == ["speaker1", "speaker2", "speaker1", "speaker2"], (
        "원천 화자 값은 그대로 보존"
    )
    m2 = X.by_item(tech)["TECH-002"]["dialogue"]["messages"]
    assert [x["speaker"] for x in m2] == ["speaker1", "speaker2", "speaker7"] and [
        x["text"] for x in m2
    ] == ["뒤집힌 답변 쪽", "뒤집힌 질문 쪽", "끼어든 사람"]


def test_tech_reference_documents_are_shared_and_empty_context_is_not_a_reference(tech):
    recs = X.by_item(tech)
    docs = X.doc_by_id(tech)
    assert set(docs) == {"aihub_tech_multisession:DOC-A"}, (
        "같은 참조 문서(두 대화방이 인용)는 한 벌 — 참조가 없는 발화의 빈 context 꼴(documentID null)은 문서가 아님"
    )
    d = docs["aihub_tech_multisession:DOC-A"]
    assert (
        d["metadata"]["doc_role"] == "qa_context"
        and d["metadata"]["doc_kind"] == "tech_reference_doc"
    )
    assert (
        d["text"].index("참조 첫 문장입니다.") < d["text"].index("참조 둘째 문장입니다.")
        and "참조 제목" in d["text"]
    )
    refs = {k: [r for m in x["dialogue"]["messages"] for r in m["refs"]] for k, x in recs.items()}
    assert [r["doc_id"] for r in refs["TECH-001"]] == ["aihub_tech_multisession:DOC-A"] and [
        r["doc_id"] for r in refs["TECH-004"]
    ] == ["aihub_tech_multisession:DOC-A"]
    assert refs["TECH-002"] == [] and refs["TECH-003"] == []
    assert (
        recs["TECH-001"]["dialogue"]["messages"][1]["refs"] != []
        and recs["TECH-001"]["dialogue"]["messages"][0]["refs"] == []
    ), "참조는 그 문서를 인용한 발화에만"
    modes = {k: x["prompt"]["context_mode"] for k, x in recs.items()}
    assert modes == {
        "TECH-001": "embedded",
        "TECH-002": "none",
        "TECH-003": "none",
        "TECH-004": "embedded",
    }, "참조가 있으면 embedded, 없으면 none"
    assert (
        X.mt(tech)["ingest.embedded_context_occurrences"] == 2
        and X.mt(tech)["ingest.embedded_contexts_without_items"] == 0
    )


def test_tech_role_counts_and_unmapped_census(tech):
    m = X.mq(tech)
    assert m["ingest.qa_role_unmapped"] == {"speaker7": 1}
    assert m["ingest.qa_messages_by_role"] == {"user": 5, "assistant": 5, "other": 1}
    led = X.ledger(tech)
    assert (
        led["records_read"] == 4
        and led["records_emitted"] == 4
        and led["records_excluded"]["parse_error"] == 0
    )


# ═══════════════════ 045 지식검색·046 공감 ═══════════════════
@pytest.fixture(scope="module")
def know(recipe, tmp_path_factory):
    return _full(
        recipe, tmp_path_factory, "aihub_knowledge_dialog", D.build_knowledge(recipe), pre="files:1"
    )


@pytest.fixture(scope="module")
def empathy(recipe, tmp_path_factory):
    return _full(
        recipe,
        tmp_path_factory,
        "aihub_empathy_dialog",
        D.build_knowledge(recipe, "aihub_empathy_dialog"),
        pre="files:1",
    )


@pytest.mark.parametrize("which", ["know", "empathy"])
def test_flat_utterances_role_table_and_unmapped_other(which, request):
    r = request.getfixturevalue(which)
    recs = X.by_item(r)
    assert set(recs) == {"S1", "S2", "S3"} and all(
        x["kind"] == "dialogue" and x["doc_ref"] is None for x in recs.values()
    )
    assert _roles(recs["S1"]) == ["user", "assistant", "user", "assistant", "other"], (
        "질문자→user·전문가→assistant·표 밖(관찰자)→other"
    )
    assert _roles(recs["S2"]) == ["user", "assistant"], "speaker→user·listener→assistant"
    assert _roles(recs["S3"]) == ["user", "assistant"]
    assert X.mq(r)["ingest.qa_role_unmapped"] == {"관찰자": 1}
    assert [m["pos"] for m in recs["S1"]["dialogue"]["messages"]] == [0, 1, 2, 3, 4]
    assert [m["text"] for m in recs["S1"]["dialogue"]["messages"]][-1] == "표 밖 역할"
    assert recs["S1"]["dialogue"]["conversation_id"] == "S1"


def test_flat_split_comes_from_the_directory_prefix(know):
    recs = X.by_item(know)
    assert {k: x["metadata"]["src_split"] for k, x in recs.items()} == {
        "S1": "train",
        "S2": "val",
        "S3": "val",
    }


def test_knowledge_reference_dates_are_converted_from_excel_serial(know):
    s1 = X.by_item(know)["S1"]
    want = (datetime.date(1899, 12, 30) + datetime.timedelta(days=44721)).isoformat()
    assert want == "2022-06-09"
    blob = json.dumps(s1, ensure_ascii=False)
    assert want in blob and "2021-05-03" in blob, (
        "엑셀 일련번호는 ISO 날짜로, 이미 날짜 꼴은 그대로"
    )
    assert "44721" not in blob, "환산 전 숫자가 기록에 남음"


def test_knowledge_reference_text_is_kept_in_messages_by_default(know):
    m = X.by_item(know)["S1"]["dialogue"]["messages"]
    assert [r["text"] for x in m for r in x["refs"]] == ["참조 글 하나", "참조 글 둘"] and m[0][
        "refs"
    ] == []
    assert all(r["doc_id"] is None for x in m for r in x["refs"]), (
        "참조문은 문서가 아니라 메시지 안 필드"
    )
    assert all(r["third_party"] for x in m for r in x["refs"]), "제3자 저작물 표지"
    assert X.docs(know) == [], "참조문은 문서로 내지 않음 — text 산출물은 빈 산출물"


def test_knowledge_reference_text_excluded_by_config_keeps_everything_else(
    recipe, tmp_path_factory, know
):
    rec2 = recipe.parent / "recipe_excl"
    shutil.copytree(recipe, rec2)
    assert read_base_config(rec2)["qa"]["knowledge_dialog_reference_text"] == "include", (
        "배포 config 의 기본 값이 include 가 아니게 바뀜 — 이 시험의 전제를 다시 봐야 함"
    )
    hits = [
        c
        for c in (rec2 / "config.yaml", *sorted((rec2 / "config").glob("*.yaml")))
        if "knowledge_dialog_reference_text: include" in c.read_text(encoding="utf-8")
    ]
    assert len(hits) == 1, hits  # 설정을 나눈 뒤에도 그 키는 한 파일에만(§22.1)
    t = hits[0].read_text(encoding="utf-8")
    hits[0].write_text(
        t.replace(
            "knowledge_dialog_reference_text: include",
            "knowledge_dialog_reference_text: exclude_until_rights_confirmed",
            1,
        ),
        encoding="utf-8",
    )
    r = _full(
        rec2,
        tmp_path_factory,
        "aihub_knowledge_dialog",
        D.build_knowledge(rec2),
        pre="files:1",
        tag="excl",
    )
    blob = json.dumps(X.recs(r), ensure_ascii=False)
    assert "참조 글" not in blob, "제외 값인데 참조문이 기록에 실림"
    assert all(m["refs"] == [] for x in X.recs(r) for m in x["dialogue"]["messages"])
    assert {x["id"] for x in X.recs(r)} == {x["id"] for x in X.recs(know)}, (
        "참조문 말고는 같은 기록"
    )
    assert "2022-06-09" in blob, "참조 날짜·발화는 값과 무관하게 씀"
    assert X.mq(r)["ingest.qa_role_unmapped"] == {"관찰자": 1}
