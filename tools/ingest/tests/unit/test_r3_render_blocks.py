# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, N806 — 늦은 import, 음성 대조 출력 증거, S = 합성 fixture 모듈
"""회차 3 자기 시험(tool-builder 최소): 표로 끝난 목록 항목 뒤에 빈 줄 — 독립 오라클(pmodel_testing.dialect)로 table_unseparated 0.

음성 대조: join_items 를 옛 동작("\\n" 로만 잇기)으로 바꾸면 같은 입력에서 table_unseparated 가 나와야 한다.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

FIX = Path(__file__).resolve().parents[1] / "fixtures"


def _docs(tmp_path):
    sys.path.insert(0, str(FIX))
    import make_synthetic as S
    from pmodel_ingest.adapters import admrul, law

    S.build(tmp_path)
    lw = json.loads((tmp_path / S.LAW_FILE).read_text(encoding="utf-8"))
    ad = json.loads((tmp_path / S.ADM_CUR_FILE).read_text(encoding="utf-8"))
    return (
        S,
        law.render(lw, amend_mode="metadata")[0].text,
        admrul.render(ad, amend_mode="metadata")[0].text,
    )


def test_table_then_item_separated(tmp_path):
    from pmodel_testing import dialect

    S, lt, at = _docs(tmp_path)
    for t, after in ((lt, f"  - {S.HO_AFTER_TABLE}"), (at, S.EXPECT["admrul"]["item_after_table"])):
        lines = t.split("\n")
        i = lines.index(after)
        assert lines[i - 1] == "" and lines[i - 2].strip().startswith("|"), lines[i - 3 : i + 1]
        bad = [v for v in dialect.check_md_v1(t) if v.kind == "table_unseparated"]
        assert not bad, bad


def test_negative_old_join_is_caught(tmp_path, monkeypatch):
    from pmodel_ingest.adapters import boxtable
    from pmodel_testing import dialect

    monkeypatch.setattr(boxtable, "join_items", lambda items: "\n".join(x for x, _ in items if x))
    import pmodel_ingest.adapters.admrul as A
    import pmodel_ingest.adapters.law as L

    monkeypatch.setattr(L, "join_items", boxtable.join_items)
    monkeypatch.setattr(A, "join_items", boxtable.join_items)
    _S, lt, at = _docs(tmp_path)
    for t in (lt, at):
        kinds = [v.kind for v in dialect.check_md_v1(t)]
        print("음성 대조(옛 잇기):", [k for k in kinds if k == "table_unseparated"])
        assert "table_unseparated" in kinds


if __name__ == "__main__":
    pytest.main([__file__, "-q"])
