"""§20.12 지움 판정과 산출 재검사. 문장은 모두 이 시험에서 지었다."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from pmodel_examgen import calib, checks, egchk, egreq, egrules


ANCHOR = "모임은 붓과 종이를 보관한다."


def write_result(anchor, statement):
    ctx = SimpleNamespace(unit=SimpleNamespace(text=anchor), state=SimpleNamespace(memo={}))
    return egchk.chk_no_delete(ctx, SimpleNamespace(text=statement), {})


@pytest.mark.parametrize(("anchor", "statement", "passed"), [
    (ANCHOR, "모임은 종이를 보관한다.", False),
    (ANCHOR, "모임은 붓과 흰 종이를 보관한다.", True),
    (ANCHOR, "모임은 붓과 모자를 보관한다.", True),
    ("모임은 1천500만원을 적었다.", "모임은 1천만원을 적었다.", True),
    ("모임은 30일 동안 쉰다.", "모임은 3일 동안 쉰다.", True),
])
def test_write_verdict(anchor, statement, passed):
    result = write_result(anchor, statement)
    assert result.check == "eg.no_delete"
    assert result.passed is passed
    if not passed:
        assert result.detail and all(egreq.FIX[result.check])


def test_request_digest():
    pack = checks._pack()
    assert pack.version == "6"
    assert pack.request_digest == "b91e6f2be9165e29b58b34d05debf8d60b18f3c6ab863a1e16f49ab7516f7538"
    prompts = {cell: pack.prompt_id(cell) for cell in ("gen.assess", "judge")}
    assert calib.fix_round(prompts) == 2


@pytest.mark.parametrize(("version", "expected"), [("5", False), ("6", True), ("7", True)])
def test_recheck_before_anchor_lookup(tmp_path, monkeypatch, version, expected):
    record = {
        "id": "모형", "statement": "모임은 종이를 보관한다.",
        "anchor": dict(key="없는닻", doc_id="문서", start=0, end=len(ANCHOR), text=ANCHOR),
        "meta": dict(source="law", source_doc_id="문서", unit_key="단위", topic_key="주제",
                     subject="모형", split="train", exposure_key="문서"),
        "edit": {"kind": "gen", "gen_kind": "agent", "at": [0, 1], "from": "가", "to": "나"},
        "judges": {"assess": {}, "judge": {}, "vet": None},
        "gen": dict(unit_id="단위", unit_key="단위", chunk_sha256="0"*64, use="sft",
                    pack={"version": version}, generator={}, attempts=1, flags=[]),
    }
    monkeypatch.setattr(checks, "Inputs", MagicMock())
    monkeypatch.setattr(checks, "read_records", lambda *args: [record])
    findings = checks.post_out(tmp_path, tmp_path, checks.ExamgenParams())
    items = {(f.item, f.error) for f in findings}
    assert ("egf.anchor_text", "postcheck_failed") in items
    assert (("eg.no_delete", "postcheck_failed") in items) is expected


def test_disabled_write_rule(monkeypatch):
    statement = "모임은 종이를 보관한다."
    assert write_result(ANCHOR, statement).passed is False
    monkeypatch.setattr(egrules, "deletion_only", lambda difference: None)
    assert write_result(ANCHOR, statement).passed is True
