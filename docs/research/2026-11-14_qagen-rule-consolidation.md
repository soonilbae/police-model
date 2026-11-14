# qagen 거름 규칙 정리 제안 (D2-0468 ⑤)

작성 2026-11-14 · 대상 `tools/qagen` 판 3.3(qakit qk-9) · 성격: 분석·제안만(제품 코드·시험·장부 수정 없음, 사람 확인 뒤 구현)

측정 스크립트와 결과 파일: `/home/knpu/.claude/jobs/e23e1d7f/tmp/ruleqa/` (원격 호출 없음. 판 3.2 코드는 `git archive 51cf1f9` 를 그 폴더 `v32/` 에 풀어 같은 스크립트로 돌림).

## 0. 한눈에 보기

1. 규칙은 모두 **59줄**(후보 거름 21 · 배정 8 · C1 검사 22 · 판정 점검 8). 제안: 유지 42 · 통합 8 · 삭제 2 · 기록만 4 · 판 3.3 되돌림 3.
2. 판 3.3 에서 통과가 326 → 271 로 줄어든 가장 큰 원인은 **남기기로 한 「주제 이름」 안내 자체의 부작용**입니다(되돌릴 응용 변경이 아님).
   - `qg.self_contained` 34 → 72: 증가분 대부분은 「법령 이름 없는 조항 번호」(24 → 65). 매뉴얼·교재의 머리글이 「제39조(…)」 꼴인데 이를 주제 이름으로 안내해 모델이 「제39조에서 …」 로 쓰기 때문(조항 머리글 안내를 받은 25칸 중 23칸이 이 검사로 탈락).
   - `qg.fact_preserve` 95 → 130: 증가분(+35)은 전부 「질문에만 있는 값」 중 **법령 이름·별표 번호·머리글 속 숫자**(이름 속 숫자 30 → 68건). 숫자 검사가 이름 속 숫자를 새 값으로 셈.
   - 같은 원인으로 `qg.answer_not_in_question` 도 24 → 44(정답 구절이 안내된 이름 속 낱말과 겹친 시도 2 → 26건).
   - 주제 안내가 붙은 277칸의 통과: 판 3.2 134 → 판 3.3 102(−32). 법령 이름 키 읽기 고침은 오히려 이득(해당 28칸 10 → 15).
3. 되돌릴 판 3.3 변경은 **식별형 응용(ident_*)·「또는」 갈래(or_condition)·그에 딸린 C1·프롬프트·skill** 이고, 법령명 키 읽기와 주제 이름 재료(attach_topics)는 남깁니다. 다만 주제 이름 **안내 문안과 숫자·정답 겹침 처리는 고쳐야** 합니다(§4).
4. 개발 묶음(두 감사자 라벨 180문항)에는 두 감사자 일치 엄격 결함이 **18건뿐**이고, 오래 전 표본(audit4)이 11건입니다. 정리 전후 적중·오탐 수는 낙관적인 참고값입니다(§5).

## 1. 규칙 전수 목록과 제안

「공용」 = `factcheck.py`·`gencore.py` 가 rephrase 와 바이트 같은 사본이라 고치면 두 도구에 영향. 「측정」 = 파일럿(판 3.3 / 판 3.2) 발동 수와 개발 묶음의 적중(두 감사자 일치 엄격 결함)·오탐(두 감사자 정상). 「소프트」 = 감사 라벨의 부가 표시(key_not_named·not_general_knowledge·application_weak)를 두 감사자가 함께 단 경우. 판 번호는 `git log -S`·README 판 메모로 확인.

### 1-1. 후보 거름 (`qakit.py` 전용 — 값 뽑기 `FC.values` 만 공용)

