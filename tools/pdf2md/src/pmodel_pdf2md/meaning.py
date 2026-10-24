# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` 의 내용 — tool.toml `[measures]` 줄 주석의 **기계적 사본**(docs/tools/pdf2md.md §2.6).

정본은 tool.toml 이다. 손으로 쓴 설명을 더하지 않는다. 사본(`MEASURES_MEANING`)은 `from_tool_toml()` 이 만든 값을
그대로 박아 둔 것이고(도구는 실행 때 tool.toml 을 읽지 않음 — 설치본에는 tool.toml 이 없을 수 있음), 둘이 같은지는
`python -m pmodel_pdf2md toolspec --check` 가 본다. 다르면 `toolspec --sync-copies` 로 다시 만든다.
"""

from __future__ import annotations

import re
from typing import Any

_SEP = "───"
_NAME_LINE = re.compile(r'^\s*"([^"]+)"\s*,?\s*(?:#\s?(.*))?$')
_COMMENT = re.compile(r"^\s*#\s?(.*)$")


def _comment(line: str) -> str | None:
    m = _COMMENT.match(line)
    return m.group(1).rstrip() if m else None


def from_tool_toml(text: str) -> dict[str, Any]:
    """tool.toml 본문 → measures_meaning 사본. 줄 주석(이어지는 주석 줄 포함)을 그대로 옮긴다."""
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    pre: list[str] = []
    i = start - 1
    while i >= 0 and _comment(lines[i]) is not None and _SEP not in lines[i]:
        pre.insert(0, _comment(lines[i]) or "")
        i -= 1
    names: dict[str, str] = {}
    j = next(k for k in range(start, len(lines)) if lines[k].strip().startswith("names"))
    last: str | None = None
    j += 1
    while j < len(lines) and lines[j].strip() != "]":
        m = _NAME_LINE.match(lines[j])
        if m:
            last = m.group(1)
            names[last] = (m.group(2) or "").rstrip()
        else:
            c = _comment(lines[j])
            if c is not None and last is not None:
                names[last] = (names[last] + "\n" + c.strip()).strip("\n")
        j += 1
    return {"값의_뜻": pre, "names": names}


MEASURES_MEANING: dict[str, Any] = {
    "값의_뜻": ["이름 접두 pdf2md.(도구 이름). 도구는 판정하지 않음(C3). 꼴은 pdf2md.md §2.6"],
    "names": {
        "pdf2md.ledger": "§4 손실 장부",
        "pdf2md.file_classes": "",
        "pdf2md.page_classes": "",
        "pdf2md.ocr_layer_pages": "D2-0163 ③ 건수",
        "pdf2md.encrypted_standard_files": "",
        "pdf2md.engine": "",
        "pdf2md.engine_runs": "",
        "pdf2md.engine_dropped_blocks": "",
        "pdf2md.engine_post_ocr_events": "수거 못 하면 null",
        "pdf2md.chars_stripped": "{total, by_kind, share, share_text_blocks} — share = 걷어낸 글자 / 엔진 출력 공백 아닌 글자 전부(수식·그림 블록 포함) = 「모델 글자 비율」",
        "pdf2md.chars_unplaced": "",
        "pdf2md.invisible_chars_removed": "",
        "pdf2md.control_chars": "",
        "pdf2md.pua_chars": "",
        "pdf2md.respace": "",
        "pdf2md.column_order": "",
        "pdf2md.line_ends": "",
        "pdf2md.parts": "",
        "pdf2md.labels": "",
        "pdf2md.table_cells": "{tables, cells, empty_cells} — 걷어냄 뒤 빈 칸",
        "pdf2md.tables_without_html": "엔진이 HTML 을 주지 않은 표 블록 수 — 그 영역 텍스트층 글자는 쪽 부속 unplaced 로(손실 없음)",
        "pdf2md.page_size_mismatch": "엔진 쪽 크기(width_pt·height_pt)와 텍스트층 자르기 상자 크기가 1pt 넘게 다른 쪽 수(좌표 맞춤 경고)",
        "pdf2md.low_output_pages": "",
        "pdf2md.doc_check_failures": "0 이 아니면 도구 결함 신호",
        "pdf2md.content_dup_groups": "",
        "pdf2md.sample": "null ⇔ sample = null ∧ limit = null(pdf2md.md §2.6 과 같음)",
        "pdf2md.extrapolated_full": "같은 조건에서만 값",
        "pdf2md.wall_seconds": "",
        "pdf2md.peak_rss_mb": "",
        "pdf2md.gpu_seconds": "",
    },
}  # GENERATED
