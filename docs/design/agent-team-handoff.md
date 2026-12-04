# 에이전트 팀 이어받기 문서 (서버 이전용)

작성 2026-11-27 · 조율자(Claude Code 세션) · 장부 D2-0711
목적: 새 서버(A100 80GB ×8, `/home/<계정>/police-model`)에서 **같은 팀 구성·운영 규칙·진행 상태를 그대로 이어받아** 첫 세션이 바로 일하게 한다. 데이터 이전 절차는 `docs/design/server-migration.md`(판 2)가 정본이고, 이 문서는 **사람·조율자·에이전트 쪽**만 다룬다.

---

## 1. 팀을 이루는 파일 — 어디에 있고 어떻게 옮기나

| 무엇 | 자리 | 저장소 안? | 옮기는 법 |
|---|---|---|---|
| 에이전트 정의 9종 | `.claude/agents/*.md` | ✅ | 저장소째 복사(`rsync -a`) — 그대로 |
| 에이전트별 기억 | `.claude/agent-memory/<에이전트>/` (약 2.2MB) | ✅ | 그대로 |
| 기능(skill) 셋 | `.claude/skills/{audit-docs,port-from-v1,smoke-and-repro}` | ✅ | 그대로 |
| 프로젝트 지침 | `CLAUDE.md`(한국어 보고 규칙)·`AGENTS.md`(운영 규칙·실행·검증) | ✅ | 그대로 |
| **조율자 기억**(자동 기억 25개 + 색인 `MEMORY.md`) | `~/.claude/projects/-DATA-police-model/memory/` | ❌ (사용자 홈) | **경로 이름이 폴더 이름**이라 새 경로에 맞게 **이름을 바꿔 복사**: 새 저장소가 `/home/<계정>/police-model` 이면 `~/.claude/projects/-home-<계정>-police-model/memory/` |
| 사용자 설정 | `~/.claude/settings.json` (model·theme·알림·autoMode 만 — 비밀 없음) | ❌ | 새 서버에서 다시 설정(복사해도 됨) |
| 대화 기록(transcript) | `~/.claude/projects/-DATA-police-model/*.jsonl` | ❌ | **옮기지 않음** — 이어받기는 이 문서·장부·기억으로 |
| 작업 임시 폴더 | `/home/knpu/.claude/jobs/<작업>/tmp/` | ❌ | 옮기지 않음(건조 실행 산출·스크립트 — 필요한 결과는 장부·문서에 이미 옮겨 둠) |
| 남은 worktree 144개 | `.claude/worktrees/` | git 밖 | **옮기지 않음** — 새 서버에서 `git worktree prune` (점검표 §8 ⑧) |
| 비밀 | `.env`(`PMODEL_KEY_SOLAR`·`PMODEL_KEY_QWEN`) | ❌(git 무시) | **사람이 직접** 옮김 — 에이전트·조율자는 값을 읽지 않음 |

**확인(새 서버 첫 세션)**: ① `/agents` 또는 Agent 도구 목록에 아래 9종이 보임 ② 시작 시 기억 색인(MEMORY.md)이 대화에 실림(안 실리면 폴더 이름이 틀린 것) ③ `CLAUDE.md` 의 한국어 규칙이 실림.

---

## 2. 역할 — 조율자와 에이전트 9종

### 2.1 조율자(주 세션)
- 사람과 대화하는 유일한 창구. **분석·설계·구현은 에이전트에게 맡기고**, 조율자는 지시서 쓰기·병합·장부 기록·`pmodel run/decide` 실행·보고를 한다.
- 실행은 **언제나 `pmodel` 명령**으로(우회 실행 스크립트 금지 — 기억 execution-via-cli-only). 긴 실행은 `setsid nohup bash <스크립트> > work/p3-baseline/<이름>.log` + Monitor 로 끝을 기다림.
- 승인: 사람이 정한 상시 승인 정책 **D2-0359** 로 `pmodel decide <번호> --by "조율자 (D2-0359 상시 승인 정책)" --choose approve --evidence "…"`. **사람 몫 승인**(필요 토큰·품질 기준·봉인 열기·방향 전환)은 반드시 물어서.

