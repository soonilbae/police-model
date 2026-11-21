---
name: project-train-tr6
description: 공용 엔진 tr-6(D2-0621): DCP storage_meta 는 쓰개 하위 클래스로 None·pickle 경로는 조각별이라 str 검사 무음·병합 검사 전 층 비용 8B r256 1~3분·vendored 사본은 머리 두 줄
metadata:
  type: project
---

공용 엔진 tr-6 회차(2026-11-22, cpt.md §15.29 · sft.md §33).

**알아낸 것:**
- torch 2.13 DCP `FileSystemWriter.finish` 가 `.metadata` 에 `storage_meta()`(checkpoint_id 절대 경로 + save_id UUID)를 pickle 로 넣음 → `FileSystemWriter` 하위 클래스에서 `storage_meta()` 만 None 을 돌려 `dcp.save(storage_writer=…, checkpoint_id=…)`. 다른 칸(state_dict_metadata·storage_data·planner_data)은 원래 결정적. 불러오기는 None 을 빈 StorageMeta 로 채워 옛 상태도 읽힘.
- pickle 은 PosixPath 를 **조각별 글**로 담아 `str(path).encode() in bytes` 검사가 늘 거짓(무음 통과) → 고유한 디렉터리 이름 조각(`tr6-root-alpha`)으로 검사하고 기본 쓰개 음성 대조로 검사가 실제로 잡는지 보임.
- 병합 가중치 다시 셈 전 층 비용(㉠ CPU 페이지 캐시): 8B 한 디코더 층(대상 7, r256) 1.4초(56 스레드)/4.7초(2 스레드) → 36 층 약 1~3분 + 차가운 읽기 26GB.
- vendored 사본은 머리 두 줄(`# vendored from:`·`# sha256:`) + 정본 — 바이트 비교 시험은 머리를 빼고.
- 판 고정 시험 두 곳(cpt test_cpt_c6 `tr-5` · sft test_sft_s3 `tr-5`)이 판 올림마다 깨짐 — grep '"tr-' 먼저.
- 반복 결정성 확인은 manifest 바이트가 아니라 content_id(manifest 의 created 시각이 다름).
- 계약 문안(types.toml 주석·cpt §15.24 ⑨·§15.27 ①·sft §10 6·§11 ⑧)이 「표본 층 셋」이라 검사가 넓어지면 contract-designer 에 문안 갱신 요청.

**How to apply:** 공용 엔진 판 올림 = 정본 고침 → ruff(파일 지정) → `vendor release --package train` → `vendor sync --tool cpt|sft` → `vendor check`. 골든은 tmp/tr6 의 golden_cpt.py·golden_sft.py·det_*.py·cmp_golden.py 꼴. [[project-cpt-c6-ln]] [[project-sft-s4-segments]] [[project-cpt-clora]]
