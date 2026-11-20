"""`logs/measures_meaning.json` 의 내용 — tool.toml `[measures]` 줄 주석의 **기계적 사본**(docs/tools/ingest.md §2.6).

정본은 tool.toml 이다. 손으로 쓴 설명을 더하지 않는다. 사본(`MEASURES_MEANING`)은 `from_tool_toml()` 이 만든 값을
그대로 박아 둔 것이고(도구는 실행 때 tool.toml 을 읽지 않음 — 설치본에는 tool.toml 이 없을 수 있음), 둘이 같은지는
`python -m pmodel_ingest toolspec --check` 와 개발 시험이 본다. 다르면 `toolspec --sync-copies` 로 다시 만든다.
산출물 쪽(raw·text·qa)에 따라 내용을 바꾸지 않는다 — 쪽은 raw_side·qa_side·both 가 정한다.
"""
from __future__ import annotations

import re
import tomllib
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
        ln = lines[j]
        m = _NAME_LINE.match(ln)
        if m:
            last = m.group(1)
            names[last] = (m.group(2) or "").rstrip()
        else:
            c = _comment(ln)
            if c is not None and last is not None:
                names[last] = (names[last] + "\n" + c.strip()).strip("\n")
        j += 1
    side_note: list[str] = []
    k = j + 1
    while k < len(lines) and _comment(lines[k]) is not None:
        side_note.append(_comment(lines[k]) or "")
        k += 1
    sect = tomllib.loads(text)["measures"]
    return {
        "값의_뜻": pre,
        "names": names,
        "쪽": side_note,
        "raw_side": list(sect.get("raw_side", [])),
        "both": list(sect.get("both", [])),
        "qa_side": list(sect.get("qa_side", [])),
        "since": dict(sect.get("since", {})),
    }