| # | 규칙(이유 이름) | 막는 것 | 판 | 측정 | 제안 |
|---|---|---|---|---|---|
| 1 | 문장 길이·메타 문장(`_META_SENT`·SENT_MIN/MAX) | 부칙·시행·개정 이력 문장 | 2.x | 장부에 안 세어짐 | 유지 |
| 2 | `garbled:*` 8종(broken_thousands·dangling_end·empty_article_ref·one_char_run·punct_run·revision_tag·scattered_digits·unclosed_bracket) | 추출이 깨진 글 | 3.0 | 파일럿 120문장. 개발: 적중 3(audit4) · 오탐 1 | 유지 |
| 3 | `sentence:case_outcome` | 주문·기각·소송비용 | 2.6 | 56. 개발: 오탐 4(소프트 4/4) | 유지 |
| 4 | `sentence:doc_number` + `number:doc_number` | 내부 공문 번호(문장 단위·값 단위 같은 정규식) | 2.6 | 7+5. 개발: 적중 1·오탐 1 | 통합(한 이유로) |
| 5 | `sentence:license_or_version` | 이용허락·판본 줄 | 2.6 | 1 | 유지(비용 0) |
| 6 | `sentence:caption` | 그림·표 이름 | 2.6 | 36. 개발: 오탐 3(소프트 3/3) | 유지 |
| 7 | `sentence:bibliographic` | 학술지 인용 꼴 | 2.8 | 8. 개발: 오탐 1(소프트 1/1) | 유지 |
| 8 | `sentence:case_fact:*` 12종(party·reference·fact_section·narrative·not_a_statement·party_in_reasoning·event_date·fact_finding·disposition·unbalanced_quote·research_participant …) | 개별 사건·사례·연구 참여자 사실 | 2.8 | 601문장. 개발(audit4): 적중 3 · 소프트 둘 다 13/14 | 통합(12 → 4 묶음 이름, 동작 같음) |
| 9 | `sentence:amends_other_law` | 다른 법령을 고치는 개정 문안 | 3.2 | 330문장(후보 −29). 개발: 갈림 1 | 유지(원리적) |
| 10 | `sentence:sibling_item_reference` | 형제 호를 가리키는 항목(한정 빠짐) | 3.2 | 8. 개발: 갈림 1 | 유지(관찰) |
| 11 | `number:*` 11종(citation·citation_page·citation_year·footnote_or_code·phone_or_id·short_year_fragment·zero_padded·conditional_word·amendment_marker·number_list·law_report_cite) | 값이 아닌 숫자 | 2.3~2.8 | 파일럿 citation 59·citation_year 64·citation_page 3·footnote_or_code 29·phone_or_id 19·short_year_fragment 28·doc_number 5·zero_padded 3·conditional_word 2. `amendment_marker` 는 판 3.1 에만 12(판 3.2 의 개정 문안 거름이 먼저 걸러 0). 개발: 오탐 1 | 통합(4 묶음) · `amendment_marker` 삭제 |
| 12 | 날짜·연도 6종(case_date·event_date·procedural_date·partial_date·year_list·year_range) | 사건·문서 날짜, 그림표 연도 | 2.5~2.8 | 6·25·0·0·9·6. 개발: 적중 1(year_range) · 오탐 1 | 통합(procedural·partial 은 0발동이라 case/event 에 흡수) |
| 13 | `anonymized_case_value`·`anonymized_subject`·`case_amount` | 익명 사례 시점·사건 금액 | 2.5·2.6 | 파일럿 0 · 개발 0 | 삭제(`case_fact` 가 문장째 먼저 거름. 삭제 뒤 같은 표본 슬롯 수 불변을 확인) |
| 14 | `study_specific_value`·`worked_example_value`·`number_enumeration` | 한 연구 수치·연습문제·나열 | 2.8 | 9·2·7. 개발: 오탐 1~2(소프트 2/2) | 유지 |
| 15 | `role_or_deictic_answer` | 「본법·동법·필자」 같은 지시어 정답 | 2.5 | 2 | 유지 |
| 16 | `generic_role_answer` | 「경찰관」「법원」 정답(비법령 갈래) | 2.6 | 3. 개발: 적중 0 · 오탐 2(소프트 없음) | 기록만 — 판 3.0 기준에서 주체는 지식이고, 감사 판 4 원 라벨 근거도 새 기준(audit6)에서 정상으로 바뀜 |
| 17 | 조각 이름 검사 4종: `fragment_answer:head/tail`(2.8) · `subject_phrase_ok`(2.3) · `definition_term_span`(2.3) · `name_phrase_problem`(3.3) | 「아직까지 전동킥보드」「이처럼 …」「이상과 같이 피의자」 같은 조각 정답·거짓 이름 | 2.3~3.3 | 파일럿 fragment 3(+정의 용어 6). 개발: **적중 1(a11 Q021, 두 감사자 일치)** · 오탐 1 | 통합(「온전한 명사구」 하나로). 판 3.3 의 `name_phrase_problem` 은 남김 — 판 3.2 에만 있던 슬롯 43 중 조각 이름 약 12 |
| 18 | `definition_by_list` | 「다음 각 목」 정의(내용이 아래 목록) | 2.8 | 3 | 유지 |
| 19 | `conclusion:case_specific` | 당사자·원심 결론 | 2.6 | 0 · 개발 0 | 삭제(`case_fact` 가 문장째 먼저 거름) |
| 20 | `multi_value:merged`·`merge_value_sets` | 범위·나열 수치를 한 정답으로 · 길면 전부 뺌 | 3.0 | 12 | 유지 |
| 21 | `statement_source_ok` | 끝맺지 않은 참거짓 근거 문장 | 3.0 | 장부에 안 세어짐 | 유지 |

### 1-2. 배정 단계(`qakit.assign_slots` 와 보조 함수)

