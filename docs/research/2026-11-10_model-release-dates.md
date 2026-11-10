# 기준점 모델 세 개의 공개일(released) 확인 (2026-11-10 조사)
> **박제 문서.** 이 날짜 기준 조사다. 값이 달라지면 새 문서로 정정한다.

규칙 = `recipes/police/config.yaml` base_model.models 머리 주석의 `released`: 모델 카드·공식 블로그·기술 보고서의 발표일과 HF 저장소에 가중치가 처음 올라온 날 중 **늦은 날**(달만 알면 말일). 모두 ㉠ 내가 조회한 값(조회일 2026-11-10; 시각은 UTC). 선행 연구 없음 — 이 규칙의 적용은 우리가 처음 정하는 값.
HF API 근거: `https://huggingface.co/api/models/<repo>`, `.../commits/main`, `.../discussions`. 저장소가 생성 때부터 공개였는지는 API 로 직접 알 수 없어, 외부 사용자의 첫 토론·PR 시각을 「그때는 이미 공개」의 상한 증거로 썼다.

## 1. Qwen/Qwen3.5-9B-Base → 권고 `released: "2026-03-02"` (잠정 02-26 에서 바꿈)
- 허브: createdAt 2026-02-26T16:20 (initial commit, 가중치 없음) → 가중치 폴더 업로드 02-27T13:34 → 고정 revision 68c46c4b 커밋 = 2026-04-23T12:04 (LICENSE 추가만, lastModified 와 같음).
- 공개 시점: 외부 사용자 PR #1(bzheng) 2026-02-27T15:46 → 그 시각엔 이미 공개. 가중치 첫 등장 = 2026-02-27.
- 공식 발표: Qwen3.5 GitHub 소식 "2026-03-02: Qwen3.5-9B/4B/2B/0.8B now available on Hugging Face Hub and ModelScope" (https://github.com/QwenLM/Qwen3.5). 같은 날 Qwen 계정 "Introducing the Qwen 3.5 Small Model Series"(2차 보도, 본문 직접 확인 못함). Base 가 같은 날 나왔다는 것은 2차 자료(36Kr·ProductHunt 등)뿐 — 1차 확인 불가. 모델 카드엔 날짜 없음(BibTeX month=February 만; 블로그 https://qwen.ai/blog?id=qwen3.5 는 본문을 못 읽음).
- 후보: 02-26(생성) / 02-27(가중치·공개 확인) / **03-02(소규모 모델 발표)** / 02-16·02-24(상위 모델 발표 — 다른 모델이라 제외).
- 확신: 높음(발표 03-02 가 가중치 첫 등장 02-27 보다 늦음 → 규칙상 03-02). 주의: 가중치가 발표 3일 전에 이미 공개돼 있었음 — 이 값은 「발표일」 기준이지 「가중치 공개 가능일」이 아니다.

## 2. google/gemma-4-12B → 권고 `released: "2026-06-03"` (잠정 05-23 에서 바꿈)
- 허브: createdAt 2026-05-23T02:43 (비공개 준비 중으로 추정). 첫 가시 커밋 be8e26a "Preparing for release!" 2026-06-03T13:04 (커밋 목록에는 이전 커밋이 보이지 않음 — 이력이 정리됐을 가능성). 외부 첫 토론 2026-06-03T20:55 → 6/3 에 공개. 고정 revision 1a2c7729 = 2026-10-30T15:47 (토크나이저 글리치 토큰 209개 수정 #13; lastModified 와 같음).
- 공식 발표: 구글 블로그 2026-06-03 (https://blog.google/innovation-and-ai/technology/developers-tools/introducing-gemma-4-12B/ ; 개발자 가이드 https://developers.googleblog.com/gemma-4-12b-the-developer-guide/ 날짜 "JUNE 3, 2026"; 「pre-trained and instruction-tuned checkpoints 를 HF·Kaggle 에서 받는다」).
- 기술 보고서: arXiv 2607.02770 최초 게시 2026-07-02 (모델 카드 링크; 허브 「Add Technical Report」 커밋 07-10).
- 후보: 05-23(생성) / **06-03(발표·공개)** / 07-02(기술 보고서).
- 확신: 높음(06-03). 주의 ① 기술 보고서(07-02)를 「발표일」로 읽으면 더 늦지만, 모델·가중치는 6/3 부터 쓸 수 있었고 보고서는 후속 문서라 채택하지 않음 — 가장 보수적으로 가려면 07-02 (사람이 보수 정도를 정할 일이면 알려 달라). ② 같은 이름에서 `-it` 없는 repo 가 사전학습 체크포인트인지는 카드가 명시하지 않음(카드: 「pre-trained and instruction-tuned variants」, 블로그: 둘 다 제공) — 기준점 모델 성격은 별도 확인 대상.

## 3. Qwen/Qwen3-8B-Base → 확인: `released: "2025-04-29"` 유지
- 허브: createdAt 2025-04-28T05:03, 가중치 업로드 04-28T06:11, README·토크나이저 갱신 04-28 저녁. 외부 첫 PR 2025-04-28T21:10 → 04-28 에 이미 공개(발표 전날). 최신 커밋 49e3418f = 2025-05-21.
- 공식 발표: Qwen3 블로그 2025-04-29 (https://qwenlm.github.io/blog/qwen3/ — 사전학습 짝 Base 모델 제공·8B-Base 성능 서술), GitHub QwenLM/Qwen3 소식 "2025.04.29: We released the Qwen3 series".
- 기술 보고서: arXiv 2505.09388 최초 게시 2025-05-14 (위 2번과 같은 이유로 채택 안 함).
- 확신: 높음. 주의: 블로그는 Qwen3-8B-Base 이름을 가용성 문장에 직접 적지 않고 「pre-trained counterparts」라고만 적음. 가중치가 발표보다 하루 먼저 공개였으므로 이 값도 「발표일」 기준.

## 요약
| 모델 | 지금 | 권고 | 근거 |
|---|---|---|---|
| Qwen3.5-9B-Base | 2026-02-26 잠정 | 2026-03-02 | 소규모 모델 발표 |
| gemma-4-12B | 2026-05-23 잠정 | 2026-06-03 | 구글 블로그·공개 |
| Qwen3-8B-Base | 2025-04-29 | 2025-04-29 | 확인 |
기술 보고서 날짜(2번 07-02, 3번 05-14)를 규칙의 「발표일」로 넣을지는 해석 문제 — 위 권고는 모델 발표 기준.