# ── 생성된 사본(손으로 고치지 않는다 — toolspec --sync-copies) ─────────────────
MEASURES_MEANING: dict[str, Any] = {
    "값의_뜻": [
        "모두 필수. measures.json 의 키 집합 = 이 names(빠져도 남아도 postcheck artifact.measures_present 실패) — 값만 두고 설명 키는 두지 않음.",
        "설명의 정본은 이 줄 주석과 docs/tools/ingest.md §2.6(logs/measures_meaning.json 은 편의 사본, content_id 밖).",
        "값의 뜻: **null = 재지 않음(이 원천·산출물에 해당 없음)**, 0 = 쟀더니 0, dict 측정은 잰 경우 빈 dict 가 「쟀는데 없음」.",
        "**null 이 되는 경우(닫힌 목록 — 이 밖에서는 자기 쪽 measure 는 언제나 값을 가짐, 0·빈 dict 포함)**:",
        "  ① 자기 쪽이 아닌 measure(아래 raw_side·both) ② attach_* ⇔ params.attachments = null ③ join_* ⇔ params.join = null",
        "  ④ render_amend_tags_moved ⇔ params.amend_tags = null(inline 이면 0) ⑤ records_history_excluded ⇔ params.history_versions = null(include 면 0)",
        "  ⑥ records_out_of_scope_excluded ⇔ params.out_of_scope_subsets 가 빔(include 면 0) — 계약 판 5.",
        "  ⑦ sample·extrapolated_full ⇔ params.sample = null ⑧ records_register_only_excluded ⇔ params.register_only = false 이고 register_only_subsets 가 빔 — 계약 판 7.",
        "  ⑨ records_language_register_only ⇔ params.languages_allowed = null — 계약 판 10.",
        "  ⑩ qa_language_index ⇔ params.language_index = null — 계약 판 11(qa 쪽인데 null 이 되는 예외).",
        "  ⑪ qa_language_script ⇔ params.language_script_subsets 가 빔 — 계약 판 12(§17.5, qa 쪽 예외 둘째).",
        "  ⑫ json_repairs·qa_file_shapes ⇔ params.adapter 가 bench_items 가 아님 — 계약 판 13(§18.5; json_repairs 는 both 라 raw·text·qa 모두, qa_file_shapes 는 qa 쪽).",
        "  그 밖의 render_* 는 그 구조가 없는 어댑터에서도 렌더 공통 경로가 세므로 0(예: law 의 render_empty_headings_dropped = 0).",
        "  qa_* 는 qa 쪽(qa_side)이라 raw·text 의 measures.json 에서는 ① 로 null, qa 산출물에서는 언제나 값(그 kind 가 없으면 0·빈 dict).",
        "  문서 쪽의 documents_by_role·embedded_context_occurrences 는 QA 지문이 없는 어댑터에서도 값(qa_context 0).",
        "이름 접두는 모두 `ingest.`(도구 이름). 도구는 판정하지 않음(C3)."
    ],
    "names": {
        "ingest.input_files": "찾은(표본 실행이면 고른) 텍스트 원천 파일 수 — 잡파일 포함, 첨부 제외(= ingest.ledger 의 files_registered, 판 7)",
        "ingest.input_bytes": "",
        "ingest.records_read": "원천 레코드 수(법령·행정규칙 = 파일당 1, 판례 = parquet 행, QA 어댑터 = ingest.md §2.1 표의 레코드 단위). 판 5 부터 records_* 넷은 both.\nraw 단계가 세고 text·qa 산출물은 같은 값을 옮김(읽지 못한 파일은 레코드 1 로 셈) — 산출물마다 같은 값",
        "ingest.records_parse_error": "레코드를 읽지 못한 수(문서·QA 기록을 내지 않음). **산출물마다 값이 다를 수 있음**: raw = raw 단계 판정(파일째 못 읽은\n레코드, raw_files 행에 flag parse_error), text·qa = raw 판정 + 그 단계에서 렌더·파싱하다 읽지 못한 레코드(판례 행처럼\n파일 안 단위 — 파일 단위인 raw_files 행에 표시할 수 없어 그 산출물의 logs/render_stats.json·logs/qa_stats.json 의 parse_errors 에 목록).\n수지 검사(record_document_closure·qa_record_closure)는 그 산출물의 값을 씀",
        "ingest.records_history_excluded": "history_versions = register_only 로 문서를 내지 않은 연혁 판 레코드 수(raw_files exclude_reason noncurrent_version)",
        "ingest.records_out_of_scope_excluded": "out_of_scope_mode = register_only 로 문서·QA 기록을 내지 않은 범위 밖 하위의 레코드 수(raw_files exclude_reason out_of_scope)",
        "ingest.documents": "쓴 문서 수",
        "ingest.documents_by_kind": "{doc_kind: n}",
        "ingest.documents_by_role": "{corpus: n, qa_context: n} — metadata.doc_role 별 문서 수(qa_context 는 CPT 에 쓰지 않음, D2-0061 ④)",
        "ingest.embedded_context_occurrences": "QA 레코드 안에서 지문이 나온 횟수(중복 포함). documents_by_role.qa_context 와의 차이 = 한 벌로 접은 사본 수.\n문항이 하나도 딸리지 않은 지문 단위는 지문이 아니므로 세지 않음(아래 embedded_contexts_without_items)",
        "ingest.embedded_contexts_without_items": "계약 판 6: QA 레코드 안 지문 단위(016·151 문단 등, 어댑터 표의 지문 문서 키) 중 문항이 하나도 없어 지문 문서를\n내지 않은 수(출현 단위, 중복 포함). 고아 지문 금지(qa_context_documents)를 지키느라 버린 원천 텍스트를 census 에 보임.\ntext 쪽 — QA 지문이 없는 어댑터는 0",
        "ingest.unrendered_source_chars": "{원천 필드: 글자 수} — 읽었으나 어떤 문서에도 넣지 않는 텍스트 필드(개정문·제개정이유 등)",
        "ingest.source_text_chars": "렌더에 들어간 원천 텍스트 필드의 코드포인트 합(NFC 후)",
        "ingest.text_chars": "렌더 결과 text 의 코드포인트 합",
        "ingest.text_chars_by_kind": "{doc_kind: n}",
        "ingest.cdata_markers_removed": "지운 CDATA 표지 수(정규화 1)",
        "ingest.html_entities_unescaped": "푼 HTML 엔티티 수(정규화 3)",
        "ingest.path_nfc_collisions": "디스크 이름 둘이 같은 NFC 경로로 겹친 수(raw). 둘째부터 id 에 ~<실제 이름 해시 8자>",
        "ingest.route_counts": "§13.2 by_canonical_format 경로 배정 — route 값별 파일 수(값 없음은 문자열 키 \"null\"). route_assignment=none 이면 null",
        "ingest.convert_counts": "§13.2 by_canonical_format 경로 배정 — convert(bool·None) 값별 파일 수. route_assignment=none 이면 null",
        "ingest.relevance_tier_meta_counts": "kci_meta — 메타 전용 관련성 등급(A/B/C/X) 값별 파일 수 + c_included_by_domain. 해당 없으면 null",
        "ingest.meta_join": "kci_meta — 메타 조인 결과 집계(pdf_files·matched·rows_without_file·deleted·lang·lang_unmapped·primary_domain_missing). 해당 없으면 null",
        "ingest.nfc_changed_records": "NFC 로 바뀐 레코드 수",
        "ingest.nfc_changed_by_class": "{cjk_compat_ideograph, other} — 한자 호환 글자가 통합 글자로 바뀐 것을 따로 셈",
        "ingest.triage_flag_counts": "문서 {flag: n}",
        "ingest.exclude_reason_counts": "문서 {exclude_reason: n}(empty_body·body_in_attachment). 빈 응답 스텁은 문서가 아니므로 raw_exclude_reason_counts 의 response_stub",
        "ingest.dup_groups": "문서 정확 중복 묶음 수(크기 ≥ 2)",
        "ingest.dup_documents": "그 묶음에 든 문서 수",
        "ingest.raw_entries": "raw_files 행 수",
        "ingest.raw_bytes": "",
        "ingest.raw_by_format": "{format: n}",
        "ingest.raw_flag_counts": "raw {flag: n}",
        "ingest.raw_exclude_reason_counts": "raw {exclude_reason: n}",
        "ingest.raw_dup_groups": "sha256 같은 행 묶음 수(크기 ≥ 2)",
        "ingest.attach_index_rows": "첨부 색인 행 수(첨부 색인이 없는 원천은 null)",
        "ingest.attach_rows_missing": "디스크에 없는 색인 행 수(행으로 등록하지 않고 목록은 attach_rows_missing_list)",
        "ingest.attach_rows_missing_list": "[{flSeq, path}] — 소수라 measure 에 그대로",
        "ingest.attach_unindexed_files": "디스크에 있으나 색인에 없는 파일 수(flag unindexed 로 등록)",
        "ingest.attach_sha256_mismatch": "색인에 적힌 sha256 과 바이트에서 계산한 값이 다른 행 수",
        "ingest.attach_noncanonical": "HWP 짝이 있어 canonical = false 가 된 PDF 수",
        "ingest.render_heading_fallback": "조문 머리 「제N조(…)」를 본문에서 못 찾아 필드로 지은 수",
        "ingest.render_box_table_fallback": "괘선 표를 GFM 으로 못 바꿔 코드 블록으로 둔 **표 구간** 수(= render_table_fallback_by_reason 값의 합).\n별표·부칙·조문(항·호·목 안) 모든 본문 필드의 표 구간. 계약 판 3 까지의 이름은 render_annex_table_fallback",
        "ingest.render_html_table_flattened": "HTML 표를 GFM 이 아니라 칸 글자 줄로 편 수(병합·1열·1행·표 안의 표)",
        "ingest.render_table_fallback_by_reason": "{merged_columns, ambiguous_rows, text_on_rule, merged_rows, too_small, text_loss}: 표 구간마다 가장 앞선 어긴 조건 하나\n(모든 본문 필드의 괘선 표 구간. 한 줄짜리 구간 — 가로선 한 줄 포함 — 은 too_small)",
        "ingest.render_empty_headings_dropped": "판례 전문의 값 없는 【 】 표제를 싣지 않은 수",
        "ingest.render_items_unsplit": "호·목 경계를 원천에서 복원할 수 없어 항 안에 이어 둔 조문 수(admrul)",
        "ingest.render_amend_tags_moved": "본문에서 metadata 로 옮긴 개정 꼬리표 수(amend_tags = metadata 일 때)",
        "ingest.doc_id_collisions_resolved": "원천 키가 겹쳐 접미사로 가른 문서 id 수",
        "ingest.join_unmatched": "join 에서 짝을 못 찾은 레코드 수(join 없는 원천은 null)",
        "ingest.join_empty_values": "{필드: 짝은 찾았으나 값이 빈 레코드 수} — 보조 색인의 값 결손을 짝 실패와 따로 셈",
        "ingest.render_escaped_lines": "원천 문자열을 구조로 읽히지 않게 역슬래시를 넣은 수 — CommonMark 헤딩 모양(줄머리 공백 0~3 + `#`1~6개 +\n공백·탭·줄끝), 울타리 모양(줄머리 공백 0~3 + ``` 또는 ~~~), setext 밑줄 모양(= 또는 - 만 1개 이상인 줄),\n수평선 모양(*·_·- 중 한 종류만 3개 이상인 줄),\n표 구분 줄 모양의 줄머리 `|`, 줄 어디서든 `<!--`(→ `<\\!--`). dialect.md_v1_syntax (a)~(d) 를 원천과 무관하게 보장",
        "ingest.dialect_foreign_syntax": "원천 문자열 안의 허용 외 문법 모양 → 줄 수. 키(닫힌 목록): emphasis, link, image, footnote_ref, inline_code,\nblockquote, html_tag, html_entity, cdata_marker, pipe_line — 거부하지 않고 셈",
        "ingest.qa_items_read": "원천에서 읽은 QA 문항 수(문항 단위 = 어댑터 표, 1 원천 레코드 = 문항 N). 범위 밖 제외 레코드의 문항은 들지 않음",
        "ingest.qa_records": "쓴 QA 기록 수(exclude_reason 이 있는 것 포함) — qa_item_closure 로 qa_items_read 와 같음",
        "ingest.qa_by_kind": "{kind: n}",
        "ingest.qa_by_subset": "{metadata.subset: n} — 어댑터의 하위(파일 묶음·QA 유형) 별",
        "ingest.qa_by_context_mode": "{embedded, ref, none: n}",
        "ingest.qa_by_src_split": "{train, val, test, none, unknown: n} — 원천 split 은 기록만(D2-0061 ②)",
        "ingest.qa_groups": "고유 group_id 수",
        "ingest.qa_per_doc": "{p50, p90, max} — doc_ref.doc_id 하나에 딸린 QA 기록 수(해결된 것만). 해결된 것이 없으면 세 값 모두 0",
        "ingest.qa_doc_ref_resolved": "doc_ref.resolved = true 인 QA 기록 수",
        "ingest.qa_doc_ref_unresolved": "doc_ref 가 있으나 resolved = false 인 수(flag doc_ref_unresolved)",
        "ingest.qa_split_conflict_docs": "원천 split 양쪽(train·val·test 중 둘 이상)에 걸친 원천 문서(doc_ref.src_value) 수",
        "ingest.qa_verifiable_by_kind": "{kind: n} — 규칙으로 채점할 수 있는 kind(boolean·choice·span·unanswerable·label·relation·graded)의 exclude 없는 기록 수",
        "ingest.qa_source_offset_invalid": "원천 오프셋이 원천 문자열에서 이미 맞지 않은 스팬·근거 수(재계산 전, ingest.md §4.5 ①)",
        "ingest.qa_span_verified": "렌더 본문으로 옮겨 text[start:end] 가 같음을 확인한 스팬 수(answer.spans + plausible_spans)",
        "ingest.qa_offsets_by_method": "{mapped, searched: n} — 옮긴 방법별 오프셋 수(스팬 + 찾은 근거 발췌). 값 합 = qa_span_verified + qa_evidence_located\n(계약 판 6 에서 qa_span_by_method 를 개명 — 찾은 근거도 세므로, D2-0072 ⑤). qa_flag_counts·qa_exclude_reason_counts 는 기록 수, qa_span_*·qa_evidence_* 는 스팬·발췌 수",
        "ingest.qa_span_relocate_failed": "옮기지 못한 스팬 수(답 스팬 실패는 exclude_reason, 그럴듯한 오답 스팬 실패는 flag 만 — ingest.md §4.5 ④)",
        "ingest.qa_evidence_located": "문서에서 찾아 오프셋을 단 근거 발췌 수",
        "ingest.qa_evidence_unlocated": "찾지 못한 근거 발췌 수(오프셋 null, flag evidence_unlocated). 판 13(§18.3 ⑧): bench_items 의 supporting_precedents(문항과 함께 배포된 근거 — 찾을 지문 문서가 없음)는\n「찾다 못 찾음」이 아니므로 located·unlocated 어디에도 넣지 않음(qa_evidence_chars 에는 셈)",
        "ingest.qa_answer_position_hist": "{kind: {src_pos: n}} — choice 의 정답 위치, graded 의 허용(label 1) 위치, preference 의 1위 후보 위치. 위치 편향을 보이게",
        "ingest.qa_label_cardinality": "{원천 필드: {n_unique, top_ratio}} — 어댑터 표가 범주형으로 적은 metadata.src 필드와 answer.label·labels 의 고유값 수·최빈값 비율",
        "ingest.qa_question_chars": "{p50, p90, max} — prompt.question(없으면 instruction) 코드포인트",
        "ingest.qa_answer_chars": "{p50, p90, max} — answer.text 코드포인트(answer.text 가 있는 기록만, 없으면 세 값 모두 0)",
        "ingest.qa_evidence_chars": "{p50, p90, max} — 근거 발췌 코드포인트(근거가 없으면 세 값 모두 0)",
        "ingest.qa_flag_counts": "QA {flag: n}",
        "ingest.qa_exclude_reason_counts": "QA {exclude_reason: n}",
        "ingest.qa_dup_groups": "QA 정확 중복 묶음 수(크기 ≥ 2, 판정 = ingest.md §5.2)",
        "ingest.qa_id_collisions_resolved": "원천 문항 id 가 겹쳐 접미사로 가른 QA 기록 수",
        "ingest.qa_records_without_output": "제외되지 않았는데 문항도 문서도 내지 않은 원천 레코드 수(예: 문항 목록이 빈 115 쟁점 파일) — 지우지 않고 수지에 보임",
        "ingest.qa_by_origin": "판 7: {metadata.origin_method: n} — exclude_reason 이 있는 것 포함 모든 기록",
        "ingest.qa_dialogue_messages": "판 7: {p50, p90, max} — kind = dialogue 기록의 메시지 수(대화 기록이 없으면 세 값 모두 0)",
        "ingest.qa_messages_by_role": "판 7: {role: n} — 대화 메시지의 role 별 수(대화 기록이 없으면 {})",
        "ingest.qa_role_unmapped": "판 7: {원천 화자 값: n} — 어댑터 대응표 밖이라 role = other 로 실은 발화(없으면 {})",
        "ingest.qa_language_index": "판 11(§16.4): {index_files, index_rows, index_keys, records_judged, matched_one, matched_multi, unmatched, emitted} — language_index 의 셈\n(index_keys = 서로 다른 NFC 글 수, records_judged = 대상 하위의 판정한 레코드, matched_multi = 글 하나가 언어 둘 이상, emitted = 목록 안이라 낸 레코드;\nrecords_judged − emitted 가 records_language_register_only 의 그 하위 몫). null ⇔ language_index = null(닫힌 목록 ⑩)",
        "ingest.qa_language_script": "판 12(§17.5): {records_judged, no_letters, below_ratio, emitted} — language_script_subsets 하위의 글자 판정 셈(records_judged = 판정한 레코드,\nno_letters = 글자 없음, below_ratio = 허용 글자 비율 < 0.5, emitted = 낸 기록; records_judged − emitted 가 records_language_register_only 의 그 하위 몫).\nnull ⇔ language_script_subsets 가 빔(닫힌 목록 ⑪)",
        "ingest.qa_file_shapes": "판 13: {모양: {files, records}} — 문항을 읽은 파일의 모양(ingest.md §18.2 닫힌 목록 일곱 + 판 18 authored_items + 판 19 넷(§25) = 열둘)별 파일 수·읽은 레코드 수(표본이면 앞 rows_per_file 개까지).\nnull ⇔ 어댑터가 bench_items 가 아님(닫힌 목록 ⑫)",
        "ingest.ledger": "판 7(both): 손실 장부의 ingest 몫 {files_located, files_sampled_out, files_registered, files_excluded{junk_file}, files_read,\nrecords_read, records_excluded{parse_error, response_stub, noncurrent_version, out_of_scope, register_only, register_only_language, duplicate_record, declared}, records_emitted,\nrecords_without_output, units_emitted{documents|qa_records}}. 파일 칸 = 텍스트 원천 파일(첨부 제외)이고 세 산출물에서 같음.\n레코드 칸은 산출물마다 자기 단계 몫. 판 10(§12.5): records_emitted = **그 산출물에 단위를 하나 이상 쓴 레코드** 하나의 뜻 —\ntext = 문서를 낸 레코드, qa = 문서 또는 QA 기록을 낸 레코드(qa_record_closure 셈과 같음 — D2-0253 ①; 지문 없는 QA 원천의 text 장부는 emitted 0·나머지 without_output),\nraw = 제외 칸 밖 레코드 전부(raw 의 단위는 파일 행이라 레코드는 그 행에 실려 넘어감, units_emitted = {}). 판 9 까지의\n「qa 어댑터의 text 는 qa 단계와 같은 셈」 예외는 없앰. records_excluded 에 판 15 사유 declared(선언한 기록 제외 — text·qa 가 그 수, raw 는 0) · 판 14 사유 duplicate_record(재배열 판과 글이 같은 구매도서 문단 — text 쪽만 값, raw 는 언제나 0; 판 13 까지의 장부에는 키가 없음 = 0) · 판 10 사유 register_only_language — 닫힌 목록 키는 모든 장부에 다 둠(raw 는 언제나 0, languages_allowed = null 이면 0 — D2-0253 ②).\nrecords_excluded.parse_error = 그 산출물의 records_parse_error. 보존식은 ingest.md §12.5",
        "ingest.sample": "판 7(both): {mode: files|fraction, value, files_located, bytes_located, files_sampled, bytes_sampled, byte_ratio} — 표본 실행만(아니면 null).\n판 9: + {rows_per_file, records_in_sampled_files, records_unread} — rows_per_file 이 없으면 셋 다 null(ingest.md §14.4)\n판 10: + records_read(고른 파일에서 읽은 레코드 수 — 언제나 값; 실행 끝 화면의 「읽은 N」, spine 공용 이름 규약 <도구>.sample — §15.4)\n판 11: + {row_bytes_in_sampled_files, row_bytes_read} — 행 길이 보정의 자(§12.4): parquet = 행 그룹 메타데이터의 비압축 크기(total_byte_size)\n— 고른 파일 전부 / 읽은 행(다 읽은 행 그룹은 전부, 일부만 읽은 행 그룹은 그 안 읽은 행 비율로 안분), jsonl = 줄 바이트(고른 파일 크기 / 읽은 줄).\nrows_per_file 이 없거나 JSON 배열(square)이면 둘 다 null\n판 14: + by_glob({location glob: 고른 파일 수}) — 표본 files·fraction 을 glob 마다 따로 고르는 어댑터(json_records·register_files)만 값(합 = files_sampled), 그 밖은 null. 판 13 까지의 산출물에는 키가 없음(없으면 null 로 읽음)",
        "ingest.extrapolated_full": "판 12(both, ingest.md §12.4 「외삽 식」이 정본 — 이 주석은 요약): {basis, multiplier, fixed_seconds, wall_seconds} — 표본 실행만(아니면 null).\n★ 판 12(사람 결정 D2-0256 — §17.2): 메모리 외삽을 뺌(판 11 의 rss_base_mb·rss_delta_mb·work_factor·peak_rss_mb 와 basis 의 +hw 없음 — 시간만).\nmultiplier: raw = 1 / byte_ratio(파일 바이트 전부를 해시, basis \"bytes_linear\"),\ntext·qa = (1 / byte_ratio) × q — rows_per_file 이 없으면 q = 1(basis \"bytes_linear\"), 있으면 q = row_bytes_in_sampled_files / row_bytes_read\n(basis \"bytes_rowbytes_linear\" — 행 길이 보정), 그 둘이 null 이면 q = records_in_sampled_files / max(records_read, 1)(basis \"bytes_records_linear\").\nwall_seconds = fixed_seconds + (그 단계 시간 − fixed_seconds) × multiplier — fixed_seconds = 표본 크기와 무관한 몫(언어 색인 짓기, 없으면 0).\n★ 단계 시간만(청크 처리·병합·쓰기): precheck·기동·후검사는 빠짐(후검사·실행 전체 예상은 run 상태 파일 timings·run_estimate — §16.3),\n청크 병렬 이득을 넣지 않은 선형 추정(표본의 청크가 워커보다 적으면 전체 실행이 더 빠를 수 있음 — 상한 쪽)\n★ 판 15(ingest.md §21.4, D2-0273·D2-0275): fixed_seconds = 단계 시작~첫 레코드 처리 시작(워커 최솟값, time.monotonic — 언어 색인 짓기·풀 기동·청크 계획 포함, 레코드 0 단계는 단계 시간 전체)로 뜻이 넓어짐.\n판 15(D2-0276): 행 단위 표본(rows_per_file)의 text·qa 는 모든 형식에서 변동 몫을 **읽기**(청크 시작~첫 레코드 처리 시작의 비 × 1/byte_ratio × 고른 파일 전체 바이트 / 읽은 행 그룹·줄 바이트)와\n**짓기**(× 1/byte_ratio × 고른 파일의 레코드 수 / 읽은 행 수)로 가름 — basis = bytes_parse_rows_build, 키 parse_seconds·build_seconds 를 더하고 multiplier = 짓기 몫 배율(판 11 의 q 식을 대체).\n행 단위 표본이 아니거나 raw 는 bytes_linear. ingest.sample.row_bytes_* 는 읽은 **행 그룹 통째**의 바이트(안분하지 않음)",
        "ingest.peak_rss_mb": "판 7(both, 판 12 에도 남음 — 실측만, 외삽 짝 없음 §17.2): 그 산출물까지 실행의 최대 상주 메모리(MB) = **한 프로세스 최대**(본 프로세스와 끝난 워커 각각의 고수위 중 가장 큰 하나 — getrusage,\n프로세스 합이 아님 — 판 11 에서 이름 뜻을 적음). 언제나 값. 단계를 넘어 누적되는 고수위라 뒤 단계 값 ≥ 앞 단계 값",
        "ingest.records_register_only_excluded": "판 7(both): register_only(원천 전체) 또는 register_only_subsets(하위)로 등록만 한 레코드 수(raw exclude_reason register_only)",
        "ingest.records_language_register_only": "판 10(both): languages_allowed 밖 언어라 기록을 내지 않고 등록만 한 레코드 수 — text·qa 는 그 수, raw 는 0(언어를 보지 않고 넘김).\noasst2 는 assistant 레코드만 셈(prompter 레코드는 원래 기록을 내지 않음 — qa_records_without_output). 수 하나만 냄 —\n언어 값별 분포는 census 범주형(qa_label_cardinality 의 language_code·lang)이 낸 기록에서 셈(§15.2)",
        "ingest.json_repairs": "판 13(both): {files, strings} — 삼중 따옴표를 JSON 글로 바꿔 고쳐 읽은 JSON 파일 수·바꾼 글 수(bench_items 만 — raw 단계가 세고 text·qa 가 같은 값을 옮김; 고쳐도 읽지 못한 파일은 세지 않음,\nraw parse_error). null ⇔ 어댑터가 bench_items 가 아님(닫힌 목록 ⑫, ingest.md §18.3 ②)",
        "ingest.records_declared_excluded": "판 19: 원천 칸 거름(record_filters)으로 뺀 것도 여기(거름이 있는 run 만 by_reason 에 out_of_scope_origin 칸). 판 15(both, ingest.md §21.2): 선언한 기록 제외(파라미터 record_exclusions)로 QA 기록·지문 문서를 내지 않은 레코드 {total, by_reason{answer_conflict, duplicate_item}, by_decision{<D2-NNNN>: n}, ids[](src_item_id 코드포인트 순)}.\ntext·qa = 이 단계가 실제로 뺀 것(표본이면 읽은 행 안), raw = 0 값 dict(키는 같고 total 0·ids []). null ⇔ record_exclusions 가 빔(닫힌 목록 ⑬). 장부 records_excluded.declared = total",
        "ingest.wall_seconds": "그 산출물을 만든 단계의 시간(raw 단계 / text 단계 / qa 단계) — 후검사·precheck·기동은 빠짐(판 11 에서 적음). status.json 의 seconds(실행 전체)와 다름"
    },
    "쪽": [
        "산출물별 쪽(모든 산출물의 measures.json 은 names 전부를 키로 가짐). 자기 쪽이 아닌 measure 는 null.",
        "raw_files 쪽 = raw_side, qa_jsonl 쪽 = qa_side, 모든 산출물 = both(이름은 산출물이 둘이던 판 4 까지의 것 그대로), text_jsonl 쪽 = 그 나머지.",
        "자기 쪽 안의 null 은 위 닫힌 목록 ②~⑪ 뿐."
    ],
    "raw_side": [
        "ingest.input_files",
        "ingest.input_bytes",
        "ingest.raw_entries",
        "ingest.raw_bytes",
        "ingest.raw_by_format",
        "ingest.raw_flag_counts",
        "ingest.raw_exclude_reason_counts",
        "ingest.raw_dup_groups",
        "ingest.path_nfc_collisions",
        "ingest.route_counts",
        "ingest.convert_counts",
        "ingest.relevance_tier_meta_counts",
        "ingest.meta_join",
        "ingest.attach_index_rows",
        "ingest.attach_rows_missing",
        "ingest.attach_rows_missing_list",
        "ingest.attach_unindexed_files",
        "ingest.attach_sha256_mismatch",
        "ingest.attach_noncanonical"
    ],
    "both": [
        "ingest.wall_seconds",
        "ingest.records_read",
        "ingest.records_parse_error",
        "ingest.records_history_excluded",
        "ingest.records_out_of_scope_excluded",
        "ingest.ledger",
        "ingest.sample",
        "ingest.extrapolated_full",
        "ingest.peak_rss_mb",
        "ingest.records_register_only_excluded",
        "ingest.records_language_register_only",
        "ingest.json_repairs",
        "ingest.records_declared_excluded"
    ],
    "qa_side": [
        "ingest.qa_items_read",
        "ingest.qa_records",
        "ingest.qa_by_kind",
        "ingest.qa_by_subset",
        "ingest.qa_by_context_mode",
        "ingest.qa_by_src_split",
        "ingest.qa_groups",
        "ingest.qa_per_doc",
        "ingest.qa_doc_ref_resolved",
        "ingest.qa_doc_ref_unresolved",
        "ingest.qa_split_conflict_docs",
        "ingest.qa_verifiable_by_kind",
        "ingest.qa_source_offset_invalid",
        "ingest.qa_span_verified",
        "ingest.qa_offsets_by_method",
        "ingest.qa_span_relocate_failed",
        "ingest.qa_evidence_located",
        "ingest.qa_evidence_unlocated",
        "ingest.qa_answer_position_hist",
        "ingest.qa_label_cardinality",
        "ingest.qa_question_chars",
        "ingest.qa_answer_chars",
        "ingest.qa_evidence_chars",
        "ingest.qa_flag_counts",
        "ingest.qa_exclude_reason_counts",
        "ingest.qa_dup_groups",
        "ingest.qa_id_collisions_resolved",
        "ingest.qa_records_without_output",
        "ingest.qa_by_origin",
        "ingest.qa_dialogue_messages",
        "ingest.qa_messages_by_role",
        "ingest.qa_role_unmapped",
        "ingest.qa_language_index",
        "ingest.qa_language_script",
        "ingest.qa_file_shapes"
    ],
    "since": {
        "ingest.json_repairs": 13,
        "ingest.qa_file_shapes": 13,
        "ingest.records_declared_excluded": 15
    }
}  # GENERATED
