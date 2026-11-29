"""§22.32 독립 계약 시험. 모든 문장과 판정은 여기에서 생성한다."""

import hashlib
import json

import pytest
import zstandard

from pmodel_trainset import examcmd, examgate, examrules


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def judgment(row_id, judge, code=""):
    return dict(row_id=row_id, judge=judge, model="합성-" + judge, solved="A",
                verdict="결함" if code else "통과", defects=code,
                basis="합성 근거" if code else "", judged_at="2026-01-01T00:00:00Z",
                prompt_sha256="0" * 64)


def shard(root, name, records):
    directory = root / name
    directory.mkdir(exist_ok=True)
    (directory / "shard_000.jsonl.zst").write_bytes(
        zstandard.compress(b"".join(encoded(row) + b"\n" for row in records))
    )


def review(root, groups, *, change=None, limits=None):
    rules = {"edit": "ex-edit-6", "item": "ex-item-5", "true": "ex-true-5", "resp": "ex-resp-1"}
    rows, keys, votes = [], [], []
    for kind, size in groups.items():
        for index in range(size):
            row_id = "row:" + hashlib.sha256(f"{kind}/{index}".encode()).hexdigest()[:20]
            rows.append(dict(row_id=row_id, question="색표를 고르시오.", options=list("청홍녹황")))
            keys.append(dict(row_id=row_id, item_id=f"{kind}/{index}", kind=kind, source="law",
                             key="A", rules=rules))
            for judge in ("갑", "을"):
                vote = judgment(row_id, judge)
                if change:
                    vote.update(change(kind, index, judge))
                votes.append(vote)
    shard(root, "rows", rows)
    shard(root, "key", keys)
    (root / "sheet.json").write_bytes(encoded(dict(frame="exam_item", source="law")))
    filled = root / "filled.jsonl"
    filled.write_bytes(b"".join(encoded(v) + b"\n" for v in votes))
    sheet = examgate.F.Input("exam_review", "합성", "1" * 64, root, {})
    result, findings, _ = examgate.gate(
        str(filled), hashlib.sha256(filled.read_bytes()).hexdigest(), sheet, "law",
        list(groups), 80, limits if limits is not None else {"answer": .05, "easy": .20},
        rules=rules, answer_unit="sheet", easy_unit="shape", deferred=["agent", "penalty_swap"],
    )
    return result, findings


@pytest.mark.parametrize("code,category", [(c, "정답결함") for c in "가나다라사"] +
                         [(c, "쉬움결함") for c in "마바"] + [("", "")])
def test_2232_parse_optional_class(code, category):
    vote = judgment("row:" + "1" * 20, "갑", code)
    for record in (vote, dict(vote, defect_class=category)):
        rows, errors = examgate.parse(encoded(record).decode())
        assert errors == []
        assert len(rows) == 1


@pytest.mark.parametrize("code,category", [("바", "정답결함"), ("아", "쉬움결함")])
def test_2232_gate_recomputes_class(tmp_path, code, category):
    def forged(kind, index, judge):
        return dict(verdict="결함", defects=code, basis="합성 근거", defect_class=category)

    _, findings = review(tmp_path, {"value": 1}, change=forged)
    assert [finding.error for finding in findings] == ["review_mismatch"]
    assert ("defect_class" if code == "바" else code) in findings[0].message


def test_2232_sheet_answer_shape_easy_and_deferral(tmp_path):
    def classify(kind, index, judge):
        if kind == "modal" and index == 0:
            code = "사"
        elif kind in ("value", "antonym") and index < (8 if kind == "value" else 9):
            code = "바" if judge == "갑" or index == 0 else ""
        else:
            code = ""
        return dict(verdict="결함" if code else "통과", defects=code,
                    basis="합성 근거" if code else "", solved="B" if index == 10 else "A")

    groups = dict(modal=80, value=80, antonym=80, agent=1, penalty_swap=1, neg_drop=79)
    result, findings = review(tmp_path, groups, change=classify)
    assert findings == []
    assert result.adopted == {"value", "modal"}
    assert result.failed == {"antonym", "neg_drop"}
    counts = result.info["by_kind"]
    assert counts["value"]["easy"] == 8
    assert counts["antonym"]["failed_on"] == ["easy"]
    assert counts["neg_drop"]["failed_on"] == ["rows"]
    for kind in ("agent", "penalty_swap"):
        assert counts[kind]["deferred"] is True
    for stats in counts.values():
        assert stats["upper_answer"] == pytest.approx(0.01743236, abs=0.000001)
    assert result.info["solve_mismatch"]["same_wrong"] == 4


