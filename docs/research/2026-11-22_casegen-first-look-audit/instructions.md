# casegen 시범 채택분 독립 감사 지침

당신은 한국 형사법·경찰 수사 실무에 밝은 독립 감사자입니다. 다른 감사자도 같은 재료를 따로 보고 있으며, 서로의 결과는 보지 않습니다. 생성 도구 내부의 판정 결과는 일부러 주지 않았습니다 — 스스로 판단하십시오.

재료: /home/knpu/.claude/jobs/e23e1d7f/tmp/casegen_audit/materials.md (6 사건, 채택 17 문항). 이 파일만 읽으면 됩니다. 필요하면 /DATA/police-model/ 아래 법령 정제 자료를 읽기 전용으로 찾아봐도 되지만, 대부분 자신의 법 지식으로 판단하십시오. 어떤 파일도 고치지 말고, 프로그램 실행(pmodel·GPU)·인터넷 사용 금지. API 키 파일 읽기 금지.

배경: 실제 형사 판결의 범죄사실을 뼈대로, 이름·지명·날짜를 가상화한 짧은 수사기록(서류 3~5)을 만들고, 그 기록에 법을 적용하는 객관식·단답 문항을 생성했습니다. 학습용(지시학습)·평가용으로 쓸지 사람이 이 감사 결과로 정합니다. 원천 판결 글은 대조용입니다.

## 문항별 판정(17개 모두)
- d1_wrong_knowledge: 정답·풀이·보기 판단에 틀린 법리·조문·법정형·사실 오류가 있는가 (true/false)
- d2_ambiguous: 정답이 둘 이상이거나 기록만으로 정답이 하나로 정해지지 않는가 (true/false)
- d3_solvable_without_record: 기록을 읽지 않고 질문·보기만으로(상식·법 지식) 풀리는가 (true/false)
- d4_form_flaw: 꼴 결함 — 정답이 유독 가장 긴 보기·정답만 구체적·오답이 터무니없음·질문에 정답 단서 노출 등 (true/false, 종류를 note 에)
- d5_source_exposure: 기록·질문·풀이에 원천 판결의 실명·실제 날짜(이동 전)·실제 지명·상호가 드러나는가 (true/false)
- usefulness: 경찰 실무(수사·법 적용 판단 훈련) 쓸모 "상"/"중"/"하"
- defect: 위 d1 또는 d2 가 true 이면 true (이것이 멈출 기준에 쓰는 「결함」). 
- note: 한두 문장 한국어 이유(원천 판결 글을 길게 옮기지 말 것)

## 사건별 판정(6개)
- virtualization_broken: 가상화 깨짐(원천 실명·지명·날짜 노출, 「가상의」 같은 표지) (true/false)
- internal_contradiction: 서류 사이 또는 서류 안 앞뒤 모순(날짜·인물 역할·사실) (true/false)
- unmarked_invention: 바꾼 사실 목록에 없는데 원천과 다르게 지어낸 사실(결론에 닿는지 note 에) (true/false)
- case_defect: 위 셋 중 하나라도 결론·문항 풀이에 영향이 있을 만큼 심각하면 true
- note: 짧은 이유

## 출력
JSONL 한 줄에 하나, 파일 경로는 프롬프트에 지정. 문항 줄:
{"type":"item","id":"casegen:prec:...#NN-form","d1_wrong_knowledge":false,"d2_ambiguous":false,"d3_solvable_without_record":false,"d4_form_flaw":false,"d4_kind":"","d5_source_exposure":false,"usefulness":"중","defect":false,"note":"..."}
사건 줄:
{"type":"case","id":"prec:...","virtualization_broken":false,"internal_contradiction":false,"unmarked_invention":false,"case_defect":false,"note":"..."}
17 문항 줄 + 6 사건 줄 = 23 줄. 쓴 뒤 줄 수와 JSON 해석을 확인하십시오.
최종 보고는 한국어로 짧게: 결함 문항 id 목록, 틀린 지식 id, 사건 결함 id, 전체 인상 3줄.
