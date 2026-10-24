---
name: port-from-v1
description: 도구·spine 모듈을 만들기 전에 v1(dsm/)의 대응 모듈을 읽고 「가져올 것 / 버릴 것 / 이유」를 docs/tools/<모듈>.md 에 적는 체크리스트(D2-0054). tool-builder·spine-builder 가 구현 착수 전에 반드시 쓴다.
---

# /port-from-v1 — v1 대응 모듈 선독

v1 은 **읽기만** 한다. 수정·실행·산출물 재사용 금지(D2-0001·0007).

## 절차
1. 대응표에서 v1 모듈을 찾는다: `docs/plan/rebuild-plan.md` 해당 단계의 「v1 참고」 행, `docs/guides/repository-layout.md` §6 파일 매핑표. 없으면 `dsm/pipeline/stages/`·`dsm/pipeline/dsm_core/`·`dsm/tools/` 를 `grep -ril` 로 찾는다.
2. v1 모듈을 읽고 셋으로 가른다(`docs/tools/<모듈>.md` 「v1 에서 가져온 것 / 버린 것 / 이유」 절):
   - **동작** → golden fixture 로 고정(입력 5표본 + 기대 출력, 생성 스크립트). 특히 정규화 규칙·표 처리·절 분할·식별자 파생.
   - **사고** → `docs/plan/rebuild-plan.md` §2 의 자동 검사 표와 대조해 precheck/postcheck/measure 로 옮긴다.
   - **경계값·휴리스틱** → `recipes/police/config.yaml` 후보로 제안(값은 사람 변수). 단 제목·내용 휴리스틱은 원천 필드가 있으면 버린다.
   - **버리는 것**: 공용 계약, 상태 전이(SUCCESS→STALE), 이월(carry), 스테이지 간 상태 변경, `Path(__file__)` 기준 경로, `eval()`.
3. v1 의 `SP*/research/`·`notes/`·`.claude/agent-memory/*/feedback_*` 에서 그 모듈에 관한 교훈을 찾아 한 줄씩 인용한다(경로 포함).
4. 구현 설계 메모를 `docs/tools/<모듈>.md` 에 적고 나서 코드를 시작한다. 선독 없이 코드를 쓰기 시작하면 조율자가 되돌린다.

## 산출
`docs/tools/<모듈>.md` 의 해당 절 + fixture 목록. 보고에는 「가져온 것 n / 버린 것 m / v1 교훈 k」 한 줄과 경로만.
