---
name: feedback-server-migration-path-audit
description: 서버 이전·경로 감사 때 — 열쇠에 경로 없음(run_key 성분 목록), 진짜 위험은 소스 바이트·배치·장비 값; 그림자 시험은 하드 링크(심볼릭 금지), 숨은 함정 넷
metadata:
  type: feedback
---
2026-11-24 서버 이전 감사(docs/design/server-migration.md)에서 확인한 것.

- 낡음 판정 = run_key 만(runner 상태 판정). 성분 = 규칙판·단계·run·도구판·계약판·명령·source_digest(루트 기준 상대 + sha)·params(cache_ignore 뺌)·입력 content_id. art 참조는 `<output>/…` 자리표시, pmodel.toml 은 상대 경로, 절대 경로는 logs/run_context.json 과 _runs/*/params.json 에만(둘 다 열쇠 밖). → 경로 이전에 spine 코드 회차 불필요.
- 진짜 위험: ① 도구 src 바이트(git clone 말고 디렉터리째 — 원격 저장소 없음) ② config 잎 `corpus/…`·`work/…` 가 루트 기준 → 배치 유지 ③ 장비 값(compute.gpus·gpu_memory_gb 가 cpt·sft·model_gate 열쇠 안 — QW3).
- 그림자 시험: 같은 fs 에서 `cp -al`(하드 링크). 심볼릭은 keyindex resolve 로 원래 자리로 샘. 그림자에서 run/decide/index·chmod 금지(inode 공유), `find -newer MARK` 로 새어 듦 확인.
- 함정: corpus 279 파일 109GB 가 /DATA/raw-data-agent 와 하드 링크 공유(따로 복사하면 두 배) · venv 는 절대 경로 박힘(재구축) · git worktree 절대 gitdir · Claude 기억 디렉터리 이름이 경로(-DATA-police-model).

**How to apply:** 이전·경로 질문이 오면 이 성분 목록으로 먼저 판정하고, 숫자는 다시 잰다(output 은 계속 큼). 관련 [[feedback-key-impact-analysis]] [[feedback-worktree-status-diff-and-venv]]
