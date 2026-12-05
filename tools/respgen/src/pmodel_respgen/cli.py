# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(F·C), 명령 줄 도구의 사람용 줄
"""respgen 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_respgen rewrite|selfrw|selfgen|qgen|qverify|qanswer|inspect-sheet|inspect-import|insp-tally|qg-tally --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_respgen postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_respgen toolspec [--check|--write|--sync-copies]
python -m pmodel_respgen qg-compare <qgen 산출 A> <qgen 산출 B> [--json] [--bytes] [--agg [--tol 0.15]]   (읽기 전용 — 실엔진 산출의 후보 id·처분·좌표 대조 §35.21 · 집계 모드 §35.37 ①)
python -m pmodel_respgen qv-compare <qverify 산출 A> <qverify 산출 B> [--json]   (읽기 전용 — 끝점만 다른 두 qverify 의 처분 뒤바뀜·결측 차이·호출 일치율·뒤바뀐 후보 id §35.34 ⑨ VX-0)

판 5 qgen·qverify·qanswer 는 끝날 때(실패 포함) 표준 출력 마지막 줄에 그 시도의 비용 줄 `{"respgen.attempt_cost": …}`(runcost.py — rg-runcost-1)을 냄.
"""

from __future__ import annotations

import errno
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import _frame as F
from . import checks as C
from . import insprun as INSP
from . import insptally as TALLY
from . import qarun as QAR
from . import qgcompare as QGC
from . import qgrun as QG
from . import qgtally as QGT
from . import qvcompare as QVC
from . import qvrun as QVR
from . import run as RUN
from . import runcost as RC
from . import selfrun as SRUN
from . import toolspec
from .errors import ERRORS


def _dev_postcheck(args: list[str]) -> int:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(prog="pmodel_respgen postcheck")
    ap.add_argument("artifact")
    ap.add_argument("--out")
    a = ap.parse_args(args)
    found = C.postcheck(Path(a.artifact), out=Path(a.out) if a.out else None)
    for x in found:
        print(f"FAIL {x.item}: {x.message}")
    print("postcheck 통과" if not found else f"postcheck 실패 {len(found)}건")
    return 0 if not found else 1


def _costed(command: str, fn: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
    """판 5 세 명령 — 실행 결과(성공·실패 이름)를 실행 기록 비용 줄(rg-runcost-1)에 적고 그대로 넘김(실행 틀 _frame 은 공용 사본이라 건드리지 않음)."""

    def run(**kw: Any) -> dict[str, Any]:
        RC.begin(command)
        try:
            res = fn(**kw)
        except F.Fail as e:
            RC.ATTEMPT.state, RC.ATTEMPT.error_type = "failed", e.findings[0].error
            raise
        except OSError as e:
            RC.ATTEMPT.state = "failed"
            RC.ATTEMPT.error_type = "disk_full" if e.errno == errno.ENOSPC else "internal_error"
            raise
        except Exception:
            RC.ATTEMPT.state, RC.ATTEMPT.error_type = "failed", "internal_error"
            raise
        RC.ATTEMPT.state = "completed"
        RC.ATTEMPT.outputs = {k: v for k, v in res.items() if k != "cached"}
        return res

    return run


def main(argv: list[str] | None = None) -> int:
    code = F.run_protocol(
        argv,
        commands={
            "rewrite": RUN.run_rewrite,
            "selfrw": SRUN.run_selfrw,
            "selfgen": SRUN.run_selfgen,
            "qgen": _costed("qgen", QG.run_qgen),
            "qverify": _costed("qverify", QVR.run_qverify),
            "qanswer": _costed("qanswer", QAR.run_qanswer),
            "inspect-sheet": INSP.run_inspect_sheet,  # 판 5 §35.26(R-qg-insp) — CPU·결정적 판정 시트
            "inspect-import": INSP.run_inspect_import,  # 판정 파일 반입 → qgen_inspection
            "insp-tally": TALLY.run_insp_tally,  # 판 3 §35.36 ⑧ 3(R-qv3) — 반입 여럿 묶음(읽기만)
            "qg-tally": QGT.run_qg_tally,  # §35.35 ⑥ 5 · §35.37 ④(R-qg-mass-b) — 샤드 검증 산출 묶음 표(읽기만)
        },
        precheck=C.precheck,
        errors=ERRORS,
        dev={"postcheck": _dev_postcheck, "toolspec": toolspec.main, "qg-compare": QGC.main, "qv-compare": QVC.main},
    )
    if RC.ATTEMPT.state is not None and RC.ATTEMPT.command in RC.COMMANDS:
        # 실행 기록 비용 줄 — 표준 출력 마지막 줄(spine 이 attempt_N/stdout.log 로 받음 · §35.15 ⓒ · §35.17 ⑤). 오류 안내(표준 오류)보다 뒤.
        sys.stderr.flush()
        print(RC.ATTEMPT.line(code), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
