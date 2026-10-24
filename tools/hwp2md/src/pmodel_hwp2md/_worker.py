# SPDX-License-Identifier: Apache-2.0
"""작업 프로세스 하나 = 파일 하나(docs/tools/hwp2md.md §5.1). `python -m pmodel_hwp2md._worker <job.json> <result.json>`.

부모(cli)가 죽으면 이 프로세스도 SIGKILL 로 끝난다(Linux PR_SET_PDEATHSIG — 부모가 띄울 때 걸어 둠). 결과는 파일로(파이프에 묶이지 않게).
도구 결함(예상 못 한 예외)·엔진 그룹이 끝나지 않음은 결과에 `tool_error` 로 실어 부모가 실행 전체를 internal_error 로 멈춤
(그 문서의 변환 실패로 숨기지 않음 — 감사 H39).
"""

from __future__ import annotations

import json
import os
import sys
import traceback

from . import convert


def main(argv: list[str]) -> int:
    job_path, out_path = argv
    with open(job_path, encoding="utf-8") as f:
        job = json.load(f)
    try:
        res = convert.convert_one(job)
    except BaseException as e:  # noqa: BLE001 — 도구 결함·엔진 그룹이 끝나지 않음(EngineStuck): 그 문서가 아니라 실행 전체를 멈춤(§5.1)
        res = {
            "tool_error": {
                "type": type(e).__name__,
                "message": str(e)[:500],
                "traceback": traceback.format_exc(),
            }
        }
    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, sort_keys=True)
    os.replace(tmp, out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