| # | 규칙 | 막는 것 | 판 | 측정 | 제안 |
|---|---|---|---|---|---|
| 22 | 거짓 값 타당성 군: `alt_plausible`·`alt_inconsistent`·`year_sentence_guard`·`slot_swap_blocked`·`sibling_boundary`·`reject_swap_value_in_evidence` | 성립 불가 거짓 값(개발 엄격 결함 18 중 6이 이 갈래) | 2.6·2.8 | 개발: 이 갈래 엄격 결함 6건(audit4 4 · audit9 Q024 · audit11 Q021) 중 후보·배정 규칙이 걸러내는 것은 Q031(`year_range`)·Q021(`name_phrase_problem`)·Q024(같은 조각 낱말) | 통합(한 군으로 문서화)·유지 |
| 23 | `name_swap_supported`·같은 조각 안 낱말만 | 이웃 조각 이름으로 바꾼 거짓 | 3.2 | 개발: audit9 Q024 | 유지 |
| 24 | `case_value_swap_blocked` | 판례·사건 인용 문장의 수치 거짓 바꿈 | 3.3 | 판례 참거짓 6칸 소멸. 개발: 갈림 1(a11 Q017, 한 감사자) | 기록만(표본 하나·일치 적중 0) |
| 25 | `ambiguous_values` | 값이 둘로 갈리는 구절·값 질문 | 2.8 | 이미 기록만(`ambiguous_recorded`) | 유지(현 상태) |
| 26 | `cand_penalty` | 순위 낮춤(거르지 않음) | 2.6 | — | 유지 |
| 27 | `compare_spec`·`pick_situation`·`compare_holds`(값 비교 응용) | 적용 판단 응용의 상황 값·라벨 | 3.2 | 파일럿 응용 21칸/12통과. 개발 a9~a13 응용 36 중 결함 3(모두 a13) | 유지(되돌릴 바탕) |
| 28 | **`or_condition`**(`compare_spec` 의 `or_cond`) | 「A 또는 B」 갈래 | 3.3 | 응용 4칸이 모두 「예」로만 나옴(판 3.2 는 4칸 중 「아니오」 2). 개발: a13 Q011 결함(두 감사자 일치 — 이유 글이 「또는」 이라 잘못 설명) | **판 3.3 되돌림** |
| 29 | **`ident_spec`·`ident_slot_info`·`ident_normative`**(식별형 응용 자리) | 조건절 있는 규범 문장에서 주체·조치를 잘라 정답으로 | 3.3 | 파일럿 6칸 → 통과 1 · 응용 C1 탈락 3 · 자립 1 · 판정 탈락 1. 개발: a13 에 식별형 0문항(품질 미측정) | **판 3.3 되돌림** |

### 1-3. C1 검사 (`units.text_checks` 와 `qakit` 보조 함수)

