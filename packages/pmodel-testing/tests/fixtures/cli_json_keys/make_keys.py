# SPDX-License-Identifier: Apache-2.0
"""`--json` 키 집합 기준선 생성(spine.md §5.11.3 (j) — 「이번 회차 전과 같음」).

쓰는 법(저장소 루트에서, 회차 전 spine 소스 사본을 PYTHONPATH 앞에):
    PYTHONPATH=<회차 전 pmodel-core/src 사본> uv run --offline python -I packages/pmodel-testing/tests/fixtures/cli_json_keys/make_keys.py \
        <작업 디렉터리> > packages/pmodel-testing/tests/fixtures/cli_json_keys/keys.json
(-I 는 PYTHONPATH 를 무시하므로 아래가 sys.path 를 직접 채운다.)

출력: {"generated_from": <spine 소스 digest>, "commands": {<명령>: [키 경로…]}, "shots": {<저장소:이름>: <명령>}} —
`pmodel_testing.cli_scenarios.run_all(as_json=True)` 의 모든 shot 을 명령별로 합친 키 경로(목록 첨자 `[]`).
2026-10-22 23:5x 처음, 2026-10-23 되돌림 1회차에 시나리오 D·E, 2회차에 E 보충·F 를 더해 다시(두 번 다 키 경로 같음) — P0 spine 2회차 구현 전 소스(scratchpad 사본 — 세 파일 sha256 은 `generated_from`)로 만듦(test-engineer T1).
"""

import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
for p in [
    *filter(None, os.environ.get("PYTHONPATH", "").split(os.pathsep)),
    str(HERE.parents[3] / "src"),
]:
    sys.path.insert(len(sys.path) if p.endswith("pmodel-testing/src") else 0, p)

import pmodel_core  # noqa: E402
from pmodel_testing import cli_scenarios as S  # noqa: E402


def main(work: str) -> None:
    src = Path(pmodel_core.__file__).resolve().parent
    dig = {
        f: hashlib.sha256((src / f).read_bytes()).hexdigest()[:16]
        for f in ("cli.py", "runner.py", "recipe.py")
    }
    shots = S.run_all(Path(work), as_json=True)
    cmds: dict[str, set[str]] = {}
    for s in shots:
        if s.doc is None:
            continue
        cmds.setdefault(str(s.doc.get("command")), set()).update(S.key_paths(s.doc))
    json.dump(
        {
            "generated_from": {"pmodel_core": str(src), **dig},
            "commands": {k: sorted(v) for k, v in sorted(cmds.items())},
            "shots": {f"{s.repo}:{s.name}": (s.doc or {}).get("command") for s in shots},
        },
        sys.stdout,
        ensure_ascii=False,
        indent=1,
    )
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1])