### 2.2 에이전트 9종 (정의 파일 = 정본, 아래는 요약)

| 에이전트 | 모델·노력 | 맡는 일 | 고치는 곳 | 쓰는 법 |
|---|---|---|---|---|
| **contract-designer** | opus·high | 계약·설계 문안, 레시피·config 배선, types.toml 주석, 레시피 시험 | `docs/`·`recipes/`·레시피 시험 (도구 코드 금지) | master 직접 커밋 |
| **tool-builder** | opus·high | 도구 하나 구현(파라미터·검사·엔진·시험·골든), 건조 실행 | `tools/<모듈>`·`packages/pmodel-gen`(엔진 사본) | **`isolation: worktree`** + 병합 |
| **spine-builder** | sonnet·high | spine(`packages/pmodel-core`)·`pmodel` CLI | spine 만 | worktree |
| **test-engineer** | **Codex `gpt-6.2-astra`**(D2-0719·0720 — `scripts/agents/codex_role.sh`; Claude sonnet 정의는 대체 수단) | 계약·수용 시험, 골든, 음성 대조 | 시험만 | worktree(조율자가 만들어 경로를 넘김) |
| **data-engineer** | **Codex `gpt-6.2-sol`**(D2-0719·0720 — `scripts/agents/codex_role.sh`; 검수 판정자 둘은 서로 다른 모델 — A = Codex gpt-6.2-sol, B = Claude data-engineer opus) | 산출 검증·표본 원문·분포·**검수 시트 판정자** | `work/…` 에만 씀 | master, 커밋 안 함 |
> **2026-11-29 사람 결정(D2-0804)**: 최종 평가 품질 확인(eval.md §24)의 확인자 둘 = **data-engineer(Codex gpt-6.2-sol) + Claude opus**(다른 계열). 과제가 만든 최종 평가 몫은 전수 확인·엇갈림 제외, test-engineer 는 쓰지 않음.
| **contract-auditor** | opus·high | 설계·선언·장부 어긋남 감사(읽기만) | — | 큰 단계 끝에만 |
| **researcher** | opus·high | 외부 조사 → `docs/research/YYYY-MM-DD_주제.md` | 문서 | master 커밋 |
| **ux-manager** | opus·high | 처음 보는 사람 관점·재현성 점검(읽기만) | — | 가끔 |
| **project-manager** | opus·medium | 진행 배분·추적 | — | **지금 운영에선 쓰지 않음**(위임 없음 D2-0347) |

