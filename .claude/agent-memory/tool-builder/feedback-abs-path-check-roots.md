---
name: feedback-abs-path-check-roots
description: no_absolute_paths 검사는 한 조각 경로(/tmp 등)를 빼라 — 토크나이저 어휘 파일에 "/tmp" 같은 정상 토큰이 있어 오탐
metadata:
  type: feedback
---
ckpt 첫 실행에서 cwd=/tmp 를 「이 기계 경로」로 넣었더니 tokenizer.json·vocab.json 의 정상 토큰 "/tmp" 로 postcheck 가 실패했다(2026-10-23). 두 조각 이상(/home/<사용자>, 저장소 루트, PMODEL_* 루트)만 보도록 고침.
**Why:** 자가 만든 자가 0%/100% 에 붙는 것처럼, 짧은 문자열 대조는 데이터 쪽 우연 일치를 잰다([[feedback-suspect-your-own-metric]]).
**How to apply:** 바이트 대조 검사의 탐침 문자열은 데이터에 우연히 나올 수 없을 만큼 길게. 또 scratchpad 에 profile.py 같은 표준 모듈 이름 파일이 있어 스크립트를 그 디렉터리에서 돌리면 import 가 가로채짐 — 스크립트는 하위 디렉터리에.
