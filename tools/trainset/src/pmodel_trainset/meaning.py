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
        "값의 뜻 — 명령마다 해당 없는 measure 는 null(재지 않음). 0 은 「재어 보니 0」이다. verifiers 명령은 trainset.probes·trainset.wall_seconds·trainset.peak_rss_mb 만 값이 있다."
    ],
    "names": {
        "trainset.items": "build: 과제 → {candidates, sft, rl, pref, held{보류·제외 이름: 수}}",
        "trainset.ledger": "build: 단위 = 입력 기록·문서 항목·규칙 상황 — 손실 장부 in = out + Σdropped(이름은 계약 §5·§7 의 보류·제외 이름) + qa_records{in, to_tasks, outside_tasks}(QA 입력이 있을 때). sheet: 해석례 극성 후보(기록) 장부 — by_input 열쇠 = 원천, out = 시트를 뽑을 모집단(관문 앞까지 다 지난 후보) · rule_table 틀은 단위 = 규칙(out = 시트에 실은 규칙, rules_skipped{규칙: 보존·차단 이름})",
        "trainset.polarity": "build: 극성 과제의 표지별 수(원천 비율 그대로 — Q2-169 잠정). sheet: 시트 행의 규칙 판정 표지별 수",
        "trainset.chance": "build: 과제 → 무작위·고정 답 전략의 기대 보상(답 없음은 실행 값 u / (u + a)) + unanswerable_share{u, a, u_cut, chance}(MRC 강화학습이 돌았을 때)",
        "trainset.answer_position": "build: 보기 과제의 정답 자리 분포",
        "trainset.share_tags": "build: 경찰 몫 이름 → 레코드 수",
        "trainset.context": "build: 지문 붙이기 mode → {수, 글자 수 분위}",
        "trainset.boundary": "build: 경계 검사 B1~B7 → 뺀 수, by_task(과제별 근접 적중), near_owner(과제 → 근접 적중을 걸린 봉인 항목 주인으로 나눔: same_law·suspect_same_law(주인을 못 되짚은 항목이 같은 법령 보존 조와 밴드 6개 이상 겹침 — 완화하지 않고 뺌)·other_law·not_law_item), near_kept(T9 → 근접 적중이었으나 걸린 봉인 항목이 다른 법령이라 빼지 않은 수: other_law·not_law_item), passage_dup_kept(MRC 과제 → 지문이 중복 표시로만 빠져 다시 넣은 수), marked_why(과제 → B5 사유)",
        "trainset.verifiers": "build: 검증기 이름-판 → 강화학습 과제 수",
        "trainset.evidence_chars": "build: 과제 → {레코드 수, 근거 발췌 글자 합, sections_cut{n, chars}(지문에서 정답 구간을 뺀 레코드 수·글자 합)}",
        "trainset.answer_in_prompt": "build: 과제 → 지시학습에서 정답이 프롬프트에 든 수(셈만)",
        "trainset.rule_calc": "build: {versions{rule, datecalc, holidays, templates}, rules{규칙: {candidates, templates{틀: 수}, extended(휴일 연장이 일어난 수), max_stem_repeat(같은 질문 줄기 최대 반복 수), sft(산출 수)}}} — 후보 기준(관문 앞). sheet(rule_table): {versions, rows_by_kind, rules_in_sheet}",
        "trainset.pairs": "build: 선호 쌍 갈래 → 수(원천별)",
        "trainset.review": "build: 관문 과제 → {status(passed·pending·failed), sheet(시트 content_id 앞 12 | null), rule(극성 판정 판), sample_n, reviewers_required, max_error_rate, reviewers(검수자 수 | null), error_rate{검수자: 규칙 판정과 다른 판정 비율} | null, rows, passed?, why?, form(agent_jsonl·human_tsv)?, judges{판정자: {lines, verdicts, model[], prompt_sha256[], judged_at{min, max}}}?} · deadline_calc → {status, sheet, rule, datecalc, holidays, reviewers_required, reviewers, rows, form, judges, rules_adopted[], rules_rejected{규칙: 행[]}, holidays_ok, passed?, why?} — 관문 과제가 없으면 null",
        "trainset.sample": "build·sheet: 표본 실행 {limit, units_in, units_taken, no_extrapolation?} — 표본이 아니면 null",
        "trainset.extrapolated_full": "build·sheet: 표본 실행의 전체 외삽(derive 판 2 와 같은 식) — 표본이 아니면 null",
        "trainset.wall_seconds": "이 실행의 벽시계 초",
        "trainset.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB)",
        "trainset.probes": "verifiers: 검증기 이름-판 → 갈래(correct·wrong·boundary·adversarial) → {n, pass}(사전 검증 셋 결과 — verifiers.json 의 probes 와 같은 값)",
        "trainset.sheet_rows": "sheet: 시트 행 수",
        "trainset.cpt": "cpt: {rule_version, template, forms, by_form{꼴: {candidates, kept, dropped{이름: 수}}}, records, judged_task_like(판정 과제 꼴 레코드 수), structural_2hop(구조 2-hop 레코드 수), nonjudged_forms_with_records(레코드가 있는 비판정 꼴 수), nonjudged_forms, nonjudged_forms_at_least_4(이 갈래가 꼴 몫 상한 안에서 붙일 수 있나 — 비판정 꼴 넷 이상, §19.8), docs_read(꼴 규칙을 읽은 조 구조 문서 수 — 표본이면 표본 안), chunks_missing_docs(학습 뷰에 남았는데 조각이 없는 문서 수), view_cut_docs(학습 뷰가 구간을 잘라 낸 문서 수 — 입력 전체), view_cut_fallback_docs(그 가운데 지운 구간을 다시 모아도 뷰 글과 맞지 않아 원문·뷰 글 차이로 이음매를 센 문서 수 — 0 이 정상), answer_chars·question_chars{n, p50, p90, max}, choice_key_positions{4지 새 꼴: {A, B, C, D}}(4지 새 꼴을 낼 때만 — D2-0679 ①, rule_version cpt-rule-2·template cpt-tmpl-2)}. cpt 의 trainset.ledger 는 단위 = 꼴 후보(by_input 열쇠 = 꼴), trainset.boundary 의 by_task 열쇠 = 꼴",
        "trainset.exam.counts": "exam(판 3): {stem_kind{neg, pos}, edit_kind{변형 꼴: 거짓 보기 수}, family{norm, case}, records, law_cap(EX1c — 법령 run 이 판례 run 산출을 받았을 때 {case_items, law_per_case_max, cap}, 아니면 null)} — exam 산출에만 있는 칸(다른 명령 measures.json 에는 이 이름이 없음)",
        "trainset.exam.ledger": "exam: {docs{in_scope·out_of_scope·no_topic·…: 문서 수}, sentences{in, out, dropped{참 문장 버림 이름: 수}}, edits{꼴: {tried, ok, dropped{이름: 수}}}, assembly{anchors, cue_reject, no_partner, sentences_used}, items{in, pre_gate, out, dropped{문항 버림 이름: 수}}, marked_why, near_how, item_select} — 후보 → 버림 이름별 → 남음(§22.11). item_select(EX3 §22.32.9 ⑤ — 법령 run 만, 판례 run = null): {not_self_contained(R1 가리키는 말로 뺀 문장 — sentences.dropped.not_self_contained 에 든 몫), article_not_in_force(R2 시행 전 조문으로 뺀 문장), articles{in_force·not_in_force·undated·no_addenda·no_block·unparsed·ambiguous: 출제 범위 문서의 조 수, other_law_proviso: 다른 법률 부칙의 단서를 두고 본문 날로 정한 조(덧셈)}}",
        "trainset.exam.choice_key_positions": "exam: 정답 자리 {A, B, C, D} 셈",
        "trainset.exam.cue": "exam: 산출 단위 겉 단서 {neg_parity, num_parity, key_longest, key_shortest, tokens{낱말: {options, key_share}}, surface_baseline, by_stem{neg, pos: {n, surface_baseline}}(EX1b — 발문 꼴별 겉모양 기준선, 꼴 문항 200 이상이면 각 0.30 이하를 판정), lexical{neg, pos: {n, accuracy, judged}, by_kind{발문꼴:꼴: {n, accuracy}}}(EX1c — 어휘 학습 자: 낱말·낱말쌍·겉 깃발·혼자 다른 특징·죄명 고립 나이브 베이즈, 주제 묶음 5-겹 교차, 발문 꼴 문항 200 이상이면 기록 수와 무관하게 각 0.35 이하를 판정 — judged), n, judged(기록 400 이상이라 사후 검사가 판정했나)} — §22.7 표",
        "trainset.exam.option_chars": "exam: 보기 글자 수 {p10, p50, p90, mean}(목표 비교 — 기출 평균 89~101자 ㉢)",
        "trainset.exam.subjects": "exam: 과목 분포(EX1b) {tiers{priority(형법·형사소송법·소관경찰청 법령), other, civil(민사·상사 법령)}: 문항 수, civil_share(민사·상사 몫), civil_share_max(상한 — config trainset.exam.subjects), laws{법령ID: 문항 수}}",
        "trainset.exam.reuse": "exam: 원 문장 → 쓰인 문항 수 {1, 2}(재사용 상한 EX_USE_MAX_V1 = 2) · false_repeat(같은 거짓 보기 글이 두 문항 이상에 나온 수 — EX1b 규칙상 0)",
        "trainset.exam.review": "exam: 검수 관문 {status(pending·decided), adopted[], failed[], pending[], deferred[](EX2 — 이번 판 대상 밖 꼴, D2-0737 ②), sheet, rules, sample_n, max_upper{answer, easy}(옛 스칼라 x = 둘 다 x), answer_unit·easy_unit(sheet = 시트 전체 · shape = 꼴마다 — D2-0737 ①), reviewers_required, class_table(EX_DEFECT_CLASS_V1), sheet_total{rows, answer, easy, upper_answer, upper_easy}, by_kind{꼴: {rows, answer, easy, upper_answer, upper_easy, adopted, failed_on[](rows·answer·easy), deferred, why?}}, solve_mismatch{판정자: 풀이 ≠ 정답 행 수, same_wrong(두 판정자가 같은 오답 — 결함으로 세지 않음)}, judges, combine?(EX5 — 판정자 결합 방식 majority·all 일 때만, union 이면 칸 없음 · majority 면 reviewers_required 3), why?} · sheet(exam_item 틀): {frame, sample_n, rows_by_kind, available_by_kind} — §22.32.1",
        "trainset.rule_version": "exam·sheet(exam_item 틀): 규칙 판 {true, edit, item, resp} = ex-true-5·ex-edit-8·ex-item-8·ex-resp-1(EX2 — 법령 다섯 꼴 한 문장 안 모순 금지 EX_COHERE_V1 · 긍정 발문 거짓 셋 같은 바꿈 I1 · EX3 — modal 양태 바꿈 틀 M1~M3 · 규칙판 참 문장 고르기 R1 가리키는 말·R2 시행 전 조문 · EX4 — R1′ 「다음 + 이름」 · R2 꼬리표·부칙 호 목록 단서·기준일 in_force_on · M2 「…만」 일반 · EX5 — R2′ 항·호 꼬리표도 그 조의 시행일 재료). exam_pool: {true(ex-true-5 · 교재·매뉴얼 ex-true-tb-2), pool(ex-pool-2 — EG-fix 풀 전용 거름)} · exam_gen·sheet(exam_gen_item 틀): {true, item(ex-item-5 — EX3·EX4 의 R1·R2 를 지나지 않아 그대로), resp(ex-resp-2), pool}",
        "trainset.exam.cohere": "exam(EX2 §22.32.2 · EX3 §22.32.9 ⑤): 한 문장 안 모순 금지 {꼴: {규칙(C1·C2·C3·V1·V4·P0~P4·A1~A4·T1·N1·N2·M1~M3·I1): 걸린 후보 수}} — 「다음 후보」로 살아난 문장의 걸림 포함. 문장 규칙은 법령 run 의 다섯 꼴 + modal(M1~M3 양태 바꿈 틀 — EX3)만 칸을 둠(판례 run·charge 는 I1 만 — 재지 않은 칸 없음)",
        "trainset.exam.cohere_exhausted": "exam(EX2): {꼴: 후보가 모두 걸려 그 꼴 거짓을 못 만든 문장 수(= ledger.edits.<꼴>.dropped.edit_incoherent)} — 법령 run 다섯 꼴 + modal(EX3 M1~M3), 판례 run = null",
        "trainset.exam_pool.counts": "exam_pool(판 4): {records, source{원천: 수}, subject{과목 EG_SUBJECTS_V1: 수}, family{norm·case·text: 수}, topics(주제 수)}",
        "trainset.exam_pool.ledger": "exam_pool: {docs{in_scope·out_of_scope·…: 문서 수}, sentences{in, out, dropped{버림 이름: 수}}(교재·매뉴얼 ex-true-tb-2 이름 domain_out(경찰 밖 문서 표 EX_DOC_OUT_V1)·broken_text(추출 깨짐)·not_body·doc_ref·opinion·time_bound·past_event·statute_ref_tb 포함 · group_too_small · subject_quota), marked_why, overruled(판례 run — 변경된 판례 목록 요약 {cases, cases_in_source, docs, by_signal{sentence_only, ref_mark_only, both}, sentences, unresolved_sentences}, 아니면 null)}",
        "trainset.exam_pool.filter": "exam_pool(ex-pool-2 — examgen.md §20.12 ④ 차례 2·3): 풀 전용 거름 {rule, dropped{not_in_force_article(법령 조 단위 시행 R2·R2′) · prec_stale_article(판례 개정표 대조) · stale_org(교재·매뉴얼 낡은 조직명) · not_self_contained_v2(지시어·머리 이음말) · prec_fact_sentence(판례 과거 시제 끝): 뺀 문장 수 — 그 갈래에 안 쓰는 거름은 null}, prec{amend_keys(개정표 (법령, 조) 열쇠 수), undated_kept(개정 인용이 있으나 선고일자를 못 읽어 남긴 문장 수)} | null(판례 밖), law_articles{조 상태: 조 수} | null(법령 밖)}",
        "trainset.exam_pool.neighbors": "exam_pool: 이웃 8(같은 범위 글자 3-그램 자카드) {p50_jaccard(모든 이웃 점수 중앙값), p50_top1(닻마다 1 위 점수 중앙값), anchors_lt8(이웃이 8 보다 적은 닻 수)}",
        "trainset.exam_gen.counts": "exam_gen(판 4): exam.counts 와 같은 꼴 + edit_kind{gen} · gen_kind{EG_KINDS_V1: 거짓 보기 수} · family{원천 갈래: 수}",
        "trainset.exam_gen.ledger": "exam_gen: exam.ledger 와 같은 꼴(문장 = 풀 문장 · sentences.dropped 는 group_too_small · no_vetted_record(참 보기 판정을 쓰는 실행에서 두 판정을 통과한 거짓 레코드의 닻이 아닌 풀 문장 — 판정 탈락·판정 통과 뒤 거짓 미채택·고르지 않은 닻을 모두 셈)) + edits{gen{received, accepted, by_gen_kind}} · pool_missing(0 이어야 — 아니면 시작 전 input_invalid)",
        "trainset.exam_gen.choice_key_positions": "exam_gen: 정답 자리 {A, B, C, D} 셈",
        "trainset.exam_gen.cue": "exam_gen: exam.cue 와 같은 꼴(어휘 학습 자 — 발문 꼴 문항 200 이상이면 0.35 판정, 시범은 measure 만)",
        "trainset.exam_gen.option_chars": "exam_gen: 보기 글자 수 {p10, p50, p90, mean}",
        "trainset.exam_gen.subjects": "exam_gen: exam.subjects 와 같은 꼴 + by_subject{과목 EG_SUBJECTS_V1: 문항 수}(정답 보기 출처 문장의 과목)",
        "trainset.exam_gen.reuse": "exam_gen: 원 문장 → 쓰인 문항 수 {1, 2} · false_repeat",
        "trainset.exam_gen.review": "exam_gen: 검수 관문(갈래 = 원천 — 꼴 gen 하나) {status, adopted[], failed[], pending[], sheet, rules, sample_n, max_upper{answer, easy}, class_table, sheet_total, by_kind{gen: {rows, answer, easy, upper_answer, upper_easy, adopted, failed_on[], why?}}, solve_mismatch, judges, why?} — exam.review 와 같은 셈(EX2 §22.32.1) · sheet(exam_gen_item 틀): {frame, sample_n, rows_by_kind{gen}, available_by_kind{gen}, packs[examgen 묶음 판]}",
        "trainset.exam_gen.false_use": "exam_gen: 받은 거짓 문장의 쓰임 장부 {received = Σ: used, limit_cut(표본 실행), abstain(examgen 「만들지 않음」), not_in_pool, anchor_mismatch, not_single_site·neg_added·neg_only(기계 재검사), edit_true_elsewhere(다른 곳이 같은 말), no_topic_group(주제 단위 넷 미만), cue_reject(문항에 들지 못함 — 지름길·어휘 관문·짝 부족·근접), item_cut(관문 앞 문항이었으나 부정 균형·과목 몫·양 상한으로 빠짐), review_pending, review_failed, not_vetted(참 보기 판정을 쓰는 실행에서 judges.vet 이 통과가 아님 — 닻이 결함)}",
        "trainset.general": "general(판 6 §21.9): {source, shape, read, kept, dropped{사유: 수 — read = kept + Σdropped}, by_task{과제: 수}, turns{p50, p90, max}(system 뺀 발화 수), user_chars·assistant_chars{p50, p90, p99}, hangul_share{0.1 칸 | none(글자 없음): 기록 수}(assistant 글의 글자 가운데 한글 몫), origin{「method · model」: 수}, safety{refuse, comply}(안전 원천만 — 일반 원천 null), reference{mode, systems, chars{p50, p90}}(045 만 — 그 밖 null)}",
        "trainset.review.safety_label": "general(Nemotron run 만 — 그 밖 null)·sheet(safety_label 틀): 안전 라벨 표본 검수 관문 {status(pending·passed·partial·failed · 시트 run 은 sheet), sheet(시트 content_id 앞 12 | null), sample_n, reviewers_required, max_error_rate, strata{층(요청 쪽 칸·응답 라벨 출처): {candidates(관문 앞 후보), rows(시트 행), error_rate{판정자: 비율 | null}, adopted}}, judges{판정자: {lines, verdicts, model, prompt_sha256, judged_at}} | null, passed?, why?}",
    },
}  # GENERATED