### 2.3 Codex 로 돌리는 역할(사람 결정 D2-0719, 2026-11-28)
- test-engineer(모델 `gpt-6.2-astra`)·data-engineer(모델 `gpt-6.2-sol`)는 **Codex CLI**(`~/.local/bin/codex`, ChatGPT 계정 로그인)가 수행한다. 조율자가 지시서(§4 꼴)를 파일로 쓰고 `scripts/agents/codex_role.sh <role> <지시서.md> [작업 디렉터리]` 로 띄운다. 스크립트는 `.claude/agents/<role>.md` 본문(역할 지침) + 공통 금지(봉인 평가·기출 글·GPU·pmodel run/decide·API 키·봉인 도구) + 지시서를 이어 `codex exec`(샌드박스 기본 workspace-write, 네트워크 차단)에 넘기고, 기록을 `work/codex/<role>/<UTC>/`(prompt·events.jsonl·last-message·stderr)에 남긴다. Codex 는 작업 디렉터리의 AGENTS.md 도 스스로 읽는다.
- 구현↔시험 분리는 그대로: 시험자는 구현 코드를 보기 전에 계약(docs/tools)만 보고 시험을 쓴다 — 지시서에 「구현 worktree 경로를 주지 않음」으로 지킨다. 검수 판정자 둘은 서로 다른 모델이어야 하므로 A = Codex gpt-6.2-sol, B = Claude opus(data-engineer 정의를 `model: opus` 로 띄움).
- 모델 덮어쓰기 `CODEX_MODEL=…`, 읽기 전용은 `CODEX_SANDBOX=read-only`. 긴 회차는 `setsid nohup … > work/codex/<role>/<이름>.log` 로. 실패(끝 코드 ≠ 0)는 `stderr.log` 를 보고 — 모델 이름이 계정에서 지원되지 않으면 「not supported when using Codex with a ChatGPT account」가 남는다. 쓸 수 있는 이름은 `codex debug models`(2026-11-28: gpt-6.2-astra·gpt-6-astra·gpt-6.2-sol·gpt-6.1-sol·gpt-6-sol·gpt-5.6-sol — 짧은 이름 `astra` 는 안 됨).
- **구현 뒤 자동 점검(사람 지시 2026-11-28, D2-0721)**: `.claude/settings.json` 의 SubagentStop 훅(matcher `tool-builder|spine-builder`)이 `scripts/agents/post_impl_check.sh` 를 비동기로 돌린다 — A 구현 worktree 가지의 바뀐 도구·뼈대 기존 시험 묶음 실행 → B master 에서 딴 시험자 worktree 에서 Codex test-engineer 가 **계약만 보고** 독립 시험 작성·커밋(가지 `tester-<UTC>`) → C 구현 가지 + 시험자 가지 임시 병합에서 새 시험 실행 → 보고서 `work/codex/hooks/<UTC>/REPORT.md`, 끝 코드 2 로 조율자를 깨움. 조율자는 보고서를 보고 구현 가지와 시험자 가지를 병합하거나 구현자에게 되돌린다. 훅이 안 보이면 `/hooks` 로 설정을 다시 읽는다. `POST_IMPL_SKIP_CODEX=1` 이면 A 만.
- **Codex 샌드박스 전제(2026-11-28 발견)**: Codex 의 bubblewrap 샌드박스는 작업 디렉터리 뿌리에 `.agents/`·`.codex/` 를 만들고 그 아래에 쓴다 → **저장소 트리의 소유자가 세션 계정(이 서버는 root)이어야** 한다. 이전 직후 소유자가 옛 서버 uid 1000 으로 남아 workspace-write 가 「bwrap: Can't mkdir …/.agents: Permission denied」로 실패했고, `find … -exec chown root:root`(corpus/·output/·envs/hf-home 제외, 10초)로 고쳤다. `.agents/` 는 .gitignore. 읽기 전용(`CODEX_SANDBOX=read-only`)은 소유자와 무관하게 동작.
- **새 서버에서 꼭 확인할 시스템 패키지(2026-11-28 교훈)**: `ip`(iproute2 — eval·respgen 의 vLLM 엔진이 루프백만 있는 이름공간 탐침에 씀, 없으면 `engine_network_open`), `ninja`(vLLM 커널 빌드 — `envs/infer-vllm` 에 설치), Codex 샌드박스 네트워크(`~/.codex/config.toml [sandbox_workspace_write] network_access = true` — 이 서버 서빙 호출용, D2-0744). 그리고 **승인 영수증 ↔ HF 캐시 전수 대조**(D2-0738).

---

## 3. 운영 규칙 (사람이 정한 것 — 어기면 안 됨)

