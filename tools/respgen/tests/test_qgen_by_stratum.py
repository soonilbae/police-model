# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, S101 — 모듈 한 글자 별칭, assert
"""qgen measure respgen.qgen.counts.by_stratum(plan-reviewer 161126Z ⓑ) 최소 자기 시험 — 층별 {chunks_in, chunks_with_candidates, candidates}, 후보 0 청크 포함.

기대값은 후보 산출(candidates 샤드)과 입력 청크 줄의 층 칸에서 따로 다시 셈. 층 칸이 없는 청크는 키 _no_stratum(0 이 아니라 「층 모름」).
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import qgen_fx as Q
from pmodel_respgen import qgrun as QG


def test_by_stratum_counts_include_zero_candidate_chunks(tmp_path: Path) -> None:
    s2 = len(Q.CH1) + 1
    s3 = s2 + len(Q.CH2) + 1
    rows = [
        Q.chunk_row(1, Q.CH1, 0),
        Q.chunk_row(2, Q.CH2, s2, stratum="prec"),
        Q.chunk_row(3, Q.CH3, s3, stratum=None),
    ]
    out = tmp_path / "s" / "out"
    out.mkdir(parents=True)
    p = Q.world(out, mode="cpt", rows=rows)
    code, st, log = Q.run(p, out, tmp_path / "s" / "run")
    assert code == 0, log[-3000:]
    r = Q.read(out, st)
    c = r["measures"]["respgen.qgen.counts"]
    bs = c["by_stratum"]
    str_of = {
        x["id"]: ((x["metadata"]["chunk"].get("pilot") or {}).get("stratum") or QG.STRATUM_NONE)
        for x in rows
    }
    want_in = Counter(str_of.values())
    cand_by_chunk = Counter(x["unit"]["chunk_id"] for x in r["cands"])
    want = {
        s: {
            "chunks_in": want_in[s],
            "chunks_with_candidates": sum(
                1 for cid, n in cand_by_chunk.items() if n and str_of[cid] == s
            ),
            "candidates": sum(n for cid, n in cand_by_chunk.items() if str_of[cid] == s),
        }
        for s in want_in
    }
    assert bs == dict(sorted(want.items()))
    assert sum(v["chunks_in"] for v in bs.values()) == c["chunks"]
    assert sum(v["candidates"] for v in bs.values()) == c["candidates"]
    # 후보 0 청크도 칸에 남음(층 모름 청크는 꼴을 고를 수 없어 후보 0)
    assert bs[QG.STRATUM_NONE] == {"chunks_in": 1, "chunks_with_candidates": 0, "candidates": 0}
    assert bs["law"]["candidates"] > 0