def test_2232_scalar_limit(tmp_path):
    def one_easy(kind, index, judge):
        return dict(verdict="결함", defects="마", basis="합성 근거") if index == 0 else {}

    for limit in (.05, {"answer": .05, "easy": .05}):
        result, findings = review(tmp_path, {"value": 80}, change=one_easy, limits=limit)
        assert findings == []
        assert result.info["by_kind"]["value"]["failed_on"] == ["easy"]


def edit_inputs(sentence):
    origin = examrules.Origin("합성", "모의조", 0, len(sentence))
    return origin, sentence, examrules.EditCtx(sentence, "law", frozenset(), ""), 1


def assert_incoherent(method, sentence):
    assert method(*edit_inputs(sentence)) == "edit_incoherent"


@pytest.mark.parametrize("method,sentence", [
    ("edit_antonym", "가상 명부에서 색표를 제외한다."),
    ("edit_neg_drop", "기한이 지나면 색표를 교환할 수 없다."),
])
def test_2232_disabled_rule_exposes_edit(monkeypatch, method, sentence):
    transform = getattr(examrules, method)
    assert_incoherent(transform, sentence)
    with monkeypatch.context() as patch:
        patch.setattr(examrules, "EX_COHERE_V1", {})
        assert isinstance(transform(*edit_inputs(sentence)), examrules.Edit)
        with pytest.raises(AssertionError):
            assert_incoherent(transform, sentence)


def modal_item():
    options = []
    for index in range(4):
        sentence = f"기록 담당자는 색표{index}를 보관할 수 있다."
        origin, _, context, seed = edit_inputs(sentence)
        edit = examrules.edit_modal(origin, sentence, context, seed) if index == 0 else None
        text = sentence.replace(edit.frm, edit.to) if edit else sentence
        source = examrules.Sent(origin, sentence, "norm", "합성", "합성", "합성", "모의조")
        options.append(examgate.E.Opt(source, edit, text))
    return examgate.E.Item("fake", "law", "neg", "합성", "합성", "norm", options, 0)


def test_2232_modal_sheet_bytes():
    golden = ('{"row_id":"row:2e33f845ef04764c9810","question":"합성에 관한 설명으로 옳지 않은 것은?",'
              '"options":["기록 담당자는 색표0를 보관하여야 한다.","기록 담당자는 색표1를 보관할 수 있다.",'
              '"기록 담당자는 색표2를 보관할 수 있다.","기록 담당자는 색표3를 보관할 수 있다."]}').encode()
    for _ in range(2):
        rows, _ = examgate.rows_of([("modal", modal_item())], 1)
        assert encoded(rows[0]) == golden


def test_2232_postcheck_reads_changed_answer(tmp_path):
    path = tmp_path / "record.json"
    record = examgate.E.record(modal_item(), 1)
    path.write_bytes(encoded(record))

    def check():
        return examcmd.options_problems([json.loads(path.read_bytes())])

    assert not any(check().values())
    answer = record["messages"][-1]
    assert answer["content"].endswith("답: A")
    answer["content"] = answer["content"][:-1] + "B"
    path.write_bytes(encoded(record))
    assert check()["response.answer_line_gold"]


@pytest.mark.parametrize("rule,kind,text,old,new", [
    ("C1", "antonym", "색표를 허용하고 덧표도 허용한다.", "허용", "금지"),
    ("C2", "agent", "검사는 법원에 색표를 보낸다.", "검사", "법원"),
    ("V1", "value", "색표를 2일 이상 5일 이하 보관한다.", "2일", "6일"),
    ("V4", "value", "색표를 2일 보관한다.", "2일", "9일"),
    ("P2", "penalty_swap", "색표를 지우면 벌금에 처한다.", "벌금", "무기징역"),
    ("P3", "penalty_swap", "색표를 지우면 1년 이하의 징역에 처한다.",
     "1년 이하의 징역", "5년 이하의 징역"),
    ("P4", "penalty_swap", "색표를 지우면 벌금에 처한다.", "벌금", "1년 이하의 징역"),
    ("A1", "agent", "검사는 색표를 보낸다.", "검사", "판사"),
    ("A2", "agent", "경찰서장은 경찰청장에게 색표를 보낸다.", "경찰서장", "대통령"),
    ("A3", "agent", "사법경찰관은 경찰서에 색표를 보낸다.", "사법경찰관", "검사"),
    ("T1", "antonym", "명부에서 색표를 제외한다.", "제외", "포함"),
    ("N1", "neg_drop", "색표를 받지 아니하며 덧표를 교환할 수 없다.", "없다", "있다"),
    ("P1", "penalty_swap", "색표에 벌금을 정하고 덧표에는 구류에 처한다.", "구류", "벌금"),
    ("N2", "neg_drop", "기한이 지나면 색표를 교환할 수 없다.", "없다", "있다"),
])
def test_2232_coherence_rule(rule, kind, text, old, new):
    origin, _, context, _ = edit_inputs(text)
    start = text.index(old)
    edit = examrules.Edit(kind, (start, start + len(old)), old, new)
    assert examrules.cohere_rule(edit, origin, text, context, "cand") == rule