| 규칙 | 근거 |
|---|---|
| **사람에게 보이는 모든 글은 한국어**(고유 이름·식별자만 영어). 보내기 전 첫 문장 확인 — 병합·장부 직후가 가장 자주 어긴 지점(13회 기록) | CLAUDE.md, 기억 language-korean |
| 보고는 **방향·기준 수준의 쉬운 말**, 식별자·결정 번호·내부 용어를 사용자 글에 넣지 않음, 항상 추천 포함 | 기억 communication-rules |
| **동시 자식 에이전트 ≤ 2**, 회차마다 보고, 자동 되돌림 회차 없음, 구현↔점검 루프 최대 2회 | 기억 agent-team-operation·token-budget |
| **위임 없음**: 에이전트는 다른 에이전트를 부르지 않음(감사·ux 는 조율자가 판단해 따로) | AGENTS.md D2-0347 |
| **표본 먼저**(`--limit`) 실행 → 확인 → 전체 | 기억 pilot-first |
| 단계 끝 판정 = `pmodel decide` 대기 0 **그리고** `pmodel status` 낡음 0 | 기억 stage-completion-approvals |
| 봉인 도구(pbench·derive·ckpt) 코드는 고치지 않음(예외는 사람 승인 1회 — D2-0675) | 장부 |
| 원천 보관소·corpus·v1 은 **읽기 전용** | 기억 raw-data-readonly |
| **2026 기출 글을 보고·로그·시험·고정값에 넣지 않음**(수만) | AGENTS.md |
| **봉인 평가 몫(2026 최종 418·2022~25 최종 996·봉인 보조 1,000)과 개발 기출 299·505 문항 글을 에이전트가 읽지 않음** — 2026-11-25 두 번 사건(D2-0691·0692) 뒤 **모든 지시서에 명시** | 장부 |
| API 키·`.env` 값 읽기·출력·커밋 금지, HF 토큰 붙여넣기 금지 | — |
| `pmodel.toml` 지우거나 옮기지 않음(고칠 땐 백업 먼저 — `work/bl-config/`) | AGENTS.md |
| 프로세스 끝낼 때 `pkill`·`pgrep -f` 금지(PID 확인 후 `kill`, 실행은 `pmodel run <단계> --cancel`) | — |
| 신뢰 못 하는 데이터를 읽는 Python 은 `python -I` | AGENTS.md |
| 커밋: `git -c user.name=soonil -c user.email=<사람 메일> commit`, 메시지 끝 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, 남의 미커밋 변경은 넣지 않음 | — |
| 서버 시계는 UTC — 사람에게는 한국 시간(+9) | 기억 server-clock-utc |
| 생성·판정 단계(우리 끝점만)의 network_stages 추가는 확인 없이 진행·장부 기록 | 기억 network-stages-standing-approval |

**과제 원칙(사람 결정 — 추천할 때 지킬 것)**: 도메인 이득 우선(사람 사전 실험 +15% 는 참고 값, 관문 아님 — 기억 domain-gain-priority), 도메인 최대 비율(사전학습 되새김 0, SFT 경찰 ≥60%, C 갈래 ≥80% — domain-max-ratio), 벤치 원칙(학습 데이터 확보 가능한 벤치만 — benchmark-trainable-principle), Gemma 는 단계식(gemma-staged-retry).

---

## 4. 지시서 꼴 (에이전트를 부를 때 — 그대로 복사해 씀)

```
모든 문서·보고는 한국어로 씁니다(고유 이름·식별자만 영어).

## 할 일: <회차 이름> — <한 줄 목표> (장부 D2-xxxx)
<먼저 읽을 것: 장부 행·계약 절·근거 파일 경로>
<할 일 번호 목록 — 처분이 정해진 것은 「조율자 처분」으로 못박음>
<시험(음성 대조)·계약 문안·낡음 0 확인(`pmodel status --stage <바뀐 단계와 하류>` 전후 — 전체 status 는 1시간 넘음)>

규칙: **봉인 평가 몫(2026 최종 418·2022~25 최종 996·봉인 보조 1,000)과 개발 기출 299·505 문항 글 읽기 금지**, 2026 기출 내용 금지, GPU·원격 호출·pmodel run 금지(조율자 몫), pytest `CUDA_VISIBLE_DEVICES= ... -m 'not gpu and not network'`, API 키 읽기 금지, 봉인 도구·recipes 수정 금지(구현자) / 도구 코드 수정 금지(설계자), 임시 파일은 <작업 폴더>/tmp/<회차>/, `python -I` 쓰면 worktree 경로 확인. worktree 브랜치(또는 master) 커밋: <커밋 줄>.
보고(짧게): <받을 항목>, 커밋 해시.
```

