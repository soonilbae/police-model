---
name: feedback-endpoint-auth-scope-traps
description: 끝점 인증·전송 꼴을 넓히는 계약에서 — respgen/eval 은 pmodel-gen 이 아니라 같은 바이트 served.py, 엔진 정본은 판 올림만(사본 미동기), pmodel.toml 새 키는 구현 뒤에만
metadata:
  type: feedback
---
2026-12-05 VX-auth(gpt-oss → Vertex, 서비스 계정 토큰) 계약에서 확인한 것.

- respgen·eval 의 끝점 호출은 pmodel-gen transport 가 아니라 **served.py(urllib, 두 도구 같은 바이트 사본 — 시험이 바이트 같음 확인)**. served.py 를 고치면 eval 소스 지문도 바뀜 → respgen 안 새 감싸개 모듈(SV.Client 하위 클래스·precheck 대체)로 넓히고 served.py 는 그대로.
- 생성 도구 다섯은 엔진 사본 판을 각자 고정(VENDORED.json gc-11~16). 정본 pmodel-gen 은 새 판(gc-N+1)만 올리고 사본은 동기하지 않아도 계약 시험 통과 — 고치면 [compat] 없는 qagen·sftgen·examgen·rephrase 산출 전부 「코드 판 변경」 낡음.
- 새 인증 꼴 표는 PMODEL_ENDPOINT JSON 에서 key_env 를 빼야 옛 사본이 endpoint_not_declared 로 안전하게 멈춤(경로를 Bearer 로 보내지 않게). 감싸개도 gcp 면 SV.Endpoint key_env="" 로.
- pmodel.toml 새 키는 지금 config 가 모르는 키로 거부 → **모든 pmodel 명령이 멈춤**. 값 변경안은 「구현 회차 뒤에만」으로 적는다.
- qverify 형식 점검 ① 은 끝점 model == 등록부 repo 를 요구 — 관리형 이름(-maas)은 별도 선언 키(serves_repo)가 필요.

**How to apply:** 끝점·전송 계약 전에 `grep -rn "Authorization"` 로 전송 사본을 전수하고, 각 사본의 소스 지문 영향(compat 유무)을 표로 만든 뒤 고칠 범위를 정한다. 관련 [[feedback-spine-contract-constraints]] [[feedback-engine-extraction-shared-copies]] [[feedback-remote-endpoint-gen-contract]]

2026-12-05 VX-auth-fix(감사 VA1~13·리뷰 081506Z 뒤 판 2)에서 더 배운 것:
- 판정자 이름 하나가 넷을 겸함: 등록부 이름 = each_model run id = 산출 이름 꼬리 = spine 끝점 표 이름(runner._endpoint_env 가 model.name 으로 찾음). 끝점만 바꾸려면 새 등록부 항목(이름 둘·목록 키 변경 → 끝난 단계 낡음)이 아니라 **pmodel.toml 기계 값 길 고르기**(새 표 + stands_for·tools)로 — 이름·run_key 불변.
- 엔진(pmodel-gen) 판 올림은 피할 수 있으면 피함: 정본 errors.ERRORS 사본 시험·call_key 의 서빙 이름·gen.no_secrets 셋이 걸림.
- 이미지 잠금에 꾸러미를 더해도 지문 영향 없음 ㉠: respgen·eval lock_versions 는 vllm·torch·transformers 만, manifest image_digest 는 null. 단 이미지(infer-vllm)는 eval 과 공유.
- urllib 기본 opener 는 재지정을 따르고 POST 301~303 을 GET 으로 바꾸며 Authorization 머리를 옮김 → 토큰 쥔 클라이언트는 재지정 끄기를 계약에 적는다. 오류 글 「가림」은 되비침을 못 막음 → 상태 코드 + 닫힌 사유만.
- 재개 섞임: 부분 산출 덩이는 id·요청 sha 만 대조 → 끝점 표지 파일을 부분 산출 폴더에(산출 바이트 불변).
