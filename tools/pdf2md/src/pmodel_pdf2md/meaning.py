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


def subset(keep: Any = None, drop: Any = ()) -> dict[str, Any]:
    """MEASURES_MEANING 의 부분 — keep 이 있으면 그 이름만, drop 은 뺌(명령마다 measure 이름 집합이 달라서: convert 는 digits 전용 이름을 뺀 판 2 와 같은 집합)."""
    names = MEASURES_MEANING["names"]
    use = [n for n in names if (keep is None or n in keep) and n not in drop]
    return {"값의_뜻": MEASURES_MEANING["값의_뜻"], "names": {n: names[n] for n in use}}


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
        "pdf2md.line_ends": "판 2: {recorded, engine_spaces_removed, hyphen_breaks, hyphens_restored}. v7: {reports, report_files, report_by_kind, serious} — 줄끝 검사 보고·심각 수(D2-0242)",
        "pdf2md.inline_spaces": "판 2: 줄 안 공백 {from_raw, from_generated, restored, engine_removed, engine_judged, letterspaced}(pdf2md.md §3.4.4) — restored = 엔진 원문에 그 자리 공백이 0 이었는데 원문·생성 공백으로 되살린 수(from_raw+from_generated 보다 작을 수 있음: 엔진이 이미 띄운 자리는 출처만 셈), engine_judged = 텍스트층에서 바로 이웃이 아닌 짝(맞춤 틈)에서 엔진 공백을 둔 수, 재추출로 바뀐 블록은 더하지 않음 재추출 대상 쪽 남긴 블록·표 칸의 가름 없는 자리에 둔 엔진 공백은 어느 칸에도 세지 않음(여섯 칸의 합 ≠ 줄 안 공백 전부)",
        "pdf2md.parts": "",
        "pdf2md.parts_reclassified": "판 2: 띠 안 본문 블록 바로잡기 {blocks, docs, by_role, by_kind, kept_first_heading}(pdf2md.md §3.4.1)",
        "pdf2md.labels": "",
        "pdf2md.table_cells": "{tables, cells, empty_cells} — 걷어냄 뒤 빈 칸",
        "pdf2md.tables_without_html": "엔진이 HTML 을 주지 않은 표 블록 수 — 그 영역 텍스트층 글자는 쪽 부속 unplaced 로(손실 없음)",
        "pdf2md.page_size_mismatch": "엔진 쪽 크기(width_pt·height_pt)와 텍스트층 자르기 상자 크기가 1pt 넘게 다른 쪽 수(좌표 맞춤 경고)",
        "pdf2md.low_output_pages": "",
        "pdf2md.prior_ocr_only": "판 2: 옛 OCR 표지 {computed, mode, flagged, excluded, revived, also_new_rule} — computed = false 면 나머지 null(「0」과 「셈 안 함」을 가름, pdf2md.md §3.2.4)",
        "pdf2md.doc_check_failures": "0 이 아니면 도구 결함 신호. 격리된 문서의 처리 중 셈(parts·chars_stripped·inline_spaces·line_ends·respace·labels·column_order·parts_reclassified·ledger 쪽 수 …)은 다른 measure 에 더하지 않음(measure = 레코드에 남은 결과의 합)",
        "pdf2md.content_dup_groups": "",
        "pdf2md.sample": "null ⇔ sample = null ∧ limit = null(pdf2md.md §2.6 과 같음)",
        "pdf2md.extrapolated_full": "같은 조건에서만 값",
        "pdf2md.wall_seconds": "",
        "pdf2md.peak_rss_mb": "최대 상주 메모리(MB) = 본 프로세스 + 잴 때까지 끝나 거둔 하위 프로세스(문서 풀 일꾼 등) 가운데 가장 큰 하나의 ru_maxrss 합. 엔진 프로세스가 살아 있을 때 재므로 엔진(GPU 추론) 메모리는 들지 않음, 동시 일꾼의 합도 아님. 동시 일꾼 수는 logs/run_context.json 의 params_ignored(document_pool_workers·max_concurrent_documents). 메모리 외삽 규칙은 별건(H12)",
        "pdf2md.gpu_seconds": "",
        "pdf2md.digits": "판 3 — digits 명령의 산출에만 있음(convert 산출의 measure 집합은 판 2 와 같음): {min_digits, docs{in_md, selected, written, ok, no_page_map, layer_unreadable, source_changed}, pages{total, recall_measured, recall_null_below_min_digits, layer_read_errors}, groups{count, merged_groups, merged_pages}, recall_hist{고정 구간 다섯}, meaning{칸 뜻}}. 쪽 지도가 없는 문서·원 PDF 를 못 연 문서는 pages = [] 로 남고 여기서 갈라 셈(「없음」은 0 이 아님). digits 산출의 measure 는 이것과 pdf2md.sample·extrapolated_full·wall_seconds·peak_rss_mb 뿐",
    },
}  # GENERATED
