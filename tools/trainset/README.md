# trainset — 결정적 학습 과제 변환과 검증기 묶음

계약: [docs/tools/trainset.md](../../docs/tools/trainset.md)(판 1.1 — 도구 계약 판 1), 공통 규약 [docs/design/vertical-slice.md](../../docs/design/vertical-slice.md).
검증기 정본: [packages/pmodel-verify](../../packages/pmodel-verify)(판 vf-3) — 이 도구는 `src/pmodel_trainset/_vendor/pmodel_verify/` 기계 사본으로 받는다.

```
python -m pmodel_trainset {build|verifiers|sheet|cpt|exam|exam_pool|exam_gen|general} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_trainset postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_trainset toolspec [--check|--write|--sync-copies]
PYTHONPATH=packages/pmodel-gen/src python -m pmodel_gen.devtools vendor sync --tool trainset --package verify --verify   # 검증기 사본 갱신
```

## 구현 상태(구현 회차 5, 2026-11-17)

- 돌아가는 명령: **`verifiers`** — 사본의 등록표에서 `verifiers.json`(판·사본 tree_digest·검증기 여덟의 이름-판·지문·DEPS·답 꼴·보상 갈래 별칭표·사전 검증 셋 결과)을 짓는다. 입력 없음, 결정적(두 번 돌려 content_id 같음).
- **`build`**(회차 2) — 원천 하나의 정제 문서에서 문서 과제 다섯을 짓는다: 판례 `holding_to_summary`(T6)·`holding_polarity`(T7)·`reference_articles`(T8), 법령 `article_number`(T9)·`article_cloze`(T10). 경계 B1~B7 을 장부 이름(`held_out`·`distractor_of_held_out`·`held_out_v01`·`blocklist`·`eval_similar`·`marked`·`blocklist_gen`)으로 셈.
- **`build`**(회차 3) — 같은 원천의 반입 QA 기록(`qa`)에서 QA 과제를 짓는다: 115 쟁점 `aihub_115_issue`·`aihub_115_criminal_issue`(T1 — 판단·근거 발췌·참조조문, 발췌 구간 `evidence_span`) · 형사·행정 법령 문답 `criminal_statute_qa`·`admin_statute_qa`(T2 서술형 + T2′ 4지, 강화학습은 지문 없는 조문 맞히기) · MRC `mrc_span`·`mrc_boolean`·`mrc_choice`·`mrc_unanswerable`(T3 — 답 없음 실행 몫 3u < a) · 선호 쌍 `mrc_unanswerable_pair`(T3′ — 「답 없음」 쌍과 같은 수의 반대 쌍) · 판결·결정·해석례 문답·요약(T11) · 민사 판결 문답 `civil_judgment_qa`(T13). 경찰 몫 이름 `criminal_statute_qa`·`aihub_115_criminal_issue`·`admin_statute_qa_police`(행정 소관 부처를 쉼표로 나눈 값이 `police_ministries` 안).
- 산출 셋 = 지시학습(`sft`)·강화학습(`rl` — 우연 정답률 < 0.25)·선호 쌍(`pref`). 장부 채널 = `sft`·`sft_mcq`(T2′)·`rl`·`pref`·`pref_answer`(반대 쌍 재료). 근접 적중(B4)을 걸린 봉인 항목의 주인으로 나눈 measure `trainset.boundary.near_owner`(사람 결정 D2-0501 ③).
- **`build`**(회차 4) — 019 판결 기록에서 주문 라벨 `disposition_labels`(T4 — 원천 칸 `disposalcontent` 의 문장마다 닫힌 라벨 표 `disp-1`, 원천 코드 `disposalform` 은 읽지 않음, 프롬프트는 문서 머리·주문 구간을 지운 판결문)·죄명 `charge_names`(T5 — 형사만, 프롬프트는 기초사실 칸 `facts.bsisFacts`)·참조조문 `reference_articles`(T8 019 — 원천 칸 `relateLaword`, 프롬프트는 기초사실 칸). 형사·행정 해석례 극성 `interp_polarity`(T12 — `## 회답` 첫 문장 끝말의 극성 시작어 목록 `pol-1`, 사람 검수 통과 전 전부 보류 `review_pending`·기준 미달 `review_failed`).
- **`sheet`**(회차 4) — `interp_polarity` 틀: build 와 같은 함수로 T12 후보(경계 B1~B5 를 지난 것)를 지어 sha256 순 앞 `sample_n` 행 → `audit_sheet`(rows = 질의요지·회답 첫 문장, key = 규칙 판정, 빈 양식 `form/judgments.tsv`). 채운 양식(사람 TSV 또는 에이전트 판정 JSONL — D2-0520)은 build 의 시작 전 검사 `inputs.review_passed` 가 대조(`review.py`).
- **`build`·`sheet`**(회차 5) — 규칙 계산 `deadline_calc`(T14 — 규칙표 `rule-calc-1` 16행·날짜 계산기 `datecalc-1`·공휴일 표 `holidays-1`(2021~2024)·코드 틀 `tmpl-calc-1`, 지시학습 풀이 + 강화학습 `exact-1(date)`). 규칙표의 조 글 sha 를 입력 법령 문서와 대조(`inputs.rule_articles_present`). `rule_table` 틀 시트(공휴일·규칙 행·풀이 예시) → 두 에이전트 판정 JSONL → 둘 다 「맞음」인 규칙만 채택(`calc_gate`). 019 죄명·참조조문은 중복 표시로만 빠진 지문 문서(대표가 019 밖)를 다시 씀, 주문 라벨 우연 정답률은 최선 상수 집합(D2-0520 ④).
- **`cpt`**(회차 7 — 계약 판 2 §19) — 원천 하나의 정제 문서 + 같은 원천의 조각 산출(`chunks`)에서 CPT 규칙 문답 `cpt_qa_jsonl` 을 짓는다(법령·행정규칙 꼴: 조 제목·정의 정·역방향·수치 빈칸·수치 참거짓·「다만」 단서·각 호 목록·준용 조·준용 대상 제목(구조 2-hop) — 비판정, 조문 번호 4지 — 판정 과제 꼴 표지). 정답은 원천 칸·조 구조·원문 문자열, 거짓 진술은 코드가 한 곳만 바꿈, 모델 호출 없음. 레코드마다 붙일 조각(근거 끝자리를 담은 조각 id·sha)·꼴 표지·노출 열쇠·같은 사실 열쇠·근거 구간. 경계 B1~B7 은 build 와 같은 재료(준용 꼴은 대상 조까지). 판 1 명령 셋은 산출에 계약 판 1 을 계속 적음(`frozen.py`, tool.toml `[compat]`).
- **`exam`**(회차 EX1 — 계약 판 3 §22) — 법령·판례 원천 하나에서 기출꼴 4지 지시학습 `exam_sft_jsonl` 을 짓는다: 보기 = 판결요지·조 본문의 원문 한 문장(참) 또는 코드가 한 자리만 바꾼 문장(거짓 — 변형 꼴 여덟: 수치·재량↔기속·및↔또는·주체·반의어·부정 걷어내기·다른 조 벌칙·다른 판례 죄명), 발문 = 「…가장 적절하지 않은 것은?」(약 2/3)·「…가장 적절한 것은?」, 응답 = 보기별 옳음/틀림 + 원문 바로잡음 + 마지막 줄 `답: X`(결정적 — 응답 재작성을 거치지 않음). 겉 단서(정답 자리·길이·부정 표지·숫자·낱말·겉모양 기준선)는 문항·산출 단위로 막음(`cue_imbalance`). 변형 꼴은 두 에이전트 판정 파일(`sheet --frame exam_item` 시트 — 꼴마다 표본 80 · 결함률 Wilson 95% 상한 ≤ 0.05)로 채택된 꼴만 냄. cpt 는 판 2(`frozen.frozen_at`), 판 1 명령 셋은 판 1 을 계속 적음.
- **`exam_pool`·`exam_gen`**(회차 EG1 — 계약 판 4 §22.22, 기출꼴 「생성 몫」) — `exam_pool` 은 법령·판례·경찰대학 교재·경찰 업무 매뉴얼 원천 하나에서 참 후보 문장 풀 `exam_pool_jsonl`(원문 한 문장 · 주제 · 과목 · 앞뒤 문장 · 같은 범위 이웃 8)을 짓는다(법령·판례는 exam 의 참 문장 규칙 그대로, 교재·매뉴얼은 새 자르기 규칙 `ex-true-tb-1`). `exam_gen` 은 그 풀 + 생성 도구 examgen 이 채택한 거짓 문장 `exam_false_jsonl` 로 exam 과 같은 문항 짓기·지름길·어휘 관문·근접 대조·검수 관문(`sheet --frame exam_gen_item` — 갈래 = 원천)·결정적 응답(`ex-resp-2`)을 거쳐 `exam_gen_sft_jsonl` 을 낸다(거짓 문장은 정제 원문으로 다시 셈 — 한 자리 · 부정 · 다른 곳이 같은 말). 판례는 뒤 판결로 변경된 판례를 참 문장에서 뺌(`ex-true-4` — exam 도 같음, `logs/overruled.jsonl`).
- **`general`·`sheet --frame safety_label`**(회차 TS-general — 계약 판 6 §21, 문안의 「판 3」) — 일반 지시·대화 원천 다섯(oasst2·dolly·aya·Magpie·045)과 안전 원천 둘(SQuARe·Nemotron)의 반입 QA 기록을 **모델 호출 없이** 지시학습 `general_sft_jsonl` 로 옮긴다(원천마다 run 하나 — 원천 → 꼴 표 `GENERAL_SOURCES_V1`, 표 밖은 `source_not_allowed`). 판정자는 원천 칸뿐: oasst2 = 사람 순위 최선 응답 경로의 잎만 · dolly 지문은 정제 학습 뷰 글을 지시 뒤 빈 줄로 · 045 = 끝 사용자 발화 뗌 + 참조문은 system 하나(`REF_SYSTEM_V1`, 입력에만) · SQuARe = 수용 판정 「1」 + 질문 민감 라벨로 거절·수행 · Nemotron = 응답 safe + 요청 라벨로 거절·수행, 층(요청 칸 × 응답 라벨 출처)마다 두 에이전트 표본 검수 관문을 넘은 층만. 경계 B1~B6 은 build 와 같은 재료(차단 대조는 mix 규칙 bm-1 의 기계 사본 `_vendor/mixbm` — 사용자 발화마다, B4 근접도 사용자 발화마다), B7·외부 벤치 차단 목록은 받지 않음(혼합이 집행). 남은 기록이 0 이면 `general_empty`. 모듈 `general.py`(규칙·짓기·measures) · `generalcmd.py`(명령·시작 전·사후 검사·관문·시트).
- 모듈: `params.py`(네 명령 합집합 + 명령별 모델, 과제 → 원천 표) · `checks.py`(시작 전·사후 검사, 입력 읽기) · `build.py`(후보 → 경계·판정 → 채널별 레코드·장부·measures) · `doctasks.py`(문서 과제 후보 — T7·T9 판정은 derive 와 같은 규칙) · `qatasks.py`(QA 과제 후보 · 법령 색인) · `disposal.py`(019 주문 라벨 표 `disp-1`·주문 구간) · `interp.py`(해석례 극성 판정 `pol-1`) · `review.py`(검수 관문·시트 꼴 검사) · `sheetcmd.py`(sheet 명령) · `boundary.py`(보존 목록·차단목록·근접 판정 재료·근접 주인 되짚기) · `nearhash.py`(pbench 근접 규칙 사본 — 보기 포함 꼴) · `bundle.py`(묶음 짓기·사본 대조) · `trainchecks.py`(판 1.1 의 새 검사 이름) · `cptforms.py`(cpt 꼴 규칙 `cpt-rule-1`·꼴 표 `CPT_FORMS_V1`) · `cpt.py`(cpt 짓기·경계·조각·장부) · `cptcmd.py`(cpt 명령·검사) · `frozen.py`(판 1·판 2 명령 계약 판 고정) · `examrules.py`(exam 참 문장·변형·겉 단서 규칙 `ex-true-1`·`ex-edit-1`) · `exam.py`(문항 짓기·관문·균형·레코드·measures) · `examgate.py`(시트 틀 exam_item·판정 파일 관문) · `examcmd.py`(exam 명령·시트 틀·검사) · `exampool.py`·`exampoolcmd.py`(exam_pool — 교재 자르기·과목 표·이웃 8) · `examfalse.py`·`examgencmd.py`(exam_gen — 생성 거짓 재검사·문항·응답 ex-resp-2·시트 틀 exam_gen_item) · `cli.py` · `toolspec.py`·`errors.py`·`meaning.py`(생성물·사본) · `_frame.py`·`prepview.py`(derive·chunk·mix 와 바이트 같은 사본) · `typechecks.py`·`articles.py`(derive·pbench 와 바이트 같은 사본) · `_vendor/`(spine manifest·keyindex 사본, 검증기 사본 vf-3).

