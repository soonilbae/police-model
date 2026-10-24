---
name: project-train-hf-zstd-missing
description: train-hf(파이썬 3.12) 오프라인에서 zstandard 를 깔 수 없음 — uv 캐시의 0.25.0 은 cp314 휠뿐(2026-10-23), 사람 승인 대기
metadata:
  type: project
---
2026-10-23 게시판 27번: containers/train-hf lock 에는 zstandard==0.25.0 을 넣었지만 envs/train-hf 동기화는 실패 — 디스크 전체에 cp312 용 zstandard 휠·sdist 가 없음(uv 캐시·anaconda 모두 3.14 용). 조율자가 「남이 확인한 수치」로 캐시에 있다고 했지만 판(파이썬 태그)까지는 확인하지 않은 것이었다.
**Why:** cpt·eval 은 binidx docs.jsonl.zst·eval_suite items 샤드를 읽어야 해서 train-hf 에서 전 경로가 막힘(engine_missing).
**How to apply:** 캐시에 「있다」는 말은 파이썬 태그(cp312/cp314)까지 `ls ~/.cache/uv/wheels-v7/pypi/<pkg>` 로 직접 확인. 조율자 방침: 제품에 우회 코드 금지, 시험은 scratch 대역(미리 푼 사본)으로만, 막힌 확인 목록을 보고. 휠이 들어오면 `UV_PROJECT_ENVIRONMENT=envs/train-hf uv sync --project containers/train-hf --frozen --offline --inexact`(UV_PYTHON=envs/_python/cpython-3.12.14…/bin/python3.12).