| # | 검사(하위) | 막는 것 | 판 | 공용 | 측정(파일럿 시도 수 3.3 / 3.2 · 개발) | 제안 |
|---|---|---|---|---|---|---|
| 30 | `c1.call_limit·empty_form·refusal·think_leak·truncated` | 호출 한도·빈 출력·거절·생각 샘·잘림 | 2.x | gencore | 0 / 0 | 유지 |
| 31 | `c1.form_parse`(빈칸 표시 · 참거짓 정답 구절이 정확히 한 번 · 참거짓이 질문 꼴) | 형식 | 2.x | — | 30 / 24 | 유지 |
| 32 | `qg.span_in_source` + postcheck `qg.span_recompute` | 코드가 정한 정답 구간 변조 | 2.x | — | 0 / 0 | 유지(코드 몫 방어) |
| 33 | `qg.answer_not_in_question` 답 노출(`answer_in_question`) | 정답이 질문에 있음 | 2.x | — | 43 / 24 · 개발: 적중 1 | 유지(§4 의 안내 고침으로 증가분 해소) |
| 34 | `qg.answer_not_in_question` 종류 불일치(`answer_kind_problem`) | 묻는 것과 정답 종류 어긋남 | 3.3 | — | **1 / 0** · 개발: 갈림 1(a11 Q031) | 기록만 |
| 35 | `qg.no_context_attribution`(CONTEXT_PHRASES) | 「위 글에 따르면」류 | 2.x | — | 2 / 4 | 통합(36 의 지시어 검사로) |
| 36 | `qg.self_contained` 5하위: 너무 짧음 · 법령 이름 없는 조항 번호(`article_without_law`) · 풀리지 않은 지시어(`unresolved_deixis`, 패턴 20여 종) · 목록 참조 · 개별 사건 인물 | 옆 글에 기댐 | 2.5~2.8 | — | 72 / 34(조항 번호 65 / 24) · 개발: 적중 3 · 오탐 8(소프트 5) | 유지(§4 에서 우리 안내가 만든 조항 번호 증가 해소) |
| 37 | `qg.key_named` 법령 이름·조문 + 핵심어(역방향·응용) | 법령 질문이 이름을 안 부름 | 3.0 · **3.3 키 읽기 고침** | — | 판 3.2 는 법령 조각 64% 가 이름 없이 돌아 검사 skip. 개발: 법령 이름 5건 발동 = 모두 소프트 key_not_named 둘 다(엄격 정상 4) | 유지(고침 남김) |
| 38 | `qg.key_named` 별표 이름 안내 | 별표 질문이 별표 이름·표지를 부름 | 3.3 | — | 법령+별표 안내 47칸: 통과 19 → 22 | 유지(단 안내 속 「별표 2」 숫자를 36 의 숫자 검사에서 제외, §4) |
| 39 | `qg.key_named` 주제 이름(교재·논문·매뉴얼) | 개념·절 이름을 안 부름 | 3.3 | — | 17 / 0 · 개발: 주제 이름 발동 45건(적중 9·오탐 35·소프트 둘 다 9). `key_named` 전체(법령 이름 포함)를 빼도 결함 막힘이 14 → 13, 정상 막힘은 73 → 46 | 유지(고침 필요 — 사람이 정할 것 ①) |
| 40 | `qg.no_metadata_question` | 시행일·사건 번호·저자 등 서지 질문 | 2.x | — | 22 / 19. 파일럿 12칸 표본: 진짜 서지 8 · **오탐 약 6**(「지급결정일부터 14일」「심의회부 결정일로부터」의 `결정일`, 「미군이 발행하는」의 `발행`) | 유지(패턴 고침: `결정\s?일`·`발행` 은 조건 문맥이면 제외) |
| 41 | `qg.fact_preserve`(numbers·polarity·boundary_pairs·modality·proviso) | 질문·진술이 근거 문장에 없는 값·부정·양태를 더함 | 2.x | factcheck | 130 / 95. 숫자 건 중 **이름 속 숫자 68 / 30**, 그 밖 숫자 40 / 42, 부정 22 / 23 | 유지(§4: 질문의 법령 이름·별표 표지·주제 이름을 빼고 비교 — `qakit.question_fact_problems` 쪽이라 공용 수정 없음) |
| 42 | `qg.no_new_entities` | 원문에 없는 새 법령·조문 이름 | 2.5 | factcheck | 3 / 4 | 유지(틀린 지식 방어, 비용 0) |
| 43 | `qg.language_purity`(간체자·한국어 비율 3.2·외국 글자 · 형식: 각주·빈칸·끝맺음·괄호·두 문장·의문 끝맺음) | 깨진 글·형식 | 2.5·3.2 | factcheck 일부 | 19 / 25 · 개발: 적중 5(한국어 아님 2·서술어 2·의문 끝맺음 1) · 오탐 1 | 통합(이름만 「언어」·「형식」 둘로 나눔, 동작 같음) |
| 44 | `qg.application_ok` 형식(`application_problem`) | 짧은 상황 뒤 질문 꼴 아님·사건 고유 값 | 3.0 | — | 21 / 12 | 유지 |
| 45 | `qg.application_ok` 적용 판단(`application_judgment_problem`) | 상황만 씌운 조문 회상 | 3.2 | — | 개발: audit9 응용 12 중 12 걸림(소프트 weak 10) · 판 3.2·3.3 표본(audit11·13)에는 0 오탐 | 유지(가장 확실한 적중 규칙) |
| 46 | **`qg.application_ok` 식별형(`ident_judgment_problem`)** | 식별형 상황 점검 | 3.3 | — | 2 | **판 3.3 되돌림** |
| 47 | `qg.bm25_retrieve` | 역검색 순위 | 2.x | — | 판정 문턱 null(꺼짐), 순위만 기록 | 기록만(현 상태) |
| 48 | `qg.eval_match` | 차단목록 같은 줄 | 2.x | — | 0 / 0 | 유지(누출 방지) |
| 49 | `qg.dedup` | 8-그램 근접 중복 | 2.x | — | 2 / 2 | 유지 |
| 50 | C2 왕복 일치(`roundtrip_mismatch`)·인용 대조(`quote_missing`) | 코드 정답을 모델이 못 찾음·가짜 인용 | 2.x | gencore 일부 | 54+15 / 60+12 | 유지 |
| 51 | postcheck `qg.recheck`·`quotes_recheck`·`no_cross_duplicate`·`span_recompute` | 재현·계보 | 2.x | — | — | 유지 |

### 1-4. 판정 skill 점검 항목 (`qj-base` 판 10 · 8항목)

판정 도달 394건(판 3.3) / 460건(판 3.2) 에서 항목별 false: 아래 표. 감사 표본은 판정을 통과한 문항뿐이라 항목별 적중·오탐을 라벨로 잴 수 없고, 아래는 발동 수만입니다.

| # | 항목 | 막는 것 | 판 | 발동 3.3 / 3.2 (단독) | 제안 |
|---|---|---|---|---|---|
| 52 | `key_named` | 이름 없이 옆 글에 기댐 | 3.0 | 25 / 37 (10 / 14) | 유지(코드 검사와 역할 나눔: 코드 = 법령·핵심어, 판정 = 주제) |
| 53 | `general_knowledge` | 개별 사건·번호·서지 | 3.0 | 49 / 63 (34 / 37) | 유지(가장 큰 판정 탈락) |
| 54 | `answer_correct` | 정답·라벨 틀림 | 2.x | 21 / 23 (1 / 1) | 유지(판 3.3 의 「질문-답 종류」 문장은 34 와 함께 기록만) |
| 55 | `answer_whole` | 조각난 정답 | 3.0 | 23 / 30 (13 / 14) | 유지 |
| 56 | `grounded` | 원문에서 도출 불가 | 2.x | 19 / 9 (0 / 0) | 유지 |
| 57 | `natural_form` | 비문·형식 | 2.x | 5 / 4 (3 / 2) | 유지 |
| 58 | `conditions_kept` | 조건·경계어·한정어 왜곡 | 2.x | 27 / 21 (4 / 4) | 유지 |
| 59 | `application_judgment` | 응용에 적용 판단 | 3.2 | 1 / 1 (1 / 0) — C1(45)가 이미 21 건 거름 | 통합(45 와 한 기준으로 문서화, 식별형 문안 삭제) |

