# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` 의 내용 — tool.toml `[measures]` 줄 주석의 **기계적 사본**(공통 §A1).

정본은 tool.toml 이다(도구는 실행 때 tool.toml 을 읽지 않음). 사본이 같은지는 `toolspec --check` 와 단위 시험이 본다 —
다르면 `python -m pmodel_mix toolspec --sync-copies`.
"""

from __future__ import annotations

import re
import tomllib
from typing import Any

_NAME_LINE = re.compile(r'^\s*"([^"]+)"\s*,?\s*(?:#\s?(.*))?$')
_COMMENT = re.compile(r"^\s*#\s?(.*)$")


def from_tool_toml(text: str) -> dict[str, Any]:
    """tool.toml 본문 → {값의_뜻: [[measures]] 바로 위 주석 줄들, names: {이름: 줄 주석}}."""
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    pre: list[str] = []
    i = start - 1
    while i >= 0 and (m := _COMMENT.match(lines[i])):
        pre.insert(0, m.group(1).rstrip())
        i -= 1
    names: dict[str, str] = {}
    j = next(k for k in range(start, len(lines)) if lines[k].strip().startswith("names")) + 1
    while j < len(lines) and lines[j].strip() != "]":
        m = _NAME_LINE.match(lines[j])
        if m:
            names[m.group(1)] = (m.group(2) or "").rstrip()
        j += 1
    if set(names) != set(tomllib.loads(text)["measures"]["names"]):
        raise ValueError("[measures].names 와 줄 주석 이름이 다르다")
    return {"값의_뜻": pre, "names": names}


# ── 생성된 사본(손으로 고치지 않는다 — toolspec --sync-copies) ─────────────────
MEASURES_MEANING: dict[str, Any] = {
    "값의_뜻": [
        "결과 수치의 뜻(logs/measures_meaning.json 에 기계적으로 옮김). null = 재지 않음(표본 실행이 아님 등) — 0 과 다름."
    ],
    "names": {
        "mix.datasets": "{<데이터셋>: {docs, tokens, chars, weight}} — 넣은 문서 수·토큰 수(문서마다 BOS 접두 + 본문 + EOS)·글자 수(코드포인트)·무게(토큰 몫, blend_rule natural)",
        "mix.tokens_total": "넣은 토큰 수 합(문서마다 BOS 접두 + 본문 + EOS 포함) = blend 의 tokens 합. count 는 census 의 totals.tokens_kept(문서마다 접두 길이 + EOS 하나 포함 — cpt 가 넣을 binidx 와 같은 정의)",
        "mix.tokens_per_char": "{<데이터셋>: x} — (토큰 − 문서 수 × (BOS 접두 길이 + 1(EOS))) / 글자 수. 넣은 글자가 0 이면 null",
        "mix.blocklist_dropped": "차단목록 파생 층과 질문·질문+정답·제목+정답 열쇠가 같아 뺀 학습 과제 수(합)",
        "mix.blocklist_dropped_by_kind": "{question_answer, question, title_answer} — 가장 먼저 걸린 열쇠 하나로 센 수(순서 question_answer → question → title_answer). 합 = mix.blocklist_dropped. title_answer 칸 = 앞 두 열쇠로는 안 걸리고 제목 열쇠로만 걸려 새로 빠진 수(판정 문턱 없음 — 사람이 봄)",
        "mix.blocklist_residual": "넣은 학습 과제를 차단목록과 같은 세 열쇠로 다시 대조한 남은 적중 수 — 0 이어야 함(cpt 가 읽는 값, binidx.exclusions_applied)",
        "mix.title_coverage": "{<학습 과제 데이터셋>: {records, with_title}} — 차단으로 빠지기 전 들어온 기록 수와 그중 meta.qa.title 이 있는 수. 판정 없이 사람이 봄(극성만 든 입력이면 with_title 0 이 정상). 학습 과제 입력이 없으면 빈 객체",
        "mix.exclusions": "{exclude_doc, registered_unit} — 시점 분리 보존 문서로 뺀 문서 수, 보존 단위에서 나온 과제로 뺀 수(derive 가 이미 막았어야 함 — 0 이 아니면 경고)",
        "mix.ledger": "단위 = 문서(토큰은 tokens.out 만) — {in, out, dropped{excluded_upstream, doc_role, exclude_doc, blocklist, registered_unit}, by_input{<역할>[<i>]: …}, tokens{out}} 손실 장부(in = out + Σ dropped). 문서 표집(doc_sample_share < 1)을 켠 실행만 dropped 에 doc_sample(표집으로 뺀 정제 문서 수 — 제외 규칙 뒤)과 장부에 doc_sample{share, seed} 칸이 더해짐(꺼진 실행은 두 칸 없음)",
        "mix.tokens_by_source": "(count) {<원천>: 토큰 수(BOS 접두·EOS 포함)} — census.by_source 의 tokens_kept. 원천 = 정제 문서의 source 칸(입력 산출물이 아님)",
        "mix.chars_per_token": "(count) {total, by_source{<원천>: x}} — 남긴 글자 수 / 토큰 수(BOS 접두·EOS 제외). 토큰이 0 이면 null(0 이 아님)",
        "mix.count_ledger": "(count) 단위 = 문서 — {docs_in, docs_kept, chars_in(원본 정제 글자), chars_kept(표시 뷰를 거친 글자), tokens_text, tokens_kept, dropped_by_reason{excluded_upstream, doc_role, exclude_doc}, excluded_upstream_causes{…}, by_input{<입력 이름>: 같은 칸}}. docs_in = docs_kept + Σ dropped",
        "mix.sample": "{limit, units_in, units_taken, no_extrapolation?} — 표본 실행의 문서 수(표본 전·뒤, 장부 단위). null = 전체 실행",
        "mix.extrapolated_full": "{basis{by: 문서(이어받으면 상류의 by), ratio: 전체 ÷ 표본 단위 수, inherited: 상류 비율을 이어받았나}, wall_seconds(max(표본, fixed_seconds + (표본 − fixed_seconds) × ratio)), peak_rss_mb(memory_rule holds_units = max(표본 peak, fixed_rss_mb + (표본 peak − fixed_rss_mb) × ratio); count 는 per_worker = max(표본 peak, fixed_rss_mb + (표본 peak − fixed_rss_mb) × 전체 실행 일꾼 수 ÷ 표본 일꾼 수) — 메모리는 입력 크기가 아니라 일꾼 수에 비례), memory_rule, base_rss_mb(입력을 읽기 전 메모리), fixed_seconds(고정 몫: t0 → 첫 입력 문서 읽기 직전 + 사후 검사 mix.retokenize), fixed_rss_mb(토크나이저 적재 직후 고정 메모리)} — 전체 실행 예상(공통 §A3 판 2). null = 전체 실행, 또는 표본인데 외삽할 수 없음(사유 sample.no_extrapolation)",
        "mix.wall_seconds": "실행 시간(초) — 산출물 정체성 밖",
        "mix.peak_rss_mb": "최대 메모리(MB) — cpt 는 이 프로세스, count 는 본 프로세스 + 일꾼 프로세스의 PSS 합 최댓값(1 초 표집). 산출물 정체성 밖",
        "mix.count_workers": "(count) {workers, tasks} — 실제로 쓴 일꾼 수·작업(샤드) 수. 산출물 정체성 밖(결과는 일꾼 수와 무관)",
        "mix.test_knobs": "{PMODEL_MIX_BREAK: <값>} — 시험 손잡이 env 가 켜진 실행(재개 시험의 일부러 죽기 등). null = 꺼짐(제품 실행) — 켜진 산출물은 spine 이 승격·하류 해석을 거부"
    }
}  # GENERATED
