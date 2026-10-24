# ★ 원격 Claude 인계 (2026-10-24, 조율자 — 토큰 부족으로 세션 정리)

> 이 파일은 `work/team/HANDOFF.md`(git 에 싣지 않는 작업 게시판)의 인계 절 사본입니다 — 저장소만 받은 세션도 읽을 수 있게 둡니다. 정본 진행 기록은 그 게시판입니다.
> **주의**: `corpus/`·`output/`·`work/`·`envs/`·`models/` 는 저장소에 없습니다(용량·권리). H1~H3·H6 은 원본 데이터와 GPU 가 있는 이 기계(/DATA/police-model)에서만 할 수 있습니다. 저장소만 있는 원격 세션은 H4·H5·H7 의 설계·계약·문서 작업만 할 수 있습니다.


> **먼저 읽기**: 이 절 → `docs/overview/status.md` → 장부 `docs/plan/rebuild-plan.md` 의 D2-0198~D2-0225(최근 사람 결정) → `docs/decisions/open.md`. 사람과는 **항상 쉬운 한국어**, 식별자·결정 번호 없이, 방향·기준만 묻고 늘 추천을 붙임(메모리 communication-rules). **토큰 절약 규칙**(D2-0209·메모리 token-budget): 구현 = sonnet, 탐색 = haiku, 되돌림 ≤2, 동시 자식 ≤2, 감사 1회, 시험 출력 tail 요약, 큰 문서는 grep 후 필요한 절만. **파일럿 먼저**(원칙 10). `pmodel.toml`(공유 기계 설정)은 지우거나 옮기지 말 것(백업 `work/team/pmodel.toml.backup`). 이 기계 승인값은 `recipes/police/config.local.yaml`(배포 config 는 null). 원본 보관소·v1·`/DATA/raw-data*` 는 읽기만. 커밋은 사람이 요청할 때만.

| # | 할 일 | 상태(2026-10-24 정리 시점) | 다음 명령·파일 |
|---|---|---|---|
| H1 | **한글 문서 전체 변환 마무리** | 실행 중(약 76%, 동시 2~3개라 느림). 조율자 셸이 끝나면 `pmodel run convert` 를 다시 내 결과를 이어받도록 걸어 둠 | 끝났는지: `tail -1 output/_runs/convert/admrul/attempt_003/stdout.log`, `ls output/hwp2md/admrul-hwp-md/`. 마무리가 안 됐으면 `uv run --offline --frozen pmodel run convert`(끝난 attempt 재사용). 그 뒤 data-engineer 로 수지·표본 점검(`work/research/2026-10-23_hwp2md/check_*` 선례) → 사람 보고(성공·실패·거의 빈·잠김 수). 다음 실행 전 동시 처리 수(워커) 설정을 늘릴 것 |
| H2 | **pdf2md 품질 4건 + MinerU 4.0.12 사전 파일럿**(D2-0216·D2-0223) | 4.0.12 고정 끝(envs/extract-gpu). 품질 4건 계약 판 2 → 구현·시험 중 → 마무리 지시함(이 게시판 24번 행에 진행 기록 남김) | 24번 행 확인 → 남은 구현·시험 → standard 등급 사전 파일럿(선정 목록 `recipes/police/pilots/pdf2md_pilot_2026-10.tsv`, 캐시 끄고, GPU 2장 처리량도) → `work/pdf2md-pilot/2026-10-24/REPORT.md` → 사람에게 전체 변환 승인 요청. 전체 변환 범위: 학술 A·B + C 중 사이버범죄 185 + core B·경계 일반 법학지·행정규칙 B 포함(D2-0216 ②·D2-0219) |
| H3 | **spine 정리 회차**(D2-0220 ③·D2-0224) | 계약 끝 → 구현·시험 중 → 마무리 지시함(25번 행에 기록) | 25번 행 확인 → 남은 것 마무리(runner._wait 회귀 시험, 화면 오류 문구·다음 명령 표본 수·외삽 표시·실행 전 승인·평행 법령 차단 열쇠·시험 손잡이 산출물 재사용 차단) → 전체 시험 1회 `uv run --offline --frozen pytest -q --disable-socket -m "not gpu and not network" 2>&1 \| tail -3` |
| H4 | **흐름 비강제·공통 입출력 꼴**(D2-0221·0222·0225) | 설계 문서 끝(architecture §5.0·§6.9). 코드 미반영 | 다음 spine·도구 회차: ckpt `import`(공개 기반·Instruct 모델 들여오기), checkpoint_native → checkpoint_hf(is_a 또는 convert), `recipes/police/flows/<흐름>.yaml` 로더 + config 키(흐름 7개), spine 입력 타입 대조. 변환 결과(md_docs)는 변환 도구 다음 판에서 공통 꼴로 |
| H5 | **CPT 레시피 반영 도구 작업**(D2-0210~0214) | 계획·config 반영 끝, 도구 미구현 | synth 계약 신설(생성 산출 ∩ 평가 보존 단위 = 0 게이트 필수, D2-0214 ①), derive 판 2(D2-0213 유형 세트 — 객관식은 정답 = 원문 구절·오답은 코드), mix 다음 판(원문·재서술 뒤에 QA 붙이기, 바퀴마다 재서술 무작위, 마지막 20% QA 400/1k, 붙이기 전 보존 단위 재검사), cpt 다음 판(구간 안에서만 섞기). 문답 공급량 실측(derive 파일럿) 뒤 1k 토큰당 값 확정 |
| H6 | **세로 한 줄 전체 규모**(D2-0209 ⑤ 뒤) | 표본(--limit 50) 정식 경로로 끝까지 통과 | H3 의 외삽 표시·평행 법령 차단 고친 뒤 전체 실행 → 사람 보고 |
| H7 | **재점검**(규칙) | 2차 정합 점검 뒤 문서 대량 수정(D2-0214~0225) — 재감사 안 함 | contract-auditor 1회(지적 번호 `.claude/agent-memory/contract-auditor/project_plan_audit_1024b.md` C·E 기준) + ux-manager 1회(status.md·사용자시나리오) |
| H8 | **사람 결정 대기(나중)** | — | 논문 목표 날짜(Q2-107), 본학습 장소(Q2-110), 매뉴얼·교재·백서 평가 문항 계획(Q2-120), CPT QA 남은 기준(Q2-122), CPT 예산·생성 일정(D2-0214 ③④). 프론티어 비교는 꺼져 있음(켤 때 권리 행에 국외 처리 허용 확인, D2-0218) |
| H9 | **오프라인 설치 꾸러미** | 배포 직전으로 미룸(D2-0220 ①) | — |