`ambiguous` 칸은 기록만(D2-0464)이라 규칙이 아님.

### 1-5. 공용 파일 의존(rephrase 영향)

`factcheck.py`: 값 뽑기(`values`·`value_counter`·`counter_diff`) · `negation_count`·`modality_classes`·`boundary_pairs`(41) · `check_no_new_entities`(42) · `foreign_script`·`check_format_artifacts`(43) · `break_fact`(판정 감도 표본). `gencore.py`: C1 공통(30)·호출 장부·인용 맞춤. **이 제안은 두 공용 파일을 고치지 않습니다** — 고칠 곳은 전부 `qakit.py`·`units.py`·skill 입니다.

## 2. 규칙별 실측 — 개발 묶음

### 2-1. 방법과 한계

- 묶음: audit4(60, audit6 새 기준 재채점 라벨) · audit9(40) · audit11(40) · audit13(40) = 180문항. audit5 는 다르게쓰기 표본이라 제외. 상태: **결함** = 두 감사자 엄격 일치 18 (audit4 11 · audit9 2 · audit11 1 · audit13 4), **갈림** 10, **정상** 152.
- 지금 코드의 `U.text_checks`(C1)를 문항 글에 직접 호출하고, 후보 규칙은 정답 구간·문장에 해당 함수를 호출. 판 3.2 코드도 같은 스크립트로 돌려 비교.
- 한계 1(생존 편향): 감사 표본은 **그때 규칙과 판정을 통과한 것**이라 그 전에 있던 규칙은 적중을 잴 수 없습니다. 새 규칙(판 3.2·3.3)과 오래된 표본(audit4)에서만 적중이 나옵니다.
- 한계 2: audit4 는 판 2.x 이전 산출이라 새 규칙에 훨씬 많이 걸리고, 슬롯이 사라진 35문항은 대역 슬롯(꼴·종류 추정)으로 C1 을 돌렸습니다. 대역 슬롯의 `qg.span_in_source`·참거짓 형식 건은 재현 오차라 뺐습니다.
- 한계 3: 모델이 쓴 원문은 audit9·11·13 은 저장된 호출 기록에서, audit4 는 시트 글에서 복원했습니다.

### 2-2. C1 검사 — 개발 묶음

| 검사 | 발동 | 적중(결함) | 갈림 | 오탐(정상) | 오탐 중 소프트 둘 다 | 단독 적중 |
|---|---|---|---|---|---|---|
| `qg.answer_not_in_question`(답 노출 / 종류) | 3 | 1 | 2 | 0 | — | 0 |
| `qg.application_ok`(형식·적용 판단) | 13 | 0 | 2 | 11 | 10 | 0 |
| `qg.fact_preserve`(숫자) | 3 | 0 | 1 | 2 | — | 0 |
| `qg.key_named` 전체 | 50 | 9 | 2 | 39 | 13 | 3 |
| 　법령 이름 | 5 | 0 | 1 | 4 | 4 | 0 |
| 　주제 이름 | 45 | 9 | 1 | 35 | 9 | 3 |
| `qg.language_purity` 전체 | 7 | 5 | 1 | 1 | — | 3 |
| `qg.self_contained` 전체 | 11 | 3 | 0 | 8 | 5 | 1 |
| 　개별 사건 인물 | 6 | 1 | 0 | 5 | 5 | 0 |
| 　법령 이름 없는 조항 | 4 | 1 | 0 | 3 | 0 | 1 |
| 　풀리지 않은 지시어 | 1 | 1 | 0 | 0 | 0 | 0 |

- `application_ok` 의 「오탐 11」은 audit9(판 3.1 의 옛 회상 응용) 12문항이 새 적용 판단 검사에 걸린 것이고, 그 10건은 두 감사자가 application_weak 로 표시했습니다. audit11·13 에서는 0건 오탐입니다.
- `self_contained` 의 오탐 8 중 5는 소프트(not_general_knowledge) 둘 다 표시 — 엄격 기준으로만 오탐입니다.
- 한 번도 발동하지 않은 검사: 판정 문턱이 꺼진 `bm25_retrieve`, `eval_match`, `span_in_source`(대역 제외), `no_new_entities`, `no_context_attribution`, `no_metadata_question`(생존 표본에 서지 질문이 없음).

### 2-3. 후보 거름 — 개발 묶음(audit4 에서 슬롯이 사라진 35문항·audit9~13 의 16문항 기준)

