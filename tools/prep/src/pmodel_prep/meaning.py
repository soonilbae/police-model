# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` 의 내용 — tool.toml `[measures]` 줄 주석의 **기계적 사본**(공통 §A1).

정본은 tool.toml 이다(도구는 실행 때 tool.toml 을 읽지 않음). 사본이 같은지는 `toolspec --check` 와 단위 시험이 본다 —
다르면 `python -m pmodel_prep toolspec --sync-copies`.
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
        "결과 수치의 뜻(logs/measures_meaning.json 에 기계적으로 옮김). 이름 끝이 단위(prep.md §17.15). null = 표본 실행이 아님(sample·extrapolated_full) — 0 과 다름."
    ],
    "names": {
        "prep.flow_docs": "{in, created_regroup, created_commentary, dropped, out} — 입력·만든(발췌·해설)·빈 본문이라 내보내지 않은(empty_input_body + empty_body_after_clean)·출력 문서(clean)",
        "prep.excluded_docs": "{<exclude_reason>: n} — 제외 표시한 문서(0 인 사유도 적음, clean)",
        "prep.ledger": "손실 장부 — 단위 = 문서(cross 는 입력 단위 — 문서·기록). clean: {in, created, out, dropped{empty_input_body: n, empty_body_after_clean: n}, by_input} in + created = out + Σ dropped(두 키 모두 언제나 적음 — 0 포함. 빈 본문 문서만 내보내지 않으며 목록은 logs/dropped_docs.jsonl) · cross: {in, out, dropped{}}, in = 표시한 단위 + 안 한 단위",
        "prep.body_chars": "{in, out} — 본문 글자 수(코드포인트) 입력(md 는 표식 포함 원본)·출력",
        "prep.gate_left_chars": "{char, symbol, jamo, markup, mask, space, page} — 차단 게이트 남은 글자 수(모두 0 이어야 manifest 를 씀)",
        "prep.gate_left_items": "{char, symbol, jamo, markup, mask, space, page} — 차단 게이트 남은 낱개 수(모두 0)",
        "prep.control_removed_chars": "{c0, c1, fffd, nonchar, zero_width, soft_hyphen, nul_to_space} — 지우거나 바꾼 제어·안 보이는 글자 수",
        "prep.symbols_removed_chars": "{total, by_block{<유니코드 블록>: n}, by_source_top[{code, n}]} — 지운 특수기호(상위 코드 20)",
        "prep.symbols_kept_chars": "{<남김 범주>: n} — 지울 대상이었으나 남김 목록이라 남긴 글자 수",
        "prep.pua_mapped_chars": "{<계통>: n} — 사설영역 글자를 표대로 바꾼 수",
        "prep.pua_removed_chars": "{<계통 | unmapped>: n} — 표의 빈칸이라 지우거나 어느 표에도 없어 지운 수",
        "prep.pua_removed_top_chars": "[{code, n}] — 지운 사설영역 코드 상위 20",
        "prep.normalize_reverted_lines": "정규화가 새 md 블록 문법을 만들므로 보존한 고유 출력 줄 수",
        "prep.gate_dropped_chars": "{<게이트 칸>·dialect: n} — 게이트·방언 검사에 걸려 내보내지 않은 문서(장부 dropped.hygiene_gate_failed)의 남은 수(D2-0372)",
        "prep.normalize_forced_lines": "필수 제거 글자(제어·폭 없는 글자·소프트 하이픈·PUA)를 지워 새 md 블록 머리가 생긴 고유 출력 줄 수(D2-0371)",
        "prep.char_map_chars": "{<class>: n} — 명시 대응표로 바꾼 글자(class = 대응표 class 열)",
        "prep.jamo_restored_chars": "되돌린 결합 자모 글자 수",
        "prep.jamo_unrestored_docs": "되돌린 뒤에도 결합 자모가 남은 문서(labels.exclude_reason = jamo_unrestored)",
        "prep.tags_removed_items": "{<요소 이름>: n} — 지운 HTML 태그",
        "prep.entities_unescaped_items": "푼 HTML 엔터티 수",
        "prep.entities_kept_items": "{<엔터티 이름>: n} — 대응표 entity_keep 에 있어 그대로 둔 엔터티 꼴(게이트 밖, clean)",
        "prep.uppercase_angle_items": "{<낱말>: n} 상위 20 — mask_tags 를 선언하지 않은 원천의 대문자 꺾쇠 낱말(글로 둠)",
        "prep.surrogate_places": "{NAME, PHONE, ADDRESS, DATE, CHARGE, PASSWORD, NUMBER, deleted, josa_mismatch, hanja_paren_removed, check_digit_broken, skipped_protected} — 가림 표지를 바꾼 자리",
        "prep.surrogate_docs": "{surrogate, court_masked} — 그 속성이 비지 않은 문서",
        "prep.mask_tag_items": "{<원천 표지 이름>: n} — 입력에 나온 대응표 표지(대응 전 이름, kind = keep 표지도 여기에만 셈)",
        "prep.surrogate_rule": "{rule(surr-2), same_value, check} — 가상 값 규칙 판·같은 값 규칙·검증 숫자 규칙 이름",
        "prep.whitespace_fixed_places": "공백을 고친 자리 수",
        "prep.sentence_gaps_inserted_places": "「다.」 뒤에 공백을 넣은 자리 수",
        "prep.page_roles_pages": "{toc, blank, references, cover, body} — 쪽 수(md 입력, 표시할 역할 밖은 body)",
        "prep.page_info_removed_lines": "{page_markers, figure_markers, page_parts_lines, edge_page_number_lines, header_lines, page_number_lines, print_stamp_lines} — 지운 줄",
        "prep.page_info_removed_chars": "위와 같은 하위 키의 지운 글자 수",
        "prep.page_parts_unused_chars": "{<부속 종류>: n} — 학습 글에 넣지 않은 쪽 부속(각주 포함)의 글자 수",
        "prep.page_joins_places": "{continues_prev, hangul_hangul} — 쪽 경계 이음 자리",
        "prep.tables_by_outcome_tables": "{html_gfm, single_cell_unwrapped, nested_flattened, nested_excluded, form_table, box_gfm, box_flattened, box_kept} — 표 결과별 표 수",
        "prep.table_digit_pages": "{judged, table_digit_low, page_digit_low, unknown} — 쪽 숫자 재현율 판정 쪽 수",
        "prep.source_rules_docs": "{<원천 규칙 이름>: n} — 규칙마다 걸린 문서 수(선언한 규칙은 0 도 적음)",
        "prep.regroup_paragraphs": "{grouped, singles} — 재묶음에 든 문단 수·낱개 문단 수",
        "prep.regroup_excerpt_docs": "만든 발췌 문서 수",
        "prep.overlap_pages": "겹침 목록으로 표시한 쪽 수",
        "prep.license_docs": "{<원천 표기 값>: n} — 문서 단위 이용허락 값별 문서 수(허용 목록 안팎 모두)",
        "prep.ad_marked_docs": "{ad, ad_strong} — 광고성 표시 문서",
        "prep.ad_marking_status": "provisional | confirmed — 광고 문턱 상태(설정 ad_marking.status)",
        "prep.think_spans": "{marked, unclosed} — 생각 구간",
        "prep.letter_spaced_lines": "{total, docs} — 자간 벌어진 줄(셈만)",
        "prep.spacing_one_syllable_docs": "{docs, hist_0_05{칸: 문서 수}, quartiles} — 한 음절 어절 비율 분포(20어절 이상 문서, 셈만)",
        "prep.reserved_docs": "{reserved_doc, reserved_item} — 보존 표시한 문서",
        "prep.registry_units": "{doc, item, record} — 이 원천의 보존 단위",
        "prep.registry_has_source": "이 원천이 보존 목록에 있나(참/거짓)",
        "prep.pii": "{<범주>: n, protected{<보호 꼴>: n}} — 가린 자리(가릴 범주 전부, 0 포함)·보호 구간으로 잡아 가리지 않은 수",
        "prep.memory_mb": "{peak, base, bound, over_bound} — 단위 MB(over_bound 는 참/거짓, cross 의 peak 는 작업자를 합친 값) — 상한은 경고만(산출물 정체성 밖)",
        "prep.largest_buffer_docs": "붙잡은 버퍼의 가장 큰 문서 수(clean: regroup, cross: 조각)",
        "prep.cross_input_docs": "{<원천>: n} — cross 입력 문서 수",
        "prep.cross_input_records": "{<원천>: n} — cross 입력 학습 쪽 QA 기록 수",
        "prep.exact_dup_groups": "정확 중복 묶음 수",
        "prep.exact_dup_docs": "{members, non_rep} — 정확 중복 묶음의 문서·대표가 아닌 문서",
        "prep.near_dup_pairs": "{candidate, verified, guard_too_long} — 근접 중복 후보 쌍·정확 Jaccard 로 검증된 쌍·길이 상한으로 글자 대조 없이 합치지 않은 판정 수(D2-0409)",
        "prep.near_dup_groups": "근접 중복 묶음 수",
        "prep.near_dup_docs": "{members, non_rep} — 근접 중복 묶음의 문서·대표가 아닌 문서",
        "prep.dup_of_reserved_docs": "of_reserved 로 표시한 학습 쪽 문서",
        "prep.eval_overlap_records": "{item, item_answer, passage, by_eval_source{}, by_train_source{}, citation_stem_by_eval_source{}} — 평가 문항과 겹친 학습 단위(기록) 수. citation_stem_by_eval_source = 질문 줄기가 원천 인용으로 판정돼 표시 없이 셈만 한 겹침을 평가 원천별로({spans, eval_items, docs, docs_noncanonical} — 「법조문 인용 문항」, D2-0370·D2-0421)",
        "prep.eval_overlap_docs": "{item, item_answer, passage} — 평가 문항과 겹친 학습 문서 수",
        "prep.eval_overlap_spans": "{citation_under_80, citation_80_plus, passage} — 겹친 구간 수(원천 인용은 여기서만 셈)",
        "prep.eval_overlap_stem_jaccard": "줄기 5-그램 Jaccard 분포(사분위·0.1 칸 히스토그램 — 값 확인용)",
        "prep.qa_hygiene_records": "{char, symbol, jamo, markup, space, missing_answer, link_list, unpaired_title, code_damage, hygiene_fail, mask_tag, by_source{}} — 학습 QA 기록 위생 표시 수",
        "prep.labeler_instruction_records": "라벨러 작성 지침으로 표시한 QA 기록 수",
        "prep.ad_repeated_lines_docs": "원천 안 문서 사이 반복 줄 분포(웹 원천)",
        "prep.subset": "{keep_rate, docs_seen, docs_kept, units_seen, units_kept, registry_units_forced} — 큰 일반 원천 부분집합(subset_keep_rate)의 셈: 입력 문서·단위 수와 남긴 수(남긴 문서 수 = 장부 in, 표본 실행은 그 안에서 고름)·보존 문서 때문에 비율과 무관하게 남긴 단위 수. 이 이름은 부분집합을 켠 clean 에만 있음(끄면 키가 없음 — 0·null 과 다름)",
        "prep.sample": "{limit, units_in, units_taken, select_units_in, select_units_taken, registry_units_added, risk?, no_extrapolation?} — 표본 실행의 문서 수(units_*)·고르는 단위 수. null = 전체 실행",
        "prep.extrapolated_full": "{basis{by, ratio, inherited}, wall_seconds, peak_rss_mb, memory_rule, base_rss_mb, fixed_seconds?, fixed_rss_mb?} — 전체 실행 예상(공통 §A3). null = 전체 실행 또는 외삽 불가",
        "prep.wall_seconds": "실행 시간(초) — 산출물 정체성 밖",
        "prep.peak_rss_mb": "최대 메모리(MB) — clean 은 이 프로세스, cross 는 이 프로세스와 작업자 프로세스를 합친 값(공유 쪽을 나눠 센 PSS 의 표본 최댓값) — 산출물 정체성 밖",
        "prep.test_knobs": "{PMODEL_PREP_BREAK: <값>} — 시험 손잡이 env 가 켜진 실행. null = 꺼짐(제품 실행)",
    },
}  # GENERATED
