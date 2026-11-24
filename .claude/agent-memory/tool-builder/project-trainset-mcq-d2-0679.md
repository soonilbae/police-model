---
name: project-trainset-mcq-d2-0679
description: trainset cpt 4지 새 꼴(D2-0679): 「조 제목→조 번호」는 기존 article_number·가까운 조 창은 정답 가운데 번호 지름길 80.7%·함께 기소 우선은 최빈 지름길·공유 values_in 은 못 고침·상한 올려도 공급에 묶임
metadata:
  type: project
---
2026-11-24 trainset cpt 에 value_choice·cited_article_choice·charge_choice(판정 과제 꼴 (가)) — 계약 판 2 안, `forms` 값으로만 켜짐, 새 꼴 레코드만 rule_version cpt-rule-2, 장부 사유·measure 칸은 새 꼴 낼 때만(옛 run 바이트 같음 — 법령 재실행 content_id 같음 확인).

**Why / 알아낸 것:**
- 4지 오답 고르기의 지름길은 data-engineer 독립 검증이 잡음(내 눈 표본 20 은 못 봄): 정답 둘레 대칭 창(가까운 조 8)에서 해시로 고르면 정답이 보기 번호 가운데 둘 80.7% → 정답 순위를 해시로 먼저 정하고 작은 쪽 r·큰 쪽 3−r 로 48.7%. 「함께 기소된 죄명 먼저」는 흔한 죄명만 오답 → 정답=최빈 53% → 빈도(로그) 창으로 41%.
- 판례 사건명 칸으로 「판시사항→죄명」 4지는 판시사항 다수가 절차 쟁점이라 답이 안 정해짐 → 판결요지 문장의 「<죄명>죄」 빈칸으로 바꿈. 죄명 풀은 사건명 가름 조각(「도검」「사기등」「배상명령」)을 「문서 글에 <죄명>죄 꼴로 나옴」으로 거름.
- 공유 값 추출 `values_in`(value_cloze·truefalse 와 같이 씀)의 결함(복합 숫자 「1천( )」)은 고치면 끝난 산출이 바뀜 → 4지 꼴에서만 split_number 로 버림. 옛 꼴 결함은 보고만.
- 상한 어림(share_est.py): judged 상한을 0.30 위로 올려도 4지 몫 약 22% 에서 멈춤 — 법령·행정규칙 갈래 4지 꼴이 둘뿐(조문 번호가 한 꼴 0.25 에 묶임). 25% 는 셋째 꼴(조 번호→조 제목 4지) 가정 때.
- mix blendmix.CPT_FORMS_V1 사본 표 + test_mix_m5 의 판정 꼴 집합 단정을 같은 커밋에. status 기준 run 이 61 분 걸림.

**How to apply:** 규칙 4지를 새로 지을 때 (1) 정답 순위·빈도 지름길을 전수로 재는 자(shortcut.py 꼴)를 먼저 만들고 (2) 공유 추출 함수 결함은 새 꼴 층에서만 거르고 (3) 상한 어림은 공급 묶임부터 본다. [[feedback-negative-control]] [[project-trainset-r7-cpt]]