| 규칙 군 | 걸린 문항 | 엄격 결함 | 소프트 일반지식 아님 둘 다 | 정상(소프트 없음) |
|---|---|---|---|---|
| garbled | 4 | 3 | 3 | 0 |
| case_fact | 14 | 3 | 13 | 1 |
| case_outcome | 4 | 0 | 4 | 0 |
| doc_number | 2 | 1 | 2 | 0 |
| caption | 3 | 0 | 3 | 0 |
| bibliographic | 1 | 0 | 1 | 0 |
| 날짜·연도 | 2 | 1 | 1 | 0 |
| 사건 금액·연구·연습문제·나열 | 2 | 0 | 2 | 0 |
| role/generic | 2 | 0 | 0 | 2 |
| fragment | 1 | 0 | 0 | 1 |
| number:citation | 1 | 0 | 0 | 1 |
| amends_other_law · sibling_item_reference(audit9) | 각 1(갈림) | — | — | — |
| name_phrase(audit11 Q021) | 1 | 1 | — | 0 |

후보 규칙은 대체로 「일반 지식 아님」(소프트)을 정확히 겨눕니다. 적중이 없고 오탐만 있는 것은 role/generic(2)·fragment(1)·citation(1) 뿐이고 모두 표본이 한두 건입니다.

### 2-4. 판 3.2 대 판 3.3 (같은 개발 묶음, 막힘 = 슬롯이 사라지거나 C1 발동)

| | 결함 18 중 막음 | 갈림 10 중 막음 | 정상 152 중 막음 | 그중 C1 발동 |
|---|---|---|---|---|
| 판 3.2 코드 | 12 | 2 | 44 | 23 |
| 판 3.3 코드 | 14 | 5 | 73 | 56 |
| 판 3.3 에서 `key_named` 를 뺀 경우 | 13 | 5 | 46 | 22 |

판 3.3 이 더한 적중은 Q021(조각 이름 거름 — 유지 대상)·Q024(주제 이름)이고, 더한 오탐 29(정상 막음 +29)의 대부분이 `key_named` 주제 이름입니다.

## 3. 파일럿 장부의 규칙별 수

(`qagen-pilot.qwen3-5-122b-a10b` — 판 3.3 `e5a655a6dd3b` · 판 3.2 `cf024e437a64` · 판 3.1 `eebe3d977fe9`, 대응 units `01063fcbe53a`·`d5986b6a07e1`·`818ccea565fd`)

### 3-1. 후보 거름 `qagen.candidate_drops`

판 3.2 와 판 3.3 은 같은 값입니다(후보 774 → 765, 정의 용어 조각 이름 거름만 추가). 큰 것: `amends_other_law` 330(판 3.2 에서 새로 생김, 후보 803 → 774) · `case_fact:*` 합 601(party 123·fact_section 115·reference 101·narrative 79·not_a_statement 69·party_in_reasoning 36) · `case_outcome` 56 · `caption` 36 · `garbled:*` 120(unclosed_bracket 49·scattered_digits 26·one_char_run 22·punct_run 13) · `number:*` 합 약 210(citation_year 64·citation 59·footnote_or_code 29·short_year_fragment 28·phone_or_id 19) · `event_date` 25 · `multi_value:merged` 12 · `year_list` 9 · `study_specific_value` 9. 한 번도 발동하지 않은 이유: `procedural_date`·`partial_date`·`anonymized_*`·`case_amount`·`conclusion:case_specific`·`number_list`·`law_report_cite`.

### 3-2. C1 (시도 수 / 마지막 탈락 칸 수)

| 검사 | 판 3.1 | 판 3.2 | 판 3.3 |
|---|---|---|---|
| `qg.fact_preserve` | 110 / 41 | 95 / 39 | **130 / 48** |
| `qg.self_contained` | 32 / 10 | 34 / 9 | **72 / 25** |
| `qg.answer_not_in_question` | 23 / 7 | 24 / 9 | **44 / 18** |
| `qg.application_ok` | 140 / 49 | 12 / 5 | 21 / 7 |
| `qg.key_named` | 5 / 3 | 0 / 0 | 17 / 6 |
| `qg.no_metadata_question` | 16 / 6 | 19 / 7 | 22 / 10 |
| `qg.language_purity` | 20 / 5 | 25 / 6 | 19 / 5 |
| `c1.form_parse` | 12 / 5 | 24 / 10 | 30 / 14 |
| 통과 / 첫 C1 통과율 | 313 / 70.7% | 326 / 79.4% | **271 / 70.8%** |

### 3-3. 판 3.3 에서 늘어난 두 탈락의 원인 (표본 확인)

판 3.3 저장 호출 기록으로 시도마다 생성 프롬프트의 「지식의 열쇠」 안내와 모델 글을 대조했습니다.

