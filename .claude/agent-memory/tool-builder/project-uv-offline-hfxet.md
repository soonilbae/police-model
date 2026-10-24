---
name: project-uv-offline-hfxet
description: workspace(파이썬 3.14) 오프라인 uv lock 이 tokenizers→hf-xet 의 cp314t 휠 메타를 못 찾아 실패 — 루트 [tool.uv] constraint + dependency-metadata 로 우회(2026-10-23 조율자 승인)
metadata:
  type: project
---
루트 workspace 는 requires-python ≥3.12 로 3.14 를 포함하므로 uv 가 universal lock 때 hf-xet 1.7.0 의 cp314t 휠 메타데이터를 고른다. uv 캐시엔 cp38-abi3 메타만 있어 `uv lock --offline` 이 「needs to be downloaded」로 실패(train-hf 이미지 lock 은 requires-python==3.12.14 라 통과).
우회(적용됨): 루트 pyproject `[tool.uv] constraint-dependencies = ["hf-xet==1.7.0","huggingface-hub==1.33.0"]` + `[[tool.uv.dependency-metadata]] name="hf-xet" version="1.7.0" requires-dist=[]`.

**Why:** 네트워크 금지 환경에서 mix 의 tokenizers==0.23.2(A8) 를 workspace 에 넣어야 했음.
**How to apply:** 새 의존이 오프라인 lock 에서 「needs to be downloaded」로 막히면 `uv lock -v` 로 어느 휠 태그의 메타를 찾는지 먼저 보고, 캐시에 있는 판으로 constraint·dependency-metadata 를 건다. 루트 [tool.uv] 수정은 조율자 승인 사항.