### 계약 초안과 다르게 둔 곳(설계 범위 안의 결정 — 계약 문안 갱신은 contract-designer 몫)

1. sheet 의 여럿 입력 역할 이름 `sheet_qa`·`sheet_clean`(초안 `qa`·`clean`) — spine 로더·계약 시험이 `[[consumes]]` 역할 중복을 거부하고(`spec.py` 「명령마다 다른 입력은 한 항목의 commands·action 표로」), build 의 `qa`·`clean` 은 하나짜리라 `many` 를 함께 둘 수 없다. build 쪽 이름은 계약 그대로.
2. measure `trainset.probes`·`trainset.sheet_rows`(초안 `verifier.probes`·`sheet.rows`) — 계약 시험이 measure 이름 앞머리 = 도구 이름을 요구.
3. sheet 입력(`statute`·`sheet_qa`·`sheet_clean`)의 권리 행위 = train(계약 「rephrase·qagen sheet 와 같은 값」의 선례가 아직 없어 보수 쪽).
4. (회차 4) sheet 도 경계 재료(`marks`·`registry`·`registry_final`·`blocklist`·`near_index`·`blocklist_gen`)를 받음 — 계약 §7 「시트의 표집 전에도 B1~B5 를 같은 규칙으로」를 지키려면 필요한데 §3.3 표에는 없음.

