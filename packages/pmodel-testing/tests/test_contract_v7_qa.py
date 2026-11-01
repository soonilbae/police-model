# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, RUF001 — print 는 음성 대조 출력 증거, 한글 문장부호
"""계약 판 7 qa_jsonl·text_jsonl 시험(docs/tools/ingest.md §12.1·§12.2) — 독립 오라클의 판 7 몫과 혼합·대화 fixture 5종.

- 오라클 쪽 시험(fixture·음성 대조)은 계약 사본 `pmodel_testing.contract_v7.contract_v7_spec` 으로 돌아 지금도 통과해야 한다(오라클이 맞는가).
- 선언 대조 시험(`test_types_toml_*`)은 types.toml 이 판 7 로 바뀌기 전까지 실패한다(미구현 — 4b 첫 단계).
fixture 는 `fixtures/v7_records/make_v7_records.py`(생성기) + `expected.json`(기대 출력, 커밋)이다.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest
from pmodel_testing import artifacts as A
from pmodel_testing import contract_v7 as C
from pmodel_testing import origin_rules as R
from pmodel_testing import qa_oracle as O
from pmodel_testing import repo

ROOT = repo.find_root(Path(__file__))
TYPES = ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
FX_DIR = Path(__file__).resolve().parent / "fixtures" / "v7_records"
SPEC7 = C.contract_v7_spec(TYPES)
FX = json.loads((FX_DIR / "expected.json").read_text(encoding="utf-8"))
NAMES = sorted(FX)


def _run(
    name: str, recs: list[dict] | None = None, docs: list[dict] | None = None, spec=SPEC7
) -> dict[str, list[str]]:
    f = FX[name]
    d = {x["id"]: x for x in (f["docs"] if docs is None else docs)}
    return A.failures(
        O.check_qa_records(
            f["records"] if recs is None else recs, spec, docs=d, source=f["params"]["source"]
        )
    )


# ═══════════════════ 0. fixture 생성기 = 커밋된 기대 출력 ═══════════════════
def test_fixture_generator_reproduces_expected():
    r = subprocess.run(
        [sys.executable, "-I", str(FX_DIR / "make_v7_records.py"), "--check"], capture_output=True
    )
    assert r.returncode == 0, (
        "make_v7_records.py 가 지은 것 ≠ 커밋된 expected.json — 생성기를 고쳤으면 다시 쓰고 커밋"
    )


def test_fixture_kinds_cover_contract():
    """§12.1 fixture 요구: 혼합 3종 + 대화 2종, 그리고 각 fixture 가 보이려는 성질이 실제로 들어 있다."""
    assert sorted(["civil", "assembly", "trustbench", "dialog009", "dialog045"]) == NAMES
    civ = {r["id"].rsplit(":", 1)[1]: r for r in FX["civil"]["records"]}
    assert (
        civ["C1"]["metadata"]["origin_parts"]["answer"] == "human"
        and civ["C1"]["metadata"]["origin_parts"]["question"] == "llm_permitted"
    )
    assert (
        civ["C2"]["kind"] == "summary" and civ["C2"]["metadata"]["origin_parts"]["answer"] is None
    )
    assert (
        civ["C3"]["triage"]["exclude_reason"] == "answer_missing"
        and civ["C3"]["metadata"]["origin_parts"]["question"]
    )
    assert {r["review"]["level"] for r in FX["trustbench"]["records"]} == {"full"}
    assert [o["src_pos"] for o in FX["trustbench"]["records"][0]["prompt"]["options"]] == [
        0,
        1,
        2,
        3,
        4,
    ]
    m9 = FX["dialog009"]["records"][0]["dialogue"]["messages"]
    assert {m["session"] for m in m9} == {1, 2, 3} and any(
        rf["doc_id"] for m in m9 for rf in m["refs"]
    )
    assert "other" in {m["role"] for m in m9}
    m45 = FX["dialog045"]["records"][0]
    assert m45["metadata"]["third_party_excerpt"] == ["reference"]
    assert all(
        rf["third_party"] and rf["text"] for m in m45["dialogue"]["messages"] for rf in m["refs"]
    )
    assert not any(r["metadata"]["subset"] == "context_learn" for r in FX["assembly"]["records"]), (
        "범위 밖 하위는 기록 없음"
    )


# ═══════════════════ 1. 선언 대조 — types.toml 이 판 7 인가(4b 전에는 실패) ═══════════════════
def test_types_toml_qa_record_is_v7():
    """types.toml qa_jsonl record 의 키 모양 = §12.1 diff 를 적용한 모양."""
    with open(TYPES, "rb") as f:
        rec = tomllib.load(f)["types"]["qa_jsonl"]["record"]
    got = C.shape_signature(O.parse_record_shape(rec))
    want = C.shape_signature(SPEC7["shape"])
    assert got == want, (
        "types.toml qa_jsonl record 가 판 7(§12.1) 모양이 아님 — dialogue·review·origin_parts·third_party_excerpt"
    )


def test_types_toml_qa_enums_kind_shape_checks_v7():
    spec = O.load_spec(TYPES)
    en = spec["enums"]
    probs = []
    if "dialogue" not in en["kind"]:
        probs.append("kind 에 dialogue 없음")
    if en["origin_method"] != C.ORIGIN_METHOD_V7:
        probs.append(f"origin_method {en['origin_method']} ≠ {C.ORIGIN_METHOD_V7}")
    probs += [f"enums.{k} {en.get(k)} ≠ {v}" for k, v in C.ENUMS_ADDED.items() if en.get(k) != v]
    if spec["kind_shape"].get("dialogue") != C.KIND_SHAPE_DIALOGUE:
        probs.append(
            f"kind_shape.dialogue {spec['kind_shape'].get('dialogue')} ≠ {C.KIND_SHAPE_DIALOGUE}"
        )
    probs += [f"checks 에 {c} 없음" for c in C.QA_CHECKS_ADDED if c not in spec["checks"]]
    assert not probs, probs


def test_types_toml_text_and_raw_v7():
    with open(TYPES, "rb") as f:
        t = tomllib.load(f)["types"]
    probs = [
        f"text_jsonl checks 에 {c} 없음"
        for c in C.TEXT_CHECKS_ADDED
        if c not in t["text_jsonl"]["checks"]
    ]
    for k in ("origin_method", "origin_model", "third_party_document"):
        if f"{k}?" not in t["text_jsonl"]["record"]:
            probs.append(f"text_jsonl record 에 선택 키 metadata.{k}? 없음")
    for k in ("triage_flags", "exclude_reason"):
        if C.RAW_ENUM_ADDED not in t["raw_files"]["enums"][k]:
            probs.append(f"raw_files enums.{k} 에 register_only 없음")
    assert not probs, probs


def test_v7_fixtures_pass_declared_types():
    """types.toml(선언) 그대로의 오라클로도 fixture 5종이 통과 — 선언이 판 7 이 되면 초록."""
    spec = O.load_spec(TYPES)
    bad = {n: _run(n, spec=spec) for n in NAMES}
    assert not any(bad.values()), {n: {k: v[:1] for k, v in b.items()} for n, b in bad.items() if b}


# ═══════════════════ 2. 오라클(계약 사본) — 양성 ═══════════════════
@pytest.mark.parametrize("name", NAMES)
def test_fixture_passes_v7_oracle(name):
    rep = _run(name)
    assert not rep, rep


def test_v7_oracle_has_origin_review_shape():
    assert "qa.origin_review_shape" in O.checks_for(SPEC7)
    assert set(O.check_qa_records([], SPEC7, docs={})) >= {"qa.origin_review_shape"}


def test_v6_records_fail_v7_oracle():
    """§12.1: 판 6 fixture 는 새 키가 없어 판 7 검사에 실패해야 함(음성 대조). 판 6 모양 = test_contract_qa 의 good_records."""
    import test_contract_qa as Q6  # noqa: PLC0415 — 같은 디렉터리 시험 모듈(수집 순서와 무관하게)

    recs = Q6.good_records()
    for r in recs:  # 판 6 모양으로 되돌림(새 키 넷을 뗌)
        r.pop("dialogue", None)
        r.pop("review", None)
        r["metadata"].pop("origin_parts", None)
        r["metadata"].pop("third_party_excerpt", None)
    rep = A.failures(
        O.check_qa_records(recs, SPEC7, docs=Q6.DOCS, qa_id_fields=Q6.QA_ID_FIELDS, source=Q6.SRC)
    )
    print("음성 대조[판 6 기록을 판 7 로] →", {k: v[:1] for k, v in rep.items()})
    assert "qa_record.required_fields" in rep and any(
        "dialogue 키 없음" in x or "review 키 없음" in x for x in rep["qa_record.required_fields"]
    )


def test_v7_records_against_v6_spec_still_v6_behaviour():
    """판 6 spec 에서는 판 7 검사가 돌지 않음(기존 판 6 산출물 검사를 바꾸지 않음) — kind dialogue 는 닫힌 목록 밖으로만."""
    spec6 = O.load_spec(TYPES)
    if O.is_v7(spec6):
        pytest.skip("types.toml 이 이미 판 7")
    rep = _run("dialog045", spec=spec6)
    assert "qa.origin_review_shape" not in rep and "qa.enums" in rep


def test_llm_prohibited_model_optional():
    """§12.8 ⑩: llm_prohibited 는 origin_model 이 str 또는 null(둘 다 통과), 공백만은 실패."""
    recs = copy.deepcopy(FX["trustbench"]["records"])
    m = recs[0]["metadata"]
    m["origin_method"] = "llm_prohibited"
    m["origin_parts"] = {k: ("llm_prohibited" if v else None) for k, v in m["origin_parts"].items()}
    for om, ok in ((None, True), ("Gemini-가상", True), ("  ", False)):
        m["origin_model"] = om
        rep = _run("trustbench", recs)
        assert (not rep) == ok, (om, rep)
        if not ok:
            assert set(rep) == {"qa_record.required_fields"}, rep


def test_dialogue_exempt_from_question_rule():
    """kind=dialogue 는 prompt.question·instruction 이 모두 null 이어도 required_fields 통과(§12.1 검사)."""
    r = FX["dialog009"]["records"][0]
    assert (
        r["prompt"]["question"] is None
        and r["prompt"]["instruction"] is None
        and not _run("dialog009")
    )


def _label_case() -> tuple[list[dict], list[dict]]:
    """019 꼴 label 기록 — 원천에 질문·지시가 없고 짝 판결 문서(corpus)로 doc_ref 가 풀림(D2-0113 ①)."""
    recs = copy.deepcopy(FX["civil"]["records"][:1])
    r = recs[0]
    r["kind"] = "label"
    r["prompt"].update(question=None, instruction=None, context_mode="ref")
    r["answer"].update(text=None, labels=[{"field": "disposalform", "value": "1"}])
    r["metadata"]["origin_parts"]["question"] = None
    docs = copy.deepcopy(FX["civil"]["docs"][:1])
    docs[0]["metadata"]["doc_role"] = "corpus"
    return recs, docs


def test_label_exempt_from_question_rule():
    """D2-0113 ①(types.toml qa_jsonl 필드 규약 예외): kind = label + doc_ref 가 제외되지 않은 문서로 풀림 → 질문·지시 없어도 통과."""
    recs, docs = _label_case()
    rep = _run("civil", recs, docs)
    assert "qa_record.required_fields" not in rep, rep


LABEL_BREAKS = [
    (
        "짝 문서가 제외됨(empty_body)",
        lambda recs, docs: docs[0]["metadata"].update(
            triage={"exclude_reason": "empty_body", "flags": ["empty_body"]}
        ),
    ),
    (
        "doc_ref 가 풀리지 않음",
        lambda recs, docs: recs[0].update(
            doc_ref={"doc_id": None, "src_key": "caseNo", "src_value": "X", "resolved": False}
        ),
    ),
    ("짝 문서가 text 산출물에 없음", lambda recs, docs: docs.clear()),
    ("kind 가 label 이 아님(free)", lambda recs, docs: recs[0].update(kind="free")),
]


@pytest.mark.parametrize(("name", "brk"), LABEL_BREAKS, ids=[b[0] for b in LABEL_BREAKS])
def test_label_exempt_negative(name, brk):
    """음성 대조: 예외 조건 하나라도 빠지면 「exclude_reason 이 없는데 질문·지시가 모두 빔」(prompt_missing 이어야 함)."""
    recs, docs = _label_case()
    brk(recs, docs)
    rep = _run("civil", recs, docs)
    hit = [x for x in rep.get("qa_record.required_fields", []) if "질문·지시가 모두 빔" in x]
    print(f"label 예외 음성[{name}] →", hit[:1])
    assert hit, rep


def _summary_case() -> tuple[list[dict], list[dict]]:
    """판 16 요약 기록 — 질문·지시가 없고 지문 문서(qa_context)로 doc_ref 가 풀림(D2-0277 ②)."""
    recs, docs = _label_case()
    recs[0]["kind"] = "summary"
    recs[0]["answer"].update(text="요약문", labels=[])
    return recs, docs


def test_summary_with_resolved_document_is_exempt_from_question_rule():
    recs, docs = _summary_case()
    rep = _run("civil", recs, docs)
    assert not [
        x for x in rep.get("qa_record.required_fields", []) if "질문·지시가 모두 빔" in x
    ], rep


SUMMARY_BREAKS = [
    (
        "지문 문서가 제외됨",
        lambda recs, docs: docs[0]["metadata"].update(
            triage={"exclude_reason": "empty_body", "flags": ["empty_body"]}
        ),
    ),
    (
        "doc_ref 가 풀리지 않음",
        lambda recs, docs: recs[0].update(
            doc_ref={"doc_id": None, "src_key": "caseNo", "src_value": "X", "resolved": False}
        ),
    ),
    ("지문 문서가 text 산출물에 없음", lambda recs, docs: docs.clear()),
    ("kind 가 summary 도 label 도 아님(free)", lambda recs, docs: recs[0].update(kind="free")),
]


@pytest.mark.parametrize(("name", "brk"), SUMMARY_BREAKS, ids=[b[0] for b in SUMMARY_BREAKS])
def test_summary_exempt_negative(name, brk):
    """음성 대조: 예외 조건 하나라도 빠지면 「질문·지시가 모두 빔」."""
    recs, docs = _summary_case()
    brk(recs, docs)
    hit = [
        x
        for x in _run("civil", recs, docs).get("qa_record.required_fields", [])
        if "질문·지시가 모두 빔" in x
    ]
    assert hit, name


def test_new_flags_are_in_the_declared_enum_and_accepted():
    """판 16 표식 둘(output_prefix_unmet·polarity_undetermined)은 types.toml 표식 목록에 있고 오라클이 받아들인다."""
    recs, docs = _label_case()
    recs[0]["triage"]["flags"] = ["output_prefix_unmet", "polarity_undetermined"]
    assert _run("civil", recs, docs) == {}
    recs[0]["triage"]["flags"] = ["output_prefix_unmeet"]
    rep2 = _run("civil", recs, docs)
    assert "닫힌 목록 밖" in str(rep2.get("qa.enums")), (
        "오타 표식이 통과함 — 닫힌 목록 검사가 빠졌다"
    )


# ═══════════════════ 3. 오라클 음성 대조 — 일부러 깨뜨림 ═══════════════════
_DEL = object()


def _at(o, path: str):
    parts = path.split(".")
    for p in parts[:-1]:
        o = o[int(p)] if p.isdigit() else o[p]
    return o, parts[-1]


def _set(path: str, v) -> Callable[[list[dict]], None]:
    def f(recs):
        o, last = _at(recs[0], path)
        if v is _DEL:
            del o[last]
        elif last.isdigit():
            o[int(last)] = v
        else:
            o[last] = v

    return f


def _many(*fs):
    def f(recs):
        for g in fs:
            g(recs)

    return f


ENUM_OR_SHAPE = {
    "qa.enums",
    "qa.origin_review_shape",
}  # §12.1 이 두 검사에 같은 목록을 적음 — 모호(보고)
MSG = "dialogue.messages"
# (이름, fixture, 변형, 반드시 걸려야 할 검사, 걸려도 되는 검사 집합)
MUTATIONS = [
    (
        "origin_parts 키 없음",
        "civil",
        _set("metadata.origin_parts", _DEL),
        "qa_record.required_fields",
        set(),
    ),
    (
        "origin_parts 키 하나 없음",
        "civil",
        _set("metadata.origin_parts.reference", _DEL),
        "qa_record.required_fields",
        set(),
    ),
    ("review 키 없음", "trustbench", _set("review", _DEL), "qa_record.required_fields", set()),
    (
        "dialogue 키 없음(판 6 모양)",
        "trustbench",
        _set("dialogue", _DEL),
        "qa_record.required_fields",
        set(),
    ),
    (
        "third_party_excerpt 키 없음",
        "dialog045",
        _set("metadata.third_party_excerpt", _DEL),
        "qa_record.required_fields",
        set(),
    ),
    (
        "third_party_excerpt 가 문자열",
        "dialog045",
        _set("metadata.third_party_excerpt", "reference"),
        "qa_record.required_fields",
        set(),
    ),
    (
        "conversation_id 빈 문자열",
        "dialog009",
        _set("dialogue.conversation_id", ""),
        "qa_record.required_fields",
        set(),
    ),
    ("turn 0", "dialog045", _set(f"{MSG}.0.turn", 0), "qa_record.required_fields", set()),
    (
        "refs third_party 문자열",
        "dialog045",
        _set(f"{MSG}.1.refs.0.third_party", "yes"),
        "qa_record.required_fields",
        set(),
    ),
    (
        "refs doc_id·text 둘 다",
        "dialog009",
        _set(f"{MSG}.0.refs.0.text", "덧붙인 참조문"),
        "qa_record.required_fields",
        set(),
    ),
    (
        "refs doc_id·text 둘 다 null",
        "dialog045",
        _set(f"{MSG}.1.refs.0.text", None),
        "qa_record.required_fields",
        set(),
    ),
    (
        "origin_parts 값 닫힌 목록 밖",
        "civil",
        _set("metadata.origin_parts.answer", "gpt"),
        "qa.origin_review_shape",
        ENUM_OR_SHAPE,
    ),
    (
        "review.level 닫힌 목록 밖",
        "trustbench",
        _set("review.level", "partial"),
        "qa.origin_review_shape",
        ENUM_OR_SHAPE,
    ),
    (
        "review.by 닫힌 목록 밖",
        "trustbench",
        _set("review.by", "llm"),
        "qa.origin_review_shape",
        ENUM_OR_SHAPE,
    ),
    (
        "third_party_excerpt 값 밖",
        "dialog045",
        _set("metadata.third_party_excerpt", ["passage"]),
        "qa.origin_review_shape",
        ENUM_OR_SHAPE,
    ),
    (
        "third_party_excerpt 인데 그 구성요소 null",
        "dialog045",
        _set("metadata.origin_parts.reference", None),
        "qa.origin_review_shape",
        set(),
    ),
    (
        "coverage 가 문자열",
        "trustbench",
        _set("review.coverage", "최종 검수"),
        "qa_record.required_fields",
        set(),
    ),  # record 의 coverage[]
    (
        "coverage 원소 숫자",
        "trustbench",
        _set("review.coverage", [1]),
        "qa.origin_review_shape",
        set(),
    ),
    (
        "origin_method machine_noise 밖 값",
        "trustbench",
        _set("metadata.origin_method", "llm_banned"),
        "qa.enums",
        set(),
    ),
    ("role 닫힌 목록 밖", "dialog009", _set(f"{MSG}.1.role", "bot"), "qa.enums", {"qa.kind_shape"}),
    (
        "assistant 발화 없음",
        "dialog045",
        _many(_set(f"{MSG}.1.role", "user"), _set(f"{MSG}.3.role", "user")),
        "qa.kind_shape",
        set(),
    ),
    (
        "user 발화 없음",
        "dialog045",
        _many(_set(f"{MSG}.0.role", "system"), _set(f"{MSG}.2.role", "system")),
        "qa.kind_shape",
        set(),
    ),
    ("빈 발화", "dialog009", _set(f"{MSG}.3.text", " "), "qa.kind_shape", set()),
    ("messages 빔", "dialog045", _set(MSG, []), "qa.kind_shape", {"qa.origin_review_shape"}),
    (
        "kind=dialogue 인데 dialogue null",
        "dialog045",
        _set("dialogue", None),
        "qa.kind_shape",
        {"qa.origin_review_shape"},
    ),
    (
        "kind≠dialogue 인데 dialogue 객체",
        "trustbench",
        _set("dialogue", {"conversation_id": "x", "messages": []}),
        "qa.kind_shape",
        set(),
    ),
    ("pos 건너뜀", "dialog009", _set(f"{MSG}.2.pos", 9), "qa.positions_complete", set()),
    (
        "pos 순서 바뀜",
        "dialog045",
        _many(_set(f"{MSG}.0.pos", 1), _set(f"{MSG}.1.pos", 0)),
        "qa.positions_complete",
        set(),
    ),
    ("세션 안 turn 줄어듦", "dialog009", _set(f"{MSG}.2.turn", 3), "qa.positions_complete", set()),
    ("세션 번호 줄어듦", "dialog009", _set(f"{MSG}.4.session", 1), "qa.positions_complete", set()),
    (
        "세션 없음 turn 줄어듦",
        "dialog045",
        _set(f"{MSG}.3.turn", 1),
        "qa.positions_complete",
        set(),
    ),
    (
        "dialogue 인데 doc_ref 있음",
        "dialog045",
        _set("doc_ref", {"doc_id": None, "src_key": "x", "src_value": "y", "resolved": False}),
        "qa.doc_ref_shape",
        set(),
    ),
    (
        "refs doc_id 있는데 context_mode none",
        "dialog009",
        _set("prompt.context_mode", "none"),
        "qa.doc_ref_shape",
        set(),
    ),
    (
        "refs doc_id 없는데 embedded",
        "dialog045",
        _set("prompt.context_mode", "embedded"),
        "qa.doc_ref_shape",
        set(),
    ),
    (
        "refs doc_id 가 parent text 에 없음",
        "dialog009",
        _set(f"{MSG}.2.refs.0.doc_id", "fx_009:R9:9"),
        "qa.doc_ref_resolves",
        set(),
    ),
    (
        "llm_permitted 인데 origin_model null",
        "civil",
        _set("metadata.origin_model", None),
        "qa_record.required_fields",
        set(),
    ),
    (
        "human 인데 origin_model 있음",
        "dialog045",
        _set("metadata.origin_model", "가상모델"),
        "qa_record.required_fields",
        set(),
    ),
]


@pytest.mark.parametrize(
    ("name", "fx", "mutate", "want", "also"), MUTATIONS, ids=[m[0] for m in MUTATIONS]
)
def test_v7_negative_control(name, fx, mutate, want, also):
    recs = copy.deepcopy(FX[fx]["records"])
    # 여러 기록 fixture 는 첫 기록을 깨뜨림
    mutate(recs)
    rep = _run(fx, recs)
    print(f"음성 대조[{name}] →", {k: v[:1] for k, v in rep.items()})
    assert want in rep, f"{name}: {want} 가 잡지 못함 — 잡힌 것 {sorted(rep)}"
    assert set(rep) <= {want} | also, (
        f"{name}: {want} 말고도 걸림 {sorted(set(rep) - {want} - also)} — 검사 경계가 흐림"
    )


def test_v7_negative_refs_doc_not_qa_context():
    """009 참조 문서의 doc_role 을 corpus 로 → qa.embedded_context_role(refs[].doc_id 도 같은 규칙, §12.1)."""
    docs = copy.deepcopy(FX["dialog009"]["docs"])
    for d in docs:
        d["metadata"]["doc_role"] = "corpus"
    rep = _run("dialog009", docs=docs)
    print("음성 대조[refs 문서 corpus] →", rep)
    assert set(rep) == {"qa.embedded_context_role"} and len(rep["qa.embedded_context_role"]) == 2


# ═══════════════════ 4. 생산자 규칙 오라클 — 구성요소 채우기(§12.1) ═══════════════════
def _rule(name: str, recs=None, params=None, docs=None) -> list[str]:
    f = FX[name]
    return R.origin_parts_rule_problems(
        f["records"] if recs is None else recs,
        f["params"] if params is None else params,
        SPEC7["kind_shape"],
        {d["id"]: d for d in (f["docs"] if docs is None else docs)},
    )


@pytest.mark.parametrize("name", NAMES)
def test_fixture_follows_origin_parts_rule(name):
    assert _rule(name) == []


@pytest.mark.parametrize("name", NAMES)
def test_fixture_docs_follow_doc_origin_rule(name):
    assert R.doc_origin_problems(FX[name]["docs"], FX[name]["params"]) == []


RULE_MUTATIONS = [
    # (이름, fixture, 변형 — 타입 오라클은 통과(모양은 맞음)하고 규칙 오라클만 잡아야 함)
    ("민사 답을 질문 출처로 뭉갬", "civil", _set("metadata.origin_parts.answer", "llm_permitted")),
    (
        "제외 기록 구성요소를 모두 null",
        "civil",
        lambda recs: next(r for r in recs if r["id"].endswith(":C3"))["metadata"].update(
            origin_parts={k: None for k in R.PARTS}
        ),
    ),
    (
        "지문 없는 기록에 context",
        "trustbench",
        _set("metadata.origin_parts.context", "llm_assisted"),
    ),
    (
        "kind≠summary 에 summary",
        "trustbench",
        _set("metadata.origin_parts.summary", "llm_assisted"),
    ),
    (
        "지문 출처를 human 으로 올림(원칙 9)",
        "dialog009",
        _set("metadata.origin_parts.context", "human"),
    ),
    ("045 참조문 제3자 표지 꺼짐", "dialog045", _set(f"{MSG}.1.refs.0.third_party", False)),
    ("045 third_party_excerpt 비움", "dialog045", _set("metadata.third_party_excerpt", [])),
    ("review 를 원천 값과 다르게", "trustbench", _set("review.level", "sampled")),
    (
        "review 없는 원천인데 기본값 아님",
        "dialog045",
        _set("review", {"level": "sampled", "by": "unknown", "coverage": []}),
    ),
]


@pytest.mark.parametrize(
    ("name", "fx", "mutate"), RULE_MUTATIONS, ids=[m[0] for m in RULE_MUTATIONS]
)
def test_origin_parts_rule_negative(name, fx, mutate):
    recs = copy.deepcopy(FX[fx]["records"])
    mutate(recs)
    rule = _rule(fx, recs)
    types_rep = _run(fx, recs)
    print(f"규칙 음성[{name}] 규칙 → {rule[:1]} / 타입 오라클 → {sorted(types_rep)}")
    assert rule, f"{name}: 채우기 규칙 오라클이 잡지 못함"
    assert not types_rep, (
        f"{name}: 모양 검사가 채우기 규칙까지 떠맡음 {sorted(types_rep)} — §12.1 분담(모양 vs 규칙)"
    )


def test_origin_parts_default_is_source_origin_not_human():
    """§12.1: context·reference 기본값은 human 이 아니라 원천 origin_method(원칙 9). origin_parts 가 없는 원천 = 모두 origin_method."""
    r = FX["dialog009"]["records"][0]
    p = R.expected_origin_parts(r, {"origin_method": "unknown"}, SPEC7["kind_shape"])
    assert p == {
        "question": "unknown",
        "answer": "unknown",
        "summary": None,
        "context": "unknown",
        "reference": None,
    }


def test_doc_origin_negative():
    docs = copy.deepcopy(FX["assembly"]["docs"])
    docs[0]["metadata"]["origin_method"] = (
        "llm_assisted"  # 지문 문서를 기록 출처로 — origin_parts.context(human)와 갈림
    )
    assert R.doc_origin_problems(docs, FX["assembly"]["params"])
    docs = copy.deepcopy(FX["civil"]["docs"])
    docs[0]["metadata"].pop("origin_model")  # llm_permitted 문서에 모델명 없음
    assert R.doc_origin_problems(docs, FX["civil"]["params"])
    docs = copy.deepcopy(FX["civil"]["docs"])
    docs[0]["metadata"]["third_party_document"] = (
        True  # third_party_excerpt 에 context 가 없는데 표지
    )
    assert R.doc_origin_problems(docs, FX["civil"]["params"])


# ═══════════════════ 5. provenance 유도(§12.2) ═══════════════════
@pytest.mark.parametrize(
    ("name", "qa_want", "text_want"),
    [
        ("civil", "llm_permitted", "llm_permitted"),
        ("assembly", "llm_assisted", "human"),
        ("trustbench", "llm_assisted", "llm_assisted"),
        ("dialog009", "llm_assisted", "llm_assisted"),
        ("dialog045", "human", "human"),
    ],
)
def test_provenance_derivation(name, qa_want, text_want):
    f = FX[name]
    om = f["params"]["origin_method"]
    assert R.derive_provenance(f["records"], default=om, qa=True) == qa_want
    # 문서 0 개면 파라미터 origin_method(trustbench·045 는 text 없음 — 기본값)
    assert R.derive_provenance(f["docs"], default=om, qa=False) == (text_want if f["docs"] else om)


def test_provenance_mixed_and_excluded():
    recs = copy.deepcopy(FX["civil"]["records"])
    recs[0]["metadata"]["origin_method"] = "human"
    assert R.derive_provenance(recs, default="llm_permitted", qa=True) == "mixed"
    for r in recs[1:]:  # 다른 값이 제외 기록에만 있으면 mixed 가 아님
        r["triage"]["exclude_reason"] = "answer_missing"
    assert R.derive_provenance(recs, default="llm_permitted", qa=True) == "human"
    assert R.derive_provenance([], default=None, qa=True) == "human"
    assert R.derive_provenance([{"metadata": {}}], default="llm_assisted", qa=False) == "human", (
        "키가 없으면 human"
    )


# ═══════════════════ 6. text_jsonl metadata.origin_if_present ═══════════════════
@pytest.mark.parametrize(
    ("meta", "ok"),
    [
        ({}, True),
        ({"origin_method": "human"}, True),
        ({"origin_method": "llm_permitted", "origin_model": "m"}, True),
        ({"origin_method": "llm_prohibited"}, True),
        ({"origin_method": "llm_prohibited", "origin_model": "m"}, True),
        ({"third_party_document": True}, True),
        ({"origin_method": "crowd"}, False),
        ({"origin_method": "llm_permitted"}, False),
        ({"origin_method": "llm_permitted", "origin_model": " "}, False),
        ({"origin_method": "human", "origin_model": "m"}, False),
        ({"origin_model": "m"}, False),
        ({"third_party_document": "true"}, False),
    ],
)
def test_text_origin_if_present(meta, ok):
    probs = A.origin_meta_problems(meta, C.ORIGIN_METHOD_V7)
    if not ok:
        print(f"음성 대조[text origin {meta}] →", probs)
    assert (not probs) == ok, probs
