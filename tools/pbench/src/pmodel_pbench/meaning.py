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
        "값의 뜻 — 명령마다 해당 없는 measure 는 null(재지 않음). 0 은 「재어 보니 0」이다."
    ],
    "names": {
        "pbench.units": "ids: 보존 단위 수 {by_kind{doc, item, record}, by_reason{time_split, item_sample, group_closure, eval_source, final_reserve, duty_precedent, case_reserve, doc_reserve, eval_use, follows_doc}, by_source{<원천>: n}, by_policy{exclude_doc, exclude_item}} (판 3: by_kind·새 사유 둘)",
        "pbench.qa_units": "ids(판 3, pbench.md §16.4): qa 입력의 기록 단위 {by_source{<원천>: {records, excluded}}, cross_source_edges 원천 사이 정규화 질문+보기 일치로 합친 간선 수, multi_source_components 원천이 둘 이상인 묶음 수, largest_component 가장 큰 묶음의 기록 수, keys_not_applied[] 요청했으나 기록에 적용하지 않은 묶음 키(case_key·context_hash)}. 판 4 qa_domain 입력(연구용 보존 목록)에서는 by_source 에 counted_records(셈 대상 기록 수 = 제외 표시 없음 ∧ 셈 조건 count_where·count_except 에 맞음)·counted_primary(1차 몫 — 사유 case_reserve·doc_reserve 로 연 단위의 셈 대상 수, 목표와 대조하는 값이며 목표가 없는 원천은 0)·counted_reserved(보존된 셈 대상 수 — 1차 몫에 묶음 닫기·문서 따름으로 끌려온 셈 대상까지, 목표보다 클 수 있음)·reserved_records·reserved_units·by_reason 이 더해지고, qa_doc_edges{doc_ref, case_key, dup_group, group_id}(QA 기록을 문서·다른 기록에 이은 간선 열쇠별 수 — 제외 표시가 있는 지문 문서는 dup_group 간선을 만들지 않음)가 더해지며, 최상위에 cross_source_case_edges(원천 사이 사건 간선 수 = Σ_열쇠 (그 열쇠의 기록이 걸친 원천 수 − 1))·same_source_case_edges(같은 원천 안 다른 단위를 잇는 사건 간선 수 = Σ_열쇠 Σ_원천 (그 원천 안에서 걸친 단위 수 − 1))·passage_record_edges(같은 지문으로 다른 (원천, 단위)를 잇는 간선 수 = Σ_지문 해시 (걸친 (원천, 단위) 수 − 1))가 더해지는데 이 세 칸은 그 열쇠를 요청한 실행에서만 값이 있고(앞 둘은 case_key, 셋째는 context_hash) 요청하지 않았으면 null — 재지 않은 것은 0 이 아니다. cross_source_edges 는 null(판 3 의 질문+보기 일치 값은 도메인 입력 run 에서 재지 않음). qa 입력이 없으면 null",
        "pbench.prior_groups_merged": "ids(판 4, pbench.md §17.4): registry_prior(옛 배선 판)가 있는 전체 실행 — 새 판의 묶음 하나에 옛 묶음이 둘 이상 든 만큼의 합(QA 간선으로 옛 묶음이 합쳐진 수 — 같은 쪽이라 실패 아님). registry_prior 가 없거나 표본이면 null",
        "pbench.undated": "ids: 선고일자가 null 이라 시점 판정을 못 한 판례 문서 수(본 문서 범위 — 표본이면 표본 안)",
        "pbench.dangi_converted": "ids: 선고일자 연도가 4000 이상이라 단기 연호로 보고 2333 을 뺀 판례 수",
        "pbench.date_out_of_range": "ids: 서기로 바꾼 뒤에도 연도가 1900 미만·2100 이상이라 고르지 않은 판례 수",
        "pbench.police_stratum": "ids: {statutes = 경찰 소관 묶음 법령 본문 수, items = 그 법령들에서 고른 항목 수}",
        "pbench.case_links": "ids: 원심판결·연관판결 참조 하나마다 {linked 법원까지 같은 판례와 이음, court_mismatch 번호만 같고 법원이 다른 판례 쌍(이으면 안 되는 것 — 그 수만큼), not_in_corpus 번호가 코퍼스에 없음, unparsed 구간은 있으나 법원·사건번호를 읽지 못함 + 이름이 원심판결이 아닌 원심 구간(원판결 등 — 잇지 않음)}",
        "pbench.groups": "ids: 보존 단위 묶음 {components 묶음 수, multi_unit 단위 둘 이상인 묶음, size_hist{1, 2, 3–5, 6–10, >10}, context_hash_edges 같은 본문 해시(지문)로 이은 간선 수(ids 는 법령 포함 전체 그래프, final 은 평가 문항의 parent 지문 문서 dup_group 으로 성분이 합쳐진 횟수 — context_hash 키가 없으면 null)}. final 은 edges{v0_groups, eval_groups, r2_key_classes_merging, near_dup_merges(근접 중복 간선으로 합쳐진 횟수), passage_classes_merging, passage_merges}(§18.1 길이 구간 열은 pbench.final.near_dup.accepted_by_length)",
        "pbench.suite": "holdout: tier → 과제 → {n 문항 수, position_counts 정답 자리별 문항 수}",
        "pbench.blocklist": "holdout: {ids = id 층 줄 수, derived = 파생 층 줄 수, key_collisions = 두 문항이 같은 열쇠라 한 줄로 합친 수, by_kind{question, question_answer, title_answer}, without_title = 제목이 없어 title_answer 열쇠를 만들지 않은 문항 수(과제별), from_other = 개발 묶음 차단목록에서 더한 파생 줄 수(blocklist-study-v0 등), from_external_not_in_suite = 봉인·채점형 묶음에 싣지 않은 적격 외부 문항(개발 쪽 tune·풀·KMMLU-Redux 등 대조 원천·지문 때문에 못 실은 봉인 문항)에서 더한 파생 줄 수 — final 만(개발 묶음 차단목록을 쓰지 않고 이 명령이 직접 막음)}",
        "pbench.dev": "holdout_dev 에서만(pbench.md §19.5 — 그 밖 명령의 measures.json 에는 이 칸이 없음: 기존 산출이 한 바이트도 안 바뀜): {task_by, tasks{<과제>: {suite 시험 묶음 문항 수, pool 풀 문항 수}}, exam_split{rules_version, seed, gate_requested 요구한 봉인 후보 수, gate_total 실제로 정한 수, gate_overshoot 몫을 넘은 만큼(마지막 묶음이 넘어도 담음), gate_by_year{<연도>: {items 그 연도 문항, quota 몫, gate 정한 수, overshoot}}, gate_by_task{<과제>: n}, gate_ids 봉인 후보 문항 id 목록(문항 글은 어느 산출에도 없음 — v0.1·final_aux 생산이 이 목록을 그대로 받음), gate_ids_sha256 정렬한 id 를 개행으로 이은 글의 sha256, tune_requested·tune 시험 묶음 문항 수·pool 풀 문항 수(기출 분할의 나머지 — 둘 다 배정한 수라 context_dropped_answer_in_prompt 를 빼기 전), components 묶음 수, dev_dropped_by_merge = v0.1 이 묶음을 합쳐 비교에서 빼야 할 문항 수 — 이 산출을 만들 때는 모름(null, data-engineer 가 v0.1 이 나올 때 교집합을 셈)}(exam_split 파라미터가 없으면 null), pool_per_task{n, by_task{<과제>: {groups 묶음 수, pool_groups 풀로 뗀 묶음 수 = min(n, ⌊groups ÷ 2⌋)}}}(pool_per_task 가 없으면 null), context_items 지문이 필요한(context_mode ≠ none) 적격 외부 문항 수(봉인 후보 포함), context_attached 그 가운데 지문을 question 앞에 접은 수(§19.10 — 접지 못하면 input_invalid 라 context_items 와 같음), context_missing 지문을 못 접은 수(0 이어야 함 — 0 이 아니면 거부했을 것), context_docs 읽은 지문 문서 수(context 입력이 없으면 null), context_dropped_answer_in_prompt 접은 지문 안에 정답 글이 들어가 타입 검사(item.answer_not_in_prompt)가 거부할 모양이라 배정 뒤에 싣지 않고 센 문항 수(장부 dropped 와 같은 수), gate_withheld 산출에 싣지 않고 센 봉인 후보 문항 수}",
        "pbench.final.suites": "final(판 6, pbench.md §20.8): 묶음 → {n 문항 수, by_task{<과제>: n}, by_year{<연도>: n}(채점형은 null), position_counts{<과제>: [자리별 수]}} — 문항 글 없음",
        "pbench.final.gate_ids_sha256": "final: 다시 구한 gate 문항 id 목록(§19.4 ①~④)의 sha256 — 고정 기록(config holdout.final_aux_gate_ids_sha256)과 같아야 함. 기출 원천이 없으면 null",
        "pbench.final.context_answer_in_prompt": "final: 지문을 접자 정답 글이 질문에 든 문항을 싣지 않고 센 수 {final_heldout, final_aux, scored} — 0 이 아니면 전체 실행 전에 조율자에게(§20.3 ②)",
        "pbench.final.cross_tier_components": "final: 서로 다른 봉인 묶음의 문항이 한 성분에 든 성분 수(둘 다 학습에서 빠지므로 누출은 아님 — 보고용)",
        "pbench.final.origins": "final: 묶음 → {human, derived, generated} 문항 수(사람 저작 묶음 셋은 generated = 0이어야 함)",
        "pbench.v01_added": "final: v0.1 이 v0 에 더한 것 {units 추가 단위 수, by_source, by_reason, records_with_derived(계약에 뜻이 없어 null), near_dup_applied(근접 중복 간선을 썼나 — S2 true), policy_conflicts(한 성분에 정책이 갈린 수 — 0 이어야 함), groups_changed(묶음 id 가 바뀐 v0 단위 수)}",
        "pbench.giant_component": "final: 한 과제에서 가장 큰 성분의 몫 {max_share, task, n}. 값(config holdout.giant_component_max_share)이 있고 넘으면 postcheck 실패",
        "pbench.final.giant_max_share": "final(판 6 S2): giant_component.max_share 만 수 하나로(게이트 holdout_v01.giant_component 가 읽음 — gate_eval 은 수 하나만 받음). 표본 실행·성분이 없으면 null",
        "pbench.final.unhandled_train_hit_items": "final(판 6 S2): 봉인 묶음(final_heldout·final_aux)의 외부 문항 가운데 prep cross 표시 겹에 문제(item)·문제+정답(item_answer)이 학습 쪽에 있다고 표시된 문항 수(passage·원천 인용은 세지 않음 — D2-0446 ②) — 게이트 holdout_v01.unhandled_train_hits(구조 규칙 0, D2-0449 ④)가 읽음. mix 가 그 표시대로 학습에서 빼는지는 mix 쪽 검사 몫 — 이 수는 표시가 있었던 문항의 수",
        "pbench.final.near_dup": "final(판 6 S2): 근접 중복 단계 {rules{stage, overlap_rules, tmpl, shingle_n, bands, rows}, params{경계값}, accepted_edges{eval_eval, eval_domain, item_edges_not_merged(받아들였지만 항목 단위만으로 된 묶음에 닿아 합치지 않은 간선 수 — 항목은 자기 하나가 묶음)}, accepted_by_length{<길이 구간>: 받아들인 쌍 수}, merged_items(근접 간선으로 성분이 합쳐진 평가 문항 수), components, max_component_share·task·n, domain_records(근접해서 v0.1 에 더해진 학습 쪽 기록 수), by_pair{<원천 쌍>: 간선 수}, template_affixes{<원천>: {n, chars_max, …}}(글은 없음), skipped_by_reason{<원천>: {no_text, too_few_words, answer_token_only}}, domain_records_read}. overlap 의 grid 칸과 같은 함수로 잼(PB-107)",
        "pbench.overlap.pairs": "overlap(판 6 S2): 원천 쌍 → 길이 구간(짧은 쪽 L) → 유사도 띠 → {tmpl: 틀 문구를 뗀 경우 쌍 수, no_tmpl: 안 뗀 경우 쌍 수} — 정확 Jaccard 하한 0.5 를 넘은 후보 쌍(LSH — 낮은 띠는 일부만 잡힘). 글 없음",
        "pbench.overlap.grid": "overlap: 경계값 격자(완전 일치 끝 0~60자 × 0.8 시작 30~120자, 10자 간격 — 규칙 판 ovl-grid-1) 칸마다 {tmpl, no_tmpl} 각각 {merged_items 합쳐지는 평가 문항 수, components 평가 문항이 든 성분 수, max_component_share·task·n 한 과제의 가장 큰 성분 몫(적격 외부 문항 전부 기준 — final 의 거대 성분 경보는 봉인 묶음 기준), domain_records 근접해서 끌려오는 학습 쪽 기록 수, by_pair 원천 쌍별 받아들인 간선 수}",
        "pbench.overlap.template_affixes": "overlap: 틀 문구 제거(tmpl-1)로 떼는 머리·꼬리 조각의 수·길이 {<원천>: {n 조각 수(0~2), chars_max, head_chars, tail_chars, items, items_stripped, items_emptied_kept(다 지워져서 떼지 않은 문항), min_count}} — 조각 글은 싣지 않음",
        "pbench.overlap_skipped_by_reason": "overlap: 짧은 글 규칙 재료 {no_text{<원천>: 글이 없어 대조 못 한 기록 수}, fewer_than_words{<어절 수 k>: {<원천>: k 어절 미만인 기록 수}}(short_min_words 를 고르는 재료), answer_token_only(null — 어휘가 사람 값이라 재지 않음)}",
        "pbench.contam": "final: {train_hit_items{<묶음>: 학습 쪽 표시가 하나라도 있는 평가 문항 수}, kmmlu_hits(KMMLU-Redux ↔ 기출 적중 쌍 수 — 대조 원천이 입력에 없으면 null: 재지 않음), dev_conflicts 개발 묶음 문항이 봉인 문항과 한 성분인 수}",
        "pbench.gen": "final_gen: {items 싣은 문항 수, dropped{near_human_sealed 사람 저작 봉인 문항과 가까워 싣지 않고 센 수, key_collision 두 생성 문항이 같은 열쇠라 차단목록에서 한 줄로 합친 수}, origins{by_model, by_area}}",
        "pbench.ledger": "단위 = 문서(ids — 입력 문서가 보존 단위에 들었나: dropped{not_a_unit_kind, not_selected}; 보존 단위 수는 pbench.units 에 따로)·문항(holdout — dropped{external_not_choice, external_not_human, external_excluded, duplicate_id}; holdout_dev 는 dropped 에 gate_withheld(산출에 싣지 않고 센 봉인 후보)·context_answer_in_prompt(접은 지문 안에 정답 글이 들어 싣지 않고 센 문항)가 더해짐). in = out + Σdropped(공통 §A4)",
        "pbench.sample": "표본 실행 {limit, units_in, units_taken, floor_added(ids), no_extrapolation?(외삽을 못 낸 사유)} — 표본이 아니면 null",
        "pbench.extrapolated_full": "표본 실행의 전체 외삽(판 2) {basis{by = 단위 또는 후보 묶음, ratio = 그 단위의 전체 ÷ 표본, inherited}, wall_seconds = fixed_seconds + (표본 시간 − fixed_seconds) × ratio, peak_rss_mb = fixed_rss_mb + (표본 peak − fixed_rss_mb) × ratio, fixed_seconds = 표본을 고른 직후까지(이어받으면 입력을 읽기 전), fixed_rss_mb, memory_rule = holds_units, base_rss_mb = 입력을 읽기 전 메모리(기록)} — 표본이 아니면 null",
        "pbench.wall_seconds": "이 실행의 벽시계 초",
        "pbench.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB)",
    },
}  # GENERATED
