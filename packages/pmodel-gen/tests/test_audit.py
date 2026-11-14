# SPDX-License-Identifier: Apache-2.0
"""개발 묶음 반입 `audit_import`(엔진 설계 §E9.10 (가)) 의 순수 부분 — 파일 이름 꼴·파일 고정(GE63)·라벨 꼴 결함 대응·타입 checks 넷의 음성 대조.
명령 끝까지(도구 시트 꼴·원본 장부 잇기)는 두 도구 시험 `test_audit_import.py` 가 본다."""

from __future__ import annotations

from pmodel_gen import audit as AU
from pmodel_gen.canon import sha_hex


def _round(tmp_path, name="audit9"):
    d = tmp_path / name
    d.mkdir()
    (d / "sheet.jsonl").write_text('{"id": "Q1"}\n', encoding="utf-8")
    (d / "key.jsonl").write_text('{"id": "Q1"}\n', encoding="utf-8")
    (d / "labels_A.jsonl").write_text('{"id": "Q1", "strict": "ok"}\n', encoding="utf-8")
    hidden = d / ".claude" / "agent-memory"
    hidden.mkdir(parents=True)
    (hidden / "x.md").write_text("감사 중 생긴 기록", encoding="utf-8")
    (d / ".DS_Store").write_text("x", encoding="utf-8")
    return d


def test_file_name_forms_and_hidden_entries_are_not_read(tmp_path):
    d = _round(tmp_path)
    for n in ("sheet_rp.jsonl", "sheet2.jsonl", "key_qa.jsonl", "labels_qa_B.jsonl"):
        (d / n).write_text("", encoding="utf-8")
    (d / "notes.txt").write_text("", encoding="utf-8")
    got, bad = AU.classify(d)
    assert bad == ["notes.txt"], "꼴 밖 파일만 지적(숨은 항목·하위 폴더는 읽지 않음)"
    assert sorted((p.name, s) for s, p in got["sheet"]) == [
        ("sheet.jsonl", None),
        ("sheet2.jsonl", None),
        ("sheet_rp.jsonl", "rp"),
    ]
    assert [(s, p.name) for s, p in got["labels"]] == [
        (None, "labels_A.jsonl"),
        ("qa", "labels_qa_B.jsonl"),
    ]
    assert AU._mine(got["sheet"], "rp") == [d / "sheet_rp.jsonl"], (
        "몫 표지가 있으면 이 도구 표지 것만"
    )
    assert [p.name for p in AU.round_files(d)] == sorted(
        x
        for x in (
            "sheet.jsonl",
            "key.jsonl",
            "labels_A.jsonl",
            "sheet_rp.jsonl",
            "sheet2.jsonl",
            "key_qa.jsonl",
            "labels_qa_B.jsonl",
            "notes.txt",
        )
    )


def test_pins_negative_controls(tmp_path):
    """GE63 — 비면 목록을 내고, 한 바이트 바뀜·목록 밖 파일·목록의 파일 없음을 모두 잡는다. 숨은 항목은 목록에 들지 않는다."""
    d = _round(tmp_path)
    pins = AU.computed_pins(tmp_path, ["audit9"])
    assert set(pins["audit9"]) == {"sheet.jsonl", "key.jsonl", "labels_A.jsonl"}
    assert AU.pins_problems(tmp_path, ["audit9"], pins) == []
    assert AU.pins_problems(tmp_path, ["audit9"], None) == ["고정 목록(audit_pins)이 비어 있습니다"]
    msg = AU.pins_message(tmp_path, ["audit9"], ["x"])
    assert '"labels_A.jsonl":"' + pins["audit9"]["labels_A.jsonl"] in msg, (
        "메시지의 목록을 그대로 옮겨 적을 수 있음"
    )
    # 한 바이트 바꿈 → 고정 sha 앞 12 → 지금 sha 앞 12
    (d / "sheet.jsonl").write_text('{"id": "Q2"}\n', encoding="utf-8")
    bad = AU.pins_problems(tmp_path, ["audit9"], pins)
    assert bad == [
        f"audit9/sheet.jsonl: 고정 {pins['audit9']['sheet.jsonl'][:12]} → 지금 {AU.file_sha(d / 'sheet.jsonl')[:12]}"
    ]
    (d / "labels_B.jsonl").write_text("", encoding="utf-8")
    (d / "key.jsonl").unlink()
    bad = AU.pins_problems(tmp_path, ["audit9"], pins)
    assert (
        "audit9: 목록 밖 파일 labels_B.jsonl" in bad
        and "audit9/key.jsonl: 고정 목록의 파일이 없음" in bad
    )
    assert AU.pins_problems(tmp_path, ["audit9"], {"audit10": {}}) == [
        "audit9: 고정 목록에 판이 없음"
    ]


def test_scheme_defect_rules():
    assert AU._defect("rp-v2", "fail") is True and AU._defect("rp-v2", "ok") is False
    assert AU._defect("rp-v1", "fail") is True and AU._defect("rp-v1", "pass") is False
    assert AU._defect("rp-v1b", "defective") is True and AU._defect("rp-v1b", "acceptable") is False
    assert AU._defect("qa-v2", "fail") is True and AU._defect("qa-v2", "ok") is False
    assert AU._defect("qa-v1", "fail") is None, (
        "옛 기준 qa-v1 은 판정 비교에 쓰지 않음(defect null)"
    )
    assert (
        AU.parse_list("['a', 'b']") == ["a", "b"]
        and AU.parse_list("None") == []
        and AU.parse_list(["x"]) == ["x"]
    )


