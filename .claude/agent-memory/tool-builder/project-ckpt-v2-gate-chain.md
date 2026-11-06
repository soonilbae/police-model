---
name: project-ckpt-v2-gate-chain
description: ckpt 판 2·3(fetch→import→gate, 2026-11-06) — tool.toml 규칙 충돌(exit 1·2만·postcheck 이름 범위·입력/산출 역할 이름·optional 산출은 어댑터 조건뿐), fixture 는 외우게 학습, 샌드박스·공유 scratchpad 함정
metadata:
  type: project
---

- **계약 문안과 계약 시험 규칙이 부딪친 곳 4개** — ① `[errors].exit` 은 1·2 만(계약 §13.2 의 4 불가) ② 타입 사전에 없는 postcheck 이름은 `<도구>.*` 범위(`receipt.files_recount` → `ckpt.receipt_files_recount`) ③ 입력 역할 이름이 산출 역할 이름과 같으면 `parents.from` 이 산출 쪽을 먼저 가리켜 로드 문제(`approved_receipt`·`imported_checkpoint`; pdf2md `md_in` 과 같은 함정 — 처음부터 [project-pdf2md-v3-digits.md](project-pdf2md-v3-digits.md) 를 볼 것) ④ `[[produces]].optional` 의 조건은 `when.adapter_in` 뿐 → 등록부 선언으로 갈리는 `chat` 산출은 spine 문법 안건. `[commands.<명령>]` 표는 pmodel_testing `toolspec.EXTRA_TABLES` 에 없어서 계약 시험이 막았음(한 줄 추가).
- **params_from_config 는 점 경로 하나 = 파라미터 하나** — 계약의 `equipment{…}` 중첩 불가, 평평한 `gpus`·`gpu_memory_gb`·`headroom_share`.
- **fixture 가중치는 난수 금지** — 확인 문장을 외우게 학습(CPU, 300걸음, threads 8 — 112 스레드면 느림)한 qwen3·가짜 VL(`fx_vl.py`, 클래스를 `CLASS_REGISTRY`·`ADAPTERS` 에 꽂음). 하위 프로세스는 `python -c "import fx_vl; fx_vl.register(); …main()"`. 정상 ③-a 차이 = 0.0, 난수 가중치 손실 비율 1.000. 누수 대역은 크게(작으면 TOL 근처라 시험이 약함).
- transformers 5.19: `from_pretrained(..., output_loading_info=True)` → `missing_keys`·`unexpected_keys`·`mismatched_keys`·`error_msgs` 집합. `state_dict()` 에는 묶인 `lm_head.weight` 별칭이 있고 `named_parameters()` 에는 없음 → 필수 키 = 매개변수 ∪ 저장되는 버퍼, 허용 키 = state_dict 전부.
- 샌드박스: `cd … && python3 - <<EOF`·`sed '…r file'`·변수 든 for 루프 안 uv 는 거부될 때가 있음 → 스크립트를 Write 로 만들고 `python3 <파일>`. **scratchpad 는 같은 세션 에이전트와 공유** — `e2e/` 같은 이름을 다른 에이전트가 rmtree 해 내 파일이 사라짐, 접두(`ckpt_tb_`)를 붙일 것. `python -I` 는 PYTHONPATH 를 무시.
- worktree 에서 `tests/vslice`·`_te` 시험은 `envs/train-hf` 가 저장소 안에 있어야 돎 → `ln -s /DATA/police-model/envs envs`(gitignore 라 커밋 안 됨, 끝나면 지움). vslice 의 prep·flows 실패 6+8건은 ckpt 와 무관(기존).
- 모듈 수준 `pytest.MonkeyPatch()` 가 module fixture 동안 살아 있어, 그 안에서 `setattr(hubfetch, "free_bytes")` 같은 시험용 패치를 하면 뒤 시험으로 샌다 → 시험 하나만 건드릴 패치는 함수 범위 `monkeypatch` fixture 로.