**검수 판정자 지시 요령**(2026-11-26 교훈): 판정자 둘은 **서로 다른 모델**(A = data-engineer + `model: opus`, B = data-engineer + `model: sonnet`), **전수 판독**을 위해 20~40행씩 나눠 묶음마다 판정 줄을 파일에 덧붙이게 함(맥락이 모자라 「원문 일치」 기계 풀이로 대신한 판정자는 탐지력이 낮았음), 정답을 보기 전에 먼저 풀게 함, 결함 정의는 D2-0707(판정자 지식 부족은 결함 아님), **정답 결함과 쉬움 결함을 따로 셈**.

---

## 5. 조율자 일상 절차

**worktree 회차 병합**(병합이 에이전트 기억 파일 충돌로 멈추는 일이 잦음):
```bash
git add .claude/agent-memory recipes/police/ledger/decisions.jsonl 2>/dev/null
git diff --cached --quiet || git -c user.name=soonil -c user.email=<메일> commit -q -m "기억·승인 기록 정리 …"
git -c user.name=soonil -c user.email=<메일> merge --no-edit worktree-agent-<id>
# 충돌이 .claude/agent-memory/* 뿐이면 표지 줄을 지우고 add, 그 밖이면 직접 풀기(예: 같은 절 번호 — 번호를 옮김)
git grep -l "^<<<<<<< " -- tools docs packages types.toml   # 남은 표지 0 확인
```
병합 뒤: 바뀐 도구 시험 한 번 → **장부 행**(`docs/plan/rebuild-plan.md` 마지막 D2 행 뒤에 한 줄, 조율자 기록/사람 결정 구분) → 커밋 → 사람에게 한국어 보고. 끝난 에이전트가 「제 백그라운드 일 대기」로 남으면 `TaskStop`.

**장부 행 넣기**: 파이썬으로 `| **D2-NNNN** |` 줄을 찾아 그 뒤에 삽입(지금까지의 꼴 그대로). 마지막 번호: **D2-0713**.

**상태 보기**: 전체 `pmodel status --json` 은 50~70분 — 평소엔 `pmodel status --stage <단계>`(--json). 승인은 건당 10분 남짓(상태 재계산) — 여러 건은 스크립트로 차례로.

---

## 6. 지금 상태 스냅숏 (2026-11-27 오전, 이전 직전)

**끝남**
- 사전학습 자료: Qwen 본 섞기 30.1억·시범 7.5억 승인(D2-0687·0688), **Gemma 본 27.1억·시범 6.8억** 생성(D2-0710 — 승인 진행).
- 지시 학습 원재료 28건 승인(재작성 9·추가 생성 5 — D2-0692·0698), 섞기 거름 sq-1(D2-0696).
- 기준점 측정: Qwen3-4B·8B·14B·Qwen3.5-9B·**Gemma-4-12B-it(505 에서 61.6% — 최고)**(D2-0687).
- 이전 준비: 경로 감사(열쇠에 절대 경로 0)·장비 값 정리 R-M1·그림자 이전 시험 통과(D2-0685·0686·0688).

