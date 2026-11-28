"""§22.32 — 직접 지은 시트와 문장으로 판정 경계를 검사한다."""

import hashlib
import json

import pytest

from pmodel_trainset import examcmd, examgate, examrules


def judgment(number, judge, code="", **changes):
    return dict(
        row_id=f"row:{number:020x}", solved="B", verdict="결함" if code else "통과",
        defects=code, basis="합성 근거" if code else "", judge=judge,
        model=f"모형{judge}", judged_at="2026-01-01T00:00:00Z",
        prompt_sha256="0" * 64,
    ) | changes


@pytest.mark.parametrize("code,category", [
    ("가", "정답결함"), ("나", "정답결함"), ("다", "정답결함"), ("라", "정답결함"),
    ("마", "쉬움결함"), ("바", "쉬움결함"), ("사", "정답결함"), ("", ""),
])
def test_22_32_parse(code, category):
    record = judgment(1, "A", code)
    for row in (record, record | {"defect_class": category}):
        parsed, errors = examgate.parse(json.dumps(row, ensure_ascii=False))
        assert not errors, errors
        assert parsed[0]["defects"] == code


def sheet_gate(tmp_path, easy_count=8, corrupt=None, answer_count=1):
    kinds = ["value"] * 80 + ["modal"] * 80 + ["agent"] * 5
    rules = {"edit": "합성판"}
    rows, keys, decisions = [], [], []
    for index, kind in enumerate(kinds):
        for judge in ("A", "B"):
            code = ""
            if judge == "A" and index < easy_count:
                code = "바"
            if judge == "B" and index < answer_count:
                code = "사"
            entry = judgment(index, judge, code)
            if corrupt and index == 0 and judge == "A":
                entry.update(corrupt)
            decisions.append(entry)
        rid = entry["row_id"]
        rows.append(dict(row_id=rid, question="합성 발문", options=list("가나다라")))
        keys.append(dict(row_id=rid, kind=kind, source="law", rules=rules, key="A",
                         item_id=f"합성{index}", stem_kind="pos", truths=[1, 0, 0, 0],
                         response="합성", origins=[], edits=[]))
    def lines(records):
        return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records)

    path = tmp_path / "filled.jsonl"
    path.write_text(lines(decisions))
    sheet = examgate.F.Input("exam_review", "합성", "0" * 12, tmp_path, {})
    (tmp_path / "sheet.json").write_text(json.dumps(dict(frame="exam_item", source="law")))
    for folder, records in (("rows", rows), ("key", keys)):
        directory = tmp_path / folder
        directory.mkdir()
        examgate.F.write_jsonl_zst(directory / "shard_00000.jsonl.zst", records)
    return examgate.gate(str(path), hashlib.sha256(path.read_bytes()).hexdigest(),
                         sheet, "law", ["value", "modal", "agent"], 80,
                         dict(answer=.05, easy=.20), rules=rules, answer_unit="sheet",
                         easy_unit="shape", deferred=["agent", "penalty_swap"])


@pytest.mark.parametrize("easy,answers,expected", [
    (8, 1, {"value", "modal"}), (9, 1, {"modal"}), (8, 5, set()),
])
def test_22_32_gate(tmp_path, easy, answers, expected):
    review, errors, _ = sheet_gate(tmp_path, easy, answer_count=answers)
    assert not errors, errors
    assert review.adopted == expected
    assert review.failed == {"value", "modal"} - expected
    by_kind = review.info["by_kind"]
    assert by_kind["agent"]["deferred"] is True
    assert by_kind["value"]["easy"] == easy
    assert by_kind["value"]["upper_answer"] == pytest.approx(
        examrules.wilson_upper(answers, 165), abs=1e-6
    )  # 조율자 정정: 상한은 기존 upper_95 관례대로 소수 여섯 자리 반올림(examgate) — 1e-6 허용
    assert by_kind["modal"]["upper_answer"] == by_kind["value"]["upper_answer"]


