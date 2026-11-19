---
name: feedback-addon-key-and-shared-checker-fit
description: 여러 단계가 받는 설정 목록을 넓혀야 할 때 덧붙임 키로 피하는 법(mix 소유 접두·생산자 기록값 대조 함정), 그리고 공용 검사기에 새 생산자를 맞출 때 검사 대신 생산자 쪽 값을 맞추는 법
metadata:
  type: feedback
---
2026-11-20 생성 갈래 계약 판 3(재감사 GA35·GA37·GA38, 사람 결정 D2-0557 ②)에서 배운 것.

1. **목록에 이름 하나 더함 = 그 잎을 파라미터로 받는 모든 단계 낡음**(경찰 몫 목록은 sftgen 11·trainset 10 단계가 받음). 피하는 길 = 같은 덩이에 **형제 잎(덧붙임 키)** — params_from_config 는 잎 단위라 형제 잎 추가는 run_key 불변. 단 먼저 grep 으로 덩이 통째 받는 단계가 없는지 확인.
2. **mix 는 `sft.mix` 등을 소유 접두로 쥐고 실행 시 `config.owned_keys_read`** 로 처분 없는 잎을 `config_key_unread` 거부 → 그 덩이에 새 잎은 mix 잎 표 선언과 같은 커밋이나 뒤에만 실키.
3. mix `inputs.producer_config_same` 은 생산자 resolved_config 의 `share_tags_known` 을 기존 목록과 대조 → 새 생산자는 **다른 파라미터 이름**(`police_share_extra`)을 써야 기존 짝에 걸리지 않음.
4. 공용 소비자 검사(held.header 의 `selected ≤ size`, RULE_FILES 과제↔파일)에 새 생산자가 안 맞으면 검사를 고치지 말고(소비자·기존 생산자 판정과 소스 지문 낡음) **생산자가 머리 값을 맞추는 쪽**(size = 고른 수, 갈래별 규칙 파일)을 먼저 찾는다. 단위가 짝·사건이면 문항 id 수와 어긋남을 계산해 볼 것.

**How to apply:** 「설정 목록에 X 를 더함」이나 「공용 타입에 생산자 하나 더」 문안을 쓰기 전에 recipe grep(그 잎 받는 단계 수)·소유 접두 표·producer_config_same 짝·공용 검사 함수 본문을 먼저 읽는다. 관련 [[feedback-unread-config-guard-design]] [[feedback-check-stage-refs-and-shared-config-subtree]] [[feedback-shared-type-claims-vs-tool-validators]]
