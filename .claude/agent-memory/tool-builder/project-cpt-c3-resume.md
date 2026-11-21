---
name: project-cpt-c3-resume
description: cpt C3(stable·pretrain·재개·평가 지점·병합): 새 타입이 types.toml 에 없어 선언 주석·cache_ignore 는 최상위 이름만(resume_every_tokens 올림)·RSS 는 mmap 페이지 포함(RssAnon 으로)·CPU 2 순위 DCP 재개도 바이트 같음
metadata:
  type: project
---

cpt 구현 회차 C3(2026-11-21, docs/tools/cpt.md §15.21).

**알아낸 것:**
- 계약 §15.14 가 「구현 회차에 types.toml」이라 적어도 tool-builder 는 types.toml 을 못 고침 → 새 타입(checkpoint_series·cpt_train_state·cpt_preflight·forgetting_probe)을 쓰는 consumes·produces 는 tool.toml 주석 블록, cli 하위 명령·CPU 시험만. 타입 사전 밖 postcheck 이름(checkpoint.eos_preserved)은 `postcheck_coverage` 가 거부 → `cpt.` 범위 이름으로 쓰고 보고.
- spine `recipe.key_params` 는 cache_ignore 를 **최상위 이름**으로만 뺌 → 객체 안 칸(checkpoints.resume_every_tokens)은 cache_ignore 불가 → 최상위 파라미터로 올림(계약이 허용한 갈래). 대가: config 덩이(cpt.training.checkpoints)에 세 칸이 함께 있어 배선이 덩이째 못 실음 — 보고.
- cache_ignore 에 이름을 더하면 resolved_body 의 params_hash_excludes 가 바뀌어 train 산출 resolved_config 한 줄·content_id 가 바뀜(골든은 resolved_config 대조 밖). 시험 test_cpt.py:62·test_cpt_fsdp.py:75 의 하드코딩 목록을 같이 고침.
- ru_maxrss·VmHWM 은 mmap 으로 읽은 파일 페이지를 포함 → 스트리밍 효과를 재려면 `/proc/self/status` RssAnon 최대치를 샘플링. 남은 문서 수 비례 메모리는 docs 줄 dict·Index 의 int 목록 → 배열(read_idx_arrays)·흘려 읽기로 약 225 바이트/문서.
- `torch.from_file(shared=False)` 는 지연 매핑(익명 메모리 안 늘어남).
- FSDP2 + DCP(get_state_dict/set_state_dict) 재개가 CPU gloo 2 순위에서도 trace·가중치 바이트 같음. 음성 대조(옵티마이저 상태 안 불러옴)는 재개 걸음 + 2 부터 갈림.
- 시험 재료를 새 출력 루트로 복사할 때 binidx 의 parents(registry·blocklist 산출 — 다른 도구 폴더)까지 복사해야 boundary_recheck(exclusions_applied) 통과.
- workspace 인터프리터엔 torch 없음 → 가중치 대조 시험은 train-hf 하위 프로세스에 스크립트 파일로.
- ★ 전체 시험은 `-m 'not gpu and not network'`(pyproject 의 전체 명령). `-m "slow or not slow"` 는 addopts 를 덮어 **gpu 표지 시험까지 GPU 로 돌림** — GPU 금지 회차에 실제로 어김(2026-11-21, tiny 시험 몇 개). 
- 하네스: `cat >> f <<EOF` 거부, 스크립트 안 git 명령 거부(git archive 는 따로 한 줄), `cat >/dev/null` 를 heredoc 앞에 두면 stdin 대기로 멈춤.

**How to apply:** C4(preflight)·C5(경보)·C-mg 도 새 타입은 contract-designer 선행이 필요 — 시작 전에 types.toml 을 grep. 재개·지점 코드는 engines/state.Checkpointer 한 자리(경보의 「그 지점까지 상태 쓰고 멈춤」도 여기에). 끊고 재개 시험은 knob kill_after_state 로.
