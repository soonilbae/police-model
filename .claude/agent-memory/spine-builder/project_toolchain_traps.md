---
name: toolchain-traps
description: uv 0.13 은 없는 workspace member 를 조용히 건너뛴다, pytest-socket 은 자동 등록이라 `-p pytest_socket` 를 붙이면 죽는다 (2026-10-15 실측)
metadata:
  type: project
---

- `uv sync` 는 `[tool.uv.workspace] members` 에 적힌 디렉터리가 없거나 pyproject 가 없어도 **경고 없이** 건너뛴다(uv 0.13.1, 2026-10-15 실측: `tools/ingest` 없는 상태에서 성공). member 가 생기면 `uv lock` 을 다시 돌려야 lock 에 들어간다.
- pytest-socket 은 entry point 로 자동 등록된다. smoke-and-repro 스킬의 `-p pytest_socket --disable-socket` 은 `ValueError: Plugin already registered` 로 죽는다 → `--disable-socket` 만 쓴다.
- uv 는 `~/.local/bin/uv`(pip --user 설치), venv 는 저장소 루트 `.venv`(Python 3.14).

**Why:** 둘 다 「조용한」 또는 「엉뚱한 곳에서 죽는」 실패라 다음 작업자가 같은 데서 시간을 쓴다.
**How to apply:** 구조 테스트에 「members 각각에 pyproject.toml 이 있다」를 넣자고 제안하고, 소켓 차단 명령은 `--disable-socket` 단독으로 쓴다.
- 음성 대조 하네스(`work/spine/negative_controls.py`)가 `pytest -k <이름>` 의 끝 코드 ≠0 을 「잡힘」으로 세면, 시험 이름이 바뀌어 **0개가 골라질 때(끝 코드 5)도 잡힘**으로 나온다(2026-10-16 실측: 낡은 이름 2건이 그렇게 숨어 있었음). 「끝 코드 1 + ` failed`」로만 센다. 같은 회차에 `seed 기본값` 돌연변이가 놓친 것도 발견 — 인자 하나가 추가되면(resolved_config_sha256) 「X 누락이면 TypeError」 시험이 다른 인자 누락으로 통과해 버린다. `match=` 로 무엇 때문에 실패했는지까지 고정할 것.
- pyyaml 은 2026-10-16 spine 런타임 의존으로 들어갔다(D2-0064 ⑦). 저장소 레시피를 읽는 시험(`tests/test_repo_recipe.py`)은 음성 대조 하네스가 spine tests 를 tmp 로 복사해 돌릴 때 저장소 루트를 못 찾아 수집 오류 → 하네스 `_COPY_IGNORE` 에서 뺐다. spine tests 에 저장소 파일을 읽는 시험을 더하면 같은 목록에 넣을 것(안 넣으면 음성 대조 32건이 한꺼번에 깨진다).
- vendored manifest.py 를 고치면 ingest 의 source_digest(tools/ingest/src 전체)가 바뀌어 derivation_key 가 달라진다 — content_id 는 그대로지만 다음 실행은 캐시 미스.
- 다른 에이전트가 같은 시각 types.toml·tool.toml 을 고치면 `uv run pytest packages`·`tools/ingest` 에 내 변경과 무관한 실패가 섞인다(2026-10-16: origin_model 필수화 47건, contract_version 6≠5). 가르는 법: 고치기 전 `pmodel_core` 를 scratchpad 에 복사(ingest `_vendor/manifest.py` 가 직전 판 사본)해 `PYTHONPATH=<그곳>` 으로 같은 시험을 돌리고 실패 집합을 `comm` 으로 비교 — 차집합만 내 몫. 판을 올리면 ingest 의 `test_manifest_lineage_and_rights` 3건(산출물을 spine manifest 로 검사)과 vendor 동일성 시험은 재복사 전까지 반드시 깨진다(정상).
- 음성 대조는 **두 곳**이다: `work/spine/negative_controls.py`(내 하네스, 저장소 tests 를 그대로 돌림 → `test_repo_recipe` 가 sources.toml 을 읽어 「rights 옛 4개」 돌연변이가 수집 오류로 놓침으로 나옴 — 원래 그럼)와 `packages/pmodel-core/tests/test_negative_controls.py`(test-engineer 몫, `uv run pytest packages` 에 포함). 시험 이름을 바꾸면 **둘 다** 고쳐야 한다(안 고치면 in-package 쪽이 「끝 코드 5」 실패로 잡아 준다). 2026-10-16 밤 work 하네스를 돌연변이 자리가 사라지면 crash 대신 「[낡음]」으로 따로 세게 고쳤다.
- `uv run pytest tools` 의 ingest 실패는 spine 변경 전 사본(`PYTHONPATH=<scratchpad>/before`)으로도 같은지 먼저 본다(2026-10-16 밤: regen6 3건은 spine 무관).
- `python3 -I` 는 스크립트 디렉터리를 sys.path 에 넣지 않는다(-P 포함) — `scripts/ci/*.py` 가 `_cilib` 을 쓰려면 `sys.path.insert(0, Path(__file__).parent)` 를 직접 한다(2026-10-22 S3). 시험에서 `spec_from_file_location` 으로 부를 때는 `sys.modules[name] = mod` 를 먼저 넣어야 dataclass 가 안 죽는다.
- `.gitignore` 는 화이트리스트(`/*` 뒤 `!/…`)라 새 최상위 파일(`.github/`·`.pre-commit-config.yaml`)은 **조용히 git 밖**이 된다 — 최상위에 무엇을 만들면 화이트리스트와 layout §2 트리를 함께 고친다. `scripts/ci/check_structure.py` 가 둘의 어긋남을 잡는다.
- CI 검사기 음성 대조 하네스: `work/team/p0-spine/ci_negative_controls.py <작업 dir>`(돌연변이 24개 + 무변이 대조, `--runxfail` 로 돌림 — test-engineer 의 엄격 xfail 시험이 있으면 그것 없이는 돌연변이가 「xfailed」로 숨어 놓침으로 나온다. 방어가 두 겹인 자리(예: 표시 줄 없음·빈 제외 목록)는 한 겹만 끄면 놓침이 정상 — 쌍으로 끈다). 검사 코드 문구를 바꾸면 돌연변이 자리(`old` 문자열)도 고친다 — 안 고치면 「[낡음]」으로 나온다.
- uv 0.13.1 은 캐시 simple-v26/wheels-v7 만 본다 — typer·rich 등은 옛 형식(simple-v24/wheels-v6)에만 있어 `uv lock --offline` 이 「not found in the cache」로 실패(2026-10-22). 조율자 결정: CLI 는 argparse, 시험용 PYTHONPATH 우회 금지(깨끗한 clone 재현성). pyproject 를 고친 채 lock 이 실패하면 `uv run --offline` 전체가 죽으므로 즉시 되돌릴 것.
- YAML 1.1: 키 `on:`·`yes:` 가 True 로 읽혀 `cfg_get("x.on")` 이 조용히 「없음」 → enabled_by 꺼짐. spine 이 로드 때 비문자 키를 거부한다(recipe._nonstr_keys).
- spine 줄 상한 6,000 은 S2-A·S2-B 공동 예산이라 끝 무렵 수십 줄 단위로 모자란다 — 처음부터 긴 줄(ruff E501 꺼짐)로 짜고, ruff isort 가 긴 from-import 를 여러 줄로 펴므로 `from . import manifest as mf` 꼴을 쓴다.
- 분야 낱말 검사(pmodel_testing/static.py)는 영어 `verdict`·`precedent` 도 잡는다 — 계약 필드 이름·옛 설정 키도 걸린다(D2-0143 로 outcome·레시피 outdated.toml 로 옮김).
- 실제 output 에 읽기 전용 시운전: 루트 = pmodel.toml 위치이고 tree_digest 가 루트 밖 심볼릭 링크를 거부하므로, scratchpad 에 tools·recipes 를 **복사**한 루트 + output_dir 만 실제 경로로 둔 pmodel.toml 을 PMODEL_CONFIG 로. 전후 `find output -newer <marker>` 로 쓰기 0 확인.
