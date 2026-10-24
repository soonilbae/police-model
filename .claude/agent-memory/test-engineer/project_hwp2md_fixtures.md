---
name: hwp2md-fixtures
description: hwp2md 합성 fixture 생성기·가짜 엔진 구조와 rhwp v0.8.7 에서 잰 함정(부분 XML rc 0·쪽별 파일·NFD 통과·절대 경로) — hwp2md 시험 지을 때
metadata:
  type: project
---
hwp2md 시험 준비(2026-10-23, 계약 전): 생성기 `tools/hwp2md/tests/fixtures/make_fixtures.py`(--out/--check/--rhwp), 가짜 엔진 원본 `fake_rhwp.py`(→ synth/engine/fake-rhwp, 모드 20 — env FAKE_RHWP_MODE 또는 옆 `.mode` 파일), 생성물은 커밋하지 않고 세션 tmp(ingest 관례 — synth/ 지움), 계획 `work/team/hwp2md/test-plan.md`, 탐침 `work/team/hwp2md/te_probe/probe.py`.

- 결정성: zip STORED(zlib 판본 차이 회피)·시각 1980 고정. HWP(OLE)는 손으로 안 짓고 `rhwp convert` HWPX→HWP5(결정적, 엔진이 쓴 HWP 라 한컴 HWP 증거 아님) — hwp/ 는 SHA256SUMS 밖, 엔진 없으면 SOURCE.json 해시만.
- rhwp 함정 ㉠: 잘린 section XML 에도 rc 0 부분 출력(마지막 문장 소실) · 여러 쪽이면 `<stem>_001.md…`, 한 쪽이면 `<stem>.md` · NFD·C1 제어문자 그대로 통과 · 머리말/꼬리말이 본문 줄로 섞임 · stdout·JSON `source` 에 절대 경로 · 내용으로 형식 판정(.hwp 이름의 HWPX 변환).
- 가짜 엔진은 `--version` 이 진짜와 같은 「v0.8.7」 을 말한다 — 판본 문자열이 아니라 해시로 고정하는지 보는 음성 대조.
- tools/hwp2md/tests 를 먼저 만들면 check_structure 가 tool-shape 4건으로 빨갛다(구현자가 pyproject·README·tool.toml·src 만들 때까지).
- venv(3.14)에 python-docx·openpyxl 없음, uv 캐시 lxml 은 cp312 만 → python-docx 오프라인 설치 불가. 시스템 python3 에 openpyxl 3.1.5 있음.

**Why:** 계약이 서면 이 fixture 로 바로 시험을 쓴다. **How to apply:** 계약 이름으로 test-plan 의 가칭을 바꾸고, 생성기 고치면 `--check synth` 로 사본 갱신 확인. [[ingest-test-harness]] [[test-speed-split]]

**계약 판 1 시험(2026-10-23)**: `test_hwp2md_te_{oracle,contract,precheck,convert,golden}.py` + `hwp2md_te_lib.py`(md_docs 독립 오라클 — pmodel_testing 에 md_docs 오라클 없음).
- 가짜 엔진은 행동 대조 탐침 때문에 **진짜 rhwp 대행(execv) + sha256 대상만 오작동**으로 다시 지음(설정 rhwp.fake.json). 그래서 가짜 엔진 시험도 rhwp 필요 → CI skip.
- 계약이 「판 1 불변」 통지 뒤 25분 만에 바뀜(D2-0181: full_run_approval·pilot_sample_mismatch, precheck 23·errors 22). 보고 직전에 tool.toml 목록을 다시 덤프할 것.
- 오라클 자체를 먼저 음성 대조(손 레코드 → 한 군데씩 깨뜨려 그 검사 이름). 손 기대값 실수(층 넘김 carry)를 거기서 잡음.

**구현 동결 r1 실행(2026-10-23)**: 빠른 154(1 실패) 54.6초 — smoke 60초 상한 바로 아래, slow 57(2 실패) 48초. 제품 사본 음성 대조 12건 모두 잡음.
- 같은 content_id 로 다시 만들면 ArtifactWriter 가 옛 manifest 를 둠 → 엔진이 바뀌어도 producer.engine_versions 가 옛 값(승인 대조 영구 실패) — 구현 결함으로 보고.
- 산출물 변조 음성 대조는 **길이 보존**(md 끝에 덧붙이면 쪽 범위·표식 검사가 먼저 걸려 엉뚱한 이유로 「잡음」). 표식 안 공백도 피할 것.
- 그룹 종료를 끈 사본은 손자 sleep 을 남겨 다음 시험을 오염 → sleep 수를 시험마다 다르게 + 하네스가 치움.
