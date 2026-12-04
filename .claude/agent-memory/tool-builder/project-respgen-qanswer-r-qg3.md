---
name: project-respgen-qanswer-r-qg3
description: respgen R-qg3(2026-12-04) qanswer 구현 — srt-1 미구현이라 qathink 로 먼저 · selfrun 덩이 길 덕타이핑 재사용 · 계약 빈칸(registry·files·meta.gen·model 검사) · 가짜 판정자 손잡이는 근거 원문 표지로
metadata:
  type: project
---
R-qg3(respgen 판 5 qanswer, 계약 14판 D2-1045 · 회차 중 17판 D2-1052 커밋 — qverify 만 바뀜) 구현 회차에서 알게 된 것.

- **srt-1(§34 교사 생각 켬)은 코드에 없었다**(R-srt 대기). 브리프의 「srt-1 재사용」은 문안 재사용 — `qathink.py` 에 §34.3 ③~⑤ 를 답 줄 갈래로 구현, selfrules.accept_rejection·accept 는 그대로 부름. R-srt 가 이 모듈을 불러 쓰면 됨.
- **selfrun 덩이 길 재사용 = 덕타이핑**: QaLoaded 가 p·model·ckpt·student·student_ckpt·command 칸을 갖추고, selfrun 에는 `getattr(L,"think_on")`(VllmEngine think_on)·`getattr(L,"engine_max_new")`(max_new_of) 두 갈래만 더함. QanswerParams 에 property teacher=True·served=False. run_chunks 는 partial 디렉터리를 만들지 않음 — 부르는 쪽이 mkdir(첫 실행 FileNotFoundError engine.json.tmp).
- 끝점 요청 묶음 분리: qvcalls.request_core·parse_payload·Sender 에 `pack`(SCHEMA_NAME·SCHEMAS 모듈) 인자 — qvprompt 에 스키마를 더하면 qverify prompt_pack_sha256 이 바뀜.
- 계약 빈칸(보고함): §35.5 qanswer 입력에 registry 없음 ↔ 상속 요구 split.no_registered_units 가 부모 id_registry 요구 → 역할 넓힘 · qgen_sft_jsonl files 없음 → qanswer.json·calls 더함 · record 문자열에 meta.gen 없음 ↔ qv-xmode-1 사실 열쇠가 meta.gen.answer.sentence 를 읽음 → 옮김 · 시작 전 검사 목록에 model.output_use_allowed 없음 → qgen 과 같게 둠 · 레시피 초안에 generator_entry·prohibited_models·registry 없음.
- 시험: 가짜 31B 손잡이는 기록 id(`first:answer=<답>|think` 등 — 생각 칸 꼴 think2·think_special·think_given·think_en·think_long 를 fake.py 에 더함), 가짜 주장 대조는 요청에 id 가 없어 **근거 원문의 청크 표지 글**로 가름(제7조 청크엔 근거 닫기로 제2조 글이 붙으니 표지 겹침 주의). 같은 파라미터 재실행은 캐시가 맞으니 출력 루트를 복사해 씀. qverify SFT 는 4지를 빼야 작은 표본에서 qv.balance 를 지남.
- 재개 시험: 주장 대조 중 끝점 400 + abort_after_consecutive_failures 1 → endpoint_unavailable → 31B 생성 덩이가 _partial 에 남고 재실행이 resumed_from 을 적음.
관련: [[project-respgen-qverify-r-qg2]] [[project-respgen-qgen-r-qg1]] [[project-respgen-srjr]] [[feedback-report-dont-fix-contracts]]
