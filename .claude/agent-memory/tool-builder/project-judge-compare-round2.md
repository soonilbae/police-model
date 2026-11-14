---
name: project-judge-compare-round2
description: 판정 방식 비교 회차 2(엔진 gc-7) — 호출 기록 cached 칸은 늘 거짓·F.commit 은 derived 고정·샌드박스 _index 링크 사고·워크트리 pmodel status 법·레시피 단계 복사 정규식 함정·포크 둘 병렬 분담
metadata:
  type: project
---

판정 방식 비교 회차 2(2026-11-15, 엔진 gc-7 — audit_import·rejudge·judge_compare) 에서 배운 것.

- **호출 기록 줄의 `cached` 칸은 캐시 재생이어도 언제나 False**(ledger `_finish` 가 원래 바이트를 남김). 「보낸 호출 0」은 줄 칸이 아니라 **열쇠가 기준 장부 호출 기록에 있나**로 본다(장부가 캐시를 먼저 찾음). 처음엔 cached 칸으로 셌다가 883건 「보냄」 오탐.
- **`_frame.commit` 은 manifest `provenance_class` 를 "derived" 로 고정**한다. synthetic 산출(gen_audit·judge_rerun)은 엔진 `output.commit_outcomes`(spec 의 `provenance`)로 확정해야 한다. 이 틀은 `_index/by-key` 에 기록하지 않는다.
- **샌드박스 사고**: `testing/replay_diff.sandbox` 가 `output/_index` 를 심볼릭 링크로 비춰, `F.commit`(K.record) 산출이 진짜 `output/_index/by-key` 에 색인 파일을 씀(포크가 5개 만들고 지움). 고침: `_index` 는 빈 실제 폴더. **How to apply:** 새 샌드박스를 짤 때 「새 산출이 써 넣는 폴더」(`_versions.jsonl`·`_index`)는 링크 금지, 실행 뒤 `find output -newer 표지` 0 확인.
- **워크트리에서 `pmodel status`**: 워크트리 위 `/DATA/police-model/pmodel.toml` 이 먼저 잡혀 메인 레시피를 읽는다. 워크트리 루트에 gitignore 된 `pmodel.toml`(output_dir·corpus_dir 절대 경로, recipe = police)을 두고 워크트리에서 돌리면 내 레시피 + 진짜 산출. 배선 전 상태는 설정 파일을 커밋 판으로 잠시 되돌려 뜸.
- **레시피 단계를 문자열로 복사할 때** `\n  [a-z_]+:` 로 다음 단계를 찾으면 사이의 **주석 블록이 통째로 딸려 온다**(옛 초안 82줄이 사본에 붙음). 복사 뒤 `grep -c` 로 표지 문장이 한 번인지 확인.
- 생성 단계(네트워크)를 미리 레시피에 두면 status 가 「실행 가능」으로 보인다 — 순서상 나중 단계면 `enabled_by` 스위치(배포 값 false)를 붙여 「꺼짐」으로.
- **포크 둘 병렬**: 토대(파라미터·GenTool 깃발·명령 배선·tool.toml·자리표 모듈의 공개 시그니처)를 먼저 커밋하고, 포크마다 손댈 파일을 못박고 「git 금지·부모가 커밋」으로 나누니 충돌 없이 합쳐짐. 포크는 SendMessage 로 못 고치니 브리프에 데이터 칸 규약(origin.unit_id = 흐름 단위 id 등)을 다 적어야 했다.
- 기준 재생 + 판정 탭 숫자 ㉠: 다르게쓰기 판정 항목 366·탭 열쇠 1,027(판정 883 + 단위 있는 망침 144), 문답 467·1,456(판정 825 + 왕복 525 + 망침 106), current 보낸 호출 0. 재생 한 번 다르게쓰기 ~115초·문답 ~33초.
