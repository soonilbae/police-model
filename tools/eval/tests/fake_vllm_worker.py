# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 가짜 작업 프로세스는 표준 출력으로 답함
"""가짜 vLLM 작업 프로세스(시험 전용 — 엔진 라이브러리 없음). 같은 주고받기(표준 입출력 JSON 줄)로 init 의 꼴만 흉내.

사용: python fake_vllm_worker.py <꼴> <기동 기록 파일>
  꼴 = gdn       — 배치 불변 켬(VLLM_BATCH_INVARIANT=1)으로 뜨면 엔진 자식이 표준 오류에 vLLM 0.28 의 「GDN_ATTN 미지원」 추적 글을 쓰고
                   init 은 「Engine core initialization failed」 로 실패(2026-11-24 a0m_gen_tune qwen3-5-9b 사고의 꼴), 끔이면 정상
  꼴 = oom       — 켬·끔 모두 다른 까닭(메모리 부족)으로 init 실패
  꼴 = unknown   — init 은 되지만 엔진이 배치 불변 모드를 모름(batch_invariant 거짓)
  꼴 = ok        — 정상
  꼴 = turnend   — 정상 + init 이 채팅 틀 턴 끝을 멈춤 토큰으로 더했다고 답함(Gemma-4 꼴 — eval.md §40)
  꼴 = turneos   — 정상 + 턴 끝이 eos 와 같아 더한 것 없음(Qwen 지시 모델 꼴)
기동마다 기록 파일에 VLLM_BATCH_INVARIANT 값을 한 줄 덧붙임(몇 번 띄웠나·무엇으로 띄웠나를 시험이 봄).
"""

from __future__ import annotations

import json
import os
import sys

GDN_TRACE = (
    "(EngineCore pid=1) ERROR 11-24 02:31:05 [core.py:1346] EngineCore failed to start.\n"
    '(EngineCore pid=1) ERROR 11-24 02:31:05 [core.py:1346]   File "vllm/v1/attention/selector.py", line 241\n'
    "(EngineCore pid=1) ERROR 11-24 02:31:05 [core.py:1346] RuntimeError: VLLM batch_invariant mode is not supported for GDN_ATTN.\n"
)


def main() -> int:
    kind, log = sys.argv[1], sys.argv[2]
    on = os.environ.get("VLLM_BATCH_INVARIANT", "")
    with open(log, "a", encoding="utf-8") as f:
        f.write(on + "\n")
    for line in sys.stdin:
        req = json.loads(line)
        op = req.get("op")
        if op == "init":
            fail = None
            if kind == "gdn" and on == "1":
                sys.stderr.write(GDN_TRACE)
                fail = "RuntimeError: Engine core initialization failed. See root cause above. Failed core proc(s): {}"
            elif kind == "oom":
                sys.stderr.write(
                    "(EngineCore pid=1) ERROR torch.OutOfMemoryError: CUDA out of memory.\n"
                )
                fail = "RuntimeError: Engine core initialization failed. See root cause above. Failed core proc(s): {}"
            sys.stderr.flush()
            if fail:
                print(json.dumps({"ok": False, "error": fail}), flush=True)
                return 1
            res = {
                "versions": {"vllm": "0.28.0", "torch": "2.13.0", "transformers": "5.19.0"},
                "batch_invariant": on == "1" and kind != "unknown",
            }
            if kind == "turnend":
                res["turn_end"] = {
                    "token": "<turn|>",
                    "id": 106,
                    "stop_ids": [106],
                    "reason": "added",
                }
            elif kind == "turneos":
                res["turn_end"] = {
                    "token": "<|im_end|>",
                    "id": 151645,
                    "stop_ids": [],
                    "reason": "same_as_eos",
                }
            print(json.dumps({"ok": True, "result": res}), flush=True)
        elif op == "close":
            print(json.dumps({"ok": True, "result": None}), flush=True)
            return 0
        else:
            print(json.dumps({"ok": False, "error": f"모르는 op {op}"}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
