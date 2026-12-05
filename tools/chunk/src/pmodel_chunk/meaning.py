# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` 의 내용 — tool.toml `[measures]` 줄 주석의 **기계적 사본**(정본은 tool.toml).

도구는 실행 때 tool.toml 을 읽지 않는다(설치본에 없을 수 있음). 사본이 같은지는 `toolspec --check` 와 단위 시험이 보고,
다르면 `toolspec --sync-copies` 로 다시 만든다(손으로 고치지 않는다).
"""

from __future__ import annotations

import re
import tomllib
from typing import Any

_NAME_LINE = re.compile(r'^\s*"([^"]+)"\s*,?\s*(?:#\s?(.*))?$')
_COMMENT = re.compile(r"^\s*#\s?(.*)$")


def from_tool_toml(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    pre: list[str] = []
    i = start - 1
    while i >= 0 and _COMMENT.match(lines[i]):
        pre.insert(0, _COMMENT.match(lines[i]).group(1).rstrip())  # type: ignore[union-attr]
        i -= 1
    names: dict[str, str] = {}
    j = next(k for k in range(start, len(lines)) if lines[k].strip().startswith("names")) + 1
    while j < len(lines) and lines[j].strip() != "]":
        m = _NAME_LINE.match(lines[j])
        if m:
            names[m.group(1)] = (m.group(2) or "").rstrip()
        j += 1
    declared = list(tomllib.loads(text)["measures"]["names"])
    if list(names) != declared:
        raise ValueError(f"[measures] 줄 읽기가 names 와 다름: {list(names)} ≠ {declared}")
    return {"값의_뜻": pre, "names": names}


# ── 생성된 사본(손으로 고치지 않는다 — toolspec --sync-copies) ─────────────────
MEASURES_MEANING: dict[str, Any] = {
    "값의_뜻": [
        "값의 뜻 — 명령마다 해당 없는 measure 는 null(재지 않음). 0 은 「재어 보니 0」이다. 단위 = 조각(split 은 입력 문서도 셈)."
    ],
    "names": {
        "chunk.counts": "{docs = 조각이 있는 문서 수, chunks = 조각 수, short = 하한을 못 채운 조각 수, oversize_block = 상한을 넘는 한 덩어리(표·코드·구분점 없는 줄) 수(sample 은 null — 자르지 않음), by_boundary = 끝 수준별 조각 수 {doc, article, item, paragraph, line, sentence}, dialect_flagged = 글이 md-v1 방언 구조 위반인 조각 수(입력 보기가 이미 위반인 것을 물려받은 몫 — 새로 만든 위반은 postcheck 가 실패로 침)}",
        "chunk.chars": "조각 글자 수 {p50, p90, max} — 조각이 없으면 null 들",
        "chunk.ledger": "손실 장부(공통 §A4) in = out + Σdropped. split: 단위 = 문서 {in = 입력 문서, out = 조각이 있는 문서, dropped{excluded_<제외 라벨>, qa_context, empty_view}} · sample: 단위 = 입력 조각 {in, out = 뽑힘, dropped{unmapped = 층에 없는 원천, excluded_chunk = 제외 조각 id(exclude_chunks — 준 run 만), excluded_doc_kind = 제외 doc_kind(exclude_doc_kinds — 준 run 만), short, ministry = 소관부처 밖 법령, not_picked = 자격은 있으나 층 몫·문서당 상한으로 안 뽑힘}} · select 꼴 ⓐ: 단위 = 입력 조각 {in, out = 목록, dropped{unmapped, not_in_class = 등급이 그 층의 classes 밖(등급 없음 포함), excluded_chunk(exclude_sets — 준 run 만), excluded_doc_kind(준 run 만), not_picked(per_stratum 을 준 run 만)}} · select 꼴 ⓑ: {in = 입력 목록, out = 이 샤드, dropped{other_shard}} — 그 run 에 해당하는 사유는 0 이어도 칸이 있음",
        "chunk.pilot_sample": "sample 만: {per_stratum{<층>: {eligible, picked, opt, confirm}}, unmapped = 층에 없는 원천의 조각 수, short_strata{<층>: 뽑힌 수}(층 몫을 못 채운 층만), excluded?{chunks = 제외 조각 id 로 뺀 입력 조각, doc_kinds = doc_kind 로 뺀 입력 조각 — 주지 않은 쪽은 null}(제외를 준 run 만 칸이 있음 — §G2.3 ⑥), doc_head?{rule = dochead-1, md_docs = 표본 조각이 속한 md 렌더 문서 수(문서 단위), title = 제목을 얻은 문서, no_heading = 첫 조각 첫 줄이 「# 」 제목이 아닌 문서, out_of_length = 제목 줄이 6~120자 밖인 문서, no_first_chunk = 입력에서 첫 조각을 찾지 못한 문서, authors = 저자 목록을 얻은 문서, by_source{<원천>: 같은 칸}}(doc_head 를 준 run 만 칸이 있음 — respgen.md §35.32 ②)} — split 이면 null. (공통 §A3 의 표본 실행 measure `chunk.sample` 과 이름이 겹치지 않게 pilot_sample)",
        "chunk.select": "select 만(다른 명령 null — §G2.5): {rule = chunk-select-1, per_stratum{<층>: {eligible = 자격 조각(층·등급·제외를 지난 — 꼴 ⓑ 는 입력 목록의 그 층), picked = 산출 조각, by_class{<rel-1 등급>: 산출 조각}(꼴 ⓐ 는 그 층 classes 의 등급을 0 이어도 셈), short = 산출 가운데 short 표시}}(strata 의 층 전부 — 꼴 ⓑ 는 목록에 있는 층), total = 목록 크기(꼴 ⓑ 는 입력 목록 전체), shard?{index, size, of, chunks = 이 샤드 조각}(꼴 ⓑ 만), excluded{set = exclude_sets 로 뺀 입력 조각, doc_kind = doc_kind 로 뺀 입력 조각 — 주지 않은 쪽 null}, by_source{<원천>: {<rel-1 등급>: 산출 조각}}(계약 어림 대조용), doc_head?{chunk.pilot_sample.doc_head 와 같은 칸}(꼴 ⓐ 에 doc_head 를 준 run 만)}",
        "chunk.sample": "표본 실행 {limit, units_in, units_taken, no_extrapolation?} — 표본이 아니면 null",
        "chunk.extrapolated_full": "표본 실행의 전체 외삽(공통 §A3) — 표본이 아니면 null, 비율을 못 내면 null + sample.no_extrapolation",
        "chunk.wall_seconds": "이 실행의 벽시계 초",
        "chunk.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB)",
    },
}  # GENERATED