- **`qg.self_contained` 34 → 72**: 「법령 이름 없는 조항 번호」 24 → 65, 전부 매뉴얼·교재 조각. 표본 글은 「제39조(응급구조사의 준수 사항)에서 …」「제16조의2 (장애학생의 보호)에서 …」「제11조 정보공개심의회에서 …」 꼴. 첫 시도 프롬프트에 「주제 이름 「제N조…」」 가 있던 25칸 중 23칸이 이 검사로 탈락. 매뉴얼 조각은 법령 조문을 옮긴 글이라 머리글이 조문 제목이고, 법령 이름은 안 주므로 코드의 「법령 이름 없는 조항」 검사와 정면으로 부딪힘.
- **`qg.fact_preserve` 95 → 130**: 숫자 위반 시도 중 「질문에만 있는 값」이 안내된 이름 안에 있는 건이 30 → 68(그 밖 숫자 42 → 40, 부정 23 → 22 로 거의 그대로). 표본: 「182경찰민원콜센터 운영규칙」「별표 2」「2종 소형」「3 친족 성폭력의 특성」. 마지막 탈락 칸은 13 → 29.
- **`qg.answer_not_in_question` 24 → 44**: 정답 구절이 안내된 주제 이름과 겹친 시도가 2 → 26(칸 1 → 14). 머리글이 정답 용어와 같은 칸(「순찰의 종류」「도로교통」)에서 모델이 안내대로 이름을 쓰면 정답이 샘.
- 안내 종류별(두 판에 공통인 564칸): 주제 안내 277칸 134 → 102 통과(−32) · 법령 안내 147칸 100 → 92 · 법령 이름이 새로 읽혀 안내가 붙은 28칸 10 → 15(+5) · 안내 없는 75칸 47 → 40(표집·모델 변동 약 ±7). 판 3.2 에만 있던 슬롯 43(통과 21)은 대부분 조각 정답·거짓 이름(「아직까지 전동킥보드」「이처럼 예비·음모단계의 기여」)이고 판 3.3 에만 있는 19(통과 6)는 식별형 응용 6 등. 따라서 통과 감소 55 = 안내 부작용 약 −32 · 표집 변동 약 −8 · 나쁜 슬롯 소멸 약 −15.
- 판정 skill 쪽 판 3.3 변경은 모델 호출이 필요해 효과 미측정.

## 4. 정리 제안 — 구체

### 4-1. 되돌릴 판 3.3 변경 (코드 위치는 현재 HEAD 줄 기준)

| 대상 | 위치 | 근거 |
|---|---|---|
| 식별형 응용 자리 | `qakit.py` `ident_normative` 1489 · `ident_spec` 1516 · `ident_slot_info` 1572 · `_stems`/`_cover`/`ident_situation_ok` 1607~1626 · `has_topic_in_cond` 1502 · `_subject_text_ok` 1463 · `assign_slots` 의 식별형 가지 2736~2760·2806~2811·2867~2873 | 6칸 → 통과 1, 개발 묶음에 식별형 0건이라 효과 미측정, 응용 C1 탈락 3·자립 1 |
| 식별형 C1 | `qakit.py` `ident_judgment_problem` 1635~1661 · `units.py` `text_checks` 의 `ident_judgment_problem` 분기 1140 | 위와 같음 |
| 「또는」 갈래 | `qakit.py` `or_condition` 1407 · `compare_spec` 의 `or_cond` 1252 · `pick_situation` 1283 · `application_explanation` 1294 · `units.py` `_APPLICATION_OR_NOTE` 1381 · `candidate_text` 의 `or_cond` 문안 900~904 · `_form_note` 1479 | 응용 4칸이 모두 「예」로만 나옴(판 3.2 는 「아니오」 2). a13 Q011 결함(이유 글이 「또는」 이라 잘못 설명) |
| 식별형 연결 코드 | `units.py` `SlotUnit.ident` 409~411 · `answer_info` 761 · `assistant_content` 872 · `candidate_text` 905~916 · `_IDENT_NOTE_*` · `_form_note` 1463 · `user_prompt` 의 빈칸 처리 1487 · `roundtrip` 1617 · `build_cpt_record` 1966 · `checks.py` `post_items` 733~741 · `fakeqa.py` 94 | 위와 같음 |
| 프롬프트·skill | `prompts/qg-6`·`qx-6`·`qj-6` 의 식별형 문장 · `qg-form-application`·`qj-form-application`(식별형·「또는」) · `qj-base` 의 「질문-답 종류」 문장 | 자리·검사와 함께 |

되돌린 뒤 자리 수 전망(조각 370 시드 0): 판 3.2 의 응용 31 + 새 이름 거름·사건 수치 기록만 효과 ±.

### 4-2. 남길 판 3.3 변경 (코드 위치)

| 대상 | 위치 | 비고 |
|---|---|---|
| 법령 원천 키 `법령명_한글`·`법령명약칭` 읽기 | `units.py` `law_title` 258~270(줄 번호는 읽기 줄) · `law_name_table` 525~531 | 법령 조각 64% 가 이름 없이 돌던 것 고침. 개발에서 법령 이름 발동 5건 모두 소프트 둘 다 |
| 주제 이름 재료 | `units.py` `Chunk.heads/lead_head/doc_title/doc_stem` 217~222 · `attach_topics` 322~346 · `TOPIC_STRATA` 350 · `TOPIC_NAME_MAX` 354 · `topic_names` 357~368 · `qakit.py` `topic_keywords` 1727 · `topic_named` 1740 · `heading_lines`/`clean_heading` 1713~1725 · `cli.py` 452 · `checks.py` 591 | 재료는 그대로, 아래 §4-3 고침 적용 |
| 주제 이름 C1·안내 | `units.py` `key_named_check` 989~1000 · `_key_note` 1445~1450 · 별표 `annex_of` 280~295·`_key_note` 1441~1444 | 같음 |
| 거짓 이름 온전한 명사구 | `qakit.py` `name_phrase_problem` 251 · `extract_candidates` 의 정의 용어 분기 | 개발 적중 1(Q021) · 판 3.2 에만 있던 조각 정답 슬롯 약 12 가 사라짐 |
| (판단 필요) 판례 사건 수치 거짓 금지 · 질문-답 종류 | `qakit.py` `case_holding_context` 1355 · `case_value_swap_blocked` 1365 · `answer_kind_problem` 1385 · `units.py` 1059 | §1 의 24·34: 기록만 제안 |

