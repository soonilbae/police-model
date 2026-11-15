# SPDX-License-Identifier: Apache-2.0
"""판 3.5(묶음 3.6) 최소 자기 시험 — D2-0492 ② 「A」: (가) 주제 이름 안내 끔(`topic_name_hint`, 기본 false) (나) 판정 대조 표(`qg.align`).
계약·골든·음성 대조의 넓은 시험은 test-engineer 몫 — 여기는 구현자가 동작을 고정하는 최소분."""

from __future__ import annotations

import qagen_testlib as T
import test_v33_fixes as V33
from pmodel_qagen import packdata as PK
from pmodel_qagen import params as P
from pmodel_qagen import plugins as PL
from pmodel_qagen import qakit as K
from pmodel_qagen import qgalign, qgreq
from pmodel_qagen import units as U
from pmodel_qagen.qgtypes import candidate_text, final_text


def test_topic_name_hint_defaults_off_and_is_a_request_side_param():
    assert P.QagenParams.model_fields["topic_name_hint"].default is False
    assert P.KEY_SIDE["topic_name_hint"] == "request"


def test_topic_note_appears_only_when_topic_material_is_attached():
    # 켬(판 3.4 동작) — 재료가 있으면 「주제 이름 「…」」 안내가 생성 칸 메시지에 있음
    c1, c2, c3 = V33._topic_chunks()
    su_on = V33._su_for(c3, "경찰관은 피해자를")
    assert "주제 이름 「" in qgreq.user_prompt(su_on, None)
    # 끔(기본) — cli·postcheck 가 attach_topics 를 부르지 않은 조각: 안내·기록만 규칙·이름 가리기 모두 없음
    raw = [
        U.make_chunk(
            T.chunk_row(d, n, t, source="police_textbook", stratum="textbook", kind="textbook"),
            None,
        )
        for d, n, t in V33.TOPIC_DOC
    ]
    su_off = V33._su_for(raw[2], "경찰관은 피해자를")
    msg = qgreq.user_prompt(su_off, None)
    assert "주제 이름" not in msg
    assert U.topic_names(su_off.chunk, su_off.slot.sent_start) == []
    assert U.topic_name_note(su_off, "피해자를 조사하는 경우에는 무엇을 하여야 합니까?") is None


def test_qg_align_is_registered_and_on_the_pack_context_list():
    assert "qg.align" in PK.pack().decl["plugins"]["context"]
    assert PL.REGISTRY.get("context", "qg.align") is not None


def _law_chunk(text: str, cid: str = "law:1:addenda"):
    row = T.chunk_row(cid, 1, text, source="law_api", stratum="law", kind="law")
    return U.make_chunk(row, None)


def test_location_marks_addenda_article_and_next_heading():
    text = (
        "# 어느 법률 부칙\n\n## 부칙 <제11337호,2012.2.22>\n\n제1조(시행일) 이 법은 공포 후 6개월이 경과한 날부터 시행한다.\n\n"
        "제2조(보상금의 지급에 관한 적용례) 제6조는 소요예산이 확보된 회계연도의 1월 1일부터 시행한다.\n\n"
        "## 부칙(정부조직법) <제11690호,2013.3.23>\n\n제1조(시행일) 이 법은 공포한 날부터 시행한다.\n"
    )
    c = _law_chunk(text)
    s0 = text.index("제2조(보상금")
    e0 = text.index("시행한다.", s0) + len("시행한다.")
    a = text.index("1월 1일")
    slot = K.Slot(c.id, c.doc_id, "truefalse", "date", a, a + 5, s0, e0, 0, truth=True)
    loc, nxt = qgalign.location(U.SlotUnit(slot, c))
    assert (
        "부칙 「부칙 <제11337호,2012.2.22>」" in loc
        and "조문 「제2조(보상금의 지급에 관한 적용례)」" in loc
    )
    assert nxt and nxt.startswith("부칙(정부조직법)")
    # 음성 대조 — 같은 글이 부칙 머리글 없이 본칙이면 「본칙」
    body = text.replace("## 부칙 <제11337호,2012.2.22>\n\n", "").replace(
        "# 어느 법률 부칙", "# 어느 법률"
    )
    c2 = _law_chunk(body, "law:2")
    s1 = body.index("제2조(보상금")
    slot2 = K.Slot(
        c2.id, c2.doc_id, "truefalse", "date", s1 + 40, s1 + 45, s1, s1 + 60, 0, truth=True
    )
    loc2, _ = qgalign.location(U.SlotUnit(slot2, c2))
    assert "본칙" in loc2 and "부칙 「" not in loc2


def test_false_statement_row_shows_the_source_sentence_with_the_swapped_value():
    text = "## 교육\n\n기능교육과 도로주행교육을 각각 4시간 이상, 모두 합하여 총 10시간 이상 교육하여야 한다.\n"
    c = U.make_chunk(
        T.chunk_row("tb-x", 1, text, source="police_textbook", stratum="textbook", kind="textbook"),
        None,
    )
    s0 = text.index("기능교육")
    e0 = text.index("한다.") + 3
    a = text.index("10시간 이상")
    slot = K.Slot(
        c.id,
        c.doc_id,
        "truefalse",
        "number",
        a,
        a + 7,
        s0,
        e0,
        0,
        truth=False,
        swap_to="5시간 이상",
    )
    su = U.SlotUnit(slot, c)
    gen = "교재에 따르면 기능교육과 도로주행교육을 각각 4시간 이상, 모두 합하여 총 10시간 이상 교육하여야 한다."
    fin = final_text(su, gen)
    rows = qgalign.pair_rows(su, fin)
    assert len(rows) == 3 and rows[0].startswith("짝 1: [근거 문장 ↔ 진술]")
    assert (
        "모두 합하여 총 5시간 이상 교육하여야 한다." in rows[1]
        and "바꾼 값 「5시간 이상」" in rows[1]
    )
    assert "바로 앞 머리글 「교육」" in rows[2]
    # 망침 칸 — 후보 블록의 진술 줄을 그대로 짝에 싣는다
    ctx = type("C", (), {"unit": su})()
    got = qgalign.align_context(ctx, "probe", candidate_text(su, "망친 진술입니다."))
    assert "진술 「망친 진술입니다.」" in got["aligned_pairs"] and got["pair_count"] == "3"
    assert qgalign.align_context(ctx, "gen", "x") == {}
    assert qgalign.align_context(ctx, "judge", gen)["aligned_pairs"].count("짝 ") == 3


def test_judge_checklist_v5_matches_schema_and_prompt_slots():
    sch = U.JUDGE_SCHEMA
    enum = sch["properties"]["checklist"]["items"]["properties"]["item"]["enum"]
    assert (
        tuple(enum)
        == U.QJ_CHECKLIST_V5
        == (*U.QJ_CHECKLIST_V4, "position_kept", "false_value_false")
    )
    assert sch["properties"]["pairs"]["items"]["properties"]["items"]["items"]["enum"] == enum
    assert "pairs" in sch["required"]
    tpl = qgreq.prompt_template(qgreq.PROMPT_JUDGE_ID)
    assert "{aligned_pairs}" in tpl and "{pair_count}" in tpl
    assert PK.pack().version == "3.6"
