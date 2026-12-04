# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(F·C), 명령 줄 도구의 사람용 줄
"""respgen 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_respgen rewrite|selfrw|selfgen|qgen|qverify|qanswer --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_respgen postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_respgen toolspec [--check|--write|--sync-copies]
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import _frame as F
from . import checks as C
from . import qarun as QAR
from . import qgrun as QG
from . import qvrun as QVR
from . import run as RUN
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


def main(argv: list[str] | None = None) -> int:
    return F.run_protocol(
        argv,
        commands={
            "rewrite": RUN.run_rewrite,
            "selfrw": SRUN.run_selfrw,
            "selfgen": SRUN.run_selfgen,
            "qgen": QG.run_qgen,
            "qverify": QVR.run_qverify,
            "qanswer": QAR.run_qanswer,
        },
        precheck=C.precheck,
        errors=ERRORS,
        dev={"postcheck": _dev_postcheck, "toolspec": toolspec.main},
    )


if __name__ == "__main__":
    sys.exit(main())