### 4-3. 남기는 주제 이름의 고침 (되돌림이 아니라 부작용 제거)

1. `units.topic_names`(357) — 조항 제목(「제N조…」)·숫자로 시작하는 머리글·정답 구절과 겹치는 이름은 안내에서 제외. 조항 제목이 유일한 이름이면 안내 없이 법령 이름 검사로만.
2. `units.text_checks` 의 `qg.fact_preserve`(1105~1114) — 비교 전에 질문에서 법령 이름·별표 표지·주제 이름을 가린 글로 검사(`qakit.question_fact_problems` 호출 전 처리, 공용 `FC` 변경 없음).
3. `qakit.METADATA_PATTERNS_V1` — `결정\s?일`·`발행` 은 「…일부터 N일 이내」「…가 발행하는」 같은 조건 문맥이면 제외(진짜 서지 질문은 계속 걸림).

## 5. 정리 전후 예상 (개발 묶음 값은 낙관적)

개발 묶음의 18개 결함은 고치는 데 이미 쓴 표본이라 이 값은 상한에 가깝습니다. 파일럿 통과 추정은 측정이 아니라 §3-3 분해에서 나온 어림입니다. 판단은 D2-0468 ② 의 새 표본 100~120 으로 한 번만 합니다.

| 지표 | 판 3.2 | 판 3.3 (지금) | 제안 후 (추정) |
|---|---|---|---|
| 파일럿 통과 | 326 / 607 (53.7%) | 271 / 583 (46.5%) | 약 290~310 — 주제 안내 부작용 −32 중 20~30 회복, 식별형 통과 1 소멸 |
| 첫 C1 통과율 | 79.4% | 70.8% | 약 76~80% |
| 파일럿 응용 슬롯 / 통과 | 21 / 12 | 28 / 15 | 21~23 / 12~13 |
| 개발: 두 감사자 결함 막음(18) | 12 | 14 | 14(되돌림으로 잃는 적중 없음. a13 Q011 은 되돌림으로 안 만들어질 수 있음) — **낙관적** |
| 개발: 갈림 막음(10) | 2 | 5 | 3~5(Q031·Q017 은 기록만이라 안 막힘) |
| 개발: 정상 152 중 막음 | 44 | 73 | 70 안팎 / 주제 이름 C1 을 기록만으로 돌리면 약 46 |
| 개발: 정상 152 중 C1 발동 | 23 | 56 | 52 안팎 / 약 22 |
| 규칙 줄 수 | — | 59 | 되돌림 3 · 삭제 2 · 통합 8(규칙 줄 59 → 약 47) · 기록만 4 |

## 6. 사람이 정할 것

1. **주제 이름 C1(규칙 39)**: 고쳐서 유지(제안) vs 탈락 검사는 끄고 안내·판정 key_named 로만 두기. 근거: 개발에서 주제 이름 C1 은 결함 9 · 정상 35(소프트 둘 다 9)이고 빼도 결함 막음이 14 → 13 뿐. 반면 판 3.2 → 3.3 에서 감사 표시 key_not_named 둘 다는 audit11 13 → audit13 4 로 줄어 안내 효과는 있음. 효과와 비용이 갈리므로 새 표본에서 확인.
2. 판 3.3 의 비응용 변경 세 가지: `name_phrase_problem`(유지 제안, 일치 적중 있음) · `case_value_swap_blocked`·`answer_kind_problem`(기록만 제안, 한 감사자 적중 1건씩) — 되돌림 범위에 포함할지.
3. 삭제 2(#13 익명·사건 금액 · #19 결론 사건 한정)는 0발동이라 위험이 작지만, 파일럿 조각 370 외 큰 코퍼스에서는 발동할 수 있으니 삭제 뒤 슬롯 수 불변 확인 후 반영할지.
4. `generic_role_answer`(#16)를 기록만으로 바꾸면 법령 외 갈래의 「경찰관」 정답 칸이 다시 서고 새 기준(주체도 지식)과 맞음 — 받아들일지.
5. 구현 순서 권고: ① 규칙 고침 §4-3 ② 되돌림 §4-1 ③ 통합·삭제·기록만 ④ 같은 파일럿 조각으로 오프라인 재생(자리 수·개발 묶음 막힘) ⑤ 새 표본 감사 한 번.
