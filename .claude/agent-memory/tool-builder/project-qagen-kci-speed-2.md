---
name: project-qagen-kci-speed-2
description: qagen 논문 전체 속도 점검 2(2026-11-19) — 실행 중 과정은 CPU 17%(판정 지연이 막음)·run 끝 dedup 제곱 폭탄·postcheck 입력 두 번·계획 후보 두 번 뽑기, 실 흐름 오프라인 재생 법
metadata:
  type: project
---

2026-11-19 「우리 CPU 가 막는다」는 전제로 받은 점검 회차.

- **먼저 실행 중 과정을 /proc 로 재라**: `/proc/<pid>/stat` 14+15 칸(CPU tick)을 2분 간격으로 + 이어 받기 `_partial/<열쇠>/calls` 파일 수 → CPU 17%·시간당 호출 5,000+. 조율자의 「70~100%」는 계획 단계(한 코어 100%, 약 1시간)였을 것. 호출 파일의 `http.latency_ms`·`usage.completion_tokens` 로 칸별 지연·토큰 속도를 보면 판정(gpt-oss) 칸이 동시 단위 32 중 ~28 을 붙잡음(판정 57초 = 1,359 토큰 ÷ 24 tok/s). **Why:** 전제를 확인 안 했으면 rank_of 미세 최적화에 시간을 다 썼다. **How to apply:** 속도 문제는 CPU 사용률·칸별 지연부터, 프로파일은 그다음.
- **실 흐름 오프라인 재생**: 시범 units 산출을 reuse 로, `engine=replay` + 시범과 같은 `part` + `limit` + `judge_probes 0` → 요청 바이트가 같아 replay_miss 없이 실 응답으로 C1·판정 흐름 프로파일(그림자 출력 루트에 진짜 산출 폴더를 id 폴더 단위 링크). 문서 풀은 요청에 안 들어 패치로 비워도 됨(논문은 kci 꼴에 보기 없음).
- **run 끝 폭탄**: `qgchk.dedup_pass` 가 남긴 것 전부와 짝(제곱) — 1.8만 건 930초, 9.3만이면 7~8시간. 역색인 + 접두 거름으로 같은 결과 3.8초. 이런 「run 끝 한 번」 일은 표본에서 안 보임 — 채택 수로 외삽해 볼 것. postcheck 두 산출물이 `Inputs` 를 각자 짓던 것도 같은 꼴.
- **rank_of 는 더 못 줄임**(순수 파이썬·순위 같게): 문장 길이별 위 한계 16%, 길이 칸 나눔 모의 7% — 비용은 필수 낱말 postings(질의당 ~29만) 더하기. 색인 pickle(2.7GB, 읽기 8.6초)로 실험하면 빠름.
- 시험은 `--basetemp`·`TMPDIR` 를 지정 임시 폴더로(기본 /tmp 금지 지시). `pkill -f` 는 자기 셸도 죽여 종료코드 144.