def test_2232_no_file_pending():
    result, findings, _ = examgate.gate(None, None, None, "law", ["value"], 80, .05)
    assert findings == []
    assert result.status == "pending"
    assert not result.adopted and not result.failed


def test_2232_cohere_measure():
    sentence = "가상 명부에서 색표를 제외한다."
    origin, _, context, seed = edit_inputs(sentence)
    counts = {}
    edits, drops = examrules.sentence_edits(origin, sentence, "norm", context, seed, cohere=counts)
    assert all(edit.kind != "antonym" for edit in edits)
    assert drops["antonym"] == "edit_incoherent"
    assert counts["antonym"]["T1"] == 1


def test_2232_answer_failure_applies_to_other_shape(tmp_path):
    def classify(kind, index, judge):
        if kind == "value" and index < 4:
            return dict(verdict="결함", defects="사", basis="합성 근거")
        return {}

    result, findings = review(tmp_path, {"value": 80, "modal": 80}, change=classify)
    assert findings == []
    assert result.failed == {"modal", "value"}
    for stats in result.info["by_kind"].values():
        assert stats["failed_on"] == ["answer"]


def test_2232_modal_message_bytes():
    expected = "d730624cc154327b8701bd80adab21bf5662edd1664b0f329f2182b46a8c43a6"
    for _ in range(2):
        record = examgate.E.record(modal_item(), 1)
        assert hashlib.sha256(encoded(record["messages"])).hexdigest() == expected


def test_2232_allowed_antonym():
    edit = examrules.edit_antonym(*edit_inputs("색표를 금지한다."))
    assert (edit.frm, edit.to) == ("금지", "허용")


@pytest.mark.parametrize("rule,kind,text,old,new", [
    ("A4", "agent", "가상위원회 판사는 색표를 보낸다.", "판사", "법원"),
    ("P0", "penalty_swap", "색표를 지우면 구류 또는 벌금에 처한다.", "벌금", "과료"),
])
def test_2232_site_rule(rule, kind, text, old, new):
    origin, _, context, _ = edit_inputs(text)
    start = text.index(old)
    edit = examrules.Edit(kind, (start, start + len(old)), old, new)
    assert examrules.cohere_rule(edit, origin, text, context, "site") == rule


def test_2232_sheet_postcheck_recounts_rows(tmp_path):
    rows, keys = examgate.rows_of([("modal", modal_item())], 1)
    shard(tmp_path, "rows", rows)
    shard(tmp_path, "key", keys)
    header = dict(stage="trainset.sheet", seed=1, frame="exam_item", model=None,
                  counts=dict(accepted=1, rejected_c1=0, rejected_c2=0, corrupted=0))
    (tmp_path / "sheet.json").write_bytes(encoded(header))
    form = tmp_path / "form"
    form.mkdir()
    (form / "judgments.jsonl").write_text(examgate.agent_template([rows[0]["row_id"]]))
    (form / "judgments.tsv").write_text(examgate.human_template(rows, keys))
    assert examgate.sheet_fields(tmp_path) == []
    shard(tmp_path, "rows", [])
    errors = examgate.sheet_fields(tmp_path)
    assert any("counts" in error for error in errors)
    assert any("row_id" in error for error in errors)


def test_2232_repeated_item_cue():
    edits = [examrules.Edit("value", (0, 2), old, "3일") for old in ("2일", "4일", "5일")]
    assert examrules.item_cohere_reason("pos", edits)
    edits[-1] = examrules.Edit("value", (0, 2), "5일", "4일")
    assert not examrules.item_cohere_reason("pos", edits)


def test_2232_other_unit_matches():
    text = "명부에 색표를 허용한다."
    origin, _, _, _ = edit_inputs(text)
    changed = text.replace("허용", "금지")
    # 조율자 정정: C3 대조 풀은 정규화 글(unit_lines 와 같이 nz)
    context = examrules.EditCtx(text, "law", frozenset(), "", unit_pool=frozenset({examrules.nz(changed)}))
    start = text.index("허용")
    edit = examrules.Edit("antonym", (start, start + 2), "허용", "금지")
    assert examrules.cohere_rule(edit, origin, text, context, "cand") == "C3"


