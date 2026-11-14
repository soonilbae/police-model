# SPDX-License-Identifier: Apache-2.0
"""rejudge 도구 훅 `judge_candidate_of`(엔진 설계 §E9.10 (나) GE54) — 개발 묶음 행 하나를 판정 칸 입력(문항 자리 단위·글)으로.

문항 자리는 **기준 재생이 지은 자리 계획**에서 찾는다(「자리 계획 재계산(같은 조건)」 — 같은 조각·같은 꼴·같은 정답 구간). 기준 장부의 조각 집합·자리 규칙과 맞지 않는 행(다른 파일럿의
자리 규칙으로 생긴 자리)은 None(`no_request_fields`). 판정 받는 글은 시트 글이 바꾸기 전 시도 글일 때만(`attempt_fields.text_is_judge_input` 이 거짓) — 참거짓처럼 코드가 바꾼 뒤 글을
보였거나 모르면 바꿈을 두 번 하지 않도록 None.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ._vendor.pmodel_gen import rejudge as RJ  # noqa: N812 — 모듈 별칭


def judge_candidate_of(
    rt: Any, row: Mapping[str, Any], chunk: Mapping[str, Any], unit_by_id: Mapping[str, Any]
) -> RJ.Candidate | None:
    del rt
    req = row.get("request") or {}
    slot = req.get("slot") or {}
    span = slot.get("answer_span") or {}
    af = req.get("attempt_fields") or {}
    # `text_is_judge_input` = 시트 글이 **코드가 바꾼 뒤** 글인가(auditsheet 규약). 판정 한 걸음은 시도 글(바꾸기 전)을 받아 스스로 바꾸므로
    # 거짓(시트 글 = 시도 글)일 때만 그대로 넣는다 — 참(바꾼 뒤 글·옛 꼴 프롬프트 안 글)이나 모름이면 바꿈을 두 번 하지 않도록 None(GE53·GE54)
    if not isinstance(row.get("text"), str) or af.get("text_is_judge_input") is not False:
        return None
    form, start, end = slot.get("form"), span.get("start"), span.get("end")
    if form is None or start is None or end is None:
        return None
    cid = str(chunk["id"])
    for u in unit_by_id.values():
        s = getattr(u, "slot", None)
        if (
            s is not None
            and s.chunk_id == cid
            and s.form == form
            and (s.start, s.end) == (start, end)
        ):
            return RJ.Candidate(u, row["text"])
    return None
