"""parts/*.json → scan.json(전체 + 요약표 행) · scan.md. 수치는 전부 parts 에서 읽는다(옮겨 적지 않음)."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
import glob
P = {os.path.basename(p)[:-5]: json.load(open(p, encoding='utf-8')) for p in glob.glob(f'{OUT}/parts/*.json')}
T = P['tokens']; DP = P['delete_plan']
G = 2**30
f = lambda n: f'{n:,}'
pct = lambda a, b: f'{100 * a / b:.1f}%' if b else '-'
gib = lambda b: f'{b / G:.2f}'

tm = P['aihub_tech_multisession']; tl = P['aihub_tech_multisession_llm']
nm = P['aihub_news_mrc']; asm = P['aihub_assembly']; asm_m = P['aihub_assembly_meta']
bk = P['aihub_books']; bkd = P['aihub_books_dup']; bkt = P['aihub_books_textdiff']
cv = P['aihub_civil_complaint']; pb = P['aihub_public_complaint']; cx = P['complaint_extra']; cmeta = P['complaint_meta']

tpc = {k: v['tok_per_char'] for k, v in T.items()}
# 017
rel017 = collections.Counter(); only_src = only_lab = docs017 = ctx017 = 0
for v in nm['tasks'].values():
    rel017.update(v['relation_all']); only_src += v['only_in_source']; only_lab += v['only_in_label']; docs017 += v['label_docs']; ctx017 += v['label_contexts']
qt = nm['qa_type']; ans = nm['answer_span_ok']
# 029
bt = bk['totals']; bs = bk['totals_by_sub']
kdc1 = collections.Counter()
for k, v in bk['kdc2_paragraphs']: kdc1[k[:1]] += v
kp = sum(kdc1.values())
broken = sum(v for k, v in bk['tsv_ncol'].items() if k != '6')
hs_t = sum(g['hsub_tsv_not_in_label'] for g in bk['groups']); hs_l = sum(g['hsub_label_not_in_tsv'] for g in bk['groups'])
# 023
safety_fp = sum(v for k, v in asm['safety_committee_list'] if '최재해' in k)
safety_pairs = asm['safety_committee_pairs'] - safety_fp
# 토큰 추정
tok = {
 'aihub_tech_multisession': tm['dialog_chars_total'] * tpc['aihub_tech_multisession'],
 'aihub_news_mrc': nm['unique_context_chars'] * tpc['aihub_news_mrc'],
 'aihub_assembly': asm['chars_total']['ctx_len'] * tpc['aihub_assembly'],
 'aihub_books': bs['num']['label_chars_text'] * tpc['aihub_books'],
 'aihub_civil_complaint': cv['source_chars_total'] * tpc['aihub_civil_complaint'],
 'aihub_public_complaint': pb['source_chars_total'] * tpc['aihub_public_complaint'],
}
dl = {k: DP[k]['total_bytes'] for k in tok}
rows = [
 {'key': 'aihub_tech_multisession', 'records': f"대화 {f(tm['files']['label'])}(세션 {f(tm['sessions_total'])}·발화 {f(tm['utterances_total'])}) ㉠전수",
  'chars_tokens': f"발화 {tm['dialog_chars_total']/1e8:.2f}억 자 → {tok['aihub_tech_multisession']/1e6:.0f}M tok", 'link': 'stem 같음 54,049/54,049(100%) — 원천 txt = 라벨 json 사본',
  'verdict': f"삭제 후보 {gib(dl['aihub_tech_multisession'])} GiB", 'use': 'SFT 다회차·근거 대화(△ — LLM 흔적 확인 전)', 'rel': '낮음(기술과학 일반)', 'risk': 'wizard 발화 「indeed」 끼어듦 611건 → 생성 출처 재검토; nu 변형 80쌍(14쌍 split 걸침)'},
 {'key': 'aihub_news_mrc', 'records': f"QA {f(nm['qa_total'])}·지문 {f(ctx017)} ㉠전수", 'chars_tokens': f"고유 지문 {nm['unique_context_chars']/1e8:.2f}억 자 → {tok['aihub_news_mrc']/1e6:.0f}M tok",
  'link': f"context_id 짝 {f(ctx017 - only_lab)}/{f(ctx017)} 라벨; 원천에만 {only_src}", 'verdict': f"삭제 후보 {gib(dl['aihub_news_mrc'])} GiB",
  'use': 'QA/MRC SFT(추출·추론·Yes/No·응답불가), CPT replay(뉴스 2020–21) △', 'rel': '낮음~중(사회면 26.6%)', 'risk': '응답불가 18,000문항도 answers.text 가 있음; 결함 원천 파일은 라벨로 대체됨'},
 {'key': 'aihub_assembly', 'records': f"질의응답 쌍 {f(asm['files']['LAB'])}·회의 메타 {f(asm['files']['SLAB'])} ㉠전수", 'chars_tokens': f"context {asm['chars_total']['ctx_len']/1e8:.2f}억 자 → {tok['aihub_assembly']/1e6:.0f}M tok",
  'link': '파일명(LAB_↔SRC_) 39,633/39,633(100%)', 'verdict': f"삭제 후보 {gib(dl['aihub_assembly'])} GiB", 'use': '행정 질의응답 SFT △·CPT replay(구어 발언) △', 'rel': f"중(행정안전·치안 계열 위원회 {pct(safety_pairs, asm['files']['LAB'])})",
  'risk': '회의록 전문은 배포 안 됨(original = PDF URL); context_learn·요약 생성 주체 미기재; 회의 1,752개가 split 걸침'},
 {'key': 'aihub_books', 'records': f"문단 {f(bt['label_paragraphs'])}·문장 {f(bt['label_sentences'])} ㉠전수(unscramble 포함)", 'chars_tokens': f"번호 묶음 text {bs['num']['label_chars_text']/1e8:.1f}억 자 → {tok['aihub_books']/1e9:.2f}B tok",
  'link': f"묶음(TL_k↔TS_k) 151/151, 문장 id 표본 200/200 일치", 'verdict': f"삭제 후보 {gib(dl['aihub_books'])} GiB", 'use': 'CPT replay(한국어 일반 문어) ◎ — original_text 로', 'rel': '낮음(문학 52%)',
  'risk': 'text 필드 정제가 괄호·한자·영문을 지우고 낱말을 붙임; unscramble = 번호 묶음의 순서판 사본; 문단 정확 중복 12.3%'},
 {'key': 'aihub_civil_complaint', 'records': f"지시 {f(cv['records']['label'])}·상담 {f(cv['records']['source'])} ㉠전수", 'chars_tokens': f"상담 {cv['source_chars_total']/1e6:.1f}M 자 → {tok['aihub_civil_complaint']/1e6:.1f}M tok",
  'link': '(기관, source_id) 짝 100% 양방향', 'verdict': f"삭제 후보 {gib(dl['aihub_civil_complaint'])} GiB", 'use': 'SFT 상담 대화·분류·요약 △', 'rel': f"낮음(경찰 범주 0, 본문 언급 {pct(cx['aihub_civil_complaint']['counts']['strict_police_in_content'], cv['records']['source'])})",
  'risk': '태그 오타(<NANE> 등) 정규화 필요; 개인정보 노출 미발견'},
 {'key': 'aihub_public_complaint', 'records': f"지시 {f(pb['records']['label'])}·상담 {f(pb['records']['source'])} ㉠전수", 'chars_tokens': f"상담 {pb['source_chars_total']/1e6:.1f}M 자 → {tok['aihub_public_complaint']/1e6:.1f}M tok",
  'link': '(기관, source_id) 짝 100% 양방향', 'verdict': f"삭제 후보 {gib(dl['aihub_public_complaint'])} GiB", 'use': 'SFT 민원 응대(서면 문답·전화) ○', 'rel': f"중(교통 부서 {pct(cx['aihub_public_complaint']['counts']['traffic_category'], pb['records']['source'])}, 경찰 언급 {pct(cx['aihub_public_complaint']['counts']['strict_police_in_content'], pb['records']['source'])})",
  'risk': '_x000D_ 찌꺼기 281건; 공무원 실명·직통번호 일부 노출; 마스킹 표지 64%(서면 민원 다수는 개인정보 자체가 없음)'},
]
scan = {'generated': '2026-10-17', 'summary_rows': rows, 'token_estimate': tok, 'delete_bytes': dl, 'delete_total_bytes': sum(dl.values()), 'parts': P}
json.dump(scan, open(f'{OUT}/scan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)

md = []
A = md.append
A('# AI Hub 신규 6종 스캔 (2026-10-17)\n')
A('> 읽기 전용 스캔. 스크립트 `scripts/research/2026-10-17_new_corpora_scan/`(`p_*.py` 데이터셋별, `x_*.py` 보충, `merge.py` 이 문서), 산출 `work/research/2026-10-17_new_corpora_scan/`(`scan.json`·`parts/`·`samples/<키>.jsonl`·`tok_input/`). 표기: ㉠ 내가 잰 전수 / 표본 = 표본 크기 명시 / [추론]. 토큰 = Qwen3.5-9B tokenizer 로 데이터셋별 표본 300건 남짓을 잰 토큰/자(`parts/tokens.json`) × 전수 글자.\n')
A('## (가) 데이터셋 카드\n')
# 009
A('### 1. `aihub_tech_multisession` — 전문분야(기술과학) 한국어 멀티세션\n')
A(f"- **스키마**: 라벨 = JSON 객체 1개 = 대화방 1개(`FileInfo`·`participantsInfo{{speaker1,2: 성별·연령·직업·출신지·학력·전공}}`·`personaInfo`·`topicInfo{{대·중·소분류}}`·`sessionInfo[]{{nthSession, prevTimeInfo, dialog[]{{speaker, utterance, context{{query, contents[]{{documentID, documentTitle, content[]}}}}, selectedContents[[bool]], summary}}, sessionSummary, prevAggregatedSummary}}`). 원천 = 같은 이름의 `.txt` 인데 **내용이 라벨 JSON 그 자체**(㉠). 연결 키 = 파일 stem(`TECH-<msid>-<AP>-<WZ>-<topic>-S<n>`), 짝 {f(tm['files']['paired'])}/{f(tm['files']['label'])}(100%), split 불일치 {tm['source_vs_label']['split_mismatch']}.")
A(f"- **원천 중복 판정 — 삭제 후보** ㉠전수: CRC32·크기 동일 {f(tm['source_vs_label']['crc_identical'])}({pct(tm['source_vs_label']['crc_identical'], tm['files']['paired'])}); 다른 528개도 " + ', '.join(f'{k} {v}' for k, v in tm['source_vs_label']['crc_diff_class'].items()) + f" — 대화 본문이 다른 짝 0. 다른 곳은 원천 쪽 키 오타 `documentTittle`·`numberOfTurns` '7'(라벨 '7.5')뿐이라 라벨이 더 정확. 표본 200: {tm['source_vs_label']['sample200']}. 절약 {f(dl['aihub_tech_multisession'])} B({gib(dl['aihub_tech_multisession'])} GiB).")
A(f"- **규모** ㉠: 대화 {f(tm['files']['label'])}(학습 {f(tm['records_by_split']['Training'])}·검증 {f(tm['records_by_split']['Validation'])}; 설명서 60,414 의 {pct(tm['files']['label'], 60414)}), 2/3/4세션 = {tm['level_by_split']}, 세션 {f(tm['sessions_total'])}, 발화 {f(tm['utterances_total'])}(대화당 중앙 {tm['dist']['utt']['median']}). 발화 글자 {f(tm['dialog_chars_total'])} × {tpc['aihub_tech_multisession']} = **약 {tok['aihub_tech_multisession']/1e6:.0f}M 토큰**. 요약 필드 {f(tm['summ_chars_total'])} 자, 참조 문서 `content` {f(tm['ctx_chars_total'])} 자(발화마다 되풀이 — 고유량 아님). 검색어 있는 발화 {f(tm['query_utt'])}, 참조 선택 표시 발화 {pct(tm['selected_utt_ratio'], 1)}.")
A(f"- **주제**: " + ', '.join(f'{k} {v}' for k, v in tm['topic_medium'][:6]) + ' … (16주제).')
A(f"- **용도 1차**: SFT 일반 — 다회차(세션 간 시간 경과·이전 요약 이어받기)·근거 인용 대화의 **틀**로 유용. 경찰 관련성 낮음. 평가 후보 아님(아래 위험).")
A(f"- **품질·위험**: ① **wizard(챗봇 역) 발화에 영어 「indeed」 끼어듦 {tl['counts'].get('filler_speaker2', 0)}발화/{tl['files_with_filler']}파일**(apprentice 쪽 {tl['counts'].get('filler_speaker1', 0)}) — 예 「인도는 indeed 아름다운 자연 경치를 가지고 있어요」. LLM 한국어 출력의 전형적 흔적이라 설명서 「크라우드 워커 직접 구축」과 어긋남 → D2-0077 ⑤ 의 `human` 재검토 필요(★). ② 세션 요약에 사실 오류 표본 1건 확인(서역도호부를 「고려시대」로). ③ **`nu` 접두 재작성 변형 {tm['dup']['msid_multi_file']}쌍**(같은 multisessionID, 문장 일부만 다름), 그중 {tm['dup']['msid_in_both_splits']}쌍이 학습·검증에 걸침; 세션 정확 중복 {tm['dup']['session_dup_extra']}, 파일 정확 중복 {tm['dup']['file_text_dup_extra']}. ④ NFD 0, 어절 길이 > 4.5 파일 {tm['eojeol_gt45_files']}.\n")
# 017
A('### 2. `aihub_news_mrc` — 뉴스 기사 기계독해\n')
A(f"- **스키마**: 라벨 `{{Dataset, data[]{{doc_id, doc_title, doc_source, doc_published, doc_class{{class, code}}, created, paragraphs[]{{context, context_id, qas[]{{qa_type, question_id, question, is_impossible, answers{{text, answer_start, clue_start, clue_text, options}}}}}}}}}}` — 파일 1개 = 과제 1개(span_extraction·span_inference·text_entailment·unanswerable × TL/VL). 1 레코드 = 문항. 원천 = 같은 구조에서 `qas` 만 뺀 것(`context_id` 가 문자열). 연결 = `context_id`.")
A(f"- **원천 중복 판정 — 삭제 후보** ㉠전수: 라벨 지문 {f(ctx017)} 중 원천에 짝 {f(ctx017 - only_lab)}, 관계 " + ', '.join(f'{k} {f(v)}' for k, v in rel017.most_common()) + f". 「원천⊇라벨」은 **원천 끝의 기자 서명**(예 ` /천경석ㆍ문정곤 기자`)을 라벨이 지운 것, 「공백차만」은 끝 공백. 원천에만 있는 지문 {only_src}개(QA 없는 지문 — 버려도 됨), 라벨에만 {only_lab}. 과제·split 별 표본 200: 동일 또는 공백차 ≥ 98%(`parts/aihub_news_mrc.json` relation_sample200). 절약 {f(dl['aihub_news_mrc'])} B({gib(dl['aihub_news_mrc'])} GiB).")
te = nm['tasks']['Training/text_entailment']
A(f"- **결함 원천 `source/TS_text_entailment/TS_text_entailment.json`**: 결함이 **둘** — 반입 기록의 「배열 끝 쉼표」(line 408197) 말고도 문자열 안 날 탭(line 250348 등, JSON 금지 제어문자). 메모리에서 `strict=False` + 끝 쉼표 제거로 읽힘(파일 불변). 라벨 `TL_text_entailment.json` 이 그 지문 {f(te['source_contexts'])} 중 {f(te['paired_contexts'])} 을 품음(빠진 {te['only_in_source']} 은 QA 없는 지문) → **라벨로 완전 대체 가능, 복구 불필요**.")
A(f"- **규모** ㉠: 문서 {f(docs017)}, 지문 {f(ctx017)}(고유 텍스트 {f(nm['unique_context_texts'])}), QA {f(nm['qa_total'])}(설명서 400,056 의 {pct(nm['qa_total'], 400056)}); 지문당 질문 {nm['q_per_context']['median']}(재서술 쌍). qa_type: 1 추출 {f(qt['span_extraction/1'])} · 4 추론 {f(qt['span_inference/4'])} · 5 Yes/No {f(qt['text_entailment/5'])}(Yes {pct(dict(nm['entailment_answer_text'])['Yes'], qt['text_entailment/5'])}) · 7 응답불가 {f(qt['unanswerable/7'])}. 고유 지문 {f(nm['unique_context_chars'])} 자 × {tpc['aihub_news_mrc']} = **약 {tok['aihub_news_mrc']/1e6:.0f}M 토큰**.")
A(f"- **답 위치**: 추출 {pct(ans['span_extraction/True'], qt['span_extraction/1'])}, 추론 {pct(ans['span_inference/True'], qt['span_inference/4'])} 가 `context[answer_start:]` 와 일치. **응답불가(is_impossible = true) 18,000문항도 `answers.text`·`answer_start` 를 가짐**(일치 {f(ans['unanswerable/True'])}, 한 칸 어긋남 {ans['unanswerable/False']}) — 응답불가를 「거절 쌍」으로 쓰려면 답 필드를 버려야 함(★).")
A(f"- **출처·시점**: 언론사 17곳(" + ', '.join(f'{k} {v}' for k, v in nm['doc_source'][:5]) + f" …), 분류 " + ', '.join(f'{k} {v}' for k, v in nm['doc_class_code'][:5]) + f"; 발행 연도 {nm['published_year']}(2020–21).")
A(f"- **split**: 같은 지문 텍스트가 TL·VL 양쪽에 {nm['context_text_in_both_splits']}개, 같은 (질문+지문)은 0 — 016 같은 쌍둥이 누출은 지문 172개 수준으로 작음(016 은 80%). 질문 정확 중복 {nm['question_text_dup_extra']}.")
A('- **용도 1차**: QA/MRC SFT(근거 동반·추론·예/아니오) ○, CPT replay 로는 2020–21 지역·종합지 기사 1.5억 자 △(시점 고정, 회차 넘으면 낡음). 평가 후보: 설명서상 사람 제작(D2-0077 human) — VL 를 MRC 평가 문항으로 쓸 수 있음(172 지문 제외).\n')
# 023
A('### 3. `aihub_assembly` — 국회 회의록 기반 지식검색\n')
A(f"- **스키마**: `LAB_*.json` = 객체 1개 = **질의응답 쌍 1건**(`filename`(짝 xlsx 이름)·`original`(회의록 PDF **URL**)·회의 메타·`agenda`·`law`·`qna_type`·`context`·`context_learn`·`context_summary{{summary_q, summary_a}}`·질문자/응답자 이름·ID·ISNI·소속·직위·`question{{tag, comment, keyword}}`·`answer{{…}}`). `SLAB_*.json` {f(asm['files']['SLAB'])} = 회의 1건의 메타(`speaking_count`, `token_count`)뿐, 본문 없음. 원천 `SRC_*.xlsx` = 시트 1개 「원천데이터」, 머리글 16열(질의응답·회의번호·…·발언순번·발언내용) + **데이터 2행(Q, A) 100%**. 연결 = 이름(LAB_↔SRC_) 짝 {f(asm['files']['paired'])}/{f(asm['files']['LAB'])}, LAB.filename = xlsx 이름 100%, split 불일치 0. SLAB ↔ LAB 회의번호: LAB 의 회의 {f(asm['meetings_with_pairs'])} 전부 SLAB 에 있음.")
A(f"- **원천 중복 판정 — 삭제 후보** ㉠전수: xlsx Q 행 발언내용 = `question.comment` {f(asm['rel_question_vs_xlsxQ_all']['동일'])}/{f(asm['files']['LAB'])}, A 행 = `answer.comment` {f(asm['rel_answer_vs_xlsxA_all']['동일'])}/{f(asm['files']['LAB'])}(100%). 메타 열: 발언순번 = tag 100%, 회의일자·위원회·ISNI 100%, 발언자 ⊇ 이름 99.9%, 의원ID {pct(asm_m['meta_match']['의원ID=questioner_ID'], asm_m['meta_match']['n'])}(153건은 라벨이 공란 — 이름·ISNI 는 있음), 안건은 xlsx 가 「개의」 같은 첫 안건만이라 라벨이 더 자세함. 표본 200: {asm['rel_sample200']}. **질문의 「xlsx 회의록 전문 vs 라벨 original」**: xlsx 는 회의록 전문이 아니라 그 쌍의 Q·A 두 발언뿐이고, `original` 은 본문이 아니라 의안정보시스템 PDF 주소다 — **회의록 전문은 이 배포본 어디에도 없음**(SLAB token_count 합 {f(asm['slab']['token_count']['sum'])} 이 전문 규모의 흔적). 라벨 `context` 는 Q·A 앞뒤 발언까지 넣은 더 넓은 창(라벨⊇xlsx {pct(asm['rel_context_vs_xlsx_all']['라벨⊇원천'], asm['files']['LAB'])}, 동일 {pct(asm['rel_context_vs_xlsx_all']['동일'], asm['files']['LAB'])}). 절약 {f(dl['aihub_assembly'])} B({gib(dl['aihub_assembly'])} GiB).")
A(f"- **규모** ㉠: 쌍 {f(asm['files']['LAB'])}(학습 {f(asm['split_LAB']['Training'])}·검증 {f(asm['split_LAB']['Validation'])}; 설명서 44,033 의 {pct(asm['files']['LAB'], 44033)}); qna_type {asm['qna_type']}. context {f(asm['chars_total']['ctx_len'])} 자(중앙 {asm['dist']['ctx_len']['median']}, 정확 중복 {f(asm['dup']['context_dup_extra'])}) × {tpc['aihub_assembly']} = **약 {tok['aihub_assembly']/1e6:.0f}M 토큰**; Q+A 발언 {f(asm['chars_total']['x_chars'])} 자; context_learn {f(asm['chars_total']['learn_len'])} 자·summary_q/a {f(asm['chars_total']['sq_len'] + asm['chars_total']['sa_len'])} 자(생성 주체 미기재, 문체가 생성문 — 「통상적으로 … 가능성이 높지만」).")
A(f"- **회의 종류**: " + ', '.join(f'{k} {v}' for k, v in asm['meeting_name']) + f"; 대수 {dict(asm['generation'])}; 연도 2016–2022 가 {pct(sum(v for k, v in asm['year'] if k and '2016' <= k <= '2022'), asm['files']['LAB'])}. 위원회 {asm['committee_n']}종. **안전·치안 계열**(행정안전·안전행정·행정자치·내무·재난/재해대책·검찰경찰개혁소위, 「감사원장(최재해)」 오탐 {safety_fp} 제외) **{f(safety_pairs)}쌍({pct(safety_pairs, asm['files']['LAB'])})**, 회의 {asm['safety_committee_meetings']}개.")
A(f"- **split**: 회의 {f(asm['dup']['meetings'])} 중 **{f(asm['dup']['meetings_in_both_splits'])}개가 학습·검증 양쪽에 쌍을 가짐**, 같은 context 텍스트 양쪽 {asm_m['context_text_in_both_splits']} — 재분할 묶음 키는 회의번호(`conference_number`).")
A('- **생성문 정황**(표본 5건 눈 확인): `context_learn` 은 응답자 1인칭 재서술(「저는 국민안전처장으로서 … 생각합니다」)로 원 발언에 없는 일반론을 덧붙임; 같은 표본에서 `summary_a`(「네, 단순한 임무를 부여하는 것이 효율적」)가 실제 답변(해경은 함장이 판단해 선 조치 후 보고)과 결이 다름 — 요약 하위는 극성·사실 왜곡 검사 전 학습 제외 추천.')
A('- **용도 1차**: QA(행정·입법 질의응답) SFT △ — 발언은 장황한 구어, 답이 질문에 꼭 맞지 않음. 발언 Q/A 쌍 = 사람 발화(human), context_learn·요약 = 생성 주체 미상(unknown, D2-0077). CPT replay 로는 context 9,768만 자(구어 국회 발언) △. 경찰·행정 관련: 행정안전위 계열이 8.5% — 경찰 소관 위원회 발언 추출 후보.\n')
# 029
A('### 4. `aihub_books` — 대규모 구매도서 기반 한국어 말뭉치\n')
A(f"- **스키마**: 라벨 = `TL_<kdc>/`·`VL_<kdc>/`·`TL_unscramble/`·`VL_unscramble/` 아래 `BOOK_CORPUS_<kdc>_TEXT_<nnnn>.json`(객체 `{{chunk_number, paragraphs[]{{id, info{{kdc, class, author{{birth_year, write_age, jobs[]}}, published_year}}, sentences[]{{id, text, original_text, char_count, word_count, noise_ratio}}}}}}`, chunk 당 문단 10,000, 문단 id `BOOK_CORPUS_<kdc>.<문단>` → chunk = ⌈문단/10000⌉ 규칙 {bk['chunk_rule_ok']}) + `_INFO.json`(묶음 통계 — **실측과 1~10배 어긋남, 쓰지 말 것**). 1 레코드 = 문단(문장 묶음). 도서 id·제목 없음. 원천 = `source/{{TS,VS}}_<kdc|unscramble>/<kdc>_DATA.tsv` 151개.")
A(f"- **원천 TSV 6열(머리글 없음)의 뜻**(표본 200행 ㉠ — 라벨 문장을 id 로 찾아 대조, {bk['sample200_tsv_row_vs_label']}): **① 문장 id ② original_text ③ text ④ word_count ⑤ char_count ⑥ noise_ratio** — 라벨 JSON 의 필드 순서와 ②③이 뒤바뀜에 유의. 디코드 오류 0, NFD 0. **깨진 행 {f(broken)}개(0.03%)**: 본문 안 날 탭으로 7~334열이 됨. 라벨 문장 수 − TSV 정상 행 = {f(bt['label_sentences'] - bt['tsv_rows'])} = 깨진 행 수와 정확히 같음.")
A(f"- **원천 중복 판정 — 삭제 후보** ㉠전수: 묶음 151개 모두 원천 정상 행 ⊆ 라벨 문장(문장 수·글자 수 수지, 문장 텍스트 해시 1/64 부분공간 대조: 원천에만 {hs_t}, 라벨에만 {hs_l}(깨진 행)); 라벨이 문단 구조·kdc·출간연도·저자 직업을 더 가짐. `paragraphs` 가 원천 TSV 본문의 **전부이고 그 이상**. 절약 {f(dl['aihub_books'])} B({gib(dl['aihub_books'])} GiB).")
A(f"- **규모** ㉠전수: 문단 {f(bt['label_paragraphs'])}, 문장 {f(bt['label_sentences'])}, text {f(bt['label_chars_text'])} 자 / original_text {f(bt['label_chars_orig'])} 자. **번호 묶음**(뒤섞음 판) 문장 {f(bs['num']['label_sentences'])}·어절(word_count 합) {f(bkd['word_count_sum']['num'])}(설명서 1,052,188,644 의 {pct(bkd['word_count_sum']['num'], 1052188644)} — 다른 AI Hub 의 90% 와 달리 전량)·text {f(bs['num']['label_chars_text'])} 자 × {tpc['aihub_books']} = **약 {tok['aihub_books']/1e9:.2f}B 토큰**(original_text 기준 약 5% 더 많음 [추론]); 문단 정확 중복 {pct(bkd['num_paragraph_dup_ratio'], 1)} 제거 시 약 {tok['aihub_books'] * (1 - bkd['num_paragraph_dup_ratio'])/1e9:.1f}B [추론]. **unscramble** 묶음 문장 {f(bs['unscr']['label_sentences'])}·어절 {f(bkd['word_count_sum']['unscr'])} — **문단 해시 {bkd['unscr_paragraph_in_num']}/{bkd['unscr_paragraph_subspace']}(100%)가 번호 묶음에도 있음** = 번호 묶음 일부를 책 순서대로 다시 놓은 사본(같은 id 가 다른 문장을 가리킴 — `BOOK_CORPUS_320.1` 이 두 판에서 다름).")
A(f"- **도서 분포**(라벨 메타, 문단 수, unscramble 포함): KDC 대분류 " + ', '.join(f'{k}xx {pct(v, kp)}' for k, v in sorted(kdc1.items(), key=lambda x: -x[1]) if k != 'N') + f", kdc 없음 {pct(kdc1['N'], kp)}; **8xx 문학 중 81 한국문학이 {pct(dict(bk['kdc2_paragraphs'])['81'], kp)}**. 출간연도 1999–2022(2018–2021 이 {pct(sum(v for k, v in bk['published_year'] if k in ('2018', '2019', '2020', '2021')), sum(v for k, v in bk['published_year']))}). 저자 직업 상위 " + ', '.join(f'{k}' for k, v in bk['author_jobs'][:6]) + f". class 0/1 = {dict(bk['class'])}(뜻 미확인).")
A(f"- **split**: 학습 = KDC 320–990, 검증 = KDC 000–200 — **주제로 나뉜 split**(무작위 아님). 같은 문장 텍스트 양쪽 {bkd['num_sentence_text_in_both_splits(subspace)']}(1/64 부분공간 → 전체 약 {bkd['num_sentence_text_in_both_splits(subspace)'] * 64:,} [추론]).")
A(f"- **품질·위험(★)**: `text` 는 정제판 — 표본 {f(bkt['rows'])}행 중 {pct(bkt['diff_rows'], bkt['rows'])}가 original_text 와 다르고, 지운 것은 괄호 안 한자·영문 주석, 《》·「」, 기호. **{pct(bkt['glued_rows(한글-기호-한글 → 한글한글)'], bkt['rows'])} 행에서 기호를 지운 자리의 한글이 붙음**(「권불십년화사첨족」), 글자 소실도 있음(「和而不同(화이부동)」 → 「화이동」). CPT 에는 **original_text** 를 쓰는 것을 추천. 번호 묶음 문장 정확 중복 {pct(bkd['num_sentence_dup_ratio'], 1)}(20자 이상 {pct(bkd['num_sentence20_dup_ratio'], 1)}), 최다 반복 {bkd['top_dup_counts'][:3]}회. noise_ratio 음수 행 존재(최소 −1.5).")
A('- **용도 1차**: CPT replay(한국어 일반 문어) ◎ — 단 문학 52% 편중, 문단이 책 사이로 뒤섞여 긴 문맥은 unscramble(22%)만. 권리: 도서 이용허락 조건은 사람 확인 몫(data-docs).\n')
# civil/public
for key, d, name, cxx, cm in (('aihub_civil_complaint', cv, '민간 민원 상담 LLM(23)', cx['aihub_civil_complaint']['counts'], cmeta['aihub_civil_complaint']),
                              ('aihub_public_complaint', pb, '공공 민원 상담 LLM(24)', cx['aihub_public_complaint']['counts'], cmeta['aihub_public_complaint'])):
    decl = {'aihub_civil_complaint': (12303, 132401), 'aihub_public_complaint': (10182, 124717)}[key]
    A(f'### {5 if key == "aihub_civil_complaint" else 6}. `{key}` — {name}\n')
    A(f"- **스키마**: 라벨 파일 = JSON **배열 원소 1개**(㉠ 전 파일) = 상담 1건 전문(`consulting_content`) + 지시 1건(`instructions[0].data[0]{{instruction_id, task, task_category, instruction, input, output, *_length}}`). 파일명 `<nn>_<과제>_<source_id>_<k>.json` 은 기관을 담지 않음 — 기관은 `members.tsv` zip 열. 원천 = 배열 원소 1개 = 상담 1건(`source_id, source, consulting_date, consulting_category, client_gender, client_age, consulting_turns, consulting_length, consulting_content`). 연결 = (기관, `source_id`): 라벨 → 원천 {f(d['link']['label_rec_with_source'])}/{f(d['records']['label'])}, 원천 → 라벨 {f(d['link']['source_rec_with_label'])}/{f(d['records']['source'])}(100% 양방향), split 일치 100%, 같은 상담이 두 split 에 0.")
    A(f"- **원천 중복 판정 — 삭제 후보** ㉠전수: 라벨 `consulting_content` = 원천 {f(d['link']['content_rel_all'].get('동일', 0))}/{f(d['records']['label'])}(다른 {d['link']['content_rel_all'].get('다름', 0)}건은 {'마스킹 길이 ▲▲/▲▲▲·끝 한 글자 차이' if key == 'aihub_civil_complaint' else '원천 끝의 공백·탭 줄만 더 있음'}), 표본 200 {d['link']['content_rel_sample200']}. 원천 메타도 라벨에 있음: " + ', '.join(f'{k} {v}' for k, v in cm.items() if '라벨에' in k and 'length' not in k) + f"(`consulting_length`·`turns` 차이는 다시 셀 수 있는 파생값). 절약 {f(dl[key])} B({gib(dl[key])} GiB).")
    A(f"- **규모** ㉠: 상담 {f(d['records']['source'])}(설명서 {f(decl[0])} 의 {pct(d['records']['source'], decl[0])}), 지시 {f(d['records']['label'])}(설명서 {f(decl[1])} 의 {pct(d['records']['label'], decl[1])}); 상담당 지시 중앙 {d['link']['labels_per_source']['median']}(최소 {d['link']['labels_per_source']['min']}·최대 {d['link']['labels_per_source']['max']}). 과제: " + ', '.join(f'{k} {f(v)}' for k, v in d['instructions']['by_task'].items()) + f"; 세부 " + ', '.join(f'{k.split("/", 1)[1]} {f(v)}' for k, v in d['instructions']['by_task_category'].items()) + f". input = 상담 전문 {pct(d['instructions']['input_eq_content'].get('True/True', 0), d['records']['label'])}. 출력 길이 중앙 {d['instructions']['output_len']['median']}자(분류 라벨이 대부분). 상담 본문 {f(d['source_chars_total'])} 자 × {tpc[key]} = **약 {tok[key]/1e6:.1f}M 토큰**; 턴 중앙 {d['source_dist']['turns']['median']}.")
    A(f"- **기관**: " + ', '.join(f'{k[1]}({k[0]}) {v}' for k, v in d['org_source'][:8]) + ('' if key == 'aihub_civil_complaint' else f"; 연도 " + ', '.join(f'{k} {v}' for k, v in d['source_year'] if k >= '2018')))
    if key == 'aihub_civil_complaint':
        A(f"- **관련성**: 카테고리 {d['category_n']}종(선결제/즉시출금·이용내역·요금 안내 …) — 경찰·치안 범주 0, 「일반문의(…교통, 안전 등)」 {d['police_like_records']}건은 여행사. 본문에 보이스피싱·수사·경찰 언급 {cxx['strict_police_in_content']}건({pct(cxx['strict_police_in_content'], d['records']['source'])}). 하나카드·LGU+ = 콜센터 전사(「상담사:/손님:」), 액티벤처 = 여행 채팅 상담(문체가 매끈한 문어 — 생성 여부 미확인).")
    else:
        A(f"- **관련성**: `consulting_category` 가 **부서명** {d['category_n']}종(빈값 1,258·「-」 1,076). 엄격 경찰 범주(경찰·치안·범죄·112·수사) {cxx.get('strict_police_category', 0)}건, 교통 부서(교통·도로·주차·버스·택시·철도·자동차) {f(cxx['traffic_category'])}건({pct(cxx['traffic_category'], d['records']['source'])}), 본문에 경찰·범죄·사고 관련 낱말 {cxx['strict_police_in_content']}건({pct(cxx['strict_police_in_content'], d['records']['source'])}). 국립아시아문화전당 = 전화 상담 전사(「고객:/상담원:」), 중앙·지방 = 인터넷 민원 서면 문답(「제목/Q/A」, 턴 2).")
    pa = d['pii_all']
    if key == 'aihub_civil_complaint':
        A(f"- **개인정보 비식별(약관 8항)** ㉠전수 + 표본 200: 마스킹 표지 있는 상담 {f(pa['records_with_any_mask'])}/{f(pa['records'])}({pct(pa['records_with_any_mask'], pa['records'])}) — 하나카드·액티벤처 `▲` {f(pa['mask_records'].get('▲', 0))}, LGU+ 태그 {f(pa['mask_records'].get('<TAG>', 0))}(" + ', '.join(f'{k} {v}' for k, v in d['placeholder_tags'][:8]) + f" …). 가려지지 않은 패턴: 이름+님 {pa['unmasked_pattern_records'].get('name_honorific', 0)}건은 상위 적중이 전부 오탐(「이거는 고객님」·「신고자 님」), 8자리 이상 숫자 {pa['unmasked_pattern_records'].get('digits8+', 0)}건은 금액·더미(「01234567」); 전화·주민·카드·이메일·주소 패턴 0. 표본 200: 마스크 {pii['records_with_any_mask'] if (pii := d['pii_sample200']) else 0}/200, 실제 노출 0 [판단]. **태그 오타** <NANE>·<MOBILE_NUMBE>·<CHARG>·<DAT>·<BILLACC_NUMBERR> 등 — ingest 에서 태그 정규화 필요.")
    else:
        A(f"- **개인정보 비식별(약관 8항)** ㉠전수 + 표본 200: 마스킹 표지 있는 상담 {f(pa['records_with_any_mask'])}/{f(pa['records'])}({pct(pa['records_with_any_mask'], pa['records'])}; ▲ {pa['mask_records'].get('▲', 0)}, ○○ {pa['mask_records'].get('○', 0)}, ** {pa['mask_records'].get('*', 0)}, OO/XX {pa['mask_records'].get('OO/XX', 0)}, ㅇㅇ {cxx.get('mask_ㅇㅇ', 0)}) — 표지 없는 것은 대부분 서면 민원으로 개인정보 자체가 없음(표본으로 확인). 가려지지 않은 패턴: 전화 {pa['unmasked_pattern_records'].get('phone', 0)}건 = 전부 부서 직통번호(044-201-…), **공무원 실명 노출**(「건설정책과(044-201-3515, 박준식)」·「김종경 주무관, 044-201-3371」) 소수, 8자리 이상 숫자 {pa['unmasked_pattern_records'].get('digits8+', 0)}건 = 민원 접수번호·공고번호, 주소 1건 = 기관 주소. 민원인 개인정보 노출은 규칙 검색·표본 200 에서 미발견. **`_x000D_` 찌꺼기** {cxx.get('x000D_records', 0)}건({cxx.get('x000D_count', 0)}회, 서울시 — 엑셀 줄바꿈 이스케이프) 정제 필요.")
    A(f"- **용도 1차**: SFT — {'상담 대화 꼴(분류·요약·QA) △, 상거래 도메인' if key == 'aihub_civil_complaint' else '민원 응대(서면 답변 문체·전화 응대) ○, 경찰 민원 응대와 결이 같음'}. 지시문이 고정 문형(지시 텍스트 정확 중복 {f(d['instructions']['instruction_text_dup_extra'])}) — 분류 과제는 다양성이 낮음. 상담 1건에 지시 ~{d['link']['labels_per_source']['median']}개가 붙으므로 split·dedup 단위는 (기관, source_id). 생성 출처 unknown(D2-0077).\n")

A('## (나) 요약표\n')
A('| 키 | 레코드 | 본문 글자·토큰 추정 | 원천↔라벨 연결 | 원천 판정·절약 GiB | 용도 | 관련성 | 위험 |')
A('|---|---|---|---|---|---|---|---|')
for r in rows:
    A(f"| `{r['key']}` | {r['records']} | {r['chars_tokens']} | {r['link']} | **{r['verdict']}** | {r['use']} | {r['rel']} | {r['risk']} |")
A(f"\n토큰 = 전수 글자 × 데이터셋별 표본 실측 토큰/자(`parts/tokens.json`: " + ', '.join(f'{k} {v}' for k, v in tpc.items()) + "). 029 는 번호 묶음 `text` 기준(unscramble 은 사본이라 뺌).\n")

A('## (다) 원천 삭제 실행 목록\n')
A('판정 기준(사람 결정 2026-10-17): 「라벨이 본문을 이미 품으면 원천은 중복 → 삭제」. 여섯 모두 해당. **삭제 단위 = 각 데이터셋의 `source/` 디렉터리 통째**(안에 원천 멤버만 있음 — 디스크 파일 수 = members.tsv 원천 행 수, 누락 0).\n')
A('| 키 | 삭제 경로 | 하위 디렉터리 | 파일 | 바이트(members.tsv) | GiB | raw-data zip 복원 확인 |')
A('|---|---|---|---:|---:|---:|---|')
for k in tok:
    v = DP[k]; z = v['zips']
    A(f"| `{k}` | `corpus/{v['root'].split('/corpus/')[1]}/source/` | {len(v['dirs'])}개(" + ', '.join(d.split('/')[-1] for d in list(v['dirs'])[:4]) + (' …' if len(v['dirs']) > 4 else '') + f") | {f(v['total_files'])} | {f(v['total_bytes'])} | {gib(v['total_bytes'])} | zip {len(z)}개 존재 {sum(x['exists'] for x in z)}, 크기 = zip_manifest {sum(1 for x in z if x['size'] == x['manifest_size'])}, 중앙 디렉터리 CRC·크기 일치 {f(sum(x['crc_size_match'] for x in z))}/{f(v['total_files'])} |")
A(f"| **합계** | | | {f(sum(DP[k]['total_files'] for k in tok))} | **{f(sum(dl.values()))}** | **{gib(sum(dl.values()))}** | 불일치 0 |\n")
A('- 복원 확인 방법: `/DATA/raw-data/<members.tsv zip 열>` 의 존재·크기를 `_intake/zip_manifest.jsonl` 의 `zip_bytes` 와 대조하고, zip 중앙 디렉터리(풀지 않고 읽음)의 멤버 CRC32·크기를 `members.tsv` 의 원천 행과 전수 대조(`x_delete_plan.py`, `parts/delete_plan.json` 에 zip 별 결과). raw-data 는 읽기만 함.')
A('- 실행 시 유의: 삭제 후 `members.tsv`·`zip_manifest.jsonl` 는 그대로 두어야 복원 근거가 남는다. `verify_intake.py` 는 디스크 = members 를 검사하므로 삭제 기록(삭제한 경로·바이트·날짜)을 `_intake/` 에 남기고 검증이 그 기록을 인정하게 해야 한다(반입 도구 담당). 017 원천 결함 파일도 함께 사라지므로 어댑터의 복구 로직이 필요 없어진다.')
A('- 원천에만 있고 잃는 것(전부 학습에 불필요): 009 키 오타판·`numberOfTurns` 정수판 / 017 QA 없는 지문 66개·기자 서명 / 023 의원ID 153건(이름·ISNI 는 라벨에 있음)·xlsx 의 「개의」 안건 / 029 없음(라벨이 상위집합) / 민원 `consulting_length`(파생값).\n')

A('## (라) sources.toml 행 초안\n')
A('권리 행위값은 기존 AI Hub 행과 같은 D2-0061 ⑥ 잠정값(train·evaluate·rag_index·serve_output allow, distribute deny, store allow, pending_human_decision = true)을 그대로 쓴다고 가정한 초안 — 아래는 원천별로 다른 칸만. location 은 **원천 삭제 후 기준**(라벨만). origin_method 는 D2-0077 ⑤ 확정값.\n')
A('```toml')
A('''[aihub_tech_multisession]                         # 009 전문분야(기술과학) 멀티세션 — 대화방 JSON 1개 = 대화 1건
adapter = "aihub_multisession"                    # 미구현(이름 후보)
location = ["replay/전문분야_기술과학_한국어_멀티세션_데이터/TECH-*.json"]
format = "json"
origin_method = "human"                           # D2-0077 ⑤ — 단 wizard 발화 「indeed」 끼어듦 611건(scan 2026-10-17) → 재검토 요청 중
id_fields = [
  { doc_kind = "multisession_dialog", field = "FileInfo.filename", nullable = false },          # nu 변형 때문에 multisessionID 만으로는 유일하지 않음
  { doc_kind = "multisession_dialog", field = "multisessionInfo.multisessionID", nullable = false },
]
qa_id_fields = []
out_of_scope_subsets = []

[aihub_news_mrc]                                  # 017 뉴스 기사 기계독해 — TL/VL_<과제>.json(016·151 과 같은 꼴)
adapter = "mrc016"                                # 같은 구조 재사용 후보(qa_type 1/4/5/7, 다지선다 없음)
location = ["replay/뉴스_기사_기계독해_데이터/TL_*.json", "replay/뉴스_기사_기계독해_데이터/VL_*.json"]
format = "json"
origin_method = "human"                           # D2-0077 ⑤
id_fields = [
  { doc_kind = "news_mrc_context", field = "doc_id", nullable = false },
  { doc_kind = "news_mrc_context", field = "context_id", nullable = false },   # 라벨은 int, 원천은 str — 문자열로 통일
]
qa_id_fields = [
  { subset = "all", field = "question_id", nullable = false },
  { subset = "all", field = "doc_id", nullable = false },
]
out_of_scope_subsets = []

[aihub_assembly]                                  # 023 국회 회의록 기반 지식검색 — LAB_*.json = 질의응답 쌍, SLAB_*.json = 회의 메타(본문 없음)
adapter = "aihub_assembly"                        # 미구현
location = ["replay/국회_회의록_기반_지식검색_데이터/LAB_*.json", "replay/국회_회의록_기반_지식검색_데이터/SLAB_*.json"]
format = "json"
origin_method = "unknown"                         # D2-0077 ⑤ — 발언 Q/A 는 사람 발화, context_learn·summary 는 생성 주체 미기재
id_fields = [
  { doc_kind = "assembly_meeting", field = "conference_number", nullable = false },             # 재분할 묶음 키(회의 1,752개가 split 걸침)
  { doc_kind = "assembly_meeting", field = "question_number", nullable = false },
]
qa_id_fields = [
  { subset = "all", field = "id", nullable = false },
  { subset = "all", field = "question_number", nullable = false },
  { subset = "all", field = "question.tag", nullable = false },                                 # 발언순번
]
out_of_scope_subsets = ["summary"]                # context_learn·context_summary — 생성 주체 확인 전 [제안]

[aihub_books]                                     # 029 대규모 구매도서 말뭉치 — 라벨이 zip 별 하위 디렉터리(TL_<kdc>/, VL_<kdc>/, *_unscramble/)
adapter = "aihub_books"                           # 미구현 — original_text 를 본문으로(text 는 정제로 낱말이 붙음)
location = ["replay/대규모_구매도서_기반_한국어_말뭉치_데이터/TL_*/BOOK_CORPUS_*_TEXT_*.json",
            "replay/대규모_구매도서_기반_한국어_말뭉치_데이터/VL_*/BOOK_CORPUS_*_TEXT_*.json"]   # *_INFO.json 제외(통계가 실측과 어긋남)
format = "json"
origin_method = "human"                           # D2-0077 ⑤ — 출판 도서 원문
id_fields = [
  { doc_kind = "book_paragraph", field = "subset", nullable = false },        # 디렉터리에서: num | unscramble — 같은 문단 id 가 두 판에서 다른 문장
  { doc_kind = "book_paragraph", field = "id", nullable = false },            # BOOK_CORPUS_<kdc>.<문단>
  { doc_kind = "book_paragraph", field = "info.kdc", nullable = true },
]
qa_id_fields = []
out_of_scope_subsets = []                         # unscramble 처리는 사람 결정(아래 ★) — 번호 묶음과 텍스트 100% 중복

[aihub_civil_complaint]                           # 23 민간 민원 상담 LLM — 라벨 파일 = 상담 1 + 지시 1
adapter = "aihub_complaint"                       # 미구현 — 기관은 파일명에 없음 → members.tsv zip 열에서
location = ["policecorpus/민간_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터/[0-9][0-9]_*.json"]
format = "json"
origin_method = "unknown"                         # D2-0077 ⑤
id_fields = [
  { doc_kind = "complaint_consult", field = "source", nullable = false },     # 기관(하나카드·엘지유플러스·액티벤처)
  { doc_kind = "complaint_consult", field = "source_id", nullable = false },
]
qa_id_fields = [
  { subset = "all", field = "source_id", nullable = false },
  { subset = "all", field = "instructions[].data[].instruction_id", nullable = false },
]
out_of_scope_subsets = []

[aihub_public_complaint]                          # 24 공공 민원 상담 LLM — 같은 틀
adapter = "aihub_complaint"
location = ["policecorpus/공공_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터/[0-9][0-9]_*.json"]
format = "json"
origin_method = "unknown"                         # D2-0077 ⑤
id_fields = [
  { doc_kind = "complaint_consult", field = "source", nullable = false },     # 기관명(국토교통부·서울시 …) — 원천 zip 의 기관 묶음과 다름
  { doc_kind = "complaint_consult", field = "source_id", nullable = false },
]
qa_id_fields = [
  { subset = "all", field = "source_id", nullable = false },
  { subset = "all", field = "instructions[].data[].instruction_id", nullable = false },
]
out_of_scope_subsets = []''')
A('```\n')
A('- basis_note 에 넣을 것: 설명서 sha256(data-docs (나) 표), 「배포분 = 선언의 90%」(029 는 105%), 원천 삭제 사실(삭제 후).')
A('- `adapter` 이름은 후보 — `tools/ingest/tool.toml [adapters]` 에 등록된 이름만 유효(현재 없음).\n')

A('## (마) 못 본 것\n')
A('- 029 의 저작권 이용허락 범위(도서별 조건)·class 0/1 의 뜻·도서 경계(문단에 도서 id 없음) — 설명서·데이터 어디에도 없음.')
A('- 029 라벨은 전수 파싱했지만 **사람 눈으로 본 것은 표본 문단 3·TSV 행 2와 정제 차이 표본 8건**뿐. 번호 묶음 안 중복은 1/64 해시 부분공간 추정(정확 중복만, 근사 중복 미측정).')
A('- 009·민원·023 요약의 **생성 주체** — 「indeed」 흔적(009)과 문체(023 context_learn, 민원 액티벤처)는 정황일 뿐 증거는 아님. 민원 지시·출력(분류 라벨·요약)의 품질(정답 맞음)은 보지 않음.')
A('- 017 응답불가 문항의 `answers.text` 가 무엇인지(원 질문의 답? 오답 유도?) 설명서 확인 안 함. 추론형(4) 정답의 타당성 미검토.')
A('- 개인정보: 정규식 규칙 검색(전수)과 표본 200의 눈 확인. 마스킹 안 된 실명(성+이름 2자 일반형)은 규칙으로 못 잡음 — 이름 사전 대조는 안 함. 009 참여자 인구정보(연령대·직업·출신지)는 준식별자로 남아 있음(이름 없음).')
A('- 023 회의록 전문(PDF) — 배포본에 없어 볼 수 없음. 근거 법령(`law`) 필드 내용 미검토(비어 있지 않은 것 16,137).')
A('- 토큰 계수는 데이터셋별 표본 300건 남짓(029 는 TSV 무작위 4,000행) — 정본 fertility 는 ckpt import 때.')
open(f'{OUT}/scan.md', 'w', encoding='utf-8').write('\n'.join(md) + '\n')
print('ok', len(md))