def test_2232_limit_keys_and_range():
    from pydantic import ValidationError
    from pmodel_trainset.params import ExamParams

    ref = dict(ref="합성", path="<output>/fake", content_id="merkle:sha256:" + "0" * 64)
    params = {key: ref for key in ("clean", "marks", "registry", "registry_final", "blocklist", "near_index")}
    params.update(police_statute_ids_path="fake", police_statute_ids_sha256="0" * 64,
                  share_tags_known=[], review_sample_n=80, near_dup={})
    for valid in (.05, {"answer": 0, "easy": 1}):
        ExamParams.model_validate(dict(params, review_max_upper=valid))
    for invalid in ({"answer": .05}, {"easy": .20}, {"answer": .05, "easy": .20, "extra": 0},
                    {"answer": -.01, "easy": .20}, {"answer": .05, "easy": 1.01}):
        with pytest.raises(ValidationError) as error:
            ExamParams.model_validate(dict(params, review_max_upper=invalid))
        assert all(issue["loc"][0] == "review_max_upper" for issue in error.value.errors())


def test_2232_pool_content_id(tmp_path, monkeypatch):
    from pmodel_core.manifest import content_files, content_id
    from pmodel_trainset import exampool

    candidates, contexts, documents = [], {}, []
    for index, color in enumerate("청홍녹황백"):
        doc_id = f"fake-{index}"
        sentence = f"기록 담당자는 {color}색 표지를 가상 서랍에 넣어 보관한다."
        origin = examrules.Origin(doc_id, "모의조", 0, len(sentence))
        candidates.append(exampool.PoolCand(origin, sentence, "norm", "합성", "합성", "가상법",
                                            "모의조", "형사법", "합성", doc_id))
        contexts[doc_id] = examrules.EditCtx(sentence, "합성", frozenset(), "", doc_text=sentence)
        documents.append({"id": doc_id, "source": "law"})
    material = exampool.Material("norm", candidates, {"합성": [(c.origin.doc_id, c.text) for c in candidates]},
                                 contexts, examgate.E.ExamBuilt())
    inputs = examgate.E.ExamIn(documents, [], {}, {}, frozenset())
    monkeypatch.setattr(exampool, "material", lambda *args, **kwargs: material)
    pool = exampool.build(inputs, None, seed=1, limit=None, input_is_sample=False,
                          subjects=None, in_force_on=None)
    assert len(pool.records) == 5
    shard(tmp_path, "pool", pool.records)
    assert len(content_files(tmp_path)) == 1
    # EG-fix(D2-0809): 풀 규칙 판 ex-pool-2 — 다섯 문장 모두 남고(거름 밖) 레코드 rules.pool 판만 바뀜
    assert content_id(tmp_path) == "merkle:sha256:7f1fa7fbce42674e4060dba3f7ffa7e47361b804a44d2611f9998424ec1aae54"


@pytest.mark.parametrize("kind,old,new,expected", [
    ("conj", "또는", "그리고", "52ab6b807c31ac707d9605d9bd1a90dd014ab9dfeddfdfe354a38cb1e9fcd099"),
    ("charge", "가상죄", "모의죄", "d585b40e78578fa15a49e84536cba83ac36e11a3ba974020d52f2a3f920d8def"),
])
def test_2232_other_item_bytes(kind, old, new, expected):
    options = []
    family, source = ("case", "precedent") if kind == "charge" else ("norm", "law")
    for index, color in enumerate("청홍녹황"):
        sentence = (f"{color}색 표지의 이름은 가상죄로 기록한다." if kind == "charge"
                    else f"{color}색 표지 또는 색표를 기록한다.")
        origin = examrules.Origin("합성", "모의조", 0, len(sentence))
        sent = examrules.Sent(origin, sentence, family, "합성", "합성", "가상법", "모의조")
        start = sentence.index(old)
        edit = examrules.Edit(kind, (start, start + len(old)), old, new) if index == 0 else None
        options.append(examgate.E.Opt(sent, edit, sentence.replace(old, new) if edit else sentence))
    item = examgate.E.Item("fake", source, "neg", "합성", "합성", family, options, 0)
    actual = examgate.E.record(item, 1)["messages"]
    assert hashlib.sha256(encoded(actual)).hexdigest() == expected


@pytest.mark.parametrize("kind,text,old,new", [
    ("value", "색표를 1년 이상 10년 이하 보관한다.", "10년", "5년"),
    ("agent", "경찰서장은 색표를 보낸다.", "경찰서장", "시·도경찰청장"),
    ("value", "색표를 2일 보관한다.", "2일", "8일"),
])
def test_2232_coherent_candidate(kind, text, old, new):
    origin, _, context, _ = edit_inputs(text)
    start = text.index(old)
    edit = examrules.Edit(kind, (start, start + len(old)), old, new)
    assert not examrules.cohere_rule(edit, origin, text, context, "cand")


def test_2232_mixed_class_and_required_basis():
    vote = judgment("row:" + "1" * 20, "갑", "사,바")
    vote["defect_class"] = "정답결함+쉬움결함"
    rows, errors = examgate.parse(encoded(vote).decode())
    assert len(rows) == 1 and errors == []
    vote["basis"] = ""
    _, errors = examgate.parse(encoded(vote).decode())
    assert any("basis" in error for error in errors)
