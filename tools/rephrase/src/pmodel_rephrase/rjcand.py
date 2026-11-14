# SPDX-License-Identifier: Apache-2.0
"""rejudge 도구 훅 `judge_candidate_of`(엔진 설계 §E9.10 (나) GE54) — 개발 묶음 행 하나를 판정 칸 입력(단위·글)으로.

단위는 기준 재생이 지은 같은 조각의 단위가 있으면 그것을 쓰고(원천 갈래·이웃 색인이 같음) 배정(문체·독자)만 행의 재구성 칸 값으로 바꾼다. 없으면(기준 장부에서 건너뛴 조각)
조각 줄로 새로 짓는다. 문체·독자를 모르면 None(`no_request_fields`). 판정 받는 글 = 행의 생성 글(다르게쓰기는 시트 글이 판정 입력 글 그대로 — 코드가 바꾸지 않음).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from typing import Any

from ._vendor.pmodel_gen import rejudge as RJ  # noqa: N812 — 모듈 별칭
from .rptypes import Unit, stratum_of


def judge_candidate_of(
    rt: Any, row: Mapping[str, Any], chunk: Mapping[str, Any], unit_by_id: Mapping[str, Any]
) -> RJ.Candidate | None:
    axes = ((row.get("request") or {}).get("axes")) or {}
    style, aud = axes.get("style"), axes.get("audience")
    if not style or not aud or not isinstance(row.get("text"), str):
        return None
    base = unit_by_id.get(str(chunk["id"]))
    if isinstance(base, Unit):
        return RJ.Candidate(
            dataclasses.replace(base, style=str(style), audience=str(aud)), row["text"]
        )
    stratum = stratum_of(chunk, rt.params.strata)
    if stratum is None:
        return None
    c = chunk["metadata"]["chunk"]
    u = Unit(
        str(chunk["id"]),
        chunk["text"],
        chunk["source"],
        stratum,
        c["doc_id"],
        c["n"],
        c["sha256"],
        (c.get("pilot") or {}).get("split"),
        str(style),
        str(aud),
        chunk,
    )
    return RJ.Candidate(u, row["text"])
