# SPDX-License-Identifier: Apache-2.0
"""§20.12 생성판 풀의 적용 범위와 탈락 수지를 합성 입력으로 대조한다."""

import dataclasses
import hashlib
import json

import zstandard

import pytest
from pmodel_trainset import exampool
from test_ex3_contract import boundary, exam, inputs
import test_trainset_examgen_eg1 as tb


@pytest.mark.parametrize("day,kept", [("2030-01-01", False), ("2030-01-02", True)])
def test_2012_article(day, kept):
    data = inputs(reference="보관 규정", r2=True)
    pool = exampool.build(data, boundary(), seed=1, limit=None, input_is_sample=False,
                          subjects=None, in_force_on=day)
    texts = [r["anchor"]["text"] for r in pool.records]
    assert any("서랍의 번호" in t for t in texts)
    assert any("도장의 색상" in t for t in texts) == kept


def textbook(tmp_path, monkeypatch):
    original = tb._book

    def book(title, n, seed):
        lines = original(title, n, seed).splitlines()
        positions = [i for i, line in enumerate(lines) if "시간 안에" in line]
        for i, prefix in zip(positions, ("지방경찰정 소속 ", "다음 산식에 따라 ", "새 표지 담당 ")):
            lines[i] = lines[i].replace("시간 안에 ", "시간 안에 " + prefix)
        return "\n".join(lines)

    monkeypatch.setattr(tb, "_book", book)
    out, params = tb._world(tmp_path, monkeypatch)
    run = tb._go("exam_pool", tb.EPC.run_exam_pool, params, out, {"exam_pool": "sample"})
    return out, out / run["exam_pool"]


def test_2012_book(tmp_path, monkeypatch):
    _, directory = textbook(tmp_path, monkeypatch)
    texts = [row["anchor"]["text"] for row in tb.F.iter_shards(directory / "records")]
    assert any("새 표지 담당" in text for text in texts)
    assert not any("지방경찰정" in text or "다음 산식" in text for text in texts)
    measures = json.loads((directory / "measures.json").read_bytes())
    result = measures["trainset.exam_pool.filter"]
    assert result["rule"] == "ex-pool-2"
    dropped = result["dropped"]
    ledger = measures["trainset.exam_pool.ledger"]["sentences"]["dropped"]
    for key in ("stale_org", "not_self_contained_v2"):
        assert dropped[key] == ledger[key] == 2
    for key in ("not_in_force_article", "prec_stale_article", "prec_fact_sentence"):
        assert dropped[key] is None


def test_2012_disabled_org(tmp_path, monkeypatch):
    from pmodel_trainset import poolcur

    def org_absent(directory):
        texts = [r["anchor"]["text"] for r in tb.F.iter_shards(directory / "records")]
        assert not any("지방경찰정" in text for text in texts), "조직명 오기 잔존"

    regular = tmp_path / "regular"
    regular.mkdir()
    with monkeypatch.context() as patch:
        _, directory = textbook(regular, patch)
        org_absent(directory)
    monkeypatch.setattr(poolcur, "EX_POOL_STALE_ORG_V1", ())
    _, directory = textbook(tmp_path, monkeypatch)
    with pytest.raises(AssertionError, match="조직명 오기 잔존"):
        org_absent(directory)


def test_2012_rule_bytes():
    built = exam.build(inputs("보관 규정"), boundary(), exam.Review(), seed=1, limit=None,
                       max_items=None, input_is_sample=False)
    raw = json.dumps([dataclasses.asdict(item) for item in built.pre_gate], ensure_ascii=False,
                     sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(raw).hexdigest() == "9923ff08487295ca00d4ca6a7aad509b3d4d6a151e36c61d80ac97e5fa4717a8"


def test_2012_pool_postcheck(tmp_path, monkeypatch):
    out, directory = textbook(tmp_path, monkeypatch)
    assert not tb.C.postcheck(directory, out=out)
    rows = list(tb.F.iter_shards(directory / "records"))
    rows[0]["rules"]["pool"] = "합성 조작"
    data = b"".join((json.dumps(row, ensure_ascii=False) + "\n").encode() for row in rows)
    shard, = (directory / "records").glob("*.zst")
    shard.chmod(0o644)
    shard.write_bytes(zstandard.compress(data))
    assert "trainset.exam_pool_rederive" in {f.item for f in tb.C.postcheck(directory, out=out)}


# 조율자 정정: 판례 문서는 metadata.doc_kind="precedent" 가 있어야 개정표에 읽힘(실데이터 꼴 — poolcur.amend_table)
def test_2012_precedent(monkeypatch):
    # 같은 조를 인용한 선고 전날·당일·날짜 결측과 다른 조를 함께 넣는다.
    docs, candidates, contexts = [], [], {}
    cases = [
        ("개정표", "구 가상법(2020. 1. 2. 법률 제123호로 개정되기 전의 것) 제3조", "20210101"),
        ("전날", "가상법 제3조", "20200101"), ("당일", "가상법 제3조", "20200102"),
        ("날짜결측", "가상법 제3조", ""), ("다른조", "가상법 제4조", "20190101"),
        ("사건사실", "가상법 제4조", "20210101"),
    ]
    cases.extend((color, "가상법 제4조", "20210101") for color in "청홍녹황백")
    for name, cite, date in cases:
        key = "prec:" + name
        sentence = f"표지 담당자는 {name} 기록을 분류한 뒤 서고에서 목록을 점검한다."
        if name == "사건사실":
            sentence = "표지 담당자가 서고의 문서를 점검한 뒤 파란 표지를 서고에서 찾았다가 서랍에 넣었다."
        docs.append(dict(id=key, source="precedent", text=sentence,
                         metadata={"doc_kind": "precedent", "src": {"참조조문": cite, "선고일자": date}}))
        origin = tb.X.Origin(key, None, 0, len(sentence))
        candidates.append(exampool.PoolCand(origin, sentence, "case", "표지", "표지", "", "",
                                            "형사법", "표지", key))
        contexts[key] = tb.X.EditCtx(sentence, "표지", frozenset(), "", doc_text=sentence)
    material = exampool.Material("case", candidates, {"표지": [(c.origin.doc_id, c.text) for c in candidates]},
                                 contexts, exam.ExamBuilt())
    monkeypatch.setattr(exampool, "material", lambda *args, **kwargs: material)
    data = exam.ExamIn(docs, [], {}, {}, frozenset())
    pool = exampool.build(data, boundary(), seed=1, limit=None, input_is_sample=False,
                          subjects=None, in_force_on=None)
    kept = {r["anchor"]["doc_id"] for r in pool.records}
    assert {"prec:당일", "prec:날짜결측", "prec:다른조"} <= kept
    assert kept.isdisjoint({"prec:전날", "prec:사건사실"})
