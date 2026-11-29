# SPDX-License-Identifier: Apache-2.0
"""§20.12 쓰기 응답과 저장된 보기를 각각 바꿔 지움 금지를 검증한다."""

import eg_testlib as L
import pytest
from pmodel_examgen import checks
from test_eg2b import _rewrite_records
from test_ej1_generate_contract import fake_run
from test_ej3_accept_contract import exercise, match_inventory


@pytest.mark.parametrize("old,new,blocked", [
    ("백색과 청색", "백색", True), ("백색", "백색과 청색", False),
    ("백색", "녹색", False), ("1500만원", "1만원", False), ("30일간", "간", False),
])
def test_2012_write(tmp_path, monkeypatch, old, new, blocked):
    prefix = "기록 담당자는 해마다 보관 자료의 색상을 확인하고 정리 기간이 지나기 전에 "
    suffix = " 표시를 장부에 기재하여야 한다."
    anchor = prefix + old + suffix
    doc, article, subject, _ = L.SENTS[0]
    monkeypatch.setattr(L, "SENTS", ((doc, article, subject, anchor),))
    out = tmp_path / "out"
    params = L.params(*L.standard_inputs(out))

    def write(reply):
        if "why_false" in reply and "statement" in reply:
            return {**reply, "abstain": False, "kind": "term", "from": old, "to": new,
                    "statement": prefix + new + suffix, "why_false": "합성 자료의 표시 기준과 다르다."}
        return reply

    fake_run(monkeypatch, out, params, "generate", write, tmp_path / "run")
    directory = L.art_dir(out, "examgen", "examgen-pilot-units")
    unit, = L.rows(directory, "units")
    calls = [c["cell"] for c in L.rows(directory, "calls") if c["unit_id"] == unit["unit_id"]]
    if blocked:
        assert "eg.no_delete" in unit["reasons"]
        assert calls.count("gen.write") == 2
    else:
        assert calls.count("gen.write") >= 1
        assert "eg.no_delete" not in unit["reasons"]


@pytest.mark.parametrize("version,blocked", [("5", False), ("6", True)])
def test_2012_postcheck(tmp_path, monkeypatch, version, blocked):
    directory, records, _, _ = exercise(tmp_path, monkeypatch)
    assert records and not checks.postcheck(directory, out=tmp_path / "out")

    def tamper(record):
        record["gen"]["pack"]["version"] = version
        anchor = record["anchor"]["text"]
        start, end = record["edit"]["at"]
        record["statement"] = anchor[:start] + anchor[end:]
        return record

    _rewrite_records(directory, tamper)
    shard, = (directory / "records").glob("*.zst")
    match_inventory(directory, shard)

    def detected():
        return "eg.no_delete" in {f.item for f in checks.postcheck(directory, out=tmp_path / "out")}

    assert detected() == blocked
    if blocked:
        monkeypatch.setattr(checks, "no_delete_problem", lambda *args, **kwargs: None)
        assert not detected()


def test_2012_request_digest(tmp_path, monkeypatch):
    _, records, _, _ = exercise(tmp_path, monkeypatch)
    pack = records[0]["gen"]["pack"]
    assert pack["request_digest"] == "b91e6f2be9165e29b58b34d05debf8d60b18f3c6ab863a1e16f49ab7516f7538"
