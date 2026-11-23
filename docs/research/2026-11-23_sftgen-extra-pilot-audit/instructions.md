# 지시학습 문답 감사 지시 (audit31 — 추가 생성 시범 새 자리)

시트: /home/knpu/.claude/jobs/e23e1d7f/tmp/sgx_audit/sheet_part00.jsonl ~ sheet_part03.jsonl (네 파일 × 20 = 80 문항, 한 줄 = 한 문항).
칸: id, source(law=경찰청 소관 법령, admrul=경찰청 행정규칙, manual=경찰 매뉴얼, textbook=경찰 교재, law-ext=경찰 시험 출제 법령 중 다른 부처 소관), form(질문 꼴), asker(질문자: officer 경찰관·citizen 시민·learner 수험생), chunk_text(근거 원문), question, answer.
꼴: situation_to_rule = 사례 적용(구체 인물·상황을 주고 규정을 적용해 답해야 함), explanatory = 설명, definition = 정의, requirement_list = 요건·항목 나열, procedure_order = 절차 순서.

각 문항을 근거 원문(chunk_text)에 비추어 판정한다. 원문 밖 일반 지식으로 답을 보충하지 말고, 「원문만으로 이 답이 맞고 근거가 있는가」를 본다. 파일은 한 번에 하나씩, 필요하면 부분으로 읽는다. 다른 감사자의 결과 파일이나 이전 감사 판정(work/p3-baseline/audit*)은 보지 않는다. 원격 호출·웹 검색·pmodel 실행은 하지 않는다.

## 엄격 판정(strict) — 하나라도 해당하면 fail
- wrong_answer: 답의 사실이 원문과 다름(수치·기한·주체·결론이 틀림)
- distortion: 원문 뜻을 비틂(주체/대상 뒤바뀜, 예외를 원칙처럼, 재량을 의무처럼 등)
- unsupported: 원문에 없는 내용을 사실처럼 단정(근거 불일치)
- misquote: 인용한 조문 번호·법령 이름·인용문이 원문과 다름
- condition_dropped: 요건·예외·단서를 빠뜨려 잘못 이해하게 만듦
- wrong_form: 꼴 결함 — 특히 사례 적용 꼴인데 구체 상황(인물·행위)이 없이 원칙만 묻고 답함, 나열 꼴인데 나열이 아님 등
- bad_question: 질문 결함 — 원문을 봐야만 알 수 있는 지시어(「위 규정」·「이 조문」), 모호함, 질문 안에 답이 들어 있음, 답할 수 없는 질문
- broken_text: 깨진 글자·변환 잔재·심한 비문
- not_answered: 질문에 실제로 답하지 않음

## 약한 지적(soft) — fail 아님, 기록만
- style: 문체 어색·군더더기
- low_value: 경찰 실무·수험에 쓸모가 낮음(지엽적 행정 사항 등)
- too_long: 불필요하게 김

## 산출
한 줄에 한 문항, 80 줄 JSONL 을 지정된 경로에 쓴다(Write 도구 사용, 다른 파일은 만들지 않음):
{"sheet": "audit31", "id": "X001", "strict": "ok"|"fail", "strict_reasons": [...], "soft": [...], "note": "한국어 한 문장 — 짧은 이유만, 원문을 길게 옮기지 말 것"}
마지막에 80 줄이 모두 있는지(id X001~X080) 확인한다. 보고는 한국어로 fail 수와 이유 집계만 짧게.
