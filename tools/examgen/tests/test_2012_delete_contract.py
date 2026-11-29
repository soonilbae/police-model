# SPDX-License-Identifier: Apache-2.0
"""§20.12 합성 산출의 최소 차이와 판별 범위."""

import shutil

import eg_testlib as L
import pytest
from pmodel_examgen import checks, egrules
from test_eg2b import _rewrite_records
from test_ej1_generate_contract import fake_run
from test_generate import _arts, _run


@pytest.fixture(scope="module")
def 원본(tmp_path_factory):
    out, _, rc, _, log = _run(tmp_path_factory.mktemp("examgen"))
    assert rc == 0, log
    return out


@pytest.fixture
def 생성(tmp_path, 원본):
    out = tmp_path / "out"
    shutil.copytree(원본, out)
    directory, _, rows, _, _ = _arts(out)
    assert rows and checks.postcheck(directory, out=out) == []
    return out, directory, rows


def test_2012_요청_지문(생성):
    _, _, rows = 생성
    assert {r["gen"]["pack"]["request_digest"] for r in rows} == {GOLDEN}


def test_2012_묶음판(생성):
    _, _, rows = 생성
    assert {r["gen"]["pack"]["version"] for r in rows} == {"6"}


def 조작(생성, 판, 원문, 바꿈):
    out, directory, _ = 생성

    def 변경(row):
        row["gen"]["pack"]["version"] = 판
        row["anchor"]["text"] = f"기록 담당자는 {원문}표지를 보관한다."
        row["statement"] = f"기록 담당자는 {바꿈}표지를 보관한다."
        # 편집 장부와 판정은 성공 당시 값으로 두고 실제 두 문장만 바꾼다.
        return row

    _rewrite_records(directory, 변경)
    return {f.item for f in checks.postcheck(directory, out=out)}


@pytest.mark.parametrize("판,원문,바꿈,탈락", [
    ("6", "청색 또는 백색 ", "청색 ", True),
    ("6", "1500", "1", False),  # 조율자 정정(D2-0813 ① (b)): 원문 쪽 구간이 수치뿐이면 지움 검사 밖
    ("6", "1500명 이상 ", "", True),
    ("6", "청색 ", "청색 또는 백색 ", False),
    ("6", "홍색 ", "청색 ", False),
    ("5", "청색 또는 백색 ", "청색 ", False),
])
def test_2012_사후_재계산(생성, 판, 원문, 바꿈, 탈락):
    assert ("eg.no_delete" in 조작(생성, 판, 원문, 바꿈)) == 탈락


def test_2012_지움_검사_해제(생성, monkeypatch):
    args = 생성, "6", "청색 또는 백색 ", "청색 "
    assert "eg.no_delete" in 조작(*args)
    monkeypatch.setattr(egrules, "deletion_only", lambda *args, **kwargs: False)
    assert "eg.no_delete" not in 조작(*args)


GOLDEN = "b91e6f2be9165e29b58b34d05debf8d60b18f3c6ab863a1e16f49ab7516f7538"


def test_2012_고쳐쓰기_피드백():
    from pmodel_examgen import egreq

    # 조율자 정정: egreq.FIX 값은 (쉬운 이름, 고치는 법) 두 칸 묶음(egreq.py Mapping[str, tuple[str, str]])
    assert all(x.strip() for x in egreq.FIX["eg.no_delete"]) and len(egreq.FIX["eg.no_delete"]) == 2


def test_2012_쓰기_재시도(tmp_path, monkeypatch):
    첫째, *나머지 = L.SENTS
    문서, 조, 주제, _ = 첫째
    닻 = "기록 담당자는 청색 표지 또는 백색 표지를 확인한 뒤 기록실의 서랍에 보관하여야 한다."
    monkeypatch.setattr(L, "SENTS", ((문서, 조, 주제, 닻), *나머지))
    out = tmp_path / "out"
    params = L.params(*L.standard_inputs(out))

    def 지움응답(reply):
        if "why_false" in reply and "statement" in reply:
            return {**reply, "abstain": False, "kind": "scope", "from": "청색 표지 또는 백색 표지",
                    "to": "백색 표지", "statement": 닻.replace("청색 표지 또는 ", ""), "why_false": "합성"}
        return reply

    fake_run(monkeypatch, out, params, "generate", 지움응답, tmp_path / "run")
    _, _, _, 장부, 측정 = _arts(out)
    행 = 장부[L.key_of(문서, 조)]
    assert "eg.no_delete" in 행["reasons"]
    assert len([a for a in 행["attempts"] if a.get("step") == "write"]) == 2
    assert 측정["examgen.counts"]["c1"]["eg.no_delete"] >= 1
