# SPDX-License-Identifier: Apache-2.0
"""§20.11 ⑧ E1 — 표 반복을 선언하지 않은 합성 묶음은 한 번씩 실행한다."""

import packkit
from test_packflow import PF, UNIT, cells, mkrt, run


def test_20_11_no_votes_by_default(tmp_path):
    replies = [packkit.structured(text="어느 항목인가?"), packkit.structured(answer="목록")]
    runtime, _, ledger = mkrt(tmp_path, replies)
    outcome = run(PF.run_pack_unit(runtime, UNIT))
    assert cells(ledger) == [("gen.question", 0), ("gen.answer", 0)]
    assert outcome.records == [{"id": UNIT.id, "q": "어느 항목인가?", "a": "목록"}]
