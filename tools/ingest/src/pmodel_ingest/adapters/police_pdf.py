"""police_pdf 어댑터 — 경찰 매뉴얼·교재 PDF 원천(D2-0174 ①·D2-0235). raw_files 전용.

계약 판 8(§13.3): raw_files 만 내는 첫 어댑터.
PDF 바이트를 열지 않음 — rawfiles.hash_file 의 앞 4 KB 에서 magic 만 읽음.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import rawfiles

SUBTYPE = "record"
"""origin.subtype 값 — 장부 수지(§12.10)가 이 값으로 파일 행을 셈."""


def plan(params: Any, corpus: Path) -> list[dict[str, Any]]:
    """찾은 파일 목록 → 계획 행 목록. 각 행: {path(rel), subtype='record'}."""
    from .. import source_set
    _, picked = source_set.selected_inputs(params, corpus)
    return [{"path": rawfiles.rel_nfc(p, corpus), "subtype": SUBTYPE} for p in picked]


def finish(entries: list[dict[str, Any]]) -> None:
    """§13.2 by_canonical_format 경로 배정 — 모든 항목의 triage.route·convert 를 채운다.

    police_pdf 는 origin.lang·record_id 를 넣지 않음(PDF 메타데이터를 읽지 않음).
    """
    for e in entries:
        rawfiles.assign_route(e)
