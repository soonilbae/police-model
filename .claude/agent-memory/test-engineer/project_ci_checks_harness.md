---
name: ci-checks-harness
description: scripts/ci 검사기 시험(S3, 2026-10-22) — 결함은 xfail(strict) 로 표시, 감사 훅으로 git 밖 열기 검사, 전체 실행 음성 대조 하네스
metadata:
  type: project
---
S3 저장소 골격 검사기(scripts/ci) 시험은 `tests/ci/test_ci_checks.py`(구현자) + `tests/ci/test_ci_checks_te.py`(내 것, 구현자 fixture 를 `from test_ci_checks import repo, …` 로 재사용).

- 제품 결함을 찾았는데 전체 pytest 가 초록이어야 하는 회차에서는 `xfail(strict=True, reason="결함 S3-TE-n: …")` 로 기대 동작을 그대로 적었다 — 고치면 XPASS 로 빨개져 표시를 지우게 된다. 반드시 `--runxfail` 로 각 xfail 이 **기대한 이유로** 실패하는지 확인하고 보고.
- 「git 밖(corpus·output·work·dsm)을 열지 않음」은 `sys.addaudithook` 으로 open·os.scandir·os.listdir 를 realpath 로 모아 잰다(전역 플래그로 켜고 끔). 훅 자체의 음성 대조 시험도 같이 둔다. symlink 는 audit 경로가 링크 경로라 realpath 필수.
- 음성 대조 하네스 `work/team/p0-spine/ci_negative_controls_te.py`: 사본 W 에 scripts/ci·tests/ci 복사 + packages·LICENSE·.github·.pre-commit 심링크, **무변이 대조 먼저**, 돌연변이마다 tests/ci 전체 + 구현자 파일 단독 두 번 → 「구현자 시험만으로는 놓침」을 보인다. 실제 저장소 대상 시험은 W 에 .git 이 없어 skip 되게 표시.
- **Why:** 구현자 하네스는 `-k` 로 시험 하나만 골라 돌리고 무변이 대조가 없었다; 구현자 시험은 출력 모양·끝 코드 2·대상 0개·추적 출력(Traceback=끝 코드 1)을 보지 않았다.
- **How to apply:** 다음 검사기 시험에서도 ③ 「파이썬 예외 = 끝 코드 1 = 위반과 구별 불가」를 subprocess 로 확인하고, 설정 표본(비밀 패턴 등)은 실제 ci.toml 목록과 집합 동일을 단언한다. [[negative-control-required]]
- 되돌림 확인 회차(같은 날): 결함 표시를 지울 때는 느슨했던 분기(`rc in (1,2)`)를 고친 동작에 맞춰 조이고, 고치기 전 사본 파일을 통째로 되돌려 보는 것과 고친 자리 하나씩 되돌리는 돌연변이를 둘 다 하네스에 넣는다. 제품이 바뀌면 돌연변이 자리 문자열이 「낡음」으로 빠지니 하네스 출력의 [낡음] 줄을 먼저 본다. 고침이 새 공백을 낳을 수 있다(링크를 따라가지 않게 하면서 링크 이름 검사까지 빠짐).

**P0 spine 2회차 3번(2026-10-23)**: `tests/ci/test_ci_portability_te.py`(이식성·ruff 공백) + 하네스 `work/team/p0-spine-2/ci_negative_controls_t3.py`.
- 공용 fixture 의 CI_TOML 에 실제 ci.toml 절을 `_real_section(name)` 으로 그대로 넣는다 — 기준값 사본을 시험에 두지 않음.
- 새 검사기를 SCRIPTS 에 넣으면 stdout 모양 시험이 바로 걸린다(안내 줄) — 결함은 xfail(strict), 고침 방향(stdout/stderr) 무관하게 안내 문구는 out+err 로 확인.
- 함정: PATH 의 ruff(anaconda 0.15.1)≠잠근 판(0.17.1). .venv/bin/python 으로 하네스를 돌리면 PATH ruff 가 집혀 format json 이 실패 → 하네스 env PATH 앞에 .venv/bin. 돌연변이가 한 자리만 바꾸면 「놓침」이 불완전 돌연변이일 수 있다 — 같은 출력이 여러 자리에서 나오는지 먼저 본다.