def _row(rid="audit9:Q1", text="질문", src="원문", **over):
    r = {
        "row_id": rid,
        "round": rid.split(":")[0],
        "sheet_id": rid.split(":")[1],
        "unit_id": "u1",
        "layer": "judge_pass",
        "gen_model": "g",
        "judge_model": "j",
        "text": text,
        "text_sha256": sha_hex(text),
        "judge_input_sha256": None,
        "source_text": src,
        "source_sha256": sha_hex(src),
        "chunk_id": "c#k33f8de93-00001",
        "stratum": "law",
        "origin": {"content_id": "cid", "unit_id": "u1", "attempt": 0, "matched": True},
        "request": {"slot": {}},
        "buildable": True,
    }
    r.update(over)
    return r


def _label(rid="audit9:Q1", rev="A", defect=True):
    return {
        "row_id": rid,
        "round": rid.split(":")[0],
        "scheme": "qa-v2",
        "reviewer": rev,
        "defect": defect,
        "raw_label": "fail" if defect else "ok",
        "reasons": [],
        "soft": [],
        "note": "",
    }


def _head(rows):
    return {
        "tool": "qagen",
        "purpose": "dev",
        "rounds": [
            {
                "round": "audit9",
                "scheme": "qa-v2",
                "reviewers": ["A", "B"],
                "n_rows": len(rows),
                "layers": {"judge_pass": len(rows)},
                "arms": {},
                "chunk_set": "k33f8de93",
                "sampling": {"method": "unknown", "by": None, "strata": {}},
                "origin": [],
                "files": [],
            }
        ],
        "schemes": dict(AU.SCHEMES),
        "superseded": [],
        "counts": {"rows": len(rows), "buildable": len(rows), "unbuildable": {}},
    }


def test_type_checks_pass_then_negative_controls():
    rows = [_row(), _row("audit9:Q2", text="둘째")]
    labels = [_label(), _label(rev="B"), _label("audit9:Q2", defect=False)]
    head = _head(rows)
    assert AU.fields_problems(head, rows, labels) == []
    assert AU.labels_join_problems(rows, labels) == []
    assert AU.text_sha_problems(rows) == []
    ledgers = {"cid": {"u1": {"attempts": [{"attempt": 0, "text_sha256": sha_hex("질문")}]}}}
    assert AU.origin_problems(rows[:1], ledgers) == []
    # devaudit.labels_join — 행 하나를 지우면(= 라벨 id 가 행에 없음) 실패
    assert AU.labels_join_problems(rows[1:], labels) == [
        "라벨의 row_id audit9:Q1 가 행에 없음",
        "라벨의 row_id audit9:Q1 가 행에 없음",
    ]
    assert "감사자 A 라벨이 2줄" in AU.labels_join_problems(rows, [*labels, _label()])[0]
    # devaudit.text_sha — 글을 바꾸면 실패
    assert AU.text_sha_problems([{**rows[0], "text": "질문!"}]) == [
        "행 audit9:Q1: text_sha256 이 글과 다름"
    ]
    # devaudit.fields — buildable 인데 request 없음 · n_rows 합 · 어휘 밖 층위
    assert (
        "buildable 인데 request 가 없음"
        in AU.fields_problems(head, [{**rows[0], "request": None}, rows[1]], labels)[0]
    )
    assert any("n_rows 합" in x for x in AU.fields_problems(head, rows[:1], labels))
    assert any(
        "어휘 밖" in x
        for x in AU.fields_problems(head, [{**rows[0], "layer": "x"}, rows[1]], labels)
    )
    # devaudit.origin_matches — 장부 시도 글 sha 와 matched 가 어긋나면 실패
    bad = {"cid": {"u1": {"attempts": [{"attempt": 0, "text_sha256": "다른 sha"}]}}}
    assert AU.origin_problems(rows[:1], bad) == [
        "행 audit9:Q1: 시도 글 sha 대조가 matched True 와 다름"
    ]
    assert AU.origin_problems(rows[:1], {}) and "입력에 없음" in AU.origin_problems(rows[:1], {})[0]
    assert AU.origin_problems([{**rows[0], "origin": {"content_id": "cid"}}], None) == [
        "행 audit9:Q1: origin 에 장부 위치(unit_id·attempt)가 없음"
    ]


def test_judge_compare_rows_counts_two_reviewer_judge_layers_only():
    rows = [
        _row(),
        _row("audit9:Q2", layer="c1_fail"),
        _row("audit9:Q3", buildable=False, unbuildable_reason="self_judged"),
        _row("audit9:Q4"),
    ]
    labels = [
        _label(),
        _label(rev="B"),
        _label("audit9:Q2"),
        _label("audit9:Q2", rev="B"),
        _label("audit9:Q3"),
        _label("audit9:Q3", rev="B"),
        _label("audit9:Q4"),  # 감사자 하나
        {**_label("audit9:Q4", rev="B"), "defect": None},  # qa-v1 꼴 — 세지 않음
    ]
    assert AU.judge_compare_rows(rows, labels) == {"labelled": 2, "buildable": 1}