@pytest.mark.parametrize("change", [{"defect_class": "정답결함"}, {"defects": "아"}])
def test_22_32_forged_judgment(tmp_path, change):
    _, errors, _ = sheet_gate(tmp_path, corrupt=change)
    assert "review_mismatch" in {error.error for error in errors}


def sentence(text):
    return (examrules.Origin("합성", "제1조", 0, len(text)), text,
            examrules.EditCtx(text, "law", frozenset(), ""))


@pytest.mark.parametrize("before,after,rule", [
    ("표본은 2일부터 6일까지 둔다.", "7일", "V1"),
    ("표본은 2일간 둔다.", "9일", "V4"),
    ("표본은 2일간 둔다.", "8일", None),
])
def test_22_32_coherence(monkeypatch, before, after, rule):
    origin, text, context = sentence(before)
    start = text.index("2일")
    edit = examrules.Edit("value", (start, start + 2), "2일", after)

    def rejected():
        return examrules.cohere_rule(edit, origin, text, context, "cand")

    if rule:
        assert rejected() == rule
        monkeypatch.setattr(examrules, "EX_COHERE_V1", {})
        assert not rejected()
    else:
        assert not rejected()


def test_22_32_modal_bytes():
    args = sentence("표본 담당자는 종이 조각을 보관할 수 있다.")
    for _ in range(2):
        edit = examrules.edit_modal(*args, seed=1)
        start, end = edit.at
        result = args[1][:start] + edit.to + args[1][end:]
        assert result.encode() == "표본 담당자는 종이 조각을 보관하여야 한다.".encode()


def test_22_32_no_reviews():
    review, findings, _ = examgate.gate(None, None, None, "law", ["modal"], 80, .05)
    assert not findings
    assert review.status == "pending"
    assert not review.adopted and not review.failed


@pytest.mark.parametrize("kind,text,old,new,stage,expected", [
    ("agent", "검사는 검사에게 표본을 보낸다.", "검사는", "검찰총장은", "cand", "C1"),
    ("agent", "검사는 검찰총장에게 표본을 보낸다.", "검사는", "검찰총장은", "cand", "C2"),
    ("agent", "검사는 표본을 보낸다.", "검사는", "판사는", "cand", "A1"),
    ("agent", "검사는 사법경찰관에게 표본을 보낸다.", "검사는", "사법경찰리는", "cand", "A2"),
    ("agent", "사법경찰관은 경찰서에서 표본을 보낸다.", "사법경찰관은", "검사는", "cand", "A3"),
    ("agent", "소년부 판사는 표본을 보낸다.", "판사는", "법원은", "site", "A4"),
    ("neg_drop", "표본을 지울 수 없으며 자료를 버릴 수 없다.", "버릴 수 없다", "버릴 수 있다", "cand", "N1"),
    ("penalty_swap", "벌금 또는 징역에 처한다.", "징역", "금고", "site", "P0"),
    ("penalty_swap", "징역과 별도로 벌금에 처한다.", "벌금", "징역", "cand", "P1"),
    ("antonym", "표본을 목록에 포함한다.", "포함", "제외", "cand", "T1"),
    ("neg_drop", "표본을 정당한 사유 없이 지울 수 없다.", "지울 수 없다", "지울 수 있다", "cand", ("N1", "N2")),  # 조율자 정정: 「정당한 사유 없이」는 N1 부정 표지(없)·N2 틀 둘 다 걸림 — 번호 우선순위는 계약 질문(표 차례면 N1)
    ("penalty_swap", "표본에는 벌금에 처한다.", "벌금", "무기징역", "cand", "P2"),
    ("penalty_swap", "표본에는 1년 이하의 징역에 처한다.", "1년 이하의 징역", "5년 이하의 징역", "cand", "P3"),
    ("penalty_swap", "표본에는 벌금에 처한다.", "벌금", "1년 이하의 징역", "cand", "P4"),
])
def test_22_32_rule_number(kind, text, old, new, stage, expected, monkeypatch):
    origin, _, context = sentence(text)
    start = text.index(old)
    edit = examrules.Edit(kind, (start, start + len(old)), old, new)
    got = examrules.cohere_rule(edit, origin, text, context, stage)
    assert got in (expected if isinstance(expected, tuple) else (expected,))
    monkeypatch.setattr(examrules, "EX_COHERE_V1", {})
    assert not examrules.cohere_rule(edit, origin, text, context, stage)


