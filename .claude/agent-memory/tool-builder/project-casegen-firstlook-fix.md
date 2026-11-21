---
name: project-casegen-firstlook-fix
description: casegen 시범 실생성 0/20 고침(cg-check-3) — 모델이 도구 몫을 relation·time_of_day 로 되풀이·뼈대의 따로 「피해자」·원문 날짜 보임이 뿌리, 오프라인 재생 틀(assignment 해시 대조)·replay 가 cwd 에 파일 쓴 사고
metadata:
  type: project
---

casegen 시범 실생성(Qwen3.5-122B, 2026-11-21) 채택 0/20 진단 회차에서 알게 된 것.

- **가짜 끝점 19/20 채택 vs 실모델 0/20** — 가짜는 바꾼 사실 목록을 비워 내서 「도구 몫을 모델 kind 로 되풀이」 결함이 안 보임. 실모델은 날짜 이동을 `time_of_day`, 이름 대응을 `relation` 으로 적어 결론 민감 칸 탈락(33 지적 중 진짜 2). 재시도 안내 「다르게 쓴 사실은 모두 적으라」 가 같은 결함을 되풀이시킴. [[feedback-suspect-your-own-metric]]
- **뼈대가 「피해자 공소외 1」 판결에도 따로 「피해자」 인물을 지음**(20 중 14) — 모델이 없는 피해자 이름을 따로 사람으로 쓰거나 대응을 relation 으로 적음. 고치면 SKELETON_RULE 이 assignment 에 들어 unit 해시가 바뀜.
- **오프라인 재판정 틀**: `checks.Inputs(out, p)` 로 자리 계획을 다시 짓고 장부 calls 의 응답 content(구조 출력 칸 JSON 을 `nfc(json.dumps(obj[field], ensure_ascii=False))`)에 `CC.case_checks`·`question_checks` — 기준 소스(git archive HEAD 의 src+pack)로 장부와 44/44 같음을 먼저 보이고, `PL.sha(u.assignment)` 를 장부 `assignment_sha256` 와 대 20/20. 뼈대를 고쳤으면 그 함수를 재생 스크립트에서 옛 동작으로 패치하고 assignment 의 rule 글자만 바꿔 대조.
- **사고**: 재생 스크립트가 `os.chdir("/DATA/police-model")` 뒤 상대 경로로 결과를 써서 주 저장소 뿌리에 jsonl 이 생김 — 옮김. 출력은 늘 절대 경로로.
- 구조 출력 잘림 3/47 은 전부 JSON 뒤 공백·탭 되풀이(토큰 상한까지) — 도구 몫 아님(엔진·끝점).
- 사건 요약 글에 「<범죄사실>」 태그 글자를 넣으면 가짜 끝점 `_between(user, "<범죄사실>", …)` 이 첫 등장(요약 안)을 잡아 r:copy 시험이 깨짐 — 프롬프트 자리 글에 태그 글자 금지.
- **casegen src·pack 을 고치면 끝난 `casegen_offense_sheet` 이 낡음**(source_digest) — `[compat] commands = ["sheet"]` 로 막음(근거: HEAD·작업본 offense 시트 산출 id 같음). status 전후는 tmp/status_setup.sh 틀을 내 폴더로 복사(트리당 ~8분, 끝나면 worktree 의 pmodel.toml·config.local.yaml 지움).