## v1 에서 가져온 것 / 버린 것(D2-0054 — 읽은 것: `dsm/pipeline/stages/s12_reinforce/run.py` 보상 함수, `dsm/tools/harness/caseqa_score.py` 채점)

| | 무엇 | 이유 |
|---|---|---|
| 가져옴 | 답 표지의 **마지막** 출현만 읽음(v1 `_extract` 의 `rsplit`) | 앞에 늘어놓은 후보·생각을 보상에서 뺌 — `answer-line-1` 이 같은 규칙에 생각 구간 버리기를 더함 |
| 가져옴 | 조문 인용 F1(정밀도·재현율) | 조를 늘어놓아 재현율을 올리는 꼼수를 정밀도가 막음 — `set-f1-1`·`issue-1` |
| 버림 | 「답 없음」을 글 어디든 낱말이 있으면 형식 통과(v1 `any(a in text …)`) | 기권 낱말만 섞으면 형식 보상을 받음 — `mrc-1` 은 답 줄 전체가 고정 문구 `abstain-1` 일 때만 |
| 버림 | 관대 채점(나열 응답을 정답으로 봄)을 보상에 씀(v1 D-0597) | 나열이 보상이 됨 — 모든 검증기가 정확 일치·F1 만 씀(사전 검증 셋의 적대 항목이 잡음) |
| 버림 | 예·아니오 둘 다 쓰면 「아니오」로 읽음(v1 `canon_verdict`) | 한쪽으로 기운 꼼수 — `issue-1` 은 긍정·부정 둘 다면 0 |
| 버림 | 조문 정규화에서 법령 이름을 버림(v1 `canon_articles` = 「제N조」) | 다른 법령의 같은 번호가 정답이 됨 — `article-1` 열쇠는 「법령 이름|제N조」 |