def modal_item():
    options = []
    for i in range(4):
        origin, text, context = sentence(f"표본 {i} 담당자는 종이 조각을 보관할 수 있다.")
        sent = examrules.Sent(origin, text, "law", "합성", "합성", "합성법", "제1조")
        edit = examrules.edit_modal(origin, text, context, 1) if i == 0 else None
        shown = text.replace(edit.frm, edit.to) if edit else text
        options.append(examgate.E.Opt(sent, edit, shown))
    item = examgate.E.Item("합성", "law", "neg", "합성", "합성", "law", options, 0)
    return item


def test_22_32_postcheck_recounts_truth():
    row = examgate.E.record(modal_item(), 1)
    assert not any(examcmd.options_problems([row]).values())
    row["meta"]["exam"]["options"][1]["truth"] = False
    assert examcmd.options_problems([row])["exam.key_consistent"]


def test_22_32_scalar_equivalence():
    scalar = examgate.limits_of(.05)
    from pmodel_trainset.params import ExamUpper
    assert scalar == examgate.limits_of(ExamUpper(answer=.05, easy=.05))
    assert scalar != examgate.limits_of(ExamUpper(answer=.05, easy=.20))


def test_22_32_golden_sheet_and_item():
    expected = [
        "c107660e1b96a6185d5ccd85686b2c4168625d7f53d0f55ca7a99c0ff115c278",
        "7c657ac719ee03c5c94eb35889bfe54fff45e1e09df12f3667d27f7be7b46d65",
    ]
    for _ in range(2):
        item = modal_item()
        rows, _ = examgate.rows_of([("modal", item)], 1)
        payloads = [examgate.E.record(item, 1)["messages"], rows]
        encoded = [json.dumps(value, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":")).encode() for value in payloads]
        assert [hashlib.sha256(value).hexdigest() for value in encoded] == expected


def test_22_32_same_false_edits():
    edits = [examrules.Edit("value", (0, 2), old, "3일") for old in ("1일", "2일", "4일")]
    assert examrules.item_cohere_reason("pos", edits)
    edits[-1] = examrules.Edit("value", (0, 2), "4일", "5일")
    assert not examrules.item_cohere_reason("pos", edits)


@pytest.mark.parametrize("values", [
    {"easy": .20}, {"answer": .05}, {"answer": .05, "easy": .20, "extra": 0},
    {"answer": -.01, "easy": .20}, {"answer": .05, "easy": 1.01},
])
def test_22_32_invalid_thresholds(values):
    from pydantic import ValidationError
    from pmodel_trainset.params import ExamUpper

    with pytest.raises(ValidationError):
        ExamUpper(**values)


def test_22_32_antonym_exhausted(monkeypatch):
    args = sentence("표본을 자료에 포함한다.")
    assert examrules.edit_antonym(*args, 1) == "edit_incoherent"
    monkeypatch.setattr(examrules, "EX_COHERE_V1", {})
    old = examrules.edit_antonym(*args, 1)
    assert (old.frm, old.to) == ("포함", "제외")


def test_22_32_other_clause():
    from dataclasses import replace

    origin, text, context = sentence("담당자는 표본을 허용한다.")
    assert examrules.edit_antonym(origin, text, context, 1).to == "금지"
    other_clause = text.replace("허용", "금지")
    # 조율자 정정: C3 대조 풀은 정규화 글(unit_lines 와 같이 nz)
    context = replace(context, unit_pool=frozenset([examrules.nz(other_clause)]))
    assert examrules.edit_antonym(origin, text, context, 1) == "edit_incoherent"
