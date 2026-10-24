# SPDX-License-Identifier: Apache-2.0
"""decisions.py 단위 시험(구현자 몫 — 수용 시험 A23 은 test-engineer). 깨진 장부는 건너뛰지 않고 멈춘다."""

from __future__ import annotations

import json

import pytest
from pmodel_core import decisions as D

CID = "merkle:sha256:" + "a" * 64


def _rec(rd, **over):
    kw = {
        "kind": "approve",
        "decision": "승인",
        "evidence": "판정 기록",
        "approved_by": "운영자",
        "refs": {"content_id": CID},
    }
    kw.update(over)
    return D.record(rd, **kw)


def _lines(rd):
    return (rd / D.LEDGER).read_text(encoding="utf-8").splitlines()


def _write(rd, rows):
    (rd / D.LEDGER).write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )


def test_record_load_roundtrip_and_derived_id(tmp_path):
    d = _rec(tmp_path)
    assert d.id.startswith("R-") and len(d.id) == 10
    assert d.id == D.derive_id({k: v for k, v in json.loads(_lines(tmp_path)[0]).items()})
    assert D.load(tmp_path) == [d]
    assert D.get(tmp_path, d.id) == d


def test_empty_ledger_is_empty(tmp_path):
    assert D.load(tmp_path) == []


@pytest.mark.parametrize(
    ("mutate", "needle"),
    [
        (lambda r: r.pop("approved_by"), "approved_by"),
        (lambda r: r.update(extra=1), "모르는 필드"),
        (lambda r: r.update(supersedes="R-00000000"), "supersedes"),
        (lambda r: r.update(kind="maybe"), "kind"),
        (lambda r: r["refs"].pop("content_id"), "refs.content_id"),
        (lambda r: r["refs"].update(stage="x"), "refs 의 모르는 키"),
    ],
)
def test_bad_row_rejected(tmp_path, mutate, needle):
    good = json.loads(json.dumps(_rec(tmp_path).as_dict()))
    mutate(good)
    good["id"] = D.derive_id(good)  # id 를 맞춰도 내용 규칙으로 잡혀야 함
    _write(tmp_path, [good])
    with pytest.raises(D.DecisionError, match=needle) as e:
        D.load(tmp_path)
    assert e.value.code == "decision_invalid"


def test_duplicate_id_rejected(tmp_path):
    row = _rec(tmp_path).as_dict()
    _write(tmp_path, [row, row])
    with pytest.raises(D.DecisionError, match="id 중복"):
        D.load(tmp_path)


def test_hand_edited_line_rejected(tmp_path):
    row = _rec(tmp_path).as_dict()
    row["decision"] = "거절로 고침"
    _write(tmp_path, [row])
    with pytest.raises(D.DecisionError, match="파생"):
        D.load(tmp_path)


def test_broken_line_stops_not_skipped(tmp_path):
    d = _rec(tmp_path)
    (tmp_path / D.LEDGER).write_text(_lines(tmp_path)[0] + "\n{깨진 줄\n", encoding="utf-8")
    with pytest.raises(D.DecisionError, match="JSON"):
        D.load(tmp_path)
    with pytest.raises(D.DecisionError):  # 틀린 장부에는 새 결정을 쓰지 않는다
        _rec(tmp_path, decision="다른 결정")
    assert len(_lines(tmp_path)) == 2 and d.id in _lines(tmp_path)[0]


def test_get_missing_and_supersedes(tmp_path):
    d = _rec(tmp_path)
    with pytest.raises(D.DecisionError, match="장부에 없다"):
        D.get(tmp_path, "R-ffffffff")
    d2 = _rec(tmp_path, kind="reject", decision="정정", supersedes=d.id)
    assert [x.id for x in D.load(tmp_path)] == [d.id, d2.id]


def test_accept_risk_actions_closed(tmp_path):
    with pytest.raises(D.DecisionError, match="refs.actions"):
        _rec(tmp_path, kind="accept_risk", refs={"content_ids": [CID], "actions": ["delete"]})
    assert not (tmp_path / D.LEDGER).exists() or _lines(tmp_path) == []
