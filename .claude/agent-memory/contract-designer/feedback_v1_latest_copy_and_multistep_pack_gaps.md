---
name: feedback-v1-latest-copy-and-multistep-pack-gaps
description: v1 최신 사본은 /DATA/police-model/dsm(2026-10-14)이지 /DATA/dsm/repo(09-08)가 아님 · 여러 단계 생성 묶음을 설계할 때 엔진 gc-7 의 공백 넷
metadata:
  type: feedback
---
**v1 위치**: 지시가 「/DATA/dsm/repo(마지막 2026-09-08)」라 해도 이 기계의 가장 최신 v1 은 저장소 안 `/DATA/police-model/dsm`(git 2026-10-14, s03 6,893줄)이다. `/DATA/dsm/repo` 의 s03 run.py 는 1,089줄 옛 판. 산출은 `/DATA/artifacts`(2026-10-12 까지), `/DATA/dsm/artifacts` 는 09-08 에서 멈춤. v1 은 다른 장비에서 계속 돌아 더 새 판이 있을 수 있음 — 보고에 밝힐 것. (2026-11-15 sftgen 계약 회차에서 확인)

**Why:** 옛 사본으로 분석하면 v1 최신 단위(sft_response·형식 쿼터 D-0608 등)를 통째로 놓친다.

**How to apply:** port-from-v1 전에 `git -C <사본> log -1` 과 산출 manifest 시각을 둘 다 대조. manifest `tool_versions.code_hash` 가 바뀐 시점 목록으로 마지막 코드 판을 찾는다.

**여러 단계(질문 → 응답) 묶음의 엔진 공백(gc-7, 2026-11-15 ㉠)**: ⓐ `forms` 스키마 바꿈이 단계를 안 가림(packflow `_step_schema`) → 두 단계 묶음은 `forms` 열쇠를 두지 말 것 ⓑ 판정 칸 자리는 source·candidate·c1_summary + context 플러그인뿐 — 앞 단계 글은 맥락 플러그인이 줘야 함 ⓒ 설계 §E3.1 의 `flow.rewrite.c2_step` 은 구현 없음, C2 고쳐 쓰기는 마지막 단계만 ⓓ run 끝 몫 잘라내기 훅 없음(GenTool 훅 목록). compose·prompts 열쇠는 호출 칸 이름 `gen.<단계>` 를 받음. 관련 [[feedback-new-tool-toml-before-impl]] [[feedback-engine-extraction-shared-copies]]