**진행 중·막힌 것**
- **기출꼴 문항**(지시 학습의 중심 빈칸 — D2-0689): 규칙판 법령은 정답 결함 2~3%·쉬움 결함 약 30%, 생성판 넷은 결함 50~70%로 탈락(D2-0707·0710). **사람 답 대기**: ① 결함 기준 나누기(정답 5%·쉬움 20%) ② 2일 제한 보정(규칙판 거짓 보기 규칙 다섯·생성판 생성·판정 강화 — 검수 판정 722행을 정답지로).
- 지시 학습 섞기(S·S_C)는 기출꼴 입력 승인 대기로 막힘.
- Gemma LoRA 탐색 배선 끝(D2-0712): **Gemma 지시 판은 BOS 를 붙이지 않아 지시 판 섞기를 지시 출발 CPT 에 쓰기 전 고쳐야 함**(봉인 ckpt 예외 — 사람 결정 Q2-241 대기), sft 채팅 틀 표·기반/지시 병합 규칙 한 줄·eval 지점 묶음 — 코드 회차 셋 대기. 이 서버 LoRA 사전학습은 한 벌 약 4~6일이라 비현실적.

**사람 답 대기(이 밖)**: 1차 코드와 v2 섞어 쓰기(1차=Gemma 학습, v2=기출꼴·판정), 임대 기간(시작·끝), H200×2 사용 시점, (복사 대역폭은 이전 당일 실측 — D2-0685).

**다음 순서(이전 뒤)**: ① 기출꼴 방향 결정·보정·재검수 → 지시 학습 섞기 고정 ② Gemma: G1(it + 기출꼴 SFT, full, A100×8 몇 시간) · LoRA 탐색(이 서버·H200) → G3 시범 → G4 본 ③ Qwen 첫 회차(칸 7 — D2-0689 ②).

---

## 7. 새 서버 첫 세션에서 할 일 (순서)

1. 데이터 이전: `scripts/migrate/migrate.sh`(speed → precopy → freeze-check → delta → 새 서버 verify-remote) — status 대조 S0 = S1.
2. 조율자 기억 폴더를 새 경로 이름으로 복사(§1 표).
3. 새 세션을 저장소 뿌리에서 열고 첫 말로: **「docs/design/agent-team-handoff.md 와 장부 마지막 D2 행들을 읽고 이어서 진행해」**.
4. 조율자는 §1 확인 셋 → `pmodel status --stage` 로 진행 중이던 단계 확인 → §6 의 사람 답 대기 항목을 다시 물음(이미 답을 받았으면 장부에서 확인).
5. 첫 GPU 실행 전 출발 전 점검(`*_preflight`) — 장비 값(8장)은 따로 한 커밋(D2-0685).

## plan-reviewer — 설계 방향 자동 리뷰(사람 결정 2026-12-04, D2-0993)
- 역할: `.claude/agents/plan-reviewer.md`. **실행 주체 = Codex `gpt-6.2-astra`**(read-only 샌드박스). 구현 검증(test-engineer)·데이터 검증(data-engineer)과 별개로 **설계 방향**을 본다 — 목표 정합·근거(선행 연구·실측)·실험 공정성·빠진 것·위험·대안. 읽기만.
- 하네스: `scripts/agents/plan_review.sh`. ① SubagentStop 훅(`.claude/settings.json`, matcher `contract-designer|researcher`)이 설계자·조사자 회차가 끝날 때 부른다 ② 조율자가 `scripts/agents/plan_review.sh --manual "<대상>" [파일…]` 로 직접 부른다. 바뀐 설계 문서(docs/design·plan·research·tools·decisions, 레시피·설정, types.toml — 미커밋 + 최근 커밋)를 모아 지시서를 만들고 `codex_role.sh plan-reviewer` 를 돌린 뒤 `work/codex/plan-review/<UTC>/REPORT.md` 에 남기고 끝 코드 2 로 조율자를 깨운다. 같은 변경 묶음은 한 번만(`.done-<지문>`).
- 조율자 의무: 보고의 판정(승인·조건부·재검토)과 지적을 사람에게 한국어로 전하고, 「재검토 요청」이면 그 설계로 구현·실행을 시작하지 않는다(사람 또는 설계자 회차로 되돌림). 장부에 리뷰 결과 한 줄.
